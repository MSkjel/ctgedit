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
        # a dotted name counts on its last number, whatever its levels hold
        ({"Equipment": "Site1.Line2.PMP01"}, {"Equipment": "Site1.Line2.PMP02"}),
        (
            {"Equipment": "Site.Line2.PMP01", "Label": "L2", "Note": "P-01"},
            {"Equipment": "Site.Line2.PMP02", "Note": "P-02"},
        ),
        ({"Tag": "Site.PMP09.Speed"}, {"Tag": "Site.PMP10.Speed"}),
        # defaults, expressions and numbers stay
        ({"Size": "HD1080"}, {}),
        ({"Limit": "3.5 bar"}, {}),
        ({"Limit": "3.5"}, {}),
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


PUMP = "FxCo.FxSite.Line1.FXPMP"


@pytest.fixture()
def pumps(fx_install, win, monkeypatch):
    """Two copies of an equipment genie, placed on a blank page through the real form: the
    window and what the form's keys did (where the focus was)."""
    from PySide6 import QtCore, QtTest

    from ctgedit.ui.dialog import genie_dialogs as G
    from ctgedit.ui.window import new_object_colours as N

    seen = []

    def use(self):
        self.show()
        self.activateWindow()
        QtWidgets.QApplication.processEvents()
        edit = self.params_form.editor("Equipment").edit
        seen.append(QtWidgets.QApplication.focusWidget() is edit)
        QtTest.QTest.keyClicks(QtWidgets.QApplication.focusWidget(), PUMP + "1")
        edit.completer().popup().hide()
        self.copies_field.setFocus()
        self.copies_field.selectAll()
        QtTest.QTest.keyClicks(self.copies_field, "2")
        QtTest.QTest.keyClick(self.copies_field, QtCore.Qt.Key_Tab)
        seen.append(self.step_field.hasFocus())
        self.hide()
        return QtWidgets.QDialog.Accepted

    monkeypatch.setattr(G.GeniePasteDialog, "exec", use)
    monkeypatch.setattr(N, "shift_held", lambda: False)
    win.open_document(fx_install.page("FxSaBlank", "FxSa"))
    win._place_library("fxparts", "fx_alarm", "ctm", (100, 100))
    return win, seen


def test_the_form_opens_in_its_first_field_and_tab_goes_from_copies_to_step(pumps):
    assert pumps[1] == [True, True]


def test_copies_of_an_equipment_genie_count_and_name_the_unknown_one(pumps):
    win, _seen = pumps
    assert [_bindings(win, i)["equipment"] for i in win._sel] == [PUMP + "1", PUMP + "2"]
    assert win.statusBar().currentMessage().endswith("Not in the project: %s2." % PUMP)


def test_the_inputs_table_counts_equipment_and_enter_goes_down(pumps):
    from PySide6 import QtCore, QtTest

    from ctgedit.ui.dialog.inputs_table import InputsTableDialog
    from ctgedit.ui.objprops.expression import ExpressionContext

    win, _seen = pumps
    context = ExpressionContext.for_document(win.doc)
    dlg = InputsTableDialog(win.doc, list(win._sel), context, win)
    dlg.show()
    t, c = dlg.table, dlg.names.index("Equipment")

    def key(k):
        app = QtWidgets.QApplication.instance()
        QtTest.QTest.keyClick(app.activePopupWidget() or app.focusWidget(), k)
        app.processEvents()

    try:
        assert dlg.note.text() == "1 unknown" and t.item(1, c).toolTip().endswith(PUMP + "2")
        t.selectColumn(c)
        dlg.number_series()
        assert [dlg.value(r, c) for r in (0, 1)] == [PUMP + "1", PUMP + "2"]
        assert dlg.note.text() == "1 unknown"  # (a series already there is no missing number)
        t.setFocus()
        t.setCurrentCell(0, c)
        t.editItem(t.item(0, c))
        QtWidgets.QApplication.processEvents()
        editor = QtWidgets.QApplication.focusWidget()
        editor.selectAll()
        QtTest.QTest.keyClicks(editor, "FxCo.FxSite.Line1")
        key(QtCore.Qt.Key_Return)
        key(QtCore.Qt.Key_Escape)
        assert [dlg.value(r, c) for r in (0, 1)] == ["FxCo.FxSite.Line1", PUMP + "2"]
        assert t.currentRow() == 1
    finally:
        dlg.close()
        dlg.deleteLater()


def test_equipment_names_are_looked_up_with_their_levels(fx_install):
    from ctgedit.ui.panels.sa_pickers import unknown_equipment

    folder = fx_install.project("FxSa")

    def bad(*names):
        return unknown_equipment(folder, [{"Equipment": n} for n in names])

    assert bad("fxco.fxsite", "FxCo", PUMP + "1", "?Equip?", "") == []
    assert bad(PUMP + "7", PUMP, PUMP + "7") == [PUMP + "7", PUMP]
    assert unknown_equipment(folder, [{"Label": "nothing"}]) == []
