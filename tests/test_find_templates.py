"""Templates in Find and Replace: {{ }} filled in with the inputs of the genie a field is in."""

import os
import re
import shutil

import pytest
from qtkit import app

from ctgedit.editing import EditableDocument
from ctgedit.features import field_template as FT
from ctgedit.features import find_index as FI
from ctgedit.features import find_replace as FR
from ctgedit.workers import find_worker as FW

TAGS = FR.NameFilter("^Tag$")
PARAMS = frozenset({FR.SCOPE_PARAM})
NO_LABEL = "Not changed: the genie has no input Label."
CONTEXT = FT.Context(
    {"Equip": "P101", "Line 1": "a.b", "Equip.item": "X", "Label ": "hi", "Area": "3", "page": "in"},
    "Main",
    "lib.pump",
)


@pytest.fixture
def doc(fx_install):
    return EditableDocument.open(fx_install.page("FxGenies"))


def options(text, **more):
    return FR.FindOptions(text, template=True, **more)


def tags(doc):
    """The Tag of the three pumps, then of the lamp (it has no Label)."""
    links = {i: FR.page_fields(doc).link(i) for i in roots(doc)}
    return [
        doc.genie_all_params(i)["Tag"]
        for genie in ("fxgenie.fx_pump", "fxgenie.fx_lamp")
        for i, link in links.items()
        if link == genie
    ]


def roots(doc):
    return [e.index for e in FR.page_fields(doc).entries if e.root]


@pytest.mark.parametrize(
    "text, result",
    [
        ("{{ Equip }}_CMD", "P101_CMD"),
        ("{{equip}}{{ EQUIP|lower }}", "P101p101"),
        ('{{ inputs["line 1"] }}{{ inputs["Equip.item"] }}{{ Label }}', "a.bXhi"),
        ("{% if Area|int > 2 %}big{% else %}small{% endif %}", "big"),
        ('{{ "%03d" % (Area|int + 100) }}', "103"),
        (r'{{ Equip|regex_replace("P(\d)", "M\1") }}', "M101"),
        ('{{ Nope|default("none") }}', "none"),
        # (a backslash in a text is one)
        (r'{{ "C:\new\x1" }}\{{ "a\\b" }}{{ "\"" }}', r'C:\new\x1\a\b"'),
        # (an input's name comes before what else a template has)
        ("{{ page }} {{ this.page }} {{ this.genie }}", "in Main lib.pump"),
        ("no braces: {n} %Tag%", "no braces: {n} %Tag%"),
    ],
)
def test_fill(text, result):
    assert not FT.problem(text) and FT.fill(text, CONTEXT) == result


@pytest.mark.parametrize(
    "text, why",
    [
        ("{{ Nope }}", "The genie has no input Nope."),
        ('{{ inputs["No"] }}', "The genie has no input No."),
        ("{{ match }}", "match needs a match."),
        ("{{ groups[1] }}", "groups needs a regular expression in Find what."),
        ("{{ Equip.item }}", 'inputs["Name.item"]'),
        ("{{ Equip.__class__ }}", "There is no __class__ here."),
        ("{{ 1 / 0 }}", "division by zero"),
        ("{{ Equip", "end of template"),
        ("{{ Equip|nofilter }}", "nofilter"),
    ],
)
def test_what_cannot_be_filled_in_says_why(text, why):
    with pytest.raises(FT.TemplateError, match=re.escape(why)):
        FT.fill(text, CONTEXT)


def test_reference_reaches_every_name():
    for name in ("Equip", "Line 1", "Equip.item", 'a "b"', "in", "match", "Høyde", "1st"):
        assert FT.fill(FT.reference(name), FT.Context({name: "v"})) == "v", name


