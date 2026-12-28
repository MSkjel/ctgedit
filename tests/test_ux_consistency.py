"""The same view rules in every window."""

import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtTest, QtWidgets  # noqa: E402
from qtkit import app as _app

M = QtCore.Qt
SMALL = "FxShapes"


def _pump(n=3):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


def _wheel_event(widget, dx, dy, mods=M.NoModifier, at=None):
    pos = QtCore.QPointF(at) if at is not None else QtCore.QPointF(widget.rect().center())
    return QtGui.QWheelEvent(
        pos,
        QtCore.QPointF(widget.mapToGlobal(pos.toPoint())),
        QtCore.QPoint(0, 0),
        QtCore.QPoint(dx, dy),
        M.NoButton,
        mods,
        M.NoScrollPhase,
        False,
    )


def _key(widget, key, mods=M.NoModifier, text=""):
    """A key press to ``widget``'s own handler (the shortcut map of an active editor window
    would take Ctrl+- and the like first in the offscreen tests)."""
    widget.keyPressEvent(QtGui.QKeyEvent(QtCore.QEvent.KeyPress, key, mods, text))
    _pump(1)


@pytest.fixture(autouse=True)
def _no_animation(monkeypatch):
    monkeypatch.setenv("CTG_NO_ANIMATION", "1")


def _page(w=400, h=300, name="consistency"):
    from ctgedit.model.document import Geometry, GraphicObject, ObjectKind, Page

    p = Page(name=name)
    p.appearance.width, p.appearance.height = w, h
    p.appearance.background_colour = 0xFFFFFF
    o = GraphicObject(
        kind=ObjectKind.RECTANGLE, an=11, geometry=Geometry(x=100, y=100, extent_x=80, extent_y=60)
    )
    o.style.filled, o.style.fill_colour, o.style.line_colour = True, 0x00FF00, 0x00FF00
    o.raw["_type_code"] = 0x0F
    # a button (it takes input) at the bottom right
    b = GraphicObject(
        kind=ObjectKind.BUTTON, an=12, geometry=Geometry(x=w - 100, y=h - 60, extent_x=80, extent_y=40)
    )
    b.raw["_type_code"] = 0x1001
    p.objects = [o, b]
    return p


_KEEP = []


def _scene(w=6000, h=6000):
    from ctgedit.render.scene import PageScene

    sc = PageScene()
    sc.set_page(_page(w, h))
    _KEEP.append(sc)
    return sc


@pytest.fixture()
def sim():
    """A Simulate window with one tab on a demo simulation: (window, its page)."""
    _app()
    from ctgedit.ui.simulate.sources import FakeSimulation
    from ctgedit.ui.simulate.window import SimulateWindow

    win = SimulateWindow()
    sp = win.open_page("", page=_page(), sim=FakeSimulation(), run=False)
    win.resize(900, 700)
    win.show()
    QtTest.QTest.qWait(80)
    yield win, sp
    win.close()
    win.deleteLater()
    _pump()


@pytest.fixture()
def win(tmp_path, fx_page):
    """The editor window on a copy of FxShapes."""
    _app()
    from ctgedit.ui.main_window import MainWindow

    src = fx_page(SMALL)
    dst = tmp_path / os.path.basename(src)
    shutil.copy2(src, dst)
    w = MainWindow()
    w.open_document(str(dst))
    w.resize(1300, 900)
    w.show()
    _pump()
    w.view.fit()
    _pump()
    yield w
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


