"""A save whose project tables another program holds: the page is saved, the box offers to try
again, nothing says the save went well, and the tables are written once they are free."""

import os

import pytest
from faultkit import hold
from qtkit import app as _app

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows share modes")
SENTENCE = "The page is saved, but %s is in use by another program, so a compile would not see the changes."


@pytest.fixture
def win(fx_page, monkeypatch):
    _app()
    from ctgedit.ui import messages
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_page("FxShapes"))
    w.save()
    w.asked, w.answers = [], []

    def box(b):
        w.asked.append((b.text(), [x.text() for x in b.buttons()]))
        answer = w.answers.pop(0)
        next(x for x in b.buttons() if x.text() == answer).click()

    monkeypatch.setattr(messages, "_exec_box", box)
    yield w
    w._table_waits = []
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


def _table(win, name):
    from ctgedit.format.fileio import find_ci

    return find_ci(os.path.dirname(win.doc.path), name)


def _rows(win):
    """What the page's rows say of its objects."""
    from ctgedit.format.dbf import Dbf

    with Dbf(_table(win, "pgdynobj.DBF"), writable=False) as t:
        return [t.decode(r) for r in map(t.read, range(t.nrec)) if r[:1] != b"*" and b"FX_WAITS" in r]


def _title(win):
    from ctgedit.io.project import Project

    return Project(os.path.dirname(win.doc.path)).page_record("FxShapes")["TITLE"]


def _edit(win):
    i = win.doc.create_object("rectangle", (20, 20, 60, 50), None)
    win.doc.ensure_property(i, "VISIBLE", "FX_WAITS")


def _last(win):
    from ctgedit.ui.notify import centre

    return centre(win).entries[-1]


def test_close_leaves_a_warning_and_the_tables_follow(win):
    from ctgedit.io import pendingrows

    _edit(win)
    close = hold(_table(win, "pgdynobj.DBF"), share=1)
    try:
        win.answers = ["Close"]
        assert win.save()
        assert win.asked == [(SENTENCE % "pgdynobj.DBF", ["Try Again", "Close"])]
        said = _last(win)
        assert said.level == "warning" and "pgdynobj.DBF is in use by another program" in said.text
        assert not win.doc.dirty and win._table_timer.isActive()
        win._try_tables()
        assert not _rows(win) and pendingrows.marked(win.doc.path)
    finally:
        close()
    win._try_tables()
    assert _rows(win) and not pendingrows.marked(win.doc.path)
    assert _last(win).level == "success" and "FxShapes" in _last(win).text
    assert not win._table_timer.isActive() and not win.doc.save_warning


def test_try_again_writes_them_at_once(win, monkeypatch):
    from ctgedit.ui import messages

    _edit(win)
    close = hold(_table(win, "pgdynobj.DBF"), share=1)
    first = messages._exec_box

    def box(b):
        if win.asked:
            close()  # (the other program lets go)
        first(b)

    monkeypatch.setattr(messages, "_exec_box", box)
    win.answers = ["Try Again", "Try Again"]
    assert win.save()
    assert len(win.asked) == 2 and _rows(win)
    assert _last(win).level == "success"
    assert not getattr(win, "_table_waits", None)


def test_page_properties_wait_for_pages_dbf(win):
    before = _title(win)
    win.doc.set_page_record({"TITLE": "Waits"})
    close = hold(_table(win, "pages.DBF"), share=1)
    try:
        win.answers = ["Close"]
        assert win.save()
        assert win.asked[0][0] == SENTENCE % "pages.DBF"
        assert win.doc.dirty and _title(win) == before
    finally:
        close()
    win._try_tables()
    assert _title(win) == "Waits" and not win.doc.dirty
    assert _last(win).level == "success"


def test_properties_changed_since_the_save_are_not_written(win):
    before = _title(win)
    win.doc.set_page_record({"TITLE": "Waits"})
    close = hold(_table(win, "pages.DBF"), share=1)
    try:
        win.answers = ["Close"]
        win.save()
    finally:
        close()
    win.doc.set_page_record({"TITLE": "Not saved yet"})
    win._try_tables()
    assert _title(win) == before and win.doc.dirty
    win.save()
    assert _title(win) == "Not saved yet" and not win.doc.dirty


def test_save_all_does_not_end_with_a_tick(win, monkeypatch):
    boxes = []
    monkeypatch.setattr("ctgedit.ui.messages.list_box", lambda *a, **k: boxes.append(a[3]))
    _edit(win)
    close = hold(_table(win, "pgdynobj.DBF"), share=1)
    try:
        win.save_all()
        assert _last(win).level == "warning"
        assert boxes == [["Saved, with a problem: FxShapes.ctg: " + SENTENCE % "pgdynobj.DBF"]]
    finally:
        close()
    win._try_tables()
    assert _rows(win)


def test_a_read_only_table_is_called_that(win):
    _edit(win)
    path = _table(win, "pgdynobj.DBF")
    os.chmod(path, 0o444)
    try:
        win.answers = ["Close"]
        win.save()
        assert "but pgdynobj.DBF is read-only, so" in win.asked[0][0]
    finally:
        os.chmod(path, 0o666)
