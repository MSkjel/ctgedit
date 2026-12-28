"""Rename Pages: the pages' files, pages.DBF rows, rows in the per-page tables and the pages
and tables that name them (io/project.rename_pages), the dialog (ui/dialog/rename_pages) and
the window's tabs."""

from ctgedit.ui.window.open_tabs import SharedState
import os

import pytest

from qtkit import app as _app

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _rows(pdir, name):
    from ctgedit.io import pgregister

    return {
        t: sorted((r.get("AN", ""), r.get("TYPE", "")) for r in rs)
        for t, rs in pgregister.export_page_rows(pdir, name).items()
    }


def rename_page(pdir, old, new, **kw):
    from ctgedit.io.project import rename_pages

    return rename_pages(pdir, [(old, new)], **kw)


def test_a_page_and_its_rows_take_the_new_name(fx_install):
    from ctgedit.io.project import Project

    path = fx_install.page("FxGenies")
    pdir = os.path.dirname(path)
    proj = Project(pdir)
    before = _rows(pdir, "FxGenies")
    record = dict(proj.page_record("FxGenies"))
    assert before
    rep = rename_page(pdir, "FxGenies", "FxPumps")
    assert not os.path.exists(path) and os.path.isfile(os.path.join(pdir, "FxPumps.ctg"))
    assert (
        rep["renamed"] == [("FxGenies", "FxPumps")] and rep["records"] and rep["tables"] and not rep["errors"]
    )
    assert proj.page_record("FxGenies") is None
    after = dict(Project(pdir).page_record("FxPumps"))
    title = record.get("TITLE", "").strip()
    assert after["TITLE"].strip() == ("FxPumps" if title.lower() == "fxgenies" else title)
    assert {k: v for k, v in after.items() if k not in ("NAME", "TITLE")} == {
        k: v for k, v in record.items() if k not in ("NAME", "TITLE")
    }
    assert _rows(pdir, "FxPumps") == before and _rows(pdir, "FxGenies") == {}
    from ctgedit.editing import EditableDocument

    assert EditableDocument.open(os.path.join(pdir, "FxPumps.ctg")).find_text("FX_PUMP1")


def test_the_ctf_moves_with_the_page_and_a_change_of_case_is_a_rename(fx_install):
    from ctgedit.io.project import Project

    pdir = os.path.dirname(fx_install.page("!fx_popup"))
    rename_page(pdir, "!fx_popup", "!fx_window")
    names = set(os.listdir(pdir))
    assert {"!fx_window.ctg", "!fx_window.ctF"} <= names and not {"!fx_popup.ctg", "!fx_popup.ctF"} & names
    rename_page(pdir, "!FX_WINDOW", "!Fx_Window")  # (the file's own spelling is the old name)
    assert "!Fx_Window.ctg" in os.listdir(pdir)
    assert Project(pdir).page_record("!Fx_Window")["NAME"].strip() == "!Fx_Window"


def test_the_pages_that_link_to_it_follow(fx_install):
    from ctgedit.io.project import Project

    pdir = os.path.dirname(fx_install.page("FxParts"))
    proj = Project(pdir)
    assert proj.update_page_record("FxAnim", {"NEXT_PAGE": "FxParts", "PARENT": "fxparts"})
    assert proj.update_page_record("FxShapes", {"PREV_PAGE": "FxParts"})
    rep = rename_page(pdir, "FxParts", "FxPieces")
    assert sorted(rep["links"]) == [("FxAnim", "NEXT_PAGE"), ("FxAnim", "PARENT"), ("FxShapes", "PREV_PAGE")]
    anim = Project(pdir).page_record("FxAnim")
    assert anim["NEXT_PAGE"].strip() == anim["PARENT"].strip() == "FxPieces"
    # without links the other pages keep the old name
    rep = rename_page(pdir, "FxPieces", "FxBits", links=False)
    assert rep["links"] == [] and Project(pdir).page_record("FxShapes")["PREV_PAGE"].strip() == "FxPieces"


def _table_rows(pdir, table, rows):
    from ctgedit.format.dbf import Dbf

    with Dbf(os.path.join(pdir, table)) as d:
        d.append([d.encode(r) for r in rows])