# ------------------------------------------------------------ 1: the Simulate zoom commands
def test_the_simulate_window_has_the_editors_zoom_commands_on_its_keys(sim):
    from ctgedit.ui.prefs import keymap
    from ctgedit.ui.editor import viewnav
    from ctgedit.ui.simulate.canvas import SimCanvas

    win, sp = sim
    cv = sp.canvas
    acts = win.sim_actions()
    for cid in ("sim.zoom_fit", "sim.zoom_100", "sim.zoom_in", "sim.zoom_out"):
        assert cid in acts and acts[cid] in win.page_bar.row.actions()
        assert cid in keymap.SIM_RESERVED
    keys = {cid: ks for cid, (ks, _s) in keymap.sim_resolve()[0].items()}
    assert keys["sim.zoom_fit"] == ["Ctrl+0"] and keys["sim.zoom_100"] == ["Ctrl+1"]
    assert keys["sim.zoom_in"] == ["Ctrl+=", "Ctrl++"] and keys["sim.zoom_out"] == ["Ctrl+-"]
    assert keys["sim.inputs"] == ["Alt+1"] and keys["sim.outputs"] == ["Alt+2"]
    # the keys stay the window's while the page has the keyboard
    assert {"Ctrl+0", "Ctrl+1", "Ctrl+=", "Ctrl+-"} <= set(SimCanvas.RESERVED_KEYS)
    fitted = cv.zoom()
    assert fitted == pytest.approx(cv.fit_zoom())
    cv.wheelEvent(_wheel_event(cv.viewport(), 0, 240, M.ControlModifier))
    assert cv.zoom() > fitted and not cv._auto_fit
    acts["sim.zoom_fit"].trigger()
    _pump()
    assert cv.zoom() == pytest.approx(cv.fit_zoom()) and cv._auto_fit
    acts["sim.zoom_100"].trigger()
    _pump()
    assert cv.zoom() == pytest.approx(1.0)
    acts["sim.zoom_in"].trigger()
    _pump()
    assert cv.zoom() == pytest.approx(viewnav.next_zoom_level(1.0, 1))
    acts["sim.zoom_out"].trigger()
    acts["sim.zoom_out"].trigger()
    _pump()
    assert cv.zoom() == pytest.approx(viewnav.next_zoom_level(1.0, -1))


# ------------------------------------------------------------ 2, 12, 17: limits, fit, slack
def test_the_simulate_zoom_limits_and_fit_rule_are_the_editors():
    _app()
    from ctgedit.ui.editor import viewnav
    from ctgedit.ui.editor.canvas import CanvasView
    from ctgedit.ui.simulate.canvas import SimCanvas

    ed = CanvasView()
    ed.setScene(_scene())
    ed.apply_nav_options()
    sim = SimCanvas(_scene())
    for v in (ed, sim):
        v.resize(500, 400)
        v.show()
    _pump()
    try:
        assert (
            SimCanvas.__module__
            and CanvasView.ZOOM_MIN == viewnav.ZOOM_MIN
            and CanvasView.ZOOM_MAX == viewnav.ZOOM_MAX
        )
        sim.set_zoom(1000.0)
        assert sim.zoom() == viewnav.ZOOM_MAX == 64.0
        sim.set_zoom(0.0001)
        assert sim.zoom() == viewnav.ZOOM_MIN == 0.02
        # one fit rule: the page plus the margin in the viewport, in both
        ed.fit()
        sim.fit_page()
        _pump()
        assert sim.zoom() == pytest.approx(ed.zoom(), rel=1e-3)
        assert sim.zoom() == pytest.approx(
            viewnav.fit_zoom(QtCore.QRectF(0, 0, 6000, 6000), sim.maximumViewportSize())
        )
        assert viewnav.FIT_MARGIN == 40
        # the slack to pan: a page corner comes to the middle at a high zoom, as in the editor
        sim.set_zoom(4.0)
        sim.centerOn(QtCore.QPointF(0, 0))
        c = sim.mapToScene(sim.viewport().rect().center())
        assert abs(c.x()) < 3 and abs(c.y()) < 3, (c.x(), c.y())
    finally:
        for v in (ed, sim):
            v.close()


def test_a_simulate_tabs_first_view_keeps_the_editors_opening_zoom_cap():
    """A small page opens in a Simulate tab at 200 % at most (as in the editor); the Fit
    Page command then fits it fully."""
    _app()
    from ctgedit.ui.window.tab_views import OPEN_ZOOM_CAP
    from ctgedit.ui.simulate.sources import FakeSimulation
    from ctgedit.ui.simulate.window import SimulateWindow

    win = SimulateWindow()
    try:
        sp = win.open_page("", page=_page(120, 80, "tiny"), sim=FakeSimulation(), run=False)
        win.resize(1000, 800)
        win.show()
        QtTest.QTest.qWait(120)
        cv = sp.canvas
        assert cv.zoom() == pytest.approx(OPEN_ZOOM_CAP) and cv._auto_fit and cv.fit_zoom() > OPEN_ZOOM_CAP
        win.resize(1100, 820)  # (a refit keeps the cap)
        QtTest.QTest.qWait(200)
        assert cv.zoom() == pytest.approx(OPEN_ZOOM_CAP)
        win.sim_actions()["sim.zoom_fit"].trigger()
        _pump()
        assert cv.zoom() == pytest.approx(cv.fit_zoom()) and cv.zoom() > OPEN_ZOOM_CAP
    finally:
        win.close()
        win.deleteLater()
        _pump()


