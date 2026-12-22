"""Project > Check Project (workers/check_worker, ui/panels/findings_project) and Rename Pages'
Replace References."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from findings_kit import pick, project_panel, set_search
from qtkit import app as _app


class _Engine:
    """ctsim/checkExpression as a session answers it: a page named in quotes that is not one
    of ``pages`` is a page the project does not have (kind "page", its name, the line and
    the column in it of the opening quote)."""

    def __init__(self, pages=("FxShapes", "FxGenies"), functions=()):
        self.pages = {p.lower() for p in pages}
        #: ctsim/checkFunctions' warnings
        self.functions = list(functions)
        self.closed = False

    def request(self, name, args, timeout=None):
        import re

        if name == "checkFunctions":
            return {"warnings": self.functions, "errors": []}
        assert name == "checkExpression"
        warnings = []
        text = args["text"]
        for m in re.finditer(r'PageDisplay\("([^"]*)"\)', text):
            if m.group(1).lower() not in self.pages:
                start = text.rfind("\n", 0, m.start(1)) + 1
                warnings.append(
                    {
                        "kind": "page",
                        "name": m.group(1),
                        "message": "the project has no page %s (the runtime cannot display it)" % m.group(1),
                        "line": text.count("\n", 0, m.start(1)) + 1,
                        "column": m.start(1) - start,
                    }
                )
        return {"ok": True, "errors": [], "warnings": warnings}

    def close(self):
        self.closed = True


def _plant(fx_install, page, command):
    """A button on ``page`` whose command is ``command``; its AN."""
    from ctgedit.editing import EditableDocument
    from ctgedit.format import geometry as G

    doc = EditableDocument.open(fx_install.page(page))
    b = doc.create_object("button", rect=(40, 40, 140, 80), text="Go")
    assert doc.set_input_commands(b, touch={"CMD": command})
    doc.save()
    return G.live_an(doc.parsed.page.objects[b])


def test_the_project_check_lists_a_page_the_project_does_not_have(fx_install, monkeypatch):
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    an = _plant(fx_install, "FxGenies", 'PageDisplay("FxOld")')
    engines = []
    monkeypatch.setattr(C, "open_session", lambda d, **_k: engines.append(_Engine()) or engines[-1])
    ans = CW.check({"projects": [fx_install.project("FxMain")], "engine": ""})
    assert ans["checked"] == ans["pages"] and not ans["failed"] and not ans["engine"]
    (row,) = [r for r in ans["rows"] if r["code"] == "page"]
    assert (row["name"], row["an"], row["field"], row["subject"]) == ("FxGenies", an, "CMD", "FxOld")
    assert row["column"] == 'PageDisplay("FxOld")'.index('"') + 1
    assert row["level"] == "warning" and "the project has no page FxOld" in row["message"]
    assert len(engines) == 1 and engines[0].closed  # (one engine per project, closed at the end)


def _menu_command(pdir, command):
    from ctgedit.format.dbf import Dbf

    with Dbf(os.path.join(pdir, "pagemenu.DBF")) as d:
        d.append([d.encode({"PAGE": "Navigation", "LEVEL1": "Plant", "LEVEL2": "Old", "COMMAND": command})])


ENTRY = 'Sleep(0);\r\nPageDisplay("FxOld"); Message("FxOld", "FxOld", 0)'


def test_the_project_check_lists_the_tables_cicode(fx_install, monkeypatch):
    from ctgedit.io.project import Project
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    pdir = fx_install.project("FxMain")
    assert Project(pdir).update_page_record("FxShapes", {"ENTRY_FUNC": ENTRY})
    _menu_command(pdir, 'PageDisplay("FxOld")')
    monkeypatch.setattr(C, "open_session", lambda d, **_k: _Engine())
    ans = CW.check({"projects": [pdir], "engine": ""})
    rows = sorted((r for r in ans["rows"] if r.get("table")), key=lambda r: r["name"])
    assert [(r["name"], r["object"], r["field"], r["subject"], r["line"], r["column"]) for r in rows] == [
        ("FxShapes", "Page Properties", "ENTRY_FUNC", "FxOld", 2, 13),
        ("Menu Navigation", "Plant.Old", "COMMAND", "FxOld", 1, 13),
    ]
    assert rows[0]["message"].startswith("On page entry: the project has no page FxOld")


def test_replace_references_changes_the_tables_at_the_engines_place(fx_install):
    from ctgedit.format.fileio import find_ci
    from ctgedit.io.project import Project
    from ctgedit.workers import check_worker as CW

    pdir = fx_install.project("FxMain")
    assert Project(pdir).update_page_record("FxShapes", {"ENTRY_FUNC": ENTRY})
    (f,) = [f for f in CW.table_fields(pdir, []) if f["field"] == "ENTRY_FUNC" and f["name"] == "FxShapes"]
    edit = dict(f, line=2, column=13, old="FxOld", new="FxNewName")
    assert CW.replace_in_tables([edit]) == (1, [])
    # only the literal the engine found: Message's text keeps the name
    got = Project(pdir).page_record("FxShapes")["ENTRY_FUNC"]
    assert got == 'Sleep(0);\r\nPageDisplay("FxNewName"); Message("FxOld", "FxOld", 0)'
    # the value changed since the check: nothing is replaced, and it says so
    replaced, problems = CW.replace_in_tables([edit])
    assert replaced == 0 and "no longer holds" in problems[0]
    # a new value too long for its column is not written
    long = dict(edit, old="FxNewName", new="X" * 300)
    replaced, problems = CW.replace_in_tables([long])
    assert replaced == 0 and "would not fit" in problems[0]
    assert Project(pdir).page_record("FxShapes")["ENTRY_FUNC"] == got
    assert find_ci(pdir, "pages.dbf") == f["table"]


def test_replace_references_gives_a_closed_page_the_new_name(fx_install):
    from ctgedit.editing import EditableDocument
    from ctgedit.features import find_replace as FR
    from ctgedit.workers import check_worker as CW

    an = _plant(fx_install, "FxGenies", 'PageDisplay("FxOld"); Message("FxOld", "FxOld", 0)')
    path = fx_install.page("FxGenies")
    cmd = 'PageDisplay("FxOld"); Message("FxOld", "FxOld", 0)'
    col = cmd.index('"FxOld"') + 1  # (the engine's column: the opening quote, 1-based)
    edit = {
        "page": path,
        "name": "FxGenies",
        "an": an,
        "field": "CMD",
        "old": "FxOld",
        "new": "FxNewName",
        "column": col,
    }
    from ctgedit.infra import backups

    out = CW.replace_references({"edits": [edit], "backup": backups.new_folder("references")})
    assert out["replaced"] == 1 and out["updated"] == ["FxGenies"], out
    doc = EditableDocument.open(path)
    (hit,) = doc.find_text("FxNewName", scopes={FR.SCOPE_EXPR})
    # only the literal the engine found: Message's text keeps the name
    assert hit.value == 'PageDisplay("FxNewName"); Message("FxOld", "FxOld", 0)'


def test_the_window_replaces_the_references_of_an_open_page(fx_install):
    _app()
    from ctgedit.editing import EditableDocument
    from ctgedit.features import find_replace as FR

    an = _plant(fx_install, "FxGenies", 'PageDisplay("FxOld")')
    path = fx_install.page("FxGenies")
    doc = EditableDocument.open(path)
    changed = []
    panel, dlg = project_panel(
        fx_install.project("FxMain"),
        renames={"FxOld": "FxNew"},
        documents=lambda: [doc],
        replaced=changed.extend,
    )
    try:
        dlg.check = lambda: False  # (no helper process here)
        rows = [
            {
                "page": path,
                "name": "FxGenies",
                "project": "FxMain",
                "index": 3,
                "an": an,
                "object": "Button AN %d" % an,
                "level": "warning",
                "code": "page",
                "message": "Command (CMD): the project has no page FxOld (the runtime cannot display it)",
                "field": "CMD",
                "subject": "FxOld",
                "column": 13,
            },
            {
                "page": path,
                "name": "FxGenies",
                "project": "FxMain",
                "index": 4,
                "an": 9,
                "object": "Text AN 9",
                "level": "error",
                "code": "compile",
                "message": "does not compile",
                "field": "TXT_A",
                "subject": "",
                "column": 0,
            },
        ]
        dlg.take({"rows": rows, "checked": 1, "pages": 1})
        assert [r["code"] for r in dlg.references()] == ["page"]
        assert panel.tree.topLevelItemCount() == 1  # (only the references, as it opens)
        dlg._only_refs.setChecked(False)
        assert panel.tree.topLevelItemCount() == 2
        assert dlg._b_replace.isEnabled() and dlg.replace_references()
        assert changed == [doc] and doc.dirty
        (hit,) = doc.find_text('"FxNew"', scopes={FR.SCOPE_EXPR})
        assert hit.value == 'PageDisplay("FxNew")'
        assert "1 reference given the new name." in dlg._status.text()
    finally:
        dlg.close()


def test_the_window_replaces_a_table_reference_in_place(fx_install):
    _app()
    from ctgedit.io.project import Project
    from ctgedit.workers import check_worker as CW

    pdir = fx_install.project("FxMain")
    assert Project(pdir).update_page_record("FxShapes", {"ENTRY_FUNC": ENTRY})
    (f,) = [f for f in CW.table_fields(pdir, []) if f["field"] == "ENTRY_FUNC" and f["name"] == "FxShapes"]
    result = {
        "warnings": [
            {
                "kind": "page",
                "name": "FxOld",
                "message": "the project has no page FxOld",
                "line": 2,
                "column": 13,
            }
        ]
    }
    panel, dlg = project_panel(pdir, renames={"FxOld": "FxNew"})
    try:
        dlg.check = lambda: False  # (no helper process here)
        dlg.take({"rows": CW.table_rows(pdir, f, result), "checked": 0, "pages": 0})
        pick(panel, 0)
        assert not panel.go_act.isEnabled()
        assert dlg.replace_references()
        assert (
            Project(pdir)
            .page_record("FxShapes")["ENTRY_FUNC"]
            .startswith('Sleep(0);\r\nPageDisplay("FxNew");')
        )
        assert "1 reference given the new name." in dlg._status.text()
        # (the table was backed up first: Restore Backup puts it back)
        from ctgedit.infra import backups
        from ctgedit.io import updatepages

        m = backups.read_manifest(dlg._backup)
        (e,) = m["entries"]
        assert e["what"] == "table" and os.path.normcase(e["original"]) == os.path.normcase(f["table"])
        rep = updatepages.restore_backup(dlg._backup)
        assert rep.tables and not rep.libraries
        assert Project(pdir).page_record("FxShapes")["ENTRY_FUNC"] == ENTRY
    finally:
        dlg.close()


def test_closing_the_window_during_replace_references_tells_the_result(fx_install, monkeypatch):
    """Closing the window while the closed pages are being changed waits for the
    helper's answer, and the pages saved reach the window's messages."""
    _app()
    from ctgedit.ui import notify as N

    told = []
    monkeypatch.setattr(N, "notify", lambda w, text, level="info", **k: told.append((text, level, k)))
    panel, dlg = project_panel(fx_install.project("FxMain"), renames={"FxOld": "FxNew"})
    checked = []
    dlg.check = lambda: checked.append(1) or False
    waited = []

    def close(wait=False):
        waited.append(wait)
        dlg._replace_done({"replaced": 2, "updated": ["FxGenies", "FxShapes"], "stopped": True})

    dlg._replacing = True
    monkeypatch.setattr(dlg._helper, "running", lambda: True)
    monkeypatch.setattr(dlg._helper, "close", close)
    dlg.close()
    assert waited == [True] and not checked
    (text, level, k) = told[-1]
    assert text.startswith("Replace References: 2 references") and level == "warning"
    assert "Saved: FxGenies, FxShapes." in k["detail"]


CI = 'FUNCTION GoOld()\r\n\t_PageDisplay("FxOld"); Message("FxOld", "FxOld", 0);\r\nEND\r\n'


def _ci_warning(path):
    return {
        "kind": "page",
        "name": "FxOld",
        "message": "the project has no page FxOld (the runtime cannot display it)",
        "line": 2,
        "column": 15,
        "file": path,
        "function": "GoOld",
        "project": "FxMain",
    }


def test_the_project_check_lists_the_cicode_files(fx_install, monkeypatch):
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    pdir = fx_install.project("FxMain")
    path = os.path.join(pdir, "fxold.ci")
    monkeypatch.setattr(C, "open_session", lambda d, **_k: _Engine(functions=[_ci_warning(path)]))
    ans = CW.check({"projects": [pdir], "engine": ""})
    assert not ans["engine"]
    (row,) = [r for r in ans["rows"] if r.get("file")]
    assert (row["name"], row["object"], row["subject"], row["line"], row["column"]) == (
        "fxold.ci",
        "GoOld, line 2",
        "FxOld",
        2,
        15,
    )


def test_replace_references_changes_a_cicode_file_after_a_backup(fx_install, tmp_path):
    from ctgedit.infra import backups
    from ctgedit.workers import check_worker as CW

    path = os.path.join(fx_install.project("FxMain"), "fxold.ci")
    with open(path, "wb") as fh:
        fh.write(CI.encode("cp1252"))
    edit = {"file": path, "line": 2, "column": 15, "old": "FxOld", "new": "FxNewName"}
    folder = str(tmp_path / "backup")
    assert CW.replace_in_files([edit], folder) == (1, [])
    with open(path, "rb") as fh:
        assert fh.read().decode("cp1252") == CI.replace('_PageDisplay("FxOld")', '_PageDisplay("FxNewName")')
    (entry,) = backups.read_manifest(folder)["entries"]
    with open(os.path.join(folder, entry["backup"]), "rb") as fh:
        assert fh.read().decode("cp1252") == CI and entry["original"] == os.path.abspath(path)
    # changed since the check: nothing is replaced, and it says so
    replaced, problems = CW.replace_in_files([edit], str(tmp_path / "again"))
    assert replaced == 0 and "no longer holds" in problems[0]


def test_the_empty_list_tells_not_checked_from_no_problems(fx_install, monkeypatch):
    """Before a check the empty list says how to start one; after a check with no findings it
    says none were found, and a filter that hides every finding says so."""
    _app()

    panel, dlg = project_panel(fx_install.project("FxMain"))
    try:
        assert dlg.empty_text().startswith("Not checked yet. Click Check")
        assert panel.empty.is_shown()
        dlg.take({"rows": [], "checked": 3})
        assert dlg.empty_text() == "No problems found."
        row = {
            "page": "x.ctg",
            "name": "Fx",
            "project": "FxMain",
            "index": 0,
            "an": 1,
            "object": "Button AN 1",
            "level": "warning",
            "code": "x",
            "message": "a finding",
        }
        dlg.take({"rows": [row], "checked": 1})
        assert panel.tree.topLevelItemCount() == 1 and not panel.empty.is_shown()
        set_search(panel, "NoSuchThing")
        assert panel.empty.state.label.text() == "No findings match the filter."
        dlg._scope_changed()
        assert dlg.empty_text().startswith("Not checked yet.")
        dlg.take({"error": "boom"})
        assert dlg.empty_text().startswith("The pages could not be checked.")
    finally:
        dlg.close()


def test_a_check_in_parts_gives_what_one_helper_gives(fx_install, monkeypatch):
    """Check Project's pages shared between helpers (helper_budget): each part a run of pages,
    the first one the tables too; the merged rows are those of one helper, in page order."""
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    pdir = fx_install.project("FxMain")
    _plant(fx_install, "FxGenies", 'PageDisplay("FxOld")')
    _menu_command(pdir, 'PageDisplay("FxOld")')
    monkeypatch.setattr(C, "open_session", lambda d, **_k: _Engine())
    req = {"format": CW.FORMAT, "projects": [pdir], "engine": ""}
    one = CW.check(dict(req))
    parts = [CW.check(dict(req, part=[k, 3])) for k in range(3)]
    assert sum(p["checked"] for p in parts) == one["checked"] == one["pages"]
    assert all(r.get("_i") is not None for p in parts for r in p["rows"] if not r.get("table"))
    merged = CW.merge(parts)
    assert merged["rows"] == one["rows"] and merged["checked"] == one["checked"]
    assert not any(r.get("table") for p in parts[1:] for r in p["rows"])  # (the first part's)


def test_a_check_helper_runs_one_simulator_at_a_time(fx_install, monkeypatch):
    """A helper of Check Project over several projects never holds more than one simulator:
    its pages come project by project and it stops a project's engine before the next starts."""
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    projects = [fx_install.project(p) for p in ("FxMain", "FxDemo", "FxSa", "FxOther")]
    live, most, started = [], [0], []

    def open_session(d, **_k):
        e = _Engine()
        close = e.close
        e.close = lambda: (live.remove(e), close())
        live.append(e)
        started.append(d)
        most[0] = max(most[0], len(live))
        return e

    monkeypatch.setattr(C, "open_session", open_session)
    req = {"format": CW.FORMAT, "projects": projects, "engine": ""}
    for k in range(2):
        started.clear()
        CW.check(dict(req, part=[k, 2]))
        assert most[0] == 1 and not live
        # (a project's engine started once in a part: its pages and tables come together)
        assert len(started) == len(set(started))


