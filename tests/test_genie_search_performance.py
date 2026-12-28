import os
import struct

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_element_search_classifies_once_and_refreshes_after_edit_and_undo(fx_install, monkeypatch):
    from ctgedit.editing import ElementDocument
    from ctgedit.features import find_replace as fr
    from ctgedit.format import genie_norm

    doc = ElementDocument.open_element(fx_install.file("FxLib", "fxgenie.ctm"), "fx_value")
    idx = next(i for i, po in enumerate(doc.objects) if po.type_code == 5)
    original = genie_norm.is_genie_element
    calls = []

    def counted(records):
        calls.append(len(records))
        return original(records)

    monkeypatch.setattr(genie_norm, "is_genie_element", counted)
    doc.__dict__.pop("_genie_classification", None)

    def found(text):
        return any(h.index == idx for h in fr.find_hits(doc, fr.FindOptions(text)))

    assert found("Description")
    assert not found("NewCaption")
    assert doc.object_properties(idx)["TXT_OFF"] == "@(%Description%)"
    assert len(calls) == 1
    assert doc.set_text(idx, "%NewCaption%")
    assert found("NewCaption")
    assert not found("Description")
    assert len(calls) > 1
    before = len(calls)
    doc.undo()
    assert found("Description")
    assert not found("NewCaption")
    assert len(calls) > before


def test_partial_decode_agrees_with_full_decode_on_nested_members(fx_install):
    from ctgedit.format import genie_place as gp
    from ctgedit.format import symbols, writer

    lib = symbols.open_library(fx_install.file("FxLib", "fxnest.ctm"))
    levels = set()
    for po in lib.element_objects("n1"):
        if po.raw_payload is not None or not po.subtype_size & 8:
            continue
        full = gp.decode(po)
        levels.add(len(full.entries))
        assert gp._levels(po) == len(full.entries)
        assert gp.encode(full) == writer.object_payload(po)
        for column in (0, 2):
            subset = gp.decode(po, only_bag=column)
            assert [e[column] for e in subset.entries] == [e[column] for e in full.entries]
    assert max(levels) >= 3


def test_literal_runs_and_escaped_tokens_preserve_substitution_limits():
    from ctgedit.format import genie_place as gp

    inputs = gp.Bag([("a%b", "ok"), ("x", "123")])
    blank = gp.Bag([])
    assert gp.substitute("a" * 300, inputs, blank) == "a" * 254
    assert gp.substitute("a" * 252 + "%x%end", inputs, blank) == "a" * 252
    assert gp.substitute("%a^%b%" + "b" * 300, inputs, blank) == "ok" + "b" * 252
    assert gp.substitute("a%missing", inputs, blank) == "a%missing"
    assert gp.template_refs(gp.Bag([("", "a%a^%b%%x%tail%A^%B%")])) == ["a%b", "x"]


@pytest.mark.parametrize("text", ["", "abcdef", "A_A_A_A", "İstanbul", "ΔΟΣ", "a\nb"])
def test_find_predicate_agrees_with_replace_spans(text):
    from ctgedit.features import find_replace as fr

    for query in ("a", "_", "i", "İ", "δος", "ab", ".*b"):
        for how in (fr.MATCH_PART, fr.MATCH_WORD, fr.MATCH_WHOLE):
            for regex in (False, True):
                opts = fr.FindOptions(query, match=how, regex=regex)
                assert fr._field_test(opts)(text) == bool(fr.match_spans(text, query, how, regex))


def test_member_search_checks_root_parameter_values_once_per_query(fx_install, monkeypatch):
    from ctgedit.editing import EditableDocument
    from ctgedit.features import find_replace as fr

    doc = EditableDocument.open(fx_install.page("FxGenies"))
    pf = fr.page_fields(doc)
    params = pf.params
    reads = []

    def counted(root):
        reads.append(root)
        return params(root)

    monkeypatch.setattr(pf, "params", counted)
    opts = fr.FindOptions("FX_PUMP1", scopes=frozenset({fr.SCOPE_EXPR}))
    hits = fr.find_hits(doc, opts)
    assert sum(h.params == ("Tag",) for h in hits) >= 2
    # (once for the members' routes, once for what a template is filled in with)
    assert reads and len(reads) == 2 * len(set(reads))
    reads.clear()
    assert fr.find_hits(doc, opts) == hits
    assert reads and len(reads) == 2 * len(set(reads))


