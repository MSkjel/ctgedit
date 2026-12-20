"""The object sheet uses the shared UI pieces: one table, one swatch look, dim notes that
dim, the one banner and number field."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from qtkit import app as _app


def test_a_sheet_table_rows_follow_the_density_and_copy():
    _app()
    from ctgedit.ui.objprops.conditions import property_table
    from ctgedit.ui.style import theme

    t = property_table(["Name", "Value"], editable=True)
    assert t.verticalHeader().defaultSectionSize() == theme.row_height()
    assert t.selectionMode() == QtWidgets.QAbstractItemView.SingleSelection
    assert any(a.text() == "Copy" for a in t.actions())
    m = property_table(["Name", "Value"], multi=True)
    assert m.selectionMode() == QtWidgets.QAbstractItemView.ExtendedSelection


def _pixels(icon):
    img = icon.pixmap(icon.availableSizes()[0]).toImage()
    return {img.pixelColor(x, y).rgba() for x in range(img.width()) for y in range(img.height())}


def test_no_colour_is_a_dashed_frame_and_a_colour_fills():
    _app()
    from ctgedit.ui.objprops.colour_field import NO_COLOUR, swatch_icon

    none = swatch_icon((NO_COLOUR, NO_COLOUR))
    red = swatch_icon((0xFF0000, 0xFF0000))
    assert QtGui.QColor(255, 0, 0).rgba() in _pixels(red)
    assert QtGui.QColor(255, 0, 0).rgba() not in _pixels(none)
    # (a dashed frame leaves gaps in its edge: the top row is not one colour)
    img = none.pixmap(none.availableSizes()[0]).toImage()
    top = [img.pixelColor(x, 1).alpha() for x in range(1, img.width() - 2)]
    assert 0 in top and max(top) > 0


def test_the_motion_summary_is_a_dim_note():
    _app()
    from ctgedit.ui.style import theme

    lab = theme.note_label()
    assert lab.property("noteRole") == "text_dim"
    # the sheet's notes are made the same way (no objectName('dim') that no sheet styles)
    import ctgedit.ui.objprops as pkg

    folder = os.path.dirname(pkg.__file__)
    for fn in os.listdir(folder):
        if fn.endswith(".py"):
            with open(os.path.join(folder, fn), encoding="utf-8") as f:
                assert 'setObjectName("dim")' not in f.read(), fn


def test_the_picker_search_names_what_it_searches():
    _app()
    from ctgedit.ui.objprops.expression import FunctionPickerDialog

    dlg = FunctionPickerDialog()
    try:
        assert dlg.search.placeholderText() == "Search functions"
        assert dlg.insert_btn.text() == "Insert" and dlg.insert_btn.isDefault()
    finally:
        dlg.deleteLater()
        QtCore.QCoreApplication.processEvents()
