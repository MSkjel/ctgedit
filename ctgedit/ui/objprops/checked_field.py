"""A field whose Cicode the project's simulator compiles (ui/expression_check)."""

from __future__ import annotations

from typing import Optional

from PySide6 import QtCore
from shiboken6 import isValid

#: the pause after which the text is checked (ms)
CHECK_PAUSE_MS = 700


class CheckedField:
    """What is typed is compiled at every pause, and the field says what it found. What the
    field was filled with is compiled once, after it came in sight, and only a problem shows."""

    def _init_check(self) -> None:
        self._checker = None
        self._starts = True
        self._checked_text: Optional[str] = None
        self._typed = False
        self._check_timer = QtCore.QTimer(self)
        self._check_timer.setSingleShot(True)
        self._check_timer.timeout.connect(lambda: self._check(quiet=not self._typed))

    def set_checker(self, checker, *, starts: bool = True) -> None:
        """Give the field a checker (expression_check.ExpressionChecker, or anything with
        ``check(text, kind, callback)``). ``starts=False``: what the field is filled with waits
        for a simulator that runs, and starts none."""
        self._checker = checker
        self._starts = starts
        if checker is not None and not starts:
            checker.started.connect(self._simulator_started)

    def checker(self):
        return self._checker

    def check_now(self) -> bool:
        """Compile the text now. False when there is no checker or nothing to check."""
        return self._check(quiet=False)

    # -- for the field ------------------------------------------------------------------
    def _check_kind(self) -> str:
        return "command"

    def _show_result(self, text: str, result: Optional[dict]) -> None:
        """Say what the check of ``text`` found (None: nothing to say)."""
        raise NotImplementedError

    def _check_typed(self) -> None:
        self._typed = True
        if self._checker is not None and not self.isReadOnly():
            self._check_timer.start(CHECK_PAUSE_MS)

    def _check_filled(self) -> None:
        self._typed = False
        if self._checker is None or self.isReadOnly() or not self.isVisible():
            return
        if self._check_text() in ("", self._checked_text):
            return
        if self._starts or self._checker.running():
            self._check_timer.start(CHECK_PAUSE_MS)

    def _simulator_started(self) -> None:
        if not self._typed:
            self._check_filled()

    def showEvent(self, ev) -> None:  # noqa: N802 -- Qt naming
        super().showEvent(ev)
        if not self._typed:
            self._check_filled()

    # -- internals ----------------------------------------------------------------------
    def _check_text(self) -> str:
        return self.value().replace("\r\n", "\n").strip()

    def _check(self, quiet: bool) -> bool:
        self._check_timer.stop()
        text = self._check_text()
        if self._checker is None or not text:
            self._checked_text = None
            self._show_result(text, None)
            return False
        ask = self._checker.check if self._starts or not quiet else self._checker.check_if_running
        ask(text, self._check_kind(), lambda r, t=text: self._checked(t, r, quiet))
        return True

    def _checked(self, text: str, result: dict, quiet: bool) -> None:
        if not isValid(self) or text != self._check_text():
            return  # (closed, or typed on meanwhile: the next check says)
        self._checked_text = text
        if quiet and not (result.get("errors") or result.get("warnings")):
            result = None
        self._show_result(text, result)
