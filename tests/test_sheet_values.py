"""The typed values of a property sheet: applied to the right object, and by Save."""

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_save_chain_follow2 import _drop_win, _make_win  # noqa: E402

Qt = QtCore.Qt


def _pump(n: int = 6) -> None:
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


@pytest.fixture()
def win(fx_install):
    w = _make_win()
    w.resize(1200, 800)
    w.show()
    w.open_document(fx_install.page("FxShapes"))
    _pump()
    yield w
    for dlg in list(w._dialogs.values()):
        dlg._ctg_dropped = True
        dlg.reject()
    _drop_win(w)


def _rects(w, n: int) -> list:
    out = [
        w.doc.create_object("rectangle", (20 + 60 * k, 20, 60 + 60 * k, 50), None, colour=0x336699)
        for k in range(n)
    ]
    w._refresh()
    return out


def _record(w, i):
    return w.doc.parsed.page.objects[i]


def _at(w, po) -> int:
    return next(i for i, o in enumerate(w.doc.parsed.page.objects) if o is po)


def _sheets(w) -> list:
    from ctgedit.ui.objprops import ObjectPropertiesDialog

    return [d for d in w._dialogs.values() if isinstance(d, ObjectPropertiesDialog)]


def _type_touch(sheet, text: str) -> None:
    sheet.show_page("touch")
    edits = [e for e in sheet._input.findChildren(QtWidgets.QPlainTextEdit) if e.isEnabled()]
    edits[0].setPlainText(text)
    _pump()


def _first_sheet(w, i):
    w._set_selection([i])
    w.object_properties(i)
    _pump()
    return _sheets(w)[0]


# -- the sheet of another object ---------------------------------------------------------------
@pytest.mark.parametrize("change", ["add", "remove"])
@pytest.mark.parametrize("how", ["double-click", "new", "page"])
def test_the_sheet_opened_over_typed_values_is_the_objects_own(win, change, how):
    a, b = _rects(win, 2)
    po = _record(win, b)
    sheet = _first_sheet(win, a)
    _type_touch(sheet, "Beep(1)")
    if change == "remove":
        assert sheet.apply()
        _pump()
        _type_touch(sheet, "")
    b = _at(win, po)
    win._set_selection([b])
    if how == "double-click":
        win.object_properties(b)
    elif how == "new":
        win._props_after_new(b)
    else:
        win.edit_object_page(b, "visibility")
    _pump()
    (shown,) = _sheets(win)
    assert _at(win, po) != b  # (the values applied first moved it)
    assert _record(win, shown._index) is po and shown._ctg_target is po
    assert win._sel == [_at(win, po)]
    if how == "page":
        assert shown.current_page_id() == "visibility"


def test_the_sheets_of_copies_are_the_copies_own(win, monkeypatch):
    from ctgedit.ui.window import node_editing

    monkeypatch.setattr(node_editing, "option", lambda key: key == "props_on_copy")
    a, b, c = _rects(win, 3)
    held = [_record(win, b), _record(win, c)]
    _type_touch(_first_sheet(win, a), "Beep(1)")
    win._props_after_copy([b, c])
    assert win.doc.create_object("rectangle", (400, 20, 440, 50), None, colour=1) is not None
    win.doc.delete_objects([a])  # (the page changes before they open)
    win._refresh()
    _pump()
    assert {id(s._ctg_target) for s in _sheets(win)} == {id(po) for po in held}


# -- Save from the sheet -------------------------------------------------------------------------
def _type_width(sheet, text: str):
    sheet.show_page("general")
    f = sheet._sp_width
    sheet.activateWindow()
    f.setFocus()
    _pump()
    f.lineEdit().selectAll()
    QtTest.QTest.keyClicks(f.lineEdit(), text)
    return f


def _line_width(path: str, index: int) -> int:
    from ctgedit.editing import EditableDocument

    return EditableDocument.open(path).page.objects[index].style.line_width


def test_ctrl_s_stores_the_number_being_typed(win):
    (a,) = _rects(win, 1)
    sheet = _first_sheet(win, a)
    f = _type_width(sheet, "7")
    QtTest.QTest.keyClick(f.lineEdit(), Qt.Key_S, Qt.ControlModifier)
    _pump()
    assert f.value() == 7 and not win.doc.dirty
    assert _line_width(win.doc.path, a) == 7


def test_ctrl_s_with_a_number_it_cannot_read_saves_nothing_and_says_so(win):
    (a,) = _rects(win, 1)
    sheet = _first_sheet(win, a)
    f = _type_width(sheet, "7+")
    win._window_key(sheet, "act_save")
    _pump()
    assert win.doc.dirty and f.property("ctgInvalid")
    assert "Not saved" in win.statusBar().currentMessage()
    win._window_key(sheet, "act_save")  # (the field shows the old number now)
    assert not win.doc.dirty


def test_the_save_question_counts_the_number_being_typed(win):
    (a,) = _rects(win, 1)
    win.save()
    sheet = _first_sheet(win, a)
    f = _type_width(sheet, "7")
    pending = win._pending_windows(win.doc)
    assert [d for d, _n in pending] == [sheet]
    assert win._apply_pending_windows(pending) and f.value() == 7 and win.doc.dirty


def test_a_cleared_empty_page_does_not_stop_save_or_the_next_object(win):
    a, b = _rects(win, 2)
    sheet = _first_sheet(win, a)

    def clear():
        sheet.show_page("visibility")
        page = sheet.page_widget("visibility")
        next(x for x in page.findChildren(QtWidgets.QAbstractButton) if x.text() == "Clear Property").click()
        _pump()
        assert sheet.has_pending_edits()

    clear()
    assert sheet.apply() is None  # (nothing to change is no failure)
    clear()
    win._window_key(sheet, "act_save")
    assert not win.doc.dirty
    clear()
    win._set_selection([b])
    win.object_properties(b)
    _pump()
    (shown,) = _sheets(win)
    assert shown._index == b and not shown.is_pinned()


def test_values_that_were_not_stored_are_a_failure(win, monkeypatch):
    (a,) = _rects(win, 1)
    sheet = _first_sheet(win, a)
    sheet._editors["COMMENT"].setText("typed")
    monkeypatch.setattr(win.doc, "ensure_property", lambda *_a: False)
    assert sheet.apply() is False
    win._window_key(sheet, "act_save")
    assert win.doc.dirty and "Not saved" in win.statusBar().currentMessage()


def test_page_properties_with_nothing_to_change_is_no_failure(win):
    win.page_properties()
    dlg = win._modeless_for("pageprops")
    assert dlg.apply() is None
    dlg._refuse("No.")
    monkey = dlg._problem
    dlg._problem = lambda: ("No.", None, None)
    assert dlg.apply() is False
    dlg._problem = monkey
