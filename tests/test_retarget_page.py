"""Tools > Retarget Page: the page's tags, genie inputs and labels in one table, filled by a
pattern and applied as one undo step; the Tags panel's Find in Project and Replace Tag."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402
from qtkit import app as _app


@pytest.fixture()
def doc(fx_page):
    from ctgedit.editing import EditableDocument

    return EditableDocument.open(fx_page("Overview", "FxDemo"))


def _rows(model, kind):
    return {r.old: r for r in model.rows if r.kind == kind}


@pytest.mark.parametrize(
    "text, find, new, want",
    [
        ("P101_RUN", "P101", "P102", "P102_RUN"),
        ("Pump P-101", "P101", "P102", "Pump P-102"),
        ("p 101", "P_101", "P_102", "p 102"),
        ("P1010", "P101", "P102", "P1010"),
        ("P_101", "P_101", "Q7", "Q7"),
        ("LINE_1", "LINE_1", "LINE_2", "LINE_2"),
        ("+7=80.15-P.001T", "80_15", "80_16", "+7=80.16-P.001T"),
        ("P_80_15_RUN", "80.15", "80.16", "P_80_16_RUN"),
        ("Plant.Pump1.Speed", "Plant.Pump1", "Plant.Pump2", "Plant.Pump2.Speed"),
        ("1.25 m", "25", "30", "1.30 m"),
        ("A.B", ".", "_", "A_B"),
        ("Clear water", "Clear water", "Raw water", "Raw water"),
        ("100 %", "P101", "P102", "100 %"),
    ],
)
def test_the_pattern_also_finds_other_separators(text, find, new, want):
    from ctgedit.features.retarget import loose_replace

    assert loose_replace(text, find, new) == want


def test_the_table_lists_tags_inputs_and_labels(doc):
    from ctgedit.features.retarget import INPUT, LABEL, NAME, TAG, Retarget

    model = Retarget(doc)
    tags, inputs, labels = (_rows(model, k) for k in (TAG, INPUT, LABEL))
    assert "FT101_FLOW" in tags and tags["LINE_RUN"].count == 3
    assert {"P101_RUN", "P-101"} <= set(inputs)
    assert "Pump P-101" in labels and "####.#" not in labels
    assert "P101" in _rows(model, NAME) and "P101" not in labels


def test_tags_the_project_does_not_have_are_told(doc):
    from ctgedit.features.retarget import INPUT, TAG, Retarget

    model = Retarget(doc)
    model.fill("101", "201")
    assert _rows(model, TAG)["FT101_FLOW"].new == "FT201_FLOW"
    assert model.unknown(_rows(model, TAG)["FT101_FLOW"]) == []
    assert model.unknown(_rows(model, TAG)["PT101_PRESS"]) == ["PT201_PRESS"]
    assert model.unknown(_rows(model, INPUT)["P101_RUN"]) == ["P201_RUN"]
    assert model.unknown(_rows(model, INPUT)["T101_LEVEL"]) == []


def test_a_name_another_object_has_stays(doc):
    from ctgedit.features.retarget import NAME, Retarget

    model = Retarget(doc)
    model.fill("T101", "T201")
    rep = model.apply()
    assert len(rep.problems) == 1 and "'T201' is already used" in rep.problems[0]
    assert "T101" in _rows(Retarget(doc), NAME)
    assert [r.done for r in model.rows if r.changed and r.kind == NAME] == [False]


def test_retarget_is_one_step_over_every_kind(doc):
    from ctgedit.features.retarget import INPUT, LABEL, Retarget

    model = Retarget(doc)
    assert model.fill("101", "301") > 4
    steps = len(doc._undo)
    rep = model.apply()
    assert not rep.problems and rep.replaced
    assert len(doc._undo) == steps + 1
    now = Retarget(doc)
    assert not any("101" in r.old for r in now.rows)
    assert {"P301_RUN", "P-301"} <= set(_rows(now, INPUT))
    assert "Pump P-301" in _rows(now, LABEL)
    assert all(r.done for r in model.rows if r.changed)
    doc.undo()
    assert "Pump P-101" in _rows(Retarget(doc), LABEL)


def test_two_tags_trade_places(doc):
    from ctgedit.features.retarget import TAG, Retarget

    model = Retarget(doc)
    rows = _rows(model, TAG)
    rows["FT101_FLOW"].new, rows["AT102_PH"].new = "AT102_PH", "FT101_FLOW"
    where = {t: rows[t].objects for t in ("FT101_FLOW", "AT102_PH")}
    model.apply()
    now = _rows(Retarget(doc), TAG)
    assert now["AT102_PH"].objects == where["FT101_FLOW"]
    assert now["FT101_FLOW"].objects == where["AT102_PH"]


def test_only_the_selected_objects(doc):
    from ctgedit.features.retarget import INPUT, Retarget

    pump = next(i for i, link in doc.genie_instances() if link[1].lower() == "pump")
    model = Retarget(doc, doc.expand_to_subtrees([pump]))
    assert {r.old for r in model.rows} == {"P101_RUN", "P-101", "P101"}
    model.fill("P101", "P102")
    model.apply()
    assert _rows(Retarget(doc), INPUT)["T101_LEVEL"]
    assert doc.genie_all_params(pump)["Label"] == "P-102"


def test_a_tag_changes_only_where_its_row_stands(doc):
    """Not inside a longer name, a function's name, a text or a comment; in the text a tag
    function reads, yes."""
    from ctgedit.features.find_replace import own_values
    from ctgedit.features.retarget import TAG, Retarget

    texts = [
        ("Speed > 3", "Velocity > 3"),
        ("Motor.Speed > 3 AND SPEED", "Motor.Speed > 3 AND Velocity"),
        ("Speed.Field", "Speed.Field"),
        ('StrToInt("Speed") + Speed(1)', 'StrToInt("Speed") + Speed(1)'),
        ('TagRead("Speed") = Speed /* Speed */', 'TagRead("Velocity") = Velocity /* Speed */'),
    ]
    at = []
    for k, (was, _new) in enumerate(texts):
        i = doc.create_object("rectangle", (20, 20 + 40 * k, 60, 50 + 40 * k), None)
        assert doc.ensure_property(i, "VISIBLE", was) is not False
        at.append(i)
    model = Retarget(doc)
    rows = _rows(model, TAG)
    assert rows["Speed"].count == 3 and {"Motor.Speed", "Speed.Field"} <= set(rows)
    rows["Speed"].new = "Velocity"
    rep = model.apply()
    assert (rep.replaced, rep.problems) == (3, []) and rows["Speed"].done
    assert [dict(own_values(doc, i))["VISIBLE"] for i in at] == [new for _was, new in texts]
    now = _rows(Retarget(doc), TAG)
    assert now["Velocity"].count == 3 and now["Motor.Speed"].count == now["Speed.Field"].count == 1


def test_texts_that_differ_in_case_are_rows_of_their_own(doc):
    from ctgedit.features.retarget import INPUT, LABEL, Retarget

    pumps = [i for i, _link in doc.genie_instances() if "Label" in doc.genie_all_params(i)][:2]
    assert len(pumps) == 2
    for i, label in zip(pumps, ("AREA P7", "Area P7")):
        assert doc.set_genie_binding(i, "Label", label)
    for k, text in enumerate(("PUMP P7", "Pump P7")):
        doc.create_object("text", (20, 20 + 40 * k, 60, 50 + 40 * k), None, text=text)
    model = Retarget(doc)
    assert _rows(model, INPUT)["AREA P7"].count == _rows(model, INPUT)["Area P7"].count == 1
    assert _rows(model, LABEL)["PUMP P7"].count == _rows(model, LABEL)["Pump P7"].count == 1
    # one changed alone, then both by the pattern
    _rows(model, INPUT)["Area P7"].new = "Area P8"
    model.apply()
    assert [doc.genie_all_params(i)["Label"] for i in pumps] == ["AREA P7", "Area P8"]
    model = Retarget(doc)
    model.fill("P7", "P9")
    assert not model.apply().problems and all(r.done for r in model.rows if r.changed)
    assert [doc.genie_all_params(i)["Label"] for i in pumps] == ["AREA P9", "Area P8"]
    assert {"PUMP P9", "Pump P9"} <= set(_rows(Retarget(doc), LABEL))


# -------------------------------------------------------------------------------- the window
@pytest.fixture()
def win(fx_page):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_page("Overview", "FxDemo"))
    w.show()
    _app().processEvents()
    yield w
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _app().processEvents()


def test_the_dialog_fills_applies_and_shows_what_changed(win, monkeypatch):
    from ctgedit.ui import messages
    from ctgedit.ui.dialog.retarget_page import RetargetPageDialog

    ok = QtWidgets.QDialogButtonBox.Ok
    asked = []
    monkeypatch.setattr(messages, "choose", lambda _p, _t, text, actions, *_a: asked.append(text) or answer)
    answer = None

    def use(dlg):
        nonlocal answer
        button = dlg.buttons.button(ok)
        assert not button.isEnabled() and not dlg.selected_box.isVisibleTo(dlg)
        dlg.find_edit.setText("P101")
        dlg.replace_edit.setText("P102")
        dlg.fill_button.click()
        by_old = {dlg.table.item(r, 1).text(): r for r in range(dlg.table.rowCount())}
        assert dlg.table.item(by_old["P-101"], 2).text() == "P-102"
        assert dlg.table.item(by_old["P101_RUN"], 3).text() == "Unknown tag"
        assert button.isEnabled()
        button.click()  # (an unknown tag: it asks, and Cancel changes nothing)
        assert asked == ["1 name is not in the project. Retarget anyway?"] and not dlg.changed
        answer = "Retarget"
        button.click()
        assert {dlg.table.item(r, 3).text() for r in range(dlg.table.rowCount())} <= {
            "Changed",
            "Unknown tag",
        }
        assert dlg.table.rowCount() == 4 and not button.isEnabled()
        assert dlg.note.text() == "Changed 4 fields."
        return 0

    monkeypatch.setattr(RetargetPageDialog, "exec", use)
    steps = len(win.doc._undo)
    win.act_retarget_page.trigger()
    assert len(win.doc._undo) == steps + 1


def test_enter_in_find_and_replace_with_only_fills(win):
    from ctgedit.ui.dialog.retarget_page import RetargetPageDialog

    app = _app()
    dlg = RetargetPageDialog(win.doc, (), win)
    dlg.show()
    dlg.activateWindow()
    app.processEvents()
    dlg.find_edit.setText("P101")
    dlg.replace_edit.setText("P102")
    dlg.replace_edit.setFocus()
    QtTest.QTest.keyClick(dlg.replace_edit, QtCore.Qt.Key_Return)
    app.processEvents()
    assert any(r.new == "P-102" for r in dlg.model.rows) and not dlg.changed
    # (the texts of State are in full)
    width = dlg.table.fontMetrics().horizontalAdvance("Unknown tag")
    assert dlg.table.columnWidth(3) > width
    # elsewhere Enter is the window's own button
    dlg.table.setFocus()
    assert dlg.buttons.button(QtWidgets.QDialogButtonBox.Ok).isDefault()
    dlg.close()
    dlg.deleteLater()


def test_the_tags_panel_finds_and_replaces_its_tag(win, monkeypatch):
    from ctgedit.features import find_replace as FR
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog

    ran = []
    monkeypatch.setattr(FindReplaceDialog, "find_all", lambda self: ran.append(self.options()))
    win.tags_dock.findRequested.emit("P101_RUN", True)
    dlg = win._find_dlg
    assert dlg.windowTitle() == "Replace"
    opts = ran[-1]
    assert (opts.text, opts.match, opts.scopes) == ("P101_RUN", FR.MATCH_WORD, FR.ALL_SCOPES)
    assert dlg._rb_project.isChecked()
    dlg.close()


def test_the_tags_panel_menu(win, monkeypatch):
    from ctgedit.ui.panels import tags_dock

    dock = win.tags_dock
    model = QtCore.QStringListModel(["P101_RUN"])
    shown = []

    class Menu(QtWidgets.QMenu):
        def exec(self, *_a):
            shown.extend(a.text() for a in self.actions())
            next(a for a in self.actions() if a.text() == "Find in Project").trigger()

    monkeypatch.setattr(tags_dock.QtWidgets, "QMenu", Menu)
    monkeypatch.setattr(dock._table, "indexAt", lambda _pos: model.index(0, 0))
    got = []
    dock.findRequested.connect(lambda n, r: got.append((n, r)))
    monkeypatch.setattr(win, "_find_dialog", lambda *_a: type("D", (), {"find_tag": lambda s, n: None})())
    dock._context_menu(QtCore.QPoint(1, 1))
    assert "Replace Tag…" in shown and got == [("P101_RUN", False)]
