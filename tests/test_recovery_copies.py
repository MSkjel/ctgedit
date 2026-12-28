"""Recovery copies: what a restored one says of the disk, and how long it is kept."""

import os

import pytest
from faultkit import hold
from qtkit import app as _app

from ctgedit.format.fileio import find_ci
from ctgedit.infra import autosave


@pytest.fixture
def lib(fx_install):
    return os.path.join(fx_install.project("FxLib"), "fxsym.ctl")


@pytest.fixture
def win(monkeypatch):
    _app()
    from PySide6 import QtWidgets
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.asked, w.answers = [], []

    def box(b):
        w.asked.append((b.windowTitle(), b.text()))
        answer = w.answers.pop(0)
        next(x for x in b.buttons() if x.text().replace("&", "") == answer).click()
        return 0

    monkeypatch.delenv("CTG_NO_MODAL_QUESTIONS", raising=False)  # (every box goes to ``box``)
    monkeypatch.setattr(QtWidgets.QMessageBox, "exec", box)
    monkeypatch.setattr(MainWindow, "_users_saved_prompt", lambda self, doc: None)
    yield w
    w._table_waits = []
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


def _names(lib):
    from ctgedit.format.element import LibraryFile

    return LibraryFile.open(lib).element_names()


def _objects(lib, name):
    from ctgedit.editing import ElementDocument

    return len(ElementDocument.open_element(lib, name).page.objects)


def _add(doc, n=1):
    for k in range(n):
        doc.create_object("ellipse", (20 * k, 10, 20 * k + 15, 40), None)


def _crashed(doc, pid=999999):
    """The copy of ``doc`` as an editor that was killed left it."""
    snap = autosave.describe(doc)
    snap.pid, snap.started = pid, 1
    element = doc.element_name if snap.kind == "element" else ""
    snap.key = autosave.key_for(doc.path, element, pid=pid, started=1)
    return autosave.write(snap, doc.serialize())


def _offered_next_time(monkeypatch):
    """The copies the next start would offer if this process were killed now."""
    with monkeypatch.context() as m:
        m.setattr(autosave, "is_this_process", lambda *_a: False)
        m.setattr(autosave, "pid_alive", lambda *_a: False)
        return autosave.orphans()


def _page(path, colour):
    from ctgedit.editing import EditableDocument

    doc = EditableDocument.open(path)
    doc.set_page_background(colour)
    return doc


def _saved_by_another(lib, name, n):
    from ctgedit.editing import ElementDocument

    doc = ElementDocument.open_element(lib, name)
    _add(doc, n)
    doc.save()


def _row(snap):
    from ctgedit.ui.recovery import RecoveryDialog

    dlg = RecoveryDialog([snap])
    return dlg.list.item(0).text()


# --------------------------------------------------- an element saved again since
def test_an_element_saved_since_is_marked_and_not_replaced_unasked(win, lib):
    from ctgedit.editing import ElementDocument

    name = _names(lib)[0]
    n = _objects(lib, name)
    doc = ElementDocument.open_element(lib, name)
    _add(doc)
    snap = autosave.save_document(doc)
    assert not snap.changed_on_disk() and "has changed since" not in _row(snap)
    _saved_by_another(lib, name, 3)
    snap = autosave.read(snap.meta_path)
    assert snap.changed_on_disk()
    assert _row(snap).endswith("(the element in its library has changed since)")

    assert win.restore_recovered([snap]) == 1
    back = win.doc
    assert back.changed_on_disk() and back.dirty and len(back.page.objects) == n + 1
    # (a second crash: its copy still says so)
    assert autosave.describe(back).changed_on_disk()
    win.answers = ["Cancel"]
    assert not win.save()
    assert win.asked[0][0] == "Element Changed on Disk"
    assert _objects(lib, name) == n + 3
    win.answers = ["Overwrite"]
    assert win.save()
    assert _objects(lib, name) == n + 1 and not back.changed_on_disk()
    _add(back)
    assert win.save() and len(win.asked) == 2


def test_an_element_nobody_saved_since_is_not_asked_about(win, lib):
    from ctgedit.editing import ElementDocument

    first, other = _names(lib)[:2]
    doc = ElementDocument.open_element(lib, first)
    _add(doc)
    snap = autosave.save_document(doc)
    _saved_by_another(lib, other, 1)  # (its library file changed, this element did not)
    assert not snap.changed_on_disk()
    assert win.restore_recovered([snap]) == 1
    assert not win.doc.changed_on_disk() and win.save() and not win.asked


def test_a_new_element_whose_name_was_taken_since_is_marked(win, lib):
    from ctgedit.editing import ElementDocument

    doc = ElementDocument.new_element(lib, "fx_fresh", "symbol")
    _add(doc)
    snap = autosave.save_document(doc)
    assert not snap.changed_on_disk()
    other = ElementDocument.new_element(lib, "fx_fresh", "symbol")
    _add(other, 4)
    other.save()
    assert _row(snap).endswith("(the library has an element of that name now)")
    assert win.restore_recovered([snap]) == 1
    win.answers = ["Cancel"]
    assert not win.save() and win.asked[0][0] == "Element Already Exists"
    assert _objects(lib, "fx_fresh") == 4


