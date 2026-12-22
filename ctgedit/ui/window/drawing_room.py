"""View > Layout > More Room for Drawing: one reversible step that gives the canvas the room.

On: the Objects, Library and Tags panels hide and the page is fitted again; Properties stays
as it is. Off: the panels, their widths and floating state come back as they were before the
mode (QMainWindow.saveState taken at the start). A panel opened while the mode is on (View > Panels, Alt+1 to Alt+3) shows without
leaving the mode. A panel other than those three that the user showed or hid while the mode
was on keeps that choice. The mode and the layout from before it are kept across a restart."""

from __future__ import annotations

from ...infra.logsetup import note_exception as _note_exc
from ..main_window_base import QtCore, app_settings
from ..notify import say
from .start_layout import PanelMemo

#: the mode is on (bool)
ROOM_KEY = "win/drawing_room"
#: the window's layout from before the mode (QMainWindow.saveState)
ROOM_STATE_KEY = "win/drawing_room_state"
#: the panels the mode hides
ROOM_DOCKS = ("dock_objects", "dock_library", "dock_tags")


class DrawingRoom:
    """MainWindow's View > Layout > More Room for Drawing."""

    _room_memo = None  # the panels from before the mode (None: the mode is off)

    def drawing_room_on(self) -> bool:
        return self._room_memo is not None

    def _room_docks(self) -> list:
        return [d for d in (getattr(self, a, None) for a in ROOM_DOCKS) if d is not None]

    def _toggle_drawing_room(self) -> None:
        if self.act_drawing_room.isChecked():
            self._enter_drawing_room()
        else:
            self._leave_drawing_room()

    def _enter_drawing_room(self) -> None:
        if self._room_memo is not None:
            return
        self._room_memo = PanelMemo(self, ignore=self._room_docks())
        for d in self._room_docks():
            d.hide()
        self._sync_room_action(True)
        st = app_settings()
        st.setValue(ROOM_KEY, True)
        st.setValue(ROOM_STATE_KEY, self._room_memo.state)
        self._refit_after_layout()
        say(self, "More room for drawing. Turn it off to put the panels back.")

    def _leave_drawing_room(self) -> None:
        memo, self._room_memo = self._room_memo, None
        self._sync_room_action(False)
        self._forget_drawing_room()
        if memo is None:
            return
        memo.restore(self)
        self._refit_after_layout()

    def _forget_drawing_room(self) -> None:
        st = app_settings()
        st.remove(ROOM_KEY)
        st.remove(ROOM_STATE_KEY)

    def _sync_room_action(self, on: bool) -> None:
        a = self.act_drawing_room
        if a.isChecked() != on:
            a.blockSignals(True)
            a.setChecked(on)
            a.blockSignals(False)

    def _drop_drawing_room(self) -> None:
        """Reset UI Layout: the mode ends without putting the old layout back."""
        self._room_memo = None
        self._sync_room_action(False)
        self._forget_drawing_room()

    def _resume_drawing_room(self) -> None:
        """At the start (restore_session, after the stored layout): the mode on again, with
        the layout from before it to go back to."""
        st = app_settings()
        if not st.value(ROOM_KEY, False, type=bool):
            return
        state = st.value(ROOM_STATE_KEY)
        if not isinstance(state, QtCore.QByteArray) or state.isEmpty():
            self._forget_drawing_room()
            return
        self._room_memo = PanelMemo(self, state, ignore=self._room_docks())
        self._sync_room_action(True)

    def _refit_after_layout(self) -> None:
        def fit():
            if getattr(self, "doc", None) is None:
                return
            try:
                self.view.fit_page()
            except Exception:
                _note_exc("drawing_room.fit")

        # (the panels settle first: the canvas has its new size then)
        QtCore.QTimer.singleShot(0, self, fit)