def _param_table(pdir, rows):
    import datetime
    import struct

    fields = [("SECTION", 64), ("NAME", 64), ("DATA", 254)]
    d = datetime.date.today()
    head = struct.pack(
        "<BBBBIHH20x", 3, d.year - 1900, d.month, d.day, len(rows), 32 + 32 * len(fields) + 1, 383
    )
    desc = b"".join(struct.pack("<11sc4xBB14x", n.encode("ascii"), b"C", ln, 0) for n, ln in fields)
    body = b"".join(
        b" " + b"".join(r[i].encode("ascii").ljust(ln) for i, (_n, ln) in enumerate(fields)) for r in rows
    )
    with open(os.path.join(pdir, "param.DBF"), "wb") as fh:
        fh.write(head + desc + b"\r" + body + b"\x1a")


def _values(pdir, table, col):
    from ctgedit.format.projects import read_dbf_rows

    return [r.get(col, "").strip() for r in read_dbf_rows(os.path.join(pdir, table))]


def test_the_tables_that_name_a_page_follow_its_new_name(fx_install):
    pdir = os.path.dirname(fx_install.page("FxParts"))
    _table_rows(
        pdir,
        "equip.DBF",
        [{"NAME": "FxEqA", "PAGE": "FxParts", "HELP": "fxparts"}, {"NAME": "FxEqB", "PAGE": "FxPartsMore"}],
    )
    _table_rows(pdir, "pagemenu.DBF", [{"PAGE": "FxParts", "LEVEL1": "FxParts", "TARGETPAGE": "FxParts"}])
    _table_rows(pdir, "digalm.DBF", [{"TAG": "FxParts", "HELP": "FxParts"}])
    _param_table(
        pdir,
        [
            ("Page", "Startup", "FxParts"),
            ("Page", "SplashWinName", "FxParts"),
            ("Alarm", "Startup", "FxParts"),
        ],
    )
    rep = rename_page(pdir, "FxParts", "FxPieces", names=False)
    assert rep["names"] == [] and "FxParts" in _values(pdir, "equip.DBF", "PAGE")

    rep = rename_page(pdir, "FxPieces", "FxBits")
    assert rep["names"] == []  # (the tables name FxParts, not FxPieces)
    rename_page(pdir, "FxBits", "FxParts")
    rep = rename_page(pdir, "FxParts", "FxPieces")
    assert sorted(rep["names"]) == [
        ("digalm.dbf", "HELP"),
        ("equip.dbf", "HELP"),
        ("equip.dbf", "PAGE"),
        ("pagemenu.dbf", "PAGE"),
        ("pagemenu.dbf", "TARGETPAGE"),
        ("param.dbf", "DATA"),
    ]
    assert "FxPieces" in _values(pdir, "equip.DBF", "PAGE") and "FxPartsMore" in _values(
        pdir, "equip.DBF", "PAGE"
    )
    # a menu's text, an alarm's tag and parameters that are not a page keep the old name
    assert "FxParts" in _values(pdir, "pagemenu.DBF", "LEVEL1") and "FxParts" in _values(
        pdir, "digalm.DBF", "TAG"
    )
    assert _values(pdir, "param.DBF", "DATA") == ["FxPieces", "FxParts", "FxParts"]


def test_a_taken_name_or_a_failure_changes_nothing(fx_install, monkeypatch):
    from ctgedit.io import pgregister
    from ctgedit.io.project import Project

    path = fx_install.page("FxShapes")
    pdir = os.path.dirname(path)
    with pytest.raises(FileExistsError):
        rename_page(pdir, "FxShapes", "fxparts")
    with pytest.raises(FileNotFoundError):
        rename_page(pdir, "FxNoSuchPage", "FxOther")
    before = _rows(pdir, "FxShapes")

    def boom(*_a, **_k):
        raise OSError("disk full")

    def unchanged():
        names = set(os.listdir(pdir))
        assert "FxShapes.ctg" in names and "FxForms.ctg" not in names
        assert not any(n.startswith("~ctgedit-rename") for n in names)
        assert (
            Project(pdir).page_record("FxShapes") is not None and Project(pdir).page_record("FxForms") is None
        )
        assert _rows(pdir, "FxShapes") == before

    monkeypatch.setattr(pgregister, "rename_page_rows", boom)
    with pytest.raises(OSError, match="disk full"):
        rename_page(pdir, "FxShapes", "FxForms")
    unchanged()
    monkeypatch.undo()
    # Stop half way: nothing changes either
    from ctgedit.io.project import RenameStopped

    with pytest.raises(RenameStopped):
        rename_page(pdir, "FxShapes", "FxForms", progress=lambda i, n, what: i < 2)
    unchanged()


