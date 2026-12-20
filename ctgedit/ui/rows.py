"""The one list row of a name, a dim note and a right-aligned count (projects, libraries,
history steps), and the item roles it reads."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from .elide import elided
from .style import theme

#: the row's name (else the DisplayRole text)
LabelRole = QtCore.Qt.UserRole + 21
#: how the name is drawn: '' (text), 'warn', 'dim', 'section' (a group's heading), 'empty'
StyleRole = QtCore.Qt.UserRole + 22
#: the dim note after the name ('included by A, B', '12:04')
NoteRole = QtCore.Qt.UserRole + 24
#: the dim count at the right end (a number or a short text)
CountRole = QtCore.Qt.UserRole + 25


class NoteRowDelegate(QtWidgets.QStyledItemDelegate):
    """Paints a row as its name (:data:`LabelRole`), a dim note (:data:`NoteRole`) and a
    right-aligned dim count (:data:`CountRole`); :data:`StyleRole` colours the name. The
    background, selection, hover, icon and check box are the style's. The name is cut in
    the middle only when it does not fit; the note goes first. The row height follows the
    text size and Settings > Appearance > Density (theme.row_height)."""

    #: the gap between the name and the note, and before the count (px at 100 %)
    GAP = 8

    def sizeHint(self, option, index) -> QtCore.QSize:  # noqa: N802 (Qt API)
        s = super().sizeHint(option, index)
        return QtCore.QSize(s.width(), max(s.height(), theme.row_height()))

    def paint(self, p: QtGui.QPainter, opt, index) -> None:
        o = QtWidgets.QStyleOptionViewItem(opt)
        self.initStyleOption(o, index)
        widget = o.widget
        style = widget.style() if widget is not None else QtWidgets.QApplication.style()
        o.text = ""
        style.drawControl(QtWidgets.QStyle.CE_ItemViewItem, o, p, widget)
        r = style.subElementRect(QtWidgets.QStyle.SE_ItemViewItemText, o, widget)
        r = r.adjusted(theme.sp(0), 0, -theme.sp(1), 0)
        label = str(index.data(LabelRole) or index.data(QtCore.Qt.DisplayRole) or "")
        note = str(index.data(NoteRole) or "")
        count = index.data(CountRole)
        st = index.data(StyleRole) or ""
        sel = bool(o.state & QtWidgets.QStyle.State_Selected)
        dim = theme.dim_colour(sel)
        if sel:
            fg = theme.color("sel_text")
        elif st == "warn":
            fg = theme.color("warn")
        elif st in ("dim", "section", "empty") or not (o.state & QtWidgets.QStyle.State_Enabled):
            fg = theme.color("text_dim")
        else:
            fg = theme.color("text")
        gap = theme.px(self.GAP)
        p.save()
        p.setFont(o.font)
        fm = QtGui.QFontMetrics(o.font)
        right = r.right()
        if count is not None and str(count) != "":
            ct = str(count)
            cw = fm.horizontalAdvance(ct)
            p.setPen(dim)
            p.drawText(
                QtCore.QRect(right - cw, r.top(), cw, r.height()),
                QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter,
                ct,
            )
            right -= cw + gap
        avail = max(10, right - r.left())
        name_w = min(fm.horizontalAdvance(label) + 2, avail)  # (a scale over 100 %: fractions)
        p.setPen(fg)
        p.drawText(
            QtCore.QRect(r.left(), r.top(), name_w, r.height()),
            QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter,
            elided(fm, label, QtCore.Qt.ElideMiddle, name_w),
        )
        if note and avail - name_w > theme.px(24):
            nx = r.left() + name_w + gap
            nw = right - nx
            p.setPen(dim)
            p.drawText(
                QtCore.QRect(nx, r.top(), nw, r.height()),
                QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter,
                elided(fm, note, QtCore.Qt.ElideRight, nw),
            )
        p.restore()
