"""The window with the two modes."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import (
    QCoreApplication,
    QDeadlineTimer,
    QEventLoop,
    QSettings,
    QStandardPaths,
    Qt,
    QUrl,
)
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWebEngineCore import (
    QWebEngineDownloadRequest,
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineScript,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from canvas_server import CanvasServer
from canvas_storage import CanvasStorage
from qt_main_window import IntegralCalculatorWindow
from qt_style import stylesheet
from theme_utils import CLASSIC, THEMES

NAME = "Integral Studio"
VERSION = "1.2"
INTEGRAL, CANVAS = 0, 1
MODES = ("Integral", "Canvas")
# Warm gray, as on old workstations. Both programs have a silver gray of their own.
DESKTOP_GRAY = "#b8b6ad"
HIGHLIGHT = "#f5f2e6"
SHADOW = "#65645e"
TITLE_BLUE = "#000066"
PRESSED_GRAY = "#a4a299"

CANVAS_STYLE = f"""
html body.in-app {{
    --bg: {DESKTOP_GRAY};
    --soft: {PRESSED_GRAY};
    --navy: {TITLE_BLUE};
    --raised: inset 1px 1px {HIGHLIGHT}, inset -1px -1px #000,
              inset 2px 2px #d8d5ca, inset -2px -2px {SHADOW};
    --sunken: inset 1px 1px #000, inset -1px -1px {HIGHLIGHT},
              inset 2px 2px {SHADOW}, inset -2px -2px #d8d5ca;
    background-image: conic-gradient(#aaa89f 25%, transparent 0 50%,
                                    #aaa89f 0 75%, transparent 0);
    background-size: 2px 2px;
}}
.in-app .toolbar {{ background: var(--bg); }}
.in-app .titlebar {{
    border: 1px solid;
    border-color: {HIGHLIGHT} #000 #000 {HIGHLIGHT};
}}
"""

# The input and the results of Integral are web pages with colours of their own.
CALCULATOR_STYLE = f"""
:root {{
    --page-bg: {DESKTOP_GRAY};
    --editor-focus: {TITLE_BLUE};
    --editor-border: {SHADOW};
    --accent: {TITLE_BLUE};
    --field-border: {SHADOW};
    --soft: {PRESSED_GRAY};
}}
body[data-part="summary"], html:has(body[data-part="summary"]) {{ background: {DESKTOP_GRAY}; }}
.label, .step-number, .method-picker button {{
    background: {DESKTOP_GRAY};
    border-color: {HIGHLIGHT} {SHADOW} {SHADOW} {HIGHLIGHT};
}}
.method-picker button.chosen {{
    background: {PRESSED_GRAY};
    border-color: {SHADOW} {HIGHLIGHT} {HIGHLIGHT} {SHADOW};
}}
"""

ABOUT = f"""{NAME}
Version {VERSION}

Two programs in one window:
Integral – Integral Calculator, one integral at a time.
Canvas – IntegralCanvas, a graphing sheet of functions, sliders and integrals.

Both use the same engines: SymPy, the Rubi rules, FriCAS and Giac.
Everything stays on this computer.

GNU General Public License v3."""


def _appearance(style: str) -> QWebEngineScript:
    """Gives every page it is inserted for this style, after its own."""
    script = QWebEngineScript()
    script.setName("studio-appearance")
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
    script.setWorldId(QWebEngineScript.ScriptWorldId.ApplicationWorld)
    script.setSourceCode(
        "{ const style = document.createElement('style');"
        f"style.textContent = {json.dumps(style)};"
        "document.head.appendChild(style); }"
    )
    return script


class CanvasPage(QWebEnginePage):
    """Only Canvas itself is shown; there are no links to other pages."""

    def __init__(
        self, profile: QWebEngineProfile, address: str, storage: CanvasStorage, parent: QWidget
    ):
        super().__init__(profile, parent)
        self.address = address
        self.storage = storage
        script = QWebEngineScript()
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        script.setSourceCode(storage.script())
        self.scripts().insert(script)
        self.scripts().insert(_appearance(CANVAS_STYLE))

    def javaScriptConsoleMessage(self, level, message: str, line: int, source: str) -> None:
        if not self.storage.note(message):
            super().javaScriptConsoleMessage(level, message, line, source)

    def acceptNavigationRequest(self, url: QUrl, _kind, main_frame: bool) -> bool:
        return not main_frame or url.toString().startswith(self.address)


class StudioWindow(QMainWindow):
    def __init__(
        self,
        settings: QSettings | None = None,
        server: CanvasServer | None = None,
        sheet: Path | None = None,
    ):
        """`sheet` is the file for what Canvas saves; without it nothing is kept."""
        super().__init__()
        self.storage = CanvasStorage(sheet)
        self.settings = settings
        self.server = server or CanvasServer()
        self.setWindowTitle(NAME)

        # All Calculator components in this process use the Studio palette.
        THEMES[CLASSIC].update(
            bg=DESKTOP_GRAY,
            panel=DESKTOP_GRAY,
            button_bg=DESKTOP_GRAY,
            menu_bg=DESKTOP_GRAY,
            accent=TITLE_BLUE,
            accent_soft=PRESSED_GRAY,
            bevel_light=HIGHLIGHT,
            bevel_dark=SHADOW,
            field_border=SHADOW,
            tab_highlight=TITLE_BLUE,
            progress=TITLE_BLUE,
        )
        # Its web views use the default profile, Canvas has one of its own.
        looks = QWebEngineProfile.defaultProfile().scripts()
        if not looks.find("studio-appearance"):
            looks.insert(_appearance(CALCULATOR_STYLE))
        self.calculator = IntegralCalculatorWindow(settings=settings)
        self.calculator.setWindowFlags(Qt.WindowType.Widget)
        self.canvas = self._build_canvas()
        self.canvas_loaded = False
        self.stack = QStackedWidget()
        self.stack.addWidget(self.calculator)
        self.stack.addWidget(self.canvas)

        client = QWidget()
        column = QVBoxLayout(client)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self._build_mode_bar())
        column.addWidget(self.stack, 1)
        self.setCentralWidget(client)
        self._build_menus()
        self._restore()

    # ---- building ----

    def _build_mode_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("modeBar")
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        theme = THEMES[CLASSIC]
        style = f"""
QWidget#modeBar {{
    background: {DESKTOP_GRAY};
    border: 2px solid;
    border-color: {HIGHLIGHT} #000 #000 {HIGHLIGHT};
}}
QLabel {{
    background: {TITLE_BLUE}; color: white; font-weight: bold;
    border: 1px solid;
    border-color: {SHADOW} {HIGHLIGHT} {HIGHLIGHT} {SHADOW};
    padding: 2px 8px;
}}
QPushButton {{ min-width: 100px; padding: 3px 10px; }}
QPushButton:checked {{
    color: {TITLE_BLUE}; font-weight: bold;
    border-color: #000 {HIGHLIGHT} {HIGHLIGHT} #000;
}}
"""
        bar.setStyleSheet(stylesheet(theme) + style)
        row = QHBoxLayout(bar)
        row.setContentsMargins(8, 4, 8, 4)
        row.setSpacing(3)
        self.mode_buttons = QButtonGroup(self)
        self.mode_buttons.setExclusive(True)
        for index, name in enumerate(MODES):
            button = QPushButton(name)
            button.setCheckable(True)
            # A click must leave the caret where it is.
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.mode_buttons.addButton(button, index)
            row.addWidget(button)
        row.addStretch(1)
        row.addWidget(QLabel(NAME))
        self.mode_buttons.idClicked.connect(self.set_mode)
        return bar

    def _build_canvas(self) -> QWebEngineView:
        view = QWebEngineView()
        # The web engine itself keeps nothing; canvas_storage.py does.
        self.profile = QWebEngineProfile(self)
        self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)
        self.profile.downloadRequested.connect(self._save_download)
        # Below the view, so that it is gone before its profile.
        view.setPage(CanvasPage(self.profile, self.server.address, self.storage, view))
        view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        return view

    def _load_canvas(self) -> None:
        """Only once Canvas is wanted: its engines take time and memory."""
        if not self.canvas_loaded:
            self.canvas_loaded = True
            self.canvas.load(QUrl(self.server.address))

    def _build_menus(self) -> None:
        calculator = self.calculator
        # Move the complete menu bar. Two native bars compete for the Mac menu.
        menus = calculator.menuBar()
        menus.setParent(self)
        self.setMenuBar(menus)
        mode_menu = QMenu("&Mode", menus)
        menus.insertMenu(calculator.file_menu.menuAction(), mode_menu)
        self.mode_actions = []
        for index, name in enumerate(MODES):
            action = QAction(name, self)
            action.setCheckable(True)
            action.setShortcut(QKeySequence(f"Ctrl+{index + 1}"))
            action.triggered.connect(lambda _checked=False, mode=index: self.set_mode(mode))
            mode_menu.addAction(action)
            self.mode_actions.append(action)
        about = QAction(f"About {NAME}", self)
        about.setMenuRole(QAction.MenuRole.AboutRole)
        about.triggered.connect(lambda: QMessageBox.about(self, NAME, ABOUT))
        calculator.about_action.setMenuRole(QAction.MenuRole.NoRole)
        calculator.help_menu.addAction(about)
        # Quit ends the whole program, not the calculator inside it.
        calculator.quit_action.triggered.disconnect()
        calculator.quit_action.triggered.connect(self.close)
        # These act on the calculator, so they rest while Canvas is shown.
        self.calculator_actions = [
            action
            for menu in (calculator.file_menu, calculator.view_menu, calculator.help_menu)
            for action in menu.actions()
            if action not in (calculator.quit_action, about) and not action.isSeparator()
        ] + [calculator.calculate_action]
        self.resting: list[QAction] = []

    # ---- modes ----

    @property
    def mode(self) -> int:
        return self.stack.currentIndex()

    def set_mode(self, mode: int) -> None:
        if mode == CANVAS:
            self._load_canvas()
        self.stack.setCurrentIndex(mode)
        self.mode_buttons.button(mode).setChecked(True)
        for index, action in enumerate(self.mode_actions):
            action.setChecked(index == mode)
        if mode == CANVAS and not self.resting:
            self.resting = [action for action in self.calculator_actions if action.isEnabled()]
            for action in self.resting:
                action.setEnabled(False)
        elif mode == INTEGRAL:
            for action in self.resting:
                action.setEnabled(True)
            self.resting = []
        (self.canvas if mode == CANVAS else self.calculator.calculator).setFocus()
        # Windows of the calculator belong to its mode.
        keyboard = self.calculator.math_keyboard
        if mode == CANVAS and keyboard is not None and keyboard.isVisible():
            self.calculator.math_keyboard_action.setChecked(False)

    # ---- files and settings ----

    def _save_download(self, request: QWebEngineDownloadRequest) -> None:
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        start = str(Path(folder) / request.downloadFileName())
        chosen, _kind = QFileDialog.getSaveFileName(self, "Save Graph", start, "PNG (*.png)")
        if not chosen:
            request.cancel()
            return
        path = Path(chosen)
        request.setDownloadDirectory(str(path.parent))
        request.setDownloadFileName(path.name)
        request.accept()

    def _restore(self) -> None:
        self.resize(1440, 900)
        mode = INTEGRAL
        if self.settings is not None:
            if geometry := self.settings.value("geometry"):
                self.restoreGeometry(geometry)
            mode = CANVAS if self.settings.value("studio_mode") == MODES[CANVAS] else INTEGRAL
        self.set_mode(mode)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.settings is not None:
            self.settings.setValue("geometry", self.saveGeometry())
            self.settings.setValue("studio_mode", MODES[self.mode])
        # The page saves 0.4 s after a change; this does not wait for that.
        done: list = [] if self.canvas_loaded else [True]
        self.canvas.page().runJavaScript("window.saver?.now(); true", done.append)
        deadline = QDeadlineTimer(1000)
        while not done and not deadline.hasExpired():
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 20)
        self.calculator.close()
        super().closeEvent(event)