# --------------------------------------------------------------------------- the dialog
def test_plan_problems_and_a_cycle_of_names(fx_install):
    from ctgedit.ui.dialog import rename_pages as RP

    pdir = os.path.dirname(fx_install.page("FxGenies"))
    pages = RP.project_pages([pdir])
    names = [n for _d, n, _t in pages]
    assert "FxParts" in names and "!fx_popup" in names
    asked = [("FxParts", "FxShapes"), ("FxAnim", "Bad|Name"), ("FxBig", "X"), ("FxMany", "x")]
    got = RP.plan_problems([(pdir, o, n) for o, n in asked], pages)
    assert (
        "already has a page 'FxShapes'" in got[(pdir, "FxParts")] and "Not allowed" in got[(pdir, "FxAnim")]
    )
    assert "two pages" in got[(pdir, "FxBig")] and "two pages" in got[(pdir, "FxMany")]
    # two registered pages swap names: their rows go with them
    swap = [(pdir, "FxGenies", "FxShapes"), (pdir, "FxShapes", "FxGenies")]
    assert RP.plan_problems(swap, pages) == {}
    rows = {n: _rows(pdir, n) for n in ("FxGenies", "FxShapes", "FxParts")}
    from ctgedit.io.project import Project, rename_pages

    title = Project(pdir).page_record("FxGenies")["TITLE"]
    rep = rename_pages(pdir, [(o, n) for _d, o, n in swap])
    assert sorted(rep["renamed"]) == sorted((o, n) for _d, o, n in swap)
    assert not any(f.startswith("~ctgedit-rename") for f in os.listdir(pdir))
    assert _rows(pdir, "FxShapes") == rows["FxGenies"] and _rows(pdir, "FxGenies") == rows["FxShapes"]
    assert Project(pdir).page_record("FxShapes")["TITLE"].strip() == (
        "FxShapes" if title.strip().lower() == "fxgenies" else title.strip()
    )
    # three names round
    rename_pages(pdir, [("FxGenies", "FxParts"), ("FxParts", "FxShapes"), ("FxShapes", "FxGenies")])
    assert _rows(pdir, "FxGenies") == rows["FxGenies"] and _rows(pdir, "FxParts") == rows["FxShapes"]
    assert RP.page_pattern_name("{name}_{n:02}", "Mix", "T", 3) == "Mix_03"
    with pytest.raises(ValueError):
        RP.page_pattern_name("{an}", "Mix", "", 1)


def test_the_projects_it_includes(fx_install):
    """FxOther includes FxMain: with 'And the projects it includes' both projects' pages are
    listed (a Project column), one set of names, and links from the included project follow."""
    _app()
    from ctgedit.io.project import Project
    from ctgedit.ui.dialog.rename_pages import RenamePagesDialog

    other = fx_install.project("FxOther")
    main = fx_install.project("FxMain")
    dlg = RenamePagesDialog(None, other, ["FxShapes"])
    try:
        assert {p[1] for p in dlg._pages} == {"FxShapes"} and dlg._table.isColumnHidden(1)
        dlg._scope.includes.setChecked(True)
        dirs = {os.path.normcase(p[0]) for p in dlg._pages}
        assert os.path.normcase(main) in dirs and not dlg._table.isColumnHidden(1)
        assert [dlg._pages[r][1] for r in dlg._ticked_rows()] == ["FxShapes"]  # (kept ticked)
        dlg._mode.setCurrentIndex(1)
        dlg._find.setText("Shapes")
        dlg._repl.setText("Genies")
        dlg.flush()
        assert not dlg._ok.isEnabled() and "Project FxMain, compiled with this one" in dlg._status.text()
        dlg._repl.setText("Forms")
        dlg.flush()
        assert Project(main).update_page_record("FxAnim", {"NEXT_PAGE": "FxShapes"})
        assert dlg.rename() and dlg.renaming()
        dlg.finish()
        assert os.path.isfile(os.path.join(other, "FxForms.ctg"))
        assert os.path.isfile(os.path.join(main, "FxShapes.ctg"))  # (FxMain's own page is not ticked)
        assert Project(main).page_record("FxAnim")["NEXT_PAGE"].strip() == "FxForms"
        assert dlg.renamed == [(other, "FxShapes", "FxForms")]
    finally:
        dlg.close()


