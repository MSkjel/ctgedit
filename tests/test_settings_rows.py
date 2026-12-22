"""Every row of the Settings window: its default, its texts, a change and its reset."""

import pytest

from qtkit import app as _app

#: the rows the tests leave alone: the first is read from citect.ini, the others open windows
OWN_STORE = {"citect/fast_display"}


@pytest.fixture()
def dlg(fx_install):
    _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog

    w = MainWindow()
    d = SettingsDialog(w)
    yield d
    d.close_live()
    d.deleteLater()
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()


def test_the_pages_in_their_order(dlg):
    from ctgedit.ui.help import SETTINGS_PAGES

    assert tuple(p.title for p in dlg._tabs.pages) == SETTINGS_PAGES


def test_each_row_is_declared_once_with_a_tip_and_starts_at_its_default(dlg):
    from ctgedit.ui.prefs.setting_rows import ROWS
    from ctgedit.ui.prefs.settings_dialog import declared_default

    keys = [r.key for r in ROWS]
    assert len(keys) == len(set(keys))
    rows = {r.key: r for r in dlg._tabs.rows()}
    for spec in ROWS:
        if spec.kind in ("widget", "action") or spec.key in OWN_STORE:
            continue
        assert spec.tip and len(spec.tip.split()) <= 20, spec.key
        assert spec.default is not None or declared_default(spec.key) is not None, spec.key
        assert not rows[spec.key].modified, spec.key


def _another(spec, value):
    """A value of the row that is not ``value``."""
    from ctgedit.ui.prefs.setting_rows import resolve

    if spec.kind == "bool":
        return not value
    if spec.kind in ("choice", "colour"):
        return next(v for v, _label in resolve(spec.choices, None) if v != value)
    lo, hi = resolve(spec.span, None)
    return lo if value != lo else hi


def test_a_changed_row_is_stored_marked_and_reset(dlg):
    """Every plain row: the change is stored under its key, the row says it is not the
    default, and Reset puts the default back."""
    from ctgedit.ui.prefs.setting_rows import ROWS

    for spec in ROWS:
        if spec.kind not in ("bool", "choice", "int") or spec.key.startswith("ui/"):
            continue
        before = dlg._row_value(spec.key)
        value = _another(spec, before)
        dlg._set_row_value(spec.key, value)
        dlg._apply(accept=False)
        assert dlg._row_stored(spec) == value, spec.key
        row = next(r for r in dlg._tabs.rows() if r.key == spec.key)
        assert row.modified, spec.key
        dlg._set_row_value(spec.key, before)
        dlg._apply(accept=False)
        assert dlg._row_stored(spec) == before, spec.key
        assert not row.modified, spec.key
