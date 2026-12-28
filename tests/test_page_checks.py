"""Project > Check Page and its findings in the Findings panel."""

import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtWidgets  # noqa: E402


@pytest.fixture
def doc(fx_page, tmp_path):
    from ctgedit.editing import EditableDocument

    dst = tmp_path / "FxAnim.ctg"
    shutil.copyfile(fx_page("FxAnim"), dst)
    return EditableDocument.open(str(dst))


def test_expression_fields_lists_the_page_expressions(doc):
    from ctgedit.features.page_checks import expression_fields

    fields = expression_fields(doc)
    assert fields and all(f.kind in ("expression", "range", "display", "command") for f in fields)
    assert any(f.kind == "expression" for f in fields)
    assert all(f.text.strip() for f in fields)


def test_the_value_a_text_shows_is_a_field_of_its_own_kind(doc):
    """It may be a timestamp or a quality, which no other expression may; a movement may end in
    its range."""
    from ctgedit.features.page_checks import expression_fields

    i = doc.create_object("text", rect=(10, 10, 90, 30), text="0")
    for key, text in (("TXT_STR", "Level.VT"), ("VISIBLE", "Level"), ("MVX", "Level^(0,100)")):
        assert doc.ensure_property(i, key, text)
    assert {(f.key, f.kind) for f in expression_fields(doc) if f.index == i} == {
        ("TXT_STR", "display"),
        ("VISIBLE", "expression"),
        ("MVX", "range"),
    }


def test_an_alarm_indicators_equipment_is_no_expression(doc):
    from ctgedit.features.page_checks import expression_fields

    a = doc.create_object("rectangle", (10, 10, 40, 40), colour=1)
    b = doc.create_object("rectangle", (50, 10, 80, 40), colour=1)
    g = doc.group_objects([a, b])
    assert doc.set_alarm_indicator(g, {"has": True, "expr": "Plant.Mixer"})
    assert not any(f.text == "Plant.Mixer" for f in expression_fields(doc))


def test_expression_fields_lists_the_commands_of_objects(doc):
    """Touch and keyboard commands are records of their own, of no object kind."""
    from ctgedit.features.page_checks import expression_fields

    b = doc.create_object("button", rect=(50, 50, 120, 80), text="Go")
    doc.set_input_commands(
        b, touch={"CMD": "Up()", "DOWN_CMD": "Down()"}, keys=[{"KEY_SEQ": "F2", "CMD": "Key()"}]
    )
    fields = expression_fields(doc)
    assert {"Up()", "Down()", "Key()"} <= {f.text for f in fields if f.kind == "command"}


def test_check_document_finds_the_planted_problems(doc):
    from ctgedit.features import page_checks as PC
    from ctgedit.model.document import ObjectKind

    # a button without a command
    b = doc.create_object("button", rect=(50, 50, 120, 80), text="Go")
    assert doc.page.objects[b].kind is ObjectKind.BUTTON
    # an object off the page
    r = doc.create_object("rectangle", rect=(3000, 3000, 3040, 3040), colour=0x336699)
    rep = PC.check_document(doc, measure=lambda *a: None)
    codes = {(f.code, f.index) for f in rep.findings}
    assert ("no_command", b) in codes
    assert ("off_page", r) in codes
    assert rep.expressions == len(PC.expression_fields(doc))
    assert "warning" in rep.summary()
    # the findings are ordered errors, warnings, notes
    levels = [f.level for f in rep.findings]
    order = {"error": 0, "warning": 1, "info": 2}
    assert levels == sorted(levels, key=order.get)


def test_check_document_measures_button_captions_and_duplicate_keys(doc):
    from ctgedit.features import page_checks as PC

    b = doc.create_object("button", rect=(50, 50, 90, 80), text="A long caption")
    doc.set_input_commands(
        b,
        touch={"CMD": 'PageDisplay("FxShapes")'},
        keys=[{"KEY_SEQ": "F2", "CMD": "x = 1"}, {"KEY_SEQ": "f2", "CMD": "x = 2"}],
    )

    def measure(lines, face, points, attribs):
        return ([120 * len(lines)], 14, 11)

    rep = PC.check_document(doc, measure=measure)
    codes = {(f.code, f.index) for f in rep.findings}
    assert ("caption_wide", b) in codes
    wide = next(f for f in rep.findings if (f.code, f.index) == ("caption_wide", b))
    assert wide.message == "The caption needs 120 px, the button has room for 34."
    assert ("dup_key", b) in codes
    assert ("no_command", b) not in codes
    # a missing library element is an error
    doc.page.objects[b].raw["_missing_element"] = "nolib.nosym"
    rep = PC.check_document(doc, measure=lambda *a: None)
    assert any(
        f.code == "missing_element" and f.level == "error" and f.index == b and "nolib.nosym" in f.message
        for f in rep.findings
    )


def test_engine_findings_turn_compile_errors_into_rows():
    from ctgedit.features import page_checks as PC

    class _Doc:
        class page:
            objects = []

    f = PC.ExpressionField(3, "VISIBLE", "expression", "1 +", "Hidden when (VISIBLE)")
    out = PC.engine_findings(
        _Doc(),
        f,
        {
            "ok": False,
            "errors": [{"code": 1, "name": "E1", "message": "Syntax error", "column": 3}],
            "warnings": [],
        },
    )
    assert len(out) == 1 and out[0].level == "error" and out[0].index == 3
    assert "column 3" in out[0].message and "Syntax error" in out[0].message
    assert PC.engine_findings(_Doc(), f, {"error": "no engine"}) == []
    assert PC.engine_findings(_Doc(), f, {"ok": True, "errors": [], "warnings": []}) == []
    # the engine's warnings: a tag the project does not define, a page it does not have
    tag, page = PC.engine_findings(
        _Doc(),
        f,
        {
            "ok": True,
            "errors": [],
            "warnings": [
                {
                    "kind": "tag",
                    "message": "the project does not define the tag NOPE_1 (the runtime raises error 424 for it)",
                    "column": 1,
                },
                {
                    "kind": "page",
                    "message": "the project has no page Gone (the runtime cannot display it)",
                    "column": 9,
                },
            ],
        },
    )
    assert (tag.code, tag.level, tag.index, tag.field) == ("tag", "warning", 3, "VISIBLE")
    assert tag.message == "The project does not define the tag NOPE_1."
    assert page.code == "page" and page.message == ("The project has no page Gone.")


