"""Check Page: a genie member holding substitution levels its genie does not give it (the
Graphics Builder's load substitutes through them and loses an input)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ctgedit.features import page_checks as PC  # noqa: E402
from ctgedit.format import genie_place as GP  # noqa: E402

CODES = ("genie_levels_stale", "genie_levels_wrong")


def _open(fx):
    from ctgedit.editing import EditableDocument

    return EditableDocument.open(fx.file("FxMain", "FxMembers.ctg"))


def _findings(doc):
    return [f for f in PC.check_document(doc, measure=lambda *a: None).findings if f.code in CODES]


def _member(doc):
    """A member of the placed n2 with a value its inputs give."""
    objs = doc.parsed.page.objects
    k = next(i for i, (lib, el) in doc.genie_instances() if (lib.lower(), el.lower()) == ("fxnest", "n2"))
    for i in range(k + 1, GP.subtree_end(objs, k)):
        if objs[i].class_flag:
            continue
        ents = GP.decode(objs[i]).entries
        if ents and any("%" in t for _k, t in ents[0][2].pairs):
            key = next(kk for kk, t in ents[0][2].pairs if "%" in t)
            return i, key
    raise AssertionError("no member with an input")


def _plant(fx, wrong: bool):
    """An empty level after the member's own: CtDraw's load would empty its input."""
    doc = _open(fx)
    i, key = _member(doc)
    objs = doc.parsed.page.objects
    r = GP.decode(objs[i])
    r.entries = [r.entries[0], [GP.Bag([], 0), GP.Bag([], 0), GP.Bag([], 0)]] + list(r.entries[1:])
    if wrong:
        r.entries[0][1].set(key, GP.load_values(r.entries)[key.lower()][1])
    objs[i] = GP.to_po(GP.encode(r))
    doc.save()
    return i, key


def test_a_clean_page_has_no_level_findings(fx_install):
    assert _findings(_open(fx_install)) == []


def test_a_value_the_next_save_would_change_is_a_warning(fx_install):
    i, key = _plant(fx_install, wrong=False)
    (f,) = _findings(_open(fx_install))
    assert (f.level, f.code, f.index, f.field) == (PC.WARNING, "genie_levels_stale", i, key)
    assert "will change" in f.message and "Update every page" in f.message


def test_a_value_already_changed_is_an_error(fx_install):
    i, key = _plant(fx_install, wrong=True)
    (f,) = _findings(_open(fx_install))
    assert (f.level, f.code, f.index, f.field) == (PC.ERROR, "genie_levels_wrong", i, key)


def test_updating_the_genie_clears_it(fx_install):
    _plant(fx_install, wrong=True)
    doc = _open(fx_install)
    assert doc.apply_genie_changes({("fxnest", "n2"): None}, force=True)
    doc.save()
    assert _findings(_open(fx_install)) == []
