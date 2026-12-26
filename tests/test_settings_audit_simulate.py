"""Simulate settings."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtTest, QtWidgets  # noqa: E402
from qtkit import app as _app

#: the Simulate window's keys before they were settings, with the editor's zoom commands on
#: the editor's keys and the panels on Alt+1 / Alt+2 (the editor's View > Panels keys)
OLD_KEYS = {
    "sim.run": ["F5"],
    "sim.pause": ["Shift+F5"],
    "sim.step": ["F10"],
    "sim.open_page": ["Ctrl+O"],
    "sim.copy_image": ["Ctrl+Shift+C"],
    "sim.inspector": ["Ctrl+I"],
    "sim.zoom_fit": ["Ctrl+0"],
    "sim.zoom_100": ["Ctrl+1"],
    "sim.zoom_in": ["Ctrl+=", "Ctrl++"],
    "sim.zoom_out": ["Ctrl+-"],
    "sim.inputs": ["Alt+1"],
    "sim.outputs": ["Alt+2"],
}


def _page(name="audit_sim"):
    from ctgedit.model.document import Geometry, GraphicObject, ObjectKind, Page

    p = Page(name=name)
    p.appearance.width, p.appearance.height = 400, 300
    p.appearance.background_colour = 0xFFFFFF
    o = GraphicObject(
        kind=ObjectKind.RECTANGLE, an=11, geometry=Geometry(x=100, y=100, extent_x=80, extent_y=60)
    )
    o.style.filled, o.style.fill_colour, o.style.line_colour = True, 0x00FF00, 0x00FF00
    o.raw["_type_code"] = 0x0F
    p.objects = [o]
    return p


class _Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def _sim():
    """A demo simulation that keeps the clock requests it gets."""
    from ctgedit.ui.simulate.sources import FakeSimulation

    class Recording(FakeSimulation):
        def __init__(self):
            super().__init__(clock=_Clock())
            self.asked = []

        def clock(self, mode, value=None):
            self.asked.append((mode, value))
            super().clock(mode, value)

    return Recording()


class _Env:
    def __init__(self, editor, sim):
        self.editor = editor
        self.sim = sim


@pytest.fixture()
def env():
    """An editor window (the Settings window's owner) and the application's Simulate window
    (the one the Settings window applies its Simulate page to), shown at 1200 x 900."""
    _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.simulate import window as SW
    from ctgedit.ui.simulate.canvas import SimCanvas

    saved = {k: getattr(SimCanvas, k) for k in ("RESERVED_KEYS", "keys_to_page")}
    for w in list(SW._WINDOWS):
        w.hide()
        w.deleteLater()
    SW._WINDOWS.clear()
    editor = MainWindow()
    sw = SW.simulate_window(create=True)
    sw.resize(1200, 900)
    sw.show()
    QtWidgets.QApplication.processEvents()
    yield _Env(editor, sw)
    sw.hide()
    sw.shut_down()
    sw.deleteLater()
    SW._WINDOWS.clear()
    if editor in MainWindow.instances:
        MainWindow.instances.remove(editor)
    editor.deleteLater()
    for k, v in saved.items():
        setattr(SimCanvas, k, v)
    QtWidgets.QApplication.processEvents()


def _settings(editor, page):
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog

    dlg = SettingsDialog(editor, page=page)
    dlg.show()
    QtWidgets.QApplication.processEvents()
    return dlg


def _wait(cond, ms=3000):
    """Past the Settings window's live apply (until ``cond()`` holds, at most ``ms``)."""
    QtTest.QTest.qWait(150)
    waited = 150
    while not cond() and waited < ms:
        QtTest.QTest.qWait(50)
        waited += 50
    return cond()


def _settle(ms=250):
    QtTest.QTest.qWait(ms)


def _keys(a):
    return [s.toString() for s in a.shortcuts()]


def _override(canvas, key, mods, text=""):
    ev = QtGui.QKeyEvent(QtCore.QEvent.ShortcutOverride, key, mods, text)
    ev.ignore()
    canvas.event(ev)
    return ev.isAccepted()


# ------------------------------------------------------------------ the defaults
def test_the_keys_and_the_tips_of_the_defaults(env):
    from ctgedit.ui.prefs import keymap
    from ctgedit.ui.simulate.canvas import SimCanvas

    sw = env.sim
    assert {cid: _keys(a) for cid, a in sw.sim_actions().items()} == OLD_KEYS
    assert {cid: ks for cid, (ks, _s) in keymap.sim_resolve()[0].items()} == OLD_KEYS
    assert SimCanvas.RESERVED_KEYS == frozenset(
        ("Ctrl+O", "Ctrl+I", "Ctrl+Shift+C", "Ctrl+0", "Ctrl+1", "Ctrl+=", "Ctrl++", "Ctrl+-")
    )
    assert sw.strip.act_step.toolTip() == "Run one page scan while the clock is paused (F10)"
    assert sw.strip.act_run.toolTip() == "Run the simulated clock (F5)"
    assert sw.dock_inputs.toggleViewAction().toolTip() == "Show or hide the Inputs panel (Alt+1)"
    assert sw.strip.speed.currentData() == 1.0


# ------------------------------------------------------------------ Settings > Keyboard
def _rows(page):
    from ctgedit.ui.prefs.keymap_page import ID_ROLE

    return {page.table.item(r, 0).data(ID_ROLE): r for r in range(page.table.rowCount())}


def _change(page, cid, key):
    ch = page.change(cid)
    ch.key1.setKeySequence(QtGui.QKeySequence(key))
    QtWidgets.QApplication.processEvents()
    return ch


def test_the_simulate_windows_keys_are_rows_of_settings_keyboard(env):
    from ctgedit.ui.prefs import keymap
    from ctgedit.ui.prefs.keymap_page import KEYS_ROLE
    from ctgedit.ui.prefs.settings import app_settings

    editor, sw = env.editor, env.sim
    sim = _sim()
    sp = sw.open_page("", page=_page(), sim=sim, run=False)
    _settle(100)
    editor_keys = {c.id: _keys(c.action) for c in keymap.commands(editor)}
    dlg = _settings(editor, "Keyboard")
    page = dlg._row_widgets["ui/prefs/keymap"]
    try:
        rows = _rows(page)
        for cid, keys in OLD_KEYS.items():
            r = rows[cid]
            assert page.table.item(r, 1).text() == "Simulate window"
            assert page.table.item(r, 2).data(KEYS_ROLE) == keys
            assert page.table.item(r, 3).text() == "Simulate"
            assert page.table.item(r, 4).text() == "Default"
        assert page.table.item(rows["sim.step"], 0).text() == "Step"
        # Step on F11: the editor has F11 too, but the two windows' keys never meet
        ch = _change(page, "sim.step", "F11")
        assert ch.conflict.isHidden()
        ch._ok()
        assert _wait(lambda: _keys(sw.strip.act_step) == ["F11"])
        assert app_settings().value("keys/sim.step") in (["F11"], "F11")
        assert page.table.item(_rows(page)["sim.step"], 4).text() == "User"
        assert sw.strip.act_step.toolTip() == ("Run one page scan while the clock is paused (F11)")
        # a key another of its commands has is named, and Use Anyway takes it
        ch = _change(page, "sim.step", "F5")
        assert ch.conflict.text() == "F5 is already Run."
        ch.use_anyway.click()
        assert _wait(lambda: _keys(sw.strip.act_step) == ["F5"] and _keys(sw.strip.act_run) == [])
        assert sw.strip.act_run.toolTip() == "Run the simulated clock"
        # Space is the simulated page's
        ch = _change(page, "sim.step", "Space")
        assert ch.conflict.text() == "Space is a key of the simulated page. Choose another key."
        assert not ch.use_anyway.isVisible() and not ch._ok_button.isEnabled()
        ch.reject()
        # Step back on F10 for the key test below
        ch = _change(page, "sim.step", "F10")
        ch._ok()
        assert _wait(lambda: _keys(sw.strip.act_step) == ["F10"])
    finally:
        dlg.close_live()
        dlg.deleteLater()
    # the editor's own commands kept their keys (Project > Run is still F5)
    assert {c.id: _keys(c.action) for c in keymap.commands(editor)} == editor_keys
    assert _keys(editor.act_run) == ["F5"]
    # the key runs the command in the Simulate window (focus outside the page)
    sw.activateWindow()
    assert QtTest.QTest.qWaitForWindowActive(sw, 2000)
    sw.input_tabs.setFocus()
    QtWidgets.QApplication.processEvents()
    t0 = sim.clock_state().time
    QtTest.QTest.keyClick(sw.input_tabs, QtCore.Qt.Key_F10)
    QtWidgets.QApplication.processEvents()
    assert sim.clock_state().time == t0 + 0.25
    assert sp is sw.current()


def test_open_page_without_a_key_lets_the_page_have_ctrl_o(env):
    """The keys of Open Page, Copy Image and the Inspector stay the window's while the page
    has the keyboard: they follow Settings > Keyboard."""
    from ctgedit.ui.simulate.canvas import SimCanvas

    editor, sw = env.editor, env.sim
    sp = sw.open_page("", page=_page(), sim=_sim(), run=False)
    _settle(100)
    cv = sp.canvas
    Ctrl = QtCore.Qt.ControlModifier
    assert not _override(cv, QtCore.Qt.Key_O, Ctrl, "\x0f")  # Open Page's (as before)
    dlg = _settings(editor, "Keyboard")
    try:
        page = dlg._row_widgets["ui/prefs/keymap"]
        ch = page.change("sim.open_page")
        ch.remove.click()
        assert _wait(lambda: _keys(sw.page_bar.act_open_page) == [])
        ch = _change(page, "sim.inspector", "Ctrl+Alt+I")
        ch._ok()
        assert _wait(lambda: "Ctrl+Alt+I" in SimCanvas.RESERVED_KEYS)
    finally:
        dlg.close_live()
        dlg.deleteLater()
    assert SimCanvas.RESERVED_KEYS == frozenset(
        ("Ctrl+Alt+I", "Ctrl+Shift+C", "Ctrl+0", "Ctrl+1", "Ctrl+=", "Ctrl++", "Ctrl+-")
    )
    assert sw.page_bar.act_open_page.toolTip().endswith("in this simulation")  # (no key named)
    assert _override(cv, QtCore.Qt.Key_O, Ctrl, "\x0f")  # the page's now
    assert _override(cv, QtCore.Qt.Key_I, Ctrl, "\x09")
    assert not _override(cv, QtCore.Qt.Key_I, Ctrl | QtCore.Qt.AltModifier)
    got = []
    cv.inputEvent.connect(got.append)
    QtTest.QTest.keyClick(cv, QtCore.Qt.Key_O, Ctrl)
    assert [(e.kind, e.key, e.modifiers) for e in got if e.kind == "key"] == [("key", "O", 2)]


@pytest.fixture()
def docked():
    """An editor window, shown, with the Simulate window docked in it (not floating). No key
    of these tests reaches Project > Run or File > Open (never a compile, a run or a dialog)."""
    _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.simulate import window as SW
    from ctgedit.ui.simulate.canvas import SimCanvas

    saved = {k: getattr(SimCanvas, k) for k in ("RESERVED_KEYS", "keys_to_page")}
    for w in list(SW._WINDOWS):
        w.hide()
        w.deleteLater()
    SW._WINDOWS.clear()
    app_settings().setValue("simulate/dock_floating", False)
    editor = MainWindow()
    editor.resize(1200, 800)
    editor.show()
    for a in (editor.act_run, editor.act_open):
        a.triggered.disconnect()
    SW.open_simulation("", page=_page(), sim=_sim(), host=editor)
    sw = SW.simulate_window(create=False)
    for a in (sw.page_bar.act_open_page, sw.page_bar.act_inspect, sw.page_bar.act_copy):
        a.triggered.disconnect()
    QtWidgets.QApplication.processEvents()
    yield _Env(editor, sw)
    for key in (QtCore.Qt.Key_Shift, QtCore.Qt.Key_Control):
        QtTest.QTest.keyRelease(editor.view, key, QtCore.Qt.NoModifier)
    editor.doc = None
    sw.release_host(editor)
    if editor in MainWindow.instances:
        MainWindow.instances.remove(editor)
    editor.close()
    sw.close()
    sw.deleteLater()
    SW._WINDOWS.clear()
    editor.deleteLater()
    for k, v in saved.items():
        setattr(SimCanvas, k, v)
    app_settings().setValue("simulate/dock_floating", False)
    QtWidgets.QApplication.processEvents()


def _press(widget, key, mods=QtCore.Qt.NoModifier):
    widget.setFocus()
    QtWidgets.QApplication.processEvents()
    QtTest.QTest.keyClick(widget, key, mods)
    QtWidgets.QApplication.processEvents()  # (the command runs after the key event)


def test_docked_the_windows_keys_work_in_it_and_the_editors_in_the_editor(docked):
    """Docked, the Simulate window's keys work while the focus is in it and the editor's in the
    editor, also a key both have (Ctrl+1: Zoom 100% in both)."""
    from ctgedit.ui.prefs import keymap

    editor, sw = docked.editor, docked.sim
    assert sw.is_docked() and not editor._sim_dock.isFloating()
    Qt = QtCore.Qt
    hits = []
    for cid, a in sw.sim_actions().items():
        a.triggered.connect(lambda *_a, cid=cid: hits.append(cid))
    editor.act_zoom_100.triggered.connect(lambda *_a: hits.append("editor zoom 100"))
    probe = QtGui.QAction("probe", editor)
    probe.setShortcut(QtGui.QKeySequence("Ctrl+Shift+F12"))
    probe.triggered.connect(lambda: hits.append("editor probe"))
    editor.addAction(probe)
    editor.activateWindow()
    assert QtTest.QTest.qWaitForWindowActive(editor, 2000)
    assert {a.shortcutContext() for a in sw._docked_scope_actions()} == {Qt.WidgetWithChildrenShortcut}
    # the built-in keys: Ctrl+1 is Zoom 100% in the editor and in here (each window's own)
    _press(editor.view, Qt.Key_1, Qt.ControlModifier)
    assert hits == ["editor zoom 100"]
    hits.clear()
    _press(sw.inputs, Qt.Key_1, Qt.ControlModifier)
    assert hits == ["sim.zoom_100"]
    hits.clear()
    _press(sw.inputs, Qt.Key_1, Qt.AltModifier)
    assert hits == ["sim.inputs"]
    hits.clear()
    _press(sw.inputs, Qt.Key_I, Qt.ControlModifier)
    _press(sw.inputs, Qt.Key_F5, Qt.ShiftModifier)
    assert hits == ["sim.inspector", "sim.pause"]
    hits.clear()
    # on the simulated page: the keys of Open Page, Copy Image and the Inspector stay the
    # window's (the page does not get them); Page Keys gives the page the others first
    cv = sw.current().canvas
    got = []
    cv.inputEvent.connect(lambda e: got.append(e.key) if e.kind == "key" else None)
    _press(cv, Qt.Key_I, Qt.ControlModifier)
    _press(cv, Qt.Key_2, Qt.ControlModifier)
    assert hits == ["sim.inspector"] and got == ["2"]
    hits.clear()
    got.clear()
    # a key of the user's own on the Inputs panel that an editor command has: no conflict
    # (the two never meet), each runs where its window has the focus
    assert keymap.conflicts(editor, "sim.inputs", ["Ctrl+Shift+F12"], None, {}) == []
    keymap.store_user_keys({"sim.inputs": ["Ctrl+Shift+F12"], "sim.outputs": ["Ctrl+Shift+F11"]})
    keymap.apply_everywhere()
    QtWidgets.QApplication.processEvents()
    assert _keys(sw.dock_inputs.toggleViewAction()) == ["Ctrl+Shift+F12"]
    _press(editor.view, Qt.Key_F12, Qt.ControlModifier | Qt.ShiftModifier)
    _press(editor.view, Qt.Key_F11, Qt.ControlModifier | Qt.ShiftModifier)
    assert hits == ["editor probe"]
    hits.clear()
    _press(sw.inputs, Qt.Key_F12, Qt.ControlModifier | Qt.ShiftModifier)
    _press(sw.inputs, Qt.Key_F11, Qt.ControlModifier | Qt.ShiftModifier)
    _press(sw.inputs, Qt.Key_1, Qt.AltModifier)  # (no command of it now)
    assert hits == ["sim.inputs", "sim.outputs"]
    hits.clear()
    # a window of its own: the keys work in all of it, as before
    sw.pop_out()
    QtWidgets.QApplication.processEvents()
    assert {a.shortcutContext() for a in sw._docked_scope_actions()} == {Qt.WindowShortcut}
    sw.activateWindow()
    assert QtTest.QTest.qWaitForWindowActive(sw, 2000)
    _press(sw.inputs, Qt.Key_F11, Qt.ControlModifier | Qt.ShiftModifier)
    assert hits == ["sim.outputs"]
    # and docked again: the window's own
    sw.dock_into(editor)
    QtWidgets.QApplication.processEvents()
    assert {a.shortcutContext() for a in sw._docked_scope_actions()} == {Qt.WidgetWithChildrenShortcut}


def test_a_garbled_check_box_option_is_its_default(env):
    """'maybe' stored for a check box that is on by default keeps it on."""
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.simulate import options

    st = app_settings()
    key = options.OPTIONS["autorun"][0]
    for raw, want in (
        ("maybe", True),
        ("off", False),
        ("No", False),
        ("0", False),
        ("false", False),
        (" yes ", True),
        ("1", True),
        ("true", True),
    ):
        st.setValue(key, raw)
        assert options.get("autorun") is want, raw
    # (every check box option: its own default, on or off)
    st.setValue(options.OPTIONS["new_tab_per_page"][0], "maybe")
    assert options.get("new_tab_per_page") is False