def test_the_dialog_renames_and_undoes_and_finds_references(fx_install):
    _app()
    from ctgedit.ui.dialog.rename_pages import RenamePagesDialog

    pdir = os.path.dirname(fx_install.page("FxGenies"))
    held, moved, refs = [], [], []
    dlg = RenamePagesDialog(
        None,
        pdir,
        ["FxGenies", "FxParts"],
        hold=held.append,
        moved=lambda moves, h: moved.append((sorted(moves), sorted(h))),
        check_references=lambda *a: refs.append(a),
    )
    try:
        dlg._mode.setCurrentIndex(1)
        dlg._find.setText("^Fx")
        dlg.naming.find_regex.set_on(True)
        dlg._repl.setText("Plant")
        dlg._names.setChecked(False)
        dlg.flush()
        assert dlg._pairs == [(pdir, "FxGenies", "PlantGenies"), (pdir, "FxParts", "PlantParts")]
        assert dlg.rename()
        assert not dlg._ok.isEnabled() and not dlg._helper.stop_button.isHidden() and not dlg.undo_rename()
        dlg.finish()
        olds = sorted(os.path.join(pdir, n + ".ctg") for n in ("FxGenies", "FxParts"))
        news = sorted(os.path.join(pdir, n + ".ctg") for n in ("PlantGenies", "PlantParts"))
        assert [sorted(h) for h in held] == [olds] and moved == [(sorted(zip(olds, news)), olds)]
        names = set(os.listdir(pdir))
        assert "PlantGenies.ctg" in names and "FxGenies.ctg" not in names
        assert dlg.renamed == [(pdir, "FxGenies", "PlantGenies"), (pdir, "FxParts", "PlantParts")]
        assert "Renamed 2 pages" in dlg._status.text() and not dlg._b_undo.isHidden()
        dlg.check_references()
        assert refs == [(pdir, False, {"fxgenies": "PlantGenies", "fxparts": "PlantParts"})]
        assert dlg.undo_rename()
        dlg.finish()
        assert os.path.isfile(fx_install.page("FxGenies")) and dlg.renamed == []
        assert "Put back 2 pages" in dlg._status.text()
        # a name that cannot be used: Rename stays off, the reason is shown
        dlg._repl.setText("Fx|")
        dlg.flush()
        assert not dlg._ok.isEnabled() and "cannot be used" in dlg._status.text()
        dlg._repl.setText("Plant")
    finally:
        dlg.close()
    # the choices come back with the next window, the '.*' toggle too
    again = RenamePagesDialog(None, pdir, [])
    try:
        assert (
            again._mode.currentIndex() == 1 and again._find.text() == "^Fx" and again._repl.text() == "Plant"
        )
        assert again.naming.find_regex.on and again._links.isChecked() and not again._names.isChecked()
    finally:
        again.close()


def test_open_tabs_follow_their_renamed_page(fx_install):
    """A renamed page's tab stays, unsaved changes and all, and shows the new file; while it
    is being renamed it is not saved."""
    _app()
    from PySide6.QtWidgets import QLabel

    from ctgedit.ui.main_window import MainWindow

    pdir = os.path.dirname(fx_install.page("FxGenies"))
    old, new = fx_install.page("FxGenies"), os.path.join(pdir, "FxPumps.ctg")
    w = MainWindow()
    try:
        w.open_document(old)
        doc = w.doc
        doc.dirty = True
        w.hold_pages([old])
        assert not w._save_to() and "being renamed" in w.statusBar().currentMessage()
        assert old not in w._watcher.files()
        rename_page(pdir, "FxGenies", "FxPumps")
        w.pages_moved([(old, new)], [old])
        assert w.doc is doc and doc.path == new and doc.dirty and len(w._docs) == 1
        assert not SharedState.renaming and new in w._watcher.files()
        assert "FxPumps" in w._tab_title(doc)
        assert doc.page.name == "FxPumps"  # (what its genies take for %page% too)
        assert "FxPumps" in [label.text() for label in w.props.findChildren(QLabel)]
        assert w._save_to() and os.path.isfile(new) and not os.path.exists(old)
    finally:
        for e in list(w._docs):
            e["doc"].dirty = False
        if w in MainWindow.instances:
            MainWindow.instances.remove(w)
        w.close()


