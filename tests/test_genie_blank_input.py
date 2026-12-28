"""A genie input set to blank reads blank (or its genie's default), and stays so."""

import pytest

from ctgedit.format import genie_place as GP, writer


def _open(path):
    from ctgedit.editing import EditableDocument

    return EditableDocument.open(path)


def _genie(doc, link, **having):
    for i, l in doc.genie_instances():
        if l == link and all(doc.genie_all_params(i).get(k) == v for k, v in having.items()):
            return i
    raise AssertionError("no %s.%s with %s" % (link + (having,)))


def _shown(doc, root):
    """The texts the genie's members draw."""
    out = []
    for j in doc.subtree(root)[1:]:
        r = GP.decode(doc.parsed.page.objects[j])
        out += [v for k, v in (r.entries[0][1].pairs if r.entries else ()) if k == "TXT_OFF"]
    return out


def _stored(doc, root):
    """Every value the genie's records hold, bindings too."""
    out = set()
    for j in doc.subtree(root):
        r = GP.decode(doc.parsed.page.objects[j])
        out |= {v for level in r.entries or () for _k, v in level[1].pairs}
    return out


@pytest.fixture
def parts(fx_page):
    """(FxParts, its fx_default genie: Title has a default, Tag none)."""
    doc = _open(fx_page("FxParts"))
    return doc, _genie(doc, ("fxparts", "fx_default"))


def _records(doc):
    return [writer.object_payload(p) for p in doc.parsed.page.objects]


@pytest.mark.parametrize("dialog", (False, True))
def test_a_blanked_input_is_blank_and_stays_blank(parts, dialog):
    doc, i = parts
    assert doc.genie_all_params(i) == {"Title": "Pump", "Tag": "FX_PUMP2"}
    before = _records(doc)
    assert doc.set_genie_bindings(i, {"Tag": ""}, dialog=dialog)
    assert doc.genie_all_params(i)["Tag"] == "" and _shown(doc, i) == ["Pump"]
    assert "FX_PUMP2" not in _stored(doc, i)
    # an edit of another input does not bring it back
    assert doc.set_genie_bindings(i, {"Title": "Drain"}, dialog=dialog)
    assert doc.genie_all_params(i) == {"Title": "Drain", "Tag": ""} and _shown(doc, i) == ["Drain"]
    doc.save()
    again = _open(doc.path)
    assert again.genie_all_params(i) == {"Title": "Drain", "Tag": ""} and _shown(again, i) == ["Drain"]
    doc.undo()
    doc.undo()
    assert _records(doc) == before
    # nothing to do is no change
    assert doc.set_genie_bindings(i, {"Tag": ""}) and not doc.set_genie_bindings(i, {"Tag": ""})


def test_a_blanked_input_takes_the_genies_default(parts):
    doc, i = parts
    doc.set_genie_binding(i, "Title", "Drain")
    assert doc.set_genie_binding(i, "title", "")
    assert doc.genie_all_params(i)["Title"] == "Pump" and _shown(doc, i) == ["Pump", "FX_PUMP2"]
    assert "Drain" not in _stored(doc, i)


def test_an_input_that_reaches_a_nested_genie_is_blanked_there_too(fx_page):
    doc = _open(fx_page("FxGenies"))
    i = _genie(doc, ("fxnest", "n4"))
    (name, value) = next((k, v) for k, v in doc.genie_all_params(i).items() if v)
    assert any(value in v for v in _stored(doc, i))
    assert doc.set_genie_binding(i, name, "")
    assert doc.genie_all_params(i)[name] == "" and not any(value in v for v in _stored(doc, i))


def test_a_genie_in_a_genie_window(fx_install):
    """The element form: the blanked input goes, the genie's own parameters stay."""
    from ctgedit.editing import ElementDocument

    doc = ElementDocument.open_element(fx_install.file("FxLib", "fxnest.ctm"), "n1")
    ((i, link),) = [(i, l) for i, l in doc.replaceable_genies()]
    was = {k: v for k, v in doc.genie_all_params(i).items() if v}
    assert was
    name = next(iter(was))
    assert doc.set_genie_binding(i, name, "")
    now = doc.genie_all_params(i)
    assert not now[name] and all(now[k] == v for k, v in was.items() if k != name)


def test_replace_all_with_nothing_reports_what_it_did(parts):
    from ctgedit.features import find_replace as FR

    doc, i = parts
    link = FR.NameFilter("^AN%d$" % doc.page.objects[i].an)
    tag = FR.FindOptions("FX_PUMP2", scopes=frozenset({FR.SCOPE_PARAM}), objects=link)
    rep = FR.replace_all([doc], tag, "")
    assert (rep.replaced, rep.problems) == (1, []) and not FR.find_hits(doc, tag)
    # blank shows the genie's own default, which the value is already: nothing changes, and it
    # is said
    title = FR.FindOptions("Pump", scopes=frozenset({FR.SCOPE_PARAM}), objects=link)
    before = _records(doc)
    rep = FR.replace_all([doc], title, "")
    assert rep.replaced == 0 and len(rep.problems) == 1 and "default" in rep.problems[0]
    assert _records(doc) == before
