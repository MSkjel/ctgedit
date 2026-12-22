"""Packing a project's page tables."""

import datetime
import os
import shutil

import pytest

from ctgedit.format import dbf as D
from ctgedit.io import pgregister as PR


@pytest.fixture
def ex(fx_project):
    """FxMain of the fake install: its pgtouch (30 rows) and pgkey (25 rows), each with its
    NDX on the page field (tools/make_fixtures.py writes them with FxButtons and FxInputs)."""
    return fx_project("FxMain")


def _copy(ex, tmp_path, table):
    for ext in (".DBF", ".NDX"):
        shutil.copyfile(os.path.join(ex, table + ext), tmp_path / (table + ext))
    return str(tmp_path / (table + ".DBF")), str(tmp_path / (table + ".NDX"))


def _flag(path, every=3):
    """Flag every ``every``-th record deleted (as a page delete does)."""
    with D.Dbf(path) as t:
        n = 0
        for i in range(0, t.nrec, every):
            if t.read(i)[:1] != b"*":
                t.delete(i)
                n += 1
        return n


def test_pack_removes_deleted_records_and_rebuilds_the_index(ex, tmp_path):
    p, n = _copy(ex, tmp_path, "pgtouch")
    _flag(p)
    t = D.Dbf(p, writable=False)
    live = [t.read(i) for i in range(t.nrec) if t.read(i)[:1] != b"*"]
    total = t.nrec
    t.close()
    removed = D.pack_table(p, [n], when=datetime.date(2026, 10, 9))
    assert removed == (total - len(live), False) and removed[0] > 0
    t = D.Dbf(p, writable=False)
    try:
        assert t.nrec == len(live)
        assert [t.read(i) for i in range(t.nrec)] == live
        nx = D.Ndx(n, writable=False)
        try:
            ents = nx.entries()
            assert len(ents) == t.nrec
            keys = [k.lower() for k, _r in ents]
            assert keys == sorted(keys)
            for i in range(t.nrec):
                assert i + 1 in nx.find(t.field(t.read(i), nx.expr))
        finally:
            nx.close()
        hl, rl, nr = t.hlen, t.rlen, t.nrec
    finally:
        t.close()
    data = open(p, "rb").read()
    assert data[1:4] == bytes((126, 10, 9))
    assert data[-1:] == b"\x1a" and len(data) == hl + nr * rl + 1
    assert not os.path.exists(p + ".pack") and not os.path.exists(n + ".pack")


def test_a_table_without_deleted_records_is_left_alone(ex, tmp_path):
    p, n = _copy(ex, tmp_path, "pgtouch")
    D.pack_table(p, [n])  # now clean
    before = open(p, "rb").read(), open(n, "rb").read()
    assert D.pack_table(p, [n]) == (0, False)
    assert (open(p, "rb").read(), open(n, "rb").read()) == before


def test_pack_project_tables_of_a_project(ex, tmp_path):
    for t in ("pgtouch", "pgkey"):
        _copy(ex, tmp_path, t)
        _flag(str(tmp_path / (t + ".DBF")), every=2)
    got = PR.pack_project_tables(str(tmp_path))
    assert set(got["packed"]) == {"pgtouch", "pgkey"} and all(v > 0 for v in got["packed"].values())
    assert got["saved"] > 0 and not got["kept"] and not got["failed"]
    assert PR.pack_project_tables(str(tmp_path))["packed"] == {}


def test_a_table_the_change_log_names_keeps_its_record_numbers(ex, tmp_path):
    from ctgedit.format.dbf import create_table

    p, _n = _copy(ex, tmp_path, "pgtouch")
    _flag(p, every=2)
    before = open(p, "rb").read()
    create_table(
        str(tmp_path / "changes.DBF"),
        [("NAME", 16), ("KEY", 64), ("RECORD_NO", 10)],
        [{"NAME": "pgtouch", "KEY": "X", "RECORD_NO": "3"}],
    )
    got = PR.pack_project_tables(str(tmp_path))
    assert got["kept"] == ["pgtouch"] and "pgtouch" not in got["packed"]
    assert open(p, "rb").read() == before


