"""The editor window's keys in an Object Properties sheet: Save applies the sheet and saves,
Undo goes to the page unless the field has typing to undo."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from qtkit import app as _app


def _pump(n=4):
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
    yield w
    for dlg in list(w._dialogs.values()):
        dlg._ctg_dropped = True
        dlg.reject()
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _pump()


def _sheet(win):
    i = win.doc.create_object("rectangle", (20, 20, 60, 50), None, colour=0x336699)
    win._refresh()
    win._set_selection([i])
    win.object_properties(i)
    dlg = win._dialogs.get(("objprops", i))
    assert dlg is not None
    dlg.activateWindow()
    _pump()
    return i, dlg


def test_ctrl_s_in_a_sheet_applies_it_and_saves(win, monkeypatch):
    i, dlg = _sheet(win)
    saved = []
    monkeypatch.setattr(
        win, "save", lambda *a, **k: saved.append(win.doc.object_properties(i).get("COMMENT"))
    )
    win.act_save.triggered.disconnect()
    win.act_save.triggered.connect(lambda *_a: win.save())
    field = dlg._editors["COMMENT"]
    field.setFocus()
    field.setText("typed")
    assert dlg.has_pending_edits()
    QTest.keyClick(field, QtCore.Qt.Key_S, QtCore.Qt.ControlModifier)
    _pump()
    assert saved == ["typed"]  # applied first, then saved
    assert not dlg.has_pending_edits() and dlg.isVisible()


def test_ctrl_z_in_a_sheet_undoes_the_page_unless_the_field_has_typing(win):
    from ctgedit.ui.modeless import field_has_undo

    i, dlg = _sheet(win)
    n = len(win.doc.page.objects)
    field = dlg._editors["COMMENT"]
    field.setFocus()
    field.insert("ab")
    assert field_has_undo(field)
    QTest.keyClick(field, QtCore.Qt.Key_Z, QtCore.Qt.ControlModifier)
    _pump()
    assert field.text() == "" and len(win.doc.page.objects) == n  # the field's own undo
    assert not field_has_undo(QtWidgets.QLineEdit())
    blank = dlg.findChildren(QtWidgets.QCheckBox)[0]
    blank.setFocus()
    _pump()
    QTest.keyClick(blank, QtCore.Qt.Key_Z, QtCore.Qt.ControlModifier)
    _pump()
    assert len(win.doc.page.objects) == n - 1  # the page's Undo took the rectangle back
