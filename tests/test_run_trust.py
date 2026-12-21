"""What a project-wide run tells and lets the user do: Update Pages' page table and its
preview, the note when the users of a saved genie are left out of date, the progress of
Update Pages and Compile that leaves the editor usable, and Go To from the compile results."""

import os
import types

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtCore, QtWidgets  # noqa: E402

from qtkit import app as _app  # noqa: E402


def _pump(n=6):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


@pytest.fixture()
def win():
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    yield w
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.close()
    w.deleteLater()


# ------------------------------------------------------------------ the page table
def test_the_result_names_the_pages_and_opens_one():
    """The result window lists each page the run touched (not the current ones), with what
    changed; a double-click opens it; Copy takes the table too."""
    _app()
    from ctgedit.ui.jobs.run_results import RunResultsDialog, page_rows

    records = [
        {
            "name": "A",
            "project": "P",
            "path": "C:\\P\\A.ctg",
            "outcome": "updated",
            "instances": 2,
            "templates": 1,
        },
        {"name": "B", "project": "P", "path": "C:\\P\\B.ctg", "outcome": "current"},
        {"name": "C", "project": "P", "path": "C:\\P\\C.ctg", "outcome": "failed", "detail": "locked"},
    ]
    tabs = types.SimpleNamespace(updated=["C:\\P\\D.ctg"])
    rows = page_rows(records, tabs)
    assert [(r["page"], r["outcome"]) for r in rows] == [
        ("C", "Failed"),
        ("A", "Updated"),
        ("D", "Updated in its tab, not saved"),
    ]
    assert rows[1]["what"] == "2 genies, template" and rows[0]["what"] == "locked"
    opened = []
    dlg = RunResultsDialog("Update Pages", ["3 pages checked."], pages=rows, open_page=opened.append)
    assert dlg.table is not None and dlg.table.topLevelItemCount() == 3
    dlg.open_row(dlg.table.topLevelItem(1))
    assert opened == ["C:\\P\\A.ctg"]
    assert "A\tP\tUpdated\t2 genies, template" in dlg.text()


def test_the_result_offers_restore_on_its_backup(win, monkeypatch, tmp_path):
    """Restore in the result opens Restore Backup with the run's backup selected."""
    from ctgedit.ui.jobs import run_results

    bk = tmp_path / "bk"
    bk.mkdir()
    monkeypatch.setattr(
        run_results.RunResultsDialog, "exec", lambda self: run_results.RunResultsDialog.RESTORE
    )
    opened = []
    monkeypatch.setattr(type(win), "_restore_backup_dialog", lambda self, select="": opened.append(select))
    assert win._show_run_results("Update Pages", ["1 page updated."], backup=str(bk)) is False
    _pump()
    assert opened == [str(bk)]
    dlg = run_results.RunResultsDialog("Update Pages", ["x"], backup=str(bk), restore_offer=True)
    assert "Restore…" in dlg.buttons()


# ------------------------------------------------------------------ the preview
def test_stale_reason_names_what_changed(fx_install):
    from ctgedit.editing import EditableDocument
    from ctgedit.io import updatepages
    from ctgedit.workers import genie_worker as GW
    from test_copy_stamps import _grow

    sym = fx_install.file("FxLib", "fxsym.ctl")
    pd = EditableDocument.open(fx_install.page("FxShapes"))
    pd.place_library_element("fxsym", "fx_box", "ctl", (300, 300))
    pd.save()
    assert updatepages.stale_reason(pd.path) == ""
    _grow(sym, "fx_box", 40, 30)
    assert updatepages.stale_reason(pd.path) == "symbols changed: fxsym.fx_box"
    other = fx_install.page("FxGenies")
    out = GW.stale_pages({"pages": [pd.path, other]})
    assert out["pages"] == [[pd.path, "symbols changed: fxsym.fx_box"]] and not out["failed"]


def test_update_pages_preview_leaves_out_the_pages_unticked(fx_install):
    """Find Out-of-Date Pages lists each page and why, ticked; an unticked one is left out
    of the run (options' 'leave') and the count says so. Changing the projects clears it."""
    _app()
    from ctgedit.ui.dialog.dialogs import UpdatePagesDialog

    dlg = UpdatePagesDialog(fx_install.project("FxMain"), None)
    try:
        assert dlg.left_out() == [] and dlg.options()["leave"] == []
        a, b = fx_install.page("FxShapes"), fx_install.page("FxGenies")
        dlg._stale_found({"pages": [[a, "genies changed: fxlib.x"], [b, "its template changed"]]})
        assert dlg._stale.topLevelItemCount() == 2 and not dlg._stale.isHidden()
        assert dlg._stale.topLevelItem(0).text(2) == "Genies changed: fxlib.x"
        dlg._stale.topLevelItem(1).setCheckState(0, QtCore.Qt.Unchecked)
        assert dlg.options()["leave"] == [b]
        assert "1 page left out." in dlg._count.text()
        dlg._clear_preview()
        assert dlg.left_out() == [] and dlg._stale.topLevelItemCount() == 0
    finally:
        dlg.close()