# ------------------------------------------------------------ 3: the navigator's wheel
def test_the_navigator_takes_the_wheel_by_the_canvas_rules(win):
    from ctgedit.ui.editor.viewnav import WHEEL_ZOOM
    from ctgedit.ui.prefs.settings import app_settings

    v = win.view
    nav = win.navigator.map
    v.set_zoom(2.0)
    _pump()
    app_settings().setValue("opt/wheel_scrolls", True)
    try:
        v.apply_nav_options()
        vs = v.verticalScrollBar().value()
        nav.wheelEvent(_wheel_event(nav, 0, -120))
        assert v.zoom() == pytest.approx(2.0)  # (the wheel scrolls now)
        assert v.verticalScrollBar().value() > vs
        hs = v.horizontalScrollBar().value()
        nav.wheelEvent(_wheel_event(nav, 0, -120, M.ShiftModifier))
        assert v.horizontalScrollBar().value() > hs and v.zoom() == pytest.approx(2.0)
        nav.wheelEvent(_wheel_event(nav, 0, 120, M.ControlModifier))
        assert v.zoom() > 2.0  # (Ctrl zooms)
        app_settings().setValue("opt/wheel_scrolls", False)
        v.apply_nav_options()
        v.set_zoom(0.9)
        _pump()
        nav.wheelEvent(_wheel_event(nav, 0, 120))
        assert v.zoom() == pytest.approx(1.0)  # (it stops at 100 % ...)
        nav.wheelEvent(_wheel_event(nav, 0, 120))
        assert v.zoom() == pytest.approx(1.0)  # (... for one notch)
        nav.wheelEvent(_wheel_event(nav, 0, 120))
        assert v.zoom() > 1.0
        z = v.zoom()
        nav.wheelEvent(_wheel_event(nav, 0, 120, M.AltModifier))
        assert 1.0 < v.zoom() / z < WHEEL_ZOOM  # (Alt: finely)
    finally:
        app_settings().remove("opt/wheel_scrolls")
        v.apply_nav_options()


# ------------------------------------------------------------ 4, 5: the magnifier, the bitmap editor
def test_the_magnifier_follows_the_wheel_rules_and_the_zoom_keys(win):
    from ctgedit.ui.dialog.dialogs import ZoomWindow
    from ctgedit.ui.prefs.settings import app_settings

    z = ZoomWindow(win.view, win)
    try:
        z._set_factor(4)
        app_settings().setValue("opt/wheel_scrolls", True)
        z.wheelEvent(_wheel_event(z, 0, 120))
        assert z.factor() == 4  # (the plain wheel scrolls elsewhere)
        z.wheelEvent(_wheel_event(z, 0, 120, M.ControlModifier))
        assert z.factor() == 8
        app_settings().setValue("opt/wheel_scrolls", False)
        z.wheelEvent(_wheel_event(z, 0, -120))
        assert z.factor() == 4
        for _k in range(4):  # (Alt: a quarter notch each)
            z.wheelEvent(_wheel_event(z, 0, 120, M.AltModifier))
        assert z.factor() == 8
        # the editor's keys and the bare ones
        _key(z, M.Key_Minus, M.ControlModifier, "-")
        assert z.factor() == 4
        _key(z, M.Key_Minus, text="-")
        assert z.factor() == 2
        _key(z, M.Key_Equal, M.ControlModifier, "=")
        assert z.factor() == 4
        assert "Num +" in z.btn_in.toolTip()
    finally:
        app_settings().remove("opt/wheel_scrolls")
        z.close()
        z.deleteLater()


