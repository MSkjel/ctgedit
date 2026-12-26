"""The one card look of the thumbnail grids (File > Open and Save As, the Library panel,
File > New): the frame, the well, the badges and the two text lines.

A grid's delegate keeps its own layout (where the well, the star or a badge sits) and
draws every part through these painters, so the cards look the same everywhere: one
radius, one hover, one selection edge, one badge font."""

from __future__ import annotations

from typing import NamedTuple, Optional

from PySide6 import QtCore, QtGui, QtWidgets

from .elide import elided, fit_name
from .style import theme

#: the inset of the card in its grid cell, and of the well in the card (px at 100 %)
CELL_GAP = 4
WELL_PAD = 4
#: the selection edge's width (px) and a plain edge's
SELECTED_EDGE, PLAIN_EDGE = 1.6, 1.0


class CardFonts(NamedTuple):
    name: QtGui.QFont  # the name line (body)
    sub: QtGui.QFont  # the second line (caption)
    badge: QtGui.QFont  # badges and chips on the well (caption, bold)


_FONTS: dict = {}


def card_fonts() -> CardFonts:
    """The card fonts at the current text size (made once per size)."""
    key = theme.ui_scale()
    f = _FONTS.get(key)
    if f is None:
        f = _FONTS[key] = CardFonts(theme.font("body"), theme.font("caption"), theme.font("caption_strong"))
        if len(_FONTS) > 8:
            _FONTS.pop(next(iter(_FONTS)))
    return f


def card_state(opt) -> tuple:
    """(selected, hovered) of a delegate's style option."""
    sel = bool(opt.state & QtWidgets.QStyle.State_Selected)
    hov = bool(opt.state & QtWidgets.QStyle.State_MouseOver)
    return sel, hov


def card_rect(cell: QtCore.QRect) -> QtCore.QRect:
    """The card inside its grid cell (the gap between cards)."""
    g = theme.px(CELL_GAP)
    return QtCore.QRect(cell).adjusted(g, g, -g, -g)


def paint_card_frame(
    p: QtGui.QPainter, rect: QtCore.QRect, selected: bool, hovered: bool, edge_role: str = ""
) -> None:
    """The card's ground and edge: the card colour, the hover colour under the pointer, the
    selection colour with an accent edge when selected; ``edge_role`` = a theme role for a
    plain card's edge ('warn': a page of another install)."""
    if selected:
        pen = QtGui.QPen(theme.color("accent"), SELECTED_EDGE)
        fill = theme.color("selection")
    else:
        pen = QtGui.QPen(theme.color(edge_role or ("control_edge" if hovered else "border")), PLAIN_EDGE)
        fill = theme.color("hover" if hovered else "card")
    p.setPen(pen)
    p.setBrush(fill)
    r = theme.radius("surface")
    p.drawRoundedRect(QtCore.QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5), r, r)


def paint_well(
    p: QtGui.QPainter,
    well: QtCore.QRect,
    pixmap: Optional[QtGui.QPixmap] = None,
    ground: Optional[QtGui.QColor] = None,
    empty_text: str = "",
) -> None:
    """The thumbnail well: ``ground`` (default: the theme's deep colour; a library element
    is drawn on theme.fixed('element_well')), the ``pixmap`` centred (already fitted), else
    ``empty_text`` ('No preview', '…') in a colour that reads on the ground."""
    g = QtGui.QColor(ground) if ground is not None else theme.color("deep")
    r = theme.radius("control")
    p.setPen(QtGui.QPen(theme.color("border"), 1))
    p.setBrush(g)
    p.drawRoundedRect(QtCore.QRectF(well).adjusted(0.5, 0.5, -0.5, -0.5), r, r)
    if pixmap is not None and not pixmap.isNull():
        dpr = pixmap.devicePixelRatio() or 1.0
        w, h = int(pixmap.width() / dpr), int(pixmap.height() / dpr)
        p.drawPixmap(well.left() + (well.width() - w) // 2, well.top() + (well.height() - h) // 2, pixmap)
        return
    if empty_text:
        p.setFont(card_fonts().sub)
        light = theme.contrast(g, theme.fixed("well_text")) >= 4.5
        p.setPen(theme.fixed("well_text") if light else theme.color("text_dim"))
        p.drawText(well, QtCore.Qt.AlignCenter | QtCore.Qt.TextWordWrap, empty_text)


def badge_size(text: str) -> QtCore.QSize:
    """The size of a badge reading ``text``."""
    fm = QtGui.QFontMetrics(card_fonts().badge)
    h = max(theme.px(15), fm.height() + 2)
    return QtCore.QSize(max(h, fm.horizontalAdvance(text) + theme.px(10)), h)


def paint_badge(p: QtGui.QPainter, rect: QtCore.QRect, text: str, fill: QtGui.QColor) -> None:
    """A badge on the well ('Hidden', 'Not registered', a resolution): ``fill`` (a
    theme.fixed colour: it sits on page art), white bold caption text, the 'control'
    radius. ``rect`` from :func:`badge_size`."""
    r = theme.radius("control")
    p.setPen(QtCore.Qt.NoPen)
    p.setBrush(fill)
    p.drawRoundedRect(QtCore.QRectF(rect), r, r)
    p.setFont(card_fonts().badge)
    p.setPen(theme.fixed("badge_text"))
    p.drawText(rect, QtCore.Qt.AlignCenter, text)


def text_height(lines: int = 2) -> int:
    """The height of a card's text below the well: the name line, and the second line when
    ``lines`` is 2."""
    f = card_fonts()
    h = QtGui.QFontMetrics(f.name).height() + 2
    if lines > 1:
        h += QtGui.QFontMetrics(f.sub).height() + 2
    return h + theme.px(WELL_PAD)


def paint_card_text(
    p: QtGui.QPainter, rect: QtCore.QRect, name: str, sub: str = "", selected: bool = False, start: str = ""
) -> None:
    """The name (elide.fit_name; ``start``: the start the cards' names share) and the dim
    second line (cut at its end) in ``rect``, the area below the well."""
    f = card_fonts()
    fm = QtGui.QFontMetrics(f.name)
    nr = QtCore.QRect(rect.left(), rect.top(), rect.width(), fm.height() + 2)
    p.setFont(f.name)
    p.setPen(theme.color("sel_text" if selected else "text"))
    p.drawText(nr, QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, fit_name(fm, name, nr.width(), start))
    if sub:
        fm2 = QtGui.QFontMetrics(f.sub)
        sr = QtCore.QRect(rect.left(), nr.bottom() + 1, rect.width(), fm2.height() + 2)
        p.setFont(f.sub)
        p.setPen(theme.dim_colour(selected))
        p.drawText(
            sr,
            QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter,
            elided(fm2, sub, QtCore.Qt.ElideRight, sr.width()),
        )


from ..infra import caches as _caches  # noqa: E402

_caches.register("cards.fonts", _FONTS, on=("tests",))
