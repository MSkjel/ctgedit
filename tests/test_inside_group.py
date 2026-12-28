"""Working inside a group entered with a double-click: it stays entered through Undo, Redo and
Delete, Esc goes up one level, and Duplicate, Ctrl+drag and Group act on the selected members
inside it."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from qtkit import app as _app  # noqa: E402

from ctgedit.editing import EditableDocument  # noqa: E402
from ctgedit.format import integrity  # noqa: E402
from ctgedit.format.page import parse_ctg_bytes  # noqa: E402


@pytest.fixture()
def win(fx_install):
    """A page of group 0 {rectangle 1, group 2 {rectangles 3, 4}} and a rectangle, group 0 and
    then group 2 entered by ``enter``."""
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_install.page("FxShapes"))
    d = w.doc
    d.delete_objects(range(len(d.page.objects)))
    r = [
        d.create_object("rectangle", (100 + 60 * k, 100, 140 + 60 * k, 140), None, colour=0x336699)
        for k in range(4)
    ]
    inner = d.group_objects(r[1:3])
    d.group_objects([0, inner])
    w._refresh()
    yield w
    d.dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    QtWidgets.QApplication.processEvents()


def _shape(w):
    """(parent, x) of each record."""
    return [(o.parent, o.geometry.x) for o in w.doc.page.objects]


def _esc(w):
    w.view.keyPressEvent(QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Escape, QtCore.Qt.NoModifier))


def _select(w, indices):
    w.view.select_units([w.view._resolve_subtree(i) for i in indices], reveal=False)


BEFORE = [(None, 100), (0, 100), (0, 160), (2, 160), (2, 220), (None, 280)]


def test_the_page_is_as_described(win):
    assert _shape(win) == BEFORE


def test_esc_goes_up_one_level(win):
    v = win.view
    assert v.enter_group(0, 3) and v.enter_group(2, 3)
    assert v.entered_group() == 2 and win._sel == [3]
    _esc(win)
    assert v.entered_group() == 0 and win._sel == [2]
    _esc(win)
    assert v.entered_group() is None and win._sel == [0]
    _esc(win)
    assert win._sel == []


def test_undo_redo_and_delete_stay_in_the_group(win):
    v = win.view
    v.enter_group(0, 1)
    win._on_objects_moved([1], 0, 30)
    win.undo()
    assert v.entered_group() == 0 and win._sel == [1] and _shape(win) == BEFORE
    win.redo()
    assert v.entered_group() == 0 and win._sel == [1]
    win.undo()
    win.delete_selected()
    assert v.entered_group() == 0 and win._sel == [] and len(win.doc.page.objects) == 5
    win.undo()
    assert v.entered_group() == 0 and win._sel == [1] and _shape(win) == BEFORE


def test_a_record_added_below_the_group_does_not_move_the_entry(win):
    v = win.view
    v.enter_group(2, 3)
    win.doc.reorder([5], "back")
    win._refresh()
    assert v.entered_group() == 3 and win.doc.page.objects[3].parent == 1


def test_another_page_has_no_entered_group(win, fx_install):
    win.view.enter_group(0, 1)
    win.open_document(fx_install.page("FxMembers"))
    assert win.view.entered_group() is None


def test_duplicate_copies_the_member_into_its_group(win):
    v = win.view
    v.enter_group(0, 1)
    win.duplicate_selected()
    po = win.PASTE_OFFSET
    assert _shape(win) == BEFORE[:5] + [(0, 100 + po), (None, 280)]
    assert win._sel == [5] and v.entered_group() == 0
    g, m = win.doc.page.objects[0].geometry, win.doc.page.objects[5].geometry
    assert g.y + g.extent_y == m.y + m.extent_y  # (the group grew round the copy)
    win.undo()
    assert _shape(win) == BEFORE


def test_a_ctrl_drag_copies_the_member_into_its_group(win):
    v = win.view
    v.enter_group(2, 3)
    win._on_objects_copied([3], 0, 40)
    assert _shape(win) == BEFORE[:5] + [(2, 160), (None, 280)]
    assert win.doc.page.objects[5].geometry.y == 140 and win._sel == [5] and v.entered_group() == 2


def test_group_joins_the_members_inside_their_group(win):
    v = win.view
    v.enter_group(0, 1)
    win._on_objects_copied([1], 0, 40)
    _select(win, [1, 5])
    assert win.act_group.isEnabled()
    win._group_selection()
    # (the new group is a member of group 0, beside group 2)
    assert _shape(win) == [
        (None, 100),
        (0, 100),
        (1, 100),
        (1, 100),
        (0, 160),
        (4, 160),
        (4, 220),
        (None, 280),
    ]
    assert win._sel == [1] and v.entered_group() == 0
    win.undo()
    assert len(win.doc.page.objects) == 7


def test_the_saved_page_reads_back_the_same(win, tmp_path):
    from ctgedit.editing import EditableDocument

    win.view.enter_group(2, 3)
    win.duplicate_selected()
    path = tmp_path / "Copy.ctg"
    path.write_bytes(win.doc.serialize())
    again = EditableDocument.open(str(path))
    assert [(o.parent, o.geometry.x) for o in again.page.objects] == _shape(win)


def test_a_member_picked_with_its_group_s_records_copies_the_group_once(win):
    assert win.doc.edit_units([0, 1, 2, 3, 4]) == [0]
    assert win.doc.edit_units([1, 5]) == [1, 5]
    assert win.doc.group_members([1, 5]) == ([0, 5], None)
    assert win.doc.group_members([1, 3]) == ([1, 2], 0)
    assert win.doc.group_members([]) == ([], None)


def _sizes(w):
    return [(o.geometry.x, o.geometry.extent_x) for o in w.doc.page.objects]


@pytest.mark.parametrize("mode", ["selection", "each"])
def test_the_panels_fields_of_picked_members_are_theirs(win, mode):
    """X and W of two members (rectangles 1 and 3): not the whole group's."""
    from ctgedit.ui.prefs.settings import app_settings

    app_settings().setValue("props/multi_apply", mode)

    def type_into(key, text):
        win.props.set_target(win.doc, [1, 3])
        f = win.props._multi_geom[1][key]
        shown = None if f.is_mixed() else f.value()
        f.lineEdit().setText(text)
        f.lineEdit().textEdited.emit(text)
        f.interpretText()
        f.editingFinished.emit()
        return shown

    doc = win.doc
    steps = len(doc._undo)
    assert _sizes(win)[1:5] == [(100, 40), (160, 100), (160, 40), (220, 40)]
    if mode == "selection":
        assert type_into("w", "200") == 100
        assert _sizes(win)[1:5] == [(100, 80), (220, 80), (220, 80), (220, 40)]
        assert type_into("x", "90") == 100
        assert _sizes(win)[1:5] == [(90, 80), (210, 80), (210, 80), (220, 40)]
    else:
        assert type_into("w", "60") == 40
        assert _sizes(win)[1:5] == [(100, 60), (160, 100), (160, 60), (220, 40)]
        assert type_into("x", "120") is None
        assert _sizes(win)[1:5] == [(120, 60), (120, 140), (120, 60), (220, 40)]
    assert len(doc._undo) == steps + 2
    doc.undo()
    doc.undo()
    assert _shape(win) == BEFORE


