"""View > More Room for Drawing: one reversible step that gives the canvas the room.

On: the Objects, Library and Tags panels hide, the ribbon collapses to its tabs and the page
is fitted again; Properties stays as it is. Off: the panels, their widths and floating state
and the ribbon come back as they were before the mode (QMainWindow.saveState taken at the
start). A panel opened while the mode is on (View > Panels, Alt+1 to Alt+3) shows without
leaving the mode. A panel other than those three that the user showed or hid while the mode
was on keeps that choice. The mode and the layout from before it are kept across a restart."""

from __future__ import annotations

from ...infra.logsetup import note_exception as _note_exc
from ..main_window_base import QtCore, QtWidgets, app_settings

#: the mode is on (bool)
ROOM_KEY = "win/drawing_room"
#: the window's layout from before the mode (QMainWindow.saveState)
ROOM_STATE_KEY = "win/drawing_room_state"
#: the ribbon was collapsed before the mode (bool)
ROOM_RIBBON_KEY = "win/drawing_room_ribbon"
#: the panels the mode hides
ROOM_DOCKS = ("dock_objects", "dock_library", "dock_tags")


class DrawingRoom:
    """MainWindow's View > More Room for Drawing."""

    _room_state = None  # the saveState from before the mode (None: the mode is off)
    _room_ribbon = False  # the ribbon was collapsed before the mode
    _room_others: dict = {}  # the other panels: hidden at the start of the mode

    def drawing_room_on(self) -> bool:
        return self._room_state is not None

    def _room_docks(self) -> list:
        return [d for d in (getattr(self, a, None) for a in ROOM_DOCKS) if d is not None]

    def _other_docks(self) -> list:
        room = {id(d) for d in self._room_docks()}
        return [
            d
            for d in self.findChildren(QtWidgets.QDockWidget)
            if id(d) not in room and d.objectName() and d.parent() is self
        ]

    def _toggle_drawing_room(self) -> None:
        if self.act_drawing_room.isChecked():
            self._enter_drawing_room()
        else:
            self._leave_drawing_room()

    def _enter_drawing_room(self) -> None:
        if self._room_state is not None:
            return
        self._room_state = self.saveState()
        self._room_ribbon = bool(self.act_collapse_ribbon.isChecked())
        self._room_others = {d.objectName(): d.isHidden() for d in self._other_docks()}
        for d in self._room_docks():
            d.hide()
        if not self._room_ribbon:
            self.act_collapse_ribbon.setChecked(True)  # (the ribbon follows the action)
        self._sync_room_action(True)
        st = app_settings()
        st.setValue(ROOM_KEY, True)
        st.setValue(ROOM_STATE_KEY, self._room_state)
        st.setValue(ROOM_RIBBON_KEY, self._room_ribbon)
        self._refit_after_layout()
        self.statusBar().showMessage(
            "More room for drawing. View > Panels shows a panel. Turn it off to put the panels back.",
            6000,
        )

    def _leave_drawing_room(self) -> None:
        state, self._room_state = self._room_state, None
        self._sync_room_action(False)
        self._forget_drawing_room()
        if state is None:
            return
        # (the other panels the user showed or hid in the mode keep that choice)
        changed = {}
        for d in self._other_docks():
            was = self._room_others.get(d.objectName())
            if was is None or was != d.isHidden():
                changed[d] = (d.isHidden(), d.isFloating())
        self.restoreState(state)
        for d, (hidden, floating) in changed.items():
            try:
                if d.isFloating() != floating:
                    d.setFloating(floating)
                d.setVisible(not hidden)
            except RuntimeError:  # swallow-ok: a panel deleted since
                continue
        if self.act_collapse_ribbon.isChecked() != self._room_ribbon:
            self.act_collapse_ribbon.setChecked(self._room_ribbon)
        self._refit_after_layout()

    def _forget_drawing_room(self) -> None:
        st = app_settings()
        st.remove(ROOM_KEY)
        st.remove(ROOM_STATE_KEY)
        st.remove(ROOM_RIBBON_KEY)

    def _sync_room_action(self, on: bool) -> None:
        a = self.act_drawing_room
        if a.isChecked() != on:
            a.blockSignals(True)
            a.setChecked(on)
            a.blockSignals(False)

    def _drop_drawing_room(self) -> None:
        """Reset UI Layout: the mode ends without putting the old layout back."""
        self._room_state = None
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
        self._room_state = state
        self._room_ribbon = bool(st.value(ROOM_RIBBON_KEY, False, type=bool))
        self._room_others = {d.objectName(): d.isHidden() for d in self._other_docks()}
        self._sync_room_action(True)

    def _refit_after_layout(self) -> None:
        def fit():
            if getattr(self, "doc", None) is None:
                return
            try:
                self.view.fit_page()
            except Exception:
                _note_exc("drawing_room.fit")

        # (the panels and the ribbon settle first: the canvas has its new size then)
        QtCore.QTimer.singleShot(0, self, fit)
