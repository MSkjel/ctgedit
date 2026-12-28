"""The filter of Check Page and Check Project: the kinds of finding and the levels it hides
(features/check_kinds, ui/panels/check_filter), kept in one setting."""

import ast
import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtWidgets  # noqa: E402

from ctgedit.features import check_kinds as CK  # noqa: E402


@pytest.fixture
def doc(fx_page, tmp_path):
    from ctgedit.editing import EditableDocument

    dst = tmp_path / "FxAnim.ctg"
    shutil.copyfile(fx_page("FxAnim"), dst)
    return EditableDocument.open(str(dst))


def _app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_every_code_a_check_gives_has_a_kind():
    import ctgedit.features.page_checks as PC

    tree = ast.parse(open(PC.__file__, encoding="utf-8").read())
    codes = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "Finding" and len(n.args) >= 5:
            if isinstance(n.args[4], ast.Constant):
                codes.add(n.args[4].value)
    known = {k.code for k in CK.KINDS}
    assert codes and codes <= known, codes - known
    assert CK.ENGINE_CODES <= known


def test_a_kind_turned_off_is_not_looked_for(doc):
    from ctgedit.features import page_checks as PC

    b = doc.create_object("button", rect=(50, 50, 120, 80), text="Go")
    r = doc.create_object("rectangle", rect=(3000, 3000, 3040, 3040), colour=0x336699)
    codes = {
        (f.code, f.index) for f in PC.check_document(doc, measure=lambda *a: None, off={"off_page"}).findings
    }
    assert ("no_command", b) in codes and ("off_page", r) not in codes
    rep = PC.check_document(doc, measure=lambda *a: None, off={"level:warning"})
    assert not any(f.level == "warning" for f in rep.findings)
    assert any(f.code == "off_page" for f in rep.findings)  # (a note)
    # every engine kind off: no fields for the engine
    assert PC.check_document(doc, measure=lambda *a: None, off=CK.ENGINE_CODES).fields == []


def test_the_menu_keeps_the_choice_and_every_window_follows_it():
    from ctgedit.features import page_checks as PC
    from ctgedit.ui.panels import check_filter as F
    from ctgedit.ui.panels.findings import FindingsPanel
    from ctgedit.ui.panels.findings_sources import PageSource

    _app()
    assert F.checks_off() == frozenset()

    class Host(QtWidgets.QWidget):
        doc = None

    source = PageSource(Host())
    panel = FindingsPanel([source])
    try:
        fs = [
            PC.Finding("warning", "a", index=1, field="CMD", code="no_command", label="Button AN 1"),
            PC.Finding("info", "b", index=2, code="off_page", label="Rectangle AN 2"),
        ]
        rep = PC.Report("P", fs)
        source.report = lambda: rep
        panel.show()
        panel.refresh()
        assert panel.tree.topLevelItemCount() == 2
        panel.filter.menu_.aboutToShow.emit()
        act = next(a for a in panel.filter.menu_.actions() if a.text() == "Objects off the page (1)")
        assert act.isChecked()
        act.setChecked(False)  # (as a click in the menu)
        assert F.checks_off() == {"off_page"}
        assert panel.tree.topLevelItemCount() == 1 and panel.row(0).data is fs[0]
        assert "1 hidden by the filter" in panel.summary.text()
        assert panel.filter.text() == "Filter (1)"
        F.set_checks_off(())
        assert panel.tree.topLevelItemCount() == 2 and panel.filter.text() == "Filter"
    finally:
        panel.deleteLater()


def test_the_menu_counts_the_findings_and_a_name_shows_only_its_kind():
    from findings_kit import project_panel, set_search

    from ctgedit.ui.panels import check_filter as F

    _app()
    kinds = [("tag", "warning")] * 3 + [("page", "warning"), ("off_page", "info")]
    rows = [
        dict(page="p", name="P", project="X", index=k, object="O%d" % k, message="m", level=lv, code=c)
        for k, (c, lv) in enumerate(kinds)
    ]
    panel, src = project_panel()
    try:

        def entries():
            acts = panel.filter.menu_actions()
            return {a.data(): (a.text().rpartition(" (")[2].rstrip(")"), a.isEnabled()) for a in acts}

        assert entries()["tag"] == ("Tags the project doesn't define", True)  # (not checked yet)
        src._checked_off = frozenset({"compile"})
        src.take({"rows": rows, "checked": 2})
        got = entries()
        assert (got["tag"], got["level:warning"]) == (("3", True), ("4", True))
        assert got["extra_dot"] == ("0", False)
        assert got["compile"] == ("Cicode that doesn't compile", True)  # (not looked for)
        panel.filter.menu_.picked.emit(next(a for a in panel.filter.menu_actions() if a.data() == "tag"))
        assert {r.code for r in panel.shown_rows()} == {"tag"}
        assert "3 of 5 findings on 2 pages checked." in src._status.text()
        assert entries()["level:info"] == ("0", False) and entries()["page"] == ("1", True)
        assert "Only tags the project doesn't define." in panel.filter.toolTip()
        src._checked_off = frozenset()
        panel.filter.menu_.picked.emit(next(a for a in panel.filter.menu_actions() if a.data() == "tag"))
        assert F.checks_off() == frozenset() and len(panel.shown_rows()) == 5
        set_search(panel, "O4")
        assert "1 of 5 findings on 2 pages checked." in src._status.text()
        # a level's name leaves the kinds as they are
        F.set_checks_off({"tag"})
        panel.filter.set_only("level:warning")
        assert F.checks_off() == {"tag", "level:error", "level:info"}
        panel.filter.set_only("level:warning")
        assert F.checks_off() == {"tag"}
    finally:
        F.set_checks_off(())
        panel.hide()


def test_the_project_check_skips_what_the_filter_hides(fx_install, monkeypatch):
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    opened = []
    monkeypatch.setattr(C, "open_session", lambda d, **_k: opened.append(d))
    req = {"projects": [fx_install.project("FxMain")], "engine": ""}
    every = CW.check(dict(req, off=sorted(CK.ENGINE_CODES)))
    assert not opened  # (no engine: every engine kind is off)
    codes = {r["code"] for r in every["rows"]}
    assert codes, "the fake install's pages have findings"
    one = sorted(codes)[0]
    ans = CW.check(dict(req, off=sorted(CK.ENGINE_CODES | {one})))
    assert {r["code"] for r in ans["rows"]} == codes - {one}


def test_the_project_findings_are_filtered_its_rows_and_asks_for_a_new_check():
    from findings_kit import project_panel

    from ctgedit.ui.panels import check_filter as F

    _app()
    panel, dlg = project_panel()
    try:
        rows = [
            dict(
                page="p", name="P", project="X", index=1, object="A", message="m", level="warning", code="tag"
            ),
            dict(
                page="p",
                name="P",
                project="X",
                index=2,
                object="B",
                message="n",
                level="info",
                code="off_page",
            ),
        ]
        dlg._checked = "checked"
        dlg._checked_off = frozenset({"page"})
        dlg._rows = rows
        dlg._update()
        assert panel.tree.topLevelItemCount() == 2
        F.set_checks_off({"level:info", "page"})
        assert panel.tree.topLevelItemCount() == 1
        F.set_checks_off(())  # ('page' back on: the last check did not look for it)
        assert "Check again" in dlg._status.text()
    finally:
        F.set_checks_off(())
        panel.deleteLater()