def _refs(projects):
    """A reference to FxOld in the page properties of a page of each project: the edits that
    rename it."""
    from ctgedit.io.project import Project
    from ctgedit.workers import check_worker as CW

    edits = []
    for d in projects:
        page = Project(d).page_names()[0]
        assert Project(d).update_page_record(page, {"ENTRY_FUNC": 'PageDisplay("FxOld")'})
        (f,) = [f for f in CW.table_fields(d, []) if "FxOld" in f["text"]]
        edits.append(dict(f, line=1, column=13, old="FxOld", new="FxNewName"))
    return edits


@pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
def test_a_table_in_use_or_damaged_leaves_the_rest_of_the_check(fx_install, monkeypatch):
    from ctgedit.format.fileio import find_ci
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW
    from faultkit import hold

    main, demo = fx_install.project("FxMain"), fx_install.project("FxDemo")
    _menu_command(main, 'PageDisplay("FxOld")')
    _refs([demo])
    monkeypatch.setattr(C, "open_session", lambda d, **_k: _Engine())
    req = {"format": CW.FORMAT, "projects": [demo, main], "engine": ""}
    whole = CW.check(dict(req))
    assert not whole["failed"] and len([r for r in whole["rows"] if r.get("table")]) == 2
    # a table another program has open: the others are checked
    close = hold(find_ci(main, "pagemenu.DBF"), share=0)
    try:
        ans = CW.check(dict(req))
    finally:
        close()
    assert ans["checked"] == whole["checked"] and [r["project"] for r in ans["rows"] if r.get("table")] == [
        "FxDemo"
    ]
    (why,) = ans["failed"]
    assert why.lower().startswith("fxmain\\pagemenu.dbf: ")
    # a damaged one, and a project whose pages cannot be listed: named once by the parts together
    with open(os.path.join(demo, "keyboard.dbf"), "wb") as fh:
        fh.write(b"\x03\x00")
    with open(find_ci(demo, "pages.DBF"), "wb"):
        pass
    ans = CW.merge([CW.check(dict(req, part=[k, 2])) for k in range(2)])
    assert 0 < ans["checked"] < whole["checked"] and [r["name"] for r in ans["rows"] if r.get("table")] == [
        "Menu Navigation"
    ]
    assert sorted(f.split(": ")[0].lower() for f in ans["failed"]) == [
        "fxdemo\\keyboard.dbf",
        "fxdemo\\pages.dbf",
    ]


@pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
def test_a_project_table_in_use_is_named_by_a_find_in_closed_pages(fx_install):
    from ctgedit.features import find_replace as FR
    from ctgedit.format.fileio import find_ci
    from ctgedit.workers import find_worker as FW
    from faultkit import hold

    main, demo = fx_install.project("FxMain"), fx_install.project("FxDemo")
    req = {"projects": [main, demo], "options": FW.options_to_json(FR.FindOptions("e"))}
    close = hold(find_ci(demo, "pages.DBF"), share=0)
    try:
        one = FW.find(dict(req))
        parts = FW.merge([FW.find(dict(req, part=[k, 2])) for k in range(2)])
    finally:
        close()
    for ans in (one, parts):
        assert (
            ans["rows"]
            and len(ans["failed"]) == 1
            and ans["failed"][0].lower().startswith("fxdemo\\pages.dbf")
        )


def test_a_helper_that_fails_leaves_the_findings_of_the_others():
    from ctgedit.workers import check_worker as CW

    good = {
        "format": CW.FORMAT,
        "pages": 9,
        "checked": 3,
        "rows": [{"name": "P", "_i": 4}],
        "failed": ["x: y"],
    }
    bad = {"format": CW.FORMAT, "error": "MemoryError: "}
    ans = CW.merge([bad, dict(good, stopped=True), bad])
    assert "error" not in ans and ans["rows"] == [{"name": "P"}] and ans["checked"] == 3 and ans["stopped"]
    assert ans["failed"] == [
        "pages 1 to 3 of 9 and the project tables: MemoryError: ",
        "pages 7 to 9 of 9: MemoryError: ",
        "x: y",
    ]
    assert CW.merge([bad, bad])["error"] == "MemoryError: "


@pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
def test_replace_references_goes_on_after_a_table_in_use(fx_install, monkeypatch):
    from ctgedit.format.fileio import find_ci
    from ctgedit.infra import backups
    from ctgedit.io.project import Project
    from ctgedit.workers import check_worker as CW
    from faultkit import files, hold, journals
    from pathlib import Path

    projects = [fx_install.project(p) for p in ("FxMain", "FxDemo", "FxOther")]
    edits = _refs(projects)
    before = files(Path(projects[1]))
    close = hold(find_ci(projects[1], "pages.DBF"), share=1)  # (it can be read, not written)
    try:
        replaced, problems = CW.replace_in_tables(edits, backups.new_folder("references"))
    finally:
        close()
    assert replaced == 2 and len(problems) == 1 and problems[0].lower().startswith("fxdemo\\pages.dbf: ")
    assert files(Path(projects[1])) == before and not journals()
    got = [Project(d).page_record(e["name"])["ENTRY_FUNC"] for d, e in zip(projects, edits)]
    assert got == ['PageDisplay("%s")' % n for n in ("FxNewName", "FxOld", "FxNewName")]


def test_replace_references_leaves_a_row_deleted_since(fx_install, monkeypatch):
    from ctgedit.io.project import Project
    from ctgedit.workers import check_worker as CW

    pdir = fx_install.project("FxMain")
    (edit,) = _refs([pdir])
    Project(pdir).delete_page_record(edit["name"])
    replaced, problems = CW.replace_in_tables([edit])
    assert replaced == 0 and len(problems) == 1
    assert Project(pdir).page_record(edit["name"]) is None


