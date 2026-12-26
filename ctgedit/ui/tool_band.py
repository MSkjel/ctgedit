"""The tool row: big buttons and stacks of two, every command in its own place. In a narrow
window names go first, then whole groups fold into one button with a menu."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, Tuple

from PySide6 import QtCore, QtWidgets

from .command_buttons import MenuButton, RowButton
from .overflow_row import ButtonRow, any_enabled, menu_entry, natural_width, submenu
from .style.theme import px, sp

#: how a group shows: its buttons, one button with a menu, or only in the '…' menu
OPEN, FOLDED, GONE = "open", "folded", "gone"


@dataclass(frozen=True)
class Column:
    """A column as the layout sees it: its width with names and without (px), and when it
    loses them (the highest ``unname`` first; 0: never)."""

    named: int
    bare: int
    unname: int = 0


@dataclass(frozen=True)
class Group:
    """Columns that belong together: the width of the one button they ``fold`` into (the
    highest first, on the same scale as ``Column.unname``; 0: never), and when that goes
    into the '…' menu (the highest ``leave`` first; 0: never)."""

    columns: Tuple[Column, ...]
    folded: int = 0
    fold: int = 0
    leave: int = 0


def fit(groups: Sequence[Group], room: int, more: int = 0, gap: int = 0) -> tuple:
    """(the lowest ``unname`` that has lost its names, the state of each group) in ``room``
    px. ``more``: the width of the '…' button, ``gap``: between two groups."""
    states = [OPEN] * len(groups)
    bare = 1 + max([c.unname for g in groups for c in g.columns] + [g.fold for g in groups], default=0)

    def width() -> int:
        out, shown = 0, 0
        for g, st in zip(groups, states):
            if st == GONE:
                continue
            shown += 1
            if st == FOLDED:
                out += g.folded
            else:
                out += sum(c.bare if c.unname >= bare else c.named for c in g.columns)
        return out + gap * max(0, shown - 1) + (more if GONE in states else 0)

    while bare > 1 and width() > room:
        bare -= 1
        states = [FOLDED if g.fold >= bare else OPEN for g in groups]
    # (a big group that folded may leave room for others again)
    for k in sorted((k for k, st in enumerate(states) if st == FOLDED), key=lambda k: groups[k].fold):
        states[k] = OPEN
        if width() > room:
            states[k] = FOLDED
    for k in sorted((k for k, g in enumerate(groups) if g.leave), key=lambda k: -groups[k].leave):
        if width() <= room:
            break
        states[k] = GONE
    return bare, states


class _Column:
    """One big button, one widget, or a stack of two small buttons."""

    def __init__(self, widgets, big: bool, unname: int):
        self.widgets = list(widgets)
        self.big = big
        self.unname = unname


class _Group:
    def __init__(self, title: str, fold: int, leave: int):
        self.title = title
        self.fold = fold
        self.leave = leave
        self.columns: List[_Column] = []
        self.entries_fn: Optional[Callable[[], list]] = None
        self.button: Optional[MenuButton] = None
        self.state = OPEN


class ToolBand(ButtonRow):
    """Groups of columns from the left. What a selection can do is greyed when it cannot
    run: nothing comes, goes or moves with the selection."""

    #: between the two buttons of a stack (px at 100 %)
    STACK_GAP = 2

    def __init__(self, name: str, parent=None):
        super().__init__(name, parent)
        self._groups: List[_Group] = []
        self._big_icon = 28
        self._fitted: Optional[tuple] = None

    # -- building ----------------------------------------------------------------------------
    def add_group(self, title: str = "", icon=None, *, fold: int = 0, leave: int = 0, tip: str = "") -> None:
        """The next columns form a group. ``title``, ``icon`` and ``tip``: of the button it
        folds into (``fold``, ``leave``: :class:`Group`)."""
        g = _Group(title, fold, leave)
        if fold:
            g.button = MenuButton(title, icon, tip, lambda: self._folded_entries(g), self)
            g.button.hide()
            self._watch(g.button)
        self._groups.append(g)

    def _add(self, widgets, big: bool, unname: int) -> None:
        self._groups[-1].columns.append(_Column(widgets, big, unname))
        for w in widgets:
            w.setParent(self)
            w.hide()
            self._watch(w)

    def add_big(self, *buttons: RowButton) -> None:
        """Each button in both lines, its name under its icon."""
        for b in buttons:
            self._add([b], True, 0)

    def add_stack(self, top: RowButton, bottom: RowButton, unname: int = 0) -> None:
        """Two small buttons, one over the other, with names when ``unname`` is set."""
        self._add([top, bottom], False, unname)

    def add_widget(self, widget: QtWidgets.QWidget, entries_fn: Callable[[], list]) -> None:
        """A widget in both lines that is no button; ``entries_fn()``: what a menu lists for
        the group it is in."""
        self._add([widget], True, 0)
        self._groups[-1].entries_fn = entries_fn

    # -- the size --------------------------------------------------------------------------------
    def set_big_icon(self, icon: int) -> None:
        """The icon of the big buttons (px), before :meth:`set_metrics`."""
        self._big_icon = icon

    def _inner_height(self) -> int:
        return 2 * self._height + px(self.STACK_GAP)

    def _size_all(self) -> None:
        for g in self._groups:
            for c in g.columns:
                for w in c.widgets:
                    if c.big:
                        self._size_big(w)
                    else:
                        w.set_metrics(self._height, self._icon)
            if g.button is not None:
                self._size_big(g.button)

    def _size_big(self, w: QtWidgets.QWidget) -> None:
        if isinstance(w, RowButton):
            w.set_under(True)
        w.set_metrics(self._inner_height(), self._big_icon)

    def _all_widgets(self) -> list:
        out = [w for g in self._groups for c in g.columns for w in c.widgets]
        return out + [g.button for g in self._groups if g.button is not None]

    # -- the layout --------------------------------------------------------------------------
    def contents_changed(self) -> None:
        self._fitted = None
        super().contents_changed()

    def _measure(self) -> List[Group]:
        """The groups as :func:`fit` takes them."""
        out = []
        for g in self._groups:
            cols = []
            for c in g.columns:
                both = []
                for on in (True, False):
                    if not c.big:
                        for w in c.widgets:
                            w.set_named(on and bool(c.unname))
                    both.append(max(natural_width(w) for w in c.widgets))
                cols.append(Column(both[0], both[1], c.unname))
            folded = natural_width(g.button) if g.button is not None else 0
            out.append(Group(tuple(cols), folded, g.fold, g.leave))
        return out

    def refresh(self) -> None:
        """What is selected changed, or the width: which menus can run, and the layout."""
        for g in self._groups:
            for w in [w for c in g.columns for w in c.widgets]:
                if isinstance(w, MenuButton) and not w.property("alwaysOn"):
                    w.setEnabled(any_enabled(w.commands()))
            if g.button is not None:
                g.button.setEnabled(any_enabled(self.commands_of(g)))
        super().refresh()

    def _lay_out(self) -> None:
        if self._fitted is not None and self._fitted == self.width():
            return  # (nothing moves with the selection)
        self._fitted = self.width()
        gap, y = px(self.GROUP_GAP), self._pad
        groups = self._measure()
        bare, states = fit(groups, self.width() - 2 * sp(2), self._more_width(), gap)
        x, self._lines, first = sp(2), [], True
        for g, size, state in zip(self._groups, groups, states):
            g.state = state
            if state != GONE:
                if not first:
                    self._lines.append(x + gap // 2 - 1)
                    x += gap
                first = False
            if g.button is not None:
                g.button.setGeometry(x, y, size.folded, self._inner_height())
                g.button.setVisible(state == FOLDED)
                x += size.folded if state == FOLDED else 0
            for c, col in zip(g.columns, size.columns):
                named = bool(c.unname) and c.unname < bare
                width = col.named if named else col.bare
                for k, w in enumerate(c.widgets):
                    if not c.big:
                        w.set_named(named)
                    h = self._inner_height() if c.big else self._height
                    w.setGeometry(x, y + k * (self._height + px(self.STACK_GAP)), width, h)
                    w.setVisible(state == OPEN)
                x += width if state == OPEN else 0
        self._place_more(x, GONE in states)

    def shown_widgets(self) -> list:
        """The widgets on the row now, column by column."""
        out = [w for col in self._shown_columns() for w in col]
        return out + ([] if self._more.isHidden() else [self._more])

    def _shown_columns(self) -> List[list]:
        out: List[list] = []
        for g in self._groups:
            if g.state == FOLDED:
                out.append([g.button])
            elif g.state == OPEN:
                out += [c.widgets for c in g.columns]
        return out

    # -- the menus -----------------------------------------------------------------------------
    def commands_of(self, g: _Group) -> list:
        """Every command of the group (None = a separator)."""
        if g.entries_fn is not None:
            return g.entries_fn()
        return [a for c in g.columns for w in c.widgets for a in w.commands()]

    def _folded_entries(self, g: _Group) -> list:
        """The menu of the folded group: its commands, a button with several as a submenu."""
        if g.entries_fn is not None:
            return g.entries_fn()
        return [e for c in g.columns for w in c.widgets for e in menu_entry(self, w)]

    def overflow_entries(self) -> list:
        """What the '…' menu lists: a submenu of each group that has no room."""
        return [
            submenu(self, g.title, g.button.icon() if g.button else self._more.icon(), entries)
            for g in self._groups
            if g.state == GONE and (entries := self._folded_entries(g))
        ]

    # -- the keyboard ------------------------------------------------------------------------------
    def _step(self, w: QtWidgets.QWidget, key) -> Optional[QtWidgets.QWidget]:
        """Left and Right stay on the line of a stack, Up and Down change it."""
        cols = [[b for b in col if b.isEnabled()] for col in self._shown_columns() + [[self._more]]]
        if self._more.isHidden():
            cols.pop()
        k = next((k for k, col in enumerate(cols) if w in col), None)
        if k is None:
            return None
        below = self._shown_columns()[k].index(w) if w is not self._more else 0
        if key in (QtCore.Qt.Key_Up, QtCore.Qt.Key_Down):
            other = [b for b in cols[k] if b is not w]
            down = key == QtCore.Qt.Key_Down
            return other[0] if other and down == (below == 0) else None
        cols = [col for col in cols if col]
        k = next(k for k, col in enumerate(cols) if w in col)
        to = {
            QtCore.Qt.Key_Left: k - 1,
            QtCore.Qt.Key_Right: k + 1,
            QtCore.Qt.Key_Home: 0,
            QtCore.Qt.Key_End: len(cols) - 1,
        }[key] % len(cols)
        return cols[to][min(below, len(cols[to]) - 1)]
