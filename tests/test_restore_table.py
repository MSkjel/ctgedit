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
