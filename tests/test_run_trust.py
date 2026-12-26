"""What a project-wide run tells and lets the user do: Update Pages' page table and its
preview, the note when the users of a saved genie are left out of date, the progress of
Update Pages and Compile that leaves the editor usable, and Go To from the compile results."""

import os
import types

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtCore, QtWidgets  # noqa: E402

from qtkit import app as _app, compile_ended, fake_compiler  # noqa: E402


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


def test_update_pages_preview_shares_the_pages_between_helpers(fx_install, monkeypatch):
    _app()
    from ctgedit.ui.dialog.dialogs import UpdatePagesDialog
    from ctgedit.ui.jobs import helper_budget, helper_job
    from ctgedit.workers import genie_worker as GW

    asked, parts = [], []
    monkeypatch.setattr(helper_budget, "parts_for", lambda n, kind: asked.append((n, kind)) or 3)
    monkeypatch.setattr(helper_job.HelperJob, "start", lambda job: parts.append(job._request) or True)
    dlg = UpdatePagesDialog(fx_install.project("FxMain"), None)
    try:
        assert dlg.find_stale()
        pages = parts[0]["pages"]
        assert asked == [(len(pages), "update")] and [p["part"] for p in parts] == [[0, 3], [1, 3], [2, 3]]
        # the parts together look at each page once
        looked = []
        monkeypatch.setattr("ctgedit.io.updatepages.stale_reason", lambda p, *a, **k: looked.append(p) or "x")
        answers = [GW.stale_pages(p) for p in parts]
        assert sorted(looked) == sorted(pages)
        whole = GW.merge_stale(answers, pages)
        assert whole["pages"] == [[p, "x"] for p in pages] and not whole["stopped"]
        assert GW.merge_stale([answers[0], {"error": "boom"}], pages) == {"error": "boom"}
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

    S.set_element_save_pages("never")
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

    from ctgedit.ui.jobs import compile_run
    from ctgedit.ui.window import update_runs

    assert "modal=False" in inspect.getsource(update_runs.UpdateRuns._update_pages_in_worker)
    assert "modal=False" in inspect.getsource(compile_run)


def test_compile_waits_for_update_pages_and_runs_once(win, monkeypatch, fx_install):
    from ctgedit.backend import compiler
    from ctgedit.ui.jobs.update_run import UpdatePagesRun

    win.open_document(fx_install.page("FxShapes"))
    ran = fake_compiler(monkeypatch, looks=10**9)
    monkeypatch.setattr(compiler, "root_project_for", lambda d: "FxMain")
    monkeypatch.setattr(type(win), "_outside_install", lambda self, _d, _v: False)
    UpdatePagesRun.active = object()
    try:
        assert not win.compile_project() and not ran
        assert "Update Pages is running" in win.statusBar().currentMessage()
    finally:
        UpdatePagesRun.reset()
    assert win.compile_project() and ran == ["FxMain"]
    assert not win.compile_project() and ran == ["FxMain"]
    assert "Compile is running" in win.statusBar().currentMessage()
    compiler.Compile.cancelled = True
    compile_ended()


def test_while_a_compile_runs_nothing_writes_what_it_reads(win, monkeypatch, fx_install):
    """The runs that write pages, libraries or tables wait for the compile, and Save too."""
    from ctgedit.backend import compiler
    from ctgedit.ui import lifecycle
    from ctgedit.ui.jobs.update_run import UpdatePagesRun
    from ctgedit.ui.window import pack_commands

    page = fx_install.page("FxShapes")
    win.open_document(page)
    monkeypatch.setattr(compiler, "root_project_for", lambda d: "FxMain")
    monkeypatch.setattr(type(win), "_outside_install", lambda self, _d, _v: False)
    fake_compiler(monkeypatch, looks=10**9)
    before = open(page, "rb").read()
    assert win.compile_project()
    why = "Compile is running. Run Update Pages when it has finished."
    assert UpdatePagesRun.busy_text("Run Update Pages") == why
    said = []
    monkeypatch.setattr(lifecycle, "_warn", lambda _p, _t, text: said.append(text))

    def asked(*_a, **_k):
        raise AssertionError("it asked")

    assert lifecycle.delete_page(win, page, ask=asked) is None
    assert lifecycle.move_page(win, page, ask=asked) is None
    assert len(said) == 2 and all(t.startswith("Compile is running. ") for t in said)
    monkeypatch.setattr(pack_commands, "inform", lambda _p, _t, text: said.append(text))
    win._pack_libraries([os.path.dirname(page)])
    assert said[-1] == "Compile is running. Pack the libraries when it has finished."
    win.doc.create_object("rectangle", rect=(5, 5, 50, 40), colour=0x336699)
    assert not win.save() and win.doc.dirty and open(page, "rb").read() == before
    assert "Compile is running. Save when it has finished." in win.statusBar().currentMessage()
    compiler.Compile.cancelled = True
    compile_ended()
    assert win.save() and not win.doc.dirty


