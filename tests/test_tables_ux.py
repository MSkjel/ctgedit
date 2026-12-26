"""Names are never cut off at a table's default size."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from qtkit import app as _app

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _pump(n=4):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


def _tree(rows, cols=("Name", "Value", "Note")):
    t = QtWidgets.QTreeWidget()
    t.setHeaderLabels(list(cols))
    t.setRootIsDecorated(False)
    for r in rows:
        t.addTopLevelItem(QtWidgets.QTreeWidgetItem(list(r)))
    return t


def _drag(view, col, dx):
    """The user drags the divider at the right of column ``col`` by ``dx`` pixels."""
    from PySide6 import QtTest
    from ctgedit.ui import tables

    hdr = tables.header_of(view)
    vp = hdr.viewport()
    x = hdr.sectionViewportPosition(col) + hdr.sectionSize(col) - 1
    y = vp.height() // 2
    QtTest.QTest.mousePress(vp, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(x, y))
    QtTest.QTest.mouseMove(vp, QtCore.QPoint(x + dx, y))
    QtTest.QTest.mouseRelease(vp, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(x + dx, y))
    _pump()


def _tip_at(view, idx, monkeypatch) -> list:
    """The tool tips shown for a ToolTip event on cell ``idx``."""
    shown = []
    monkeypatch.setattr(QtWidgets.QToolTip, "showText", lambda pos, text, *a, **k: shown.append(text))
    rect = view.visualRect(idx)
    ev = QtGui.QHelpEvent(QtCore.QEvent.ToolTip, rect.center(), view.viewport().mapToGlobal(rect.center()))
    QtWidgets.QApplication.sendEvent(view.viewport(), ev)
    return shown


def _close(w):
    w.close()
    w.deleteLater()
    _pump()


# -- 1. Insert Tag: the Project box --------------------------------------------------------
def test_insert_tag_project_box_shows_the_whole_name_and_opens_its_list_as_wide():
    _app()
    from ctgedit.ui.objprops.expression import ExpressionContext, TagPickerDialog
    from ctgedit.ui.pick_fields import WideCombo

    dlg = TagPickerDialog(None, ExpressionContext())
    dlg.resize(640, 460)
    dlg.show()
    _pump()
    long = "SxW_Style_Include (3345)"
    box = dlg.project
    assert isinstance(box, WideCombo)
    box.addItem(long, "x")
    box.addItem("FxOther (12)", "y")
    box.setVisible(True)
    box.setCurrentIndex(box.findData("x"))
    _pump()
    fm = box.fontMetrics()
    assert box.sizePolicy().horizontalPolicy() == QtWidgets.QSizePolicy.Expanding
    # the box shows the whole name
    assert box.width() >= fm.horizontalAdvance(long) + 20
    box.showPopup()
    _pump()
    try:
        assert box.view().minimumWidth() >= fm.horizontalAdvance(long)
    finally:
        box.hidePopup()
    _close(dlg)


# -- 2. the Objects panel's columns --------------------------------------------------------
def test_objects_panel_columns_fit_their_text_and_a_cut_tag_cell_is_in_the_tip(fx_install, monkeypatch):
    _app()
    from ctgedit.editing import EditableDocument
    from ctgedit.ui import tables
    from ctgedit.ui.panels.objects_dock import ObjectsDock
    from ctgedit.ui.prefs.settings import app_settings

    app_settings().setValue("objects/columns", ["object", "tag"])
    doc = EditableDocument.open(fx_install.page("FxShapes"))
    d = ObjectsDock()
    d.resize(700, 500)
    d.show()
    _pump()
    d.set_page(doc.page, [], hidden=set())
    _pump()
    tree = d._tree
    assert d.columns == ["object", "tag"]
    state = tables.state_of(tree)
    assert state is not None and 1 in state.text_columns and not state.fixed
    tag = "Mixing_Tank1_Agitator_Speed"
    idx = next(iter(d._items))
    d._items[idx].setText(1, tag)
    state.schedule()
    _pump()
    fm = tree.fontMetrics()
    # the column fits the tag
    assert tree.columnWidth(1) >= fm.horizontalAdvance(tag) + 8 > 100
    # a narrow panel cuts it (the columns share the panel's width): its text first in the
    # tip, then the row's own tip
    d.resize(260, 500)
    _pump()
    cell = tree.indexFromItem(d._items[idx], 1)
    assert tables.is_cut(tree, cell, tag)
    shown = _tip_at(tree, cell, monkeypatch)
    assert shown and shown[0].startswith(tag) and "stacking order" in shown[0]
    _close(d)


# -- 3. Go To Object: a column ticked later ------------------------------------------------
def test_a_remembered_width_of_a_column_hidden_then_is_fitted_when_it_is_shown():
    _app()
    from ctgedit.ui import tables

    long = "a value that is a good deal wider than Qt's default column"
    t = _tree([("x", long, "n")])
    t.setColumnHidden(1, True)
    tables.make_resizable(t, "Probe/unsized")
    t.resize(600, 200)
    t.show()
    _pump()
    _drag(t, 0, 20)  # the user's widths: column 1 remembered as 0
    widths, _v = tables.parse_widths(tables.app_settings().value("columns/Probe/unsized"))
    assert widths[1] == 0
    t.close()
    t2 = _tree([("x", long, "n")])
    tables.make_resizable(t2, "Probe/unsized")
    t2.resize(600, 200)
    t2.show()
    _pump()
    fm = t2.fontMetrics()
    # (its text, capped)
    assert t2.columnWidth(1) >= min(fm.horizontalAdvance(long), tables.MAX_FIT_WIDTH)
    t2.close()


def test_goto_object_a_column_ticked_later_comes_back_fitted(fx_install):
    _app()
    from ctgedit.editing import EditableDocument
    from ctgedit.ui import tables
    from ctgedit.ui.dialog.dialogs import GOTO_COLUMNS, GotoObjectDialog
    from ctgedit.ui.prefs.settings import app_settings

    doc = EditableDocument.open(fx_install.page("FxShapes"))
    keys = [k for k, _h, _d in GOTO_COLUMNS]
    c = 1 + keys.index("text")
    dlg = GotoObjectDialog(doc)
    dlg.resize(900, 500)
    dlg.show()
    _pump()
    _drag(dlg._tree, 0, 30)  # the user's widths are remembered
    assert tables.has_user_widths(dlg._tree)
    # (Locked last: Qt stretches the last column, Text is sized to its text)
    dlg.show_column("locked", True)
    dlg.show_column("text", True)
    _pump()
    hdr = dlg._tree.header()
    want = max(
        min(max(dlg._tree.sizeHintForColumn(c), hdr.sectionSizeHint(c)), tables.MAX_FIT_WIDTH),
        hdr.minimumSectionSize(),
    )
    assert want != 100 and dlg._tree.columnWidth(c) == want
    _close(dlg)
    again = GotoObjectDialog(doc)
    again.resize(900, 500)
    again.show()
    _pump()
    try:
        assert not again._tree.isColumnHidden(c)
        assert again._tree.columnWidth(c) == want  # (not Qt's default 100 px)
    finally:
        _close(again)
        app_settings().remove("goto/columns")


# -- 4. Select Equipment ---------------------------------------------------------------------
def test_select_equipment_keeps_the_whole_dotted_name_at_every_level():
    _app()
    from ctgedit.ui import tables
    from ctgedit.ui.panels.sa_pickers import EquipmentBrowserDialog

    deep = "FxPlant.FxArea01.FxLine02.FxMixer03.FxMotor"
    comment = "A very long comment of the kind a site writes in its equipment table " * 2
    page = "FxVeryLongPageNameOfTheEquipmentOverviewDisplay"
    rows = [
        {"NAME": deep, "PROJECT": "FxMain", "TYPE": "Motor", "COMMENT": comment, "PAGE": page},
        {
            "NAME": "FxPlant.FxArea01.FxPump",
            "PROJECT": "FxMain",
            "TYPE": "Pump",
            "COMMENT": comment,
            "PAGE": page,
        },
    ]
    dlg = EquipmentBrowserDialog("", "", rows=rows)
    # (within the offscreen screen, 800 px: a wider request is clamped once a window was
    # shown in the process)
    dlg.resize(780, 560)
    dlg.show()
    _pump()
    view, m = dlg.view, dlg.model
    idx = m.index(0, 0)
    for _level in range(deep.count(".")):
        if m.canFetchMore(idx):
            m.fetchMore(idx)
        view.expand(idx)
        _pump()
        idx = m.index(0, 0, idx)
        assert idx.isValid()
    _pump()
    assert idx.data() == deep
    try:
        assert not tables.is_cut(view, idx, deep)
    finally:
        _close(dlg)


# -- 5. a fit measures every row of a text column ------------------------------------------
def test_a_text_column_is_fitted_over_every_row_not_only_the_rows_on_screen():
    _app()
    from ctgedit.ui import tables

    long = "a page name far down the list, well past the rows on screen"
    rows = [("page %03d" % r, "t", "n") for r in range(300)]
    rows[250] = (long, "t", "n")
    t = _tree(rows)
    t.header().setResizeContentsPrecision(0)
    tables.make_resizable(t, "Probe/textfit", text_columns=(0,), grow=True)
    t.resize(600, 120)
    t.show()
    _pump()
    fm = t.fontMetrics()
    assert t.columnWidth(0) >= fm.horizontalAdvance(long)
    # text that comes later into a row (the page browser's summaries): the column widens
    later = "a title that comes from the page summary read in the background"
    t.topLevelItem(5).setText(1, later)
    _pump()
    assert t.columnWidth(1) >= fm.horizontalAdvance(later)
    t.close()


def test_the_page_browsers_list_fits_from_the_models_text(fx_install):
    _app()
    from ctgedit.ui import tables
    from ctgedit.ui.browser import PageBrowserDialog
    from ctgedit.ui.browser.model import COL_NAME

    dlg = PageBrowserDialog(PageBrowserDialog.OPEN)
    try:
        state = tables.state_of(dlg.table)
        assert state.fit and state.grow and state.stretch == COL_NAME
        assert state.text_columns == set(range(dlg.model.columnCount()))
        assert not state.designed  # (no first widths in code)
    finally:
        _close(dlg)


# -- 7. the manual's contents tree -----------------------------------------------------------
def test_help_contents_tree_tips_a_cut_title(monkeypatch):
    _app()
    from ctgedit.ui import tables
    from ctgedit.ui.dialog.help_window import HelpWindow

    hw = HelpWindow()
    hw.show()
    _pump()
    hw.resize(800, 500)
    hw.split.setSizes([90, 700])
    _pump()
    tree = hw.tree
    fm = tree.fontMetrics()
    best, widest = None, 0
    for k in range(tree.topLevelItemCount()):
        it = tree.topLevelItem(k)
        w = fm.horizontalAdvance(it.text(0))
        if w > widest:
            best, widest = it, w
    idx = tree.indexFromItem(best, 0)
    try:
        assert tables.is_cut(tree, idx, best.text(0))
        shown = _tip_at(tree, idx, monkeypatch)
        assert shown == [tables.tool_tip_text(best.text(0))]
    finally:
        _close(hw)


def test_the_panels_first_widths_are_no_longer_fixed_in_code():
    """The panels set no fixed first widths in code: the fit sizes the columns (a width set in
    code is the least a fit gives)."""
    import re

    for rel in (
        "panels/changes_dock.py",
        "panels/findings.py",
        "dialog/history_versions.py",
        "editor/underlay_panel.py",
        os.path.join("objprops", "metadata.py"),
        "panels/sa_pickers.py",
    ):
        path = os.path.join(REPO, "ctgedit", "ui", rel)
        src = open(path, encoding="utf-8").read()
        assert not re.search(r"\.(setColumnWidth|resizeSection)\(\s*\d+\s*,\s*\d+\s*\)", src), rel


def test_the_insert_lists_open_wide_enough_for_their_columns(fx_install):
    from ctgedit.ui.objprops.expression import (
        ExpressionContext,
        FunctionPickerDialog,
        TagPickerDialog,
    )

    _app()
    ctx = ExpressionContext(project_dir=fx_install.project("FxMain"))
    for cls in (FunctionPickerDialog, TagPickerDialog):
        dlg = cls(None, ctx)
        dlg.show()
        for _ in range(5):
            QtWidgets.QApplication.processEvents()
        assert dlg.width() >= 560, cls.__name__
        assert dlg.view.horizontalScrollBar().maximum() == 0, cls.__name__
        dlg.close()


# ------------------------------------------------------------ one row height, one left edge
@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_tables_and_trees_have_one_row_height_and_text_under_its_header(scale):
    from ctgedit.ui.style import theme
    from ctgedit.ui.tables import make_resizable

    app = _app()
    theme.apply_theme(app, "dark", scale)
    table = QtWidgets.QTableWidget(2, 2)
    table.setHorizontalHeaderLabels(["Icon", "Item"])
    for c in range(2):
        table.setItem(0, c, QtWidgets.QTableWidgetItem("Ilk"))
    tree = _tree([("Ilk", "Ilk", "Ilk")], ("Icon", "Item", "Ink"))

    def first_drawn(widget, rect):
        img = widget.grab(rect).toImage()
        y = range(2, img.height() - 2)
        back = img.pixelColor(1, img.height() // 2).lightness()
        return next(
            x for x in range(img.width()) if any(abs(img.pixelColor(x, k).lightness() - back) > 40 for k in y)
        )

    try:
        for view, header in ((table, table.horizontalHeader()), (tree, tree.header())):
            make_resizable(view, "tests/rows_%s" % type(view).__name__)
            view.resize(500, 200)
            view.show()
            _pump()
            index = view.model().index(0, 1)
            assert view.visualRect(index).height() in (theme.row_height(), theme.row_height() - 1), view
            x, w = header.sectionViewportPosition(1), header.sectionSize(1)
            head = first_drawn(header.viewport(), QtCore.QRect(x, 0, w, header.height()))
            cell = view.visualRect(index)
            text = first_drawn(view.viewport(), QtCore.QRect(x, cell.y(), w, cell.height()))
            assert abs(head - text) <= 1, (view, head, text)
    finally:
        table.close()
        tree.close()
        theme.apply_theme(app, "dark", 1.0)
