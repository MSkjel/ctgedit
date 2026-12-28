"""Two editor windows: what one of them does with a page that is open in the other."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtWidgets  # noqa: E402
from test_canvas_select_ux import _close, _pump  # noqa: E402
from test_typing_holds_updates import _type  # noqa: E402


@pytest.fixture()
def two(fx_install):
    """(window 1 on FxButtons, window 2 on FxShapes)."""
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from ctgedit.ui.main_window import MainWindow

    wins = MainWindow(), MainWindow()
    for w, page in zip(wins, ("FxButtons", "FxShapes")):
        w.open_document(fx_install.page(page))
        w.show()
    _pump()
    yield wins
    for w in wins:
        if any(w is x for x in MainWindow.instances):
            _close(w)


def _text_of(doc):
    return next(i for i, o in enumerate(doc.page.objects) if o.style.text == "Fx text")


def _wait(done, tries=600):
    for _ in range(tries):
        if done():
            return
        _pump(1)
        QtWidgets.QApplication.instance().thread().msleep(50)
    raise AssertionError("it did not end")


@pytest.fixture()
def replace(two, monkeypatch):
    monkeypatch.setattr("ctgedit.ui.messages.confirm", lambda *a, **k: True)
    dlg = two[0]._find_dialog(True)
    dlg._ed_find.setText("Fx text")
    dlg._ed_repl.setText("New text")
    dlg._rb_project.setChecked(True)
    dlg._cb_includes.setChecked(False)
    yield dlg
    dlg.done(0)


def test_replace_all_changes_a_page_open_in_the_other_window_there(two, replace):
    win1, win2 = two
    doc = win2.doc
    doc.create_object("rectangle", rect=(0, 0, 9, 9))  # (not saved)
    win2._refresh()
    with open(doc.path, "rb") as fh:
        before = fh.read()
    i = _text_of(doc)
    replace.replace_all()
    _wait(lambda: not replace._replacing)
    with open(doc.path, "rb") as fh:
        assert fh.read() == before
    assert doc.page.objects[i].style.text == "New text"
    assert win2.scene.shown == (doc, doc.derive_serial, doc.touch_serial)  # (drawn)
    replace.undo_replace_all()
    assert doc.page.objects[i].style.text == "Fx text"


def test_a_match_on_a_page_open_in_the_other_window_is_shown_there(two, replace):
    win1, win2 = two
    replace._rb_all.setChecked(True)
    replace.find_all()
    assert [h.doc for h in replace.hits()] == [win2.doc]
    assert replace._go(0)
    assert win2._sel == [_text_of(win2.doc)]
    assert len(win1._docs) == 1 and "closed" not in win1.statusBar().currentMessage()


def test_the_page_history_acts_in_the_window_its_page_moved_to(two):
    win1, win2 = two
    doc = win1.doc
    n = len(doc.page.objects)
    doc.create_object("rectangle", rect=(0, 0, 9, 9))
    win1._refresh()
    assert win1.save()
    win1.page_history()
    dlg = win1._modeless_for("pagehistory")
    win1._move_entry_to(win1._docs[0], win2)
    dlg.tree.setCurrentItem(dlg.tree.topLevelItem(dlg.tree.topLevelItemCount() - 1))
    dlg.btn_restore.click()
    assert not win1._docs and win2.doc is doc
    assert len(doc.page.objects) == n
    assert win2.scene.shown == (doc, doc.derive_serial, doc.touch_serial)


def test_save_all_saves_what_is_typed_in_the_other_window(two):
    win1, win2 = two
    doc = win2.doc
    win2._set_selection([_text_of(doc)])
    _pump()
    _type(win2, "Typed")
    win1.activateWindow()
    _pump()
    assert not doc.dirty
    win1.act_save_all.trigger()
    from ctgedit.editing import EditableDocument

    assert "Typed" in [o.style.text for o in EditableDocument.open(doc.path).page.objects]