def test_groups_of_the_match():
    m = re.search(r"(?P<kind>\w)(\d+)", "P205")

    def fill(text):
        return FT.fill(text, CONTEXT, FT.EXPAND, m)

    assert fill(r"\1{{ Equip }}\2") == "PP101205"
    assert fill(r'{{ groups["kind"] }}{{ groups[2]|int + 1 }} \g<kind> {{ match }}') == "P206 P P205"
    # (what is filled in is text: no group of it is meant)
    assert FT.fill(r"{{ A }}-\2", FT.Context({"A": r"C:\1"}), FT.EXPAND, m) == r"C:\1-205"


def test_a_regular_expression_takes_what_is_filled_in_as_text():
    assert FT.fill(r'^{{ inputs["Line 1"] }}\d', CONTEXT, FT.PATTERN) == r"^a\.b\d"


@pytest.mark.parametrize(
    "text, regex, held",
    [
        ("{{ Equip }}_PV.x", False, "_pv.x"),
        ("a{% if x %}LONGTEXT{% endif %}bc", False, "bc"),
        ("{{ E }}[ab]pump", True, "pump"),
        ("{{ E }}|x", True, ""),
    ],
)
def test_the_text_every_match_holds(text, regex, held):
    assert FR.held_text(options(text, regex=regex)) == held


def test_replace_with_another_input(doc):
    opts = options("FX_PUMP", scopes=PARAMS, fields=TAGS)
    before = tags(doc)
    rep = FR.replace_all([doc], opts, '{{ Label|replace(" ", "_")|upper }}_')
    assert rep.parameters == 3
    # (the lamp has no Label: it stays, and says why)
    assert [h.reason for h in rep.rows if h.reason] == ["The genie has no input Label."] and len(
        rep.problems
    ) == 1
    assert tags(doc) == ["PUMP_1_1", "PUMP_2_2", "PUMP_3_3", "FX_PUMP3"]
    doc.undo()
    assert tags(doc) == before


def test_a_member_follows_its_genies_inputs(doc):
    hits = FR.find_hits(doc, options("FX_PUMP", scopes=frozenset({FR.SCOPE_EXPR})))
    member = next(h for h in hits if h.params == ("Tag",))
    assert member.context.inputs["Label"] == "Pump %s" % member.value[len("FX_PUMP") :][0]
    parts = FR.replaced_field(member.value, options("FX_PUMP"), "{{ Label[-1:] }}X", member.context)
    assert parts[0].startswith(member.context.inputs["Label"][-1] + "X")


def test_search_for_another_input(doc):
    root = roots(doc)[0]
    n = doc.genie_all_params(root)["Label"][-1]
    assert doc.set_genie_binding(root, "Label", "FX_PUMP%s" % n)
    found = FR.find_hits(doc, options("{{ Label }}", scopes=PARAMS, fields=TAGS, match=FR.MATCH_WHOLE))
    assert [h.value for h in found] == ["FX_PUMP%s" % n]
    found = FR.find_hits(doc, options(r"^{{ Label }}$", scopes=PARAMS, fields=TAGS, regex=True))
    assert [h.value for h in found] == ["FX_PUMP%s" % n]
    # an input no genie has, and one that is empty, find nothing
    assert not FR.find_hits(doc, options("{{ Nope }}", scopes=PARAMS))
    assert not FR.find_hits(doc, options("{{ '' }}", scopes=PARAMS))


def test_compare_two_inputs_in_a_condition(doc):
    same = FR.GenieCondition("Tag", "ends", "{{ Label[-1:] }}")
    other = FR.GenieCondition("Tag", "not_contains", "{{ Label[-1:] }}")
    root = roots(doc)[1]
    assert doc.set_genie_binding(root, "Label", "Pump 9")
    found = {c: FR.find_hits(doc, options("", scopes=PARAMS, conditions=(c,))) for c in (same, other)}
    assert root not in {h.index for h in found[same]} and len(found[same]) == 2
    assert [h.index for h in found[other]] == [root]
    assert FR.GenieCondition("Tag", "equals", "{{ x").problem()
    # (an input the genie does not have: it does not match)
    nope = FR.GenieCondition("Tag", "not_equal", "{{ Nope }}")
    assert not FR.find_hits(doc, options("", scopes=PARAMS, conditions=(nope,)))


