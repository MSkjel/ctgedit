"""Ungroup on a placed genie: its objects keep their look, their place and their values."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ctgedit.format import geometry as G  # noqa: E402
from ctgedit.format import integrity  # noqa: E402
from ctgedit.format.page import parse_ctg_bytes  # noqa: E402

COMMANDS = (0x1010, 0x100B)
LOOK = ("font", "font_size", "text_colour", "line_width", "line_style", "line_colour", "fill_colour", "text")
TURNS = {
    "as placed": lambda d, i: None,
    "turned": lambda d, i: d.rotate_objects([i], True),
    "mirrored": lambda d, i: d.mirror_objects([i], True),
    "twice its size": lambda d, i: d.set_object_rect(i, _twice(d, i)),
}


def _twice(d, i):
    g = d.page.objects[i].geometry
    return (g.x, g.y, g.x + 2 * g.extent_x, g.y + 2 * g.extent_y)


def _page(fx):
    from ctgedit.editing import EditableDocument

    return EditableDocument.open(fx.page("FxShapes"))


def _members(d, first, skip=()):
    """[(kind, look, box, anchor)] of the page's objects from ``first`` on."""
    out = []
    for i in range(first, len(d.page.objects)):
        o, po = d.page.objects[i], d.parsed.page.objects[i]
        if i in skip or po.type_code in COMMANDS:
            continue
        gh = G.parse_geom_header(po.body_raw)
        look = {k: getattr(o.style, k) for k in LOOK} if o.kind.value != "genie" else {}
        out.append((o.kind.value, look, G.norm_rect(gh.rect1), gh.anchor))
    return out


def _captions(d, first):
    return [(o.geometry.x, o.geometry.y, d.caption(o_i)) for o_i, o in _texts(d, first)]


def _texts(d, first):
    return [(i, o) for i, o in enumerate(d.page.objects) if i >= first and o.kind.value == "text"]


@pytest.mark.parametrize("turn", TURNS)
@pytest.mark.parametrize(
    "library, element",
    [("fxgenie", "fx_value"), ("fxgenie", "fx_bitmaps"), ("fxparts", "fx_pipe"), ("fxparts", "fx_picture")],
)
def test_the_objects_keep_their_look_and_place(fx_install, library, element, turn):
    from ctgedit.editing import EditableDocument

    d = _page(fx_install)
    first = len(d.page.objects)
    h = d.place_library_element(library, element, "ctm", (300, 200))
    TURNS[turn](d, h)
    before, stored = _members(d, first, skip=(h,)), d.serialize()
    assert d.ungroup_object(h)
    path = fx_install.page("FxShapes").replace("FxShapes", "Zz")
    with open(path, "wb") as f:
        f.write(d.serialize())
    for doc in (d, EditableDocument.open(path)):
        after = _members(doc, first)
        assert [m[0] for m in after] == [m[0] for m in before]
        for was, now in zip(before, after):
            text = was[0] == "text"
            # (a text's size and its box follow its font: a point or a few pixels)
            keys = [
                k for k in LOOK if was[1][k] is not None and not (text and k in ("font_size", "line_colour"))
            ]
            assert {k: now[1][k] for k in keys} == {k: was[1][k] for k in keys}
            if text:
                assert abs(now[1]["font_size"] - was[1]["font_size"]) <= 1 and now[3] == was[3]
            else:
                assert now[2] == was[2]
    raw = d.serialize()
    assert not integrity.problems(parse_ctg_bytes(raw), len(raw))
    d.undo()
    assert d.serialize() == stored


def test_a_nested_genie_stays_a_genie_with_the_inputs_it_showed(fx_install):
    d = _page(fx_install)
    first = len(d.page.objects)
    h = d.place_library_element("fxnest", "n1", "ctm", (400, 300), params={"Name": "Pump"})
    shown = _captions(d, first)
    assert any("Pump L1" in c for _x, _y, c in shown)
    d.ungroup_object(h)
    assert _captions(d, first) == shown
    k = next(i for i in range(first, len(d.page.objects)) if d.genie_link(i))
    assert d.genie_link(k) == ("fxnest", "n0", "ctm")
    assert d.genie_instance_bindings(k) == {"Label": "Pump L1"}
    raw = d.parsed.page.link_table_raw.lower()
    assert b"fxnest.n0.<ctm" in raw and b"fxnest.n1.<ctm" not in raw
    d.update_genie_instances({("fxnest", "n0")})
    assert _captions(d, first) == shown
    assert d.set_genie_bindings(k, {"Label": "Other"})
    assert "Other" in [c for _x, _y, c in _captions(d, first)]


