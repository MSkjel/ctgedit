"""The helper setting's tip and the selection toolbar's pause."""

import gc
import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from qtkit import app as _app

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _pump(n=4):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


@pytest.fixture(autouse=True, scope="module")
def _collect_at_the_end():
    yield
    for _ in range(2):
        QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
        _pump(3)
        gc.collect()


@pytest.fixture()
def win():
    _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.prefs.settings import app_settings

    for k in ("auto_update",):
        app_settings().setValue("opt/" + k, False)
    w = MainWindow()
    w.resize(1280, 800)
    yield w
    for d in list(getattr(w, "_dialogs", {}).values()):
        try:
            d.close()
        except RuntimeError:
            pass
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _pump()


def _page(win, fx_page, name="FxShapes"):
    win.open_document(fx_page(name))
    win.show()
    _pump()
    return win.doc


def test_the_helper_tips_of_the_settings_window_name_helper_mb(win):
    from ctgedit.ui.prefs.settings import HELPER_MB
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog

    d = SettingsDialog(win)
    try:
        box = d._row_widgets["opt/helper_processes"]
        assert ("%d MB" % max(HELPER_MB.values())) in box.toolTip()
    finally:
        d.close()
        d.deleteLater()


def test_the_selection_toolbar_waits_until_the_view_settles(win, fx_page):
    doc = _page(win, fx_page)
    r = doc.page.roots()[0]
    win.act_selection_hud.setChecked(True)
    win._on_canvas_selection([r])
    win.view.set_selection([r])
    _pump(2)
    assert win._hud_timer.interval() == 250
