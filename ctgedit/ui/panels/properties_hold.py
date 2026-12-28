"""The form of the Properties panel while the user has hold of it: a press in the panel, a
list or the colour picker it opened."""

from __future__ import annotations

import contextlib
import weakref
from typing import TYPE_CHECKING

from PySide6 import QtCore, QtWidgets

if TYPE_CHECKING:
    from .properties import PropertyPanel


class FormHold(QtCore.QObject):
    """A press leaves the field typed in, which stores its value: the form stays until the
    press (and the list or picker it opened) is over, else the control pressed goes with it."""

    def __init__(self, panel: "PropertyPanel"):
        super().__init__(panel)
        self._panel = weakref.ref(panel)
        self._pressed = False
        self._picking = 0
        self._watching = False

    def press(self) -> None:
        """A mouse button went down in the panel."""
        self._pressed = True
        self._watch()

    @contextlib.contextmanager
    def picking(self):
        """While the colour picker runs (its eye dropper has no window of its own)."""
        self._picking += 1
        try:
            yield
        finally:
            self._picking -= 1
            self._watch()
            self._look_soon()

    def held(self) -> bool:
        if not (self._pressed or self._picking or self._list_open()):
            return False
        self._watch()
        return True

    def _list_open(self) -> bool:
        panel, w = self._panel(), QtWidgets.QApplication.activePopupWidget()
        root = panel.widget() if panel is not None and w is not None else None
        while w is not None and root is not None:
            if w is root:
                return True
            w = w.parentWidget()
        return False

    # -- until it is over ------------------------------------------------------------------
    def _watch(self) -> None:
        if not self._watching:
            self._watching = True
            QtWidgets.QApplication.instance().installEventFilter(self)

    def eventFilter(self, _obj, ev) -> bool:  # noqa: N802 -- Qt API
        t = ev.type()
        if t == QtCore.QEvent.MouseButtonRelease or (
            # (a drag and drop keeps the release)
            t == QtCore.QEvent.MouseMove and self._pressed and not ev.buttons()
        ):
            self._pressed = False
            self._look_soon()
        elif t == QtCore.QEvent.Hide:
            self._look_soon()
        return False

    def _look_soon(self) -> None:
        # (once the handlers of the release and of the list have run)
        QtCore.QTimer.singleShot(0, self, self._look)

    def _look(self) -> None:
        panel = self._panel()
        if panel is None or self.held():
            return
        if self._watching:
            self._watching = False
            QtWidgets.QApplication.instance().removeEventFilter(self)
        panel.hold_over()
