"""One row of buttons that always fits: what has no room goes into a menu."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, Dict, List, Optional, Sequence

from PySide6 import QtCore, QtGui, QtWidgets

from .command_buttons import RowButton, fill_menu, overflow_button
from .style.theme import color, px, sp

#: how a button shows: its icon and name, its icon, or only in the overflow menu
NAMED, ICON, MENU = "named", "icon", "menu"


@dataclass(frozen=True)
class Slot:
    """A place in the row as the layout sees it: its widths (px) and when it gives way. The
    highest ``unname`` loses its name first (slots of the same number together, 0: it never
    shows one), the highest ``leave`` goes into the menu first (0: it always stays).
    ``group``: a slot of another group than the one before it stands a gap apart."""

    named: int
    icon: int
    leave: int = 0
    unname: int = 0
    group: int = 0

    def width(self, state: str) -> int:
        return self.named if state == NAMED else self.icon


def starts(slots: Sequence[Slot], states: Sequence[str]) -> List[bool]:
    """Which slots start a new group on the row (what is in the menu counts as gone)."""
    out, before = [], None
    for s, st in zip(slots, states):
        out.append(st != MENU and before is not None and before != s.group)
        if st != MENU:
            before = s.group
    return out


def row_width(slots: Sequence[Slot], states: Sequence[str], gap: int = 0) -> int:
    """What the slots take on the row, ``gap`` px between two groups."""
    return gap * sum(starts(slots, states)) + sum(s.width(t) for s, t in zip(slots, states) if t != MENU)


def fit(slots: Sequence[Slot], room: int, more: int = 0, gap: int = 0) -> List[str]:
    """The state of each slot in ``room`` px: names go first, then whole buttons. ``more`` =
    the width of the menu button that shows once a slot is in the menu."""
    states = [NAMED if s.unname else ICON for s in slots]

    def width() -> int:
        return row_width(slots, states, gap) + (more if MENU in states else 0)

    for rank in sorted({s.unname for s in slots if s.unname}, reverse=True):
        if width() <= room:
            return states
        states = [ICON if s.unname == rank else st for s, st in zip(slots, states)]
    for k in sorted((k for k, s in enumerate(slots) if s.leave), key=lambda k: -slots[k].leave):
        if width() <= room:
            break
        states[k] = MENU
    return states


class _Place:
    """A widget of the row, with what the overflow menu lists for it."""

    def __init__(self, widget, leave, unname, title, entries_fn, wanted, group):
        self.widget = widget
        self.leave = leave
        self.unname = unname
        self.title = title
        self.entries_fn = entries_fn
        self.wanted = wanted
        self.group = group
        self.state = MENU
        self.gap = False  # a gap and a line before it

    def shown(self) -> bool:
        return self.state != MENU


class OverflowRow(QtWidgets.QWidget):
    """Buttons from the left, and others against the right edge that may come and go
    (``wanted``). Nothing is ever cut off: a button that does not fit is listed in the '…'
    menu of its side.

    The left side takes no notice of which buttons are at the right, so it never moves when
    they change: it keeps its names only where the whole right side fits beside them too.

    The row is one Tab stop: the arrow keys, Home and End go from button to button, Down
    opens a menu and Esc leaves the row (``left`` is emitted)."""

    left = QtCore.Signal()

    #: the gap between two groups (px at 100 %), the line in its middle
    GROUP_GAP = 13

    def __init__(self, name: str, parent=None, reserve: int = 0):
        """``name``: the row's accessible name. ``reserve``: the left side leaves room for the
        right side's buttons up to this ``leave``, there or not."""
        super().__init__(parent)
        self.setAccessibleName(name)
        self.reserve = reserve
        self._sides: Dict[str, List[_Place]] = {"left": [], "right": []}
        self._group: Dict[str, int] = {"left": 0, "right": 0}
        self._more: Dict[str, QtWidgets.QToolButton] = {}
        for side in self._sides:
            b = overflow_button("More commands", lambda s=side: self.overflow_entries(s), self)
            b.hide()
            self._more[side] = b
            self._watch(b)
        #: the sides whose menu is always there, with what it lists besides
        self._always: Dict[str, Callable[[], list]] = {}
        self._height, self._icon = 28, 16
        self._pad = 4
        self._widths: Dict[int, tuple] = {}
        self._stop: Optional[QtWidgets.QWidget] = None
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)

    # -- building ------------------------------------------------------------------------
    def add(
        self,
        widget: QtWidgets.QWidget,
        *,
        side: str = "left",
        leave: int = 0,
        unname: int = 0,
        title: str = "",
        entries: Optional[Callable[[], list]] = None,
        wanted: Optional[Callable[[], bool]] = None,
    ):
        """``widget`` at the end of ``side`` (its ``leave`` and ``unname``: :class:`Slot`).
        ``title`` and ``entries``: the overflow menu's submenu of a widget with several
        commands (default: a button's label and commands). ``wanted``: whether it applies
        now (:meth:`refresh`); default always."""
        if title == "" and isinstance(widget, RowButton):
            title = widget.label()
        if entries is None and isinstance(widget, RowButton):
            entries = widget.commands
        wanted = wanted or (lambda: True)
        p = _Place(widget, leave, unname, title, entries or (lambda: []), wanted, self._group[side])
        self._sides[side].append(p)
        widget.setParent(self)
        widget.hide()
        self._size(widget)
        self._watch(widget)
        return widget

    def add_group(self, side: str = "left") -> None:
        """The next button of ``side`` starts a new group (a line before it)."""
        self._group[side] += 1

    def keep_menu(self, side: str, tip: str, entries_fn: Callable[[], list]) -> None:
        """The '…' button of ``side`` is always there: after what has no room it lists
        ``entries_fn()``, the commands with no button of their own."""
        self._always[side] = entries_fn
        self._more[side].setToolTip(tip)
        self._more[side].setAccessibleName(tip)

    def set_metrics(self, height: int, icon: int, pad: int) -> None:
        """The buttons' height, their icons and the row's margin above and below (px)."""
        self._height, self._icon, self._pad = height, icon, pad
        for w in self._all_widgets():
            self._size(w)
        self.setFixedHeight(height + 2 * pad)
        self.contents_changed()

    def _size(self, w: QtWidgets.QWidget) -> None:
        fn = getattr(w, "set_metrics", None)
        if fn is not None:
            fn(self._height, self._icon)

    def _all_widgets(self) -> list:
        return [p.widget for side in self._sides.values() for p in side] + list(self._more.values())

    # -- the layout ----------------------------------------------------------------------
    def contents_changed(self) -> None:
        """A width changed (the theme, the text size, a name): measure and lay out again."""
        self._widths.clear()
        self.refresh()

    def refresh(self) -> None:
        """Lay the row out for its width and for what is wanted now."""
        if self.width() > 0:
            self._place_all()

    def _measure(self, p: _Place) -> tuple:
        """(width with the name, width of the icon) of ``p``'s widget."""
        got = self._widths.get(id(p))
        if got is None:
            w = p.widget
            if isinstance(w, RowButton):
                was = w.named()
                both = []
                for on in (True, False):
                    w.set_named(on)
                    w.ensurePolished()
                    both.append(max(w.minimumWidth(), w.sizeHint().width()))
                w.set_named(was)
                got = tuple(both)
            else:
                n = max(w.minimumWidth(), w.sizeHint().width())
                got = (n, n)
            self._widths[id(p)] = got
        return got

    def _slots(self, places: Sequence[_Place]) -> List[Slot]:
        return [Slot(*self._measure(p), p.leave, p.unname, p.group) for p in places]

    def _more_width(self) -> int:
        return self._height + sp(0)

    def _spill_width(self, side: str) -> int:
        """The width the first button that goes into the menu of ``side`` costs."""
        return 0 if side in self._always else self._more_width()

    def named_from(self) -> int:
        """The width from which the left side shows its names: they and every button of the
        right side, as icons, fit."""
        gap = px(self.GROUP_GAP)
        lefts, rights = (self._slots(self._sides[k]) for k in ("left", "right"))
        total = 2 * sp(2) + len(self._always) * self._more_width()
        total += row_width(lefts, [NAMED if s.unname else ICON for s in lefts], gap)
        return total + (gap + row_width(rights, [ICON] * len(rights), gap) if rights else 0)

    def _place_all(self) -> None:
        held = self._stop_has_focus()  # (hiding the button loses it)
        room = self.width() - 2 * sp(2)
        lefts, rights = self._sides["left"], [p for p in self._sides["right"] if p.wanted()]
        slots, more, gap = self._slots(lefts), self._more_width(), px(self.GROUP_GAP)
        room -= len(self._always) * more
        if not self._sides["right"] or self.width() >= self.named_from():
            states = fit(slots, room, self._spill_width("left"), gap)
        else:
            # (icons, beside at least the right side's commands used most)
            keep = [p for p in self._sides["right"] if p.leave <= self.reserve]
            least = sum(s.icon for s in self._slots(keep)) + more + gap
            bare = [replace(s, named=s.icon, unname=0) for s in slots]
            states = fit(bare, room - least, self._spill_width("left"), gap)
        used = self._apply("left", lefts, slots, states)
        slots = self._slots(rights)
        states = fit(slots, room - used - gap, self._spill_width("right"), gap)
        self._apply("right", rights, slots, states)
        self._pick_tab_stop()
        if held and not self._stop_has_focus():
            self.focus_row()
        self.update()

    def _apply(self, side: str, places, slots, states) -> int:
        """Put the widgets of ``side`` where they go; the width it takes (without a '…'
        button that is always there)."""
        for p in self._sides[side]:
            p.state = MENU
        spill = MENU in states or side in self._always
        gap = px(self.GROUP_GAP)
        total = row_width(slots, states, gap) + (self._more_width() if spill else 0)
        x = sp(2) if side == "left" else self.width() - sp(2) - total
        y = (self.height() - self._height) // 2
        for p, s, state, new in zip(places, slots, states, starts(slots, states)):
            p.state, p.gap = state, new
            if state == MENU:
                continue
            if isinstance(p.widget, RowButton):
                p.widget.set_named(state == NAMED)
            x += gap if new else 0
            p.widget.setGeometry(x, y, s.width(state), self._height)
            x += s.width(state)
        b = self._more[side]
        if spill:
            b.setGeometry(x + sp(0), y, self._height, self._height)
        b.setVisible(spill)
        for p in self._sides[side]:
            p.widget.setVisible(p.shown())
        return total - (self._more_width() if side in self._always else 0)

    def resizeEvent(self, e) -> None:  # noqa: N802 -- Qt naming
        super().resizeEvent(e)
        self.refresh()

    def showEvent(self, e) -> None:  # noqa: N802 -- Qt naming
        super().showEvent(e)
        self.contents_changed()  # (measured with the stylesheet of the window it is in)

    def _theme_changed(self) -> None:
        self.contents_changed()

    def sizeHint(self) -> QtCore.QSize:  # noqa: N802 -- Qt naming
        # (small: a tool bar gives the row all of its width, and would push a row that asks
        # for more than that into the bar's own overflow)
        return self.minimumSizeHint()

    def minimumSizeHint(self) -> QtCore.QSize:  # noqa: N802 -- Qt naming
        return QtCore.QSize(4 * self._height, self._height + 2 * self._pad)

    def paintEvent(self, e) -> None:  # noqa: N802 -- Qt naming
        super().paintEvent(e)
        p = QtGui.QPainter(self)
        p.setPen(QtGui.QPen(color("border"), 1))
        inset = self._pad + px(5)
        for q in self._sides["left"] + self._sides["right"]:
            if q.shown() and q.gap:
                x = q.widget.x() - px(self.GROUP_GAP) // 2 - 1
                p.drawLine(x, inset, x, self.height() - inset)
        p.end()

    # -- the overflow menus ----------------------------------------------------------------
    def overflow_entries(self, side: str) -> list:
        """What the '…' menu of ``side`` lists: the wanted buttons that have no room, a
        button with several commands as a submenu."""
        out: list = []
        group = None
        for p in self._sides[side]:
            if p.shown() or not p.wanted():
                continue
            entries = [e for e in p.entries_fn() if e is None or not _is_dead(e)]
            if out and group is not None and group != p.group:
                out.append(None)
            group = p.group
            if len(entries) == 1:
                out.append(entries[0])
            elif entries:
                out.append(self._submenu(p, entries))
        extra = self._always[side]() if side in self._always else []
        return out + ([None] if out and extra else []) + extra

    def _submenu(self, p: _Place, entries: list) -> QtWidgets.QMenu:
        old = getattr(p, "menu", None)
        if old is not None:
            old.deleteLater()
        m = p.menu = QtWidgets.QMenu(p.title, self)
        if isinstance(p.widget, QtWidgets.QToolButton) and not p.widget.icon().isNull():
            m.setIcon(p.widget.icon())
        fill_menu(m, entries)
        return m

    def shown_widgets(self, side: str = "") -> list:
        """The widgets on the row now, in order (of one side, or both)."""
        sides = [side] if side else ["left", "right"]
        out = []
        for s in sides:
            out += [p.widget for p in self._sides[s] if p.shown()]
            if not self._more[s].isHidden():
                out.append(self._more[s])
        return out

    def more_button(self, side: str = "left") -> QtWidgets.QToolButton:
        return self._more[side]

    # -- the keyboard ----------------------------------------------------------------------
    def _watch(self, w: QtWidgets.QWidget) -> None:
        w.setFocusPolicy(QtCore.Qt.NoFocus)
        w.installEventFilter(self)

    def _stops(self) -> list:
        return [w for w in self.shown_widgets() if w.isEnabled()]

    def _pick_tab_stop(self, to: Optional[QtWidgets.QWidget] = None) -> None:
        """Tab reaches the button used last (``to``), else the first one."""
        stops = self._stops()
        want = to if to is not None else self._stop
        if want not in stops:
            want = stops[0] if stops else None
        for w in self._all_widgets():
            policy = QtCore.Qt.TabFocus if w is want else QtCore.Qt.NoFocus
            if w.focusPolicy() != policy:
                w.setFocusPolicy(policy)
        self._stop = want

    def _stop_has_focus(self) -> bool:
        return self._stop is not None and self._stop.hasFocus()

    def focusNextPrevChild(self, forward: bool) -> bool:  # noqa: N802 -- Qt naming
        # (Qt asks this too when the button with the focus is greyed: stay on the row)
        if self._stop_has_focus() and not self._stop.isEnabled() and self._stops():
            self.focus_row()
            return True
        return super().focusNextPrevChild(forward)

    def focus_row(self) -> None:
        """Put the keyboard on the row."""
        self._pick_tab_stop()
        if self._stop is not None:
            self._stop.setFocus(QtCore.Qt.TabFocusReason)

    def _move(self, w: QtWidgets.QWidget, key) -> None:
        stops = self._stops()
        if w not in stops:
            return
        k = stops.index(w)
        at = {
            QtCore.Qt.Key_Left: k - 1,
            QtCore.Qt.Key_Right: k + 1,
            QtCore.Qt.Key_Home: 0,
            QtCore.Qt.Key_End: len(stops) - 1,
        }[key] % len(stops)
        self._pick_tab_stop(stops[at])
        stops[at].setFocus(QtCore.Qt.TabFocusReason)

    def eventFilter(self, obj, ev) -> bool:  # noqa: N802 -- Qt naming
        t = ev.type()
        if t == QtCore.QEvent.Type.KeyPress:
            key = ev.key()
            plain = not (ev.modifiers() & ~(QtCore.Qt.KeypadModifier | QtCore.Qt.AltModifier))
            if key in (QtCore.Qt.Key_Left, QtCore.Qt.Key_Right, QtCore.Qt.Key_Home, QtCore.Qt.Key_End):
                self._move(obj, key)
                return True
            if key == QtCore.Qt.Key_Down and plain:
                if isinstance(obj, QtWidgets.QToolButton) and obj.menu() is not None:
                    obj.showMenu()
                return True
            if key == QtCore.Qt.Key_Up:
                return True
            if key == QtCore.Qt.Key_Escape:
                self.left.emit()
                return True
        elif t == QtCore.QEvent.Type.EnabledChange and obj is self._stop:
            QtCore.QTimer.singleShot(0, self, self._pick_tab_stop)
        return False


class RowBar(QtWidgets.QToolBar):
    """A fixed tool bar that is one :class:`OverflowRow`. ``metrics()``: the buttons' height,
    their icons and the margin above and below (px), again after each theme change."""

    def __init__(self, title: str, name: str, row: OverflowRow, metrics: Callable[[], tuple], parent=None):
        super().__init__(title, parent)
        self.setObjectName(name)
        self.setMovable(False)
        self.setFloatable(False)
        self.setContextMenuPolicy(QtCore.Qt.PreventContextMenu)
        self.toggleViewAction().setVisible(False)
        self.setProperty("rowBar", True)
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.row = row
        self._metrics = metrics
        self.addWidget(row)
        self._theme_changed()

    def _theme_changed(self) -> None:
        self.row.set_metrics(*self._metrics())


def _is_dead(e) -> bool:
    """A command no menu shows (an old object kind with its setting off)."""
    return isinstance(e, QtGui.QAction) and not e.isVisible()


def any_enabled(actions) -> bool:
    """One of ``actions`` can run now: its button applies to what is selected."""
    return any(isinstance(a, QtGui.QAction) and a.isEnabled() and a.isVisible() for a in actions)
