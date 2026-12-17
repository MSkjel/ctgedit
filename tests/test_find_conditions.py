"""Find and Replace on matching Genie instances."""

import os

import pytest
from qtkit import app

from ctgedit.editing import EditableDocument
from ctgedit.features import find_index as FI
from ctgedit.features import find_replace as FR
from ctgedit.workers import find_worker as FW

Condition = FR.GenieCondition


@pytest.fixture
def doc(fx_install):
    return EditableDocument.open(fx_install.page("FxGenies"))


@pytest.mark.parametrize(
    "op, value, actual",
    [
        ("contains", "UM", "pump"),
        ("equals", "Pump", "pump"),
        ("not_equal", "A", "AB"),
        ("not_contains", "oil", "water"),
        ("starts", "PU", "Pump 1"),
        ("ends", "MP", "pump"),
        ("regex", r"^p.mp \d$", "Pump 2"),
        ("empty", "", ""),
        ("filled", "", "0"),
        ("exists", "", ""),
        ("missing", "", None),
    ],
)
def test_condition(op, value, actual):
    c = Condition("Label", op, value)
    assert not c.problem() and c.matches(actual)
    assert c.matches(None) == (op == "missing")
    assert not Condition("Label", "missing").matches("")


def test_same_genie_only_and_nested_members(doc, monkeypatch):
    roots = [
        doc.place_library_element("fxnest", "n4", "ctm", (x, 400), params={"Name": "P101", "Extra": area})
        for x, area in [(800, "Water"), (900, "Oil")]
    ]
    assert None not in roots
    doc.create_object("text", (30, 80, 160, 100), None, text="P101")
    options = FR.FindOptions("P101", conditions=(Condition("extra", "contains", "WAT"),))
    calls = []
    check = FR._condition_match

    def counted(params, *args):
        calls.append(id(params))
        return check(params, *args)

    monkeypatch.setattr(FR, "_condition_match", counted)
    hits = FR.find_hits(doc, options)
    assert len(calls) == len(set(calls))
    assert hits and {h.genie for h in hits} == {roots[0]}
    assert {h.matched_inputs for h in hits} == {"extra = Water"}
    assert any(h.params == ("Name",) and len(doc.page.ancestors(h.index)) >= 2 for h in hits)
    before = len(doc._undo)
    rep = FR.replace_all([doc], options, "P201")
    assert rep.parameters == 1 and not rep.problems
    assert len(doc._undo) == before + 1
    assert [doc.genie_all_params(i)["Name"] for i in roots] == ["P201", "P101"]
    doc.undo()
    assert doc.genie_all_params(roots[0])["Name"] == "P101"
    doc.redo()
    doc.save()
    again = EditableDocument.open(doc.path)
    assert [again.genie_all_params(i)["Name"] for i in roots] == ["P201", "P101"]


def test_all_any_missing_and_bad_condition(doc):
    conditions = (Condition("Label", "ends", "1"), Condition("Tag", "ends", "2"))
    args = dict(scopes={FR.SCOPE_PARAM}, fields="^Tag$", conditions=conditions)
    assert not doc.find_text("FX_PUMP", **args)
    hits = doc.find_text("FX_PUMP", match_any=True, **args)
    assert [(h.value, h.matched_inputs) for h in hits] == [
        ("FX_PUMP1", "Label = Pump 1"),
        ("FX_PUMP2", "Tag = FX_PUMP2"),
    ]
    assert not doc.find_text("FX_PUMP", conditions=(Condition("unknown", "not_equal", "x"),))
    assert doc.find_text("FX_PUMP", conditions=(Condition("unknown", "missing"),))
    assert not doc.find_text("FX", scopes={FR.SCOPE_PAGE}, conditions=(Condition("Label", "missing"),))
    for c in (
        Condition("", "exists"),
        Condition("Tag", "regex", "("),
        Condition("Tag"),
        Condition("Tag", "bad"),
    ):
        opts = FR.FindOptions("FX", conditions=(conditions[0], c), match_any=True)
        assert opts.filter_problem()
        assert not FR.find_hits(doc, opts)
        assert not FR.replace_all([doc], opts, "X").replaced


