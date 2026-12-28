"""Project > Check Project (workers/check_worker, ui/panels/findings_project) and Rename Pages'
Replace References."""

import os
from types import SimpleNamespace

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
        self.asked = []
        #: the compiled project it runs as
        self.root = ""

    def request(self, name, args, timeout=None):
        import re

        self.asked.append((name, args.get("project"), args.get("text"), args.get("kind")))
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
    assert row["level"] == "warning" and row["message"] == "The project has no page FxOld."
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
    assert (rows[0]["label"], rows[0]["message"]) == ("On page entry", "The project has no page FxOld.")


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

    last = 'PageDisplay("FxOld"); Message("FxOld", "FxOld", 0)'
    an = _plant(fx_install, "FxGenies", '  Message("FxOld", "FxOld", 0);\r\n' + last)
    path = fx_install.page("FxGenies")
    col = last.index('"FxOld"') + 1  # (the engine's column: the opening quote, 1-based)
    edit = {
        "page": path,
        "name": "FxGenies",
        "an": an,
        "field": "CMD",
        "old": "FxOld",
        "new": "FxNewName",
        "line": 2,
        "column": col,
    }
    from ctgedit.infra import backups

    out = CW.replace_references({"edits": [edit], "backup": backups.new_folder("references")})
    assert out["replaced"] == 1 and out["updated"] == ["FxGenies"], out
    doc = EditableDocument.open(path)
    (hit,) = doc.find_text("FxNewName", scopes={FR.SCOPE_EXPR})
    # only the literal the engine found: Message's text keeps the name
    assert hit.value == (
        '  Message("FxOld", "FxOld", 0);\r\nPageDisplay("FxNewName"); Message("FxOld", "FxOld", 0)'
    )


def test_a_reference_after_leading_blanks_is_replaced(fx_install):
    from ctgedit.editing import EditableDocument
    from ctgedit.workers import check_worker as CW

    an = _plant(fx_install, "FxGenies", '  PageDisplay("FxOld")')
    doc = EditableDocument.open(fx_install.page("FxGenies"))
    edit = {"name": "FxGenies", "an": an, "field": "CMD", "old": "FxOld", "new": "FxNew"}
    # (its place in the text without them, as the engine was asked)
    assert CW.replace_in(doc, [dict(edit, line=1, column=13)]).replaced == 1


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
                "line": 1,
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


def test_replace_references_leaves_a_page_opened_meanwhile(fx_install, monkeypatch):
    """A page opened while the closed pages are changed keeps its file (its tab may have
    changes by then), and is named."""
    _app()
    from ctgedit.ui import notify as N

    monkeypatch.setattr(N, "notify", lambda *a, **k: None)
    edit = {"page": fx_install.page("FxGenies"), "name": "FxGenies", "an": 5, "field": "CMD", "file": ""}
    edit.update(
        project="FxMain",
        index=4,
        subject="FxOld",
        object="AN 5",
        level="error",
        code="page",
        message="",
        line=1,
        column=1,
    )
    opened = []
    panel, dlg = project_panel(
        fx_install.project("FxMain"), renames={"FxOld": "FxNew"}, documents=lambda: opened
    )
    jobs = []
    monkeypatch.setattr(dlg._helper, "run", lambda job, **k: jobs.append(job) or True)
    try:
        dlg.take({"rows": [edit], "checked": 1, "pages": 1})
        assert dlg.replace_references() and not jobs[0]._skip()
        opened.append(SimpleNamespace(path=edit["page"]))
        assert jobs[0]._skip() == [edit["page"]]
        dlg.check = lambda: False
        dlg._replace_done({"skipped_open": ["FxGenies"]})
        assert "Left (opened in the editor meanwhile): FxGenies." in dlg._status.text()
    finally:
        dlg.close()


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
    """Check Project's work shared between helpers (helper_budget): each part a run of pages, the
    one with a project's last page its tables too; the merged rows are those of one helper."""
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
    merged = CW.merge(parts)
    assert merged["rows"] == one["rows"] and merged["checked"] == one["checked"]
    assert not any(r.get("table") for p in parts[:-1] for r in p["rows"])  # (the last part's)
    assert not any("_i" in r for r in merged["rows"] + one["rows"])