def test_a_rename_leaves_the_page_tables_their_size_and_their_index_whole(fx_install):
    from ctgedit.format.dbf import Dbf, Ndx

    pdir = os.path.dirname(fx_install.page("FxGenies"))

    def state():
        with Dbf(os.path.join(pdir, "pgdynobj.DBF"), writable=False) as d:
            deleted = sum(1 for i in range(d.nrec) if d.read(i)[:1] == b"*")
            pages = sorted((d.field(d.read(i), "PAGE").lower(), i + 1) for i in range(d.nrec))
            nrec = d.nrec
        n = Ndx(os.path.join(pdir, "pgdynobj.NDX"), writable=False)
        try:
            keys = sorted((k.decode("cp1252").strip().lower(), r) for k, r in n.entries())
        finally:
            n.fh.close()
        return nrec, deleted, pages, keys

    nrec, deleted, _pages, _keys = state()
    rename_page(pdir, "FxGenies", "FxPumps")
    after = state()
    assert after[:2] == (nrec, deleted)  # (renamed in place: no deleted copies)
    assert after[3] == after[2] and any(
        p == "fxpumps" for p, _r in after[2]
    )  # (one key per row, the new name's)


def test_a_rename_backs_up_the_tables_that_name_the_page(fx_install, tmp_path):
    """Before a rename, the tables naming the page (other than its own rows) are copied into
    a "rename" backup; a table that does not name it is not."""
    from ctgedit.infra import backups
    from ctgedit.workers import rename_worker as RW

    pdir = os.path.dirname(fx_install.page("FxParts"))
    _table_rows(pdir, "equip.DBF", [{"NAME": "FxEqA", "PAGE": "FxParts"}])
    _table_rows(pdir, "digalm.DBF", [{"TAG": "Other", "HELP": "Other"}])
    folder = str(tmp_path / "rename-1")
    req = {"pairs": [[pdir, "FxParts", "FxPieces"]], "links": True, "names": True, "backup": folder}
    out = RW.rename(req)
    assert out["done"] == [[pdir, "FxParts", "FxPieces"]]
    m = backups.read_manifest(folder)
    assert m["kind"] == "rename"
    got = sorted(os.path.basename(e["original"]).lower() for e in m["entries"])
    assert got == ["equip.dbf"] and all(e["what"] == "table" for e in m["entries"])


def test_undo_rename_after_the_window_closed(fx_install, monkeypatch):
    """The rename's message keeps Undo Rename after Rename Pages is closed: it opens the
    window again and puts the old names back."""
    _app()
    from ctgedit.ui import notify as N
    from ctgedit.ui.main_window import MainWindow

    told = []
    real = N.notify
    monkeypatch.setattr(N, "notify", lambda *a, **k: told.append((a, k)) or real(*a, **k))
    pdir = os.path.dirname(fx_install.page("FxGenies"))
    w = MainWindow()
    try:
        w._rename_pages_dialog(fx_install.page("FxGenies"))
        dlg = w._rename_pages_dlg
        dlg._mode.setCurrentIndex(1)
        dlg._find.setText("Genies")
        dlg.naming.find_regex.set_on(False)
        dlg._repl.setText("Pumps")
        dlg.flush()
        assert dlg.rename()
        dlg.finish()
        assert os.path.isfile(os.path.join(pdir, "FxPumps.ctg"))
        dlg.close()
        (undo,) = [a for args, k in told if k.get("key") == "rename" for a in k.get("actions") or ()]
        assert undo.label == "Undo Rename" and undo.can_run()
        undo.fn()
        w._rename_pages_dlg.finish()
        assert os.path.isfile(fx_install.page("FxGenies"))
        assert not os.path.exists(os.path.join(pdir, "FxPumps.ctg")) and not undo.can_run()
    finally:
        if w._rename_pages_dlg is not None:
            w._rename_pages_dlg.close()
        if w in MainWindow.instances:
            MainWindow.instances.remove(w)
        w.close()


