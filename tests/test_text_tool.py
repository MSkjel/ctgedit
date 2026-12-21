"""The Text tool: placing several labels one after the other."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402
from test_canvas_select_ux import _close, _open, _pump  # noqa: E402

LEFT = QtCore.Qt.LeftButton
#: four places on the page with nothing on them (page pixels)
PLACES = [(120, 420), (320, 420), (520, 420), (720, 420)]


@pytest.fixture()
def win(tmp_path, fx_page):
    w = _open(tmp_path, fx_page("FxTplBlank"))
    w.view.set_snap(False)
    w.view.set_smart_guides(False)
    w._set_tool("text")
    yield w
    _close(w)


def _click(w, at):
    QtTest.QTest.mouseClick(
        w.view.viewport(), LEFT, QtCore.Qt.NoModifier, w.view.mapFromScene(QtCore.QPointF(*at))
    )
    _pump(2)


def _type(w, text):
    QtTest.QTest.keyClicks(w.view, text)
    _pump(2)


def _texts(w):
    return [
        (o.style.text, o.geometry.x, o.geometry.y)
        for o in w.doc.page.objects
        if str(o.style.text or "").startswith("Label")
    ]


def test_each_click_with_the_text_tool_starts_a_label_where_it_was_clicked(win):
    for k, at in enumerate(PLACES):
        _click(win, at)
        _type(win, "Label%d" % k)
    QtTest.QTest.keyClick(win.view, QtCore.Qt.Key_Tab)  # (Tab stores the last one)
    _pump(4)
    got = _texts(win)
    assert [t for t, _x, _y in got] == ["Label0", "Label1", "Label2", "Label3"]
    for (_t, x, y), (px, py) in zip(got, PLACES):
        assert abs(x - px) <= 2 and abs(y - py) <= 2


def test_a_click_away_that_types_nothing_leaves_no_undo_step(win):
    _click(win, PLACES[0])
    _type(win, "Label")
    _click(win, PLACES[1])  # (stores the first; an empty caret here)
    steps = len(win.doc._undo)
    assert win.view.text_editing() and len(_texts(win)) == 1
    QtTest.QTest.keyClick(win.view, QtCore.Qt.Key_Escape)
    _pump(4)
    assert not win.view.text_editing()
    assert win.view.tool() == "select"
    assert len(win.doc._undo) == steps and len(_texts(win)) == 1


def test_a_text_edited_in_place_is_only_stored_by_a_click_away(win):
    win._set_tool("select")
    x, y = PLACES[0]
    i = win.doc.create_object("text", (x, y, x + 80, y + 20), None, text="Label")
    win._refresh()
    assert win.edit_text_in_place(i)
    _click(win, PLACES[2])
    assert not win.view.text_editing() and QtWidgets.QApplication.activeModalWidget() is None