def test_a_field_that_cannot_be_filled_in_is_left(doc):
    assert doc.create_object("text", (30, 80, 160, 100), None, text="FX_PUMP1") is not None
    before = tags(doc)
    rep = FR.replace_all([doc], options("FX_PUMP1"), "{{ Label }}")
    assert rep.parameters and rep.replaced == rep.parameters
    left = [h for h in rep.rows if h.reason == "The genie has no input Label."]
    assert [h.genie for h in left] == [None] and len(rep.problems) == 1
    assert doc.find_text("FX_PUMP1") and tags(doc) != before


def test_braces_are_text_unless_asked_for(doc):
    opts = FR.FindOptions("FX_PUMP1", scopes=PARAMS, fields=TAGS)
    assert FR.replace_all([doc], opts, "{{ Label }}").replaced == 1
    assert "{{ Label }}" in tags(doc)


@pytest.mark.parametrize("text, found", [("FX_PUMP", 4), ("FX_{{ Label[:4] }}", 3)])
def test_closed_pages(doc, tmp_path, text, found):
    opts = options(text, scopes=PARAMS, fields=TAGS)
    req = {
        "projects": [os.path.dirname(doc.path)],
        "pages": [doc.path],
        "options": FW.options_to_json(opts),
        "replacement": '{{ Label|replace(" ", "") }}_',
        "backup": str(tmp_path / "backup"),
    }
    assert FW.options_from_json(req["options"]) == opts
    rows = FW.find(req)["rows"]
    assert FI.KeptSearch(opts).rows(doc.path) == rows and len(rows) == found
    live = [h.context for h in FR.find_hits(doc, opts)]
    assert list(FI.row_contexts(rows)) == live
    out = FW.replace(req)
    assert out["parameters"] == 3 and len(out["problems"]) == found - 3
    # (the list of changes is filled in from the inputs before the replace)
    assert list(FI.row_contexts(out["changes"])) == live
    assert tags(EditableDocument.open(doc.path)) == ["Pump1_1", "Pump2_2", "Pump3_3", "FX_PUMP3"]


@pytest.fixture
def dialog(doc):
    app()
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog

    dlg = FindReplaceDialog(doc, replace_mode=True)
    dlg._filter_list.add("fields", "^Tag$", regex=True)
    yield dlg
    dlg.reject()


def test_the_dialog_previews_and_replaces(doc, dialog):
    from ctgedit.ui.dialog.find_dialog import BECOMES

    dialog._ed_find.setText("FX_PUMP")
    assert len(dialog.find_all()) == 4
    # (typed after the search: the list follows)
    dialog._ed_repl.setText("{{ Label[-1:] }}_{{ match|lower }}")

    def becomes():
        return [dialog._list.topLevelItem(n).text(BECOMES) for n in range(4)]

    assert becomes() == ["1_fx_pump1", "2_fx_pump2", "3_fx_pump3", NO_LABEL]
    dialog._ed_repl.setText("{{ Nope }}")
    item = dialog._list.topLevelItem(0)
    assert item.text(BECOMES) == item.toolTip(BECOMES) == "Not changed: the genie has no input Nope."
    dialog._ed_repl.setText("{{ Label ")
    assert item.text(BECOMES) == ""
    assert not dialog._b_repall.isEnabled() and dialog._b_all.isEnabled()
    assert "template" in dialog._ed_repl.toolTip() and "template" in dialog._b_repall.toolTip()
    dialog._ed_repl.setText("{{ Label }}-")
    assert dialog._b_repall.isEnabled() and "template" not in dialog._ed_repl.toolTip()
    dialog.replace_all()
    assert tags(doc) == ["Pump 1-1", "Pump 2-2", "Pump 3-3", "FX_PUMP3"]
    assert becomes()[:3] == ["Pump 1-1", "Pump 2-2", "Pump 3-3"]
    assert dialog._list.topLevelItem(3).toolTip(BECOMES) == "The genie has no input Label."
    assert not dialog._list.topLevelItem(3).text(BECOMES)


