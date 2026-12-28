"""A group follows an edit of its members: a deleted member takes its share of the group's box
with it, the last one takes the group; Convert to Bitmap of a member leaves the others."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ctgedit.editing import EditableDocument  # noqa: E402
from ctgedit.format import integrity  # noqa: E402
from ctgedit.format.page import parse_ctg_bytes  # noqa: E402


@pytest.fixture()
def doc(fx_install):
    """Group 0 {rectangle 1 at 100, group 2 {rectangles 3 at 160, 4 at 220}}, rectangle 5."""
    d = EditableDocument.open(fx_install.page("FxShapes"))
    d.delete_objects(range(len(d.page.objects)))
    r = [
        d.create_object("rectangle", (100 + 60 * k, 100, 140 + 60 * k, 140), None, colour=0x336699)
        for k in range(4)
    ]
    d.group_objects([0, d.group_objects(r[1:3])])
    assert d.unit_box(0) == (100, 100, 260, 140)
    return d


def _box(d, i):
    g = d.page.objects[i].geometry
    return (g.x, g.y, g.x + g.extent_x, g.y + g.extent_y)


def _sound(d):
    data = d.serialize()
    assert not integrity.problems(parse_ctg_bytes(data), len(data))
    return EditableDocument.from_bytes(data, d.path)


def test_the_box_of_a_group_follows_a_deleted_member(doc):
    start, steps = doc.serialize(), len(doc._undo)
    doc.delete_objects([4])
    assert len(doc._undo) == steps + 1
    assert _box(doc, 2) == (160, 100, 200, 140)  # the group it was in
    assert doc.unit_box(0) == (100, 100, 200, 140)  # and the one around that
    assert _sound(doc).unit_box(0) == (100, 100, 200, 140)
    # (it follows its members on, as before)
    doc.set_object_rect(1, (80, 100, 120, 140))
    assert doc.unit_box(0) == (80, 100, 200, 140)
    doc.undo()
    doc.undo()
    assert doc.serialize() == start and doc.unit_box(0) == (100, 100, 260, 140)
    doc.redo()
    assert doc.unit_box(0) == (100, 100, 200, 140)


def test_a_group_goes_with_its_last_member(doc):
    start = doc.serialize()
    doc.set_input_commands(2, touch={"CMD": "Beep(1)"})
    with_command = doc.serialize()
    doc.delete_objects([3, 4])
    assert [(o.kind.value, o.parent) for o in doc.page.objects] == [
        ("group", None),
        ("rectangle", 0),
        ("rectangle", None),
    ]
    assert doc.unit_box(0) == (100, 100, 140, 140)
    doc.delete_objects([1])
    assert [o.kind.value for o in doc.page.objects] == ["rectangle"]
    _sound(doc)
    doc.undo()
    doc.undo()
    assert doc.serialize() == with_command
    doc.undo()
    assert doc.serialize() == start


@pytest.mark.parametrize("picked", [[3], [3, 4], [1, 4]])
def test_convert_to_bitmap_takes_the_picked_members_only(doc, picked):
    """The bitmap stands in the group of the lowest one; every other object is as it was."""
    start, steps = doc.serialize(), len(doc._undo)
    others = [bytes(doc.parsed.page.objects[i].body_raw) for i in (1, 3, 4, 5) if i not in picked]
    group = doc.page.objects[picked[0]].parent
    box = doc.selection_extent(picked, bounds=True)
    w, h = box[2] - box[0], box[3] - box[1]
    new = doc.convert_to_bitmap(picked, box, bytes(4 * w * h), w, h)
    assert len(doc._undo) == steps + 1
    assert len(doc.page.objects) == 6 - len(picked) + 1
    assert doc.parsed.page.objects[new].type_code == 0x07 and doc.page.objects[new].parent == group
    now = [bytes(po.body_raw) for po in doc.parsed.page.objects]
    assert all(b in now for b in others)
    _sound(doc)
    doc.undo()
    assert doc.serialize() == start


def test_convert_to_bitmap_of_a_member_in_the_window(doc, fx_install):
    """As the command does it: a member selected inside the group."""
    from qtkit import app as _app

    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    try:
        doc.save()
        w.open_document(doc.path)
        w._sel = [1]
        w._convert_to_bitmap()
        assert [(o.kind.value, o.parent) for o in w.doc.page.objects] == [
            ("group", None),
            ("symbol", 0),
            ("group", 0),
            ("rectangle", 2),
            ("rectangle", 2),
            ("rectangle", None),
        ]
        g = w.doc.page.objects[1].geometry
        assert (g.x, g.y) == (100, 100) and g.extent_x < 50 and g.extent_y < 50  # (its own box)
        assert w.doc.unit_box(0) == (100, 100, 260, 141)
    finally:
        w.doc.dirty = False
        w.hide()
        w.deleteLater()
