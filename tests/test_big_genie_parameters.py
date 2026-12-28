"""The parameters of a big genie are applied in the worker after the dialog's OK: they land on that
genie wherever it is by then, or on none, and count as unsaved changes until they do."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from test_canvas_select_ux import _close, _pump  # noqa: E402
from test_save_responsive import KEY, _quiet_chain, _spin_until  # noqa: E402,F401


@pytest.fixture()
def win(fx_install):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_install.page("FxShapes"))
    for n, y in (("A", 400), ("B", 500), ("C", 600)):
        w.doc.place_library_element(*KEY, "ctm", (100, y), {"Description": n})
    w.doc.save()
    w._refresh()
    w.show()
    _pump()
    yield w
    w._genie_job_runner().shutdown()
    _close(w)


def _values(doc):
    """{the genie's y: its Description} of the copies on the page."""
    out = {}
    for i, k in doc.genie_instances():
        if k[1].lower() == KEY[1]:
            out[round(doc.page.objects[i].geometry.y / 100) * 100] = dict(doc.genie_values(i))["Description"]
    return out


def _roots(doc):
    return [i for i, k in doc.genie_instances() if k[1].lower() == KEY[1]]


def _ok(win, i, value):
    """The OK of the genie's dialog, as it does for a big one."""
    win._genie_job_runner().submit_bindings(win.doc, i, {"Description": value}, "%s.%s" % KEY)


def _in_loop(fn):
    QtCore.QTimer.singleShot(0, fn)


def _waiting(win, monkeypatch):
    """The window's jobs, none started until the function returned is called."""
    jobs = win._genie_job_runner()
    start = jobs._start_more
    monkeypatch.setattr(jobs, "_start_more", lambda: None)

    def go():
        monkeypatch.setattr(jobs, "_start_more", start)
        jobs._start_more()

    return jobs, go


def _delete(win, i):
    win._set_selection([i])
    win._delete_command()


@pytest.fixture()
def said(monkeypatch):
    """The texts the window's notices showed."""
    from ctgedit.ui import notify as N

    out = []
    real = N.notify

    def notify(w, text, *a, **k):
        out.append(text)
        return real(w, text, *a, **k)

    monkeypatch.setattr(N, "notify", notify)
    return out


@pytest.mark.parametrize("when", ["queued", "running"])
def test_they_follow_the_genie_when_an_earlier_one_is_deleted(win, monkeypatch, when):
    a, b, _c = _roots(win.doc)
    before = _values(win.doc)
    if when == "queued":
        jobs, go = _waiting(win, monkeypatch)
        _ok(win, b, "NEW")
        _delete(win, a)
        _in_loop(go)
    else:
        jobs = win._genie_job_runner()

        def start():
            _ok(win, b, "NEW")
            _delete(win, a)

        _in_loop(start)
    assert _spin_until(lambda: "NEW" in _values(win.doc).values() and not jobs.busy())
    assert before == {400: "A", 500: "B", 600: "C"}
    assert _values(win.doc) == {500: "NEW", 600: "C"}


def test_they_are_dropped_with_a_message_when_the_genie_is_gone(win, monkeypatch, said):
    _a, b, _c = _roots(win.doc)
    jobs, go = _waiting(win, monkeypatch)
    _ok(win, b, "NEW")
    _delete(win, b)
    # (another copy, placed since, takes the free number of the one deleted)
    win.doc.place_library_element(*KEY, "ctm", (100, 700), {"Description": "D"})
    win._refresh()
    _in_loop(go)
    assert _spin_until(lambda: not jobs.busy())
    assert _values(win.doc) == {400: "A", 600: "C", 700: "D"}
    assert said[-1] == "fxgenie.fx_value was removed from the page, so its parameters were not applied."


def test_an_undo_of_the_delete_brings_them_back(win, monkeypatch):
    _a, b, _c = _roots(win.doc)
    _waiting(win, monkeypatch)
    _ok(win, b, "NEW")
    _delete(win, b)
    win.act_undo.trigger()
    win.act_save.trigger()
    assert _values(win.doc) == {400: "A", 500: "NEW", 600: "C"}


def test_the_last_of_several_oks_wins(win, monkeypatch):
    _a, b, _c = _roots(win.doc)
    jobs, go = _waiting(win, monkeypatch)
    for v in ("ONE", "TWO", "THREE"):
        _ok(win, b, v)
    _in_loop(go)
    assert _spin_until(lambda: not jobs.busy())
    assert _values(win.doc)[500] == "THREE"


# -- unsaved until they land ---------------------------------------------------------------------
def _on_disk(path):
    from ctgedit.editing import EditableDocument

    return _values(EditableDocument.open(path))


@pytest.mark.parametrize("save", ["save", "save all"])
def test_a_save_writes_them(win, monkeypatch, save):
    _waiting(win, monkeypatch)
    _ok(win, _roots(win.doc)[1], "NEW")
    assert not win.doc.dirty
    (win.act_save.trigger if save == "save" else win.save_all)()
    assert _on_disk(win.doc.path)[500] == "NEW" and not win.doc.dirty


def test_a_save_while_the_worker_computes_writes_them_once(win):
    jobs = win._genie_job_runner()

    def start():
        _ok(win, _roots(win.doc)[1], "NEW")
        assert jobs._jobs
        win.act_save.trigger()

    _in_loop(start)
    assert _spin_until(lambda: not jobs.busy() and not jobs._dead)
    assert _on_disk(win.doc.path)[500] == "NEW" and not win.doc.dirty
    assert [s.label for s in win.doc._undo][-1:] == ["genie parameters"]


@pytest.mark.parametrize("answer", ["save", "discard", "cancel"])
@pytest.mark.parametrize("close", ["tab", "window"])
def test_a_close_asks_about_them(win, monkeypatch, close, answer):
    from ctgedit.ui.messages import DISCARD, SAVE

    jobs, _go = _waiting(win, monkeypatch)
    doc = win.doc
    _ok(win, _roots(doc)[1], "NEW")
    asked = []

    def ask(d, pending, *_a):
        asked.append(win._pending_text(pending).strip())
        return {"save": SAVE, "discard": DISCARD}.get(answer)

    monkeypatch.setattr(win, "_ask_save_on_close", ask)
    if close == "tab":
        win.close_current_document()
    else:
        win.close()
    assert asked == ["Not applied yet: the parameters of fxgenie.fx_value."]
    assert _on_disk(doc.path)[500] == ("NEW" if answer == "save" else "B")
    if answer == "cancel":
        assert win.doc is doc and jobs.busy(doc)


def test_close_saved_keeps_the_page_open(win, monkeypatch):
    _waiting(win, monkeypatch)
    doc = win.doc
    _ok(win, _roots(doc)[1], "NEW")
    win.close_saved_tabs()
    assert win.doc is doc


def test_a_tab_moved_to_another_window_takes_them_along(win, monkeypatch):
    from ctgedit.ui.main_window import MainWindow

    _waiting(win, monkeypatch)
    doc = win.doc
    _ok(win, _roots(doc)[1], "NEW")
    other = MainWindow()
    try:
        win._move_entry_to(win._docs[0], other)
        assert other.doc is doc and _values(doc)[500] == "NEW" and doc.dirty
    finally:
        _close(other)


def test_revert_to_saved_asks_before_they_go(win, monkeypatch):
    _waiting(win, monkeypatch)
    doc = win.doc
    _ok(win, _roots(doc)[1], "NEW")
    asked = []
    monkeypatch.setattr(win, "_confirm", lambda title, *_a: asked.append(title))  # (Cancel)
    win.revert_document()
    assert asked == ["Revert to Saved"] and win.doc is doc


def test_they_land_when_the_worker_dies(win, said):
    """What was typed in the dialog is not lost: the job runs again in a new worker."""
    jobs = win._genie_job_runner()

    def start():
        _ok(win, _roots(win.doc)[1], "NEW")
        (job,) = jobs._jobs.values()
        job.worker.proc.kill()

    _in_loop(start)
    assert _spin_until(lambda: said and not jobs.busy())
    assert _values(win.doc)[500] == "NEW" and said[-1] == "Updated the parameters of %s.%s." % KEY
