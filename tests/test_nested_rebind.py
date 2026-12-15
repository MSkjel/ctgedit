"""A nested genie copy whose member holds another member's substitution levels: composed
again from its element (Compose Nested Genies Again), and never made by an update."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from ctgedit.format import genie_place as GP  # noqa: E402

#: n1 nests n0: its copy's root and the copy's text member (an opened element's records)
COPY, MEMBER = 1, 2


def _lib(fx):
    return fx.file("FxLib", "fxnest.ctm")


def _surplus(doc) -> None:
    """The copy's text member with one level more than n0's record and the copy's own
    (what an update that bound it to a deeper member left)."""
    objs = doc.parsed.page.objects
    r = GP.decode(objs[MEMBER])
    r.entries = list(r.entries[:2]) + [list(r.entries[1])] + list(r.entries[2:])
    objs[MEMBER] = GP.to_po(GP.encode(r))


def test_a_member_with_another_members_levels_is_composed_again(fx_install):
    from ctgedit.editing import ElementDocument, libraries_changed

    lib = _lib(fx_install)
    d = ElementDocument.open_element(lib, "n1")
    want = len(GP.decode(d.parsed.page.objects[MEMBER]).entries)
    text = dict(d.object_properties(MEMBER)).get("TXT_OFF")
    _surplus(d)
    d.save()
    libraries_changed()
    d = ElementDocument.open_element(lib, "n1")
    assert len(GP.decode(d.parsed.page.objects[MEMBER]).entries) == want + 1  # (stored so)
    assert d.update_nested_genies(every=True)
    assert len(GP.decode(d.parsed.page.objects[MEMBER]).entries) == want
    assert dict(d.object_properties(MEMBER)).get("TXT_OFF") == text


def test_an_update_never_keeps_a_deeper_members_levels(fx_install):
    """match_instance: a handle found under a parent linked to another element parent, or
    at another depth, is no continuing member; _continuing drops a member that would keep
    more levels than its record plus the copy's own."""
    from ctgedit.editing import ElementDocument

    d = ElementDocument.open_element(_lib(fx_install), "n1")
    objs = d.parsed.page.objects
    end = GP.subtree_end(objs, COPY)
    stale = list(objs[COPY:end])
    sub = GP.load_element(_lib(fx_install), "n0")
    recs = sub.records
    assert len(recs) == len(stale)
    assert GP._continuing(GP.match_instance(stale, recs), stale, sub) == list(range(len(recs)))
    _surplus(d)
    stale = list(d.parsed.page.objects[COPY:end])
    got = GP._continuing(GP.match_instance(stale, recs), stale, sub)
    assert got[MEMBER - COPY] is None and all(got[j] == j for j in range(len(recs)) if j != MEMBER - COPY)
