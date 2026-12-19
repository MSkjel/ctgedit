"""Text cut to a width with an ellipsis, only when it does not fit."""

from __future__ import annotations

from PySide6 import QtCore, QtGui


def elided(fm: QtGui.QFontMetrics, text: str, mode=QtCore.Qt.ElideRight, width: int = 0) -> str:
    """``text`` as it is when its width fits in ``width``, else cut with an ellipsis (``mode``).
    QFontMetrics.elidedText alone cuts a text given its own width at a display scale over
    100 % (it measures in fractions, the width is rounded down): every name was cut."""
    text = text or ""
    if fm.horizontalAdvance(text) <= width:
        return text
    return fm.elidedText(text, mode, int(width))
