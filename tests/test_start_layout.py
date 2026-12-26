"""The window with no page open: the start page alone; the panels come back as they were."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402
from PySide6 import QtCore  # noqa: E402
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

    def new(width=1366):
        w = MainWindow()
        w.resize(width, 740)
        w.show()
        _pump()
        made.append(w)
        return w

    new.page = fx_page("FxShapes")
    new.made = made
    yield new
    for w in made:
        for e in w._docs:
            e["doc"].dirty = False
        if w in MainWindow.instances:
            MainWindow.instances.remove(w)
        w.hide()
        w.deleteLater()


def _docks():
    from ctgedit.ui.window.start_layout import PAGE_DOCKS

    return PAGE_DOCKS + ("dock_findings",)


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


def test_a_start_restores_the_layout_once_and_nothing_covers_the_menus(make, monkeypatch):
    w = make()
    w.open_document(make.page)
    _pump()
    w.save_prefs()

    from ctgedit.ui.main_window import MainWindow

    calls, restore = [], MainWindow.restoreState
    monkeypatch.setattr(MainWindow, "restoreState", lambda self, *a: calls.append(1) or restore(self, *a))
    w2 = MainWindow()
    make.made.append(w2)
    w2.restore_session(defer=True)
    w2.resize(1366, 740)
    w2.show()
    _pump()
    assert w2.dock_objects.isVisible() and len(calls) == 1
    bar = w2.menuBar()
    for a in bar.actions():
        at = bar.mapTo(w2, bar.actionGeometry(a).center())
        assert w2.childAt(at) is bar, a.text()


def test_reset_ui_layout_gives_the_panels_of_a_first_start(make):
    w = make()
    w.open_document(make.page)
    _pump()

    def look():
        return {
            d.objectName(): (
                d.isHidden(),
                d.isFloating(),
                d.width() if n in ("dock_objects", "dock_props") else 0,
            )
            for n, d in ((n, getattr(w, n)) for n in _docks())
        }

    first = look()
    w._on_hide_toggled(0, True)
    w.dock_objects.setFloating(True)
    w.dock_history.show()
    w.dock_navigator.show()
    w.dock_findings.show()
    w.dock_tags.hide()
    w.resizeDocks([w.dock_props], [420], QtCore.Qt.Horizontal)
    _pump()
    assert look() != first
    w.act_reset_ui.trigger()
    _pump()
    assert look() == first and w.tabifiedDockWidgets(w.dock_objects)
    assert w._hidden_roots == {0}
    # with no page the panels wait for one
    w.close_all_tabs()
    _pump()
    w.act_reset_ui.trigger()
    _pump()
    assert _shown(w) == []


def test_a_wide_window_starts_with_wider_side_panels(make):
    from ctgedit.ui.window.start_layout import SIDE_FROM, SIDE_SHARE

    def sides(w):
        return [w.dock_objects.width(), w.dock_props.width()]

    w = make()
    w.open_document(make.page)
    _pump()
    more = round((3440 - SIDE_FROM) * SIDE_SHARE)
    first = [n + more for n in sides(w)]
    w.close_all_tabs()
    wide = make(3440)
    wide.open_document(make.page)
    _pump()
    assert sides(wide) == first
    # the user's own widths stay as they are when the last page closes and the next opens
    wide.resizeDocks([wide.dock_props], [300], QtCore.Qt.Horizontal)
    _pump()
    mine = sides(wide)
    wide.close_all_tabs()
    wide.open_document(make.page)
    _pump()
    assert sides(wide) == mine
    wide.act_reset_ui.trigger()
    _pump()
    assert sides(wide) == first
