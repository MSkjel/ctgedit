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


def _press(w, key, mods=QtCore.Qt.NoModifier):
    QTest.keyClick(w, key, mods)
    _pump()


CTRL, ALT, SHIFT = QtCore.Qt.ControlModifier, QtCore.Qt.AltModifier, QtCore.Qt.ShiftModifier


def test_the_editors_keys_work_in_a_sheet_and_leave_it_open(win):
    _i, dlg = _sheet(win)
    app = _app()
    field = dlg._sp_width
    snap = win.act_snap.isChecked()
    for key, mods, there in (
        (QtCore.Qt.Key_0, ALT, lambda: app.focusWidget() is win.view),
        (QtCore.Qt.Key_1, ALT, lambda: win.dock_objects.isAncestorOf(app.focusWidget())),
        (QtCore.Qt.Key_4, ALT, lambda: win.dock_props.isAncestorOf(app.focusWidget())),
        (QtCore.Qt.Key_F6, CTRL, lambda: app.focusWidget() is win.view),
        (QtCore.Qt.Key_K, CTRL, win.palette_popup.isVisible),
        (QtCore.Qt.Key_G, CTRL, lambda: win._dialogs.get("goto") is not None),
        (QtCore.Qt.Key_F8, QtCore.Qt.NoModifier, lambda: win.act_snap.isChecked() != snap),
    ):
        dlg.activateWindow()
        field.setFocus()
        _pump()
        _press(field, key, mods)
        assert there(), (key, app.focusWidget())
        assert field.text() == "1 px" and dlg.isVisible()
        if app.activePopupWidget() is not None:
            app.activePopupWidget().close()


def test_what_a_sheet_does_not_pass_on(win):
    from ctgedit.ui.modeless import KEYS_LEFT_OUT

    names = [n for group in KEYS_LEFT_OUT.values() for n in group]
    assert len(names) == len(set(names))
    assert all(getattr(win, n).shortcuts() for n in names)
    _i, dlg = _sheet(win)
    n = len(win.doc.page.objects)
    dlg._sp_width.setFocus()
    _press(dlg._sp_width, QtCore.Qt.Key_D, CTRL)
    _press(dlg._sp_width, QtCore.Qt.Key_W, CTRL)
    assert len(win.doc.page.objects) == n and dlg.isVisible()
    # Alt and a character that is no key types nothing
    _press(dlg._sp_width, QtCore.Qt.Key_7, ALT)
    assert dlg._sp_width.text() == "1 px"


def test_a_window_keeps_a_key_of_its_own(win):
    """Two shortcuts with one key: Qt runs neither."""
    from ctgedit.ui.dialog_buttons import close_buttons

    ran = []
    dlg = QtWidgets.QDialog(win)
    lay = QtWidgets.QVBoxLayout(dlg)
    box = QtWidgets.QCheckBox("One")
    lay.addWidget(box)
    lay.addWidget(close_buttons(dlg))
    from PySide6.QtGui import QKeySequence, QShortcut

    QShortcut(QKeySequence("Ctrl+Z"), dlg, lambda: ran.append("own"))
    win._show_modeless(dlg, "own_undo", scope="page")
    dlg.activateWindow()
    box.setFocus()
    _pump()
    _press(box, QtCore.Qt.Key_Z, CTRL)
    assert ran == ["own"]


def test_ctrl_enter_is_ok_also_in_a_text(win):
    i = win.doc.create_object("text", (20, 20, 60, 50), None, colour=0x336699, text="one")
    win._refresh()
    win._set_selection([i])
    win.object_properties(i)
    dlg = win._dialogs.get(("objprops", i))
    dlg.activateWindow()
    _pump()
    text = next(w for w in dlg.findChildren(QtWidgets.QPlainTextEdit) if w.isVisible())
    text.setFocus()
    text.selectAll()
    QTest.keyClicks(text, "two")
    _press(text, QtCore.Qt.Key_Return, CTRL)
    assert win._dialogs.get(("objprops", i)) is None
    assert win.doc.page.objects[i].style.text == "two"


def test_ctrl_tab_turns_every_page_in_order(win):
    _i, dlg = _sheet(win)
    ids = dlg.page_ids()
    seen = [dlg.current_page_id()]
    for _ in ids:
        _press(_app().focusWidget(), QtCore.Qt.Key_Tab, CTRL)
        seen.append(dlg.current_page_id())
    assert seen == ids + ids[:1]
    _press(_app().focusWidget(), QtCore.Qt.Key_Backtab, CTRL | SHIFT)
    assert dlg.current_page_id() == ids[-1]


def test_tab_goes_down_a_page_then_to_clear_and_the_buttons(win):
    _i, dlg = _sheet(win)
    box = dlg._buttons
    row = [
        box.button(b) for b in (box.StandardButton.Ok, box.StandardButton.Cancel, box.StandardButton.Apply)
    ]
    for page_id in dlg.page_ids():
        dlg.show_page(page_id)
        _pump()
        page = dlg.page_widget(page_id)
        fw = _app().focusWidget()
        chain = [fw]
        while True:
            _press(_app().focusWidget(), QtCore.Qt.Key_Tab)
            w = _app().focusWidget()
            if w is fw or len(chain) > 60:
                break
            chain.append(w)
        inside = [page.isAncestorOf(w) for w in chain]
        n = inside.index(False)
        assert not any(inside[n:]), page_id
        assert chain[n : n + 3] == row, page_id
        assert not any(isinstance(w, QtWidgets.QScrollArea) for w in chain)
        clear = [w.text() for w in chain[:n] if isinstance(w, QtWidgets.QPushButton)]
        if "Clear Property" in clear:
            assert chain[n - 1].text() == "Clear Property", page_id


def test_a_line_opens_as_high_as_its_other_pages_need(win):
    i = win.doc.create_object("line", (20, 20, 60, 50), None, colour=0x336699)
    win._refresh()
    win._set_selection([i])
    win.object_properties(i)
    dlg = win._dialogs.get(("objprops", i))
    high = dlg.height()
    for page_id in dlg.page_ids():
        dlg.show_page(page_id)
        _pump()
        assert dlg._page_scroll().verticalScrollBar().maximum() == 0, page_id
    assert dlg.height() == high
