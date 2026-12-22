"""Rename Pages is one update: its files, tables, earlier versions and markers all have the new
names or all the old ones, whatever stops it; the earlier versions follow a page and an
element."""

import os
import shutil
from pathlib import Path

import pytest

from faultkit import Faults, files, hold, journals, recover


@pytest.fixture
def main(fx_install, monkeypatch):
    """FxMain with three earlier versions of FxShapes and one of FxBig."""
    from ctgedit.format import fileio
    from ctgedit.infra import history as H

    monkeypatch.setattr(fileio, "REPLACE_TRIES", 1)
    folder = Path(fx_install.project("FxMain"))
    H.configure(5, 200)
    for page, n in (("FxShapes", 3), ("FxBig", 1)):
        for k in range(n):
            assert H.keep_version(str(folder / (page + ".ctg")), b"%s %d" % (page.encode(), k))
    yield folder
    H.configure(0, 200)


def _versions(folder, page):
    from ctgedit.infra import history as H

    return sorted(H.read_bytes(v) for v in H.list_versions(str(folder / (page + ".ctg"))))


SHAPES, BIG = [b"FxShapes %d" % k for k in range(3)], [b"FxBig 0"]


def test_the_earlier_versions_follow_the_page_and_come_back(main):
    from ctgedit.infra import history as H
    from ctgedit.io.project import rename_pages

    rename_pages(str(main), [("FxShapes", "FxForms")])
    assert _versions(main, "FxForms") == SHAPES and _versions(main, "FxShapes") == []
    assert H.list_versions(str(main / "FxForms.ctg"))[0].path == str(main / "FxForms.ctg")
    rename_pages(str(main), [("FxForms", "FxShapes")])
    assert _versions(main, "FxForms") == [] and _versions(main, "FxShapes") == SHAPES
    # a swap
    rename_pages(str(main), [("FxShapes", "FxBig"), ("FxBig", "FxShapes")])
    assert _versions(main, "FxBig") == SHAPES and _versions(main, "FxShapes") == BIG
    rename_pages(str(main), [("FxShapes", "FxBig"), ("FxBig", "FxShapes")])
    assert _versions(main, "FxShapes") == SHAPES and _versions(main, "FxBig") == BIG


def test_versions_a_deleted_page_left_are_not_taken_for_the_renamed_one(main):
    from ctgedit.io.project import delete_page, rename_pages

    delete_page(str(main), "FxBig")
    rename_pages(str(main), [("FxShapes", "FxBig")])
    assert _versions(main, "FxBig") == SHAPES
    rename_pages(str(main), [("FxBig", "FxShapes")])
    assert _versions(main, "FxShapes") == SHAPES and _versions(main, "FxBig") == BIG


def test_versions_that_cannot_move_stop_nothing(main):
    from ctgedit.infra import history as H
    from ctgedit.io.project import rename_pages

    file = H.list_versions(str(main / "FxShapes.ctg"))[0].file
    close = hold(file)
    try:
        rename_pages(str(main), [("FxShapes", "FxForms")])
    finally:
        close()
    assert (main / "FxForms.ctg").exists() and _versions(main, "FxShapes") == SHAPES


def test_the_versions_of_a_moved_page_go_with_it(main, fx_install, monkeypatch):
    from qtkit import app

    from ctgedit.ui import lifecycle

    app()
    other = Path(fx_install.project("FxOther"))
    monkeypatch.setattr(lifecycle, "_warn", lambda _p, _t, text: pytest.fail(text))
    (other / "FxShapes.ctg").unlink(missing_ok=True)
    assert lifecycle.move_page(None, str(main / "FxShapes.ctg"), ask=lambda *_a: str(other))
    assert _versions(other, "FxShapes") == SHAPES and _versions(main, "FxShapes") == []