def test_pack_database_in_a_helper_process_and_its_result(ex, tmp_path):
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.workers import pack_worker as PW

    for t in ("pgtouch", "pgkey"):
        _copy(ex, tmp_path, t)
        _flag(str(tmp_path / (t + ".DBF")), every=2)
    ans = PW.pack({"dirs": [str(tmp_path)]})
    (proj,) = ans["projects"]
    assert set(proj["packed"]) == {"pgtouch", "pgkey"}
    lines = MainWindow._pack_database_lines(ans)
    assert lines[0].startswith("2 tables packed,") and any("pgtouch" in x for x in lines)
    assert (
        MainWindow._pack_database_lines(PW.pack({"dirs": [str(tmp_path)]}))[0]
        == "No deleted rows: nothing to pack."
    )


# --------------------------------------------------------------------------- all or nothing
def _pages(path):
    """{page: [the other bytes of its live rows]} of a table, its index left out."""
    t = D.Dbf(path, writable=False)
    try:
        o, ln = t.fmap["PAGE"]
        out = {}
        for i in range(t.nrec):
            r = t.read(i)
            if r[:1] != b"*":
                out.setdefault(r[o : o + ln].strip(), []).append(r[:o] + r[o + ln :])
        return out
    finally:
        t.close()


def _matches(path, ndx):
    t = D.Dbf(path, writable=False)
    try:
        return D.index_order(t, ndx) is not None
    finally:
        t.close()


@pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
@pytest.mark.parametrize("held", [".NDX", ".DBF"])
def test_a_table_or_index_in_use_leaves_both_as_they_were(ex, tmp_path, monkeypatch, held):
    from ctgedit.format import fileio

    from faultkit import files, hold, journals

    monkeypatch.setattr(fileio, "REPLACE_TRIES", 1)
    for t in ("pgtouch", "pgkey"):
        _copy(ex, tmp_path, t)
        _flag(str(tmp_path / (t + ".DBF")), every=2)
    before = files(tmp_path)
    close = hold(tmp_path / ("pgtouch" + held))
    try:
        got = PR.pack_project_tables(str(tmp_path))
    finally:
        close()
    assert [t for t, _why in got["failed"]] == ["pgtouch"] and set(got["packed"]) == {"pgkey"}
    after = files(tmp_path)
    assert set(after) == set(before) and not journals()
    assert all(after[f] == before[f] for f in ("pgtouch.DBF", "pgtouch.NDX"))
    assert set(PR.pack_project_tables(str(tmp_path))["packed"]) == {"pgtouch"}
    assert _matches(str(tmp_path / "pgtouch.DBF"), str(tmp_path / "pgtouch.NDX"))


@pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
def test_nothing_is_packed_while_the_change_log_cannot_be_read(ex, tmp_path):
    from faultkit import files, hold

    p, _n = _copy(ex, tmp_path, "pgtouch")
    _flag(p)
    D.create_table(str(tmp_path / "changes.DBF"), [("NAME", 16)], [{"NAME": "pgtouch"}])
    before = files(tmp_path)
    close = hold(tmp_path / "changes.DBF", share=0)
    try:
        got = PR.pack_project_tables(str(tmp_path))
    finally:
        close()
    assert [t for t, _why in got["failed"]] == ["changes"] and files(tmp_path) == before


@pytest.mark.parametrize("mode", ["kill", "full", "stays full"])
def test_a_pack_cut_short_at_any_step_changes_both_files_or_none(ex, tmp_path, monkeypatch, mode):
    from faultkit import Faults, files, journals, recover

    src, work = tmp_path / "src", tmp_path / "p"
    src.mkdir()
    p, n = _copy(ex, src, "pgtouch")
    _flag(p, every=2)
    shutil.copytree(src, work)
    p, n = str(work / "pgtouch.DBF"), str(work / "pgtouch.NDX")
    before = files(work)
    D.pack_table(p, [n])
    packed = files(work)
    faults = Faults(monkeypatch)
    k = 0
    while True:
        k += 1
        for f, data in before.items():
            (work / f).write_bytes(data)
        with faults.at(k, mode):
            D.pack_table(p, [n])
        if not faults.fired:
            break
        recover(work)
        assert files(work) in (before, packed), k
        assert not journals(), k
    assert k > 10


