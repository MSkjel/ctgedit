"""Canvas settings."""

import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402

from qtkit import app as _app

#: the host page the window opens (copies of it)
HOST = "!FxSystem"

NOMOD = QtCore.Qt.NoModifier
LEFT = QtCore.Qt.LeftButton
NOBUTTON = QtCore.Qt.NoButton
#: the test's objects lie this far below the page, where nothing else is
OY = 2000


def _pump(n=3):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


def _setting(key, value):
    """What the Settings window does after a change: the key stored, its apply hooks run on
    every editor window."""
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.prefs.settings_pages import run_apply_hooks

    app_settings().setValue(key, value)
    run_apply_hooks([key])
    _pump(1)


def _window(fx_install, copies=1):
    _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.prefs.settings import app_settings

    st = app_settings()
    for k in (
        "auto_update",
        "props_on_new",
    ):
        st.setValue("opt/" + k, False)
    w = MainWindow()
    for k in range(copies):
        dst = os.path.join(fx_install.project("FxMain"), "fxhost%d.ctg" % k)
        shutil.copy2(fx_install.page(HOST), dst)
        w.open_document(dst)
    w.resize(1400, 1000)
    w.show()
    _pump()
    w.view.set_snap(False)
    w.view.set_smart_guides(False)
    return w


def _close(w):
    from ctgedit.ui.main_window import MainWindow

    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


@pytest.fixture()
def win(fx_install):
    w = _window(fx_install)
    yield w
    _close(w)


def _me(view, kind, vp, button=LEFT, buttons=NOBUTTON, mods=NOMOD):
    vp = QtCore.QPoint(vp)
    g = view.viewport().mapToGlobal(vp)
    return QtGui.QMouseEvent(kind, QtCore.QPointF(vp), QtCore.QPointF(g), button, buttons, mods)


def _press(view, vp, mods=NOMOD):
    view.mousePressEvent(_me(view, QtCore.QEvent.MouseButtonPress, vp, LEFT, LEFT, mods))


def _release(view, vp, mods=NOMOD):
    view.mouseReleaseEvent(_me(view, QtCore.QEvent.MouseButtonRelease, vp, LEFT, NOBUTTON, mods))


def _click(view, vp):
    _press(view, vp)
    _release(view, vp)
    _pump(1)


def _key(view, key, mods=NOMOD, text=""):
    QtWidgets.QApplication.sendEvent(view, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, key, mods, text))
    _pump(2)


def _sp(view, x, y):
    """The viewport point of page point (x, y)."""
    return view.mapFromScene(QtCore.QPointF(x, y))


def _rect(win, l, t, r, b, select=True):
    i = win.doc.create_object("rectangle", (l, t + OY, r, b + OY), None, colour=0x3366CC)
    win._refresh()
    win.view.set_zoom(1.0)
    win.view.centerOn(QtCore.QPointF(420, OY + 320))
    _pump(1)
    if select:
        win._set_selection([i])
        win.view.select_units([[i]], reveal=False)
        _pump(1)
    return i


# ================================================================== opt/page_double_click
def test_a_double_click_on_the_empty_page(fx_install, monkeypatch):
    from ctgedit.ui.main_window import MainWindow

    opened = []
    monkeypatch.setattr(MainWindow, "page_properties", lambda self, *a, **k: opened.append(1))
    w = _window(fx_install)
    try:
        v = w.view
        v.set_zoom(1.0)
        v.centerOn(QtCore.QPointF(420, OY + 320))
        _pump(1)
        vp = _sp(v, 420, OY + 320)
        assert not v._hits_under(vp)  # (nothing there)

        def dbl():
            _click(v, vp)
            v.mouseDoubleClickEvent(_me(v, QtCore.QEvent.MouseButtonDblClick, vp, LEFT, LEFT))
            _release(v, vp)
            _pump(2)

        dbl()
        assert opened == []  # does nothing, as before
        _setting("opt/page_double_click", "page_props")
        dbl()
        assert opened == [1]  # File > Page Properties
        # on an object it is still the object's
        i = _rect(w, 300, 300, 400, 350, select=False)
        got = []
        v.objectActivated.connect(lambda h: got.append(h))
        vp = _sp(v, 350, OY + 325)
        _click(v, vp)
        v.mouseDoubleClickEvent(_me(v, QtCore.QEvent.MouseButtonDblClick, vp, LEFT, LEFT))
        _release(v, vp)
        _pump(2)
        assert got == [i] and opened == [1]
    finally:
        _close(w)


# ================================================================== opt/text_enter
@pytest.fixture()
def view():
    _app()
    from ctgedit.ui.editor.canvas import CanvasView

    v = CanvasView()
    v.setScene(QtWidgets.QGraphicsScene(-2000, -2000, 4000, 4000, v))
    v.resize(500, 400)
    v.show()
    _pump()
    yield v
    v.close()
    v.deleteLater()


def test_enter_in_a_text_on_the_page(view):
    done = []
    view.textEditFinished.connect(lambda *a: done.append(a))

    def edit():
        view.begin_text_edit(QtCore.QPointF(10, 10), "", QtGui.QFont("Arial", 10), {"kind": "edit"})
        _key(view, QtCore.Qt.Key_A, text="a")

    edit()
    _key(view, QtCore.Qt.Key_Return, text="\r")
    assert view.text_editing() and not done  # a new line, as before
    assert view.text_edit_item().toPlainText() == "a\n"
    _key(view, QtCore.Qt.Key_Return, QtCore.Qt.ControlModifier, "\r")
    assert not view.text_editing() and len(done) == 1  # Ctrl+Enter stores it
