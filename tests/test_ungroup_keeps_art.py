"""Ungroup of a placed genie or grouped symbol: its parts keep the look, place and values they
had, on screen and after a save. (The page's copy of a genie holds no art: a member's lines,
fill, font and corners come from the library while it is linked.)"""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ctgedit.editing import EditableDocument, ElementDocument  # noqa: E402
from ctgedit.format import genie_place as GP  # noqa: E402
from ctgedit.format import integrity  # noqa: E402
from ctgedit.format.codes import INPUT_TCS  # noqa: E402
from ctgedit.format.page import parse_ctg_bytes  # noqa: E402


def _look(doc, indices):
    """What each record draws: kind, colours, font, corners and place."""
    out = []
    for i in indices:
        o = doc.page.objects[i]
        s, g = o.style, o.geometry
        if doc.parsed.page.objects[i].type_code in INPUT_TCS:
            continue  # (a command draws nothing)
        out.append(
            (
                o.kind.value,
                (s.filled and s.fill_colour, s.line_style, s.line_colour or 0, s.gradient_mode),
                (s.text, s.font, s.font_size, s.bold, s.text_colour),
                (g.x, g.y, g.extent_x, g.extent_y, [tuple(n) for n in g.nodes or ()]),
                o.raw.get("_embedded_bmp") is not None,
            )
        )
    return out


def _same(now, before):
    """The same looks; a turned text's frame may be a pixel off (it is measured in its own font,
    as at every save)."""
    assert len(now) == len(before)
    for (kind, *look, place, pic), (kind0, *look0, place0, pic0) in zip(now, before):
        assert (kind, look, pic) == (kind0, look0, pic0) and place[4] == place0[4]
        off = 1 if kind == "text" else 0
        assert all(abs(a - b) <= off for a, b in zip(place[:4], place0[:4])), (place, place0)


def _ungroup(doc, root):
    before = _look(doc, doc.subtree(root)[1:])
    parts = doc.ungroup_objects([root])
    _same(_look(doc, parts), before)
    return parts


def _saved(doc):
    """The document read back from the bytes a save writes."""
    data = doc.serialize()
    assert not integrity.problems(parse_ctg_bytes(data), len(data))
    return EditableDocument.from_bytes(data, doc.path)


def _place(page, library, element, at=(100, 100), values=None):
    doc = EditableDocument.open(page)
    doc.delete_objects(range(len(doc.page.objects)))
    return doc, doc.place_library_element(library, element, "ctm", at, values or {})


def test_the_parts_of_a_genie_keep_their_art(fx_page):
    """A pump: a gradient body, an arrow and a caption, none of which the page's copy holds."""
    doc, root = _place(fx_page("FxShapes"), "fxgenie", "fx_pump", values={"Tag": "FX_P1"})
    start = doc.serialize()
    steps = len(doc._undo)
    parts = _ungroup(doc, root)
    assert len(doc._undo) == steps + 1
    look = _look(doc, parts)
    assert not any(doc.parsed.page.objects[i].subtype_size & 0x201 for i in parts if doc.page.objects[i].kind)
    # (the file holds the art itself, not only the screen)
    assert _look(_saved(doc), parts) == look
    assert "fxgenie" not in repr(doc.parsed.page.link_table_raw)
    doc.undo()
    assert doc.serialize() == start


@pytest.mark.parametrize("op", ["cw", "mh", "cw mh"])
def test_a_turned_genie_ungroups_where_it_stands(fx_page, op):
    doc, root = _place(fx_page("FxShapes"), "fxgenie", "fx_pump", values={"Tag": "FX_P1"})
    for step in op.split():
        doc.rotate_objects([root]) if step == "cw" else doc.mirror_objects([root])
    _ungroup(doc, root)


def test_a_genie_inside_keeps_its_link_and_the_values_passed_on_to_it(fx_page):
    doc, root = _place(fx_page("FxShapes"), "fxnest", "n4", values={"Name": "Pump", "Extra": "X"})
    parts = _ungroup(doc, root)
    texts = [doc.page.objects[i].style.text for i in parts]
    assert "EX" in texts and "Pump 3" in texts
    nested = [i for i in parts if doc.parsed.page.objects[i].subtype_size & 0x201 == 0x201]
    assert len(nested) == 1
    rec = GP.decode(doc.parsed.page.objects[nested[0]])
    assert rec.link == "fxnest.n3.<ctm"
    assert dict(rec.entries[1][1].pairs) == {"Name": "Pump", "Extra": "EX"}
    # the page's next update from the library changes nothing: the values are its own
    assert doc.update_genie_instances() == 0


def test_a_grouped_symbol_and_its_commands(fx_install):
    """A placed symbol of several objects breaks apart too; the commands on it go with it."""
    doc = EditableDocument.open(fx_install.page("FxSymbols"))
    root = next(
        r
        for r in doc.page.roots()
        if doc.parsed.page.objects[r].type_code == 0x08 and doc.symbol_link(r)["ext"] == "ctl"
    )
    before = _look(doc, doc.subtree(root)[1:])
    doc.set_input_commands(root, touch={"CMD": "Beep(1)"})
    parts = doc.ungroup_objects([root])
    assert _look(doc, parts) == before


def test_a_genie_whose_library_is_not_there_stays(fx_install):
    doc = EditableDocument.open(fx_install.page("FxMissing"))
    start = doc.serialize()
    root = next(r for r in doc.page.roots() if doc.parsed.page.objects[r].subtype_size & 0x200)
    with pytest.raises(ValueError, match="not on this project's include path"):
        doc.ungroup_objects([root])
    assert doc.serialize() == start and not doc._undo


def test_a_genie_ungrouped_in_a_genie_window(fx_install):
    """In the library's genie window as on a page."""
    lib = fx_install.file("FxLib", "fxgenie.ctm")
    el = ElementDocument.open_element(lib, "fx_pump")
    el.delete_objects(range(len(el.page.objects)))
    root = el.place_library_element("fxnest", "n1", "ctm", (50, 50), {"Name": "%Tag%"})
    before = _look(el, el.subtree(root)[1:])
    parts = el.ungroup_objects([root])
    assert _look(el, parts) == before