def test_the_versions_of_a_renamed_element_follow(fx_install, main):
    from ctgedit.format.element import LibraryFile, rename_library_element
    from ctgedit.infra import history as H

    lib = os.path.join(fx_install.project("FxLib"), "fxsym.ctl")
    old = LibraryFile.open(lib).element_names()[0]
    H.keep_version(lib, b"element", old)
    rename_library_element(lib, old, "fx_new")
    assert [H.read_bytes(v) for v in H.list_versions(lib, "fx_new")] == [b"element"]
    assert H.list_versions(lib, old) == [] and not journals()


def _state(main):
    from ctgedit.infra import history as H

    root = Path(H.history_root())
    return files(main), {d.name: files(d) for d in sorted(root.iterdir()) if d.is_dir()}


@pytest.mark.parametrize("mode", ["kill", "full", "stays full"])
def test_a_rename_cut_short_at_any_step_changes_all_or_nothing(main, monkeypatch, mode, tmp_path):
    from ctgedit.infra import history as H
    from ctgedit.io.project import rename_pages

    (main / "FxShapes.ctF").write_bytes(b"fast display")
    pairs = [("FxShapes", "FxBig"), ("FxBig", "FxShapes")]  # (a swap: every file moves twice)
    saved = tmp_path / "saved"
    shutil.copytree(main, saved / "main")
    shutil.copytree(H.history_root(), saved / "history")

    def reset():
        for f in main.iterdir():
            if f.is_file():
                f.unlink()
        for f in (saved / "main").iterdir():
            if f.is_file():
                shutil.copy2(f, main / f.name)
        shutil.rmtree(H.history_root())
        shutil.copytree(saved / "history", H.history_root())

    before = _state(main)
    rename_pages(str(main), pairs)
    after = _state(main)
    assert after != before
    faults = Faults(monkeypatch)
    k = 0
    while True:
        k += 1 if k < 24 else k // 3  # (every step of the moves, then some of the table writes)
        reset()
        with faults.at(k, mode):
            rename_pages(str(main), pairs)
        if not faults.fired:
            break
        recover(main)
        got = _state(main)
        assert got[0] in (before[0], after[0]), k
        if mode != "stays full":  # (the versions may stay behind: they stop nothing)
            assert got[1] in (before[1], after[1]) or got[0] == after[0], k
        assert not journals(), k
    assert k > 60


@pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
@pytest.mark.parametrize("held", ["FxShapes.ctg", "FxBig.ctg", "pages.DBF", "pgdynobj.NDX"])
def test_a_rename_with_a_file_in_use_changes_nothing(main, held):
    from ctgedit.io.project import rename_pages

    before = _state(main)
    close = hold(main / held, share=0 if held.endswith("DBF") else 1)
    try:
        with pytest.raises(OSError):
            rename_pages(str(main), [("FxShapes", "FxForms"), ("FxBig", "FxHuge")])
    finally:
        close()
    recover(main)
    assert _state(main) == before and not journals()


@pytest.mark.parametrize("after", [1, 2, 3])
def test_a_rename_whose_process_is_killed(main, after):
    import subprocess
    import sys

    from ctgedit.format import journal
    from ctgedit.io.project import rename_pages

    before = _state(main)
    code = (
        "import os, sys\n"
        "from ctgedit.format import journal\n"
        "from ctgedit.io.project import rename_pages\n"
        "real, n = journal.move_file, [0]\n"
        "def move(a, b):\n"
        "    real(a, b)\n"
        "    n[0] += 1\n"
        "    if n[0] == int(sys.argv[2]):\n        os._exit(3)\n"
        "journal.move_file = move\n"
        "rename_pages(sys.argv[1], [('FxShapes', 'FxForms')])\n"
    )
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run(
        [sys.executable, "-c", code, str(main), str(after)], env=dict(os.environ, PYTHONPATH=root)
    )
    assert r.returncode == 3 and _state(main) != before
    # the next start of the editor puts it back, and the project can be renamed again
    notes = journal.recover_stale()
    assert len(notes) == 1 and _state(main) == before and not journals()
    rename_pages(str(main), [("FxShapes", "FxForms")])
    assert (main / "FxForms.ctg").exists() and _versions(main, "FxForms") == SHAPES
