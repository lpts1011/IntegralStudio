"""Integral Calculator's window as Studio uses it: its history is kept in a file, and
integrals can be exchanged with Canvas."""

from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton

from parameter_utils import assignment_texts
from qt_main_window import IntegralCalculatorWindow

VERSION = 1
MOST_KEPT = 200
# They belong to the run that made them: a FriCAS check that nobody will finish.
_PASSING = ("calc_id", "fricas_pending")


def _read(path: Path) -> list[dict[str, Any]]:
    with contextlib.suppress(OSError, ValueError):
        saved = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(saved, dict) and saved.get("version") == VERSION:
            return [
                record
                for record in saved.get("records") or []
                if isinstance(record, dict)
                and all(isinstance(record.get(key), str) for key in ("display", "type", "func"))
            ][-MOST_KEPT:]
    return []


class StudioCalculator(IntegralCalculatorWindow):
    def __init__(self, *, history_path: Path | None = None, **options):
        """Without a path the history lasts as long as the window."""
        self.history_path = history_path
        self._from_canvas: tuple[dict[str, Any] | None, tuple[str, ...]] = (None, ())
        super().__init__(**options)
        clear = QPushButton("Clear history", self.history_dialog)
        clear.setAutoDefault(False)
        clear.clicked.connect(self.clear_history)
        self.history_dialog.layout().addWidget(clear, alignment=Qt.AlignmentFlag.AlignRight)
        for record in _read(history_path) if history_path else []:
            self.history.append(record)
            self.history_list.addItem(record["display"])

    # ---- history ----

    def add_history(self, record: dict[str, Any]) -> None:
        super().add_history(record)
        self._save_history()

    def _note_fricas_check(self, record: dict[str, Any], check: dict[str, Any]) -> None:
        super()._note_fricas_check(record, check)
        if check.get("state") != "checking":
            self._save_history()

    def reset_inputs(self) -> None:
        """Empties the fields and the result; earlier calculations stay."""
        kept = list(self.history)
        super().reset_inputs()
        self.history.extend(kept)
        self.history_list.addItems([str(record.get("display", "")) for record in kept])

    def clear_history(self) -> None:
        self.history.clear()
        self.history_list.clear()
        self._save_history()

    def _save_history(self) -> None:
        if self.history_path is None:
            return
        records = []
        for record in self.history[-MOST_KEPT:]:
            kept = {key: value for key, value in record.items() if key not in _PASSING}
            with contextlib.suppress(TypeError, ValueError):
                records.append(json.loads(json.dumps(kept)))
        with contextlib.suppress(OSError):
            self.history_path.parent.mkdir(parents=True, exist_ok=True)
            # Never half a file, whatever happens meanwhile.
            partial = self.history_path.with_suffix(".part")
            partial.write_text(
                json.dumps({"version": VERSION, "records": records}), encoding="utf-8"
            )
            os.replace(partial, self.history_path)

    # ---- exchange with Canvas ----

    def chosen_integral(self) -> dict[str, Any] | None:
        """The integral in the fields, as Canvas's openIntegral takes it. None if there
        is none or it cannot be read."""
        tab = self.calculator
        if not tab.function.get_text().strip():
            return None
        tab.follow_letters()
        try:
            context = tab._read_inputs()
        except Exception:
            return None
        if bool(context["lower"]) != bool(context["upper"]):
            return None
        return {
            "function": tab.function.get_text(),
            # The same with the parameters filled in, if Canvas uses their names already.
            "filled": tab._inner(context["resolved_func"]),
            "lower": tab.lower.get_text(),
            "upper": tab.upper.get_text(),
            "variable": context["variable"],
            "values": assignment_texts(tab.parameters.get_text()),
        }

    def open_integral(self, request: dict[str, Any]) -> None:
        """Puts an integral from Canvas into the fields and calculates it."""
        tab = self.calculator
        tab.set_variable_text(request.get("variable") or "x")
        tab.set_function_text(request.get("function") or "")
        tab.set_parameter_text("")
        tab.lower.set_text(request.get("lower") or "")
        tab.upper.set_text(request.get("upper") or "")
        self._from_canvas = (request, tab._current_inputs())
        tab.calculate()

    def came_from_canvas(self) -> dict[str, Any] | None:
        """The request behind the fields, as long as nothing in them was changed."""
        request, inputs = self._from_canvas
        self.calculator.follow_letters()
        return request if inputs == self.calculator._current_inputs() else None