def test_the_bitmap_editors_zoom_keys(win):
    from ctgedit.ui.dialog.bitmap_editor import BitmapEditorDialog

    dlg = BitmapEditorDialog(bytes([255, 0, 0, 255]) * 16, 4, 4, win)
    dlg.show()
    _pump()
    try:
        c = dlg.canvas
        c.set_zoom(4)
        keys = {sc.key().toString(): sc for sc in dlg.findChildren(QtGui.QShortcut)}
        assert {"Ctrl+=", "Ctrl++", "Ctrl+-", "+", "=", "-"} <= set(keys)
        keys["Ctrl+-"].activated.emit()
        assert c.zoom == 2  # (the editor's key)
        keys["-"].activated.emit()
        assert c.zoom == 1  # (the bare key)
        keys["Ctrl+="].activated.emit()
        assert c.zoom == 2
        assert dlg._b_in.toolTip() == "Zoom in (Ctrl+=, +)"
    finally:
        dlg._ctg_dropped = True
        dlg.close()
        dlg.deleteLater()


# ------------------------------------------------------------ 8: the genie form editor's keys
def test_the_genie_form_editor_takes_the_canvas_keys(tmp_path, fx_install, monkeypatch):
    from ctgedit.ui.dialog.genie_form_editor import GenieFormEditor

    src = os.path.join(fx_install.project("FxLib"), "fxparts.frm")
    lib = tmp_path / "fxparts.ctm"
    lib.write_bytes(b"")
    shutil.copyfile(src, tmp_path / "fxparts.frm")
    _app()
    ed = GenieFormEditor(
        str(lib), "fxparts", "fx_insert_object", {"GUID": "", "EVENTCLASS": "", "W": "", "H": "", "AN": ""}
    )
    ed.show()
    _pump()
    try:
        # (the action, then Close, as in every other dialog)
        assert ed.btn_save.x() < ed.btn_close.x()
        fields = [it for it in ed.items if it.kind == "field"]
        last = fields[-1]
        ed.design.select([last])
        col = last.col
        _key(ed.design, M.Key_Right)
        assert last.col == col + 1  # (one cell)
        _key(ed.design, M.Key_Right, M.ShiftModifier)
        assert last.col == col + 11  # (one large step: 10 cells)
        n = len(ed.items)
        _key(ed.design, M.Key_Backspace)
        assert len(ed.items) == n  # (Backspace never deletes)
        _key(ed.design, M.Key_Escape)
        assert ed.design.selected_items() == [] and ed.isVisible()  # (Esc: the selection)
        asked = []
        from ctgedit.ui import messages

        # (Cancel: the form stays open)
        monkeypatch.setattr(messages, "ask_save", lambda *a, **k: asked.append(a[2]))
        assert ed.dirty()
        # (sent: the key goes on from the grid to the window, as a real press does)
        QtWidgets.QApplication.sendEvent(
            ed.design, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, M.Key_Escape, M.NoModifier)
        )
        _pump()
        assert asked and ed.isVisible()  # (Esc with nothing selected: asks)
        monkeypatch.setattr(messages, "ask_save", lambda *a, **k: messages.DISCARD)
        ed.reject()
        assert not ed.isVisible()
    finally:
        ed.deleteLater()


# ------------------------------------------------------------ 10: the Simulate drag start
def test_the_simulate_middle_click_is_a_click_until_the_drag_start():
    _app()
    from ctgedit.ui.simulate.sources import FakeSimulation
    from ctgedit.ui.simulate.window import SimulatedPage

    sp = SimulatedPage("", page=_page(), sim=FakeSimulation(), run=False)
    sp.resize(500, 400)
    sp.show()
    _pump()
    try:
        cv = sp.canvas
        got = []
        cv.inputEvent.connect(got.append)

        def mouse(kind, pos):
            t = {
                "press": QtCore.QEvent.MouseButtonPress,
                "move": QtCore.QEvent.MouseMove,
                "release": QtCore.QEvent.MouseButtonRelease,
            }[kind]
            p = QtCore.QPointF(*pos)
            return QtGui.QMouseEvent(
                t,
                p,
                QtCore.QPointF(cv.viewport().mapToGlobal(p.toPoint())),
                M.MiddleButton,
                M.MiddleButton,
                M.NoModifier,
            )

        cv.mousePressEvent(mouse("press", (50, 50)))
        cv.mouseMoveEvent(mouse("move", (56, 50)))
        cv.mouseReleaseEvent(mouse("release", (56, 50)))
        assert not [e for e in got if e.kind in ("down", "up")]  # (6 px: a pan)
        cv.mousePressEvent(mouse("press", (50, 50)))
        cv.mouseMoveEvent(mouse("move", (52, 50)))
        cv.mouseReleaseEvent(mouse("release", (52, 50)))
        assert [(e.kind, e.button) for e in got] == [("down", "middle"), ("up", "middle")]
    finally:
        sp.stop()
        sp.deleteLater()