def test_an_element_deleted_since_comes_back_as_a_new_one(win, lib):
    from ctgedit.editing import ElementDocument
    from ctgedit.format.element import LibraryFile, delete_library_element

    name = _names(lib)[0]
    doc = ElementDocument.open_element(lib, name)
    _add(doc)
    n = len(doc.page.objects)
    snap = autosave.save_document(doc)
    delete_library_element(lib, name)
    assert snap.changed_on_disk() and LibraryFile.open(lib).find(name) is None
    assert win.restore_recovered([snap]) == 1
    assert win.doc.is_new and win.save() and not win.asked
    assert _objects(lib, name) == n


def test_reload_takes_the_stored_element_as_the_baseline(lib):
    from ctgedit.editing import ElementDocument

    name = _names(lib)[0]
    doc = ElementDocument.open_element(lib, name)
    _add(doc)
    snap = autosave.save_document(doc)
    _saved_by_another(lib, name, 2)
    for take in ("adopt_disk_version", "reload_stored"):
        back = autosave.restore_document(snap)
        assert back.changed_on_disk() and back.baseline_block_sha1() == snap.base_sha1
        getattr(back, take)()
        assert not back.changed_on_disk()
        assert back.baseline_block_sha1() == back.stored_block_sha1()


# --------------------------------------------------- how long the copy is kept
@pytest.fixture
def page(fx_install):
    return fx_install.page("FxShapes")


@pytest.mark.parametrize("minutes", [2, 0])
def test_a_restored_page_has_a_copy_until_it_is_saved(win, page, monkeypatch, minutes):
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.recovery import controller

    app_settings().setValue("opt/autosave_minutes", minutes)
    old = _crashed(_page(page, 0x123456))
    assert win.restore_recovered(autosave.orphans()) == 1
    work = win.doc.serialize()
    assert autosave.orphans() == []  # (this run's own: another editor does not offer it)
    for _k in range(2):
        (snap,) = _offered_next_time(monkeypatch)
        assert snap.key != old.key and autosave.read_bytes(snap) == work
        controller().tick()
    assert win.save()
    assert autosave.snapshots() == []


def test_a_restored_page_that_is_discarded_leaves_no_copy(win, page):
    _crashed(_page(page, 0x123456))
    assert win.restore_recovered(autosave.orphans()) == 1
    assert len(autosave.snapshots()) == 1
    win.answers = ["Discard"]
    assert win._close_doc_tab(0)
    assert autosave.snapshots() == []


def test_a_restored_element_has_a_copy_until_it_is_saved(win, lib, monkeypatch):
    from ctgedit.editing import ElementDocument

    doc = ElementDocument.open_element(lib, _names(lib)[0])
    _add(doc)
    _crashed(doc)
    assert win.restore_recovered(autosave.orphans()) == 1
    (snap,) = _offered_next_time(monkeypatch)
    assert autosave.read_bytes(snap) == win.doc.serialize() and not snap.changed_on_disk()
    assert win.save()
    assert autosave.snapshots() == []


def test_the_old_copy_stays_while_no_new_one_can_be_written(win, page, monkeypatch):
    old = _crashed(_page(page, 0x123456))
    real = autosave.write

    def full(*_a):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(autosave, "write", full)
    assert win.restore_recovered(autosave.orphans()) == 1
    assert [s.key for s in autosave.snapshots()] == [old.key]
    monkeypatch.setattr(autosave, "write", real)
    from ctgedit.ui.recovery import controller

    controller().tick(force=True)
    (snap,) = autosave.snapshots()
    assert snap.key != old.key
    assert win.save() and autosave.snapshots() == []


def test_two_copies_of_one_page_keep_a_copy_each(win, page, monkeypatch):
    _crashed(_page(page, 0x123456), pid=999998)
    _crashed(_page(page, 0x654321), pid=999999)
    assert win.restore_recovered(autosave.orphans()) == 2
    docs = [e["doc"] for e in win._docs]
    assert len(docs) == 2

    def kept():
        return sorted(autosave.read_bytes(s) for s in _offered_next_time(monkeypatch))

    assert kept() == sorted(d.serialize() for d in docs)
    # discarding one leaves the other's
    win.answers = ["Discard"]
    assert win._close_doc_tab(1)
    assert kept() == [docs[0].serialize()]


def test_a_save_that_leaves_the_properties_keeps_their_copy(win, page, monkeypatch):
    """The page is saved, its Page Properties wait for a table in use: the copy holds them."""
    doc = _page(page, 0x123456)
    doc.set_page_record({"TITLE": "Kept"})
    _crashed(doc)
    assert win.restore_recovered(autosave.orphans()) == 1
    monkeypatch.setattr(type(win), "_ask_tables_again", lambda self, d: None)
    close = hold(find_ci(os.path.dirname(page), "pages.DBF"), share=1)
    try:
        win.save()
        assert win.doc.dirty
        (snap,) = _offered_next_time(monkeypatch)
        assert not snap.changed_on_disk()
        assert autosave.restore_document(snap).page_record_staged() == {"TITLE": "Kept"}
    finally:
        close()
    assert win.save() and not win.doc.dirty
    assert autosave.snapshots() == []
