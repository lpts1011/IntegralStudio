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
        from studio_window import EDITION, NAME, StudioWindow

        self.app = QApplication.instance() or QApplication(["self-test"])
        configure_application(self.app)
        self.app.setApplicationName(NAME)
        # Without settings nothing of the user is read or changed.
        from canvas_server import CanvasServer

        self.window = StudioWindow(settings=None, server=CanvasServer(port=0))
        self.window.resize(1440, 930)
        self.window.show()
        self.found: dict[str, object] = {"edition": EDITION}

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
            ("critical", "x^(-99/100)", "0", "1", "100"),
            ("oscillatory", "sin(1/x)/x", "0", "1", "Si(1)"),
            ("slow_decay", "exp(-x/10000000000)", "0", "inf", "10000000000"),
            ("divergent", "1/x", "-1", "1", ""),
            ("fricas_or_giac", "sqrt(tan(x))", "", "", "log"),
        ):
            before = calculator.last_record
            tab.set_function_text(function)
            tab.lower.set_text(lower)
            tab.upper.set_text(upper)
            tab.calculate()
            record = self.wait(
                lambda before=before: (
                    calculator.last_record
                    if calculator.last_record is not before and not tab.worker_running
                    else None
                ),
                40,
                name,
            )
            if wanted not in str(record.get("raw")):
                raise AssertionError(f"{name}: {record.get('raw')}")
            if name == "slow_decay" and record["analysis"]["convergence"] != "convergent":
                raise AssertionError(record["analysis"])
            if name == "divergent":
                if record["raw_type"] != "divergent" or record["principal_value"]["raw"] != "0":
                    raise AssertionError("1/x: expected divergence and principal value zero")
                self.found["integral_principal_value"] = "0"
            if name == "critical":
                if record["raw"] != "100":
                    raise AssertionError(record["raw"])
                tab.compare_engines()
                self.wait(lambda: not tab.worker_running, 35, "engine comparison")
                dialog = next(iter(tab.m_setComparisons))
                answers = [dialog.table.item(row, 1).text() for row in range(4)]
                if answers != ["100"] * 4 or "4 engines agree" not in dialog.summary.text():
                    raise AssertionError((answers, dialog.summary.text()))
                self.found["integral_comparison"] = answers
                dialog.close()
            if name == "definite":
                state = self.wait(
                    lambda record=record: (record.get("fricas_check") or {}).get("state"),
                    30,
                    "FriCAS",
                )
                if state != "agrees":
                    raise AssertionError(f"FriCAS: {state}")
            self.found[f"integral_{name}"] = str(record.get("raw"))[:60]
            if name == "divergent":
                self.found["integral_divergent"] = record["raw_type"]
            if name in ("critical", "definite", "fricas_or_giac"):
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
        background = self.script("getComputedStyle(document.body).getPropertyValue('--bg').trim()")
        expected = "#b8b6ad" if self.found["edition"] == "Retro" else "#c0c0c0"
        if background != expected or self.window.calculator.theme["bg"] != expected:
            raise AssertionError(f"Edition palette: {background}, {self.window.calculator.theme}")
        self.found["palette"] = background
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
        self.check_canvas_engine()

    def check_canvas_engine(self):
        """Run the same near-critical integral through Canvas and compare its engines."""
        self.script(
            r"sheet.insert(sheet.lines.at(-1).id, '\\int_0^1 x^{-99/100}\\,dx');"
            "sheet.select(sheet.lines.at(-1).id); 1"
        )
        state = "solver.state(sheet.lines.at(-1).id)"
        self.script_until(f"['done','failed'].includes({state}?.status)", 40, "Canvas power")
        exact = self.script(f"{state}?.result?.model?.exact?.latex")
        if exact != "100":
            raise AssertionError(self.script(f"JSON.stringify({state})")[:500])
        self.found["canvas_critical"] = exact
        self.script("solver.compare(sheet.lines.at(-1).id, 'engines'); 1")
        comparison = "solver.comparison(sheet.lines.at(-1).id)"
        self.script_until(f"['done','failed'].includes({comparison}?.status)", 50, "comparison")
        result = json.loads(self.script(f"JSON.stringify({comparison})"))
        rows = result.get("table", {}).get("rows", [])
        if len(rows) != 4 or any(row[1:3] != ["100", "verified"] for row in rows):
            raise AssertionError(result)
        self.found["canvas_comparison"] = rows
        self.script("solver.closeComparison(sheet.lines.at(-1).id); 1")
        self.script(
            r"sheet.insert(sheet.lines.at(-1).id, '\\int_0^1 \\frac{\\sin(1/x)}{x}\\,dx');"
            "sheet.select(sheet.lines.at(-1).id); 1"
        )
        self.script_until(f"['done','failed'].includes({state}?.status)", 40, "Canvas wave")
        wave = self.script(f"{state}?.result?.model?.exact?.latex")
        if not wave or "Si" not in wave:
            raise AssertionError(self.script(f"JSON.stringify({state})")[:500])
        numeric = self.script(f"{state}?.result?.model?.result?.latex")
        if "0.624713256428" not in numeric or r"\pm 0" in numeric:
            raise AssertionError(numeric)
        self.found["canvas_oscillatory"] = wave
        self.check_fallback()

    def check_fallback(self):
        """Exercise the spare worker directly without forcing a 20-second timeout."""
        engine = self.window.server.engine
        worker = engine.start()
        try:
            started = engine.call(
                worker, "start", [{"function": "x^2", "lower": "0", "upper": "1"}]
            )
            context = started["value"]["context"]
            reply = engine.call(worker, "fallback", [context, "exact", True])
            answer = reply["value"]["model"]["result"]["latex"]
            if "0.333333333333" not in answer:
                raise AssertionError(reply)
            self.found["canvas_fallback"] = answer
        finally:
            engine.stop(worker)

    def switching(self) -> None:
        from studio_window import CANVAS, INTEGRAL

        calculator = self.window.calculator
        titles = [action.text().replace("&", "") for action in self.window.menuBar().actions()]
        if titles != ["Mode", "File", "View", "Help"] or calculator.menuWidget() is not None:
            raise AssertionError(f"menus: {titles}")
        if calculator.calculate_action.isEnabled():
            raise AssertionError("the calculator's shortcuts are awake in Canvas")
        started = time.monotonic()
        self.window.mode_actions[INTEGRAL].trigger()
        self.app.processEvents()
        self.found["switch_ms"] = round((time.monotonic() - started) * 1000)
        if not calculator.calculate_action.isEnabled():
            raise AssertionError("the calculator's shortcuts still rest")
        if "tan" not in calculator.calculator.get_function_text():
            raise AssertionError("the integral was lost")
        self.window.mode_actions[CANVAS].trigger()
        if self.window.mode != CANVAS or self.script("sheet.lines[0].latex") != "a=2":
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
