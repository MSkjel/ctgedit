"""Window settings."""

import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402
from qtkit import app as _app

#: FxMain's small page the tabs tests copy (A, B ...)
SMALL = "FxThumb"


def _pump(n=6):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


def _delete_now():
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)


def _close_all(keep=None):
    from ctgedit.ui.main_window import MainWindow

    for x in list(MainWindow.instances):
        if x is keep:
            continue
        for e in getattr(x, "_docs", []):
            e["doc"].dirty = False
        if x in MainWindow.instances:
            MainWindow.instances.remove(x)
        x.hide()
        x.deleteLater()
    _delete_now()


@pytest.fixture()
def win(fx_install):
    _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.prefs.settings import app_settings

    for k in ("auto_update",):
        app_settings().setValue("opt/" + k, False)
    w = MainWindow()
    w.resize(1400, 860)
    yield w
    _close_all()


def _copies(fx, names, src=SMALL):
    """Copies of FxMain's page ``src`` named ``names`` in FxMain's folder (unregistered)."""
    d = fx.project("FxMain")
    out = []
    for n in names:
        p = os.path.join(d, n + ".ctg")
        shutil.copyfile(fx.page(src), p)
        out.append(p)
    return out


def _large(fx):
    """FxPerf's FxLarge (texts, top-level genies, 1,161 animation points)."""
    return fx.page("FxLarge", "FxPerf")


def _open(win, paths):
    for p in paths:
        win.open_document(p)
    _pump()


def _names(win):
    return [os.path.splitext(os.path.basename(e["doc"].path))[0] for e in win._docs]


def _shown(win):
    return os.path.splitext(os.path.basename(win.doc.path))[0] if win.doc else None


# ------------------------------------------------------------------- the Settings window
def _dialog(win, page=""):
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog

    dlg = SettingsDialog(win, page)
    dlg.show()
    _pump()
    return dlg


def _wait_live(cond=None, ms=3000):
    QtTest.QTest.qWait(200)
    waited = 200
    while cond is not None and not cond() and waited < ms:
        QtTest.QTest.qWait(50)
        waited += 50


def _set(dlg, key, value, cond=None):
    """Change the row of ``key`` as a user does and wait for the live apply."""
    w = dlg._row_widgets[key]
    if isinstance(w, QtWidgets.QCheckBox):
        w.setChecked(bool(value))
    elif isinstance(w, QtWidgets.QComboBox):
        k = w.findData(value)
        assert k >= 0, (key, value)
        w.setCurrentIndex(k)
    elif isinstance(w, QtWidgets.QSpinBox):
        w.setValue(int(value))
    elif isinstance(w, QtWidgets.QLineEdit):
        w.setText(value)
    else:
        raise AssertionError("not a plain row: %s" % key)
    from ctgedit.ui.prefs.settings import app_settings

    _wait_live(cond or (lambda: str(app_settings().value(key)).lower() == str(value).lower()))


def _row(dlg, key):
    return next(r for r in dlg._tabs.rows() if r.key == key)


def test_ask_before_closing_a_pinned_tab(win, fx_install, monkeypatch):
    a, b = _copies(fx_install, ["A", "B"])
    _open(win, [a, b])
    asked = []
    monkeypatch.setattr(type(win), "_ask_unpin", lambda self, name: asked.append(name) or False)
    win.show_tab(1)
    win.act_pin_tab.trigger()  # B pinned (it moves first)
    assert _names(win)[0] == "B" and win._docs[0].get("pinned")
    win.show_tab(0)
    win.act_close_doc.trigger()  # asked, No keeps it
    assert asked == ["B"] and _names(win) == ["B", "A"]
    monkeypatch.setattr(type(win), "_ask_unpin", lambda self, name: asked.append(name) or True)
    win.act_close_doc.trigger()
    _pump()
    assert asked == ["B", "B"] and _names(win) == ["A"]


