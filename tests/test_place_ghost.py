"""Placing a library element: its true-size outline follows the pointer (the Symbol tool
armed with it, or a drag from the Library panel), and it lands where the outline showed."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from qtkit import app as _app


def _pump(n=3):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


@pytest.fixture()
def win(fx_install):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1200, 800)
    w.show()
    w.open_document(fx_install.page("FxShapes"))
    _pump()
    w.view.set_zoom(1.0)
    w.view.centerOn(QtCore.QPointF(300, 300))
    _pump()
    yield w
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _pump()


def _move(view, sp):
    vp = view.mapFromScene(QtCore.QPointF(*sp))
    g = view.viewport().mapToGlobal(vp)
    view.mouseMoveEvent(
        QtGui.QMouseEvent(
            QtCore.QEvent.MouseMove,
            QtCore.QPointF(vp),
            QtCore.QPointF(g),
            QtCore.Qt.NoButton,
            QtCore.Qt.NoButton,
            QtCore.Qt.NoModifier,
        )
    )


def test_the_armed_symbol_tool_shows_the_true_size_outline(win, monkeypatch):
    from ctgedit.ui.dialog import genie_dialogs as G

    monkeypatch.setattr(G.GeniePasteDialog, "exec", lambda self: QtWidgets.QDialog.Accepted)
    v = win.view
    size = win.doc.library_element_size("fxgenie", "fx_value", "ctm")
    assert size
    win._arm_symbol_placement("fxgenie", "fx_value", "ctm")
    _move(v, (203, 157))
    r = v.place_ghost_rect()
    assert r is not None and (r.width(), r.height()) == (size[0], size[1])
    v.viewport().grab()  # (it paints)
    at = (int(r.left()), int(r.top()))
    idx = win._place_library("fxgenie", "fx_value", "ctm", at)
    box = win.doc.selection_extent([idx])
    assert (int(box[0]), int(box[1])) == at  # where the outline showed
    win._set_tool("select")
    assert v.place_ghost_rect() is None


def test_a_library_drag_shows_the_outline_where_the_drop_lands(win):
    from ctgedit.ui.panels.library_panel import element_mime

    v = win.view
    md = element_mime("fxgenie", "fx_value", "ctm")
    vp = v.mapFromScene(QtCore.QPointF(250, 220))
    ev = QtGui.QDragMoveEvent(
        QtCore.QPointF(vp).toPoint(), QtCore.Qt.CopyAction, md, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier
    )
    v.dragMoveEvent(ev)
    r = v.place_ghost_rect()
    size = win.doc.library_element_size("fxgenie", "fx_value", "ctm")
    assert r is not None and (r.width(), r.height()) == (size[0], size[1])
    p = v.mapToScene(vp)
    expect = v.place_corner(int(p.x()), int(p.y()), size, "top_left", v._snap)
    assert (int(r.left()), int(r.top())) == expect
    v.dragLeaveEvent(QtGui.QDragLeaveEvent())
    assert v.place_ghost_rect() is None