def _missing(kind, name, **more):
    what = "does not define the tag" if kind == "tag" else "has no page"
    return dict(kind=kind, name=name, message="the project %s %s" % (what, name), column=1, **more)


def test_an_object_that_is_never_shown_lacks_no_tag(doc):
    """An always true Hidden when hides the object, what is in it and its commands."""
    from ctgedit.features import page_checks as PC

    a = doc.create_object("rectangle", rect=(50, 50, 80, 80), colour=1)
    b = doc.create_object("rectangle", rect=(50, 90, 80, 120), colour=1)
    group = doc.group_objects([a, b])
    inside = next(i for i, o in enumerate(doc.page.objects) if o.parent == group)

    def answers(hidden):
        engine = PC.EngineCheck(doc)
        when = PC.ExpressionField(group, "VISIBLE", "expression", 'IFDEF("Gone", 0, 1)', "Hidden when")
        assert engine.add(when, {"alwaysTrue": hidden, "warnings": []}) == []
        f = PC.ExpressionField(inside, "FIL", "expression", "Gone", "Level")
        got = engine.add(f, {"warnings": [_missing("tag", "Gone"), _missing("page", "Pop")]})
        return [(x.code, x.level, x.message) for x in got]

    assert [x[:2] for x in answers(False)] == [("tag", "warning"), ("page", "warning")]
    assert answers(True) == [("page", "info", "The project has no page Pop. The object is never shown.")]
    # Hidden when is asked first, wherever its object is on the page
    doc.set_property(inside, "VISIBLE", "1")
    fields = PC.check_document(doc, measure=lambda *a: None).fields
    first = [f.key == "VISIBLE" for f in fields]
    assert True in first and first == sorted(first, reverse=True)


def test_a_tag_looked_up_with_errors_off_is_information(doc):
    from ctgedit.features import page_checks as PC

    f = PC.ExpressionField(0, "FIL", "expression", 'Quiet("Gone")', "Level")
    (x,) = PC.engine_findings(doc, f, {"warnings": [_missing("tag", "Gone", handled=True)]})
    assert (x.level, x.code) == ("info", "tag")


@pytest.fixture
def win(fx_page, tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from ctgedit.ui.main_window import MainWindow

    dst = tmp_path / "FxAnim.ctg"
    shutil.copyfile(fx_page("FxAnim"), dst)
    w = MainWindow()
    w.open_document(str(dst))
    w.show()
    yield w
    w.hide()
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


def test_check_page_fills_the_panel_and_goes_to_the_object(win, monkeypatch):
    from ctgedit.ui import expression_check as EC

    monkeypatch.setattr(EC, "checker_for_document", lambda d: None)  # no engine here
    doc = win.doc
    b = doc.create_object("button", rect=(50, 50, 120, 80), text="Go")
    win._refresh()
    assert win.act_check_page.isEnabled()
    rep = win._check_page(show=True)
    # (the counts first: a long page name is what gets cut)
    assert win.statusBar().currentMessage().startswith(rep.summary() + " in ")
    assert rep is not None and rep is doc.ui.page_report
    assert not win.dock_findings.isHidden()
    panel = win.findings
    assert panel.source().name == "page" and panel.tree.topLevelItemCount() == len(rep.findings)
    assert "not compiled" in panel.summary.text()
    rows = [panel.row(k).data for k in range(panel.tree.topLevelItemCount())]
    k = next(k for k, f in enumerate(rows) if f.code == "no_command" and f.index == b)
    panel.tree.setCurrentItem(panel.tree.topLevelItem(k))
    assert panel.go_to() and win._sel == [b]
    doc.ui.page_report = None
    win._follow_findings()
    assert "not been checked" in panel.empty.state.label.text()


def test_a_finding_goes_to_its_object_after_an_edit_above_it(win, monkeypatch):
    """A row keeps its object's record: an unsaved delete above the object moves it in the
    list, and the row still selects it (not the one now at its old place); with the object
    gone the row says so."""
    from ctgedit.ui import expression_check as EC

    monkeypatch.setattr(EC, "checker_for_document", lambda d: None)
    doc = win.doc
    first = doc.create_object("button", rect=(10, 10, 60, 40), text="A")
    b = doc.create_object("button", rect=(200, 50, 270, 80), text="Go")
    win._refresh()
    rep = win._check_page(show=False)
    f = next(f for f in rep.findings if f.code == "no_command" and f.index == b)
    doc.delete_objects([first])
    win._refresh()
    win._goto_page_finding(f)
    assert len(win._sel) == 1 and win._sel[0] != b
    assert doc.parsed.page.objects[win._sel[0]] is f.record
    i = win._sel[0]
    doc.delete_objects([i])
    win._refresh()
    win.statusBar().clearMessage()
    win._goto_page_finding(f)
    assert "no longer on the page" in win.statusBar().currentMessage()
