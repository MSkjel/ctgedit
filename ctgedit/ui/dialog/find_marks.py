"""Marked characters in Find and Replace's result list: the matches in the Text column, and in
Replace what each replacement takes out (Text) and puts in (Becomes), each on a background,
as a diff shows them."""

from __future__ import annotations

from bisect import bisect_left
from typing import List, Sequence, Tuple

from PySide6 import QtCore, QtGui, QtWidgets
from ..elide import elided

from ..style import theme

#: an item's marks in a column: (kind, [(start, end), ...]) in the text the column shows
MARKS_ROLE = int(QtCore.Qt.UserRole) + 7
#: the kinds of mark: a match (Find), taken out, put in (Replace)
MATCH, GONE, PUT = "match", "gone", "put"
#: the characters a row shows at most, and how many before the first mark when it starts later
LIMIT = 160
LEAD = 40


def shown(
    text: str, spans: Sequence[Tuple[int, int]], limit: int = LIMIT
) -> Tuple[str, List[Tuple[int, int]]]:
    """``text`` as a row shows it, with ``spans`` moved to match: on one line (a run of white
    space as one space, none at the ends), at most ``limit`` characters, starting a little
    before the first span when that would lie past the end. An empty span marks nothing but
    is kept in view (where a replacement only puts in or only takes out)."""
    marked = [False] * len(text)
    for a, b in spans:
        for k in range(max(0, a), min(b, len(text))):
            marked[k] = True
    first_at = min((a for a, _b in spans), default=None)
    chars: List[str] = []
    flags: List[bool] = []
    anchor = None
    for k, (c, m) in enumerate(zip(text, marked)):
        if k == first_at:
            anchor = len(chars)
        if c.isspace():
            if not chars or chars[-1] == " ":
                if chars:
                    flags[-1] = flags[-1] or m
                continue
            c = " "
        chars.append(c)
        flags.append(m)
    while chars and chars[-1] == " ":
        chars.pop()
        flags.pop()
    if first_at is not None and anchor is None:
        anchor = len(chars)  # (at the end)
    start = 0
    if len(chars) > limit and anchor is not None:
        first = min(anchor, len(chars) - 1)
        if first >= limit - 1:
            start = max(0, first - LEAD)
    lead = "…" if start else ""
    body, flags = chars[start:], flags[start:]
    if len(lead) + len(body) > limit:
        keep = limit - 1 - len(lead)
        body, flags = body[:keep] + ["…"], flags[:keep] + [False]
    flags = [False] * len(lead) + flags
    out: List[Tuple[int, int]] = []
    for k, m in enumerate(flags):
        if m and out and out[-1][1] == k:
            out[-1] = (out[-1][0], k + 1)
        elif m:
            out.append((k, k + 1))
    return lead + "".join(body), out


def in_view(fm: QtGui.QFontMetrics, text: str, spans, width: int) -> Tuple[str, List[Tuple[int, int]]]:
    """``text`` without as much of its start as hides the first span in ``width``, and its
    spans."""
    a, b = spans[0]
    if fm.horizontalAdvance(text[:b]) <= width:
        return text, list(spans)
    cut = bisect_left(range(a), True, key=lambda k: fm.horizontalAdvance("…" + text[k:b]) <= width * 2 // 3)
    return "…" + text[cut:], [(s - cut + 1, e - cut + 1) for s, e in spans]


def colour(kind: str) -> QtGui.QColor:
    """The background of a mark of ``kind``."""
    if kind == GONE:
        c = theme.fixed("change_gone")
    elif kind == PUT:
        c = theme.fixed("change_new")
    else:
        c = theme.fixed("find_match")
    c.setAlpha(90)
    return c


class MarkedTextDelegate(QtWidgets.QStyledItemDelegate):
    """Paints a cell's text with the characters :data:`MARKS_ROLE` names on a background."""

    def paint(self, p: QtGui.QPainter, option, index) -> None:
        marks = index.data(MARKS_ROLE)
        if not marks or not marks[1]:
            return super().paint(p, option, index)
        kind, spans = marks
        opt = QtWidgets.QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text
        opt.text = ""
        widget = opt.widget
        style = widget.style() if widget is not None else QtWidgets.QApplication.style()
        style.drawControl(QtWidgets.QStyle.CE_ItemViewItem, opt, p, widget)
        rect = style.subElementRect(QtWidgets.QStyle.SE_ItemViewItemText, opt, widget)
        margin = style.pixelMetric(QtWidgets.QStyle.PM_FocusFrameHMargin, None, widget) + 1
        rect = rect.adjusted(margin, 0, -margin, 0)
        fm = QtGui.QFontMetrics(opt.font)
        text, spans = in_view(fm, text, spans, rect.width())
        selected = bool(opt.state & QtWidgets.QStyle.State_Selected)
        role = QtGui.QPalette.HighlightedText if selected else QtGui.QPalette.Text
        group = (
            QtGui.QPalette.Normal if opt.state & QtWidgets.QStyle.State_Enabled else QtGui.QPalette.Disabled
        )
        pen = opt.palette.color(group, role)
        brush = index.data(QtCore.Qt.ForegroundRole)
        if not selected and brush is not None:
            pen = QtGui.QBrush(brush).color()
        wash = colour(kind)
        pieces, last = [], 0
        for a, b in spans:
            if a > last:
                pieces.append((text[last:a], False))
            pieces.append((text[a:b], True))
            last = b
        if last < len(text):
            pieces.append((text[last:], False))
        p.save()
        p.setClipRect(rect)
        p.setFont(opt.font)
        x, right = rect.left(), rect.right() + 1
        top = rect.top() + (rect.height() - fm.height()) // 2
        for piece, mark in pieces:
            w = fm.horizontalAdvance(piece)
            cut = x + w > right
            if cut:
                piece = elided(fm, piece, QtCore.Qt.ElideRight, right - x)
                w = fm.horizontalAdvance(piece)
            if mark:
                marked = piece[:-1] if cut and piece.endswith("…") else piece
                p.fillRect(QtCore.QRect(x, top, fm.horizontalAdvance(marked), fm.height()), wash)
            p.setPen(pen)
            p.drawText(
                QtCore.QRect(x, rect.top(), w + 1, rect.height()),
                QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft,
                piece,
            )
            x += w
            if cut:
                break
        p.restore()
