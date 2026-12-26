"""The window with no page open: the start page alone, without the tool row and the panels
about a page. They come back as the user had them when a page opens."""

from __future__ import annotations

import contextlib

from ..main_window_base import QtCore, QtWidgets

#: the panels that show a page's things (Findings and a docked simulation stay)
PAGE_DOCKS = (
    "dock_objects",
    "dock_library",
    "dock_tags",
    "dock_props",
    "dock_history",
    "dock_changes",
    "dock_preview_states",
    "dock_navigator",
)


#: a window wider than this gives a share of the rest to the panels at its sides
SIDE_FROM, SIDE_SHARE = 1920, 0.08


class PanelMemo:
    """Where a window's panels are (QMainWindow.saveState), to go back to after some were
    hidden for a while."""

    def __init__(self, win, ignore=()):
        """``ignore``: the panels that go back whatever the user did with them meanwhile."""
        self.state = win.saveState()
        self._ignore = {id(d) for d in ignore}
        self._seen: dict = {}
        self.note(win)

    def _docks(self, win) -> list:
        return [
            d
            for d in win.findChildren(QtWidgets.QDockWidget)
            if id(d) not in self._ignore and d.objectName() and d.parent() is win
        ]

    def note(self, win) -> None:
        """The panels as they are now are not the user's choice: only what changes from here
        on is kept by :meth:`restore`."""
        self._seen = {d.objectName(): d.isHidden() for d in self._docks(win)}

    def restore(self, win) -> None:
        """The layout back, but a panel the user showed or hid meanwhile keeps that."""
        changed = {}
        for d in self._docks(win):
            was = self._seen.get(d.objectName())
            if was is None or was != d.isHidden():
                changed[d] = (d.isHidden(), d.isFloating())
        win.set_layout(self.state)
        for d, (hidden, floating) in changed.items():
            try:
                if d.isFloating() != floating:
                    d.setFloating(floating)
                d.setVisible(not hidden)
            except RuntimeError:  # swallow-ok: a panel deleted since
                continue


class StartLayout:
    """MainWindow without a page."""

    _start_memo = None  # the panels from before the last page closed (None: a page is open)
    _layout_kept = False  # the panels are the user's (False: those of a first start)
    _first_layout = None  # the panels of a first start (_build_docks), for Reset UI Layout

    def nothing_open(self) -> bool:
        """No page is open, and none is about to open in a tab."""
        return self.doc is None and self._page is None and not self._docs

    def layout_state(self):
        """The window's layout to keep for the next start: with no page, or in Focus Mode,
        the one from before."""
        memo = self._start_memo or self._focus_memo
        return self.saveState() if memo is None else memo.state

    def set_layout(self, state) -> None:
        """The panels as ``state`` (QMainWindow.saveState) has them; with no page they wait
        for one. A simulation docked here stays as it is."""
        if self._start_memo is not None:
            self._start_memo.state = state
            return
        dock = getattr(self, "_sim_dock", None)
        shown = dock is not None and not dock.isHidden()
        self.restoreState(state)
        if dock is not None:
            with contextlib.suppress(RuntimeError):
                dock.setFloating(False)
                dock.setVisible(shown)
        self._sync_tool_row()  # (the state names it too)

    def _sync_start_layout(self) -> None:
        """Hide the tool row and the page panels with nothing open, else bring them back."""
        empty = self.nothing_open()
        if empty and self._start_memo is None:
            self._end_focus_mode()
            self._start_memo = PanelMemo(self)
            for name in PAGE_DOCKS:
                getattr(self, name).hide()
            self._start_memo.note(self)
        elif not empty:
            self._leave_start_layout()
        self._sync_tool_row()

    def first_layout(self) -> None:
        """The panels as at a first start."""
        self.set_layout(self._first_layout)
        self._layout_kept = self._start_memo is None
        self._widen_sides()

    def _widen_sides(self) -> None:
        """The panels at the sides of a wide window take their share of it."""
        more = round((self.width() - SIDE_FROM) * SIDE_SHARE)
        if more > 0 and self._start_memo is None:
            sides = [self.dock_objects, self.dock_props]
            self.resizeDocks(sides, [d.width() + more for d in sides], QtCore.Qt.Horizontal)

    def _leave_start_layout(self) -> None:
        memo, self._start_memo = self._start_memo, None
        if memo is not None:
            memo.restore(self)
            if not self._layout_kept:
                self._layout_kept = True
                self._widen_sides()