def test_names_chained_over_two_projects_reach_each_link_once(fx_install):
    """FxMain's page takes the name FxOther's page leaves: a link is renamed for the page it
    named, not again for the other one, and undoing puts each back."""
    from ctgedit.io.project import Project
    from ctgedit.workers import rename_worker as RW

    main, other = fx_install.project("FxMain"), fx_install.project("FxOther")
    dirs = [main, other]
    proj = Project(main)
    RW.rename({"pairs": [[other, "FxShapes", "FxTank2"], [main, "FxGenies", "FxTank1"]], "link_dirs": dirs})
    assert proj.update_page_record("FxMaster", {"PREV_PAGE": "FxTank2", "NEXT_PAGE": "FxTank1"})
    assert Project(other).update_page_record("FxTank2", {"PARENT": "FxTank1"})
    _table_rows(main, "equip.DBF", [{"NAME": "FxEqA", "PAGE": "FxTank1", "HELP": "FxTank2"}])

    def links():
        from ctgedit.format.projects import read_dbf_rows

        row = proj.page_record("FxMaster")
        eq = next(r for r in read_dbf_rows(os.path.join(main, "equip.DBF")) if r["NAME"] == "FxEqA")
        return [row["PREV_PAGE"], row["NEXT_PAGE"], eq["PAGE"], eq["HELP"]], [
            r["PARENT"] for r in Project(other).page_rows() if r["PARENT"]
        ]

    before = links()
    for pairs, want in (
        # a chain, then two pages that swap their names
        (
            [[main, "FxTank1", "FxTank2"], [other, "FxTank2", "FxTank3"]],
            (["FxTank3", "FxTank2", "FxTank2", "FxTank3"], ["FxTank2"]),
        ),
        (
            [[main, "FxTank1", "FxTank2"], [other, "FxTank2", "FxTank1"]],
            (["FxTank1", "FxTank2", "FxTank2", "FxTank1"], ["FxTank2"]),
        ),
    ):
        out = RW.rename({"pairs": pairs, "link_dirs": dirs})
        assert out["done"] == pairs and not out["failed"]
        assert links() == want
        back = [[d, new, old] for d, old, new in pairs]
        assert RW.rename({"pairs": back, "link_dirs": dirs})["done"] == back
        assert links() == before


def test_rows_a_gone_page_left_do_not_join_the_renamed_page(fx_install):
    """A page's files removed by hand leave its rows: a page renamed to that name must not
    run with them. Two pages that swap their names keep their own rows."""
    pdir = os.path.dirname(fx_install.page("FxGenies"))
    before, other = _rows(pdir, "FxGenies"), _rows(pdir, "FxAnim")
    _table_rows(pdir, "pgdynobj.DBF", [{"PAGE": "FxGone", "TYPE": "0x0005", "AN": "900", "EXPR": "OLD"}])
    _table_rows(pdir, "pgkey.DBF", [{"PAGE": "FxGone", "KEY_SEQ": "F1", "CMD": "Old()"}])
    _table_rows(pdir, "pgtrend.DBF", [{"PAGE": "FxGone", "AN": "901", "TREND": "OLD"}])
    rep = rename_page(pdir, "FxGenies", "FxGone")
    assert _rows(pdir, "FxGone") == before
    assert "pgtrend" not in rep["tables"]  # (no row of the page's was renamed there)
    from ctgedit.io.project import rename_pages

    rename_pages(pdir, [("FxGone", "FxAnim"), ("FxAnim", "FxGone")])
    assert (_rows(pdir, "FxAnim"), _rows(pdir, "FxGone")) == (before, other)


