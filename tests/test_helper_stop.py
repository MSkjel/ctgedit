"""Stop of a helper that only reads ends its process with what it found so far; one that writes
is only asked. A helper started idle goes when another starts, and fills Find's index."""

import json
import sys
import time

import pytest
from qtkit import app as _app

#: a helper that streams one record and never looks at Stop
DEAF = (
    "import json, sys, time\n"
    "req = json.load(open(sys.argv[1]))\n"
    "print(json.dumps({'record': req['part']}), file=open(req['records_file'], 'a'))\n"
    "time.sleep(60)\n"
)


def _command(request, answer):
    return [sys.executable, "-c", DEAF, request, answer]


def _until(what, seconds=30):
    app = _app()
    end = time.monotonic() + seconds
    while not what() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert what()


def _streamed(job):
    """The helper is on its way: its first record is there."""
    seen = []
    _until(lambda: seen.extend(job.new_records()) or seen)


@pytest.fixture
def jobs():
    made = []
    yield made
    for j in made:
        if j.busy():
            j._proc.kill()


def _job(jobs, tmp_path, **kw):
    from ctgedit.ui.jobs.helper_job import HelperJob

    _app()
    job = HelperJob(
        None, _command, {"format": "x/1", "part": 0}, str(tmp_path), task=False, stream=True, **kw
    )
    jobs.append(job)
    job.answers = []
    job.finished.connect(job.answers.append)
    assert job.start()
    _streamed(job)
    return job


def test_stop_ends_a_helper_that_reads(jobs, tmp_path):
    job = _job(jobs, tmp_path, reads=True)
    job.stop()
    _until(lambda: job.answers, 10)
    assert job.answers == [{"format": "x/1", "stopped": True, "streamed": [{"record": 0}]}]
    assert not list(tmp_path.iterdir())


def test_stop_never_ends_a_helper_that_may_write(jobs, tmp_path, monkeypatch):
    from ctgedit.ui.jobs import helper_job as HJ
    from ctgedit.ui.jobs.update_run import UpdatePagesRun

    monkeypatch.setattr(HJ, "STOP_MS", 0)
    for kw in ({}, {"writes": "Replace All"}):
        job = _job(jobs, tmp_path, **kw)
        job.stop()
        end = time.monotonic() + 0.5
        while time.monotonic() < end:
            _app().processEvents()
        assert job.busy() and not job.answers, kw
    UpdatePagesRun.writers.clear()
    with pytest.raises(AssertionError):
        HJ.HelperJob(None, _command, {}, "", writes="Replace All", reads=True)


def test_stop_of_several_parts_gives_what_each_found(tmp_path):
    from ctgedit.ui.jobs.helper_job import HelperJobs

    _app()
    got = []
    job = HelperJobs(None, _command, {"format": "x/1"}, str(tmp_path), 2, 9, list, stream=True, reads=True)
    job.finished.connect(got.append)
    job._merge = lambda answers: {"parts": answers}
    assert job.start()
    seen = []
    _until(lambda: seen.extend(job.new_records()) or len(seen) == 2)
    job.stop()
    _until(lambda: got, 10)
    assert [a["streamed"] for a in got[0]["parts"]] == [[{"record": [0, 2]}], [{"record": [1, 2]}]]
    assert all(a["stopped"] for a in got[0]["parts"])


def test_an_idle_helper_goes_when_another_starts(jobs, tmp_path):
    from ctgedit.infra import workers

    idle = _job(jobs, tmp_path / "idle", idle=True)
    assert workers.running_count() == 0  # (it takes no other's place)
    other = _job(jobs, tmp_path / "other")
    assert not idle.busy() and other.busy()
    _until(lambda: idle.answers)
    assert idle.answers[0]["stopped"] and "error" not in idle.answers[0]


# ------------------------------------------------------------------------- Find's index
def _find(folder, text, **more):
    from ctgedit.features import find_replace as FR
    from ctgedit.workers import find_worker as FW

    opts = FW.options_to_json(FR.FindOptions(text))
    return FW.find(dict({"format": FW.FORMAT, "projects": [folder], "options": opts}, **more))


