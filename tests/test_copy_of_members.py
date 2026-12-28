"""A copy of an object picked inside a genie or the page template (Objects panel): the page's
copy of it holds no art, so the genie is copied whole and the template's object with the art the
template holds."""

import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtWidgets  # noqa: E402
from qtkit import app as _app  # noqa: E402

from ctgedit.editing import EditableDocument, ElementDocument  # noqa: E402
from ctgedit.format import integrity  # noqa: E402
from ctgedit.format import template_place as TP  # noqa: E402
from ctgedit.format.page import parse_ctg_bytes  # noqa: E402


@pytest.fixture()
def blank(fx_install):
    d = EditableDocument.open(fx_install.page("FxShapes"))
    d.delete_objects(range(len(d.page.objects)))
    return d


def _text(d, text):
    return next(i for i, o in enumerate(d.page.objects) if o.style.text == text)


def _font(d, i):
    s = d.page.objects[i].style
    return s.text, s.font, s.font_size, s.text_colour


def test_a_member_of_a_genie_takes_the_genie_along(fx_install, blank):
    src = EditableDocument.open(fx_install.page("FxGenies"))
    i = _text(src, "Pump 1")
    root = src.page.objects[i].parent
    new = blank.paste_payload(src.copy_payload([i]))
    assert len(new) == len(src.subtree(root))
    assert blank.genie_link(new[0])[:2] == src.genie_link(root)[:2]
    assert _font(blank, _text(blank, "Pump 1")) == _font(src, i)
    data = blank.serialize()
    assert not integrity.problems(parse_ctg_bytes(data), len(data))


def test_an_object_of_the_template_is_copied_as_it_shows(fx_install, blank):
    src = EditableDocument.open(fx_install.page("FxHd1080"))
    i = _text(src, "FxTitle")
    assert _font(src, i)[1:3] == ("Arial", 11)
    (new,) = blank.paste_payload(src.copy_payload([i]))
    assert _font(blank, new) == _font(src, i)
    again = EditableDocument.from_bytes(blank.serialize(), blank.path)
    assert _font(again, new) == _font(src, i)


def test_an_object_of_a_template_that_is_not_there_is_not_copied(fx_install, tmp_path):
    src = EditableDocument.open(fx_install.page("FxHd1080"))
    i = _text(src, "FxTitle")
    lib = src.library_path("fx_hd", "normal@HD1080", "ctt")
    os.remove(lib)
    src = EditableDocument.open(src.path)
    with pytest.raises(ValueError, match="was not found"):
        src.copy_payload([i])


@pytest.fixture
def win(fx_install):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_install.page("FxHd1080"))
    yield w
    for e in w._docs:
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _app().processEvents()


def test_copy_to_library_of_a_template_object_leaves_the_template(win, monkeypatch):
    """It was the whole template that the new genie took the place of."""
    from ctgedit.ui.dialog import library_dialogs

    def pick(dlg):
        dlg.library.set_text("fxnew.ctm")
        dlg._ed_elem.setText("title")
        dlg.accept()
        return QtWidgets.QDialog.Accepted

    monkeypatch.setattr(library_dialogs.CopyToLibraryDialog, "exec", pick)
    doc = win.doc
    i = _text(doc, "FxTitle")
    before = doc.serialize()
    win._sel = [i]
    win._copy_to_library()
    assert doc.serialize() == before and len(TP.template_roots(doc.parsed.page.objects)) == 1
    lib = os.path.join(os.path.dirname(doc.path), "fxnew.ctm")
    el = ElementDocument.open_element(lib, "title")
    assert _font(el, _text(el, "FxTitle")) == _font(doc, i)


def test_copy_of_a_template_object_in_the_window(win):
    win._sel = [_text(win.doc, "FxTitle")]
    win.copy_selected()
    from ctgedit.ui.window.node_editing import CLIPBOARD_MIME

    data = QtWidgets.QApplication.clipboard().mimeData().data(CLIPBOARD_MIME)
    assert len(json.loads(bytes(data))["ctgedit_objects"]) == 1
