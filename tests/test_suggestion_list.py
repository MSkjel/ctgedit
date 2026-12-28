"""The list of names under a field: what Enter does with a name typed in full, when the list
opens and how wide it is."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402
from qtkit import app as _app  # noqa: E402

ENTER, DOWN, ESC, TAB = (QtCore.Qt.Key_Return, QtCore.Qt.Key_Down, QtCore.Qt.Key_Escape, QtCore.Qt.Key_Tab)


def _key(key):
    """A key as Windows sends it: to the open list, else to the field."""
    app = _app()
    w = app.activePopupWidget()
    w = (w.focusWidget() or w) if w is not None else app.focusWidget()
    QtTest.QTest.keyClick(w, key)
    app.processEvents()


def _type(field, text):
    QtTest.QTest.keyClicks(field, text)
    _app().processEvents()


class _Window:
    """A dialog with ``field``, a second field and OK; counts the OKs."""

    def __init__(self, field):
        self.field, self.other = field, QtWidgets.QLineEdit()
        self.dlg = d = QtWidgets.QDialog()
        lay = QtWidgets.QVBoxLayout(d)
        ok = QtWidgets.QPushButton("OK")
        ok.setDefault(True)
        self.oks = []
        ok.clicked.connect(lambda: self.oks.append(1))
        for w in (field, self.other, ok):
            lay.addWidget(w)
        d.show()
        d.activateWindow()
        field.setFocus()
        _app().processEvents()

    def close(self):
        self.dlg.close()
        self.dlg.deleteLater()
        _app().processEvents()


@pytest.fixture
def tags(fx_install):
    """An expression field over FxMain's names, in a dialog."""
    from ctgedit.ui.objprops.expression import ExpressionContext, ExpressionField

    _app()
    ctx = ExpressionContext(fx_install.project("FxMain"), extra_tags=["FX_LEVEL12", "FX_LEVEL1"])
    ctx.tag_index()
    f = ExpressionField(ctx, field_kind="tag")
    f.set_names(ctx.completion_model())
    w = _Window(f)
    w.popup = f.name_completer().popup()
    yield w
    w.close()


@pytest.mark.parametrize(
    "name", ["FX_LEVEL1", "fx_level1", "FxPlant.Tank1", "FxPlant", "FxPlant.Tank1.Level"]
)
def test_enter_keeps_a_name_typed_in_full(tags, name):
    _type(tags.field, name)
    _key(ENTER)
    assert tags.field.inner_text() == name
    assert not tags.popup.isVisible() and tags.oks == [1]
    _key(ENTER)
    _key(ESC)
    assert tags.field.inner_text() == name and not tags.popup.isVisible()


def test_enter_takes_the_row_for_a_part_of_a_name(tags):
    _type(tags.field, "FX_LEV")
    assert tags.popup.isVisible()
    _key(ENTER)
    assert tags.field.inner_text() == "FX_LEVEL12" and not tags.popup.isVisible() and not tags.oks


def test_a_row_chosen_with_the_arrows_is_taken(tags):
    _type(tags.field, "FX_LEVEL1")
    _key(DOWN)  # (the first row: a name of the page's own)
    _key(ENTER)
    assert tags.field.inner_text() == "FX_LEVEL12"


def test_an_equipment_offers_its_items_after_the_dot(tags):
    _type(tags.field, "FxPlant.Tank1")
    assert not tags.popup.isVisible()  # (a list of the name typed says nothing)
    _type(tags.field, ".")
    assert tags.popup.isVisible()
    _key(DOWN)
    _key(ENTER)
    assert tags.field.inner_text() == "FxPlant.Tank1.Level"
    tags.field.clear()
    _type(tags.field, "FxPlant.Ta")
    _key(ENTER)  # (a level taken from the list goes on to the next)
    assert tags.field.inner_text() == "FxPlant.Tank1." and tags.popup.isVisible()


def test_escape_and_tab_leave_what_was_typed(tags):
    _type(tags.field, "FX_LEV")
    _key(ESC)
    assert not tags.popup.isVisible() and tags.field.inner_text() == "FX_LEV"
    QtTest.QTest.keyClick(tags.field, QtCore.Qt.Key_A, QtCore.Qt.ControlModifier)
    assert not tags.popup.isVisible()  # (no typing: it does not open again)
    tags.field.deselect()
    tags.field.end(False)
    _type(tags.field, "E")
    _key(TAB)
    assert tags.field.inner_text() == "FX_LEVE" and tags.other.hasFocus()


def test_the_list_keeps_its_width_while_typing(tags):
    seen = []
    for ch in "FX_LEVEL":
        _type(tags.field, ch)
        if tags.popup.isVisible():
            seen.append((tags.popup.x(), tags.popup.width(), tags.popup.columnWidth(0)))
    assert len(seen) > 4 and len(set(seen)) == 1
    p = tags.popup
    need = p.sizeHintForColumn(0) + p.sizeHintForColumn(1)
    assert need <= p.viewport().width() < need + 200
    assert not p.horizontalScrollBar().isVisible()


def _names_field():
    from ctgedit.ui.completion import names_completer

    f = QtWidgets.QLineEdit()
    f.setCompleter(names_completer(["Area.PMP01", "Area.PMP012", "Area.PMP02"], f))
    return f


def _names_combo():
    from ctgedit.ui.completion import names_completer

    f = QtWidgets.QComboBox()
    f.setEditable(True)
    f.addItems(["Area.PMP01", "Area.PMP012", "Area.PMP02"])
    f.setCompleter(names_completer(f.model(), f))
    f.setEditText("")
    return f


@pytest.mark.parametrize("make", [_names_field, _names_combo])
def test_enter_in_a_plain_list_field_finishes_it(make):
    _app()
    w = _Window(make())
    line = w.field.lineEdit() if isinstance(w.field, QtWidgets.QComboBox) else w.field
    try:
        _type(line, "area.pmp01")
        assert w.field.completer().popup().isVisible()
        _key(ENTER)
        assert line.text().lower() == "area.pmp01" and w.oks == [1]
        assert not w.field.completer().popup().isVisible()
        line.clear()
        _type(line, "pmp0")
        _key(DOWN)
        _key(ENTER)
        assert line.text() == "Area.PMP01" and w.oks == [1]
    finally:
        w.close()


def test_enter_in_a_command_box_starts_a_new_line(fx_install):
    from ctgedit.ui.objprops.expression import ExpressionContext, wizard_button
    from ctgedit.ui.objprops.input import CommandEdit

    _app()
    ctx = ExpressionContext(fx_install.project("FxMain"), extra_tags=["FX_LEVEL12"])
    ctx.tag_index()
    box = CommandEdit("")
    wizard_button(box, ctx)
    w = _Window(box)
    try:
        _type(box, "FX_LEVEL1")
        assert box.cicode_assist._completer.popup().isVisible()
        _key(ENTER)
        assert box.toPlainText() == "FX_LEVEL1\n"
    finally:
        w.close()
