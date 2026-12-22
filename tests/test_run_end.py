"""A run in the background ends: it takes nothing from the user's hands, and a message with
Show Results tells how it went."""

import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qtkit import app as _app  # noqa: E402
from test_update_pages_chain import _fake_report  # noqa: E402


@pytest.fixture()
def win(fx_page):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1100, 750)
    w.show()
    w.open_document(fx_page("FxShapes"))
    QtTest.QTest.qWait(20)
    yield w
    if w.view.text_editing():
        w.view.take_text_edit()
    for e in w._docs:
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    QtTest.QTest.qWait(1)


@pytest.fixture()
def boxes(monkeypatch):
    """The result windows and boxes that open; none waits for a click."""
    from ctgedit.ui.jobs import run_results

    out = []
    monkeypatch.setattr(
        run_results.RunResultsDialog, "exec", lambda self: out.append(self.windowTitle()) or 0
    )
    monkeypatch.setattr(
        QtWidgets.QMessageBox, "exec", lambda self: out.append(self.text()) or QtWidgets.QMessageBox.Ok
    )
    return out


def _messages(win):
    from ctgedit.ui import notify

    return notify.centre(win).entries


def _type_on_the_canvas(win) -> int:
    t = win.doc.create_object("text", (60, 60, 200, 90), None, colour=0, text="hello")
    win._refresh()
    assert win.edit_text_in_place(t)
    return t


def _update_pages(win, monkeypatch, during):
    """Run Update Pages with ``during`` done by the user while its helpers work."""
    from ctgedit.ui.dialog import dialogs

    pdir = os.path.dirname(win.doc.path)

    class _Dlg:
        def __init__(self, *a, **k):
            pass

        def exec(self):
            return QtWidgets.QDialog.Accepted

        def options(self):
            return dict(
                templates=True, genies=True, symbols=True, backup=False, page_properties=False, chain=False
            )

        def projects(self):
            return [pdir]

    def helpers(job, parts=None):
        during()
        return _fake_report()

    monkeypatch.setattr(dialogs, "UpdatePagesDialog", _Dlg)
    monkeypatch.setattr(win, "_update_pages_in_worker", helpers)
    win._update_pages()


def test_update_pages_ends_after_the_text_being_typed(win, monkeypatch, boxes):
    seen = {}

    def later():
        # (the helpers have ended a while ago)
        seen["editing"] = win.view.text_editing()
        seen["refused"] = not win.close()
        win.view.text_edit_item().document().setPlainText("half typed")
        win.view.take_text_edit()

    def during():
        seen["text"] = _type_on_the_canvas(win)
        QtCore.QTimer.singleShot(500, win, later)

    _update_pages(win, monkeypatch, during)
    assert seen["editing"] and seen["refused"] and boxes == []
    assert not win.view.text_editing()


def test_update_pages_tells_its_result_in_a_message(win, monkeypatch, boxes):
    _update_pages(win, monkeypatch, lambda: None)
    assert boxes == []
    msg = _messages(win)[-1]
    assert msg.key == "run:Update Pages" and [a.label for a in msg.actions] == ["Show Results"]
    msg.actions[0].run()
    assert boxes == ["Update Pages"]


def test_compile_in_the_opened_results_compiles(win, monkeypatch):
    from ctgedit.ui.jobs import run_results

    monkeypatch.setattr(
        run_results.RunResultsDialog, "exec", lambda self: run_results.RunResultsDialog.COMPILE
    )
    compiled = []
    monkeypatch.setattr(win, "compile_project_command", lambda: compiled.append(1))
    _update_pages(win, monkeypatch, lambda: None)
    assert compiled == []
    _messages(win)[-1].actions[0].run()
    assert compiled == [1]


def test_a_pack_that_ends_opens_nothing(win, boxes, tmp_path):
    _type_on_the_canvas(win)
    win._database_packed(None, {"projects": []})
    assert _messages(win)[-1].key == "run:Pack Database"
    win._libraries_packed(None, {"files": 2, "saved": 10}, str(tmp_path))
    assert _messages(win)[-1].key == "run:Pack Libraries"
    assert [a.label for a in _messages(win)[-1].actions] == ["Show Results"]
    win._libraries_packed(None, {"error": "The disk is full.", "packed": []}, str(tmp_path))
    assert _messages(win)[-1].level == "error" and "The disk is full." in _messages(win)[-1].text
    assert boxes == [] and win.view.text_editing()


def test_replace_genie_asks_and_tells_after_the_text_being_typed(win, monkeypatch, boxes):
    from ctgedit.ui.dialog import replace_genie as RG
    from ctgedit.ui.jobs import helper_job

    class _Job(QtCore.QObject):
        finished = QtCore.Signal(dict)

        def start(self):
            QtCore.QTimer.singleShot(0, self, lambda: self.finished.emit({"pages": [], "elements": []}))
            return True

    monkeypatch.setattr(helper_job, "HelperJob", lambda parent, *a, **k: _Job(parent))
    done = []
    run = RG.ProjectReplaceRun(win, [], [("a", "b")], ("a", "c"), {}, "topleft")
    _type_on_the_canvas(win)
    assert run._run({}, "Finding", done.append)
    QtTest.QTest.qWait(400)
    assert done == [] and win.view.text_editing()
    win.view.take_text_edit()
    QtTest.QTest.qWait(400)
    assert len(done) == 1
    run._applied({"updated": ["P1", "P2"], "failed": ["P3: locked"]})
    msg = _messages(win)[-1]
    assert msg.level == "warning" and "on 2 pages" in msg.text and boxes == []
    msg.actions[0].run()
    assert len(boxes) == 1 and "P3: locked" in boxes[0]