def test_the_pages_a_search_left_out_are_named(fx_project, tmp_path):
    from ctgedit.features import find_index as FI
    from ctgedit.features import find_replace as FR
    from ctgedit.workers import find_worker as FW

    folder = fx_project("FxMain")
    got = _find(folder, "No page holds this")
    pages = FW.pages_of([folder], [])
    assert not got["rows"] and got["searched"] == len(pages)
    kept = FI.KeptSearch(FR.FindOptions("x"))
    assert got["out"] and got["out"] == [i for i, p in enumerate(pages) if kept.rows(p) is None]
    # (the same through the records file of a helper)
    records = tmp_path / "records"
    part = _find(folder, "No page holds this", part=[0, 1], records_file=str(records))
    assert not part["records"]
    part["streamed"] = [json.loads(line) for line in records.read_text().splitlines()]
    assert FW.merge([part]) == got


def test_after_the_filling_a_search_needs_no_helper(fx_install, fx_page, monkeypatch):
    from PySide6 import QtWidgets
    from test_find_index import _wait

    from ctgedit.editing import EditableDocument
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog
    from ctgedit.ui.jobs import index_fill

    _app()
    monkeypatch.setattr(index_fill, "WAIT_MS", 0)
    window = QtWidgets.QWidget()
    doc = EditableDocument.open(fx_page("FxParts"))
    dlg = FindReplaceDialog(doc, window, documents=lambda: [doc], current=lambda: doc)
    try:
        dlg._rb_project.setChecked(True)
        dlg._ed_find.setText("No page holds this")
        dlg.find_all()
        _wait(dlg)
        assert dlg._index_rows["stale"]
        fill = window._index_fill
        _until(lambda: not fill.pages and fill.job is None, 60)
        dlg._ed_find.setText("pump")
        dlg.find_all()
        _wait(dlg)
        assert dlg._index_rows["stale"] == [] and dlg._list.topLevelItemCount() > 1
    finally:
        dlg.done(0)
        window.__dict__["_index_fill"].stop()
        window.deleteLater()


def test_the_filling_goes_on_after_another_helper(fx_project, jobs, tmp_path, monkeypatch):
    from PySide6 import QtWidgets

    from ctgedit.features import find_index as FI
    from ctgedit.features import find_replace as FR
    from ctgedit.infra import workers
    from ctgedit.ui.jobs import index_fill
    from ctgedit.workers import find_worker as FW

    _app()
    monkeypatch.setattr(index_fill, "WAIT_MS", 0)
    pages = FW.pages_of([fx_project("FxMain")], [])
    window = QtWidgets.QWidget()
    index_fill.fill(window, pages)
    fill = window._index_fill
    try:
        _until(lambda: fill.job is not None)
        other = _job(jobs, tmp_path)
        _until(lambda: fill.job is None)
        for _ in range(20):
            _app().processEvents()
        assert fill.job is None and fill.pages  # (it waits)
        other._proc.kill()
        _until(lambda: not fill.pages and fill.job is None, 60)
        kept = FI.KeptSearch(FR.FindOptions("x"))
        assert all(kept.rows(p) is not None for p in pages)
        # the window closes: nothing is left running
        fill.start(pages)
        _until(lambda: fill.job is not None)
        proc = fill.job._proc
        fill.stop()
        assert proc.poll() is not None and not workers._IDLE
    finally:
        fill.stop()
        window.deleteLater()


def test_a_page_changed_while_it_is_read_is_not_kept(fx_project, tmp_path, monkeypatch):
    import os

    from ctgedit.features import find_index as FI
    from ctgedit.features import find_replace as FR
    from ctgedit.workers import find_worker as FW

    pages = FW.pages_of([fx_project("FxMain")], [])[:3]
    form = FI.kept_form

    def saved_meanwhile(doc, path, *a):
        if path == pages[1]:
            os.utime(path, (1, 1))
        return form(doc, path, *a)

    monkeypatch.setattr(FI, "kept_form", saved_meanwhile)
    FW.fill_index({"pages": pages, "records_file": str(tmp_path / "r")})
    kept = FI.KeptSearch(FR.FindOptions("x"))
    assert [kept.rows(p) is not None for p in pages] == [True, False, True]
