"""A first launch: the start page names the install and links the help; with no install
found, the Open and New windows say so and what to do; Quick Open has a project to search;
the check panels greet a page not checked without alarm."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from qtkit import app as _app


def _pump(n=6):
    for _ in range(n):
        _app().processEvents()


@pytest.fixture()
def win():
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1400, 900)
    w.show()
    _pump()
    yield w
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _pump()


@pytest.fixture()
def no_install(tmp_path, monkeypatch):
    """No Plant SCADA install: an empty install folder, nothing else searched."""
    from ctgedit.infra import caches

    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("CTG_SCADA_ROOT", str(empty))
    monkeypatch.setenv("CTG_LIB_SIBLINGS", "0")
    for k in ("CTG_LIB_PATH", "CTG_SCADA_BIN"):
        monkeypatch.delenv(k, raising=False)
    caches.clear("refresh")
    yield
    caches.clear("refresh")


def test_the_start_page_names_the_install_and_links_the_help(win, fx_install):
    sp = win.start_page
    sp.refresh()
    assert "FxInstall" in sp._where.text() and "projects" in sp._where.text()
    links = sp._links.text()
    for attr in ("act_getting_started", "act_differences", "act_palette"):
        assert 'href="%s"' % attr in links
    assert "Ctrl+K" in links
    seen = []
    win.act_differences.triggered.connect(lambda *_a: seen.append("differences"))
    sp._links.linkActivated.emit("act_differences")
    assert seen == ["differences"]


def test_with_no_install_the_start_page_and_open_say_so(no_install, win):
    from ctgedit.ui.browser.dialog import MODE_NEW, MODE_OPEN, PageBrowserDialog

    win.start_page.refresh()
    assert "No Plant SCADA install was found" in win.start_page._where.text()
    dlg = PageBrowserDialog(MODE_OPEN, win)
    try:
        dlg.show()
        _pump()
        assert "No Plant SCADA install was found" in dlg.empty_text()
        assert "Shared install" in dlg.empty_text()
        btn = dlg.grid_empty.state.button
        assert btn is not None and btn.text() == "Browse…"
    finally:
        dlg.reject()
        dlg.deleteLater()
    dlg = PageBrowserDialog(MODE_NEW, win)
    try:
        dlg.set_kind("page")
        assert "No Plant SCADA install was found" in dlg.tpl_none_note.text()
        assert not dlg.ok_button.isEnabled()
    finally:
        dlg.reject()
        dlg.deleteLater()


def test_quick_open_with_no_page_and_no_recent_pages_searches_a_project(win, fx_install):
    from ctgedit.ui.prefs.settings import app_settings

    app_settings().setValue("mru", [])
    app_settings().remove("dir/open")
    win.quick_open()
    qo = win.quick_open_popup
    try:
        assert qo._project_dir
        assert qo._scope_btn.text().startswith("Project ")
        assert qo._list.count() > 1  # (the project's pages, not 'Open a page first')
    finally:
        qo.hide()


def test_the_check_panels_greet_a_page_not_checked_without_alarm(win, fx_page):
    win.open_document(fx_page("FxShapes"))
    _pump()
    panel = win.page_checks
    win._show_page_report()
    assert panel.again.text() == "Check"
    assert "Click Check to check it" in panel.empty.state.label.text()
    assert not panel.empty.state.icon_label.isVisibleTo(panel.empty.state)
    win._check_page(show=True)
    assert panel.again.text() == "Check Again"
    # a page without panes: the workspace panel says so
    win._show_sa_report()
    assert "has no Situational Awareness panes" in win.sa_checks.empty.state.label.text()


def test_settings_advanced_is_not_column_tuning():
    from ctgedit.ui.prefs.setting_rows import ROWS

    adv = [r for r in ROWS if r.page == "Advanced"]
    assert not [r.key for r in adv if r.key.startswith(("tables/", "tags/"))]
    assert {r.section for r in ROWS if r.key.startswith("tables/")} == {"Table columns"}
