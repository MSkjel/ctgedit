"""The filter of Check Page and Check Project: a button with a menu of the levels and the kinds
of finding (features/check_kinds), kept in the setting check_kinds.CHECKS_OFF_KEY and shared by
every window that shows checks."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from ...features import check_kinds as CK


class _Signals(QtCore.QObject):
    #: the filter changed (its entries, a frozenset)
    changed = QtCore.Signal(object)


#: one for the process: every filter button and the lists it filters follow it
signals = _Signals()


def checks_off() -> frozenset:
    """What the filter hides now (the stored setting)."""
    from ..prefs.settings import app_settings

    try:
        return CK.normalise(app_settings().value(CK.CHECKS_OFF_KEY, []))
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting hides nothing
        return frozenset()


def set_checks_off(off) -> None:
    """Store the filter and tell every window that shows checks."""
    from ..prefs.settings import app_settings

    off = CK.normalise(off)
    app_settings().setValue(CK.CHECKS_OFF_KEY, sorted(off))
    signals.changed.emit(off)


def toggle(entry: str, on: bool) -> None:
    """Show (``on``) or hide one kind's code or 'level:<level>' entry."""
    off = set(checks_off())
    (off.discard if on else off.add)(entry)
    set_checks_off(off)


class CheckFilterButton(QtWidgets.QToolButton):
    """'Filter' with a menu: the levels, then the kinds by group, each ticked when shown."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        self.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
        self.menu_ = QtWidgets.QMenu(self)
        self.menu_.setToolTipsVisible(True)
        self.menu_.aboutToShow.connect(self._fill)
        self.setMenu(self.menu_)
        signals.changed.connect(self._sync_text)
        self._sync_text(checks_off())

    def _sync_text(self, off) -> None:
        try:
            n = len(off)
            self.setText("Filter (%d off)" % n if n else "Filter")
            self.setToolTip(
                CK.describe(off) + " Choose what to show."
                if n
                else "Choose the levels and kinds of finding to show"
            )
        except RuntimeError:  # swallow-ok: the button is being destroyed
            pass

    def _fill(self) -> None:
        m = self.menu_
        m.clear()
        off = checks_off()
        m.addSection("Levels")
        for level, name in CK.LEVELS:
            self._add(m, name, CK.level_entry(level), off)
        for group, kinds in CK.groups():
            m.addSection(group)
            for k in kinds:
                self._add(m, k.label, k.code, off)
        m.addSeparator()
        a = m.addAction("Show Everything")
        a.setEnabled(bool(off))
        a.triggered.connect(lambda: set_checks_off(()))

    @staticmethod
    def _add(menu, text: str, entry: str, off):
        a = menu.addAction(text)
        a.setCheckable(True)
        a.setChecked(entry not in off)
        a.toggled.connect(lambda on, e=entry: toggle(e, on))
        return a