def test_a_long_list_follows_in_slices(dialog, monkeypatch):
    from PySide6 import QtWidgets
    from ctgedit.ui.dialog import find_dialog as D

    dialog.show()
    dialog._ed_find.setText("FX_PUMP")
    assert len(dialog.find_all()) == 4
    monkeypatch.setattr(D, "MARK_SLICE", 1)
    monkeypatch.setattr(dialog, "_rows_in_view", lambda: [])

    def becomes():
        return [dialog._list.topLevelItem(n).text(D.BECOMES) for n in range(4)]

    before = becomes()
    dialog._ed_repl.setText("{{ Label }}")
    assert becomes() == before and dialog._marks_timer.isActive()
    for _ in range(50):
        QtWidgets.QApplication.processEvents()
    assert becomes() == ["Pump 11", "Pump 22", "Pump 33", NO_LABEL]
    assert not dialog._marks_timer.isActive()
    # (a new search ends what is left of the last one's rows)
    dialog._ed_repl.setText("X")
    dialog._forget_rows()
    assert not dialog._marks_timer.isActive()
    monkeypatch.undo()
    dialog.find_all()
    assert len(dialog._rows_in_view()) == 4


def test_the_dialog_takes_a_template_in_find_what(dialog):
    dialog._ed_find.setText("{{ Label")
    assert "not a valid template" in dialog._filter_problem() and not dialog._b_all.isEnabled()
    dialog._find_regex.set_on(True)
    # (a bracket inside the braces is the template's, not the expression's)
    dialog._ed_find.setText(r'^FX_{{ Label|regex_replace("[ (]\d", "") }}\d$')
    assert not dialog._filter_problem()
    assert len(dialog.find_all()) == 3
    dialog._ed_find.setText("({{ Label }}")
    assert "not a valid regular expression" in dialog._filter_problem()


def test_the_menu_inserts_an_input(dialog):
    labels = [a.text() for a in dialog._repl_inputs.menu().actions()]
    assert "Tag" in labels and "Label" in labels and "Found Text" in labels
    dialog._ed_repl.setText("A_B")
    dialog._ed_repl.setCursorPosition(2)
    next(a for a in dialog._repl_inputs.menu().actions() if a.text() == "Label").trigger()
    assert dialog._ed_repl.text() == "A_{{ Label }}B"
    assert "Found Text" not in [a.text() for a in dialog._find_inputs.menu().actions()]


def test_the_preview_of_a_closed_page(fx_install, monkeypatch):
    from ctgedit.ui.dialog.find_dialog import BECOMES, FindReplaceDialog

    app()
    folder = fx_install.new_project("FxTemplates", tables=False)
    page = os.path.join(folder, "FxGenies.ctg")
    shutil.copyfile(fx_install.page("FxGenies"), page)
    dlg = FindReplaceDialog(None, replace_mode=True)
    try:
        monkeypatch.setattr(dlg, "project_folders", lambda: [folder])
        dlg._rb_project.setChecked(True)
        dlg._ed_find.setText("FX_PUMP")
        dlg._filter_list.add("fields", "^Tag$", regex=True)
        FW.search_page(page, dlg.options())
        hits = dlg.find_all()
        assert len(hits) == 4 and all(h.doc is None for h in hits)
        dlg._ed_repl.setText("{{ Label }}/")
        cells = [dlg._list.topLevelItem(n).text(BECOMES) for n in range(4)]
        assert cells == ["Pump 1/1", "Pump 2/2", "Pump 3/3", NO_LABEL]
        assert {"Tag", "Label"} <= dlg._template_names()
    finally:
        dlg.reject()