def test_stop_starts_no_further_simulator(fx_install, monkeypatch):
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    projects = [fx_install.project(p) for p in ("FxMain", "FxDemo", "FxSa", "FxOther")]
    _refs(projects)
    started, asked = [], []

    class Engine(_Engine):
        def request(self, name, args, timeout=None):
            asked.append(name)
            return super().request(name, args, timeout)

    monkeypatch.setattr(C, "open_session", lambda d, **_k: (started.append(d), Engine())[1])
    req = {"format": CW.FORMAT, "projects": projects, "engine": ""}
    # (Stop during the pages)
    CW.check(dict(req), progress=lambda i, n, name: i < 3)
    assert len(started) <= 1 and "checkFunctions" not in asked
    # (Stop during the first project's tables)
    started.clear()
    asked.clear()
    n_tables = [0]

    def progress(i, n, name):
        n_tables[0] += i >= n
        return n_tables[0] < 2

    CW.check(dict(req, off=[]), progress=progress)
    assert "checkFunctions" not in asked and n_tables[0] == 2


def test_an_engine_that_fails_on_a_table_is_asked_no_more(fx_install, monkeypatch):
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    pdir = fx_install.project("FxMain")
    _menu_command(pdir, 'PageDisplay("FxOld")')
    asked = []

    class Engine(_Engine):
        def request(self, name, args, timeout=None):
            asked.append(name)
            if "FxOld" in str(args.get("text")):
                raise TimeoutError("no answer")
            return super().request(name, args, timeout)

    monkeypatch.setattr(C, "open_session", lambda d, **_k: Engine())
    ans = CW.check({"projects": [pdir], "engine": ""})
    assert ans["engine"] == {"FxMain": "no answer"} and "checkFunctions" not in asked