def test_update_pages_preview_runs_in_a_helper(fx_install):
    _app()
    from ctgedit.ui.dialog.dialogs import UpdatePagesDialog

    dlg = UpdatePagesDialog(fx_install.project("FxMain"), None)
    try:
        assert dlg.find_stale()
        dlg._stale_job.job.finish_now()
        assert dlg._previewed and dlg._find_stale.isEnabled()
        assert (
            "Every page is up to date." in dlg._stale_status.text()
            or "out of date" in dlg._stale_status.text()
        )
    finally:
        dlg.close()


def test_the_run_leaves_the_pages_left_out(fx_install):
    from ctgedit.infra.paths import path_key
    from ctgedit.ui.jobs.update_run import UpdatePagesRun

    pdir = fx_install.project("FxMain")
    leave = fx_install.page("FxShapes")
    run = UpdatePagesRun(None, [pdir], {})
    run._page_list()
    assert path_key(leave) in {path_key(p) for p in run.pages}
    run = UpdatePagesRun(None, [pdir], {"leave": [leave]})
    run._page_list()
    assert path_key(leave) not in {path_key(p) for p in run.pages} and run.pages


# ------------------------------------------------------------------ the 'never' note
def test_a_genie_saved_with_never_says_its_users_were_not_updated(win, monkeypatch):
    from ctgedit.ui import notify as N
    from ctgedit.ui.prefs import settings as S

    S.set_genie_save_pages("never")
    told = []
    monkeypatch.setattr(N, "notify", lambda w, text, level="info", **k: told.append((text, level, k)))
    monkeypatch.setattr(type(win), "_saved_kind", lambda self, d: "genie")
    doc = types.SimpleNamespace(path="C:\\X\\fxlib.ctm", element_name="fx_pump", display_name="fxlib.fx_pump")
    win._users_saved_prompt(doc)
    (text, level, k) = told[-1]
    assert text.startswith("fxlib.fx_pump saved. The library genies and closed pages that use it were not")
    assert level == "warning" and [a.label for a in k["actions"]] == ["Update Users", "Show Users"]


# ------------------------------------------------------------------ not modal
def test_update_pages_and_compile_progress_leave_the_editor_usable(win, monkeypatch):
    """Their progress windows are not modal; the editor window does not close meanwhile."""
    from ctgedit.ui.jobs.job_progress import JobProgress

    prog = JobProgress(win, "Update Pages", "Checking…", modal=False)
    try:
        assert prog.prog.windowModality() == QtCore.Qt.NonModal
        win.show()
        assert not win.close() and win.isVisible()
        assert "Update Pages is running" in win.statusBar().currentMessage()
    finally:
        prog.close()
    assert JobProgress(win, "x", "y").prog.windowModality() == QtCore.Qt.WindowModal
    import inspect

    from ctgedit.ui.window import update_runs, workspace

    assert "modal=False" in inspect.getsource(update_runs.UpdateRuns._update_pages_in_worker)
    assert "modal=False" in inspect.getsource(workspace)


def test_compile_waits_for_update_pages_and_runs_once(win, monkeypatch, fx_install):
    from ctgedit.ui.jobs.update_run import UpdatePagesRun

    win.open_document(fx_install.page("FxShapes"))
    ran = []
    monkeypatch.setattr(type(win), "_compile_project", lambda self, t, s: ran.append(t) or "done")
    UpdatePagesRun.active = object()
    try:
        assert win.compile_project() is None and not ran
        assert "Update Pages is running" in win.statusBar().currentMessage()
    finally:
        UpdatePagesRun.reset()
    type(win)._compile_running = True
    try:
        assert win.compile_project() is None and not ran
    finally:
        type(win)._compile_running = False
    assert win.compile_project() == "done" and ran


# ------------------------------------------------------------------ compile Go To
def test_compile_results_go_to_opens_the_page_and_selects_the_object(win, fx_install, monkeypatch):
    from ctgedit.backend.compiler import CompileMessage, CompileResult
    from ctgedit.ui.dialog.dialogs import CompileResultsDialog

    pdir = fx_install.project("FxMain")
    page = fx_install.page("FxShapes")
    from ctgedit.editing import EditableDocument

    objs = EditableDocument.open(page).page.objects
    k = next(i for i, o in enumerate(objs) if getattr(o, "an", -1) >= 1)
    an = objs[k].an
    m = CompileMessage("FxMain", "FxShapes", None, "Tag not defined", "E2027", "error", "AN %d" % an)
    ci = CompileMessage("FxMain", "nowhere.ci", 3, "Bad", "E1000", "error")
    result = CompileResult("FxMain", "completed", 0, 1.0, [m, ci])
    went = []
    dlg = CompileResultsDialog(result, "", None, go_to=went.append)
    dlg._table.setCurrentCell(0, 1)
    assert dlg._b_goto.isEnabled()
    dlg.go_to()
    assert went == [m]
    seen = []
    monkeypatch.setattr(type(win), "_find_goto", lambda self, doc, i: seen.append((doc.path, i)))
    assert win._compile_go_to(m, pdir)
    assert os.path.normcase(win.doc.path) == os.path.normcase(page)
    assert seen == [(win.doc.path, k)]
    assert not win._compile_go_to(ci, pdir)
    assert "was not found" in win.statusBar().currentMessage()