# ------------------------------------------------------------ 11: the Simulate tabs
def test_simulate_tabs_close_on_a_middle_click_and_have_a_menu(sim, monkeypatch):
    from ctgedit.ui.simulate.sources import FakeSimulation

    win, sp = sim
    sp2 = win.open_page("", page=_page(name="second"), sim=FakeSimulation(), run=False)
    _pump()
    assert win.tabs.count() == 2
    bar = win.tabs.tabBar()
    # (each tab has the editor's close button, and it closes its own tab after a move)
    from ctgedit.ui.panels.doc_tabs import TabCloseButton

    side = QtWidgets.QTabBar.RightSide
    third = win.open_page("", page=_page(name="mid"), sim=FakeSimulation(), run=False)
    assert all(isinstance(bar.tabButton(k, side), TabCloseButton) for k in range(bar.count()))
    bar.moveTab(win.tabs.indexOf(third), 0)
    bar.tabButton(0, side).click()
    _pump()
    assert [win.tabs.widget(k) for k in range(win.tabs.count())] == [sp, sp2]
    asked = []
    bar.tabMenuRequested.disconnect(win._tab_menu)  # (its menu would wait for a click)
    bar.tabMenuRequested.connect(lambda k, pos: asked.append(k))
    r = bar.tabRect(1)
    QtWidgets.QApplication.sendEvent(
        bar, QtGui.QContextMenuEvent(QtGui.QContextMenuEvent.Mouse, r.center(), bar.mapToGlobal(r.center()))
    )
    assert asked == [1]
    m = win.build_tab_menu(1)
    assert [x.text() for x in m.actions() if not x.isSeparator()] == [
        "Close",
        "Close Others",
        "Reload Page",
        "Edit Page in Editor",
    ]
    m.actions()[1].trigger()  # Close Others keeps the second tab
    _pump()
    assert win.tabs.count() == 1 and win.current() is sp2
    m.deleteLater()
    sp = win.open_page("", page=_page(name="third"), sim=FakeSimulation(), run=False)
    _pump()
    assert win.tabs.count() == 2
    r = bar.tabRect(1)
    # a middle click closes the tab under it (on the release, under the same tab)
    g = bar.mapToGlobal(r.center())
    QtWidgets.QApplication.sendEvent(
        bar,
        QtGui.QMouseEvent(
            QtCore.QEvent.MouseButtonPress,
            QtCore.QPointF(r.center()),
            QtCore.QPointF(g),
            M.MiddleButton,
            M.MiddleButton,
            M.NoModifier,
        ),
    )
    QtWidgets.QApplication.sendEvent(
        bar,
        QtGui.QMouseEvent(
            QtCore.QEvent.MouseButtonRelease,
            QtCore.QPointF(r.center()),
            QtCore.QPointF(g),
            M.MiddleButton,
            M.NoButton,
            M.NoModifier,
        ),
    )
    _pump()
    assert win.tabs.count() == 1 and win.current() is sp2
    assert sp not in win.tab_pages()


# ------------------------------------------------------------ 13: the Tags panel's Copy Name
def test_the_tags_panel_says_what_a_double_click_did(win, monkeypatch):
    d = win.tags_dock
    # (a row of the model stands in for a listed tag: the fake install lists few)
    name = "FxTag_Level"
    monkeypatch.setattr(d._model, "name", lambda row: name if row == 0 else "")
    idx = d._model.createIndex(0, 0)
    assert idx.isValid()
    QtWidgets.QApplication.clipboard().setText("")
    d._copy(idx)
    assert QtWidgets.QApplication.clipboard().text() == name
    assert win.statusBar().currentMessage() == "Copied %s to the clipboard." % name
    assert d._table.contextMenuPolicy() == M.CustomContextMenu


