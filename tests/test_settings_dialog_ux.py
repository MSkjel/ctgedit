"""The Settings window."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402
from qtkit import app as _app


@pytest.fixture()
def win():
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    yield w
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.deleteLater()


def _dialog(win, show=True):
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog

    dlg = SettingsDialog(win)
    if show:
        dlg.show()
        QtWidgets.QApplication.processEvents()
    return dlg


def _wait_live(cond=None, ms=3000):
    """Past the live-apply pause (until ``cond()`` holds, at most ``ms``)."""
    QtTest.QTest.qWait(200)
    waited = 200
    while cond is not None and not cond() and waited < ms:
        QtTest.QTest.qWait(50)
        waited += 50


def _row(dlg, key):
    return next(r for r in dlg._tabs.rows() if r.key == key)


def test_settings_opens_with_ctrl_comma_and_has_a_gear(win):
    assert win.act_options.shortcut().toString() == "Ctrl+,"
    assert set(win.act_options.property("ctg_keywords")) >= {"preferences", "configure"}
    assert "Options" in win.act_options.property("ctg_builder_names")
    from ctgedit.ui.style import theme

    assert "settings" in theme._GLYPHS
    dlg = _dialog(win, show=False)
    assert dlg.windowTitle() == "Settings - ctgedit"
    dlg.close()


def test_a_change_applies_at_once_and_undo_changes_puts_it_back(win):
    assert win.act_grid.isChecked()
    dlg = _dialog(win)
    box = dlg._row_widgets["view/grid"]
    assert isinstance(box, QtWidgets.QCheckBox) and box.isChecked()
    assert dlg._btn_undo is not None and not dlg._btn_undo.isEnabled()
    box.setChecked(False)
    _wait_live(lambda: not win.act_grid.isChecked())
    assert not win.act_grid.isChecked() and not win._show_grid  # at once
    assert dlg._btn_undo.isEnabled()
    dlg.undo_changes()
    assert win.act_grid.isChecked() and win._show_grid and box.isChecked()
    assert not dlg._btn_undo.isEnabled()
    # Close keeps what was applied
    dlg._row_widgets["view/nudge_step"].setValue(5)
    _wait_live(lambda: win._nudge_step == 5)
    from ctgedit.ui.prefs.settings import app_settings

    assert app_settings().value("view/nudge_step", type=int) == 5 and win._nudge_step == 5
    dlg.close_live()
    assert app_settings().value("view/nudge_step", type=int) == 5


def test_one_way_to_apply_close_keeps_the_changes(win):
    """Settings always applies as you edit: no OK, Cancel or Apply, a Close."""
    dlg = _dialog(win)
    names = {b.text().replace("&", "") for b in dlg._buttons.buttons()}
    assert "Close" in names and not names & {"OK", "Cancel", "Apply"}
    dlg._row_widgets["view/grid"].setChecked(False)
    dlg.close_live()
    assert not win.act_grid.isChecked() and dlg.result() == QtWidgets.QDialog.Accepted
    win.act_grid.trigger()


def test_the_search_shows_every_pages_hits_with_counts(win):
    from ctgedit.ui.help import dialog_topic

    dlg = _dialog(win)
    pages = dlg._tabs
    pages.search.setText("page")
    pages.search.flush()
    shown = {
        pages.tabText(k): pages.list.item(k).text()
        for k in range(pages.count())
        if not pages.list.item(k).isHidden()
    }
    assert {"Canvas", "Editing", "Pages", "Libraries"} <= set(shown), shown
    assert shown["Editing"].startswith("Editing (") and shown["Editing"].endswith(")")
    # every hit is on the one scroll at once: rows of several pages are visible together
    visible = [p.title for p in pages.pages if not p.isHidden()]
    assert len(visible) >= 4
    # the matched part of a row's name is marked in the accent colour
    from ctgedit.ui.style.theme import COLORS

    row = next(
        r
        for r in pages.widget(pages.indexOf("Pages")).rows()
        if r.label is not None and "page" in r.label_text.lower()
    )
    assert COLORS["accent"] in row.label.text() and "<span" in row.label.text()
    # F1 opens the page under the top edge (the current one)
    pages.setCurrentIndex(pages.indexOf("Appearance"))
    assert dialog_topic(dlg) == "settings#appearance"
    pages.search.setText("zzzz no such setting")
    pages.search.flush()
    assert not pages.empty.isHidden()
    pages.search.setText("")
    pages.search.flush()
    assert all(pages.list.item(k).text() == pages.tabText(k) for k in range(pages.count()))
    # a click in the list scrolls to the page
    pages.setCurrentIndex(pages.indexOf("Simulate"))
    QtWidgets.QApplication.processEvents()
    assert pages.scroll.verticalScrollBar().value() > 0
    dlg.close()


def test_modified_marker_reset_to_default_and_at_modified(win):
    dlg = _dialog(win)
    row = _row(dlg, "opt/history_versions")
    assert not row.modified and "Default: 10 saves" in dlg._row_widgets["opt/history_versions"].toolTip()
    dlg._row_widgets["opt/history_versions"].setValue(30)
    QtWidgets.QApplication.processEvents()
    assert row.modified
    pages = dlg._tabs
    pages.search.setText("@modified")
    pages.search.flush()
    shown = [r.key for r in pages.rows() if not r.isHidden()]
    assert shown == ["opt/history_versions"]
    # the funnel menu does the same
    pages.search.setText("")
    pages.search.flush()
    pages.act_modified_only.setChecked(True)
    assert [r.key for r in pages.rows() if not r.isHidden()] == ["opt/history_versions"]
    pages.act_modified_only.setChecked(False)
    dlg.reset_row(row)
    assert dlg._row_widgets["opt/history_versions"].value() == 10 and not row.modified
    # Copy Setting Name is the row's key
    assert row.key == "opt/history_versions"
    sim = pages.widget(pages.indexOf("Simulate"))
    assert sum(1 for r in sim.rows() if r.key.startswith("sim/")) >= 8
    dlg.close()


def test_the_appearance_page_and_its_preview(win):
    dlg = _dialog(win)
    prev = dlg._preview
    assert prev.width() >= 360 and prev.height() >= 90
    assert prev.width() * 90 == prev.height() * 360 or abs(prev.width() / prev.height() - 4) < 0.05
    before = prev.tokens()["accent"]
    # (the theme's own controls: one control a setting)
    dlg._set_row_value("ui/accent", "green")
    QtWidgets.QApplication.processEvents()
    assert prev.tokens()["accent"] != before and dlg.row_value("ui/accent") == "green"
    dlg._set_row_value("ui/style/theme", "light")
    assert prev.tokens()["scheme"] == "light"
    # the window's look on Appearance, the canvas's look on Canvas
    for title, keys in (
        ("Appearance", ("ui/accent", "ui/density", "ui/text_size")),
        ("Canvas", ("view/grid", "view/surround")),
    ):
        page = dlg._tabs.widget(dlg._tabs.indexOf(title))
        for key in keys:
            assert any(r.key == key for r in page.rows()), (title, key)
    # every setting has one control
    keys = [r.key for r in dlg._tabs.rows() if r.key]
    assert len(keys) == len(set(keys)), sorted({k for k in keys if keys.count(k) > 1})
    dlg._tabs.search.setText("Outside the page")
    dlg._tabs.search.flush()
    assert [r.key for r in dlg._tabs.rows() if not r.isHidden()] == ["view/surround"]
    # theme tiles: three of them
    tiles = dlg._row_widgets["ui/style/theme"].buttons
    assert len(tiles) == 3 and tiles[2].text() == "Match Windows"
    dlg.undo_changes()
    dlg.close()


def test_export_one_group_and_merge_it_into_a_clean_store(win, tmp_path):
    from ctgedit.ui.prefs import keymap, settings_transfer as T
    from ctgedit.ui.prefs.settings import SETTINGS_KEYS, app_settings, key_group

    st = app_settings()
    keymap.store_user_keys({"act_genie_params": ["Ctrl+Alt+P"]})
    st.setValue("ui/prefs/keymap", "design")
    st.setValue("mru", [r"C:\x\Mine.ctg"])
    path = str(tmp_path / "keys.ini")
    n, groups = T.export_groups(path, ["Keyboard shortcuts"])
    assert groups == ["Keyboard shortcuts"] and n == 2
    # a clean store: other recent pages, no keys
    st.clear()
    st.setValue("mru", [r"C:\y\Theirs.ctg"])
    assert T.file_groups(path) == ["Keyboard shortcuts"]
    n, groups = T.import_groups(path, None, T.MERGE)
    assert n == 2 and groups == ["Keyboard shortcuts"]
    assert keymap.user_keys() == {"act_genie_params": ["Ctrl+Alt+P"]}
    assert st.value("ui/prefs/keymap") == "design"
    assert [str(x) for x in st.value("mru", [], type=list)] == [r"C:\y\Theirs.ctg"]
    assert T.summary(n, groups) == "Imported 2 settings: Keyboard shortcuts."
    # every declared key has a group
    assert all(key_group(k, None) for k in SETTINGS_KEYS)
    # the dialog: import leaves out the recent pages and the window layout
    dlg = T.SettingsTransferDialog(None, "import")
    assert "Recent pages and folders" not in dlg.groups()
    assert "Window layout and workspaces" not in dlg.groups()
    assert dlg.import_mode() == T.MERGE
    dlg.close()


def test_import_from_the_settings_window_says_what_it_took(win, tmp_path):
    from ctgedit.ui.prefs import settings_transfer as T
    from ctgedit.ui.prefs.settings import app_settings

    st = app_settings()
    st.setValue("opt/history_versions", 33)
    st.setValue("styles/list", '[{"name": "Mine", "appearance": {}}]')
    path = str(tmp_path / "all.ini")
    T.export_groups(path)
    st.setValue("opt/history_versions", 10)
    dlg = _dialog(win)
    assert dlg.import_from(path, ["Options", "Styles"], T.MERGE)
    assert dlg._message.startswith("Imported ") and "Options, Styles." in dlg._message
    assert dlg._row_widgets["opt/history_versions"].value() == 33
    dlg.close()


def test_the_keyboard_table_fits_a_small_settings_window(win):
    """At 700 x 520 the Keyboard table shows every column (Source too)
    and the settings scroll has no sideways scroll bar."""
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog

    dlg = SettingsDialog(win, "Keyboard")
    dlg.resize(700, 520)
    dlg.show()
    QtWidgets.QApplication.processEvents()
    dlg._tabs.show_page("Keyboard")
    QtTest.QTest.qWait(100)
    table = dlg._row_widgets["ui/prefs/keymap"].table
    hdr = table.horizontalHeader()
    assert hdr.length() <= table.viewport().width() + 1
    assert hdr.sectionSize(4) >= table.fontMetrics().horizontalAdvance("Default")
    assert hdr.sectionSize(0) > hdr.sectionSize(4)
    scroll = table.parentWidget()
    while scroll is not None and not isinstance(scroll, QtWidgets.QScrollArea):
        scroll = scroll.parentWidget()
    assert scroll is not None and scroll.horizontalScrollBar().maximum() == 0
    dlg.close_live()
    dlg.deleteLater()


# ------------------------------------------------------ applying, resetting and searching
def _active(dlg):
    dlg.show()
    dlg.activateWindow()
    QtTest.QTest.qWaitForWindowActive(dlg, 2000)
    QtWidgets.QApplication.processEvents()


def test_typed_text_and_numbers_apply_when_the_typing_is_finished(win):
    """Live apply never acts on a half-typed path or number: typed text
    applies on Enter, when the box is left or when the window closes; a text set by a button
    (Add…, Reset All Settings) applies at once."""
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog
    from ctgedit.infra import caches

    dlg = SettingsDialog(win, "Libraries")
    _active(dlg)
    applied = []
    real = dlg._apply
    dlg._apply = lambda accept=True: (applied.append(accept), real(accept))[1]
    cleared = []
    real_clear = caches.clear

    def counting_clear(*a, **kw):
        cleared.append(a[:1])
        return real_clear(*a, **kw)

    caches.clear = counting_clear
    try:
        box = dlg._row_widgets["opt/library_folders"].edit
        box.setFocus()
        QtTest.QTest.keyClicks(box, r"D:\Libs", QtCore.Qt.NoModifier, 40)
        _wait_live()
        assert applied == [] and cleared == []
        assert str(app_settings().value("opt/library_folders", "") or "") == ""
        assert _row(dlg, "opt/library_folders").modified  # the mark follows the typing
        QtTest.QTest.keyClick(box, QtCore.Qt.Key_Tab)  # the box is left
        _wait_live(lambda: applied)
        assert len(applied) == 1 and cleared.count(("libraries",)) == 1
        assert app_settings().value("opt/library_folders") == r"D:\Libs"
        # a text set by the window itself applies at once
        box.setText("")
        _wait_live(lambda: len(applied) > 1)
        assert len(applied) == 2 and not app_settings().value("opt/library_folders")
        # a typed number too: on Enter, the box left or the window closed
        spin = dlg._row_widgets["opt/history_mb"]
        assert not spin.keyboardTracking()
        spin.setFocus()
        spin.selectAll()
        QtTest.QTest.keyClicks(spin, "500", QtCore.Qt.NoModifier, 40)
        _wait_live()
        assert len(applied) == 2
        # another path, typed and the window closed
        maps = dlg._row_widgets["opt/shared_install"].edit
        maps.setFocus()  # (the number box is left)
        _wait_live(lambda: len(applied) > 2)
        assert len(applied) == 3
        QtTest.QTest.keyClicks(maps, r"C:\Shared", QtCore.Qt.NoModifier, 20)
        _wait_live()
        assert len(applied) == 3
        dlg.close_live()
        assert len(applied) == 4
    finally:
        caches.clear = real_clear
    assert app_settings().value("opt/history_mb", type=int) == 500
    assert app_settings().value("opt/shared_install") == r"C:\Shared"
    app_settings().remove("opt/shared_install")
    dlg.deleteLater()


def test_reset_all_settings_can_be_undone_to_the_values_just_before(win):
    """Reset All Settings resets the rows the search hides too; Undo Reset puts back the
    values from just before it (not the ones the window opened with)."""
    dlg = _dialog(win)
    try:
        dlg._row_widgets["view/nudge_step"].setValue(9)
        dlg._tabs.search.setText("toolbar")
        assert not dlg._btn_undo_reset.isVisible()
        dlg.reset_all()
        assert dlg._row_widgets["view/nudge_step"].value() == 1
        assert not dlg._btn_undo_reset.isHidden()
        dlg.undo_reset()
        assert dlg._row_widgets["view/nudge_step"].value() == 9 and dlg._btn_undo_reset.isHidden()
        # a change after the reset: Undo Reset goes (it would undo that too)
        dlg.reset_all()
        dlg._row_widgets["view/nudge_step"].setValue(4)
        dlg._update_marks()
        assert dlg._btn_undo_reset.isHidden()
    finally:
        dlg._tabs.search.setText("")
        dlg.close()


def test_a_refined_search_stays_on_a_page_that_still_matches(win):
    """Searching 'page', picking Pages and typing 'pages' stays there; a page
    the search drops goes to the first one that matches."""
    dlg = _dialog(win)
    try:
        tabs = dlg._tabs
        titles = [p.title for p in tabs.pages]
        k = titles.index("Pages")
        tabs.search.setText("page")
        tabs.search.flush()
        tabs.setCurrentIndex(k)
        tabs.search.setText("pages")
        tabs.search.flush()
        assert tabs.currentIndex() == k
        tabs.search.setText("zznomatch99")
        tabs.search.flush()
        tabs.search.setText("toolbar")
        tabs.search.flush()
        assert not tabs.list.item(tabs.currentIndex()).isHidden()
    finally:
        dlg._tabs.search.setText("")
        dlg.close()


def test_the_footer_says_when_changes_apply_and_keeps_reset_in_a_menu(win):
    dlg = _dialog(win, show=False)
    try:
        assert "as you edit" in dlg._when_note.text()
        names = [a.text() for a in dlg._btn_manage.menu().actions() if a.text()]
        assert names == ["Export…", "Import…", "Reset All Settings…"]
    finally:
        dlg.deleteLater()


# ------------------------------------------------------------------ one way to declare a row
def test_every_row_is_declared_once_with_a_tip_a_section_and_one_unit_form():
    """setting_rows.ROWS is the one declaration: each key once, each row with a tool tip and
    a named section, a label with a colon before a field and none on a check box, and the
    units written one way (px, ms, s, min)."""
    from ctgedit.ui.help import SETTINGS_PAGES
    from ctgedit.ui.prefs.setting_rows import ROWS

    keys = [r.key for r in ROWS]
    assert len(keys) == len(set(keys)), sorted({k for k in keys if keys.count(k) > 1})
    pages = []
    for r in ROWS:
        assert r.tip, r.key
        assert r.section, r.key  # (every section has a name)
        if r.page not in pages:
            pages.append(r.page)
        label = r.label if isinstance(r.label, str) else ""
        if label and r.kind == "bool":
            assert not label.endswith(":"), r.key
        elif label and r.kind != "widget":
            assert label.endswith(":"), r.key
        assert r.suffix.strip() not in ("minutes", "seconds", "pixels", "msec", "sec"), r.key
        if r.enable_with:
            assert r.enable_with in keys and keys.index(r.enable_with) < keys.index(r.key), r.key
    assert tuple(pages) == SETTINGS_PAGES


def test_settings_from_the_simulate_window_without_an_editor_window():
    """The Simulate window's Settings button opens Settings at its Simulate page, also with
    no editor window open; a change there applies at once."""
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog
    from ctgedit.ui.simulate import options

    _app()
    dlg = SettingsDialog(None, page="Simulate")
    dlg.show()
    try:
        QtTest.QTest.qWait(50)
        assert dlg._tabs.tabText(dlg._tabs.currentIndex()) == "Simulate"
        before = options.get("autorun")
        dlg._set_row_value("sim/autorun", not before)
        _wait_live(lambda: options.get("autorun") is (not before))
        assert options.get("autorun") is (not before)
        dlg.undo_changes()
        assert options.get("autorun") is before
    finally:
        dlg.close()
        dlg.deleteLater()


def _all_built(dlg):
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog

    end = QtCore.QDeadlineTimer(10000)
    while dlg._unbuilt and not end.hasExpired():
        QtTest.QTest.qWait(10)
    assert not dlg._unbuilt and list(dlg._built_widgets) == [
        s.key for s in SettingsDialog.ROWS if s.kind != "action"
    ]


def test_the_window_opens_with_its_first_page_and_the_others_follow(win, monkeypatch):
    from ctgedit.ui.help import SETTINGS_PAGES
    from ctgedit.ui.prefs.keymap_page import KeymapPage

    fills = []
    refresh = KeymapPage.refresh
    monkeypatch.setattr(KeymapPage, "refresh", lambda self: (fills.append(1), refresh(self)))
    dlg = _dialog(win, show=False)
    assert [dlg._tabs.list.item(k).text() for k in range(dlg._tabs.count())] == list(SETTINGS_PAGES)
    assert list(dlg._unbuilt) == list(SETTINGS_PAGES[1:]) and not fills
    dlg.show()
    _all_built(dlg)
    assert len(fills) == 1
    tops = [p.y() for p in dlg._tabs.pages]
    assert tops == sorted(set(tops)) and not any(p.isHidden() for p in dlg._tabs.pages)
    assert dlg._tabs.scroll.verticalScrollBar().value() == 0
    assert dlg._btn_undo_reset.isHidden()
    assert not dlg._btn_undo.isEnabled() and not dlg._btn_undo_last.isEnabled()
    dlg.close()


def _top_of(dlg, title):
    page = dlg._tabs.pages[dlg._tabs.indexOf(title)]
    assert dlg._tabs.currentWidget() is page
    return page.mapTo(dlg._tabs.scroll.viewport(), QtCore.QPoint(0, 0)).y()


def test_a_page_asked_for_is_shown_at_the_top_while_the_ones_below_follow(win):
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog

    dlg = SettingsDialog(win, page="Canvas")
    assert "Canvas" not in dlg._unbuilt and "Editing" in dlg._unbuilt
    dlg.show()
    _all_built(dlg)
    QtWidgets.QApplication.processEvents()
    assert _top_of(dlg, "Canvas") == 0
    dlg.close()
    # one clicked in the list before it is built
    dlg = _dialog(win)
    assert "Pages" in dlg._unbuilt
    dlg._tabs.list.setCurrentRow(dlg._tabs.indexOf("Pages"))
    assert _top_of(dlg, "Pages") == 0
    _all_built(dlg)
    QtWidgets.QApplication.processEvents()
    assert _top_of(dlg, "Pages") == 0
    dlg.close()


def test_every_row_answers_before_its_page_is_built(win):
    # the search
    dlg = _dialog(win, show=False)
    dlg._tabs.search.setText("arrow key")
    dlg._tabs.search.flush()
    assert not dlg._tabs.list.item(dlg._tabs.indexOf("Keyboard")).isHidden()
    dlg.close()
    # a change on the first page: it alone differs, and it can be undone
    dlg = _dialog(win)
    assert dlg._unbuilt
    combo = dlg._built_widgets["ui/density"]
    combo.setCurrentIndex((combo.currentIndex() + 1) % combo.count())
    assert dlg._btn_undo.isEnabled()
    dlg.close_live()
    dlg = _dialog(win, show=False)
    assert dlg._changed_rows(dlg._defaults, dlg._values()) == ["Density"]
    dlg.close()
    dlg = _dialog(win, show=False)
    dlg.reset_all()
    assert dlg._changed_rows(dlg._defaults, dlg._values()) == []
    dlg.undo_reset()
    assert dlg._changed_rows(dlg._defaults, dlg._values()) == ["Density"]
    dlg.reset_all()
    dlg.close()


def test_tab_goes_from_one_page_to_the_next(win):
    from ctgedit.ui.tab_order import stops

    dlg = _dialog(win)
    _all_built(dlg)
    first, second = (stops(dlg._tabs.pages[k]) for k in (0, 1))
    first[-1].setFocus()
    QtTest.QTest.keyClick(first[-1], QtCore.Qt.Key_Tab)
    assert dlg.focusWidget() is second[0]
    dlg.close()
