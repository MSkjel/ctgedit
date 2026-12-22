"""A placed genie's member holding a level more than its composition (an older update bound
it from another member): Update Pages composes it again, as CtDraw's load would otherwise
substitute through the surplus level and lose the input. A former nested member, whose
whole subtree holds the level, keeps it."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ctgedit.format import genie_place as GP  # noqa: E402
from ctgedit.format import placement  # noqa: E402


def _open(fx):
    from ctgedit.editing import EditableDocument

    return EditableDocument.open(fx.file("FxMain", "FxMembers.ctg"))


def _host(doc):
    """The placed n2 and the deepest nested root in it (n0's copy)."""
    objs = doc.parsed.page.objects
    k = next(i for i, (lib, el) in doc.genie_instances() if (lib.lower(), el.lower()) == ("fxnest", "n2"))
    end = GP.subtree_end(objs, k)
    roots = [i for i in range(k + 1, end) if objs[i].class_flag and objs[i].subtype_size & 0x200]
    return k, roots[-1]


def _levels(po):
    return len(GP.decode(po).entries)


def _text(po):
    return dict(GP.decode(po).entries[0][1].pairs).get("TXT_OFF")


def _add_level(doc, indices) -> None:
    objs = doc.parsed.page.objects
    for i in indices:
        r = GP.decode(objs[i])
        r.entries = list(r.entries[:2]) + [[b.copy() for b in r.entries[1]]] + list(r.entries[2:])
        objs[i] = GP.to_po(GP.encode(r))


def _update(fx):
    doc = _open(fx)
    assert doc.apply_genie_changes({("fxnest", "n2"): None}, force=True)
    doc.save()
    return _open(fx)


def test_a_member_with_a_surplus_level_is_composed_again(fx_install):
    doc = _open(fx_install)
    _k, root = _host(doc)
    leaf = root + 1
    want, text = _levels(doc.parsed.page.objects[leaf]), _text(doc.parsed.page.objects[leaf])
    _add_level(doc, [leaf])
    doc.save()
    doc = _open(fx_install)
    assert _levels(doc.parsed.page.objects[leaf]) == want + 1  # (stored so)
    doc = _update(fx_install)
    assert _levels(doc.parsed.page.objects[leaf]) == want
    assert _text(doc.parsed.page.objects[leaf]) == text


def test_a_former_nested_member_keeps_its_levels(fx_install):
    doc = _open(fx_install)
    _k, root = _host(doc)
    objs = doc.parsed.page.objects
    sub = list(range(root, GP.subtree_end(objs, root)))
    want = [_levels(objs[i]) for i in sub]
    _add_level(doc, sub)
    doc.save()
    doc = _update(fx_install)
    objs = doc.parsed.page.objects
    par = placement.forest_parents(objs)
    assert [_levels(objs[i]) for i in sub] == [w + 1 for w in want]
    assert par[sub[1]] == root


def test_only_a_member_with_a_surplus_level_is_read_in_full(fx_install, monkeypatch):
    doc = _open(fx_install)
    objs = doc.parsed.page.objects
    k, root = _host(doc)
    read = []
    real = GP.decode
    monkeypatch.setattr(GP, "decode", lambda po, *a, **kw: read.append(po) or real(po, *a, **kw))
    assert GP.surplus_level_fields(objs) == [] and not read
    monkeypatch.undo()
    _add_level(doc, [root + 1])
    monkeypatch.setattr(GP, "decode", lambda po, *a, **kw: read.append(po) or real(po, *a, **kw))
    hits = GP.surplus_level_fields(objs)
    assert {h[0] for h in hits} == {root + 1} and len(read) == 2  # (it and its genie)
