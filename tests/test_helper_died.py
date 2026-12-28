"""A helper that dies in the middle of a job: the user is told what it had saved, and gets it back."""

import os
import sys

import pytest
from qtkit import app as _app

#: the helper of ``module``, ended before it gives its answer
DIES = (
    "import os, sys; from ctgedit.workers import batchjob, %s as W;"
    "write = batchjob.write_json;"
    "batchjob.write_json = lambda path, obj: os._exit(3) if path == sys.argv[2] else write(path, obj);"
    "W.main(sys.argv[1:])"
)
ANSWER = {"error": "the helper gave no answer"}


def _wait(done, tries=900):
    from PySide6 import QtTest

    for _ in range(tries):
        if done():
            return
        QtTest.QTest.qWait(50)
    raise AssertionError("it did not end")


def _bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def _find_dialog(fx_install, monkeypatch):
    """Replace over the project, every page closed."""
    from ctgedit.ui.dialog import find_dialog as FD

    monkeypatch.setattr("ctgedit.ui.messages.confirm", lambda *a, **k: True)
    dlg = FD.FindReplaceDialog(None, replace_mode=True, documents=lambda: [], current=lambda: None)
    dlg._rb_project.setChecked(True)
    monkeypatch.setattr(dlg, "project_folders", lambda: [fx_install.project("FxMain")])
    monkeypatch.setattr(dlg, "_start_closed", lambda: False)
    dlg._ed_find.setText("Fx text")
    dlg._ed_repl.setText("New text")
    return dlg


def test_replace_all_tells_what_was_saved_and_puts_it_back(fx_install, monkeypatch):
    _app()
    from ctgedit.workers import find_worker as FW

    monkeypatch.setattr(FW, "command", lambda *a: [sys.executable, "-c", DIES % "find_worker", *a])
    path = fx_install.page("FxShapes")
    before = _bytes(path)
    dlg = _find_dialog(fx_install, monkeypatch)
    dlg.replace_all()
    _wait(lambda: not dlg._replacing)
    assert _bytes(path) != before
    said = dlg._helper.status.text()
    assert "the helper gave no answer. Before that it saved 1 closed page," in said
    assert not dlg._b_undo_all.isHidden() and not dlg._b_backup.isHidden()
    dlg.undo_replace_all()
    assert _bytes(path) == before
    dlg.done(0)


def test_the_page_it_was_saving_gets_its_rows_and_is_told(fx_install, monkeypatch):
    """Else a compile reads half of a save, and nobody knows of the page."""
    from ctgedit.format import journal
    from ctgedit.io import pendingrows

    _app()
    from ctgedit.workers import find_worker as FW

    code = (
        "import os, sys; from ctgedit.format import journal; from ctgedit.workers import find_worker as W;"
        "journal.Transaction.commit = lambda self: os._exit(3) if self.written else None; W.main(sys.argv[1:])"
    )
    monkeypatch.setattr(FW, "command", lambda *a: [sys.executable, "-c", code, *a])
    folder = fx_install.project("FxMain")
    files = [os.path.join(folder, n) for n in os.listdir(folder)]
    before = {p: _bytes(p) for p in files if os.path.isfile(p)}

    def changed():
        return [os.path.basename(p) for p in before if _bytes(p) != before[p]]

    dlg = _find_dialog(fx_install, monkeypatch)
    dlg.replace_all()
    dlg._helper.job.wait()
    assert changed()  # (it ended while it wrote)
    assert pendingrows.listing() and journal._journals()
    _wait(lambda: not dlg._replacing)
    assert "Before that it saved 1 closed page," in dlg._helper.status.text()
    assert not pendingrows.listing() and not journal._journals()
    dlg.undo_replace_all()
    assert "FxShapes.ctg" not in changed()
    dlg.done(0)


def test_the_tabs_follow_the_pages_renamed_before_it_died(fx_install, monkeypatch):
    """Else the open page is told as deleted, and its save writes it again under the old name."""
    _app()
    from ctgedit.ui.dialog.rename_pages import RenamePagesDialog
    from ctgedit.workers import rename_worker as RW

    monkeypatch.setattr(RW, "command", lambda *a: [sys.executable, "-c", DIES % "rename_worker", *a])
    moved = []
    dlg = RenamePagesDialog(
        None, fx_install.project("FxMain"), ["FxShapes"], moved=lambda pairs, held: moved.extend(pairs)
    )
    assert dlg._run([(fx_install.project("FxMain"), "FxShapes", "FxForms")])
    dlg.finish()
    old, new = (os.path.join(fx_install.project("FxMain"), n + ".ctg") for n in ("FxShapes", "FxForms"))
    assert os.path.isfile(new) and not os.path.isfile(old)
    assert moved == [(old, new)] and not dlg._b_undo.isHidden()
    dlg.done(0)


def test_replace_genie_tells_what_was_saved(fx_install):
    _app()
    from ctgedit.ui.dialog import replace_genie as RG
    from PySide6 import QtCore

    win = QtCore.QObject()
    run = RG.ProjectReplaceRun(
        win, [fx_install.project("FxMain")], [("fxgenie", "fx_pump")], ("fxgenie", "fx_lamp"), {}, "origin"
    )
    told = []
    run._tell = lambda text, level, **k: told.append((text, level))
    run._applied(dict(ANSWER, updated=["FxBig"], elements_updated=[]))
    assert told[0][1] == "error"
    assert told[0][0].startswith("Stopped by an error: the helper gave no answer. Replaced ")
    assert told[0][0].endswith(" on 1 page.")


@pytest.mark.parametrize("saved", [[], ["FxBig", "FxParts"]])
def test_replace_everywhere_tells_what_was_changed(fx_install, monkeypatch, saved):
    _app()
    from ctgedit.ui.dialog.duplicate_pictures import DuplicatePicturesDialog

    monkeypatch.setattr(DuplicatePicturesDialog, "scan", lambda self: None)
    dlg = DuplicatePicturesDialog(None, fx_install.project("FxMain"))
    answer = dict(ANSWER, updated=saved) if saved else ANSWER
    monkeypatch.setattr(dlg._helper, "run", lambda job, finished, **k: finished(answer))
    dlg._run({"mode": "replace"}, "Replacing the picture", None, writes="Replace Everywhere")
    said = dlg._helper.status.text()
    assert said.startswith("Replacing the picture failed: the helper gave no answer.")
    assert ("FxBig, FxParts" in said and "Restore Backup puts them back." in said) == bool(saved)
    dlg.reject()


def test_the_answer_of_a_job_that_died_has_what_it_saved(tmp_path):
    _app()
    from ctgedit.ui.jobs.helper_job import HelperJob

    code = (
        "import json, sys; from ctgedit.workers.batchjob import note_saved;"
        "req = json.load(open(sys.argv[1], encoding='utf-8')); out = {};"
        "note_saved(req, out, updated='A', saved={'page': 'A'}); note_saved(req, out, updated='B')"
    )
    job = HelperJob(
        None, lambda *a: [sys.executable, "-c", code, *a], {}, str(tmp_path), task=False, writes="Replace All"
    )
    got = []
    job.finished.connect(got.append)
    assert job.start()
    job.finish_now()
    assert got[0]["error"] and got[0]["updated"] == ["A", "B"] and got[0]["saved"] == [{"page": "A"}]
    assert not os.listdir(tmp_path)
