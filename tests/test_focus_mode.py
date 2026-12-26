"""View > Layout > Focus Mode: the panels and the menu bar give the page the room, and come back
as they were in one step (ui/window/focus_mode.py)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402
from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402
from qtkit import app as _app  # noqa: E402

PAGE = "FxShapes"


def _pump(n=8):
    app = _app()
    for _ in range(n):
        app.processEvents()


@pytest.fixture()
def win(fx_page):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1280, 720)
    w.show()
    w.open_document(fx_page(PAGE))
    _pump()
    yield w
    w.doc = None
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _pump(2)


def _share(w) -> float:
    vp = w.view.viewport()
    return vp.width() * vp.height() / float(w.width() * w.height())


def _widths(w) -> dict:
    """The width of each panel the user sees (a panel behind another's tab has none)."""
    return {
        d.objectName(): d.width()
        for d in (w.dock_objects, w.dock_library, w.dock_tags, w.dock_props)
        if d.isVisible() and not d.visibleRegion().isEmpty()
    }


def _hidden(w) -> dict:
    return {d.objectName(): d.isHidden() for d in w.findChildren(QtWidgets.QDockWidget)}


def _toggle(w):
    w.act_focus_mode.trigger()
    _pump()


def _key(k, mod=QtCore.Qt.NoModifier):
    app = _app()
    QtTest.QTest.keyClick(app.activePopupWidget() or app.focusWidget(), k, mod)
    _pump()


def _tap_alt():
    QtTest.QTest.keyPress(_app().focusWidget(), QtCore.Qt.Key_Alt, QtCore.Qt.AltModifier)
    QtTest.QTest.keyRelease(_app().focusWidget(), QtCore.Qt.Key_Alt)
    _pump()


def test_the_page_gets_the_window_and_everything_comes_back(win):
    assert win.act_focus_mode.isCheckable()
    win.dock_history.show()
    _pump()
    before, hidden, widths = _share(win), _hidden(win), _widths(win)
    assert {"dock_objects", "dock_props"} <= set(widths)
    _toggle(win)
    assert _share(win) >= 0.75 > before
    assert win.menuBar().height() == 0 and win.tool_row.isVisible()
    assert all(_hidden(win).values())

    # a panel opened meanwhile shows without ending it
    win.act_go_tags.trigger()
    _pump()
    assert win.dock_tags.isVisible() and win.act_focus_mode.isChecked()

    _toggle(win)
    assert _hidden(win) == hidden and win.menuBar().height() > 0
    assert _widths(win) == pytest.approx(widths, abs=2)
    assert abs(_share(win) - before) < 0.02


def test_the_floating_state_from_before_comes_back(win):
    win.dock_library.setFloating(True)
    _pump()
    _toggle(win)
    assert win.dock_library.isHidden()
    _toggle(win)
    assert win.dock_library.isFloating() and not win.dock_library.isHidden()


def test_the_zoom_stays_on_a_page_zoomed_by_hand(win):
    win.view.set_zoom(3.0)
    _pump()
    zoom = win.view.zoom()
    _toggle(win)
    assert win.view.zoom() == pytest.approx(zoom)
    _toggle(win)
    assert win.view.zoom() == pytest.approx(zoom)


def test_alt_shows_the_menus_while_they_have_the_keyboard(win):
    win.activateWindow()
    win.view.setFocus()
    _toggle(win)
    bar = win.menuBar()
    _tap_alt()
    assert bar.height() > 0 and bar.activeAction() is bar.actions()[0]
    _key(QtCore.Qt.Key_Right)
    _key(QtCore.Qt.Key_Down)
    assert _app().activePopupWidget().title() == "&Edit"
    _key(QtCore.Qt.Key_Escape)
    assert bar.height() > 0
    _key(QtCore.Qt.Key_Escape)
    assert bar.height() == 0 and win.view.hasFocus()
    # Alt and a digit is another key: the bar does not flash
    QtTest.QTest.keyPress(win.view, QtCore.Qt.Key_Alt, QtCore.Qt.AltModifier)
    assert bar.height() == 0
    QtTest.QTest.keyClick(win.view, QtCore.Qt.Key_F, QtCore.Qt.AltModifier)
    QtTest.QTest.keyRelease(win.view, QtCore.Qt.Key_Alt)
    _pump()
    assert _app().activePopupWidget().title() == "&File"
    _app().activePopupWidget().close()


def test_the_search_opens_from_its_key(win):
    _toggle(win)
    win.act_palette.trigger()
    _pump()
    assert win.palette_popup.isVisible()
    win.palette_popup.hide()


def test_it_ends_with_the_last_page_and_the_next_start_has_the_panels(win, fx_page):
    hidden = _hidden(win)
    _toggle(win)
    win.save_prefs()
    win.close_all_tabs()
    _pump()
    assert not win.act_focus_mode.isChecked() and win.menuBar().height() > 0
    win.open_document(fx_page(PAGE))
    _pump()
    assert _hidden(win) == hidden
    win.close_all_tabs()  # (a page is open in one window only)

    from ctgedit.ui.main_window import MainWindow

    w2 = MainWindow()
    try:
        w2.restore_session(reopen=False)
        w2.open_document(fx_page(PAGE))
        w2.show()
        _pump()
        assert _hidden(w2) == hidden and w2.menuBar().height() > 0
    finally:
        MainWindow.instances.remove(w2)
        w2.hide()
        w2.deleteLater()


def test_reset_ui_layout_ends_it(win):
    hidden = _hidden(win)
    _toggle(win)
    win.act_reset_ui.trigger()
    _pump()
    assert not win.act_focus_mode.isChecked() and win.menuBar().height() > 0
    assert _hidden(win) == hidden