def test_a_part_that_stop_ends_gives_what_it_had_found(fx_install, monkeypatch, tmp_path):
    from ctgedit.workers import check_worker as CW
    from ctgedit.sim import client as C
    from ctgedit.workers.batchjob import read_records

    _plant(fx_install, "FxGenies", 'PageDisplay("FxOld")')
    monkeypatch.setattr(C, "open_session", lambda d, **_k: _Engine())
    recs = str(tmp_path / "records")
    whole = CW.check(
        {"projects": [fx_install.project("FxMain")], "engine": "", "part": [0, 1], "records_file": recs}
    )
    steps = read_records(recs)
    assert len(steps) == whole["checked"] + 1  # (the tables)
    ended = {"format": CW.FORMAT, "stopped": True}
    assert CW.merge([dict(ended, streamed=steps)]) == dict(CW.merge([whole]), stopped=True, pages=0)
    # after two pages, and before the first
    two = CW.merge([dict(ended, streamed=steps[:2])])
    assert two["checked"] == len(two["placed"]) == 2 and two["stopped"]
    assert CW.merge([ended])["checked"] == 0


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
    work = [[[0, "A", "p"], [1, "A", "q"], [9, "A", ""]], [[2, "B", "r"]], [[3, "B", "s"], [4, "C", "t"]]]
    ans = CW.merge([bad, dict(good, stopped=True), bad], work)
    assert "error" not in ans and ans["rows"] == [{"name": "P"}] and ans["checked"] == 3 and ans["stopped"]
    assert ans["failed"] == [
        "2 pages of A and the tables of A: MemoryError: ",
        "2 pages of B, C: MemoryError: ",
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
        n_tables[0] += name == CW.TABLES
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


def _sizes(fx_install, project, sizes):
    """Registered pages of ``project`` with these sizes (and no others): their paths."""
    import glob

    from ctgedit.io.project import Project

    pdir = fx_install.project(project)
    for p in glob.glob(os.path.join(pdir, "*.ci")):
        os.remove(p)
    out = []
    for k, size in enumerate(sizes):
        name = "FxSize%02d" % k
        path = os.path.join(pdir, name + ".ctg")
        with open(path, "wb") as fh:
            fh.write(b"x" * size)
        assert Project(pdir).add_page_record(name)
        out.append(path)
    return pdir, out


def test_the_pages_are_shared_by_their_bytes(fx_install, monkeypatch):
    from ctgedit.workers import check_worker as CW

    pdir, made = _sizes(fx_install, "FxMain", [90000] * 2 + [1000] * 40 + [90000] * 2)
    monkeypatch.setattr(CW, "pages_of", lambda ds, _unread: made)
    shares = CW.work_of([pdir], 4, [])
    size = [sum(os.path.getsize(p) for _i, _d, p in share if p) for share in shares]
    assert max(size) <= 1.1 * sum(size) / 4, size
    assert [p for share in shares for _i, _d, p in share] == made + [""]
    assert [i for share in shares for i, _d, p in share if p] == list(range(len(made)))
    assert shares[-1][-1][2] == ""  # (the tables with the last page)


def test_a_project_stays_whole_when_the_shares_stay_even(fx_install, monkeypatch):
    from ctgedit.workers import check_worker as CW

    dirs = [fx_install.project(p) for p in ("FxMain", "FxDemo")]
    pages = {}
    for d, n in zip(("FxMain", "FxDemo"), (10, 11)):
        pdir, pages[pdir] = _sizes(fx_install, d, [50000] * n)
    monkeypatch.setattr(CW, "pages_of", lambda ds, _unread: [p for d in ds for p in pages[d]])
    shares = CW.work_of(dirs, 2, [])
    assert [{d for _i, d, _p in share} for share in shares] == [{dirs[0]}, {dirs[1]}]
    # a project too large for a share is cut
    pages[dirs[1]] = pages[dirs[1]][:2]
    assert len({d for _i, d, _p in CW.work_of(dirs, 2, [])[0]}) == 1
    assert {d for _i, d, _p in CW.work_of(dirs, 2, [])[1]} == set(dirs)
    # more helpers than work: every page and table once all the same
    many = [s for share in CW.work_of(dirs, 40, []) for s in share]
    assert len(many) == 14 and len({tuple(s) for s in many}) == 14


def _together(fx_install, monkeypatch, root="FxOther"):
    """A check of FxMain and FxLib, both compiled in FxOther: (answer, the engines started)."""
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    engines = []

    def open_session(d, **_k):
        engines.append(_Engine())
        engines[-1].root = root
        return engines[-1]

    monkeypatch.setattr(C, "open_session", open_session)
    projects = [fx_install.project(p) for p in ("FxMain", "FxLib")]
    return CW.check({"format": CW.FORMAT, "projects": projects, "engine": ""}), engines


def test_one_simulator_answers_for_the_projects_compiled_together(fx_install, monkeypatch):
    ans, engines = _together(fx_install, monkeypatch)
    assert not ans["engine"] and len(engines) == 1 and engines[0].closed
    assert {p for _n, p, _t, _k in engines[0].asked} >= {"FxMain", "FxLib"}
    # one that runs as another compiled project answers for its own project only
    _ans, engines = _together(fx_install, monkeypatch, root="FxDemo")
    assert len(engines) == 2
    assert all(len({p for _n, p, _t, _k in e.asked}) <= 1 for e in engines)


def test_the_simulator_is_asked_each_question_once(fx_install, monkeypatch):
    _plant(fx_install, "FxGenies", 'PageDisplay("FxOld")')
    _plant(fx_install, "FxGenies", 'PageDisplay("FxOld")')
    _plant(fx_install, "FxShapes", 'PageDisplay("FxOld")')
    ans, engines = _together(fx_install, monkeypatch)
    assert len([r for r in ans["rows"] if r["code"] == "page"]) == 3  # (each place is told)
    asked = [a for a in engines[0].asked if a[0] == "checkExpression"]
    assert len(asked) == len(set(asked))


def test_the_list_is_cut_at_the_same_row_for_any_number_of_helpers(fx_install, monkeypatch):
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    for page in ("FxGenies", "FxShapes", "FxMany"):
        for _ in range(3):
            _plant(fx_install, page, 'PageDisplay("FxOld")')
    monkeypatch.setattr(C, "open_session", lambda d, **_k: _Engine())
    projects = [fx_install.project(p) for p in ("FxDemo", "FxMain", "FxLib")]
    req = {"format": CW.FORMAT, "projects": projects, "engine": ""}
    whole = CW.check(dict(req))
    assert len(whole["rows"]) > 6 and "more" not in whole
    monkeypatch.setattr(CW, "MAX_ROWS", 6)
    for n in (1, 2, 3):
        cut = CW.merge([CW.check(dict(req, part=[k, n])) for k in range(n)])
        assert cut["rows"] == whole["rows"][:6] and cut["more"]


def test_a_handled_tag_is_information_in_the_tables_and_files_too():
    from ctgedit.workers import check_worker as CW

    result = {"warnings": [{"kind": "tag", "name": "T", "message": "m"}]}
    field = {
        "table": "keyboard.dbf",
        "record": 0,
        "field": "CMD",
        "label": "Command",
        "name": "",
        "object": "",
    }
    for rows in (lambda: CW.table_rows("P", field, result), lambda: CW.function_rows("P", result)):
        result["warnings"][0]["handled"] = False
        assert [r["level"] for r in rows()] == ["warning"]
        result["warnings"][0]["handled"] = True
        assert [r["level"] for r in rows()] == ["info"]


def test_an_included_project_that_does_not_compile_is_one_row(fx_install, monkeypatch):
    """The projects checked keep their own errors; the file of the included one is named once,
    and not at all when that project is checked too."""
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    def error(project, name):
        path = os.path.join(fx_install.project(project), name)
        return {"message": "Operand expected", "line": 3, "column": 5, "file": path, "project": project}

    class Engine(_Engine):
        def request(self, name, args, timeout=0):
            if name != "checkFunctions":
                return super().request(name, args, timeout)
            p = args["project"]
            if p == "FxLib":
                return {"warnings": [], "errors": [error("FxLib", "fxlib.ci")]}
            return {
                "warnings": [],
                "errors": [error(p, "own.ci")],
                "included": error("FxLib", "fxlib.ci"),
            }

    monkeypatch.setattr(C, "open_session", lambda d, **_k: Engine())

    def files(*projects):
        req = {"format": CW.FORMAT, "projects": [fx_install.project(p) for p in projects], "engine": ""}
        rows = CW.merge([CW.check(dict(req, part=[k, 2])) for k in range(2)])["rows"]
        return [(r["project"], r["name"], r["level"], r["message"]) for r in rows if r.get("file")]

    lib = "Operand expected. No project that includes FxLib compiles."
    assert files("FxMain", "FxSim") == [
        ("FxMain", "own.ci", "error", "Operand expected."),
        ("FxLib", "fxlib.ci", "error", lib),
        ("FxSim", "own.ci", "error", "Operand expected."),
    ]
    assert files("FxMain", "FxLib") == [
        ("FxMain", "own.ci", "error", "Operand expected."),
        ("FxLib", "fxlib.ci", "error", "Operand expected."),
    ]


def test_replace_references_changes_a_genies_input(fx_install):
    """A button of a genie opens the page its input names: the input gets the new name. A name
    the genie makes of the input, or names itself, is not changed here."""
    from ctgedit.editing import EditableDocument, ElementDocument
    from ctgedit.features import find_replace as FR
    from ctgedit.features import page_checks as PC
    from ctgedit.workers import check_worker as CW

    d = ElementDocument.new_element(fx_install.file("FxLib", "fxgenie.ctm"), "fx_open", "genie")
    b = d.create_object("button", (0, 0, 80, 24), text="Open")
    d.set_input_commands(b, touch={"CMD": 'IF PageExists("%Page%") THEN PageDisplay("%Page%"); END'})
    b = d.create_object("button", (0, 30, 80, 54), text="Made")
    d.set_input_commands(b, touch={"CMD": 'PageDisplay("Fx%Suffix%")'})
    b = d.create_object("button", (0, 60, 80, 84), text="Fixed")
    d.set_input_commands(b, touch={"CMD": 'PageDisplay("FxOld")'})
    d.save()
    path = fx_install.page("FxShapes")
    doc = EditableDocument.open(path)
    values = [{"Page": "FxOld", "Suffix": "A"}, {"Page": "FxOther", "Suffix": "Old"}]
    first, second = [
        doc.place_library_element("fxgenie", "fx_open", "ctm", (40 + 200 * k, 40), params=v)
        for k, v in enumerate(values)
    ]
    engine, found = PC.EngineCheck(doc), []
    for f in PC.expression_fields(doc):
        at = [i + 1 for i in range(len(f.text)) if f.text.startswith('"FxOld"', i)]
        warn = [{"kind": "page", "name": "FxOld", "message": "no page", "line": 1, "column": c} for c in at]
        found += engine.add(f, {"warnings": warn})
    edits = [dict(r, old="FxOld", new="FxNew") for r in CW.page_rows(doc, found)]
    assert [(e["root"], e["input"]) for e in edits] == [
        (first, "Page"),
        (first, "Page"),
        (first, ""),
        (second, "Suffix"),
        (second, ""),
    ]
    rep = CW.replace_in(doc, edits)
    assert (rep.replaced, rep.read_only, rep.problems) == (2, 3, [])
    assert FR.genie_params(doc, first)["Page"] == "FxNew"
    assert FR.genie_params(doc, second) == values[1]
    texts = [f.text for f in PC.expression_fields(doc)]
    assert 'IF PageExists("FxNew") THEN PageDisplay("FxNew"); END' in texts
