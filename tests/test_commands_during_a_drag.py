"""A shortcut pressed with the mouse button still down: the drag (or the shape being drawn) ends as
Esc ends it, and the release that follows changes nothing, on no page."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from test_canvas_select_ux import _click, _close, _move, _press, _pump, _release  # noqa: E402

#: FxShapes' text "Fx text" and its box
TEXT, BOX = 8, (20, 200, 61, 216)


@pytest.fixture()
def win(fx_install):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1400, 1000)
    w.show()
    w.open_document(fx_install.page("FxTextKinds"))
    w.open_document(fx_install.page("FxShapes"))
    w.act_zoom_100.trigger()
    _pump()
    yield w
    _close(w)


def _at(win, x, y):
    return win.view.mapFromScene(QtCore.QPointF(x, y))


def _boxes(doc):
    return [(o.geometry.x, o.geometry.y, o.geometry.extent_x, o.geometry.extent_y) for o in doc.page.objects]


def _begin_move(win):
    _press(win.view, _at(win, 30, 208))
    _move(win.view, _at(win, 60, 230))
    _move(win.view, _at(win, 90, 260))
    assert win.view._moving


def _begin_resize(win):
    _press(win.view, _at(win, BOX[2], BOX[3]))
    _move(win.view, _at(win, 90, 240))
    _move(win.view, _at(win, 120, 260))
    assert win.view._resizing is not None


def _begin_box(win):
    win._set_tool("rectangle")
    _press(win.view, _at(win, 300, 400))
    _move(win.view, _at(win, 360, 440))
    _move(win.view, _at(win, 400, 460))
    assert win.view._draw_start is not None


DRAGS = {"move": _begin_move, "resize": _begin_resize, "draw": _begin_box}


@pytest.fixture(params=list(DRAGS))
def drag(request, win):
    """Begins the drag of the page's text (or of a new rectangle); the function it returns
    lets the button go."""
    begin = DRAGS[request.param]

    def start():
        _click(win.view, _at(win, 30, 208))
        assert win.doc.page.objects[win._sel[0]].style.text == "Fx text"
        begin(win)

        def release():
            _move(win.view, _at(win, 130, 270))
            _release(win.view, _at(win, 130, 270))
            _pump()

        return release

    return start


def test_undo(win, drag):
    doc = win.doc
    before = _boxes(doc)
    win._set_selection([1])
    win.act_del.trigger()
    release = drag()
    win.act_undo.trigger()
    release()
    assert _boxes(doc) == before and not doc._undo


def test_redo(win, drag):
    doc = win.doc
    win._set_selection([1])
    win.act_del.trigger()
    after = _boxes(doc)
    win.act_undo.trigger()
    release = drag()
    win.act_redo.trigger()
    release()
    assert _boxes(doc) == after and not doc._redo


@pytest.mark.parametrize("command", ["act_del", "act_cut"])
def test_delete_and_cut(win, drag, command):
    doc = win.doc
    before = _boxes(doc)
    release = drag()
    getattr(win, command).trigger()
    release()
    assert _boxes(doc) == before[:TEXT] + before[TEXT + 1 :]
    assert len(doc._undo) == 1


def test_duplicate(win, drag):
    doc = win.doc
    before = _boxes(doc)
    release = drag()
    win.act_dup.trigger()
    _pump()
    after = _boxes(doc)
    release()
    assert _boxes(doc) == after and len(doc._undo) == 1
    assert len(after) == len(before) + 1 and after[: TEXT + 1] == before[: TEXT + 1]


def test_another_tab(win, drag):
    one, other = win.doc, win._docs[0]["doc"]
    before = _boxes(one), _boxes(other)
    release = drag()
    win.doc_tabs.setCurrentIndex(0)
    assert win.doc is other
    release()
    assert (_boxes(one), _boxes(other)) == before
    assert not one.dirty and not other.dirty


def test_the_tab_closes(win, drag):
    other = win._docs[0]["doc"]
    before = _boxes(other)
    release = drag()
    win.close_current_document()
    assert win.doc is other
    release()
    assert _boxes(other) == before and not other.dirty


def test_a_selection_box_leaves_the_commands_selection(win):
    _click(win.view, _at(win, 30, 208))
    win.act_copy.trigger()
    _press(win.view, _at(win, 500, 420))
    _move(win.view, _at(win, 520, 440))
    _move(win.view, _at(win, 560, 460))
    assert win.view._marquee is not None
    win.act_paste.trigger()
    pasted = list(win._sel)
    _release(win.view, _at(win, 560, 460))
    _pump()
    assert pasted == [len(win.doc.page.objects) - 1] and win._sel == pasted


def test_a_pressed_object_does_not_move_after_the_command(win):
    """The button is down and the pointer has not moved yet."""
    doc = win.doc
    before = _boxes(doc)
    _click(win.view, _at(win, 30, 208))
    _press(win.view, _at(win, 30, 208))
    win.act_dup.trigger()
    after = _boxes(doc)
    _move(win.view, _at(win, 60, 230))
    _move(win.view, _at(win, 90, 260))
    _release(win.view, _at(win, 90, 260))
    _pump()
    assert _boxes(doc) == after and len(after) == len(before) + 1


def test_points_of_a_polygon_stay_on_their_page(win):
    """As with Esc, the shape drawn so far is kept: on the page it was drawn on."""
    one, other = win.doc, win._docs[0]["doc"]
    n, before = len(one.page.objects), _boxes(other)
    win._set_tool("polygon")
    for p in ((300, 400), (360, 400), (360, 440)):
        _click(win.view, _at(win, *p))
    win.doc_tabs.setCurrentIndex(0)
    _pump()
    assert not win.view._nodes and _boxes(other) == before
    assert len(one.page.objects) == n + 1 and one.dirty


def test_a_view_command_lets_the_drag_go_on(win):
    doc = win.doc
    _click(win.view, _at(win, 30, 208))
    _begin_move(win)
    win.act_grid.trigger()
    win.act_snap_guides.trigger()
    _pump()
    assert win.view._moving
    _release(win.view, _at(win, 90, 260))
    _pump()
    g = doc.page.objects[TEXT].geometry
    assert (g.x, g.y) != BOX[:2] and len(doc._undo) == 1
