"""One line for each fault of a genie's definition, with its places under it (features/
finding_groups and the Findings panel)."""

import os
import re

import pytest
from PySide6 import QtWidgets
from qtkit import app as _app

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _engine(text, missing):
    """The engine's answer on ``text`` in a project without the tags ``missing``."""
    said = "the project does not define the tag %s (the runtime raises error 424 for it)"
    names = [m for m in missing if re.search(r"(?<!\w)%s(?!\w)" % re.escape(m), text)]
    return {"warnings": [{"kind": "tag", "name": m, "message": said % m, "column": 1} for m in names]}


def _checked(doc, missing=()):
    """Check Page's report of ``doc``, the engine's word included."""
    from ctgedit.features import page_checks as PC

    rep = PC.check_document(doc, measure=lambda *a: None)
    engine = PC.EngineCheck(doc)
    for f in rep.fields:
        rep.findings += engine.add(f, _engine(f.text, missing))
    return rep


def _answer(*pages):
    """Check Project's answer of [(document, its report)]."""
    from ctgedit.workers.check_worker import page_rows

    rows = [r for doc, rep in pages for r in page_rows(doc, rep.findings)]
    return {"rows": rows, "checked": len(pages), "placed": {doc.path: rep.placed for doc, rep in pages}}


def _page(fx, name="FxShapes"):
    from ctgedit.editing import EditableDocument

    return EditableDocument.open(fx.page(name))


def _pumps(doc, *tags):
    return [
        doc.place_library_element("fxgenie", "fx_pump", "ctm", (40 + 110 * k, 40), params={"Tag": t})
        for k, t in enumerate(tags)
    ]


def _faults(findings, code="tag"):
    return {(f.genie, f.fault, f.given, f.input) for f in findings if f.code == code}


def test_a_finding_in_a_genie_knows_its_definition(fx_install):
    from ctgedit.editing import ElementDocument

    d = ElementDocument.new_element(fx_install.file("FxLib", "fxgenie.ctm"), "fx_bad", "genie")
    r = d.create_object("rectangle", (0, 0, 60, 40), colour=1)
    d.ensure_property(r, "COL_A", "%Tag%_ON AND Lost")
    d.save()
    doc = _page(fx_install)
    own = doc.create_object("rectangle", (5, 5, 20, 20), colour=1)
    doc.ensure_property(own, "COL_A", "Lost")
    doc.place_library_element("fxgenie", "fx_bad", "ctm", (40, 40), params={"Tag": "P1"})
    (g,) = _pumps(doc, "P2")
    found = _checked(doc, ("Lost", "P1_ON", "P2")).findings
    assert _faults(found) == {
        ("", "", False, ""),  # the page's own
        ("fxgenie.fx_bad", "Lost", False, ""),  # the definition names it
        ("fxgenie.fx_bad", "%Tag%_ON", True, "Tag"),  # made of a value the page gives
        ("fxgenie.fx_pump", "%Tag%", True, "Tag"),
    }
    # the touch command's too
    assert {f.field for f in found if f.genie == "fxgenie.fx_pump" and f.code == "tag"} >= {"COL_A", "CMD"}
    assert all(f.root == g for f in found if f.genie == "fxgenie.fx_pump")


def test_a_name_left_without_its_item_is_the_empty_inputs(fx_install):
    from ctgedit.editing import ElementDocument
    from ctgedit.features import page_checks as PC
    from ctgedit.sim.checks import check_field

    class Session:
        def request(self, name, args, timeout=0):
            return {"ok": True, "errors": [], "warnings": []}

    d = ElementDocument.new_element(fx_install.file("FxLib", "fxgenie.ctm"), "fx_item", "genie")
    r = d.create_object("rectangle", (0, 0, 60, 40), colour=1)
    d.ensure_property(r, "VISIBLE", "NOT( ?Equip?.%Item%)")
    d.save()
    doc = _page(fx_install)
    for k, item in enumerate(("Run", "")):
        doc.place_library_element("fxgenie", "fx_item", "ctm", (40 + 90 * k, 40), params={"Item": item})
    rep, engine = PC.check_document(doc, measure=lambda *a: None), PC.EngineCheck(doc)
    found = [x for f in rep.fields for x in engine.add(f, check_field(Session(), f.text, f.kind))]
    assert _faults(found, "extra_dot") == {("fxgenie.fx_item", "?Equip?.%Item%", True, "Item")}