# ------------------------------------------------------------ 15: Find, Replace, Pack with no page
def test_find_replace_and_pack_libraries_work_with_no_page_open(fx_install):
    _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.dialog.pack_dialog import PackLibrariesDialog
    from ctgedit.ui.prefs.settings import app_settings

    w = MainWindow()
    try:
        w._update_actions()
        assert w.doc is None
        for n in ("act_find", "act_replace", "act_pack_libs"):
            assert getattr(w, n).isEnabled(), n
            assert n in MainWindow.ALWAYS_ENABLED
        app_settings().setValue("updatepages/root", "FxMain")
        w._find_dialog(False)
        dlg = w._find_dlg
        assert dlg is not None
        assert dlg._rb_project.isChecked() and not dlg._rb_page.isEnabled() and not dlg._rb_all.isEnabled()
        assert dlg._cb_project.currentText() == "FxMain"
        # the project chosen is the one the next window starts with, a page of another open too
        dlg._cb_project.setCurrentText("FxOther")
        dlg.close()
        QtWidgets.QApplication.processEvents()
        w._find_dialog(False)
        assert w._find_dlg._cb_project.currentText() == "FxOther"
        w._find_dlg.close()
        QtWidgets.QApplication.processEvents()
        w.open_document(fx_install.page("FxShapes"))
        w._find_dialog(True)
        assert w._find_dlg._cb_project.currentText() == "FxOther"
        w._find_dlg.close()
        w.doc.dirty = False
        pack = PackLibrariesDialog(w, w.doc.path)
        assert pack.scope.has_projects() and pack.scope.project() == "FxMain"
        assert pack.project_dirs() == [fx_install.project("FxMain")]
        pack.deleteLater()
    finally:
        app_settings().remove("updatepages/root")
        w.close()
        w.deleteLater()


def test_a_middle_double_click_on_the_simulated_page_fits_where_nothing_takes_input(sim):
    win, sp = sim
    cv = sp.canvas
    got = []
    cv.inputEvent.connect(got.append)
    cv.wheelEvent(_wheel_event(cv.viewport(), 0, 360, M.ControlModifier))
    assert not cv._auto_fit and cv.zoom() != pytest.approx(cv.fit_zoom())

    def dbl(pos):
        p = QtCore.QPointF(*pos)
        cv.mouseDoubleClickEvent(
            QtGui.QMouseEvent(
                QtCore.QEvent.MouseButtonDblClick,
                p,
                QtCore.QPointF(cv.viewport().mapToGlobal(p.toPoint())),
                M.MiddleButton,
                M.MiddleButton,
                M.NoModifier,
            )
        )

    dbl((5, 5))  # (no object takes input here)
    _pump()
    assert cv.zoom() == pytest.approx(cv.fit_zoom()) and not got

    def view_pos(x, y):
        """Page point (x, y) in the middle of the view, as a viewport position."""
        cv.centerOn(QtCore.QPointF(x, y))
        _pump(1)
        p = cv.mapFromScene(QtCore.QPointF(x, y))
        return p.x(), p.y()

    cv.wheelEvent(_wheel_event(cv.viewport(), 0, 120, M.ControlModifier))
    assert not cv._auto_fit
    rect_at = view_pos(140, 130)
    assert cv.ans_at(QtCore.QPoint(*rect_at)) and not cv.input_at(QtCore.QPoint(*rect_at))
    dbl(rect_at)  # (a drawn rectangle takes no input)
    _pump()
    assert cv.zoom() == pytest.approx(cv.fit_zoom()) and not got
    cv.wheelEvent(_wheel_event(cv.viewport(), 0, 120, M.ControlModifier))
    z = cv.zoom()
    button_at = view_pos(340, 260)
    assert cv.input_at(QtCore.QPoint(*button_at))
    dbl(button_at)  # (a button takes it: the page's command)
    assert cv.zoom() == pytest.approx(z) and [e.kind for e in got] == ["double"]
