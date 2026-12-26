"""Where the keys go: Delete, Esc, Tab and the menus' letters act on what has the focus.

Delete deletes objects from the page and the Objects panel only. Esc in a panel puts the Select
tool back and returns to the page. Tab skips a panel whose tab is not the current one."""

from __future__ import annotations

from ..main_window_base import QtCore, QtGui, QtWidgets, app_filter

_Dock = QtWidgets.QDockWidget


def shown_dock(dock: QtWidgets.QDockWidget) -> bool:
    """The user sees ``dock``: open, and not behind the tab of another panel."""
    return dock.isVisible() and not dock.visibleRegion().isEmpty()


class FocusKeys(QtCore.QObject):
    """A handler of the application's event filter (main_window_base.AppEventFilter): the keys
    no focused widget took, as they reach a panel or the editor window."""

    TYPES = (QtCore.QEvent.ShortcutOverride, QtCore.QEvent.KeyPress)
    #: Alt and a key never types into one (AltGr is Ctrl and Alt)
    FIELDS = (
        QtWidgets.QLineEdit,
        QtWidgets.QAbstractSpinBox,
        QtWidgets.QComboBox,
        QtWidgets.QPlainTextEdit,
        QtWidgets.QTextEdit,
    )

    def handle(self, obj, ev, t) -> bool:
        if isinstance(obj, QtWidgets.QMenuBar):
            # Alt, then F: the letter opens its menu, not the tool that has the same key
            if t == QtCore.QEvent.ShortcutOverride and ev.modifiers() == QtCore.Qt.NoModifier:
                ev.accept()
                return True
            return False
        if isinstance(obj, self.FIELDS):
            mods = ev.modifiers() & (QtCore.Qt.AltModifier | QtCore.Qt.ControlModifier)
            if (
                t == QtCore.QEvent.KeyPress
                and mods == QtCore.Qt.AltModifier
                and ev.text().isprintable()
                and ev.text()
            ):
                ev.ignore()  # (its parents may know the key)
                return True
            return False
        if isinstance(obj, _Dock):
            win = obj.parentWidget()
        elif isinstance(obj, QtWidgets.QMainWindow):
            win = obj
        else:
            return False
        if not isinstance(win, FocusRules):
            return False
        if t == QtCore.QEvent.ShortcutOverride:
            if QtGui.QKeySequence(ev.keyCombination()) not in win.act_del.shortcuts():
                return False
            if win.delete_key_wanted():
                return False
            ev.accept()  # (taken as a plain key: Edit > Delete does not run)
            return True
        if (
            obj is win
            or ev.key() != QtCore.Qt.Key_Escape
            or ev.modifiers() & ~QtCore.Qt.KeypadModifier
            or isinstance(obj.widget(), QtWidgets.QMainWindow)  # (Simulate has its own keys)
        ):
            return False
        win.leave_panel()
        ev.accept()
        return True


class FocusRules:
    """MainWindow's side: what the keys do and where the focus goes."""

    #: more stops than a window's panels have (a chain with no other stop ends there)
    TAB_STEPS_MAX = 500

    def _in_hidden_dock(self, w) -> bool:
        docks = self.findChildren(_Dock, options=QtCore.Qt.FindDirectChildrenOnly)
        return any(d.isAncestorOf(w) and not shown_dock(d) for d in docks)

    @staticmethod
    def install_focus_keys() -> None:
        app = QtWidgets.QApplication.instance()
        if app is not None and getattr(app, "_ctg_focus_keys", None) is None:
            app._ctg_focus_keys = FocusKeys(app)
            app_filter().add(app._ctg_focus_keys, FocusKeys.TYPES)

    def delete_key_wanted(self) -> bool:
        """Delete means the selected objects: the page or the Objects panel has the focus (or
        nothing has)."""
        fw = QtWidgets.QApplication.focusWidget()
        return (
            fw is None or fw is self.view or any(w.isAncestorOf(fw) for w in (self.view, self.dock_objects))
        )

    def focus_page(self) -> None:
        """Give the page the keyboard, also from a floating panel."""
        active = QtWidgets.QApplication.activeWindow()
        if isinstance(active, _Dock) and active.parentWidget() is self:
            self.activateWindow()
        self.view.setFocus(QtCore.Qt.OtherFocusReason)

    def leave_panel(self) -> None:
        """Esc in a panel: the Select tool, and the page has the keyboard."""
        if self.view.tool() != "select":
            self._set_tool("select")
        self.focus_page()

    def focusNextPrevChild(self, forward: bool) -> bool:  # noqa: N802 -- Qt naming
        """Tab / Shift+Tab: Qt's next stop, but none in a panel behind another's tab."""
        # (Qt takes the steps: walking its focus chain from Python would wrap every widget of
        # the window, those being deleted too)
        for _ in range(self.TAB_STEPS_MAX):
            if not super().focusNextPrevChild(forward):
                return False
            fw = self.focusWidget()
            if fw is None or not self._in_hidden_dock(fw):
                break
        return True
