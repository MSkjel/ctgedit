"""Guideline and selection outline widths."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from qtkit import app as _app

OY = 2000  # objects drawn this far below the page: nothing else there


def _pump(n=4):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


@pytest.fixture()
def host(fx_page):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_page("FxThumb"))
    w.resize(1400, 1000)
    w.show()
    _pump()
    w.view.set_snap(False)
    w.view.set_smart_guides(False)
    yield w
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()


def test_a_guideline_is_grabbed_within_the_reach(host):
    v = host.view
    v.set_guides_visible(True)
    v.set_guidelines([700], [])
    v.set_zoom(1.0)
    v.centerOn(QtCore.QPointF(700, OY + 320))
    _pump(2)
    at = v.mapFromScene(QtCore.QPointF(700, OY + 320))
    off = at + QtCore.QPoint(5, 0)
    assert v._guide_at(at) == ("v", 700)
    assert v._guide_at(off) is None  # 3 px: 5 px away misses
    v.set_zoom(4.0)
    v.centerOn(QtCore.QPointF(700, OY + 320))
    _pump(2)
    at = v.mapFromScene(QtCore.QPointF(700, OY + 320))
    assert v._guide_at(at + QtCore.QPoint(2, 0)) == ("v", 700)  # screen px at any zoom
    assert v._guide_at(at + QtCore.QPoint(5, 0)) is None
