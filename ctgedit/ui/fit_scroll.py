"""A scroll area for a dialog's body: as tall as its content when there is room, a few lines
on a short screen."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets


class FitScroll(QtWidgets.QScrollArea):
    """A frameless vertical scroll area that asks for its whole content and can shrink to
    ``lines`` lines of text."""

    def __init__(self, body: QtWidgets.QWidget, lines: int = 4, parent=None):
        super().__init__(parent)
        self._lines = lines
        self.setFocusPolicy(QtCore.Qt.NoFocus)  # (Tab goes to its fields)
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setWidget(body)

    def _bar(self) -> int:
        return self.verticalScrollBar().sizeHint().width()

    def sizeHint(self) -> QtCore.QSize:  # noqa: N802 (Qt API)
        w = self.widget()
        h = w.sizeHint() if w is not None else QtCore.QSize(0, 0)
        return QtCore.QSize(h.width() + self._bar(), h.height())

    def minimumSizeHint(self) -> QtCore.QSize:  # noqa: N802 (Qt API)
        w = self.widget()
        width = w.minimumSizeHint().width() if w is not None else 0
        return QtCore.QSize(width + self._bar(), self.fontMetrics().height() * self._lines)