def test_a_value_given_inside_a_genie_is_that_genies(fx_install):
    """n2 nests n1, which gives n0 its label. A nested genie has no name on the page: its
    findings are those of the genie it is in."""
    from ctgedit.features import finding_groups as FG
    from ctgedit.features import page_checks as PC

    doc = _page(fx_install)
    doc.place_library_element("fxnest", "n2", "ctm", (40, 40), params={"Name": "Mix"})
    i = next(i for i, o in enumerate(doc.page.objects) if o.style and o.style.text == "Mix L1")

    def located(subject):
        f = PC.Finding("warning", "", i, "TXT_OFF", "tag", subject=subject)
        FG.locate(doc, [f])
        return f.genie, f.given, f.input

    assert located("L1") == ("fxnest.n2", False, "")
    assert located("Mix") == ("fxnest.n2", True, "Name")


@pytest.fixture
def panel(fx_install):
    _app()
    from findings_kit import project_panel

    p, src = project_panel(os.path.dirname(fx_install.page("FxShapes")))
    yield p, src
    p.hide()


def test_a_fault_of_most_places_is_one_line(fx_install, panel):
    doc = _page(fx_install)
    _pumps(doc, "P1", "P2", "P3", "P4", "P5")
    p, src = panel
    src.take(_answer((doc, _checked(doc, ("P1", "P2", "P3", "P4")))))
    lines = [r for r in p.lines() if r.code == "tag"]
    assert [(r.object, r.place) for r in lines] == [("Genie fxgenie.fx_pump", "the genie: Edit Definition")]
    assert {r.place for r in lines[0].rows} == {"the genie's input Tag"}
    n = len(lines[0].rows)
    assert lines[0].message == (
        "The project does not define the tag %%Tag%%. %d findings at 4 of 5 places." % n
    )
    assert n == len([r for r in p.shown_rows() if r.code == "tag"]) > 4
    # its places are under it, made when it is opened
    k = p.lines().index(lines[0])
    it = p.tree.topLevelItem(k)
    assert it.childCount() == 0
    it.setExpanded(True)
    assert it.childCount() == n and "P1" in it.child(0).text(4)


def test_a_fault_of_one_place_is_the_pages(fx_install, panel):
    doc = _page(fx_install)
    _pumps(doc, "P1", "P2", "P3", "P4", "P5")
    p, src = panel
    src.take(_answer((doc, _checked(doc, ("P2",)))))
    (line,) = [r for r in p.lines() if r.code == "tag"]
    assert line.object.startswith("Genie AN ") and line.object.endswith("fxgenie.fx_pump")
    assert line.message == "The project does not define the tag P2."
    assert line.page == "FxShapes" and len(line.rows) > 1


def test_the_places_of_every_page_count(fx_install, panel):
    a, b = _page(fx_install), _page(fx_install, "FxAnim")
    _pumps(a, "P1", "P2")
    _pumps(b, "P3", "P4", "P5", "P6", "P7", "P8", "P9")
    p, src = panel
    pages = [(a, _checked(a, ("P1", "P2"))), (b, _checked(b, ()))]
    src.take(_answer(pages[0]))
    assert [r.object for r in p.lines() if r.code == "tag"] == ["Genie fxgenie.fx_pump"]
    src.take(_answer(*pages))  # (2 of 9: the two places' own)
    assert all(r.object.startswith("Genie AN ") for r in p.lines() if r.code == "tag")


def test_the_pages_own_come_first_in_each_level(fx_install, panel):
    doc = _page(fx_install)
    _pumps(doc, "P1", "P2")
    own = doc.create_object("rectangle", (5, 5, 20, 20), colour=1)
    doc.ensure_property(own, "COL_A", "Lost")
    p, src = panel
    src.take(_answer((doc, _checked(doc, ("P1", "P2", "Lost")))))
    warnings = [bool(r.fault_key) for r in p.lines() if r.level == "warning"]
    assert warnings == sorted(warnings) and True in warnings and False in warnings


def test_go_to_and_next_finding_with_faults(fx_install, panel, monkeypatch):
    doc = _page(fx_install)
    _pumps(doc, "P1", "P2", "P3")
    p, src = panel
    went, edited = [], []
    monkeypatch.setattr(src, "go_to", lambda r: went.append(r.message))
    monkeypatch.setattr(src, "edit_definition", lambda r: edited.append(r.genie))
    from findings_kit import set_search

    src.take(_answer((doc, _checked(doc, ("P1", "P2", "P3")))))
    set_search(p, "%Tag%")  # (the fault is found by the text of its line)
    (line,) = p.lines()
    assert p.step(1) == (1, 1) and "P1" in went[-1]
    p.edit_act.trigger()
    assert edited == ["fxgenie.fx_pump"]
    # opened, each finding of it is a step
    p.tree.topLevelItem(0).setExpanded(True)
    n = len(line.rows)
    assert [p.step(1) for _k in range(n)] == [(k + 1, n) for k in range(n)]
    assert p.current() is not None and p.current().key == p.lines()[0].rows[-1].key
    assert p.step(-1) == (n - 1, n)
    # a search that only some of its places match keeps those
    set_search(p, "tag P2 ")
    assert {r.subject for r in p.shown_rows()} == {"P2"}