def test_level_count_rejects_a_truncated_member(fx_install):
    from copy import copy
    from ctgedit.format import genie_place as gp
    from ctgedit.format import geometry, symbols

    lib = symbols.open_library(fx_install.file("FxLib", "fxnest.ctm"))
    po = copy(next(o for o in lib.element_objects("n1") if o.subtype_size & 9 == 8))
    # Truncate the first bag after the level count.
    po.body_raw = po.body_raw[: geometry.parse_geom_header(po.body_raw).end + 3]

    with pytest.raises(struct.error):
        gp._levels(po)


def test_update_reuses_loaded_elements_and_still_emits_complete_records(fx_install, monkeypatch):
    from ctgedit.editing import EditableDocument
    from ctgedit.format import genie_place as gp
    from ctgedit.format import writer

    path = fx_install.page("FxParts")
    refresh = gp.refresh_instance
    calls = []

    def observed(*args, **kwargs):
        calls.append((kwargs.get("element") is not None, kwargs.get("shells")))
        return refresh(*args, **kwargs)

    doc = EditableDocument.open(path)
    monkeypatch.setattr(gp, "refresh_instance", observed)
    changed = doc.update_genie_instances()
    assert changed and calls and all(loaded and shells for loaded, shells in calls)

    def full(*args, **kwargs):
        return refresh(*args, **dict(kwargs, element=None, shells=False))

    ref = EditableDocument.open(path)
    monkeypatch.setattr(gp, "refresh_instance", full)
    assert ref.update_genie_instances() == changed
    assert [writer.object_payload(o) for o in doc.objects] == [writer.object_payload(o) for o in ref.objects]
    assert [doc.object_properties(i) for i in range(len(doc.objects))] == [
        ref.object_properties(i) for i in range(len(ref.objects))
    ]


def test_typing_a_replacement_only_redraws_editable_rows(fx_install, monkeypatch):
    from dataclasses import replace
    from qtkit import app

    from ctgedit.editing import EditableDocument
    from ctgedit.features import find_replace as fr
    from ctgedit.ui.dialog import find_dialog as fd, find_marks as fm

    app()
    doc = EditableDocument.open(fx_install.page("FxGenies"))
    dlg = fd.FindReplaceDialog(doc, replace_mode=True)
    try:
        dlg._ed_find.setText("FX_PUMP1")
        hit = next(h for h in fr.find_hits(doc, fr.FindOptions("FX_PUMP1")) if h.replaceable)
        dlg._hits = [hit, replace(hit, reason="Locked")]
        dlg._fill()
        editable, locked = [dlg._list.topLevelItem(i) for i in range(2)]
        marks = locked.data(fd.TEXT, fm.MARKS_ROLE)
        assert marks and marks[1]
        seen = []
        original = dlg._becomes

        def counted(h, opts=None):
            seen.append(h)
            return original(h, opts)

        monkeypatch.setattr(dlg, "_becomes", counted)
        dlg._ed_repl.setText("FX_PUMP2")
        assert seen == [hit]
        assert "FX_PUMP2" in editable.text(fd.BECOMES)
        assert not locked.text(fd.BECOMES)
        assert locked.data(fd.TEXT, fm.MARKS_ROLE) == marks
        dlg.set_replace_mode(False)
        assert editable.data(fd.TEXT, fm.MARKS_ROLE)[0] == fm.MATCH
        dlg._clear_stale()
        seen.clear()
        dlg._ed_repl.setText("FX_PUMP3")
        assert not seen
    finally:
        dlg.close()
