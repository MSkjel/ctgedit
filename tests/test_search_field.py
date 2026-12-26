"""The Search field at the right of the menu bar."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from qtkit import app as _app


def _pump(n=6):
    for _ in range(n):
        _app().processEvents()


@pytest.fixture()
def win():
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1600, 1000)
    w.show()
    _pump()
    yield w
    w.palette_popup.hide()
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _pump()


def test_the_search_field_and_the_run_commands_are_at_the_right_of_the_menus(win):
    hs = win.header_search
    corner = win.menuBar().cornerWidget(QtCore.Qt.TopRightCorner)
    assert hs.parentWidget() is corner
    assert hs.field.placeholderText() == "Search"
    assert hs._chip.text() == "Ctrl+K"
    lay = corner.layout()
    order = [lay.itemAt(k).widget() for k in range(lay.count())]
    assert order[0] is hs
    assert [b.defaultAction() for b in order[1:]] == [win.act_compile, win.act_simulate, win.act_run]
    assert [b.text() for b in order[1:]] == ["Compile", "Simulate", "Run"]
    # they keep these short names when the command's own changes
    win.act_run.setText("Open Runtime Manager")
    assert order[3].text() == "Run" and order[3].accessibleName() == "Open Runtime Manager"
    # Focus Mode hides the row; the search still opens from its key
    win.act_focus_mode.trigger()
    _pump()
    try:
        assert win.menuBar().height() == 0
        win.act_palette.trigger()
        _pump()
        assert win.palette_popup.isVisible()
    finally:
        win.palette_popup.hide()
        win.act_focus_mode.trigger()


def test_typing_rect_shows_rectangle_under_the_field(win):
    hs = win.header_search
    p = win.palette_popup
    hs.field.setFocus(QtCore.Qt.OtherFocusReason)
    QtWidgets.QApplication.sendEvent(
        hs.field, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_R, QtCore.Qt.NoModifier, "r")
    )
    _pump()
    assert p.isVisible() and p._edit.text() == "r"
    p._edit.setText("rect")
    first = next(r for r in p._list.rows() if r.selectable)
    assert first.text == "Rectangle"
    # under the field, its right end under the field's
    f = hs.field
    top = f.mapToGlobal(QtCore.QPoint(0, f.height())).y()
    assert p.y() >= top
    right = f.mapToGlobal(QtCore.QPoint(f.width(), 0)).x()
    assert abs(p.geometry().right() - right) <= 6 or p.x() <= f.mapToGlobal(QtCore.QPoint(0, 0)).x()
    assert hs.field.text() == ""
    p.hide()
    _pump()
    # the keyboard goes back to the page, not into the field (it would open again)
    assert not hs.field.hasFocus()


def test_a_click_on_the_field_opens_the_palette(win):
    hs = win.header_search
    p = win.palette_popup
    ev = QtGui.QFocusEvent(QtCore.QEvent.FocusIn, QtCore.Qt.MouseFocusReason)
    hs.eventFilter(hs.field, ev)
    _pump()
    assert p.isVisible() and p._edit.text() == ""
    p.hide()
    # focus coming back when the palette closes does not open it again
    ev = QtGui.QFocusEvent(QtCore.QEvent.FocusIn, QtCore.Qt.PopupFocusReason)
    hs.eventFilter(hs.field, ev)
    _pump()
    assert not p.isVisible()


@pytest.mark.parametrize(
    "width,scale,state",
    [(1600, 1.0, "wide"), (960, 1.0, "narrow"), (1100, 1.5, "narrow"), (900, 1.5, "button")],
)
def test_the_field_narrows_with_the_window(win, width, scale, state):
    from ctgedit.ui.style import theme

    try:
        theme.apply_theme(_app(), "dark", scale)
        win.resize(width, 900)
        _pump(10)
        hs = win.header_search
        assert hs.fit() == state
        if state == "button":
            assert hs.button.isVisibleTo(hs) and not hs.field.isVisibleTo(hs)
            hs.button.click()
            _pump()
            assert win.palette_popup.isVisible()
        else:
            assert hs.field.width() == theme.px(hs.WIDE if state == "wide" else hs.NARROW)
        # nothing runs into the menus
        corner = win.menuBar().cornerWidget(QtCore.Qt.TopRightCorner)
        assert corner.x() >= hs._menus_width() and corner.geometry().right() <= win.menuBar().width()
    finally:
        theme.apply_theme(_app(), "dark", 1.0)


def test_the_commands_stand_clear_of_the_menus_after_every_resize(win):
    corner = win.menuBar().cornerWidget(QtCore.Qt.TopRightCorner)
    for width in (1600, 1024, 820, 720, 1600, 820):
        win.resize(width, 900)
        _pump(3)
        assert corner.width() == corner.sizeHint().width(), width
        assert corner.x() >= win.header_search._menus_width(), width
        assert corner.geometry().right() < win.menuBar().width(), width


def test_the_field_narrows_before_the_buttons_lose_their_names(win):
    from ctgedit.ui.style.theme import px

    hs, bar = win.header_search, win.menuBar()
    named = hs._companion_width(QtCore.Qt.ToolButtonTextBesideIcon)
    icons = hs._companion_width(QtCore.Qt.ToolButtonIconOnly)

    def at(room):
        bar.resize(hs._menus_width() + px(24) + room, bar.height())
        return hs.fit(), hs.companions_named()

    assert at(px(hs.WIDE) + named) == ("wide", True)
    assert at(px(hs.NARROW) + named) == ("narrow", True)
    assert at(px(hs.NARROW) + icons) == ("narrow", False)
    assert at(px(28) + icons) == ("button", False)


def test_every_menu_stays_in_view_down_to_the_magnifiers_alone(win):
    bar = win.menuBar()
    for width in range(1200, 720, -20):
        win.resize(width, 900)
        _pump()
        last = bar.actions()[-1]
        assert bar.actionGeometry(last).right() < bar.cornerWidget(QtCore.Qt.TopRightCorner).x(), width


def test_a_low_screen_holds_the_window_with_every_panel_open(win, fx_page):
    win.open_document(fx_page("FxShapes"))
    win._show_findings("page")
    for dock in (win.dock_history, win.dock_tags, win.dock_library):
        dock.show()
        dock.raise_()
    _pump()
    assert win.minimumSizeHint().height() < 470
    win.resize(1366, 500)
    _pump()
    assert win.height() == 500


def test_the_new_settings_are_declared():
    from ctgedit.ui.prefs import settings as ST

    assert ST.SETTINGS_KEYS["ui/palette_pins"] is None
    assert ST.SETTINGS_KEYS["help/zoom"] == 0
    assert "help/splitter" in ST.SETTINGS_KEYS
    assert ST.key_group("ui/palette_pins") == "Toolbars and menus"
    assert ST.key_group("help/splitter") == "Window layout and workspaces"
    assert ST.key_group("help/zoom") == "Options"


def test_f1_on_the_search_opens_its_help(win):
    from ctgedit.ui import help as UH

    assert UH.topic_for(win.header_search.field) == "the-window#search"
    assert UH.topic_for(win.palette_popup._edit) == "the-window#search"
    from ctgedit import help as H

    assert "search" in H.anchors("the-window") and "quick-open" in H.anchors("the-window")
    assert "prefixes" in H.anchors("the-window") and "the-tool-box" in H.anchors("the-window")
    assert "using-the-manual" in H.anchors("index")
