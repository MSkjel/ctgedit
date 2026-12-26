"""The three colour squares of the tool row (fill, line, text) and their picker."""

from __future__ import annotations

from typing import Callable, Dict, Optional

from PySide6 import QtCore, QtGui, QtWidgets

from .colour_picker import ColourPicker, remember_colour
from .editor import draw_styles as DS
from .segmented import SegmentedControl
from .style.theme import color, font, has_keyboard_focus, px, radius, sp

PARTS = ("fill", "line", "text")
#: what each colour is for, of new objects
NEW = {
    "fill": "Fill colour of new shapes",
    "line": "Line colour of new objects",
    "text": "Text colour of new text",
}


def title(part: str, selection: bool) -> str:
    return "%s colour of the selection" % part.capitalize() if selection else NEW[part]


def _qcolor(c: int) -> QtGui.QColor:
    return QtGui.QColor((c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF)


class ColourSwatches(QtWidgets.QToolButton):
    """Fill, line and text side by side: the selection's colours, or those new objects get.
    ``state_fn()`` gives what to show: {'fill', 'line', 'text': 0x00RRGGBB or None (they
    differ), 'no_fill', 'auto', 'selection': bool, 'can': the parts that can be set}."""

    partClicked = QtCore.Signal(str)

    #: the least width of one square's target (px at 100 %)
    PART_PX = 24

    def __init__(self, state_fn: Optional[Callable[[], Dict]] = None, parent=None):
        super().__init__(parent)
        self.setObjectName("ColourSwatches")
        self._state_fn = state_fn or (
            lambda: dict(DS.colours(None), no_fill=DS.no_fill(), auto=DS.colour_mode() == "auto")
        )
        self._hover = ""
        self._pressed = ""
        self._icon, self._mark = 28, 22
        self.setText("Colours")
        self.setMouseTracking(True)
        self.setFocusPolicy(QtCore.Qt.TabFocus)
        self.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        self.refresh()

    # -- state -----------------------------------------------------------------------
    def state(self) -> Dict:
        try:
            st = dict(self._state_fn() or {})
        except Exception:  # noqa: BLE001  # swallow-ok: no page yet, the light-page colours
            st = {}
        out = dict(zip(PARTS, DS.LIGHT_PAGE))
        out.update(no_fill=False, auto=True, selection=False, can=PARTS)
        out.update(st)
        return out

    def refresh(self) -> None:
        """The colours changed: paint them, and say them to a screen reader."""
        st = self.state()
        name = "Colours of the selection" if st["selection"] else "Colours of new objects"
        if self.accessibleName() != name:
            self.setAccessibleName(name)
        said = ", ".join("%s %s" % (p, self._value(st, p)) for p in PARTS if p in st["can"])
        if self.accessibleDescription() != said:
            self.setAccessibleDescription(said)
        self.update()

    @staticmethod
    def _value(st: Dict, part: str) -> str:
        if part == "fill" and st["no_fill"]:
            return "none"
        return "mixed" if st[part] is None else "#%06X" % (int(st[part]) & 0xFFFFFF)

    def tip(self, part: str) -> str:
        st = self.state()
        if part not in st["can"]:
            return "Nothing selected has a %s colour" % part
        text = "%s: %s" % (title(part, st["selection"]), self._value(st, part))
        if st["auto"] and not st["selection"]:
            text += ". It contrasts with the page until you pick one"
        return text

    def set_metrics(self, height: int, icon: int) -> None:
        """Its size in the tool row: as high as the big buttons, with squares nearly as big
        as their icons (``icon``)."""
        self._icon, self._mark = icon, round(icon * 0.8)
        names = max(self.fontMetrics().horizontalAdvance(p.capitalize()) for p in PARTS)
        self.setFixedSize(len(PARTS) * max(px(self.PART_PX), names + px(8), round(icon * 1.4)), height)

    # -- geometry ------------------------------------------------------------------------
    def part_rect(self, part: str) -> QtCore.QRectF:
        """The target of ``part``."""
        w = self.width() / len(PARTS)
        return QtCore.QRectF(PARTS.index(part) * w, 0, w, self.height())

    def part_at(self, pos) -> str:
        """The part under ``pos`` (widget pixels)."""
        k = int(pos.x() * len(PARTS) // max(1, self.width()))
        return PARTS[max(0, min(len(PARTS) - 1, k))]

    # -- painting -------------------------------------------------------------------------
    def paintEvent(self, _e) -> None:  # noqa: N802 -- Qt API
        st = self.state()
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        for part in PARTS:
            box = self.part_rect(part)
            can = part in st["can"]
            p.setOpacity(1.0 if can else 0.3)
            if can and self._hover == part:
                p.setPen(QtCore.Qt.NoPen)
                p.setBrush(color("hover"))
                p.drawRoundedRect(box.adjusted(1, 1, -1, -1), radius("control"), radius("control"))
            # (the square and its name stand where a big button has its icon and name)
            head = self._icon + 9
            mark = QtCore.QRectF(0, 0, self._mark, self._mark)
            mark.moveCenter(QtCore.QPointF(box.center().x(), 3 + (self._icon + 6) / 2))
            getattr(self, "_paint_" + part)(p, mark.toAlignedRect(), st)
            p.setFont(self.font())
            p.setPen(color("text"))
            under = QtCore.QRectF(box.left(), head, box.width(), box.height() - head - 3)
            p.drawText(under, QtCore.Qt.AlignCenter, part.capitalize())
        p.setOpacity(1.0)
        if has_keyboard_focus(self):
            p.setPen(QtGui.QPen(color("accent"), 2))
            p.setBrush(QtCore.Qt.NoBrush)
            p.drawRoundedRect(
                QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1), radius("control"), radius("control")
            )
        p.end()

    @staticmethod
    def _edged(p, path: QtGui.QPainterPath, value: Optional[int]) -> None:
        """``path`` in the colour, with an edge; half empty when the colours differ."""
        p.setPen(QtCore.Qt.NoPen)
        p.fillPath(path, _qcolor(value) if value is not None else color("bg"))
        if value is None:
            p.fillPath(path, QtGui.QBrush(color("text_dim"), QtCore.Qt.BDiagPattern))
        p.setPen(QtGui.QPen(color("control_edge"), 1))
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawPath(path)

    def _paint_fill(self, p, r: QtCore.QRect, st: Dict) -> None:
        path = QtGui.QPainterPath()
        path.addRect(QtCore.QRectF(r))
        if not st["no_fill"]:
            self._edged(p, path, st["fill"])
            return
        p.fillPath(path, color("bg"))
        p.setPen(QtGui.QPen(color("control_edge"), 1))
        p.drawPath(path)
        p.setPen(QtGui.QPen(color("danger"), 2))
        p.drawLine(r.bottomLeft() + QtCore.QPoint(2, -1), r.topRight() + QtCore.QPoint(-1, 2))

    def _paint_line(self, p, r: QtCore.QRect, st: Dict) -> None:
        """A frame in the line colour."""
        t = max(3.0, r.width() * 0.24)
        path = QtGui.QPainterPath()
        path.setFillRule(QtCore.Qt.OddEvenFill)
        path.addRect(QtCore.QRectF(r))
        path.addRect(QtCore.QRectF(r).adjusted(t, t, -t, -t))
        self._edged(p, path, st["line"])

    def _paint_text(self, p, r: QtCore.QRect, st: Dict) -> None:
        """An A over a bar in the text colour."""
        bar = max(4.0, r.height() * 0.28)
        f = font("body_strong")
        f.setPixelSize(max(8, round(r.height() * 0.86)))
        p.setFont(f)
        p.setPen(color("text"))
        p.drawText(QtCore.QRectF(r).adjusted(-4, -4, 4, -bar - 1), QtCore.Qt.AlignCenter, "A")
        path = QtGui.QPainterPath()
        path.addRect(QtCore.QRectF(r.left(), r.bottom() + 1 - bar, r.width(), bar))
        self._edged(p, path, st["text"])

    # -- the mouse and keys -----------------------------------------------------------------
    def mouseMoveEvent(self, e) -> None:  # noqa: N802 -- Qt API
        part = self.part_at(e.position())
        if part != self._hover:
            self._hover = part
            self.update()
        super().mouseMoveEvent(e)

    def leaveEvent(self, e) -> None:  # noqa: N802 -- Qt API
        self._hover = ""
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e) -> None:  # noqa: N802 -- Qt API
        if e.button() == QtCore.Qt.LeftButton:
            self._pressed = self.part_at(e.position())
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e) -> None:  # noqa: N802 -- Qt API
        if e.button() == QtCore.Qt.LeftButton and self._pressed:
            pressed, self._pressed = self._pressed, ""
            if self.part_at(e.position()) == pressed and self.rect().contains(e.position().toPoint()):
                self._click(pressed)
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def _click(self, part: str) -> None:
        if self.isEnabled() and part in self.state()["can"]:
            self.partClicked.emit(part)

    def keyPressEvent(self, e) -> None:  # noqa: N802 -- Qt API
        if e.key() in (QtCore.Qt.Key_Space, QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            can = self.state()["can"]
            if can:
                self._click(next(p for p in PARTS if p in can))  # (the picker changes to the others)
            e.accept()
            return
        super().keyPressEvent(e)

    def event(self, e) -> bool:  # noqa: D102 -- Qt API
        if e.type() == QtCore.QEvent.ToolTip:
            QtWidgets.QToolTip.showText(e.globalPos(), self.tip(self.part_at(e.pos())), self)
            return True
        if e.type() in (QtCore.QEvent.FocusIn, QtCore.QEvent.FocusOut):
            self.update()
        return super().event(e)


class PartColourPicker(ColourPicker):
    """The colour picker for the fill, line or text colour (three buttons change which) of
    new objects or of the selection. ``state``: what the squares show. ``chosen(part,
    colour)`` after a pick, ``noFillToggled(bool)``, ``swapped()``, ``autoToggled(bool)``."""

    chosen = QtCore.Signal(str, int)
    noFillToggled = QtCore.Signal(bool)
    swapped = QtCore.Signal()
    autoToggled = QtCore.Signal(bool)

    def __init__(self, target: str, state: Dict, parent=None):
        self._state = dict(state)
        self._selection = bool(state.get("selection"))
        can = state.get("can", PARTS)
        self._target = target if target in can else "fill"
        super().__init__(self._pair(), parent, title=self._title(), flash=False, transparent=False)
        lay = self.layout()
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(sp(0))
        self.targets = SegmentedControl(self, accessible_name="Colour to set")
        for key in PARTS:
            chip = QtGui.QIcon(_chip(self._state.get(key) or 0))
            self.targets.add_segment(key, key.capitalize(), chip, title(key, self._selection))
            self.targets.set_segment_enabled(key, key in can)
        self.targets.set_current(self._target, emit=False)
        self.targets.changed.connect(self.set_target)
        row.addWidget(self.targets)
        row.addStretch(1)
        lay.insertLayout(1, row)
        extras = QtWidgets.QHBoxLayout()
        self.no_fill = QtWidgets.QCheckBox("No fill", self)
        self.no_fill.setToolTip("Draw the shapes hollow")
        self.no_fill.setChecked(bool(state.get("no_fill")))
        self.no_fill.toggled.connect(lambda on: self._done(self.noFillToggled, bool(on)))
        extras.addWidget(self.no_fill)
        self.swap = QtWidgets.QPushButton("Swap Fill and Line", self)
        self.swap.clicked.connect(lambda _=False: self._done(self.swapped))
        self.swap.setVisible("fill" in can)
        extras.addWidget(self.swap)
        self.auto = QtWidgets.QCheckBox("Contrast with the page", self)
        self.auto.setToolTip("Dark lines and text on a light page, light ones on a dark page")
        self.auto.setChecked(bool(state.get("auto")))
        self.auto.toggled.connect(lambda on: self._done(self.autoToggled, bool(on)))
        self.auto.setVisible(not self._selection)
        extras.addWidget(self.auto)
        extras.addStretch(1)
        lay.addLayout(extras)
        self._sync_target()

    def _pair(self) -> tuple:
        c = int(self._state.get(self._target) or 0) & 0xFFFFFF
        return (c, c)

    def _title(self) -> str:
        return title(self._target, self._selection)

    def target(self) -> str:
        return self._target

    def set_target(self, target: str) -> None:
        """Set the fill, the line or the text colour (the title and the choice follow)."""
        if target not in PARTS:
            return
        self._target = target
        self._sync_target()

    def _sync_target(self) -> None:
        self._current = self._pair()
        self.head.setText(self._title())
        self.grid.set_selected(self._palette.index_of(*self._current))
        self._show_value(self._current)
        self.targets.set_current(self._target, emit=False)
        self.no_fill.setVisible(self._target == "fill")

    def pick_pair(self, on: int, off=None) -> bool:
        c = int(on) & 0xFFFFFF
        if not self._allowed_pair((c, c)):
            return False
        self.result = (c, c)
        remember_colour(c)
        self._done(self.chosen, self._target, c)
        return True

    def _done(self, signal, *args) -> None:
        signal.emit(*args)
        self._close()


def _chip(colour: int, size: int = 12) -> QtGui.QPixmap:
    from .colour_picker import swatch_pixmap

    c = int(colour) & 0xFFFFFF
    return swatch_pixmap(c, c, size, size)
