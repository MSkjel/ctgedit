"""Restore Backup of a project table: the pages registered since keep their rows, the index
comes with the table, all of it or nothing."""

import os

import pytest

from faultkit import Faults, files, hold, journals, recover


@pytest.fixture
def project(fx_project):
    """(FxMain with an index on pages.DBF, a backup of the table as it is, a pathlib path)."""
    from pathlib import Path

    from ctgedit.infra import backups

    folder = Path(fx_project("FxMain"))
    backup = backups.new_folder("references")
    backups.backup_file(backup, "references", str(folder / "pages.DBF"), what="table")
    return folder, backup


def _names(folder):
    from ctgedit.format.projects import read_dbf_rows

    return sorted(r["NAME"].strip() for r in read_dbf_rows(str(folder / "pages.DBF")))


def _index_matches(folder):
    from ctgedit.format.dbf import Dbf, index_order

    with Dbf(str(folder / "pages.DBF"), writable=False) as t:
        return index_order(t, str(folder / "pages.NDX")) is not None


def _save_as(folder, page, new):
    from ctgedit.editing import EditableDocument

    d = EditableDocument.open(str(folder / (page + ".ctg")))
    d.set_page_record({"AREA": "7"})
    d.save(str(folder / (new + ".ctg")))
    assert not d.save_warning


def test_pages_added_since_stay_registered(project):
    from ctgedit.io import updatepages as UP
    from ctgedit.io.project import Project, delete_page, rename_pages

    folder, backup = project
    before = _names(folder)
    _save_as(folder, "FxInputs", "FxLater")
    rename_pages(str(folder), [("FxAnim", "FxMoving")])
    delete_page(str(folder), "FxBig")
    Project(str(folder)).delete_page_record("FxParts")  # (its file stays)
    Project(str(folder)).update_page_record("FxShapes", {"TITLE": "New"})
    rep = UP.restore_backup(backup)
    assert rep.tables and not rep.failed
    assert _names(folder) == sorted(set(before) - {"FxAnim", "FxBig"} | {"FxLater", "FxMoving"})
    p = Project(str(folder))
    assert p.page_record("FxLater")["AREA"].strip() == "7" and p.page_record("FxShapes")["TITLE"] != "New"
    assert _index_matches(folder)
    # the row found by the next save is the page's own: none twice
    _save_as(folder, "FxLater", "FxLater2")
    assert len(_names(folder)) == len(set(_names(folder)))


def test_a_damaged_table_is_put_back_as_it_was(project):
    from ctgedit.io import updatepages as UP

    folder, backup = project
    good = (folder / "pages.DBF").read_bytes()
    for bad in (b"", b"\x03\x00"):
        (folder / "pages.DBF").write_bytes(bad)
        assert not UP.restore_backup(backup).failed
        assert (folder / "pages.DBF").read_bytes() == good and _index_matches(folder)
    os.remove(folder / "pages.DBF")
    assert not UP.restore_backup(backup).failed
    assert (folder / "pages.DBF").read_bytes() == good


@pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
def test_a_restore_with_the_index_in_use_changes_nothing(project, monkeypatch):
    from ctgedit.format import fileio
    from ctgedit.io import updatepages as UP

    monkeypatch.setattr(fileio, "REPLACE_TRIES", 1)
    folder, backup = project
    _save_as(folder, "FxInputs", "FxLater")
    before = files(folder)
    close = hold(folder / "pages.NDX")
    try:
        assert UP.restore_backup(backup).failed
    finally:
        close()
    assert files(folder) == before and not journals()


@pytest.mark.parametrize("mode", ["kill", "full", "stays full"])
def test_a_restore_cut_short_changes_the_table_and_its_index_or_neither(project, monkeypatch, mode):
    from ctgedit.infra import backups
    from ctgedit.io.pgregister import restore_table

    folder, backup = project
    _save_as(folder, "FxInputs", "FxLater")
    table = str(folder / "pages.DBF")
    data = backups.read_entry(backup, backups.read_manifest(backup)["entries"][0])
    before = files(folder)
    restore_table(table, data)
    after = files(folder)
    faults = Faults(monkeypatch)
    k = 0
    while True:
        k += 1
        for f in ("pages.DBF", "pages.NDX"):
            (folder / f).write_bytes(before[f])
        with faults.at(k, mode):
            restore_table(table, data)
        if not faults.fired:
            break
        recover(folder)
        assert files(folder) in (before, after) and not journals(), k
    assert k > 8


def test_replace_all_undone_gives_back_the_page_properties(project):
    """The whole pages.DBF row comes back, a column that was blank too."""
    from ctgedit.features import find_replace as FR
    from ctgedit.infra import backups
    from ctgedit.io import updatepages as UP
    from ctgedit.io.project import Project
    from ctgedit.workers import find_worker as FW

    folder, _backup = project
    p = Project(str(folder))
    assert p.update_page_record("FxShapes", {"TITLE": "Old one", "ENTRY_FUNC": "OldStart()", "COMMENT": ""})
    assert p.update_page_record("FxInputs", {"COMMENT": "Old"})
    before = {n: p.read_page_record(n) for n in ("FxShapes", "FxInputs")}
    backup = backups.new_folder("replace")
    out = FW.replace(
        {
            "projects": [str(folder)],
            "options": FW.options_to_json(
                FR.FindOptions("Old", scopes=frozenset({FR.SCOPE_PAGE, FR.SCOPE_EXPR}))
            ),
            "replacement": "",
            "backup": backup,
        }
    )
    assert sorted(out["updated"]) == ["FxInputs", "FxShapes"] and not out["failed"]
    assert p.read_page_record("FxShapes")["ENTRY_FUNC"] == "Start()"
    assert p.read_page_record("FxInputs")["COMMENT"] == ""
    # (a column filled in since the backup is blank again)
    p.update_page_record("FxShapes", {"COMMENT": "Later"})
    rep = UP.restore_backup(backup, saved=out["saved"])
    assert sorted(rep.restored) == ["FxInputs", "FxShapes"] and not rep.failed
    assert {n: p.read_page_record(n) for n in before} == before
    assert _index_matches(folder)


