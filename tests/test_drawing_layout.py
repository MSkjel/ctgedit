"""View > Layout > More Room for Drawing: the panels and the ribbon give the page the room, and come
back as they were in one step (ui/window/drawing_room.py)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402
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


def _left(w):
    return (w.dock_objects, w.dock_library, w.dock_tags)


def _widths(w) -> dict:
    """The width of each panel the user sees (a panel behind another's tab has none)."""
    return {
        d.objectName(): d.width()
        for d in _left(w) + (w.dock_props,)
        if d.isVisible() and not d.visibleRegion().isEmpty()
    }


def _toggle(w, on):
    w.act_drawing_room.setChecked(on)
    w._toggle_drawing_room()
    _pump()


def test_the_command_is_in_the_view_menu_with_a_free_key(win):
    from ctgedit.ui.prefs import keymap

    assert win.act_drawing_room.isCheckable()
    assert keymap.keys_of(win.act_drawing_room) == ["Ctrl+Shift+F1"]
    others = [
        c.label
        for c in keymap.commands(win)
        if c.action is not None
        and c.action is not win.act_drawing_room
        and "Ctrl+Shift+F1" in keymap.keys_of(c.action)
    ]
    assert not others
    rows = [c for c in keymap.commands(win) if c.action is win.act_drawing_room]
    assert rows and rows[0].crumb.startswith("View")


def test_at_1280_by_720_the_canvas_gets_half_the_window_and_everything_comes_back(win):
    assert win.width() == 1280 and win.height() == 720
    before = _share(win)
    shown = {d.objectName(): d.isHidden() for d in win.findChildren(type(win.dock_props))}
    widths = _widths(win)
    assert {"dock_objects", "dock_props"} <= set(widths)
    ribbon_h = win.ribbon.height()
    assert not win.act_collapse_ribbon.isChecked()

    _toggle(win, True)
    on = _share(win)
    print("canvas share at 1280 x 720: %.3f before, %.3f in the mode" % (before, on))
    assert on >= 0.5, (before, on)
    assert on > before
    assert all(d.isHidden() for d in _left(win))
    assert win.dock_props.isVisible()
    assert win.act_collapse_ribbon.isChecked() and win.ribbon.height() < ribbon_h
    assert win.drawing_room_on()

    # a panel opened in the mode shows without leaving it
    win.act_go_tags.trigger()
    _pump()
    assert win.dock_tags.isVisible() and win.act_drawing_room.isChecked()
    win.act_go_page.trigger()
    _pump()

    _toggle(win, False)
    assert not win.drawing_room_on()
    assert {d.objectName(): d.isHidden() for d in win.findChildren(type(win.dock_props))} == shown
    assert _widths(win) == pytest.approx(widths, abs=2)
    assert not win.act_collapse_ribbon.isChecked() and win.ribbon.height() == ribbon_h
    assert abs(_share(win) - before) < 0.02


def test_the_ribbon_and_floating_state_from_before_come_back(win):
    win.act_collapse_ribbon.setChecked(True)
    win.dock_library.setFloating(True)
    _pump()
    _toggle(win, True)
    assert win.dock_library.isHidden()
    win.act_collapse_ribbon.setChecked(False)  # (the user's own change in the mode)
    _toggle(win, False)
    assert win.act_collapse_ribbon.isChecked()
    assert win.dock_library.isFloating() and not win.dock_library.isHidden()


def test_another_panel_changed_in_the_mode_keeps_the_users_choice(win):
    assert win.dock_history.isHidden()
    _toggle(win, True)
    win.dock_history.show()
    win.dock_props.hide()
    _pump()
    _toggle(win, False)
    assert win.dock_history.isVisible()
    assert win.dock_props.isHidden()
    assert all(not d.isHidden() for d in _left(win))


def test_the_mode_and_the_layout_before_it_survive_a_restart(win, fx_page):
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.prefs.settings import app_settings

    _toggle(win, True)
    win.save_prefs()
    assert app_settings().value("win/drawing_room", False, type=bool)

    w2 = MainWindow()
    try:
        w2.restore_session(reopen=False)
        w2.resize(1280, 720)
        w2.show()
        _pump()
        assert w2.act_drawing_room.isChecked() and w2.drawing_room_on()
        assert all(d.isHidden() for d in _left(w2))
        w2.act_drawing_room.setChecked(False)
        w2._toggle_drawing_room()
        _pump()
        assert all(not d.isHidden() for d in _left(w2))
        assert not w2.act_collapse_ribbon.isChecked()
        assert not app_settings().value("win/drawing_room", False, type=bool)
    finally:
        if w2 in MainWindow.instances:
            MainWindow.instances.remove(w2)
        w2.hide()
        w2.deleteLater()


def test_reset_ui_layout_ends_the_mode(win):
    from ctgedit.ui.prefs.settings import app_settings

    _toggle(win, True)
    win._reset_ui_layout()
    _pump()
    assert not win.act_drawing_room.isChecked() and not win.drawing_room_on()
    assert all(not d.isHidden() for d in _left(win))
    assert app_settings().value("win/drawing_room_state") is None
