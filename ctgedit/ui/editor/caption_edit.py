"""A multi-line caption field."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from .inplace_text import enter_stores
from ..objprops.scroll import LinesMixin


class CaptionEdit(LinesMixin, QtWidgets.QPlainTextEdit):
    """A caption field: Enter adds a line, Ctrl+Enter or leaving finishes."""

    editingFinished = QtCore.Signal()

    def __init__(self, text: str = "", parent=None, lines: int = 3, min_lines=None):
        QtWidgets.QPlainTextEdit.__init__(self, parent)
        self.setTabChangesFocus(True)
        self.setLineWrapMode(QtWidgets.QPlainTextEdit.NoWrap)
        self.setText(text)
        self.setToolTip("Enter starts a new line; Ctrl+Enter or leaving the field applies the text.")
        self._init_lines(lines if min_lines is None else min_lines)

    # -- the QLineEdit calls ---------------------------------------------------
    def text(self) -> str:
        return self.toPlainText()

    def setText(self, text: str) -> None:
        self.setPlainText(str(text or ""))
        self.moveCursor(QtGui.QTextCursor.End)  # like QLineEdit.setText

    def revert(self) -> bool:
        """Esc: the text the field was loaded with (its 'orig' property) back. False when
        there is none or nothing was typed."""
        orig = self.property("orig")
        if orig is None or self.text() == str(orig):
            return False
        self.setText(str(orig))
        return True

    def keyPressEvent(self, e: QtGui.QKeyEvent) -> None:
        if (
            e.key() == QtCore.Qt.Key_Escape
            and not e.modifiers() & ~QtCore.Qt.KeypadModifier
            and self.revert()
        ):
            e.accept()  # (a second Esc goes on: the dialog / the panel)
            return
        if enter_stores(e):
            e.accept()
            self.editingFinished.emit()
            return
        super().keyPressEvent(e)

    def focusOutEvent(self, e: QtGui.QFocusEvent) -> None:
        super().focusOutEvent(e)
        # a menu or another program taking the focus is not "done"
        if e.reason() not in (QtCore.Qt.PopupFocusReason, QtCore.Qt.ActiveWindowFocusReason):
            self.editingFinished.emit()
