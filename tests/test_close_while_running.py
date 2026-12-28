"""The last editor window closes while a run changes the project: it is asked, and the run
finishes the file it is on. ctgedit's end would stop its helper in the middle of a page."""

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtWidgets  # noqa: E402
from test_canvas_select_ux import _pump  # noqa: E402

#: a helper on a file when it is told to stop: it finishes that file
HELPER = (
    "import json, os, sys, time; r = json.load(open(sys.argv[1]));\n"
    "while not os.path.exists(r['cancel_file']): time.sleep(0.02)\n"
    "time.sleep(0.3); open(r['page'], 'w').write('whole'); open(sys.argv[2], 'w').write('{}')"
)


@pytest.fixture()
def run(fx_install, tmp_path, monkeypatch):
    """(window, page written by the run, its job, the questions asked, their answers)."""
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from ctgedit.ui.jobs.helper_job import HelperJob
    from ctgedit.ui.main_window import MainWindow

    win = MainWindow()
    win.show()
    page = tmp_path / "page"
    job = HelperJob(
        win,
        lambda *a: [sys.executable, "-c", HELPER, *a],
        {"page": str(page)},
        str(tmp_path / "job"),
        label="Replace Genie",
        writes="Replace Genie",
    )
    assert job.start()
    asked, answers = [], []
    monkeypatch.setattr("ctgedit.ui.messages.confirm", lambda *a, **k: asked.append(a[1:4]) or answers.pop(0))
    yield win, page, job, asked, answers
    if any(w is win for w in MainWindow.instances):
        job.stop()
        job.finish_now()
        win.close()
    _pump()


def test_the_run_goes_on_when_the_close_is_cancelled(run):
    win, page, job, asked, answers = run
    answers.append(False)
    assert not win.close()
    assert asked == [("Close ctgedit", "Replace Genie is running.", "Stop and Close")]
    assert win.isVisible() and job.busy() and not job.stopping
    job.stop()
    job.finish_now()


def test_the_run_finishes_its_file_before_ctgedit_closes(run):
    win, page, job, asked, answers = run
    proc = job._proc
    answers.append(True)
    assert win.close()
    assert proc.poll() == 0 and page.read_text() == "whole"


def test_a_window_that_leaves_another_open_does_not_ask(run):
    from ctgedit.ui.main_window import MainWindow

    win, _page, job, asked, answers = run
    other = MainWindow()
    other.show()
    assert other.close()
    assert not asked and job.busy()


def test_a_compile_goes_on_without_ctgedit(run, monkeypatch):
    from ctgedit.ui.jobs.compile_run import CompileRun
    from ctgedit.ui.jobs.update_run import UpdatePagesRun

    win, _page, _job, asked, _answers = run
    compiling = CompileRun(win, "FxMain")
    monkeypatch.setattr(compiling, "_compile", object())
    monkeypatch.setattr(UpdatePagesRun, "writers", [compiling])
    assert UpdatePagesRun.writer() == "Compile"
    assert win.close() and not asked
