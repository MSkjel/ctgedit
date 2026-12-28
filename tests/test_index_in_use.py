"""A project table's index (.NDX) another program holds: nothing is written without it, as when
the table itself is in use. A row an index does not name is not written twice."""

import os

import pytest
from faultkit import hold

from ctgedit.format.fileio import find_ci

windows = pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
PAGE = "FxInputs"


@pytest.fixture
def page(fx_page):
    return fx_page(PAGE)


def _file(page, name):
    return find_ci(os.path.dirname(page), name)


def _state(page, table="pgdynobj"):
    """(the live rows of the page by AN, the index matches its table)."""
    from ctgedit.format.dbf import Dbf, index_order

    with Dbf(_file(page, table + ".DBF"), writable=False) as t:
        rows = [t.decode(r) for _i, r in t.find("PAGE", PAGE) if r[:1] != b"*"]
        return sorted(r["AN"] for r in rows), index_order(t, _file(page, table + ".NDX")) is not None


def _doubled(page):
    """The page's document with every object of it twice."""
    from ctgedit.editing import EditableDocument

    doc = EditableDocument.open(page)
    doc.duplicate_objects(doc.page.roots())
    return doc


@windows
@pytest.mark.parametrize("table", ["pgdynobj", "pgtouch", "changes"])
def test_a_save_waits_for_an_index_in_use(page, table):
    from ctgedit.io import pendingrows

    before = _state(page)
    doc = _doubled(page)
    close = hold(_file(page, table + ".NDX"), share=1)
    try:
        doc.save()
        assert "%s.NDX is in use by another program" % table in doc.save_warning
        assert doc.rows_pending and pendingrows.marked(page)
        assert _state(page) == before
    finally:
        close()
    assert doc.finish_tables() and not pendingrows.marked(page)
    ans, indexed = _state(page)
    assert indexed and len(ans) == 2 * len(before[0]) == len(set(ans))


def test_rows_left_out_of_an_index_are_not_written_again(page):
    """The index as it was before a save added rows to its table."""
    index = _file(page, "pgdynobj.NDX")
    with open(index, "rb") as fh:
        old = fh.read()
    doc = _doubled(page)
    doc.save()
    want = _state(page)
    assert want[1]
    with open(index, "wb") as fh:
        fh.write(old)
    assert _state(page) == (want[0], False)
    doc.move_objects([doc.page.roots()[-1]], 3, 3)
    doc.save()
    assert _state(page) == want


@windows
def test_a_rename_waits_for_an_index_in_use(page):
    from ctgedit.io.project import rename_pages

    before = _state(page)
    close = hold(_file(page, "pgdynobj.NDX"), share=0)
    try:
        with pytest.raises(PermissionError):
            rename_pages(os.path.dirname(page), [(PAGE, "FxRenamed")])
    finally:
        close()
    assert os.path.exists(page) and _state(page) == before


@windows
def test_page_keyboard_commands_wait_for_their_index(page):
    from ctgedit.io import pgregister

    folder = os.path.dirname(page)
    with open(_file(page, "pgkey.DBF"), "rb") as fh:
        before = fh.read()
    close = hold(_file(page, "pgkey.NDX"), share=1)
    try:
        with pytest.raises(PermissionError):
            pgregister.set_page_keyboard_rows(folder, PAGE, [{"KEY": "F2", "COMMAND": "Beep(1)"}])
    finally:
        close()
    with open(_file(page, "pgkey.DBF"), "rb") as fh:
        assert fh.read() == before


@windows
def test_a_page_is_deleted_while_an_index_is_read(page):
    """A deleted row keeps its index entry: the index is not needed for writing."""
    from ctgedit.io.project import delete_page

    close = hold(_file(page, "pgdynobj.NDX"), share=1)
    try:
        delete_page(os.path.dirname(page), PAGE)
    finally:
        close()
    assert _state(page) == ([], True)
