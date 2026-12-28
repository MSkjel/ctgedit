"""The filter of Check Page and Check Project: a button with a menu of the levels and the kinds
of finding (features/check_kinds), kept in the setting check_kinds.CHECKS_OFF_KEY and shared by
every window that shows checks."""

from __future__ import annotations

from collections import Counter
from typing import Callable, Dict, Optional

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


def entry_counts(rows, off) -> Counter:
    """How many of ``rows`` (code, level) each entry of the filter stands for: a kind's of the
    levels shown, a level's of the kinds shown."""
    out: Counter = Counter()
    for r in rows:
        level = CK.level_entry(r.level)
        out[r.code] += level not in off
        out[level] += r.code not in off
    return out


def toggle(entry: str, on: bool) -> None:
    """Show (``on``) or hide one kind's code or 'level:<level>' entry."""
    off = set(checks_off())
    (off.discard if on else off.add)(entry)
    set_checks_off(off)


class CheckFilterButton(FilterButton):
    """The checks' :class:`panel_kit.FilterButton`: the levels, then the kinds by group (only
    the levels with ``levels_only``: a list whose findings have no kinds of the catalogue),
    each ticked when shown. ``counts()``: how many findings of each entry the list has, None
    for one that was not looked for."""

    def __init__(self, parent=None, counts: Optional[Callable[[], Dict[str, Optional[int]]]] = None):
        super().__init__(parent, "Choose the levels and kinds of finding to show")
        self.levels_only = False
        self._counts = counts or dict
        signals.changed.connect(lambda _off: self.sync())
        self.sync()

    def sections(self):
        off, counts = checks_off(), self._counts()

        def entry(key: str, label: str):
            n = counts.get(key)
            return key, label if n is None else "%s (%d)" % (label, n), key not in off, n != 0, ""

        out = [("Levels", [entry(CK.level_entry(lv), name) for lv, name in CK.LEVELS])]
        if not self.levels_only:
            for group, kinds in CK.groups():
                out.append((group, [entry(k.code, k.label) for k in kinds]))
        return out

    def set_only(self, key: str) -> None:
        off = checks_off()
        levels = {CK.level_entry(lv) for lv, _name in CK.LEVELS}
        others = (levels if key in levels else {k.code for k in CK.KINDS}) - {key}
        alone = key not in off and others <= off
        set_checks_off(off - others if alone else (off - {key}) | others)

    def set_entry(self, key: str, on: bool) -> None:
        toggle(key, on)

    def clear_all(self) -> None:
        set_checks_off(())

    def active(self) -> int:
        return len(checks_off())

    def describe(self) -> str:
        return CK.describe(checks_off()).rstrip(".")