def test_changed_condition_and_locks_are_checked_before_replace(doc):
    opts = FR.FindOptions(
        "FX_PUMP", fields=FR.NameFilter("^Tag$"), conditions=(Condition("Label", "equals", "Pump 1"),)
    )
    hits = FR.find_hits(doc, opts)
    assert len(hits) == 1
    root = hits[0].index
    assert doc.set_genie_binding(root, "Label", "Changed")
    assert not FR.replace_hits(doc, hits, opts, "FX_MOTOR").replaced
    assert doc.genie_all_params(root)["Tag"] == "FX_PUMP1"
    doc.undo()
    assert doc.set_locked([root], True) == 1
    assert FR.find_hits(doc, opts)[0].reason == FR.LOCK_REASON
    assert not FR.replace_all([doc], opts, "FX_MOTOR").replaced


def test_closed_page_preview_and_replace(doc, tmp_path):
    opts = FR.FindOptions(
        "FX_PUMP", conditions=(Condition("Label", "regex", "^pump 2$"),), fields=FR.NameFilter("^Tag$")
    )
    req = {
        "projects": [os.path.dirname(doc.path)],
        "pages": [doc.path],
        "options": FW.options_to_json(opts),
        "replacement": "FX_MOTOR",
        "backup": str(tmp_path / "backup"),
    }
    assert FW.options_from_json(req["options"]) == opts
    rows = FW.find(req)["rows"]
    assert [(r["value"], r["matched_inputs"]) for r in rows] == [("FX_PUMP2", "Label = Pump 2")]
    kept = FI.KeptSearch(opts)
    assert kept.rows(doc.path) == rows
    assert "Label" in kept.input_names(doc.path)
    out = FW.replace(req)
    assert out["parameters"] == 1 and not out["problems"]
    again = EditableDocument.open(doc.path)
    assert not FR.find_hits(again, opts)
    assert again.find_text("FX_MOTOR2") and again.find_text("FX_PUMP1") and again.find_text("FX_PUMP3")


def test_conditions_in_the_dialog(doc):
    app()
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog, MATCHED_INPUTS

    dlg = FindReplaceDialog(doc, replace_mode=True)
    try:
        dlg._ed_find.setText("FX_PUMP")
        dlg._ed_repl.setText("FX_MOTOR")
        filters = dlg._filter_list
        filters.add("fields", "^Tag$", regex=True)
        row = filters.add_condition()
        assert row.field.findText("Label") >= 0 and not dlg._b_repall.isEnabled()
        row.field.setEditText("Label")
        row.edit.setText("Pump 1")
        assert len(dlg.find_all()) == 1
        assert not dlg._list.isColumnHidden(MATCHED_INPUTS)
        item = dlg._list.topLevelItem(0)
        assert item.text(MATCHED_INPUTS) == "Label = Pump 1"
        assert dlg.becomes(dlg.hits()[0]) == "FX_MOTOR1"
        other = filters.add_condition("Tag", "regex", "(")
        assert not dlg._b_repall.isEnabled()
        other.edit.setText("2$")
        filters.combine.setCurrentIndex(1)
        assert len(dlg.find_all()) == 2
        saved = dlg.options()
    finally:
        dlg.reject()
    dlg = FindReplaceDialog(doc, replace_mode=True)
    try:
        assert dlg.options() == saved
        assert len(dlg.find_all()) == 2
        dlg.replace_all()
        assert doc.find_text("FX_MOTOR1") and doc.find_text("FX_MOTOR2") and doc.find_text("FX_PUMP3")
        dlg._filter_list.clear()
        dlg.find_all()
        assert dlg._list.isColumnHidden(MATCHED_INPUTS)
    finally:
        dlg.reject()