def test_a_table_replaced_before_its_pages_goes_back_last(project):
    """Replace References changes pages.DBF, then saves the closed pages: the row kept with a
    page is the changed one, and the table's own copy wins."""
    from ctgedit.editing import EditableDocument
    from ctgedit.io import updatepages as UP
    from ctgedit.io.project import Project

    folder, backup = project  # (the table is in it)
    p = Project(str(folder))
    before = p.read_page_record("FxShapes")
    p.update_page_record("FxShapes", {"ENTRY_FUNC": 'PageDisplay("FxNew")'})
    d = EditableDocument.open(str(folder / "FxShapes.ctg"))
    assert d.set_object_name(0, "FxRenamed")
    d.save(batch=True, backup=(backup, "references"))
    rep = UP.restore_backup(backup, keep_current=True)
    assert rep.tables and "FxShapes" in rep.restored and not rep.failed
    assert p.read_page_record("FxShapes") == before
    # and the restore can be restored
    assert not UP.restore_backup(rep.undo).failed
    assert p.read_page_record("FxShapes")["ENTRY_FUNC"] == 'PageDisplay("FxNew")'


def _live_only_index(folder, table):
    """The table's index as the compiler and Studio leave it: live rows only."""
    from ctgedit.format.dbf import PAGE_SIZE, Dbf, index_bytes

    path = folder / (table + ".NDX")
    with Dbf(str(folder / (table + ".DBF")), writable=False) as t:
        live = [(i + 1, t.read(i)) for i in range(t.nrec)]
        head = path.read_bytes()[:PAGE_SIZE]
        path.write_bytes(index_bytes(head, [(t.field(r, "PAGE"), n) for n, r in live if r[:1] != b"*"]))


def _page_rows(folder, page):
    from ctgedit.io import pgregister

    rows = pgregister.export_page_rows(str(folder), page)
    return {t: sorted(r["_record"] for r in rs) for t, rs in rows.items()}


def test_a_restored_page_is_in_the_indexes_again(project):
    """The project was compiled after the page was deleted, so the indexes name live rows
    only: the rows a restore brings back are entered, or nothing finds them by page."""
    from ctgedit.format.dbf import Dbf
    from ctgedit.io import pgregister, updatepages as UP
    from ctgedit.io.project import delete_page

    folder, _backup = project
    before = _page_rows(folder, "FxAnim")
    backup = UP.backup_page_for_delete(str(folder / "FxAnim.ctg"))
    delete_page(str(folder), "FxAnim")
    for table in before:
        _live_only_index(folder, table)
    assert _page_rows(folder, "FxAnim") == {}
    assert not UP.restore_backup(backup).failed
    assert _page_rows(folder, "FxAnim") == before
    for table in before:
        ndx = pgregister.open_ndx(str(folder), table, writable=False)
        with ndx, Dbf(str(folder / (table + ".DBF")), writable=False) as t:
            assert all(t.read(n - 1)[:1] == b"*" for n in ndx.unindexed(t.nrec)), table


def test_a_page_is_not_restored_without_its_rows(project, monkeypatch):
    """Studio holds a page table: the page file stays as it is too. A failure half way leaves
    the page's rows pending, so they are written from the restored page later."""
    from ctgedit.editing import EditableDocument
    from ctgedit.infra import backups
    from ctgedit.io import pendingrows, pgregister, updatepages as UP

    folder, _backup = project
    page = folder / "FxAnim.ctg"
    backup = backups.new_folder("update-pages")
    UP.backup_page(str(page), backup)
    was, rows = page.read_bytes(), _page_rows(folder, "FxAnim")
    d = EditableDocument.open(str(page))
    d.delete_objects([next(i for i, po in enumerate(d.parsed.page.objects) if po.subtype_size & 0x10)])
    d.save()
    now, less = page.read_bytes(), _page_rows(folder, "FxAnim")
    assert less != rows

    release = hold(folder / "pgdynobj.DBF", 1)
    try:
        (why,) = UP.restore_backup(backup).failed
    finally:
        release()
    assert "in use" in why
    assert (page.read_bytes(), _page_rows(folder, "FxAnim")) == (now, less)
    assert pendingrows.marked(str(page)) is None

    def boom(*_a, **_k):
        raise OSError("disk full")

    with monkeypatch.context() as m:
        m.setattr(pgregister, "restore_page_rows", boom)
        assert UP.restore_backup(backup).failed
    assert page.read_bytes() == was and pendingrows.marked(str(page))
    pendingrows.finish(str(page))
    count = lambda got: {t: len(v) for t, v in got.items()}  # noqa: E731
    assert count(_page_rows(folder, "FxAnim")) == count(rows)
