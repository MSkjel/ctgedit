"""A number in the Properties panel: its expression and format, for one and for several."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_canvas_select_ux import _close, _open, _pump  # noqa: E402


@pytest.fixture()
def win(tmp_path, fx_page):
    w = _open(tmp_path, fx_page("FxTplBlank"))
    w.dock_props.show()
    w.activateWindow()
    _pump()
    yield w
    _close(w)


def _number(win, text, y=420):
    return win.doc.create_object("number", (100, y, 160, y + 20), None, text=text)


def _select(win, *ix):
    win._refresh()
    win._set_selection(list(ix))
    _pump()


def _field(win, key, cls=QtWidgets.QWidget):
    return next((w for w in win.props.widget().findChildren(cls) if w.property("propKey") == key), None)


def _type(field, text):
    field.setFocus()
    edit = field.lineEdit()
    edit.selectAll()
    QTest.keyClicks(edit, text)
    QTest.keyClick(edit, QtCore.Qt.Key_Return)
    _pump()


def _fmt(win, i):
    return win.doc.text_display(i).fmt


def test_the_format_of_a_number_is_a_field(win):
    from ctgedit.ui.style import theme

    i = _number(win, "Loop_1")
    _select(win, i)
    assert _field(win, "format").currentText() == "<default>"
    assert _field(win, "caption") is None  # (a number has no caption)
    _type(_field(win, "format"), "##.##")
    assert _fmt(win, i) == "##.##" and win.doc.text_display(i).expression == "Loop_1"
    assert win.doc.object_properties(i)["TXT_STR"] == "(Loop_1):##.##"
    # the sheet's check
    _type(_field(win, "format"), "abc")
    assert _fmt(win, i) == "##.##" and theme.is_invalid(_field(win, "format"))
    QTest.keyClick(_field(win, "format").lineEdit(), QtCore.Qt.Key_Escape)
    assert _field(win, "format").currentText() == "##.##" and not theme.is_invalid(_field(win, "format"))
    # from the list
    f = _field(win, "format")
    f.setCurrentIndex(0)
    f.activated.emit(0)
    _pump()
    assert _fmt(win, i) == ""


def test_the_format_of_several_numbers_is_set_at_once(win):
    a, b = _number(win, "(Loop_1):#.#"), _number(win, "Loop_2", 460)
    text = win.doc.create_object("text", (100, 500, 160, 520), None)
    _select(win, a, b, text)
    f = _field(win, "format")
    assert f.currentText() == "" and f.lineEdit().placeholderText() == "Mixed"
    n = len(win.doc._undo)
    f.setFocus()
    QTest.keyClick(f.lineEdit(), QtCore.Qt.Key_Return)
    assert len(win.doc._undo) == n  # (Mixed left alone)
    _type(f, "###")
    assert (_fmt(win, a), _fmt(win, b)) == ("###", "###") and len(win.doc._undo) == n + 1
    assert _field(win, "format").currentText() == "###"


def test_f2_and_a_double_click_go_to_a_numbers_expression(win):
    i = _number(win, "Loop_1")
    _select(win, i)
    win.dock_props.hide()
    assert win.act_edit_text.isEnabled()
    win.act_edit_text.trigger()
    _pump()
    fw = QtWidgets.QApplication.focusWidget()
    assert win.dock_props.isVisible() and fw.property("propKey") == "TXT_STR"
    win._on_canvas_activated(i)
    _pump()
    sheet = win._following_sheet()
    assert sheet.current_page_id() == "display_value"
    sheet.reject()
