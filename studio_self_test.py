"""Uses both modes as a person would, without a visible window, and writes a report."""

from __future__ import annotations

import json
import time
import traceback
from pathlib import Path


class Check:
    def __init__(self):
        from PySide6.QtWidgets import QApplication

        from qt_style import configure_application
        from studio_window import NAME, StudioWindow

        self.app = QApplication.instance() or QApplication(["self-test"])
        configure_application(self.app)
        self.app.setApplicationName(NAME)
        # Without settings nothing of the user is read or changed.
        from canvas_server import CanvasServer

        self.window = StudioWindow(settings=None, server=CanvasServer(port=0))
        self.window.resize(1440, 930)
        self.window.show()
        self.found: dict[str, object] = {}

    def wait(self, ready, seconds: float, what: str):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            if value := ready():
                return value
            time.sleep(0.01)
        raise AssertionError(f"{what}: nothing after {seconds} s")

    def script(self, code: str):
        got: list = []
        self.window.canvas.page().runJavaScript(code, got.append)
        self.wait(lambda: got, 10, code[:60])
        return got[0]

    def script_until(self, code: str, seconds: float, what: str):
        return self.wait(lambda: self.script(code), seconds, what)

    def type(self, text: str) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        target = self.window.canvas.focusProxy()
        for part in text.split("\n"):
            if part:
                QTest.keyClicks(target, part, delay=15)
            if part is not text.split("\n")[-1]:
                QTest.keyClick(target, Qt.Key.Key_Return)

    def picture(self, path: Path) -> None:
        end = time.monotonic() + 0.6
        while time.monotonic() < end:
            self.app.processEvents()
        self.window.grab().save(str(path))

    def integral_mode(self, folder: Path) -> None:
        from studio_window import INTEGRAL

        self.window.set_mode(INTEGRAL)
        calculator = self.window.calculator
        tab = calculator.calculator
        self.wait(lambda: tab.function.get_text() is not None, 10, "the editor")
        for name, function, lower, upper, wanted in (
            ("definite", "x^2", "0", "1", "1/3"),
            ("fricas_or_giac", "sqrt(tan(x))", "", "", "log"),
        ):
            before = calculator.last_record
            tab.set_function_text(function)
            tab.lower.set_text(lower)
            tab.upper.set_text(upper)
            tab.calculate()
            record = self.wait(
                lambda before=before: (
                    calculator.last_record if calculator.last_record is not before else None
                ),
                40,
                name,
            )
            if wanted not in str(record.get("raw")):
                raise AssertionError(f"{name}: {record.get('raw')}")
            if name == "definite":
                state = self.wait(
                    lambda record=record: (record.get("fricas_check") or {}).get("state"),
                    30,
                    "FriCAS",
                )
                if state != "agrees":
                    raise AssertionError(f"FriCAS: {state}")
            self.found[f"integral_{name}"] = str(record.get("raw"))[:60]
            self.picture(folder / f"integral_{name}.png")

    def canvas_mode(self, folder: Path) -> None:
        from studio_window import CANVAS

        if self.window.canvas_loaded:
            raise AssertionError("Canvas was loaded before it was wanted")
        self.window.set_mode(CANVAS)
        self.script_until("document.body?.dataset.engine === 'ready'", 40, "Canvas")
        engine = self.script_until("document.getElementById('engine').textContent", 40, "engine")
        if engine != "Engine: Integral Calculator":
            raise AssertionError(engine)
        self.window.canvas.setFocus()
        self.script(
            "document.querySelector('#lines math-field')"
            ".shadowRoot.querySelector('.ML__keyboard-sink').focus(); 1"
        )
        self.type("a=2\nx^2+y^2=a^2\n")
        self.script(
            "sheet.edit(sheet.selected, ''); sheet.insert(sheet.lines.at(-1).id,"
            " '\\\\int_0^{a}x^2\\\\,dx'); sheet.select(sheet.lines.at(-1).id); 1"
        )
        answer = self.script_until(
            "(() => { const s = solver.state(sheet.lines.at(-1).id);"
            " return s?.fricas?.state === 'agrees' && s.result.model.exact.latex; })()",
            40,
            "answer",
        )
        if answer != r"\frac{8}{3}":
            raise AssertionError(answer)
        self.found["canvas"] = answer
        self.found["canvas_engines"] = self.script("document.getElementById('engine').title")
        self.found["canvas_lines"] = self.script("JSON.stringify(sheet.lines.map((l) => l.latex))")
        self.picture(folder / "canvas.png")

    def switching(self) -> None:
        from studio_window import CANVAS, INTEGRAL

        calculator = self.window.calculator
        titles = [action.text().replace("&", "") for action in self.window.menuBar().actions()]
        if titles != ["Mode", "File", "View", "Help"] or calculator.menuBar().isNativeMenuBar():
            raise AssertionError(f"menus: {titles}")
        if calculator.calculate_action.isEnabled():
            raise AssertionError("the calculator's shortcuts are awake in Canvas")
        started = time.monotonic()
        self.window.set_mode(INTEGRAL)
        self.app.processEvents()
        self.found["switch_ms"] = round((time.monotonic() - started) * 1000)
        if not calculator.calculate_action.isEnabled():
            raise AssertionError("the calculator's shortcuts still rest")
        if "tan" not in calculator.calculator.get_function_text():
            raise AssertionError("the integral was lost")
        self.window.set_mode(CANVAS)
        if self.script("sheet.lines[0].latex") != "a=2":
            raise AssertionError("the sheet was lost")


def run(output: str) -> int:
    path = Path(output).resolve()
    report: dict[str, object] = {"passed": False}
    check = None
    try:
        check = Check()
        check.integral_mode(path.parent)
        check.canvas_mode(path.parent)
        check.switching()
        report = {"passed": True}
    except Exception:
        report["error"] = traceback.format_exc()
    if check is not None:
        report.update(check.found)
        check.window.server.stop()
        from fricas_session import stop_fricas

        stop_fricas()
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    import os

    # Qt's web engine can hang while an invisible program ends.
    os._exit(0 if report["passed"] else 1)
