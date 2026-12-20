"""Card drawing for the browser's grid view."""

from __future__ import annotations

import collections
from typing import Callable, Optional

from PySide6 import QtCore, QtGui, QtWidgets

from .. import cards
from ..style import theme as _theme
from ..style.theme import color as theme_color
from ..style.theme import fixed
from .model import BadgesRole, CardPixmapRole, EntryRole, ResolutionRole, SubtitleRole, ThumbStateRole
from .thumbs import CARD_SIZE

#: card (well) widths the size slider offers
CARD_MIN, CARD_MAX = 112, 272
#: the card well behind a library element (CtDraw's element window background)
_ELEMENT_WELL = fixed("element_well")
#: the badges on a thumbnail (the same in every theme: they sit on page art)
_BADGE = {
    "unregistered": ("Not registered", fixed("badge_amber")),
    "popup": ("!", fixed("badge_blue")),
    "shadowed": ("Hidden", fixed("badge_grey")),
}


def card_size(width: int) -> QtCore.QSize:
    """The well of a card ``width`` pixels wide (CARD_SIZE's aspect)."""
    w = max(CARD_MIN, min(CARD_MAX, int(width)))
    return QtCore.QSize(w, int(round(w * CARD_SIZE.height() / float(CARD_SIZE.width()))))


def cell_size(width: int, lines: int = 2) -> QtCore.QSize:
    """The grid cell of a card whose well is ``width`` pixels wide: the gaps around the card
    and the well (ui/cards), and the ``lines`` of text below the well (they grow with the
    text size). Every card grid (Open, File > New's templates) sizes its cells so."""
    s = card_size(width)
    frame = 2 * (_theme.px(cards.CELL_GAP) + _theme.px(cards.WELL_PAD))
    return QtCore.QSize(s.width() + frame, s.height() + frame + cards.text_height(lines))


def fold_name(name: str, prefix: str) -> str:
    """``'…' + rest`` when ``name`` starts with the scope's common ``prefix``."""
    if prefix and name.startswith(prefix) and len(name) > len(prefix):
        return "…" + name[len(prefix) :]
    return name


class CardDelegate(QtWidgets.QStyledItemDelegate):
    """Paints one thumbnail card per item (grid / IconMode list view)."""

    def __init__(self, parent=None, prefix_getter=None, width_getter: Optional[Callable[[], int]] = None):
        super().__init__(parent)
        self._prefix = prefix_getter or (lambda: "")
        self._width = width_getter or (lambda: CARD_SIZE.width())
        self._fonts_for = None  # the text size the fonts were made at
        self._fonts()
        self._scaled: "collections.OrderedDict" = collections.OrderedDict()

    def _fonts(self) -> None:
        """The card's fonts from the type scale (theme.TYPE), made again when the text
        size changed: the name (body), the second line and the badges (caption)."""
        scale = _theme.ui_scale()
        if self._fonts_for == scale:
            return
        self._fonts_for = scale
        self._name_font = _theme.font("body")
        self._sub_font = _theme.font("caption")

    def sizeHint(self, option, index) -> QtCore.QSize:  # noqa: N802 (Qt API)
        return cell_size(self._width())

    def _fit(self, pm: QtGui.QPixmap, box: QtCore.QSize) -> QtGui.QPixmap:
        """``pm`` fitted into ``box`` (down, or up at most 1.6 times), cached."""
        f = min(box.width() / float(pm.width()), box.height() / float(pm.height()), 1.6)
        if abs(f - 1.0) < 0.02:
            return pm
        k = (pm.cacheKey(), box.width(), box.height())
        hit = self._scaled.get(k)
        if hit is not None:
            self._scaled.move_to_end(k)
            return hit
        out = pm.scaled(
            max(1, int(pm.width() * f)),
            max(1, int(pm.height() * f)),
            QtCore.Qt.IgnoreAspectRatio,
            QtCore.Qt.SmoothTransformation,
        )
        self._scaled[k] = out
        while len(self._scaled) > 600:
            self._scaled.popitem(last=False)
        return out

    def paint(self, p: QtGui.QPainter, opt, index) -> None:
        e = index.data(EntryRole)
        if e is None:
            return
        self._fonts()
        r = cards.card_rect(opt.rect)
        p.save()
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        sel, hov = cards.card_state(opt)
        other = "other_install" in (index.data(BadgesRole) or [])
        cards.paint_card_frame(p, r, sel, hov, edge_role="warn" if other else "")

        box = card_size(self._width())
        pad = _theme.px(cards.WELL_PAD)
        well = QtCore.QRect(r.left() + pad, r.top() + pad, r.width() - 2 * pad, box.height())
        # a symbol / genie is drawn on CtDraw's element window white (on the dark well a
        # transparent or dark element would vanish); a page has its own colour
        kind = getattr(e, "kind", "page") if e is not None else "page"
        ground = _ELEMENT_WELL if kind in ("symbol", "genie", "supergenie") else None
        pm = index.data(CardPixmapRole)
        if isinstance(pm, QtGui.QPixmap) and not pm.isNull():
            cards.paint_well(p, well, self._fit(pm, well.size()), ground)
        elif index.data(ThumbStateRole) == "none":
            # (no preview: the well shows the whole name, the one thing left to compare by)
            cards.paint_well(p, well, None, ground)
            fm_s = QtGui.QFontMetrics(self._sub_font)
            note_h = fm_s.height() + pad
            p.setPen(theme_color("text"))
            p.setFont(self._name_font)
            p.drawText(
                well.adjusted(2 * pad, pad, -2 * pad, -note_h),
                QtCore.Qt.AlignCenter | QtCore.Qt.TextWrapAnywhere,
                getattr(e, "name", "") or "",
            )
            p.setPen(theme_color("text_dim"))
            p.setFont(self._sub_font)
            p.drawText(
                QtCore.QRect(well.left(), well.bottom() - note_h, well.width(), note_h),
                QtCore.Qt.AlignCenter,
                "No saved thumbnail",
            )
        else:
            cards.paint_well(p, well, None, ground, "…")

        # badges: top-right stack (not registered / hidden), system page top-left
        badges = index.data(BadgesRole) or []
        gap = _theme.px(3)
        x_right = well.right() - gap
        for b in ("unregistered", "shadowed"):
            if b not in badges:
                continue
            text, col = _BADGE[b]
            sz = cards.badge_size(text)
            br = QtCore.QRect(x_right - sz.width(), well.top() + gap, sz.width(), sz.height())
            cards.paint_badge(p, br, text, col)
            x_right = br.left() - gap
        if "popup" in badges:
            text, col = _BADGE["popup"]
            sz = cards.badge_size(text)
            cards.paint_badge(
                p, QtCore.QRect(well.left() + gap, well.top() + gap, sz.width(), sz.height()), text, col
            )

        # resolution chip (pages: from the template reference; templates: name)
        res = index.data(ResolutionRole) or ""
        if res:
            sz = cards.badge_size(res)
            br = QtCore.QRect(
                well.right() - gap - sz.width(), well.bottom() - sz.height() - gap, sz.width(), sz.height()
            )
            cards.paint_badge(p, br, res, fixed("chip_dark"))

        # text lines
        name = fold_name(e.name, self._prefix()) if e.kind == "page" else e.name
        tr = QtCore.QRect(
            r.left() + 2 * pad, well.bottom() + pad, r.width() - 4 * pad, r.bottom() - well.bottom() - pad
        )
        cards.paint_card_text(p, tr, name, index.data(SubtitleRole) or "", sel)
        p.restore()
