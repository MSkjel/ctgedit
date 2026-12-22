"""Placing a genie again: the Paste Genie form starts from the last values (a tag's number
stepped), and Shift places with them without the form."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtWidgets  # noqa: E402
from qtkit import app as _app


def test_step_value():
    from ctgedit.ui.window.new_object_colours import step_value

    assert step_value("PUMP1") == "PUMP2"
    assert step_value("FX_PUMP09") == "FX_PUMP10"
    assert step_value("Tank_2_Level3") == "Tank_2_Level4"
    assert step_value("12") == "12"  # a plain number stays
    assert step_value("Pump") == "Pump" and step_value("") == ""


@pytest.fixture()
def win(fx_install):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_install.page("FxShapes"))
    yield w
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    QtWidgets.QApplication.processEvents()


def _bindings(win, idx):
    obj = win.doc.page.objects[idx]
    return {str(k).lower(): v for k, v in (obj.substitutions or {}).items()}


def test_paste_genie_prefills_and_shift_skips_the_form(win, monkeypatch):
    from ctgedit.ui.dialog import genie_dialogs as G
    from ctgedit.ui.window import new_object_colours as N

    shown = []

    def fake_exec(self):
        shown.append({k.lower(): v for k, v in self.values().items()})
        if len(shown) == 1:
            G._set_text(self.params_form.editor("Description"), "PUMP09")
        return QtWidgets.QDialog.Accepted

    monkeypatch.setattr(G.GeniePasteDialog, "exec", fake_exec)
    monkeypatch.setattr(N, "shift_held", lambda: False)
    a = win._place_library("fxgenie", "fx_value", "ctm", (100, 100))
    assert a is not None and _bindings(win, a)["description"] == "PUMP09"
    b = win._place_library("fxgenie", "fx_value", "ctm", (100, 200))
    assert shown[1]["description"] == "PUMP10"  # the last value, stepped
    assert _bindings(win, b)["description"] == "PUMP10"
    monkeypatch.setattr(N, "shift_held", lambda: True)
    c = win._place_library("fxgenie", "fx_value", "ctm", (100, 300))
    assert len(shown) == 2  # no form
    assert _bindings(win, c)["description"] == "PUMP11"


def test_paste_genie_places_a_series(win, monkeypatch):
    from ctgedit.ui.dialog import genie_dialogs as G
    from ctgedit.ui.window import new_object_colours as N

    seen = []

    def fake_exec(self):
        assert not self.step_field.isEnabled()  # (one copy: nothing to step)
        G._set_text(self.params_form.editor("Description"), "PUMP09")
        self.copies_field.setValue(4)
        self.step_field.setValue(2)
        self.across_field.setValue(0)
        self.down_field.setValue(50)
        seen.append([(r.left(), r.top()) for r in win.view._place_copies])
        return QtWidgets.QDialog.Accepted

    monkeypatch.setattr(G.GeniePasteDialog, "exec", fake_exec)
    monkeypatch.setattr(N, "shift_held", lambda: False)
    doc = win.doc
    before, steps = len(doc.page.objects), len(doc._undo)
    win._place_library("fxgenie", "fx_value", "ctm", (100, 100))
    top = seen[0][0][1]
    assert [y - top for _x, y in seen[0]] == [0, 50, 100, 150]  # the outlines, before it is placed
    assert win.view._place_copies == []
    assert len(doc._undo) == steps + 1
    placed = list(win._sel)
    assert [_bindings(win, i)["description"] for i in placed] == ["PUMP09", "PUMP11", "PUMP13", "PUMP15"]
    tops = [doc.page.objects[i].geometry.y for i in placed]
    assert [t - tops[0] for t in tops] == [0, 50, 100, 150]
    assert N.next_genie_values("fxgenie.fx_value", {})["Description"] == "PUMP16"
    doc.undo()
    assert len(doc.page.objects) == before
