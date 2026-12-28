"""Captions with an @( ) label: they are stored as typed, and every editor of a caption starts from
the stored text, whatever View > Labels shows."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_canvas_select_ux import _close, _pump  # noqa: E402

#: FxTextKinds' text "@(Fx Start)", and its caption in the language Fxlandic
TEXT, LABEL, LANDIC, SHOWN = 3, "@(Fx Start)", "Fxlandic(Fxland)", "Fx Anfang"


@pytest.fixture()
def win(fx_install):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_install.page("FxTextKinds"))
    w.resize(1400, 1000)
    w.show()
    w.activateWindow()
    w.dock_props.show()
    w.dock_props.raise_()
    _pump()
    yield w
    _close(w)


def _button(win):
    i = win.doc.create_object("button", rect=(20, 480, 120, 510), text=LABEL)
    win._refresh()
    return i


def _type_on_page(win, i, end):
    assert win.edit_text_in_place(i)
    QTest.keyClick(win.view, QtCore.Qt.Key_End, QtCore.Qt.ControlModifier)
    QTest.keyClicks(win.view, end)
    QTest.keyClick(win.view, QtCore.Qt.Key_Return, QtCore.Qt.ControlModifier)


def _type_in_panel(win, i, end):
    win._set_selection([i])
    _pump()
    f = next(
        w for w in win.props.widget().findChildren(QtWidgets.QWidget) if w.property("propKey") == "caption"
    )
    f.setFocus()
    QTest.keyClick(f, QtCore.Qt.Key_End, QtCore.Qt.ControlModifier)
    QTest.keyClicks(f, end)
    win.view.setFocus()


def _type_in_sheet(win, i, end):
    from ctgedit.ui.objprops import ObjectPropertiesDialog

    dlg = ObjectPropertiesDialog(win.doc, i)
    dlg._ed_caption.setText(dlg._ed_caption.text() + end)
    dlg.apply()
    dlg.deleteLater()


EDITORS = {"on the page": _type_on_page, "panel": _type_in_panel, "sheet": _type_in_sheet}


@pytest.mark.parametrize("mode", ["literal", "native", LANDIC])
@pytest.mark.parametrize("kind", ["text", "button"])
@pytest.mark.parametrize("where", list(EDITORS))
def test_a_small_edit_keeps_the_source_label(win, where, kind, mode):
    i = TEXT if kind == "text" else _button(win)
    win._set_label_mode(mode)
    _pump()
    assert win.doc.page.objects[i].style.text == {"literal": LABEL, "native": "Fx Start", LANDIC: SHOWN}[mode]
    EDITORS[where](win, i, " 1")
    _pump()
    stored = win.doc.object_properties(i)["TXT_OFF" if kind == "text" else "TEXT"]
    assert stored == LABEL + " 1"


@pytest.mark.parametrize("typed", ["Fx Start", "Pump @(Fx Start)", "@(Fx Start) @(Fx Stop)"])
def test_a_caption_typed_over_a_label_is_stored_as_typed(win, typed):
    win._set_selection([TEXT])
    _pump()
    f = next(
        w for w in win.props.widget().findChildren(QtWidgets.QWidget) if w.property("propKey") == "caption"
    )
    f.setFocus()
    f.selectAll()
    QTest.keyClicks(f, typed)
    win.view.setFocus()
    _pump()
    assert win.doc.text_caption(TEXT) == typed
    assert win.doc.object_properties(TEXT)["TXT_OFF"] == typed


@pytest.mark.parametrize("mode", ["literal", "native", LANDIC])
def test_a_label_that_is_not_edited_stays_as_it_is(win, mode):
    from ctgedit.format import writer

    win._set_label_mode(mode)
    _pump()
    before = writer.object_payload(win.doc.parsed.page.objects[TEXT])
    for edit in EDITORS.values():
        edit(win, TEXT, "")
    _pump()
    assert writer.object_payload(win.doc.parsed.page.objects[TEXT]) == before
    assert not win.doc.dirty


def test_a_template_text_takes_a_caption_as_typed(fx_install):
    """A text of the page template has no caption of its own: the text and the strings that end
    its record are written."""
    from ctgedit.editing import EditableDocument
    from ctgedit.format import geometry as G
    from ctgedit.format import writer

    doc = EditableDocument.open(fx_install.page("FxGenies"))
    objs = doc.parsed.page.objects
    po = next(o for o in objs if o.type_code == 0x05 and o.text_exprs and G.parse_text_tail(o) is None)
    for typed in ("@(Fx Menu) 1", "Menu", "@(Fx Menu)"):
        assert writer.set_object_text(po, typed)
        assert po.raw_properties()["TXT_OFF"] == typed
        assert po.body_raw.endswith(writer.text_string_section(po, ""))
