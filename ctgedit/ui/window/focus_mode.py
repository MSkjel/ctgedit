"""View > Layout > Focus Mode: the page has the window. The panels and the menu bar hide (Alt
shows the menus), and come back as they were when it ends: with the command, with the last
page or with the window. A panel opened meanwhile (Alt+1 to Alt+5) shows without ending it."""

from __future__ import annotations

from ..main_window_base import QtCore, QtWidgets
from .start_layout import PanelMemo

#: the panels it hides (Preview States and a docked simulation are about the page: they stay)
FOCUS_DOCKS = (
    "dock_objects",
    "dock_library",
    "dock_tags",
    "dock_props",
    "dock_history",
    "dock_changes",
    "dock_navigator",
    "dock_findings",
)


class _MenusByKey(QtCore.QObject):
    """The hidden menu bar shows while it has the keyboard (Alt)."""

    def eventFilter(self, bar, ev) -> bool:  # noqa: N802 -- Qt naming
        if ev.type() == QtCore.QEvent.FocusIn:
            # (Alt+F has its menu open by now: a bar that changes its size would shut it)
            if QtWidgets.QApplication.activePopupWidget() is None:
                show_menu_bar(bar.window(), True)
        elif ev.type() == QtCore.QEvent.FocusOut and ev.reason() != QtCore.Qt.PopupFocusReason:
            show_menu_bar(bar.window(), False)
        return False


def show_menu_bar(win, on: bool) -> None:
    """No height instead of hide(): its keys go on working."""
    win.menuBar().setMinimumHeight(0)
    win.menuBar().setMaximumHeight(16777215 if on else 0)
    win.layout().activate()


class FocusMode:
    """MainWindow's View > Layout > Focus Mode."""

    _focus_memo = None  # the panels from before it (None: it is off)
    _menus_by_key = None

    def _toggle_focus_mode(self) -> None:
        on = self.act_focus_mode.isChecked()
        if on == (self._focus_memo is not None):
            return
        show_menu_bar(self, not on)
        if on:
            self._menus_by_key = _MenusByKey(self)
            self.menuBar().installEventFilter(self._menus_by_key)
            docks = [getattr(self, name) for name in FOCUS_DOCKS]
            self._focus_memo = PanelMemo(self, ignore=docks)
            for d in docks:
                d.hide()
        else:
            self._menus_by_key.deleteLater()
            memo, self._focus_memo = self._focus_memo, None
            memo.restore(self)

    def _end_focus_mode(self) -> None:
        self.act_focus_mode.setChecked(False)
        self._toggle_focus_mode()
