"""Placing a genie again: the Paste Genie form starts from the last values (the number of its
tag and labels one higher), and Shift places with them without the form."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtWidgets  # noqa: E402
from qtkit import app as _app


@pytest.mark.parametrize(
    "values, stepped",
    [
        ({"Tag": "P201_RUN", "Label": "P-201"}, {"Tag": "P202_RUN", "Label": "P-202"}),
        ({"Tag": "L2_P201_RUN", "Label": "P-201"}, {"Tag": "L2_P202_RUN", "Label": "P-202"}),
        ({"Tag": "Tag3"}, {"Tag": "Tag4"}),
        ({"Tag": "P009", "Label": "Pump 9"}, {"Tag": "P010", "Label": "Pump 10"}),
        ({"Tag": "Tank_2_Level3"}, {"Tag": "Tank_2_Level4"}),
        # another number stays
        (
            {"Tag": "P201_RUN", "Label": "P-201", "Line": "Line 2"},
            {"Tag": "P202_RUN", "Label": "P-202"},
        ),
        # defaults, references, expressions and numbers stay
        ({"Size": "HD1080"}, {}),
        ({"State": "lib.state1"}, {}),
        ({"Scale": "A*10"}, {}),
        ({"When": "PUMP1 > 5"}, {}),
        ({"Limit": "1E5"}, {}),
        ({"Limit": "12"}, {}),
        ({"Tag": "Pump", "Label": ""}, {}),
        ({"Tag": "P201", "Size": "HD1080", "When": "P201 > 5"}, {"Tag": "P202"}),
        # picked from a list
        ({"Kind": "Type2", "Tag": "P2"}, {"Tag": "P3"}),
    ],
)
def test_the_number_the_typed_names_share_goes_one_higher(values, stepped):
    from ctgedit.features.genie_steps import stepped_values

    defaults = {"Size": "HD1080", "State": "", "Tag": "PUMP1"}
    assert stepped_values(values, defaults, chosen=["kind"]) == stepped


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

    shown, marked = [], []

    def _marked(w):
        return bool(getattr(w, "edit", w).property("ctgStepped"))

    def fake_exec(self):
        shown.append({k.lower(): v for k, v in self.values().items()})
        marked.append([k for k, (_g, w) in self.params_form.editors.items() if _marked(w)])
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
    assert marked == [[], ["Description"]]  # (the form shows which value went up)
    monkeypatch.setattr(N, "shift_held", lambda: True)
    c = win._place_library("fxgenie", "fx_value", "ctm", (100, 300))
    assert len(shown) == 2  # no form
    assert _bindings(win, c)["description"] == "PUMP11"
    assert "Description PUMP11" in win.statusBar().currentMessage()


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
    assert N.next_genie_values("fxgenie.fx_value", {})[0]["Description"] == "PUMP16"
    doc.undo()
    assert len(doc.page.objects) == before


def test_a_series_counts_the_shared_number_and_leaves_defaults_alone():
    from ctgedit.features.genie_steps import series_values

    decl = {"Tag": "", "Label": "", "Mode": "MODE1"}
    first = {"Tag": "P201_RUN", "Label": "P-201", "Mode": "MODE1"}
    got = series_values(first, 3, 2, decl)
    assert [v["Tag"] for v in got] == ["P201_RUN", "P203_RUN", "P205_RUN"]
    assert [v["Label"] for v in got] == ["P-201", "P-203", "P-205"]
    assert {v["Mode"] for v in got} == {"MODE1"}
    # with nothing typed, the default is what the series counts
    assert [v["Mode"] for v in series_values(decl, 2, 1, decl)] == ["MODE1", "MODE2"]