def test_what_is_open_stays_open_and_only_what_changed_is_listed_again(fx_install, panel, monkeypatch):
    doc = _page(fx_install)
    _pumps(doc, "P1", "P2", "P3")
    own = [doc.create_object("rectangle", (5 + 20 * k, 5, 20 + 20 * k, 20), colour=1) for k in range(3)]
    for k, i in enumerate(own):
        doc.ensure_property(i, "COL_A", "Lost%d" % k)
    p, src = panel
    tags = ("P1", "P2", "P3", "Lost0", "Lost1", "Lost2")
    src.take(_answer((doc, _checked(doc, tags))))
    k = next(k for k, r in enumerate(p.lines()) if r.rows and r.code == "tag")
    p.tree.topLevelItem(k).setExpanded(True)
    made = []
    item = type(p)._item
    monkeypatch.setattr(type(p), "_item", staticmethod(lambda r: made.append(r.message) or item(r)))
    texts = lambda: [p.tree.topLevelItem(k).text(4) for k in range(p.tree.topLevelItemCount())]  # noqa: E731
    from ctgedit.workers.check_worker import page_rows

    def saved(*missing):
        rep = _checked(doc, missing)
        src.page_checked(doc.path, page_rows(doc, rep.findings), True, rep.placed)

    # nothing changed: the list is not worked out again, before the engine's word nor after it
    said = []
    src.changed.connect(lambda: said.append(1))
    saved(*tags)
    rep = _checked(doc)
    src.page_checked(doc.path, page_rows(doc, rep.findings), False, rep.placed)
    assert made == [] and said == []
    before = texts()
    saved(*[t for t in tags if t != "Lost1"])
    assert made == [] and texts() == [t for t in before if "Lost1" not in t]
    line = p.tree.topLevelItem(next(k for k, r in enumerate(p.lines()) if r.rows and r.code == "tag"))
    assert line.isExpanded()
    saved("P1", "P2", "Lost0", "Lost2")  # (the open fault has fewer places: it alone is made again)
    assert made and all("Lost" not in m for m in made)
    line = p.tree.topLevelItem(next(k for k, r in enumerate(p.lines()) if r.rows and r.code == "tag"))
    assert line.isExpanded() and line.childCount() == len(
        [r for r in p.shown_rows() if r.genie and r.code == "tag"]
    )


def test_a_panel_that_is_not_shown_is_filled_when_it_is(fx_install, panel, monkeypatch):
    doc = _page(fx_install)
    _pumps(doc, "P1", "P2")
    p, src = panel
    p.hide()
    filled = []
    lines = p.lines
    monkeypatch.setattr(p, "lines", lambda: filled.append(1) or lines())
    src.take(_answer((doc, _checked(doc, ("P1", "P2")))))
    src.take(_answer((doc, _checked(doc, ("P1", "P2")))))
    assert not filled and p.tree.topLevelItemCount() == 0
    assert p.step(1) is not None or p.current() is not None  # (Next Finding works all the same)
    assert filled == [1]
    src.take(_answer((doc, _checked(doc, ("P1",)))))
    p.show()
    QtWidgets.QApplication.processEvents()
    assert filled == [1, 1] and p.tree.topLevelItemCount() > 0


def test_the_window_goes_to_where_it_is_set(fx_install, monkeypatch):
    """A finding a place's values cause: the genie and its inputs; the definition's: the library."""
    from ctgedit.ui import expression_check as EC
    from ctgedit.ui.main_window import MainWindow

    _app()
    monkeypatch.setattr(EC, "checker_for_document", lambda d: None)
    win = MainWindow()
    try:
        win.open_document(fx_install.page("FxShapes"))
        win.show()
        doc = win.doc
        g, _h = _pumps(doc, "P1", "P2")
        win._refresh()
        doc.ui.page_report = _checked(doc, ("P1", "P2"))
        win._show_findings("page")
        p = win.findings
        (line,) = [r for r in p.lines() if r.code == "tag"]
        assert line.fault_key[0] == "genie" and line.message.endswith("findings at all 2 places.")
        p.tree.setCurrentItem(p.tree.topLevelItem(p.lines().index(line)))
        assert p.detail.text().endswith("Set it in the genie: Edit Definition.")
        opened = []
        monkeypatch.setattr(win, "_edit_genie", lambda root, _obj: opened.append(root))
        p.go_to()
        p.props_act.trigger()
        assert (win._sel, opened) == ([g], [g])
        p.edit_act.trigger()
        assert (win.doc.element_name or "").lower() == "fx_pump"
    finally:
        win.hide()
        if win in MainWindow.instances:
            MainWindow.instances.remove(win)
