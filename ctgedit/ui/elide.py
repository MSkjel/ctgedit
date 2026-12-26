"""Names and texts cut to a width: a text at its end, a name where it is the same as the names
beside it (their shared start), else in its middle."""

from __future__ import annotations

import collections
from typing import Iterable

from PySide6 import QtCore, QtGui, QtWidgets

#: the characters that end a part of a name
JOINTS = "_-. "


def elided(fm: QtGui.QFontMetrics, text: str, mode=QtCore.Qt.ElideRight, width: int = 0) -> str:
    """``text`` as it is when its width fits in ``width``, else cut with an ellipsis (``mode``).
    QFontMetrics.elidedText alone cuts a text given its own width at a display scale over
    100 % (it measures in fractions, the width is rounded down): every name was cut."""
    text = text or ""
    if fm.horizontalAdvance(text) <= width:
        return text
    return fm.elidedText(text, mode, int(width))


def shared_start(names: Iterable[str], share: float = 0.5, min_len: int = 8) -> str:
    """The longest start, ending at a joint, that at least ``share`` of ``names`` (two at
    least) have: 'Plant_Area_' of 'Plant_Area_1', 'Plant_Area_2' and 'Home'; '' for none of
    ``min_len`` characters."""
    names = list(names)
    count: "collections.Counter[str]" = collections.Counter()
    for n in names:
        for i in range(min_len - 1, len(n) - 1):
            if n[i] in JOINTS:
                count[n[: i + 1]] += 1
    need = max(2, int(len(names) * share + 0.9999))
    return max((p for p, k in count.items() if k >= need), key=len, default="")


def fit_name(fm: QtGui.QFontMetrics, name: str, width: int, start: str = "") -> str:
    """``name`` in ``width``: whole when it fits, else without as many of its first parts as
    it takes (those of ``start`` only, the start the names beside it share), else cut in the
    middle too: names are told apart by their end."""
    name = name or ""
    if fm.horizontalAdvance(name) <= width:
        return name
    if start and name.startswith(start):
        for i in range(1, len(start) + 1):
            if start[i - 1] in JOINTS:
                shown = "…" + name[i:]
                if fm.horizontalAdvance(shown) <= width:
                    return shown
        name = "…" + name[len(start) :]
    return elided(fm, name, QtCore.Qt.ElideMiddle, width)


class NameDelegate(QtWidgets.QStyledItemDelegate):
    """The cells of a list of names, cut by :func:`fit_name`. A column told its names
    (:meth:`set_names`) leaves out the start they share, on every row alike, when it is too
    narrow for the longest."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._shared: dict = {}  # column -> (the shared start, the longest name)
        self._measuring = False

    def set_names(self, column: int, names: Iterable[str]) -> None:
        """The names of ``column``, or enough of them to tell what they share."""
        names = list(names)
        self._shared[column] = (shared_start(names), max(names, key=len, default=""))

    def sizeHint(self, option, index):  # noqa: N802 -- Qt naming
        self._measuring = True  # (the whole name)
        try:
            return super().sizeHint(option, index)
        finally:
            self._measuring = False

    def initStyleOption(self, option, index) -> None:  # noqa: N802 -- Qt naming
        super().initStyleOption(option, index)
        if self._measuring:
            return
        style = option.widget.style() if option.widget is not None else QtWidgets.QApplication.style()
        room = style.subElementRect(QtWidgets.QStyle.SE_ItemViewItemText, option, option.widget).width()
        room -= 2 * (style.pixelMetric(QtWidgets.QStyle.PM_FocusFrameHMargin, None, option.widget) + 1)
        fm = option.fontMetrics
        start, longest = self._shared.get(index.column(), ("", ""))
        if start and option.text.startswith(start) and fm.horizontalAdvance(longest) > room:
            option.text = "…" + option.text[len(start) :]
        option.text = fit_name(fm, option.text, room)