def test_ungroup_splits_the_group_that_is_picked(win):
    """The inner group, not the one around it; its members stay in the outer one."""
    start = win.doc.serialize()
    steps = len(win.doc._undo)
    assert win.view.enter_group(0, 3)
    _select(win, [2])
    win._ungroup_selection()
    assert _shape(win) == [(None, 100), (0, 100), (0, 160), (0, 220), (None, 280)]
    assert win._sel == [2, 3] and len(win.doc._undo) == steps + 1
    assert EditableDocument.from_bytes(win.doc.serialize(), win.doc.path).page.objects[3].parent == 0
    win.undo()
    assert _shape(win) == BEFORE and win.doc.serialize() == start
    # (a plain member: the top-level group, as before)
    _select(win, [1])
    win._ungroup_selection()
    assert _shape(win) == [(None, 100), (None, 160), (1, 160), (1, 220), (None, 280)]


def test_ungroup_of_a_genie_in_a_group_keeps_the_group(fx_install):
    d = EditableDocument.open(fx_install.page("FxGenies"))
    genie = next(i for i, o in enumerate(d.page.objects) if o.is_genie and o.parent is None)
    ref = d.genie_link(genie)[:2]
    alone = EditableDocument.from_bytes(d.serialize(), d.path)
    parts = [bytes(alone.parsed.page.objects[i].body_raw[2:]) for i in alone.ungroup_objects([genie])]
    other = d.create_object("rectangle", (600, 400, 640, 440), None)
    group = d.group_objects([genie, other])
    before = d.serialize()
    genie = next(k for k in d._direct_children(group) if d.page.objects[k].is_genie)
    assert d.genie_link(genie)[:2] == ref
    new = d.ungroup_objects([genie])
    top = [i for i in new if d.page.objects[i].parent == group]
    assert top and len(d._direct_children(group)) == len(top) + 1
    assert [bytes(d.parsed.page.objects[i].body_raw[2:]) for i in new] == parts
    data = d.serialize()
    assert not integrity.problems(parse_ctg_bytes(data), len(data))
    d.undo()
    assert d.serialize() == before