def test_a_new_tab_goes_to_the_end_and_a_closed_one_shows_its_neighbour(win, fx_install):
    a, b, c = _copies(fx_install, ["A", "B", "C"])
    _open(win, [a, b])
    win.show_tab(0)
    _open(win, [c])
    assert _names(win) == ["A", "B", "C"] and _shown(win) == "C"
    win.show_tab(0)
    win.show_tab(1)
    win.act_close_doc.trigger()
    _pump()
    assert _names(win) == ["A", "C"] and _shown(win) == "C"


# ------------------------------------------------------------------- the command lists
def _list_field(dlg, key):
    from ctgedit.ui.prefs.command_list import CommandListField

    f = dlg._row_widgets[key]
    assert isinstance(f, CommandListField)
    return f


def _add_by_name(f, cid, monkeypatch):
    """Add… as the user does: the command chosen by its name in the list that opens."""
    label = next(lab for lab, i in f.choices() if i == cid)
    monkeypatch.setattr(QtWidgets.QInputDialog, "getItem", staticmethod(lambda *a, **k: (label, True)))
    f.add_button.click()


def _remove(f, cid):
    row = f.value().index(cid)
    f.list.setCurrentRow(row)
    f.remove_button.click()


def test_quick_row_of_the_right_click_menu(win, fx_install, monkeypatch):
    from ctgedit.ui.window import context_menu

    (a,) = _copies(fx_install, ["A"])
    _open(win, [a])
    root = win.doc.page.roots()[-1]
    win.view.selectionChanged.emit([root])
    _pump()

    def quick_row():
        menu = context_menu.build_canvas_menu(win, QtCore.QPoint(10, 10), [root])
        first = menu.actions()[0]
        if not isinstance(first, QtWidgets.QWidgetAction):
            return None
        return [b.defaultAction() for b in first.defaultWidget().findChildren(QtWidgets.QToolButton)]

    assert quick_row() == list(win.align_actions[:3]) + [win.act_group, win.act_front, win.act_back]
    dlg = _dialog(win)
    f = _list_field(dlg, "ui/menu_quick_row")
    for cid in list(f.value()):
        _remove(f, cid)
    from ctgedit.ui.prefs.settings import app_settings

    _wait_live(lambda: app_settings().value("ui/menu_quick_row", None, type=list) == [])
    assert quick_row() is None  # empty: no row
    _add_by_name(f, "act_copy", monkeypatch)
    _wait_live(lambda: app_settings().value("ui/menu_quick_row", None, type=list) == ["act_copy"])
    dlg.close_live()
    assert quick_row() == [win.act_copy]


def test_selection_toolbar_commands(win, fx_install, monkeypatch):
    m = _large(fx_install)
    _open(win, [m])
    win.show()
    hud = win.hud
    assert hud.actions_shown() == [win.act_obj_props, win.act_group, win.act_front, win.act_back, win.act_del]
    dlg = _dialog(win)
    f = _list_field(dlg, "ui/hud_buttons")
    _remove(f, "act_group")
    f.list.setCurrentRow(f.value().index("act_del"))
    for _ in range(4):
        f.up_button.click()  # Delete first
    _wait_live(lambda: hud.actions_shown()[:1] == [win.act_del])
    dlg.close_live()
    assert hud.actions_shown() == [win.act_del, win.act_obj_props, win.act_front, win.act_back]
    # the Properties button still becomes Genie Parameters on a genie
    g = next(i for i, o in enumerate(win.doc.page.objects) if o.parent is None and o.is_genie)
    win._on_canvas_selection([g])
    win._show_hud()
    assert hud.isVisible()
    assert hud.actions_shown() == [win.act_del, win.act_genie_params, win.act_front, win.act_back]
    # no commands: no bar
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.prefs import settings_pages

    app_settings().setValue("ui/hud_buttons", [])
    settings_pages.run_apply_hooks(["ui/hud_buttons"])
    win._show_hud()
    assert hud.actions_shown() == [] and not hud.isVisible()


