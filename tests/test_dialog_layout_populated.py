"""Dialogs in the states people review before a bulk edit, at 150 % text on a 1280 x 720
screen: nothing squeezed, cut off or over another control, the actions in view."""

import os

import pytest
from PySide6 import QtCore, QtWidgets

from qtkit import app as _app

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import dialog_gallery as G  # noqa: E402

#: a 1280 x 720 screen less the task bar and a window caption
ROOM = QtCore.QSize(1280, 720 - 40 - 39)


@pytest.fixture
def big_text():
    from ctgedit.ui.style import theme

    app = _app()
    theme.apply_theme(app, "dark", 1.5)
    yield
    theme.apply_theme(app, "dark", 1.0)


def _settle(dlg):
    from ctgedit.ui import help as H

    dlg.show()
    H._decorate_dialog(dlg)
    for _ in range(4):
        QtWidgets.QApplication.processEvents()
    dlg.resize(min(dlg.width(), ROOM.width()), ROOM.height())
    for _ in range(4):
        QtWidgets.QApplication.processEvents()
    assert dlg.minimumHeight() <= ROOM.height(), "it fits the screen"
    assert dlg.height() <= ROOM.height()
    problems = G.layout_problems(dlg)
    assert not problems, problems


def _in_view(w, dlg):
    r = QtCore.QRect(w.mapTo(dlg, QtCore.QPoint(0, 0)), w.size())
    return QtCore.QRect(0, 0, dlg.width(), dlg.height()).contains(r)


def test_find_and_replace_with_its_options_and_results(fx_install, big_text):
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog
    from ctgedit.ui.dialog.section import Section

    doc = EditableDocument.open(fx_install.page("FxShapes"))
    dlg = FindReplaceDialog(doc, replace_mode=True)
    try:
        dlg._ed_find.setText("Fx")
        dlg._ed_repl.setText("Plant")
        dlg.find_all()
        dlg._opt_toggle.setChecked(True)
        _settle(dlg)
        for box in dlg._opt_box.findChildren(Section):
            assert box.height() >= box.minimumSizeHint().height(), box.title()
        assert _in_view(dlg._list, dlg)
        # one page: Text and Becomes get the width, the page is named in the status line
        assert dlg._list.isColumnHidden(0) and "FxShapes" in dlg._status.text()
    finally:
        dlg.close()


def test_replace_genie_with_a_pump_selected(fx_install, big_text):
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.dialog.replace_genie import ReplaceGenieDialog

    doc = EditableDocument.open(fx_install.page("Overview", "FxDemo"))
    sel = [i for i, _l in doc.replaceable_genies()][:1]
    assert sel
    dlg = ReplaceGenieDialog(doc, sel)
    try:
        _settle(dlg)
        c = dlg.checklist
        tree = QtCore.QRect(c.tree.mapTo(dlg, QtCore.QPoint(0, 0)), c.tree.size())
        row = QtCore.QRect(c.b_all.mapTo(dlg, QtCore.QPoint(0, 0)), c.b_all.size())
        assert not tree.intersects(row), "the list and its buttons apart"
        assert _in_view(dlg.ok, dlg)
    finally:
        dlg.close()