def test_a_compile_that_ends_leaves_the_keyboard_where_it_is(win, monkeypatch, fx_install):
    """Its messages show in the Findings panel, which does not take the keyboard."""
    from ctgedit.backend import compiler
    from ctgedit.backend.compiler import CompileMessage, CompileResult

    win.open_document(fx_install.page("FxShapes"))
    m = CompileMessage("FxMain", "FxShapes", None, "Tag not defined", "E2027", "error", "AN 1")
    fake_compiler(monkeypatch, CompileResult("FxMain", "completed", 0, 1.0, [m]))
    monkeypatch.setattr(compiler, "root_project_for", lambda d: "FxMain")
    monkeypatch.setattr(type(win), "_outside_install", lambda self, _d, _v: False)
    win.show()
    win.activateWindow()
    win.view.setFocus()
    before = win.focusWidget()
    assert before is not None
    assert win.compile_project()
    compile_ended()
    _app().processEvents()
    assert not win.dock_findings.isHidden() and win.findings.source().name == "compile"
    assert win.focusWidget() is before


def test_run_after_a_compile_offers_to_stop_the_other_runtime(win, monkeypatch, fx_install):
    """The compile ends while the user works on: the question waits behind a message."""
    from ctgedit.backend import compiler, runtime
    from ctgedit.ui import notify

    win.open_document(fx_install.page("FxShapes"))
    fake_compiler(monkeypatch)
    monkeypatch.setattr(compiler, "root_project_for", lambda d: "FxMain")
    monkeypatch.setattr(type(win), "_outside_install", lambda self, _d, _v: False)
    monkeypatch.setattr(type(win), "_ask_compile_before_run", lambda self: True)
    monkeypatch.setattr(runtime, "is_running", lambda: True)
    monkeypatch.setattr(runtime, "runs_project", lambda d: False)
    monkeypatch.setattr(runtime, "running_project", lambda: "Other")
    asked, started = [], []
    monkeypatch.setattr(type(win), "_confirm", lambda self, *a, **k: asked.append(a) or True)
    monkeypatch.setattr(type(win), "_start_runtime", lambda self, d, r: started.append(r))
    win._run_project()
    compile_ended()
    assert not asked and not started
    entry = notify.centre(win).newest_first()[0]
    assert "running project Other" in entry.text
    (action,) = entry.actions
    assert action.label == "Stop and Run FxMain…"
    action.fn()
    assert len(asked) == 1 and started == [True]


# ------------------------------------------------------------------ compile Go To
def test_compile_results_go_to_opens_the_page_and_selects_the_object(win, fx_install, monkeypatch):
    from ctgedit.backend.compiler import CompileMessage, CompileResult

    pdir = fx_install.project("FxMain")
    page = fx_install.page("FxShapes")
    from ctgedit.editing import EditableDocument

    objs = EditableDocument.open(page).page.objects
    k = next(i for i, o in enumerate(objs) if getattr(o, "an", -1) >= 1)
    an = objs[k].an
    m = CompileMessage("FxMain", "FxShapes", None, "Tag not defined", "E2027", "error", "AN %d" % an)
    ci = CompileMessage("FxMain", "nowhere.ci", 3, "Bad", "E1000", "error")
    result = CompileResult("FxMain", "completed", 0, 1.0, [m, ci])
    result.project_dir = pdir
    seen = []
    monkeypatch.setattr(type(win), "_find_goto", lambda self, doc, i: seen.append((doc.path, i)))
    win._show_compile_results(result)
    assert not win.dock_findings.isHidden() and win.findings.current().data is m
    assert win.findings.go_to()
    assert os.path.normcase(win.doc.path) == os.path.normcase(page)
    assert seen == [(win.doc.path, k)]
    assert not win._compile_go_to(ci, pdir)
    assert "was not found" in win.statusBar().currentMessage()
