"""Check Project: Replace References follows the filter, a check of an earlier project is
dropped, Go To finds the object by AN, Stop during Replace References says so."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6 import QtCore

from findings_kit import pick, project_panel, set_search
from qtkit import app as _app

CI = 'FUNCTION GoOld()\r\n\t_PageDisplay("FxOld");\r\nEND\r\n'


def _file_row(path):
    name = os.path.basename(path)
    return {
        "page": path,
        "name": name,
        "project": "FxMain",
        "index": -1,
        "an": -1,
        "object": "GoOld, line 2",
        "level": "warning",
        "code": "page",
        "message": "the project has no page FxOld",
        "field": "",
        "subject": "FxOld",
        "file": path,
        "line": 2,
        "column": 15,
    }


def _page_row(path, name, index, an, column=13):
    return {
        "page": path,
        "name": name,
        "project": "FxMain",
        "index": index,
        "an": an,
        "object": "Button AN %d" % an,
        "level": "warning",
        "code": "page",
        "message": "Command (CMD): the project has no page FxOld",
        "field": "CMD",
        "subject": "FxOld",
        "line": 1,
        "column": column,
    }


class _Job(QtCore.QObject):
    """A HelperJob that runs nothing: the test gives its answer."""

    progress = QtCore.Signal(int, int, str)
    finished = QtCore.Signal(dict)
    made: list = []

    def __init__(self, _parent, _command, req, _folder, label="", **_options):
        super().__init__()
        self.req, self.label, self.stopping = req, label, False
        self._busy = False
        self.finished.connect(lambda _res: setattr(self, "_busy", False))
        _Job.made.append(self)

    def start(self):
        self._busy = True
        return True

    def busy(self):
        return self._busy

    def stop(self):
        self.stopping = True

    def finish_now(self):
        self.finished.emit({"format": self.req["format"], "stopped": True})


@pytest.fixture
def jobs(monkeypatch):
    from ctgedit.ui.jobs import helper_budget, helper_job

    _Job.made = []
    monkeypatch.setattr(helper_job, "HelperJob", _Job)
    # (one helper: the test answers for it)
    monkeypatch.setattr(helper_budget, "parts_for", lambda _pages, _kind: 1)
    monkeypatch.setattr(helper_job, "builder_open_pages", lambda: [])
    return _Job.made


def _dialog(pdir, **kw):
    return project_panel(pdir, **kw)


def _read(path):
    with open(path, "rb") as fh:
        return fh.read().decode("cp1252")


def test_replace_references_changes_only_the_rows_shown(fx_install, jobs):
    _app()
    pdir = fx_install.project("FxMain")
    paths = [os.path.join(pdir, n) for n in ("VisibleOne.ci", "HiddenTwo.ci")]
    for p in paths:
        with open(p, "wb") as fh:
            fh.write(CI.encode("cp1252"))
    panel, dlg = _dialog(pdir, renames={"FxOld": "FxNew"})
    try:
        dlg.check = lambda: False
        dlg.take({"rows": [_file_row(p) for p in paths], "checked": 0, "pages": 0})
        set_search(panel, "VisibleOne")
        assert panel.tree.topLevelItemCount() == 1
        assert dlg.replace_references()
        assert '"FxNew"' in _read(paths[0]) and '"FxOld"' in _read(paths[1])
        # a filter that matches nothing: nothing to replace
        set_search(panel, "NoSuchThing")
        assert panel.tree.topLevelItemCount() == 0
        assert not dlg._b_replace.isEnabled() and not dlg.replace_references()
        assert '"FxOld"' in _read(paths[1])
    finally:
        dlg.close()


def test_replace_references_leaves_a_page_row_filtered_out(fx_install, jobs):
    _app()
    pdir = fx_install.project("FxMain")
    rows = [
        _page_row(fx_install.page("FxGenies"), "FxGenies", 3, 4),
        _page_row(fx_install.page("FxShapes"), "FxShapes", 3, 4),
    ]
    panel, dlg = _dialog(pdir, renames={"FxOld": "FxNew"})
    try:
        dlg.check = lambda: False
        dlg.take({"rows": rows, "checked": 2, "pages": 2})
        set_search(panel, "FxShapes")
        assert dlg.replace_references()
        (job,) = jobs
        assert [e["name"] for e in job.req["edits"]] == ["FxShapes"]
    finally:
        dlg.close()


def test_a_check_of_the_project_before_is_dropped(fx_install, jobs):
    _app()
    panel, dlg = _dialog(fx_install.project("FxMain"))
    try:
        assert dlg.check()
        first = jobs[0]
        answer = {"format": first.req["format"], "rows": [dict(_page_row("x.ctg", "Old", 0, 1), _i=0)]}
        dlg._scope.set_project("FxOther")
        assert first.stopping and not dlg._helper.running()
        first.finished.emit(answer)
        assert dlg._rows == [] and panel.tree.topLevelItemCount() == 0
        # the include setting too
        assert dlg.check()
        second = jobs[1]
        dlg._scope.includes.toggle()
        second.finished.emit(answer)
        assert dlg._rows == []
    finally:
        dlg.close()


class _Obj:
    def __init__(self, an):
        self.an = an


class _Page:
    def __init__(self, ans):
        self.objects = [_Obj(a) for a in ans]


class _Doc:
    def __init__(self, ans):
        self.page = _Page(ans)


def _goto(fx_install, ans, row):
    _app()
    doc, went = _Doc(ans), []
    panel, dlg = _dialog(
        fx_install.project("FxMain"), open_page=lambda _p: doc, goto=lambda d, i, _row: went.append(i)
    )
    try:
        dlg.take({"rows": [row], "checked": 1, "pages": 1})
        pick(panel, 0)
        panel.go_to()
        return went, dlg._status.text()
    finally:
        dlg.close()


def test_go_to_finds_the_object_by_its_an(fx_install):
    row = _page_row(fx_install.page("FxGenies"), "FxGenies", 1, 2)
    # the object before it deleted, then the order changed
    assert _goto(fx_install, [2, 3], row)[0] == [0]
    assert _goto(fx_install, [3, 1, 2], row)[0] == [2]
    # a record and its part with one AN: the second of the two
    two = dict(row, index=2, an_at=1, an_count=2)
    assert _goto(fx_install, [4, 2, 2], two)[0] == [2]
    # gone, or more objects with its AN than when checked: check again
    for ans, r in (([1, 3], row), ([2, 2], row), ([2, 2, 2], two)):
        went, said = _goto(fx_install, ans, r)
        assert went == [] and "Check again" in said


def _stopped_replace(fx_install, jobs, answer):
    _app()
    pdir = fx_install.project("FxMain")
    panel, dlg = _dialog(pdir, renames={"FxOld": "FxNew"})
    dlg.take({"rows": [_page_row(fx_install.page("FxGenies"), "FxGenies", 3, 4)], "checked": 1})
    assert dlg.replace_references()
    (job,) = jobs
    assert "replacing" in dlg._helper.stop_button.toolTip().lower()
    assert not dlg._scope.isEnabled()  # (a replace runs on the project it was listed for)
    dlg._helper.stop_button.click()
    assert job.stopping
    job.finished.emit(dict(answer, stopped=True))
    return panel, dlg


def test_stop_during_replace_references_says_so(fx_install, jobs):
    for answer in ({"replaced": 0, "updated": []}, {"replaced": 1, "updated": ["FxGenies"]}):
        jobs.clear()
        panel, dlg = _stopped_replace(fx_install, jobs, answer)
        try:
            assert len(jobs) == 1  # (no check starts by itself)
            said = dlg._status.text()
            assert "Stopped before every page was changed." in said and "Check" in said
            assert "%d reference" % answer["replaced"] in said
            assert "checking" in dlg._helper.stop_button.toolTip().lower()
            assert dlg._scope.isEnabled()
        finally:
            dlg.close()


def test_go_to_follows_an_object_after_a_deletion_in_the_open_page(fx_install, monkeypatch):
    from test_check_project import _Engine, _plant

    from ctgedit.editing import EditableDocument
    from ctgedit.sim import client as C
    from ctgedit.workers import check_worker as CW

    an = _plant(fx_install, "FxGenies", 'PageDisplay("FxOld")')
    monkeypatch.setattr(C, "open_session", lambda d, **_k: _Engine())
    ans = CW.check({"projects": [fx_install.project("FxMain")], "engine": ""})
    (row,) = [r for r in ans["rows"] if r["code"] == "page" and r["name"] == "FxGenies"]
    doc = EditableDocument.open(fx_install.page("FxGenies"))
    assert doc.page.objects[row["index"]].an == an
    doc.delete_object(0)  # (a genie: its members go too)
    _app()
    went = []
    panel, dlg = _dialog(
        fx_install.project("FxMain"), open_page=lambda _p: doc, goto=lambda d, k, _row: went.append(k)
    )
    try:
        dlg.take({"rows": [row], "checked": 1, "pages": 1})
        pick(panel, 0)
        panel.go_to()
        (k,) = went
        assert k < row["index"] and doc.page.objects[k].an == an
    finally:
        dlg.close()