def test_a_page_name_with_an_accented_capital_keeps_its_rows(fx_install, tmp_path):
    """The tables' indexes know no case for A to Z only: a name is looked up as it is spelt."""
    from ctgedit.infra import backups
    from ctgedit.workers import rename_worker as RW

    pdir = os.path.dirname(fx_install.page("FxGenies"))
    before = _rows(pdir, "FxGenies")
    rename_page(pdir, "FxGenies", "KJØLING")
    _table_rows(pdir, "equip.DBF", [{"NAME": "FxEqA", "PAGE": "KJØLING"}])
    folder = str(tmp_path / "rename-1")
    out = RW.rename({"pairs": [[pdir, "KJØLING", "Varme"]], "backup": folder})
    assert _rows(pdir, "Varme") == before and _rows(pdir, "KJØLING") == {}
    assert "Varme" in _values(pdir, "equip.DBF", "PAGE") and ["equip.dbf", "PAGE"] in out["changed"]
    kept = [os.path.basename(e["original"]).lower() for e in backups.read_manifest(folder)["entries"]]
    assert kept == ["equip.dbf"]


def _content(pdir, name):
    from ctgedit.format.projects import read_dbf_rows

    (row,) = [r for r in read_dbf_rows(os.path.join(pdir, "equip.DBF")) if r["NAME"] == name]
    return row["PAGE"].strip(), row["CONTENT"].strip()


def test_the_pages_in_an_equipments_content_list_follow(fx_install):
    """Content names pages and faceplates with commas between them; a list the new name does
    not fit in is left as it is."""
    pdir = os.path.dirname(fx_install.page("FxGenies"))
    full = "FxGenies,%s" % ("x" * 240)  # (249 of the column's 254)
    _table_rows(
        pdir,
        "equip.DBF",
        [
            {"NAME": "FxEqA", "CONTENT": "Other, fxgenies,FxGeniesMore,FxGenies"},
            {"NAME": "FxEqB", "CONTENT": full},
        ],
    )
    rep = rename_page(pdir, "FxGenies", "FxPumpsAndTheRest1")
    assert _content(pdir, "FxEqA")[1] == "Other, FxPumpsAndTheRest1,FxGeniesMore,FxPumpsAndTheRest1"
    assert _content(pdir, "FxEqB")[1] == full
    assert rep["names"] == [("equip.dbf", "CONTENT")]


def test_a_name_without_its_resolution_follows_when_every_resolution_does(fx_install):
    """Equipment and menus may leave out _HD1080 / _UHD4K (the workspace opens the page of its
    own resolution): such a name follows once no page answers to it any more."""
    import shutil

    from ctgedit.io.project import rename_pages

    pdir = os.path.dirname(fx_install.page("FxAnim"))
    for n in ("FxFeed_HD1080", "FxFeed_UHD4K"):
        shutil.copyfile(fx_install.page("FxAnim"), os.path.join(pdir, n + ".ctg"))
    _table_rows(pdir, "equip.DBF", [{"NAME": "FxEqA", "PAGE": "FxFeed", "CONTENT": "FxFeed,FxFeed_UHD4K"}])
    _table_rows(pdir, "pagemenu.DBF", [{"PAGE": "FxFeed", "LEVEL1": "FxFeed", "TARGETPAGE": "FxFeed"}])
    # one of the two: the other still answers to FxFeed
    rename_page(pdir, "FxFeed_UHD4K", "FxInlet_UHD4K")
    assert _content(pdir, "FxEqA") == ("FxFeed", "FxFeed,FxInlet_UHD4K")
    rename_page(pdir, "FxInlet_UHD4K", "FxFeed_UHD4K")
    both = [("FxFeed_HD1080", "FxInlet_HD1080"), ("FxFeed_UHD4K", "FxInlet_UHD4K")]
    rename_pages(pdir, both)
    assert _content(pdir, "FxEqA") == ("FxInlet", "FxInlet,FxInlet_UHD4K")
    assert _values(pdir, "pagemenu.DBF", "PAGE")[-1] == _values(pdir, "pagemenu.DBF", "TARGETPAGE")[-1]
    assert _values(pdir, "pagemenu.DBF", "TARGETPAGE")[-1] == "FxInlet"
    assert _values(pdir, "pagemenu.DBF", "LEVEL1")[-1] == "FxFeed"
    rename_pages(pdir, [(n, o) for o, n in both])
    assert _content(pdir, "FxEqA") == ("FxFeed", "FxFeed,FxFeed_UHD4K")
    # a page of that very name is the one meant
    shutil.copyfile(fx_install.page("FxAnim"), os.path.join(pdir, "FxFeed.ctg"))
    rename_pages(pdir, both)
    assert _content(pdir, "FxEqA") == ("FxFeed", "FxFeed,FxInlet_UHD4K")
