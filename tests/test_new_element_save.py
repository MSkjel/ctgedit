"""A new library element never takes the place of another one unasked, and has one tab."""

import os

import pytest
from qtkit import app as _app

from ctgedit.format.element import LibraryFile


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
        w.asked.append((b.windowTitle(), b.text(), [x.text() for x in b.buttons()]))
        answer = w.answers.pop(0)
        next(x for x in b.buttons() if x.text() == answer).click()
        return 0

    monkeypatch.delenv("CTG_NO_MODAL_QUESTIONS", raising=False)  # (every box goes to ``box``)
    monkeypatch.setattr(QtWidgets.QMessageBox, "exec", box)
    monkeypatch.setattr(MainWindow, "_users_saved_prompt", lambda self, doc: None)
    yield w
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


def _objects(lib, name):
    from ctgedit.editing import ElementDocument

    return len(ElementDocument.open_element(lib, name).page.objects)


def _new(win, lib, name, objects=1, kind="symbol"):
    win._create_library_element(kind, lib, name)
    for k in range(objects):
        win.doc.create_object("ellipse", (20 * k, 10, 20 * k + 15, 40), None)
    return win.doc


def _stored_elsewhere(lib, name, objects):
    """Another program puts an element of that name into the library."""
    from ctgedit.editing import ElementDocument

    doc = ElementDocument.new_element(lib, name, "symbol")
    for k in range(objects):
        doc.create_object("ellipse", (20 * k, 10, 20 * k + 15, 40), None)
    doc.save()


def test_the_first_save_asks_before_it_replaces_an_element(win, lib):
    doc = _new(win, lib, "fx_fresh")
    _stored_elsewhere(lib, "fx_fresh", 4)
    win.answers = ["Cancel"]
    assert not win.save()
    title, text, buttons = win.asked[0]
    assert title == "Element Already Exists"
    assert text == "The library already has a symbol fxsym.fx_fresh."
    assert sorted(buttons) == ["Cancel", "Replace", "Save As…"]
    assert _objects(lib, "fx_fresh") == 4 and doc.dirty and doc.is_new
    win.answers = ["Replace"]
    assert win.save()
    assert _objects(lib, "fx_fresh") == 1 and not doc.dirty
    # (once saved here, the next save is an ordinary one)
    doc.create_object("rectangle", (10, 10, 60, 40), None)
    assert win.save() and len(win.asked) == 2


def test_the_element_it_replaces_is_an_earlier_version(win, lib):
    from ctgedit.infra import history

    _new(win, lib, "fx_fresh")
    _stored_elsewhere(lib, "fx_fresh", 4)
    win.answers = ["Replace"]
    assert win.save()
    (kept,) = history.list_versions(lib, "fx_fresh")
    assert _objects(kept.file, "fx_fresh") == 4


def test_save_as_keeps_both(win, lib, monkeypatch):
    doc = _new(win, lib, "fx_fresh")
    _stored_elsewhere(lib, "fx_fresh", 4)

    def save_as(self):
        return self._save_element_to(lib, "fx_other")

    monkeypatch.setattr(type(win), "_save_element_as", save_as)
    win.answers = ["Save As…"]
    assert win.save()
    assert _objects(lib, "fx_fresh") == 4 and _objects(lib, "fx_other") == 1 and not doc.dirty


def test_save_all_says_what_it_did_not_save(win, lib):
    doc = _new(win, lib, "fx_fresh")
    _stored_elsewhere(lib, "fx_fresh", 4)
    win.answers = ["Cancel"]
    errors = []
    assert not win._save_document(doc, errors)
    assert errors == ["fxsym.fx_fresh was not saved: there is a symbol of that name already."]


def test_a_name_that_is_free_is_not_asked_about(win, lib):
    _new(win, lib, "fx_fresh")
    _stored_elsewhere(lib, "fx_neighbour", 1)
    assert win.save() and not win.asked
    assert LibraryFile.open(lib).find("fx_fresh") is not None


@pytest.mark.parametrize(
    "kind, name, again", [("symbol", "fx_twice", "FX_Twice"), ("supergenie", "!fx_twice", "!fx_twice@SUPER")]
)
def test_a_new_element_that_is_open_is_shown(win, lib, kind, name, again):
    first = _new(win, lib, name, objects=2, kind=kind)
    _new(win, lib, "fx_between")
    win._create_library_element(kind, lib, again)
    assert win.doc is first and len(win._docs) == 2
    assert len(first.page.objects) == 2


def test_an_element_open_in_another_window_is_shown_there(win, lib):
    from ctgedit.ui.main_window import MainWindow

    first = _new(win, lib, "fx_twice")
    other = MainWindow()
    try:
        _new(win, lib, "fx_between")
        other._create_library_element("symbol", lib, "fx_twice")
        assert not other._docs and win.doc is first
    finally:
        if other in MainWindow.instances:
            MainWindow.instances.remove(other)
        other.hide()
