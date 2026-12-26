"""One row of buttons that always fits: what has no room goes into a menu."""

from __future__ import annotations

from dataclasses import dataclass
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


def named_states(slots: Sequence[Slot], room: int, gap: int = 0) -> List[str]:
    """Which slots show their name in ``room`` px; every slot is on the row."""
    states = [NAMED if s.unname else ICON for s in slots]
    for rank in sorted({s.unname for s in slots if s.unname}, reverse=True):
        if row_width(slots, states, gap) <= room:
            break
        states = [ICON if s.unname == rank else st for s, st in zip(slots, states)]
    return states


def fit(slots: Sequence[Slot], room: int, more: int = 0, gap: int = 0) -> List[str]:
    """The state of each slot in ``room`` px: names go first, then whole buttons. ``more`` =
    the width of the menu button that shows once a slot is in the menu."""
    states = named_states(slots, room, gap)

    def width() -> int:
        return row_width(slots, states, gap) + (more if MENU in states else 0)

    for k in sorted((k for k, s in enumerate(slots) if s.leave), key=lambda k: -slots[k].leave):
        if width() <= room:
            break
        states[k] = MENU
    return states


class ButtonRow(QtWidgets.QWidget):
    """Buttons beside each other that always fit: what has no room is in the '…' menu at the
    end. How they are laid out: :class:`OverflowRow`, ``tool_band.ToolBand``.

    It is one Tab stop: the arrow keys, Home and End go from button to button, Down opens a
    menu and Esc leaves the row (``left`` is emitted)."""

    left = QtCore.Signal()

    #: the gap between two groups (px at 100 %), the line in its middle
    GROUP_GAP = 13

    def __init__(self, name: str, parent=None):
        """``name``: the row's accessible name."""
        super().__init__(parent)
        self.setAccessibleName(name)
        self._more = overflow_button("More commands", self.overflow_entries, self)
        self._more.hide()
        self._height, self._icon, self._pad = 28, 16, 4
        #: where a line stands between two groups (x)
        self._lines: List[int] = []
        self._stop: Optional[QtWidgets.QWidget] = None
        self._watch(self._more)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)

    # -- what a row says of itself ---------------------------------------------------------
    def _lay_out(self) -> None:
        """Put the buttons where they go in this width."""
        raise NotImplementedError

    def _size_all(self) -> None:
        """Give every button its height and icon."""
        raise NotImplementedError

    def _all_widgets(self) -> list:
        raise NotImplementedError

    def shown_widgets(self) -> list:
        """The widgets on the row now, in order."""
        raise NotImplementedError

    def overflow_entries(self) -> list:
        """What the '…' menu lists."""
        raise NotImplementedError

    # -- the size ----------------------------------------------------------------------------
    def set_metrics(self, height: int, icon: int, pad: int) -> None:
        """The buttons' height, their icons and the row's margin above and below (px)."""
        self._height, self._icon, self._pad = height, icon, pad
        self._size_all()
        self._more.set_metrics(height, icon)
        self.setFixedHeight(self._inner_height() + 2 * pad)
        self.contents_changed()

    def _inner_height(self) -> int:
        return self._height

    def contents_changed(self) -> None:
        """A width changed (the theme, the text size, a name): measure and lay out again."""
        self.refresh()

    def refresh(self) -> None:
        """Lay the row out for its width."""
        if self.width() <= 0:
            return
        held = self._stop_has_focus()  # (hiding the button loses it)
        self._lay_out()
        self._pick_tab_stop()
        if held and not self._stop_has_focus():
            self.focus_row()
        self.update()

    def _more_width(self) -> int:
        return self._height + sp(0)

    def _place_more(self, x: int, on: bool) -> None:
        """The '…' button at ``x``, when something is in its menu."""
        if on:
            self._more.setGeometry(x + sp(0), (self.height() - self._height) // 2, self._height, self._height)
        self._more.setVisible(on)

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
        return QtCore.QSize(4 * self._height, self._inner_height() + 2 * self._pad)

    def paintEvent(self, e) -> None:  # noqa: N802 -- Qt naming
        super().paintEvent(e)
        p = QtGui.QPainter(self)
        p.setPen(QtGui.QPen(color("border"), 1))
        inset = self._pad + px(5)
        for x in self._lines:
            p.drawLine(x, inset, x, self.height() - inset)
        p.end()

    def more_button(self) -> QtWidgets.QToolButton:
        return self._more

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
        for w in self._all_widgets() + [self._more]:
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

    def _step(self, w: QtWidgets.QWidget, key) -> Optional[QtWidgets.QWidget]:
        """The button ``key`` goes to from ``w``; None: it stays."""
        stops = self._stops()
        if w not in stops:
            return None
        k = stops.index(w)
        at = {
            QtCore.Qt.Key_Left: k - 1,
            QtCore.Qt.Key_Right: k + 1,
            QtCore.Qt.Key_Home: 0,
            QtCore.Qt.Key_End: len(stops) - 1,
        }.get(key)
        return None if at is None else stops[at % len(stops)]

    def eventFilter(self, obj, ev) -> bool:  # noqa: N802 -- Qt naming
        t = ev.type()
        if t == QtCore.QEvent.Type.KeyPress:
            key = ev.key()
            if key == QtCore.Qt.Key_Escape:
                self.left.emit()
                return True
            if key in _MOVES:
                alt = bool(ev.modifiers() & QtCore.Qt.AltModifier)
                to = None if alt else self._step(obj, key)
                if to is not None:
                    self._pick_tab_stop(to)
                    to.setFocus(QtCore.Qt.TabFocusReason)
                elif key == QtCore.Qt.Key_Down and _menu_of(obj) is not None:
                    obj.showMenu()
                return True
        elif t == QtCore.QEvent.Type.EnabledChange and obj is self._stop:
            QtCore.QTimer.singleShot(0, self, self._pick_tab_stop)
        return False


_MOVES = (
    QtCore.Qt.Key_Left,
    QtCore.Qt.Key_Right,
    QtCore.Qt.Key_Up,
    QtCore.Qt.Key_Down,
    QtCore.Qt.Key_Home,
    QtCore.Qt.Key_End,
)


def _menu_of(w):
    return w.menu() if isinstance(w, QtWidgets.QToolButton) else None


def natural_width(w: QtWidgets.QWidget) -> int:
    """The width ``w`` asks for as it looks now."""
    w.ensurePolished()
    return max(w.minimumWidth(), w.sizeHint().width())


class _Place:
    """A button of the row, with where the layout put it."""

    def __init__(self, button: RowButton, leave: int, unname: int, group: int):
        self.button = button
        self.leave = leave
        self.unname = unname
        self.group = group
        self.state = MENU


class OverflowRow(ButtonRow):
    """One line of buttons. In a narrow window they lose their names, then go into the menu."""

    def __init__(self, name: str, parent=None):
        super().__init__(name, parent)
        self._places: List[_Place] = []
        self._group = 0
        self._widths: Dict[int, tuple] = {}

    def add(self, button: RowButton, *, leave: int = 0, unname: int = 0) -> RowButton:
        """``button`` at the end of the row (its ``leave`` and ``unname``: :class:`Slot`)."""
        self._places.append(_Place(button, leave, unname, self._group))
        button.setParent(self)
        button.hide()
        button.set_metrics(self._height, self._icon)
        self._watch(button)
        return button

    def add_group(self) -> None:
        """The next button starts a new group (a line before it)."""
        self._group += 1

    def _size_all(self) -> None:
        for p in self._places:
            p.button.set_metrics(self._height, self._icon)

    def _all_widgets(self) -> list:
        return [p.button for p in self._places]

    def contents_changed(self) -> None:
        self._widths.clear()
        super().contents_changed()

    def _measure(self, b: RowButton) -> tuple:
        """(width with the name, width of the icon) of ``b``."""
        got = self._widths.get(id(b))
        if got is None:
            was, both = b.named(), []
            for on in (True, False):
                b.set_named(on)
                both.append(natural_width(b))
            b.set_named(was)
            got = self._widths[id(b)] = tuple(both)
        return got

    def _lay_out(self) -> None:
        gap = px(self.GROUP_GAP)
        slots = [Slot(*self._measure(p.button), p.leave, p.unname, p.group) for p in self._places]
        states = fit(slots, self.width() - 2 * sp(2), self._more_width(), gap)
        x, y, self._lines = sp(2), (self.height() - self._height) // 2, []
        for p, s, state, new in zip(self._places, slots, states, starts(slots, states)):
            p.state = state
            if state != MENU:
                p.button.set_named(state == NAMED)
                if new:
                    self._lines.append(x + gap // 2 - 1)
                    x += gap
                p.button.setGeometry(x, y, s.width(state), self._height)
                x += s.width(state)
            p.button.setVisible(state != MENU)
        self._place_more(x, MENU in states)

    def shown_widgets(self) -> list:
        more = [] if self._more.isHidden() else [self._more]
        return [p.button for p in self._places if p.state != MENU] + more

    def overflow_entries(self) -> list:
        out: list = []
        group = None
        for p in self._places:
            if p.state == MENU:
                if out and group != p.group:
                    out.append(None)
                group = p.group
                out += menu_entry(self, p.button)
        return out


def menu_entry(owner: QtWidgets.QWidget, b: RowButton) -> list:
    """``b`` in a menu: its command, or a submenu when it has several."""
    entries = [e for e in b.commands() if e is None or not _is_dead(e)]
    return entries if len(entries) < 2 else [submenu(owner, b.label(), b.icon(), entries)]


def submenu(owner: QtWidgets.QWidget, title: str, icon: QtGui.QIcon, entries) -> QtWidgets.QMenu:
    """A menu of ``entries``; ``owner`` keeps one of each title."""
    kept = owner.__dict__.setdefault("_submenus", {})
    old = kept.pop(title, None)
    if old is not None:
        old.deleteLater()
    m = kept[title] = QtWidgets.QMenu(title, owner)
    m.setIcon(icon)
    fill_menu(m, entries)
    return m


class RowBar(QtWidgets.QToolBar):
    """A fixed tool bar that is one :class:`ButtonRow`. ``metrics()``: the buttons' height,
    their icons and the margin above and below (px), again after each theme change."""

    def __init__(self, title: str, name: str, row: ButtonRow, metrics: Callable[[], tuple], parent=None):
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