def test_blank_search_lists_matching_genies_without_editing(doc):
    app()
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog

    dlg = FindReplaceDialog(doc, replace_mode=True)
    try:
        dlg._ed_find.clear()
        dlg._filter_list.add_condition("Label", "equals", "Pump 1")
        assert dlg._b_all.isEnabled() and dlg._b_next.isEnabled()
        assert not dlg._b_rep.isEnabled() and not dlg._b_repall.isEnabled()
        rows = dlg.find_all()
        assert len(rows) == 1 and rows[0].value == "Label = Pump 1" and not rows[0].replaceable
        assert not FR.replace_all([doc], dlg.options(), "X").replaced
        assert FW.search_page(doc.path, dlg.options())[0]["value"] == rows[0].value
        assert not doc.dirty
    finally:
        dlg.reject()


def test_project_input_suggestions_and_closed_preview(fx_install, monkeypatch):
    import shutil
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog, MATCHED_INPUTS

    app()
    folder = fx_install.new_project("FxInputsFind", tables=False)
    page = os.path.join(folder, "FxGenies.ctg")
    shutil.copyfile(fx_install.page("FxGenies"), page)
    dlg = FindReplaceDialog(None, replace_mode=True)
    try:
        monkeypatch.setattr(dlg, "project_folders", lambda: [folder])
        dlg._rb_project.setChecked(True)
        dlg._ed_find.setText("FX_PUMP")
        dlg._filter_list.add("fields", "^Tag$", regex=True)
        row = dlg._filter_list.add_condition("Label", "equals", "Pump 2")
        assert dlg._input_job is not None
        dlg._input_job.finish_now()
        assert row.field.findText("Label") >= 0 and row.field.currentText() == "Label"
        assert row.field.findText("Tag") >= 0
        FW.search_page(page, dlg.options())
        hits = dlg.find_all()
        assert len(hits) == 1 and hits[0].doc is None
        assert dlg._list.topLevelItem(0).text(MATCHED_INPUTS) == "Label = Pump 2"
        assert hits[0].value == "FX_PUMP2"
    finally:
        dlg.reject()


def test_condition_uses_values_before_recomposition(doc):
    opts = FR.FindOptions(
        "1", scopes=frozenset({FR.SCOPE_PARAM}), conditions=(Condition("Label", "equals", "Pump 1"),)
    )
    root = FR.find_hits(doc, opts)[0].index
    assert FR.replace_all([doc], opts, "9").parameters == 2
    params = doc.genie_all_params(root)
    assert params["Label"] == "Pump 9" and params["Tag"] == "FX_PUMP9"
    assert not FR.find_hits(doc, opts)


def test_added_condition_is_visible_on_a_short_dialog(doc):
    from PySide6 import QtCore, QtWidgets
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog

    app()
    dlg = FindReplaceDialog(doc, replace_mode=True)
    try:
        dlg._opt_toggle.setChecked(True)
        dlg.show()
        filters = dlg._filter_list
        for _ in range(5):
            filters.add_condition_button.click()
            QtWidgets.QApplication.processEvents()
        assert not filters.combine.isHidden()
        row = filters.conditions[-1]
        vp = dlg._opt_scroll.viewport()
        assert vp.rect().contains(QtCore.QRect(row.mapTo(vp, QtCore.QPoint()), row.size()))
        for row in filters.conditions[1:]:
            row.remove.click()
        assert filters.combine.isHidden()
        dlg.resize(920, 1000)
        QtWidgets.QApplication.processEvents()
        assert dlg._opt_scroll.verticalScrollBar().maximum() == 0
    finally:
        dlg.reject()


def test_a_new_empty_condition_is_a_prompt_and_a_bad_one_an_error(doc):
    app()
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog

    dlg = FindReplaceDialog(doc, replace_mode=True)
    try:
        dlg._ed_find.setText("FX_PUMP")
        row = dlg._filter_list.add_condition()
        dlg._options_changed()
        status = dlg._status
        assert status.text() == "Choose a Genie input to search."
        assert status.property("noteRole") != "danger"
        row.field.setEditText("Tag")
        row.operator.setCurrentIndex(row.operator.findData("regex"))
        row.edit.setText("(")
        dlg._options_changed()
        assert "Correct it to search" in status.text() and status.property("noteRole") == "danger"
    finally:
        dlg.reject()
