"""Move Page and Save As into a project whose database refuses the page: nothing of the page
is lost."""

import os
from pathlib import Path

import pytest

from faultkit import Faults, files, hold, journals
from qtkit import app as _app

NAME = "FxInputs"
PROPS = {"TITLE": "Inputs title", "AREA": "5", "ENTRY_FUNC": "FxEnter()"}


@pytest.fixture
def two(fx_install, monkeypatch):
    """(FxMain with properties and a keyboard command on FxInputs, FxOther), the warnings."""
    _app()
    from ctgedit.editing import EditableDocument
    from ctgedit.format import fileio
    from ctgedit.ui import lifecycle

    monkeypatch.setattr(fileio, "REPLACE_TRIES", 1)
    src, dst = fx_install.project("FxMain"), fx_install.project("FxOther")
    d = EditableDocument.open(os.path.join(src, NAME + ".ctg"))
    d.set_page_record(PROPS)
    d.set_page_keyboard_commands([{"KEY_SEQ": "F1", "CMD": "FxHelp()"}])
    d.save()
    assert not d.save_warning
    warned = []
    monkeypatch.setattr(lifecycle, "_warn", lambda _p, _t, text: warned.append(text))
    return src, dst, warned


def _props(pdir, name=NAME):
    from ctgedit.io.pgregister import page_keyboard_rows
    from ctgedit.io.project import Project

    row = Project(pdir).page_record(name)
    return row and {k: row[k] for k in PROPS}, [r["CMD"] for r in page_keyboard_rows(pdir, name)]


def _move(src, dst):
    from ctgedit.ui import lifecycle

    return lifecycle.move_page(None, os.path.join(src, NAME + ".ctg"), ask=lambda *_a: dst)


ALL = (PROPS, ["FxHelp()"])


def test_a_page_moves_with_its_properties_and_keys(two):
    src, dst, warned = two
    assert _move(src, dst) == os.path.join(dst, NAME + ".ctg") and not warned
    assert _props(dst) == ALL and _props(src) == (None, [])
    assert not os.path.exists(os.path.join(src, NAME + ".ctg"))


@pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
@pytest.mark.parametrize("table", ["pages.DBF", "pgkey.DBF", "pgdynobj.DBF"])
def test_a_move_into_a_busy_project_leaves_the_page_where_it_was(two, table):
    src, dst, warned = two
    before = set(os.listdir(dst))
    close = hold(os.path.join(dst, table), share=0)
    try:
        assert _move(src, dst) is None
        assert warned and "was not moved" in warned[0]
    finally:
        close()
    assert _props(src) == ALL and os.path.exists(os.path.join(src, NAME + ".ctg"))
    left = os.path.exists(os.path.join(dst, NAME + ".ctg"))
    assert left is ("could not be removed" in warned[0])
    if not left:
        assert _props(dst) == (None, []) and set(os.listdir(dst)) == before
        # with the table free again it moves, whole
        assert _move(src, dst) and _props(dst) == ALL


def test_a_move_to_a_project_without_the_key_table_is_refused(two):
    src, dst, warned = two
    for f in ("pgkey.DBF", "pgkey.NDX"):
        os.remove(os.path.join(dst, f))
    assert _move(src, dst) is None and "cannot store its keyboard commands" in warned[0]
    assert _props(src) == ALL and not os.path.exists(os.path.join(dst, NAME + ".ctg"))


def test_a_move_whose_source_cannot_be_deleted_is_taken_back(two, monkeypatch):
    from ctgedit.ui import lifecycle

    src, dst, warned = two
    monkeypatch.setattr(lifecycle, "_delete_page_now", lambda *_a: None)
    assert _move(src, dst) is None and "was not moved" in warned[0]
    assert _props(src) == ALL and _props(dst) == (None, [])
    assert not os.path.exists(os.path.join(dst, NAME + ".ctg"))


@pytest.mark.parametrize("mode", ["full", "stays full"])
def test_a_full_disk_at_any_step_of_a_move_loses_nothing(two, monkeypatch, mode):
    src, dst, warned = two
    start = [files(Path(d)) for d in (src, dst)]
    faults = Faults(monkeypatch)
    k = 0
    while True:
        k += 1 if k < 12 else 9
        for d, was in zip((src, dst), start):
            for f in os.listdir(d):
                if os.path.isfile(os.path.join(d, f)) and f not in was:
                    os.remove(os.path.join(d, f))
            for f, data in was.items():
                with open(os.path.join(d, f), "wb") as fh:
                    fh.write(data)
        with faults.at(k, mode):
            _move(src, dst)
        fired = faults.fired
        at_src, at_dst = (os.path.exists(os.path.join(d, NAME + ".ctg")) for d in (src, dst))
        assert (at_src and _props(src) == ALL) or (at_dst and _props(dst) == ALL), k
        assert not journals(), k
        if not fired:
            break


@pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
@pytest.mark.parametrize("source_too", [False, True])
def test_a_save_as_the_database_refuses_keeps_the_properties_for_the_next_save(two, source_too):
    from ctgedit.editing import EditableDocument

    src, dst, _warned = two
    d = EditableDocument.open(os.path.join(src, NAME + ".ctg"))
    closers = [hold(os.path.join(p, "pages.DBF"), share=0) for p in ([dst, src] if source_too else [dst])]
    try:
        d.save(os.path.join(dst, "Copy.ctg"))
        assert "pages.DBF is in use" in d.save_warning and d.dirty and d.record_refused
    finally:
        for close in closers:
            close()
    if not source_too:
        # the properties are the document's now: the page they came from may go
        from ctgedit.io.project import delete_page

        assert d.page_record()["ENTRY_FUNC"] == "FxEnter()" and len(d.page_keyboard_commands()) == 1
        delete_page(src, NAME)
    d.save()
    assert not d.save_warning and not d.dirty and d.staged_page_state() == {}
    assert _props(dst, "Copy") == ALL


@pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
def test_refused_properties_are_in_the_recovery_copy(two):
    from ctgedit.editing import EditableDocument

    src, dst, _warned = two
    d = EditableDocument.open(os.path.join(src, NAME + ".ctg"))
    closers = [hold(os.path.join(p, "pages.DBF"), share=0) for p in (dst, src)]
    try:
        d.save(os.path.join(dst, "Copy.ctg"))
    finally:
        for close in closers:
            close()
    again = EditableDocument.open(os.path.join(dst, "Copy.ctg"))
    again.restore_staged_page_state(d.staged_page_state())
    again.save()
    assert _props(dst, "Copy") == ALL
