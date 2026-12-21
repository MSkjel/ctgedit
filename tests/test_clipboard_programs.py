"""The clipboard and other programs: text pastes as text objects, and copied objects go out as
a picture, with ctgedit's own data only under its own type."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from test_canvas_select_ux import _close, _open  # noqa: E402

from ctgedit.editing import CLIPBOARD_MIME  # noqa: E402


@pytest.fixture()
def win(tmp_path, fx_page):
    w = _open(tmp_path, fx_page("FxTplBlank"))
    yield w
    QtWidgets.QApplication.clipboard().clear()
    _close(w)


def _put(text, image=None):
    mime = QtCore.QMimeData()
    mime.setText(text)
    if image is not None:
        mime.setImageData(image)
    QtWidgets.QApplication.clipboard().setMimeData(mime)


def _texts(w):
    return [w.doc.page.objects[i].style.text for i in w._sel]


def _steps(w):
    return len(w.doc._undo)


def test_text_pastes_as_one_text_object_a_line_in_one_step(win):
    n, steps = len(win.doc.page.objects), _steps(win)
    _put("Pump 1\r\nPump 2\tOn\r\n\r\n  \r\nPump 3\r\n")
    win.act_paste.trigger()
    assert _texts(win) == ["Pump 1", "Pump 2 On", "Pump 3"]
    assert len(win.doc.page.objects) == n + 3 and _steps(win) == steps + 1
    boxes = [win.doc.unit_box(i) for i in win._sel]
    assert len({b[0] for b in boxes}) == 1
    assert boxes[0][3] <= boxes[1][1] + 1 and boxes[1][3] <= boxes[2][1] + 1
    win.act_undo.trigger()
    assert len(win.doc.page.objects) == n


def test_text_wins_over_the_picture_a_spreadsheet_adds(win):
    img = QtGui.QImage(20, 10, QtGui.QImage.Format_RGB32)
    img.fill(0)
    _put("Level", img)
    win.act_paste.trigger()
    assert _texts(win) == ["Level"]


def test_text_the_page_cannot_store_is_said_and_places_nothing(win, monkeypatch):
    from ctgedit.ui.window import import_commands

    said = []
    monkeypatch.setattr(import_commands, "warn", lambda _w, _t, text: said.append(text))
    n = len(win.doc.page.objects)
    _put("Good\n\U0001f600 bad")
    win.act_paste.trigger()
    assert len(win.doc.page.objects) == n and len(said) == 1


def test_a_long_text_asks_first(win, monkeypatch):
    from ctgedit.ui import messages

    asked = []
    monkeypatch.setattr(messages, "confirm", lambda *a, **k: asked.append(a[2]) or False)
    n = len(win.doc.page.objects)
    _put("\n".join("row %d" % k for k in range(win.PASTE_LINES_ASK + 1)))
    win.act_paste.trigger()
    assert len(win.doc.page.objects) == n and len(asked) == 1


def test_nothing_to_paste_is_said(win):
    QtWidgets.QApplication.clipboard().clear()
    win.act_paste.trigger()
    assert "Nothing on the clipboard" in win.statusBar().currentMessage()


def test_copied_objects_go_out_as_a_picture_and_never_as_text(win):
    i = win.doc.create_object("rectangle", (100, 420, 160, 460), None, colour=0x3366CC)
    win._refresh()
    win._set_selection([i])
    win.act_copy.trigger()
    mime = QtWidgets.QApplication.clipboard().mimeData()
    assert mime.hasFormat(CLIPBOARD_MIME) and mime.hasImage() and not mime.hasText()
    img = mime.imageData()
    left, top, right, bottom = win.doc.selection_extent([i], bounds=True)
    assert (img.width(), img.height()) == (right - left, bottom - top)
    assert not img.hasAlphaChannel()
    # pasted here, the copy is the objects
    n = len(win.doc.page.objects)
    win.act_paste.trigger()
    assert len(win.doc.page.objects) == n + 1
    assert win.doc.page.objects[win._sel[0]].kind.value == "rectangle"


def test_paste_special_offers_the_text(win, monkeypatch):
    from ctgedit.ui.dialog import dialogs

    offered = []

    class Dialog:
        def __init__(self, formats, _parent):
            offered.extend(formats)

        def exec(self):
            return QtWidgets.QDialog.Accepted

        def choice(self):
            return offered.index(win.PASTE_TEXT)

    monkeypatch.setattr(dialogs, "PasteSpecialDialog", Dialog)
    _put("Valve")
    win.act_paste_special.trigger()
    assert _texts(win) == ["Valve"]