def _library_genie(fx, name, binding):
    """fxnest.<name>: a text 'Host %Name%' and fxnest.inner at (120, 120) with RowNum bound."""
    from ctgedit.editing import ElementDocument, libraries_changed

    lib = fx.file("FxLib", "fxnest.ctm")
    for element in ("inner", name):
        d = ElementDocument.new_element(lib, element, "genie")
        d.create_object("rectangle", (0, 0, 60, 20))
        t = d.create_object("text", (5, 5, 50, 20))
        d.set_text(t, "Row %RowNum%" if element == "inner" else "Host %Name%")
        if element == "inner":
            d.set_text(d.create_object("text", (5, 30, 50, 45)), "Of %AN%")
        else:
            d.place_library_element("fxnest", "inner", "ctm", (120, 120), {"RowNum": binding})
        d.save()
        libraries_changed()
    return lib


@pytest.mark.parametrize(
    "binding, row", [("%Name%", "Row Pump"), ("5", "Row 5"), ("A_%Name%_B", "Row A_Pump_B")]
)
def test_ungroup_in_a_library_genie_changes_nothing_on_its_pages(fx_install, binding, row):
    from ctgedit.editing import ElementDocument, libraries_changed

    lib = _library_genie(fx_install, "host", binding)

    def placed():
        d = _page(fx_install)
        first = len(d.page.objects)
        d.place_library_element("fxnest", "host", "ctm", (500, 400), params={"Name": "Pump"})
        params = [p for p in d.genie_parameters("fxnest", "host") if p != "AN"]
        return _captions(d, first), params

    before = placed()
    assert row in [c for _x, _y, c in before[0]]
    d = ElementDocument.open_element(lib, "host")
    d.ungroup_object(next(i for i, _l in d.replaceable_genies()))
    d.save()
    libraries_changed()
    assert not ElementDocument.open_element(lib, "host").replaceable_genies()
    assert placed() == before


def test_the_objects_can_be_copied_to_a_library(fx_install):
    from ctgedit.editing import libraries_changed

    lib = _library_genie(fx_install, "host", "5")
    d = _page(fx_install)
    first = len(d.page.objects)
    h = d.place_library_element("fxnest", "inner", "ctm", (500, 400), params={"RowNum": "5"})
    shown = _captions(d, first)
    d.copy_to_library(d.ungroup_object(h), lib, "copy")
    libraries_changed()
    p = _page(fx_install)
    p.place_library_element("fxnest", "copy", "ctm", (500, 400), None)
    assert _captions(p, first) == shown


def test_a_genie_the_page_shows_in_an_older_version_is_brought_up_to_date_first(fx_install):
    from ctgedit.editing import ElementDocument, libraries_changed

    lib = _library_genie(fx_install, "host", "5")
    d = _page(fx_install)
    first = len(d.page.objects)
    h = d.place_library_element("fxnest", "inner", "ctm", (500, 400), params={"RowNum": "7"})
    other = d.place_library_element("fxnest", "inner", "ctm", (100, 400), params={"RowNum": "8"})
    e = ElementDocument.open_element(lib, "inner")
    e.set_text(e.create_object("text", (5, 50, 50, 65)), "New")
    e.save()
    libraries_changed()
    before = d.serialize()
    d.ungroup_objects([h, other])
    texts = [c for _x, _y, c in _captions(d, first)]
    assert texts.count("New") == 2 and {"Row 7", "Row 8"} <= set(texts)
    assert not any(o.kind.value == "genie" for o in d.page.objects[first:])
    d.undo()
    assert d.serialize() == before


def test_a_symbol_the_page_shows_in_an_older_version_keeps_its_look(fx_install):
    from ctgedit.editing import ElementDocument, libraries_changed

    lib = os.path.join(fx_install.project("FxLib"), "fxlamp.ctl")
    e = ElementDocument.new_element(lib, "lamp", "symbol")
    e.set_line_width(e.create_object("rectangle", (0, 0, 40, 40)), 4)
    e.set_line_width(e.create_object("ellipse", (10, 10, 30, 30)), 3)
    e.save()
    libraries_changed()
    d = _page(fx_install)
    first = len(d.page.objects)
    roots = [d.place_library_element("fxlamp", "lamp", "ctl", (x, 200)) for x in (300, 400)]
    e = ElementDocument.open_element(lib, "lamp")
    e.set_line_width(e.create_object("line", (0, 50, 40, 50)), 2)
    e.save()
    libraries_changed()
    before = d.serialize()
    d.ungroup_objects(roots)
    got = [(o.kind.value, o.style.line_width) for o in d.page.objects[first:]]
    assert got == [("rectangle", 4), ("ellipse", 3), ("line", 2)] * 2
    d.undo()
    assert d.serialize() == before
