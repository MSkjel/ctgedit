"""The window with no page open: the start page alone; the panels come back as they were."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402
from qtkit import app as _app  # noqa: E402


def _pump(n=6):
    app = _app()
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def make(fx_page):
    """A new shown window; ``make.page``: a page of the test's copy of the fake install."""
    _app()
    from ctgedit.ui.main_window import MainWindow

    made = []

    def new():
        w = MainWindow()
        w.resize(1366, 740)
        w.show()
        _pump()
        made.append(w)
        return w

    new.page = fx_page("FxShapes")
    yield new
    for w in made:
        for e in w._docs:
            e["doc"].dirty = False
        if w in MainWindow.instances:
            MainWindow.instances.remove(w)
        w.hide()
        w.deleteLater()


def _shown(w):
    from ctgedit.ui.window.start_layout import PAGE_DOCKS

    return [n for n in PAGE_DOCKS if not getattr(w, n).isHidden()]


def test_with_no_page_the_start_page_has_the_window(make):
    w = make()
    assert w.nothing_open() and w.start_page.isVisible()
    assert _shown(w) == [] and not w.tool_row.isVisible()
    assert w.start_page.width() >= w.width() - 4
    # the commands at the right of the menus stay
    assert w.header_search.isVisible() and w.header_buttons[0].isVisible()


def test_the_panels_come_back_with_a_page_and_go_with_the_last_one(make):
    w = make()
    w.open_document(make.page)
    _pump()
    before = _shown(w)
    assert {"dock_objects", "dock_props"} <= set(before) and w.tool_row.isVisible()
    wide = w.dock_props.width()
    w.close_all_tabs()
    _pump()
    assert w.nothing_open() and _shown(w) == [] and not w.tool_row.isVisible()
    w.open_document(make.page)
    _pump()
    assert _shown(w) == before and w.tool_row.isVisible()
    assert abs(w.dock_props.width() - wide) <= 2


def test_a_panel_the_user_closed_stays_closed(make):
    w = make()
    w.open_document(make.page)
    w.dock_props.hide()
    _pump()
    w.close_all_tabs()
    _pump()
    w.open_document(make.page)
    _pump()
    assert w.dock_props.isHidden() and not w.dock_objects.isHidden()


def test_a_panel_shown_on_the_start_page_stays_with_the_page(make):
    w = make()
    w.open_document(make.page)
    w.dock_library.hide()
    w.close_all_tabs()
    _pump()
    w.dock_library.show()
    w.open_document(make.page)
    _pump()
    assert not w.dock_library.isHidden() and not w.dock_objects.isHidden()


def test_the_panels_come_back_after_a_restart_with_no_page(make):
    """The kept layout is the one of the page, not the start page's without panels."""
    w = make()
    w.open_document(make.page)
    w.dock_history.show()
    _pump()
    before = _shown(w)
    w.close_all_tabs()
    _pump()
    w.save_prefs()
    w2 = make()
    w2.restore_session(reopen=False)
    _pump()
    assert _shown(w2) == []
    w2.open_document(make.page)
    _pump()
    assert _shown(w2) == before
