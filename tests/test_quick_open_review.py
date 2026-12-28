"""Quick Open: the UI review's findings 58 to 61 (regex tags and objects, the popup on its
screen, Enter while the palette takes over)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from qtkit import lists_read, app as _app


def _pump(n=4):
    for _ in range(n):
        _app().processEvents()


def _key(widget, key, text=""):
    QtWidgets.QApplication.sendEvent(
        widget, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, key, QtCore.Qt.NoModifier, text)
    )


@pytest.fixture()
def win(fx_install):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1600, 1000)
    w.show()
    _pump()
    w.open_document(fx_install.page("FxShapes"))
    _pump()
    yield w
    q = getattr(w, "quick_open_popup", None)
    if q is not None:
        q._edit.set_regex(False)
        q.hide()
    w.palette_popup.hide()
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _pump()


def _popup(win, text=""):
    win.quick_open(prefill=text)
    _pump()
    lists_read(win.quick_open_popup)
    return win.quick_open_popup


def test_regex_finds_tags(win):
    from ctgedit.ui.dialog import quick_open as QO

    q = _popup(win)
    plain = {h.name for h in q.hits("t:FX")}
    assert len(plain) > 1
    q._edit.set_regex(True)
    assert {h.name for h in q.hits("t:FX")} == plain
    assert {h.name for h in q.hits("t:^FX")} == plain
    exact = [h.name for h in q.hits("t:^FX_LEVEL1$")]
    assert [n.upper() for n in exact] == ["FX_LEVEL1"]
    assert q.hits("t:^NoSuchTagZZ") == []
    # (a mixed search lists the tags after the pages, capped at the rows)
    mixed = q.hits("^FX_LEVEL1$|^FxShapes$")
    assert [h.kind for h in mixed] == ["page", "tag"]
    assert len(q.hits("t:.")) == QO.MAX_ROWS


def test_regex_finds_objects(win):
    q = _popup(win)
    q._edit.set_regex(True)
    assert [h.name for h in q.hits("@^FxLine$")] == ["FxLine"]
    assert {"FxLine", "FxMultiLine"} <= {h.name for h in q.hits("@Line$")}
    assert q.hits("@^NoSuchObject$") == []
    q._edit.setText("@[")
    _pump()
    assert "Not a regular expression" in q._list.rows()[0].text


def test_the_popup_stays_on_a_screen_left_of_the_primary(win, monkeypatch):
    from ctgedit.ui.dialog.quick_open import QuickOpen

    area = QtCore.QRect(-1280, 0, 1280, 400)
    monkeypatch.setattr(QuickOpen, "_screen_area", lambda self: area)
    q = win.quick_open_popup if getattr(win, "quick_open_popup", None) else _popup(win)
    q.hide()
    q.open_at(os.path.dirname(win.doc.path), QtCore.QPoint(-1330, 300), prefill="@")
    _pump()
    assert area.contains(q.geometry()), q.geometry()


def test_the_popup_fits_a_narrow_screen(win, monkeypatch):
    from ctgedit.ui.dialog.quick_open import QuickOpen

    area = QtCore.QRect(0, 0, 420, 300)
    monkeypatch.setattr(QuickOpen, "_screen_area", lambda self: area)
    q = _popup(win)
    q.hide()
    q.open_at(os.path.dirname(win.doc.path), QtCore.QPoint(-44, 250), prefill="@")
    _pump()
    assert area.contains(q.geometry()), q.geometry()
    assert not q._preview.isVisibleTo(q)


@pytest.mark.parametrize("prefix", [">", "?", "set:"])
def test_enter_before_the_palette_takes_over_runs_nothing(win, prefix):
    q = _popup(win, "@FxLine")
    assert q.current_hit() is not None
    chosen = []
    q.chosen.connect(lambda k, n, d: chosen.append(n))
    # (the text changes and Enter comes before the queued hand-over runs)
    q._edit.setText(prefix)
    assert q.current_hit() is None
    _key(q._edit, QtCore.Qt.Key_Return)
    _pump()
    assert chosen == []
    assert win.palette_popup.isVisible() and win.palette_popup._edit.text() == prefix


def test_the_scope_says_the_page_while_objects_are_searched(win):
    from ctgedit.ui.dialog.quick_open import SCOPE_LABEL

    q = win.quick_open_popup if getattr(win, "quick_open_popup", None) else _popup(win)
    q.open_at(os.path.dirname(win.doc.path), QtCore.QPoint(100, 100), prefill="@Fx")
    _pump()
    assert q._scope_btn.text() == "Objects on FxShapes" and not q._scope_btn.isEnabled()
    q._edit.setText("Fx")
    _pump()
    assert q._scope_btn.text() == SCOPE_LABEL[q._sources.scope] and q._scope_btn.isEnabled()
    q.hide()
