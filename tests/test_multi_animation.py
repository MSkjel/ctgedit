"""Several objects selected: their animations are added, shown and edited together as one
undo step, copied from one object to others, and several copies of one genie share a table
of inputs."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtWidgets  # noqa: E402
from qtkit import app as _app


@pytest.fixture()
def win(fx_page):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_page("FxSaBlank", "FxSa"))
    w.resize(1300, 900)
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


def _shapes(win, n=3):
    doc = win.doc
    ids = [doc.create_object("rectangle", (100 + 60 * k, 300, 140 + 60 * k, 340)) for k in range(n)]
    win._refresh()
    return ids


def _select(win, idx):
    win._on_canvas_selection(list(idx))
    _app().processEvents()
    win.props.refresh()


def _combo(panel):
    from ctgedit.ui.panels.properties_widgets import AddAnimationCombo

    found = [c for c in panel.widget().findChildren(AddAnimationCombo) if not c.isHidden()]
    if not found:
        return None
    found[0].fill()
    return found[0]


def _add(panel, text):
    c = _combo(panel)
    c.activated.emit(c.findText(text))
    _app().processEvents()


def _row(panel, title, key):
    sec = panel.section(title)
    assert sec is not None, title
    return next(w for w in sec.findChildren(QtWidgets.QWidget) if w.property("propKey") == key)


def _type(ed, text):
    ed.setText(text)
    ed.setModified(True)
    ed.editingFinished.emit()
    _app().processEvents()


def _prop(win, i, key):
    return win.doc.object_properties(i).get(key)


def test_a_fill_colour_is_added_to_every_selected_object_in_one_step(win):
    ids = _shapes(win)
    _select(win, ids)
    steps = len(win.doc._undo)
    _add(win.props, "Fill colour")
    assert len(win.doc._undo) == steps + 1
    assert all(_prop(win, i, "COL_MAXON") for i in ids)
    _type(_row(win.props, "Fill colour", "COL_A"), "LOOP_1_PV > 5")
    assert len(win.doc._undo) == steps + 2
    assert [_prop(win, i, "COL_A") for i in ids] == ["LOOP_1_PV > 5"] * 3
    win.doc.undo()
    assert [_prop(win, i, "COL_A") or "" for i in ids] == [""] * 3


def test_mixed_values_show_as_mixed_and_left_alone_stay(win):
    a, b, c = ids = _shapes(win)
    doc = win.doc
    for i, lo in ((a, "10"), (b, "20")):
        doc.ensure_property(i, "MVX", "TAG_%s" % lo)
        doc.ensure_property(i, "MVXMINPT", lo)
        doc.ensure_property(i, "MVXMAXPT", "100")
    win._refresh()
    _select(win, ids)
    sec = win.props.section("Movement / Scaling")
    assert sec.title() == "Movement / Scaling (2 of 3)"
    ed = _row(win.props, "Movement / Scaling", "MVX")
    assert ed.text() == "" and ed.placeholderText() == "Mixed"
    assert _row(win.props, "Movement / Scaling", "MVXMINPT").is_mixed()
    steps = len(doc._undo)
    ed.editingFinished.emit()
    assert len(doc._undo) == steps
    _type(ed, "SPEED")
    assert [_prop(win, i, "MVX") for i in ids] == ["SPEED", "SPEED", None]
    # (the third object has no movement: it is still offered, for that one)
    _add(win.props, "Movement (horizontal)")
    assert [_prop(win, i, "MVX") for i in ids] == ["SPEED", "SPEED", ""]


def test_only_the_kinds_every_object_takes_are_offered(win):
    ids = _shapes(win, 1) + [win.doc.create_object("text", (400, 300, 460, 320))]
    win.doc.set_text(ids[1], "Text")
    win._refresh()
    _select(win, ids)
    c = _combo(win.props)
    names = [c.itemText(k) for k in range(1, c.count())]
    assert "Fill colour" in names and "Touch command" in names
    assert "Display value" not in names and "Metadata" not in names


def test_a_touch_command_goes_on_every_object(win):
    ids = _shapes(win)
    _select(win, ids)
    steps = len(win.doc._undo)
    _add(win.props, "Touch command")
    _type(_row(win.props, "Input", "CMD"), "PageDisplay(1)")
    doc = win.doc
    assert len(doc._undo) == steps + 1
    owners = [i for i, o in enumerate(doc.page.objects) if doc.parsed.page.objects[i].type_code == 0x0F]
    got = [i for i in owners if (doc.input_commands(i)["touch"] or {}).get("CMD") == "PageDisplay(1)"]
    assert len(got) == 3
    assert sorted(win._sel) == got  # (the commands are records of their own: the objects moved)


def test_remove_takes_an_animation_off_every_object(win):
    ids = _shapes(win)
    for i in ids:
        win.doc.ensure_property(i, "FIL", "LEVEL")
    win._refresh()
    _select(win, ids)
    steps = len(win.doc._undo)
    win.props._remove_from_all("fill_level", ids)
    _app().processEvents()
    assert len(win.doc._undo) == steps + 1
    assert not any(_prop(win, i, "FIL") for i in ids)
    assert win.props.section("Fill level") is None


def test_copy_and_paste_animation(win):
    a, b, c = ids = _shapes(win)
    doc = win.doc
    doc.ensure_property(a, "VISIBLE", "HIDE")
    doc.ensure_property(a, "COL_MAXON", "0x0000ff00,0x0000ff00")
    doc.ensure_property(a, "COL_A", "RUNNING")
    doc.ensure_property(b, "SZX", "KEPT")
    doc.set_input_commands(a, touch={"CMD": "Beep(1)"})
    win._refresh()
    at = [i for i, o in enumerate(doc.parsed.page.objects) if o.type_code == 0x0F][-3:]
    _select(win, at[:1])
    assert not win.act_paste_animation.isEnabled()
    win.act_copy_animation.trigger()
    _select(win, at[1:])
    assert win.act_paste_animation.isEnabled()
    steps = len(doc._undo)
    win.act_paste_animation.trigger()
    assert len(doc._undo) == steps + 1
    now = sorted(win._sel)
    assert len(now) == 2
    for i in now:
        p = doc.object_properties(i)
        assert (p["VISIBLE"], p["COL_A"]) == ("HIDE", "RUNNING")
        assert doc.input_commands(i)["touch"]["CMD"] == "Beep(1)"
    assert doc.object_properties(now[0])["SZX"] == "KEPT"  # (a kind the copied object lacks)
    assert ids


def test_a_pasted_slider_replaces_the_movement_on_its_axis(win):
    from ctgedit.ui.panels.animation import copy_animation, paste_animation

    a, b = _shapes(win, 2)
    doc = win.doc
    for k, v in (("MVXSL", "SPEED"), ("MVXSLMODE", "1"), ("MVXMINPT", "0"), ("MVXMAXPT", "90")):
        doc.ensure_property(a, k, v)
    for k, v in (("MVX", "OLD"), ("MVXMINPT", "5"), ("MVXMAXPT", "6"), ("MVXMODE", "1")):
        doc.ensure_property(b, k, v)
    assert paste_animation(doc, [b], copy_animation(doc, a)) == (1, [])
    p = doc.object_properties(b)
    assert p["MVXSL"] == "SPEED" and p["MVXMAXPT"] == "90" and not p.get("MVX")


# ------------------------------------------------------------------- copies of one genie
def _genies(win, n=3):
    doc = win.doc
    for k in range(n):
        doc.place_library_element(
            "fxgenie", "fx_value", "ctm", (100, 100 + 60 * k), {"Description": "P%d" % k}
        )
    win._refresh()
    return [i for i, link in doc.genie_instances() if link[1].lower() == "fx_value"]


def test_the_inputs_of_several_copies_of_a_genie(win):
    ids = _genies(win)
    _select(win, ids)
    sec = win.props.section("Inputs")
    assert sec is not None
    ed = _row(win.props, "Inputs", "@input:Description")
    assert ed.placeholderText() == "Mixed"
    steps = len(win.doc._undo)
    _type(ed, "SAME")
    assert len(win.doc._undo) == steps + 1
    now = [i for i, link in win.doc.genie_instances() if link[1].lower() == "fx_value"]
    assert [win.doc.genie_all_params(i)["Description"] for i in now] == ["SAME"] * 3
    assert sorted(win._sel) == now


@pytest.fixture()
def table(win):
    from ctgedit.ui.dialog.inputs_table import InputsTableDialog

    ids = _genies(win)
    dlg = InputsTableDialog(win.doc, ids, None, win)
    yield dlg
    dlg.deleteLater()


def _column(dlg, name):
    c = dlg.names.index(name)
    return [dlg.value(r, c) for r in range(dlg.table.rowCount())]


def _pick(dlg, name):
    dlg.table.clearSelection()
    dlg.table.selectColumn(dlg.names.index(name))


def test_the_inputs_table_fills_down_and_numbers(win, table):
    assert _column(table, "Description") == ["P0", "P1", "P2"]
    c = table.names.index("Description")
    table.table.item(0, c).setText("LINE09")
    _pick(table, "Description")
    table.fill_down()
    assert _column(table, "Description") == ["LINE09"] * 3
    table.step_field.setValue(2)
    table.number_series()
    assert _column(table, "Description") == ["LINE09", "LINE11", "LINE13"]
    assert not table.note.text()
    steps = len(win.doc._undo)
    assert table.apply() == 3
    assert len(win.doc._undo) == steps + 1
    now = [i for i, link in win.doc.genie_instances() if link[1].lower() == "fx_value"]
    assert [win.doc.genie_all_params(i)["Description"] for i in now] == ["LINE09", "LINE11", "LINE13"]


@pytest.mark.parametrize(
    "first, want",
    [
        ("P101_RUN", ["P101_RUN", "P102_RUN", "P103_RUN"]),  # (the number need not end the name)
        ("P-08", ["P-08", "P-09", "P-10"]),
        ("7", ["7", "8", "9"]),
    ],
)
def test_a_series_counts_the_number_wherever_it_is(table, first, want):
    _pick(table, "Description")
    c = table.names.index("Description")
    table._set({(0, c): first})
    table.number_series()
    assert _column(table, "Description") == want


def test_a_series_without_a_number_says_so(table):
    c = table.names.index("Description")
    table._set({(r, c): "Pump" for r in range(3)})
    _pick(table, "Description")
    table.number_series()
    assert table.note.text() == "No number to count on from"


def test_the_inputs_table_takes_cells_from_a_spreadsheet(win, table):
    _pick(table, "Description")
    QtWidgets.QApplication.clipboard().setText("A\r\nB\r\nC\r\nD\r\n")
    table.paste_cells()
    assert _column(table, "Description") == ["A", "B", "C"]
    table.copy_cells()
    assert QtWidgets.QApplication.clipboard().text() == "A\nB\nC"


def test_a_value_the_page_cannot_store_keeps_what_was_typed(win, table, monkeypatch):
    """OK closed the window first: every value typed in it was gone with the message."""
    from ctgedit.ui import messages

    said = []
    monkeypatch.setattr(messages, "warn", lambda _parent, title, text, *_a, **_k: said.append(text))
    c = table.names.index("Description")
    table._set({(0, c): "Pump 7", (1, c): "CO\u2082"})
    table.show()
    table.accept()
    assert table.isVisible() and _column(table, "Description")[:2] == ["Pump 7", "CO\u2082"]
    assert len(said) == 1 and said[0].startswith("Description: ") and "U+2082" in said[0]
    table._set({(1, c): "CO2"})
    table.accept()
    assert not table.isVisible() and table.result() == QtWidgets.QDialog.Accepted
    # (the Genie Parameters window)
    win._on_object_activated(_genies(win)[0])
    (dlg,) = [d for d in win._dialogs.values() if hasattr(d, "params_form")]
    dlg.params_form.editor("Description").setText("CO\u2082")
    dlg.accept()
    assert dlg.isVisible() and dlg.values()["Description"] == "CO\u2082" and len(said) == 2
    dlg.reject()


def test_genie_parameters_of_several_copies_opens_the_table(win, monkeypatch):
    from ctgedit.ui.dialog.inputs_table import InputsTableDialog

    ids = _genies(win)
    _select(win, ids)
    shown = []
    monkeypatch.setattr(InputsTableDialog, "exec", lambda self: shown.append(self.indices) or 0)
    win.act_genie_params.trigger()
    win._on_object_activated(ids[0])
    assert shown == [ids, ids]
    assert list(win._sel) == ids


def test_the_object_sheet_says_which_of_the_selected_objects_it_edits(win):
    ids = _shapes(win)
    _select(win, ids)
    win.object_properties()
    sheet = win._modeless_for("objprops", ids[0])
    an = win.doc.page.objects[ids[0]].an
    assert sheet.windowTitle() == "Rectangle Properties (AN %d, 1 of 3 selected)" % an
    assert not sheet._one_box.isHidden()
    assert "Rectangle AN %d" % an in sheet._one_box.text()
    _select(win, ids[:1])
    win._sync_selection_windows()
    assert sheet.windowTitle() == "Rectangle Properties (AN %d)" % an
    assert sheet._one_box.isHidden()
