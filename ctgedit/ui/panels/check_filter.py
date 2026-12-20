"""The filter of Check Page and Check Project: a button with a menu of the levels and the kinds
of finding (features/check_kinds), kept in the setting check_kinds.CHECKS_OFF_KEY and shared by
every window that shows checks."""

from __future__ import annotations

from PySide6 import QtCore

from ...features import check_kinds as CK
from .panel_kit import FilterButton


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


class CheckFilterButton(FilterButton):
    """The checks' :class:`panel_kit.FilterButton`: the levels, then the kinds by group (only
    the levels with ``levels_only``: a list whose findings have no kinds of the catalogue),
    each ticked when shown."""

    def __init__(self, parent=None, levels_only: bool = False):
        super().__init__(parent, "Choose the levels and kinds of finding to show")
        self.levels_only = levels_only
        signals.changed.connect(lambda _off: self.sync())
        self.sync()

    def sections(self):
        off = checks_off()
        out = [
            (
                "Levels",
                [
                    (CK.level_entry(lv), name, CK.level_entry(lv) not in off, True, "")
                    for lv, name in CK.LEVELS
                ],
            )
        ]
        if not self.levels_only:
            for group, kinds in CK.groups():
                out.append((group, [(k.code, k.label, k.code not in off, True, "") for k in kinds]))
        return out

    def set_entry(self, key: str, on: bool) -> None:
        toggle(key, on)

    def clear_all(self) -> None:
        set_checks_off(())

    def active(self) -> int:
        return len(checks_off())

    def describe(self) -> str:
        return CK.describe(checks_off()).rstrip(".")