def test_a_pack_whose_process_is_killed_between_the_two_files(ex, tmp_path):
    import subprocess
    import sys

    from faultkit import files, journals, recover

    p, n = _copy(ex, tmp_path, "pgtouch")
    _flag(p, every=2)
    before = files(tmp_path)
    code = (
        "import os, sys\n"
        "from ctgedit.format import dbf, journal\n"
        "real = journal.replace_file\n"
        "def once(a, b):\n    real(a, b)\n    os._exit(3)\n"
        "journal.replace_file = once\n"
        "dbf.pack_table(sys.argv[1], [sys.argv[2]])\n"
    )
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([sys.executable, "-c", code, p, n], env=dict(os.environ, PYTHONPATH=root))
    assert r.returncode == 3
    half = files(tmp_path)
    assert half["pgtouch.DBF"] != before["pgtouch.DBF"] and half["pgtouch.NDX"] == before["pgtouch.NDX"]
    recover(tmp_path)
    assert files(tmp_path) == before and not journals()


def _mismatch(ex, folder, table="pgtouch"):
    """A packed table beside the index it had before."""
    p, n = _copy(ex, folder, table)
    _flag(p)
    old = open(n, "rb").read()
    D.pack_table(p, [n])
    with open(n, "wb") as fh:
        fh.write(old)
    return p, n


def test_pack_builds_an_index_again_that_does_not_match_its_table(ex, tmp_path):
    from ctgedit.ui.main_window import MainWindow

    p, n = _mismatch(ex, tmp_path)
    table = open(p, "rb").read()
    assert not _matches(p, n)
    got = PR.pack_project_tables(str(tmp_path))
    assert got["reindexed"] == ["pgtouch"] and not got["packed"] and not got["failed"]
    assert _matches(p, n) and open(p, "rb").read() == table
    assert PR.pack_project_tables(str(tmp_path))["reindexed"] == []
    lines = MainWindow._pack_database_lines({"projects": [dict(got, project="P")]})
    assert "Indexes that did not match their table, rebuilt: P pgtouch." in lines


def test_an_index_without_the_deleted_rows_matches_its_table(ex, tmp_path):
    p, n = _copy(ex, tmp_path, "pgtouch")
    _flag(p)
    assert _matches(p, n)
    header = open(n, "rb").read(512)
    t = D.Dbf(p, writable=False)
    live = [(t.field(t.read(i), "PAGE"), i + 1) for i in range(t.nrec) if t.read(i)[:1] != b"*"]
    t.close()
    with open(n, "wb") as fh:
        fh.write(D.index_bytes(header, live))
    assert _matches(p, n)
    with open(n, "wb") as fh:
        fh.write(D.index_bytes(header, live[1:]))
    assert not _matches(p, n)


def test_a_pack_keeps_the_key_order_of_an_index_made_with_case(tmp_path):
    p, n = str(tmp_path / "English.DBF"), str(tmp_path / "English.NDX")
    words = ["b", "A", "a", "B"] * 40
    D.create_table(p, [("NATIVE", 8)], [{"NATIVE": w} for w in words], indexes=["NATIVE"])
    header = open(n, "rb").read(512)
    with open(n, "wb") as fh:
        fh.write(D.index_bytes(header, [(w, i + 1) for i, w in enumerate(words)], case=True))
    _flag(p)
    assert PR.pack_project_tables(str(tmp_path))["packed"]
    with D.Ndx(n, writable=False) as x:
        keys = [k for k, _r in x.entries()]
    assert keys == sorted(keys) and keys[0].strip() == b"A"


def test_a_save_beside_a_wrong_index_writes_no_row_twice(fx_project):
    from ctgedit.editing import EditableDocument

    main = fx_project("FxMain")
    for table in ("pgdynobj", "pgkey", "pgbutton"):
        p, n = (os.path.join(main, table + e) for e in (".DBF", ".NDX"))
        old = open(n, "rb").read()
        with D.Dbf(p) as t:
            t.delete(0)
        D.pack_table(p, [n])
        with open(n, "wb") as fh:
            fh.write(old)
    tables = [os.path.join(main, t + ".DBF") for t in ("pgdynobj", "pgkey", "pgbutton")]
    before = [{k: len(v) for k, v in _pages(p).items()} for p in tables]
    # (every page whose rows are whole: only the first page of each table lost one)
    doc = EditableDocument.open(os.path.join(main, "FxGenies.ctg"))
    doc.set_page_background(7)
    doc.save()
    assert not doc.save_warning
    first = [next(iter(_pages(p))) for p in tables]
    after = [{k: len(v) for k, v in _pages(p).items()} for p in tables]
    for b, a, f in zip(before, after, first):
        assert {k: v for k, v in b.items() if k != f} == {k: v for k, v in a.items() if k != f}
    dyn = tables[0]
    assert _matches(dyn, dyn[:-4] + ".NDX")