# ------------------------------------------------------------------- Appearance
def test_the_grid_sizes_stay_in_the_command_lists_after_a_restart(win):
    """The grid sizes (View > Grid) are named before the selection toolbar looks
    its ids up, so a new window keeps them; Add… says what they are."""
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.prefs.settings import app_settings

    st = app_settings()
    st.setValue("ui/hud_buttons", ["grid.size.8", "act_del"])
    w2 = MainWindow()
    assert w2.hud.actions_shown() == [w2._grid_actions[8], w2.act_del]
    dlg = _dialog(w2)
    try:
        f = _list_field(dlg, "ui/hud_buttons")
        assert f.value() == ["grid.size.8", "act_del"]
        assert f.list.item(0).text() == "8 px (View > Grid)"
        labels = {i: lab for lab, i in _list_field(dlg, "ui/menu_quick_row").choices()}
        assert labels["grid.size.10"] == "10 px (View > Grid)"
        assert labels["grid.size.1"] == "1 px (View > Grid)"
        assert labels["act_copy"] == "Copy"  # a plain name stays plain
    finally:
        dlg.close_live()


def test_a_garbled_command_list_reads_as_its_default(win):
    from ctgedit.ui.prefs import toolbar_commands as TC
    from ctgedit.ui.prefs.settings import SETTINGS_KEYS, app_settings

    st = app_settings()
    st.setValue("ui/hud_buttons", "12345")
    st.setValue("ui/menu_quick_row", ["nothing", "at all"])
    assert TC.hud_actions(win) == [win.act_obj_props, win.act_group, win.act_front, win.act_back, win.act_del]
    assert TC.menu_quick_actions(win) == list(win.align_actions[:3]) + [
        win.act_group,
        win.act_front,
        win.act_back,
    ]
    # the Settings window shows the default, not the junk
    dlg = _dialog(win)
    try:
        for k in TC.LIST_KEYS:
            assert _list_field(dlg, k).value() == SETTINGS_KEYS[k], k
            assert not _row(dlg, k).modified, k
    finally:
        dlg.close_live()
    # an empty list is still no row; one command among junk is kept
    st.setValue("ui/menu_quick_row", [])
    assert TC.menu_quick_actions(win) == []
    st.setValue("ui/menu_quick_row", ["garbage", "act_redo"])
    assert TC.menu_quick_actions(win) == [win.act_redo]


def test_a_garbled_on_off_setting_reads_as_its_default(win):
    from ctgedit.ui.prefs.settings import OPTION_DEFAULTS, app_settings, option

    st = app_settings()
    names = ("keep_tool", "props_on_new")  # (one on, one off by default)
    for junk in ("garbage", "", "2"):
        for n in names:
            st.setValue("opt/" + n, junk)
            assert option(n) is OPTION_DEFAULTS[n], (n, junk)
    for raw, want in (
        ("true", True),
        ("1", True),
        ("false", False),
        ("0", False),
        (True, True),
        ("True", True),
    ):
        st.setValue("opt/props_on_new", raw)
        assert option("props_on_new") is want, raw
    # the Settings window shows the defaults for the junk
    for n in names:
        st.setValue("opt/" + n, "garbage")
    dlg = _dialog(win)
    try:
        for n in names:
            assert dlg._row_widgets["opt/" + n].isChecked() is OPTION_DEFAULTS[n], n
            assert not _row(dlg, "opt/" + n).modified, n
    finally:
        dlg.close_live()


def test_undo_last_change_puts_back_only_the_latest_setting(win):
    """Live settings: Undo Last Change goes back one change."""
    from ctgedit.ui.prefs.settings import app_settings

    dlg = _dialog(win)
    try:
        assert not dlg._btn_undo_last.isEnabled()
        _set(dlg, "opt/props_on_new", True)
        _set(dlg, "opt/keep_tool", False)
        assert dlg._btn_undo_last.isEnabled()
        dlg._btn_undo_last.click()
        st = app_settings()
        assert st.value("opt/keep_tool", True, type=bool)  # (the latest: back)
        assert st.value("opt/props_on_new", False, type=bool)  # (the one before: kept)
        dlg._btn_undo_last.click()
        assert not st.value("opt/props_on_new", False, type=bool)
        assert not dlg._btn_undo_last.isEnabled()
    finally:
        dlg.close_live()
