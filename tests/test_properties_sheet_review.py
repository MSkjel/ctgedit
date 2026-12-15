"""The UI review's finding 10 on Object Properties and the Properties panel: a tab's mark
sits on its own tab, a property search hit opens the sheet at its field (and the keyboard
comes back when it closes), and the several-objects Arrange strip stays on one line."""

import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
pytestmark = pytest.mark.usefixtures("collect_between_tests")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from qtkit import app as _app  # noqa: E402

#: an FxShapes rectangle whose sheet has Slider and Access tabs, Access configured
RECT = 19


def _pump(n=5):
    for _ in range(n):
        _app().processEvents()


@pytest.fixture
def themed():
    from ctgedit.ui.style import theme

    app = _app()
    theme.apply_theme(app, "dark", 1.0)
    yield lambda scale: theme.apply_theme(app, "dark", scale)
    theme.apply_theme(app, "dark", 1.0)


@pytest.fixture
def win(fx_page, tmp_path):
    _app()
    from ctgedit.ui.main_window import MainWindow

    dst = tmp_path / "FxShapes.ctg"
    shutil.copy2(fx_page("FxShapes"), dst)
    w = MainWindow()
    w.resize(1400, 900)
    w.show()
    w.open_document(str(dst))
    _pump()
    yield w
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.close()


def _ink_runs(bar) -> list:
    """The column runs of a tab bar's grab that differ from its background: the titles'
    letters and the marks."""
    img = bar.grab().toImage()
    bg = img.pixelColor(1, 1).lightness()
    cols = [
        any(abs(img.pixelColor(x, y).lightness() - bg) > 60 for y in range(6, img.height() - 4))
        for x in range(img.width())
    ]
    runs, start = [], None
    for x, on in enumerate(cols + [False]):
        if on and start is None:
            start = x
        elif not on and start is not None:
            runs.append((start, x - 1))
            start = None
    return runs


# ------------------------------------------------------------------ 1. the tab's mark
def test_a_tabs_mark_sits_right_after_its_own_title(fx_page, themed):
    """The configured mark was a tab icon: drawn before the title, as near to the previous
    tab's title (Slider) as to its own (Access). It is now drawn inside its own tab, right
    after its title, much nearer to it than to the next tab's title."""
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.objprops import ObjectPropertiesDialog
    from ctgedit.ui.objprops.scroll import MarkTabBar, tab_mark

    doc = EditableDocument.open(fx_page("FxShapes"))
    dlg = ObjectPropertiesDialog(doc, RECT)
    try:
        dlg.show()
        _pump()
        tabs = dlg._tabs
        titles = [tabs.tabText(i) for i in range(tabs.count())]
        assert titles[-3:] == ["Slider", "Access", "Metadata"]  # (CtDraw's tab names)
        k = titles.index("Access")
        bar = tabs.tabBar()
        assert isinstance(bar, MarkTabBar)
        assert dlg.tab_marked("Access") and tab_mark(tabs, k) == "configured"
        assert tabs.tabIcon(k).isNull()  # (not before the title)
        assert all(tab_mark(tabs, i) is None for i in range(tabs.count()) if i != k)
        mark = bar.mark_rect(k)
        assert bar.tabRect(k).contains(mark)
        runs = _ink_runs(bar)
        at = next(j for j, r in enumerate(runs) if r[0] >= mark.left() - 1 and r[1] <= mark.right() + 1)
        before = runs[at][0] - runs[at - 1][1]  # its own title's last letter
        after = runs[at + 1][0] - runs[at][1]  # the next tab's first letter
        assert runs[at - 1][1] > bar.tabRect(k).left()  # (the run before is Access's)
        assert before <= 6 and after >= 3 * before, (before, after)
        # the mark follows the pages (an inner tab too) and clears
        inner = tabs.widget(k)
        assert tab_mark(inner, 0) == "configured"
    finally:
        dlg.reject()
        dlg.deleteLater()


def test_the_mark_comes_and_goes_with_the_value(fx_page):
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.objprops import ObjectPropertiesDialog
    from ctgedit.ui.objprops.scroll import tab_mark

    _app()
    doc = EditableDocument.open(fx_page("FxShapes"))
    dlg = ObjectPropertiesDialog(doc, RECT)
    try:
        tabs = dlg._tabs
        k = [tabs.tabText(i) for i in range(tabs.count())].index("Movement")
        assert tab_mark(tabs, k) is None
        w = dlg.page_widget("move_h")
        assert w is not None
        dlg._refresh_marks({**dlg._props, "MVX": "Tag1"})
        assert tab_mark(tabs, k) == "configured" and dlg.tab_marked("Movement", "Horizontal")
        wide = tabs.tabBar().tabSizeHint(k).width()
        dlg._refresh_marks(dict(dlg._props))
        assert tab_mark(tabs, k) is None and tabs.tabBar().tabSizeHint(k).width() < wide
    finally:
        dlg.reject()
        dlg.deleteLater()


# ------------------------------------------------------------------ 2. search hit -> field
def test_a_search_hit_opens_the_sheet_at_its_field_and_focus_comes_back(win):
    from ctgedit.ui.objprops.sheet import split_target

    w = win
    w._set_selection([RECT])
    _pump()
    w.props.search.setText("tool tip")
    w.props.search.flush()
    _pump()
    links = [
        b for b in w.props._search_box.findChildren(QtWidgets.QToolButton) if b.objectName() == "linkButton"
    ]
    link = next(b for b in links if b.text() == "Access > General")
    assert link.property("pageId") == "access" and link.property("fieldKey") == "COMMENT"
    assert "Tool tip" in link.toolTip()
    got = []
    w.props.editPage.connect(lambda i, pid: got.append((i, pid)))
    link.setFocus()
    _pump()
    link.click()
    _pump()
    assert got == [(RECT, "access#COMMENT")] and split_target(got[0][1]) == ("access", "COMMENT")
    dlg = w._dialogs.get(("objprops", RECT))
    assert dlg is not None and dlg.current_page_id() == "access"
    tip = dlg.field_focus_widget("COMMENT")
    assert isinstance(tip, QtWidgets.QLineEdit)
    assert QtWidgets.QApplication.focusWidget() is tip
    dlg.reject()
    _pump()
    # the keyboard is back on the link it came from, the object still selected
    assert QtWidgets.QApplication.focusWidget() is link
    assert w._sel == [RECT]


def test_a_field_target_on_an_inner_page_and_an_unknown_key(fx_page):
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.objprops import ObjectPropertiesDialog
    from ctgedit.ui.objprops.sheet import sheet_target

    _app()
    doc = EditableDocument.open(fx_page("FxShapes"))
    dlg = ObjectPropertiesDialog(doc, RECT)
    try:
        dlg.show()
        dlg.activateWindow()
        assert sheet_target("disable") == "disable"
        assert dlg.show_page(sheet_target("disable", "DISABLED"))
        _pump()
        assert dlg.current_page_id() == "disable"
        assert QtWidgets.QApplication.focusWidget() is dlg.field_focus_widget("DISABLED")
        # a key the page does not have: its first field, as before
        assert dlg.show_page(sheet_target("move_v", "NOPE"))
        _pump()
        assert dlg.current_page_id() == "move_v" and not dlg.focus_field("NOPE")
    finally:
        dlg.reject()
        dlg.deleteLater()


def test_focus_goes_to_a_shown_parent_when_the_opener_is_gone(fx_page):
    """A panel rebuilt by Apply deletes the link that opened the sheet: the keyboard goes
    to the nearest of its parents still shown that takes it."""
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.objprops import ObjectPropertiesDialog

    _app()
    host = QtWidgets.QWidget()
    lay = QtWidgets.QVBoxLayout(host)
    area = QtWidgets.QScrollArea()
    area.setFocusPolicy(QtCore.Qt.StrongFocus)
    inner = QtWidgets.QWidget()
    area.setWidget(inner)
    area.setWidgetResizable(True)
    QtWidgets.QVBoxLayout(inner)
    opener = QtWidgets.QPushButton("Open", inner)
    inner.layout().addWidget(opener)
    lay.addWidget(area)
    host.show()
    host.activateWindow()
    opener.setFocus()
    _pump()
    assert QtWidgets.QApplication.focusWidget() is opener
    doc = EditableDocument.open(fx_page("FxShapes"))
    dlg = ObjectPropertiesDialog(doc, RECT, host)
    try:
        dlg.show()
        _pump()
        opener.setParent(None)
        opener.deleteLater()
        _pump()
        dlg.reject()
        _pump()
        assert QtWidgets.QApplication.focusWidget() is area
    finally:
        dlg.deleteLater()
        host.close()
        host.deleteLater()


# ------------------------------------------------------------------ 3. the Arrange strip
@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_the_arrange_strip_is_one_line_at_the_default_width(win, themed, scale):
    """Ten buttons at the panel's default width wrapped Make Same Size onto a line of its
    own. The align buttons stay; distribute, space and same size are in the Arrange menu
    (with their shortcuts and tool tips); at 150 % text an align button that does not
    fit goes into the menu too."""
    from ctgedit.ui.panels.properties import PropertyPanel

    themed(scale)
    w = win
    _pump()
    assert w.props.width() == PropertyPanel.PREFERRED_WIDTH
    w._set_selection([RECT, RECT + 1])
    _pump()
    row = w.props.widget().findChild(QtWidgets.QWidget, "arrangeRow")
    assert row is not None
    shown = [b for b in row.findChildren(QtWidgets.QToolButton) if b.isVisible()]
    assert row.menu_button in shown and len(shown) >= 5
    assert len({b.geometry().center().y() for b in shown}) <= 2  # (the menu button's own height)
    assert max(b.geometry().bottom() for b in shown) - min(b.geometry().top() for b in shown) < 40
    assert all(row.rect().contains(b.geometry()) for b in shown)
    # every command reachable: a button, or the menu (keys and tips kept)
    every = list(w.align_actions) + [w.act_dist_h, w.act_dist_v, w.act_space_equally, w.act_same_size]
    on_buttons = [b.defaultAction() for b in shown if b is not row.menu_button]
    in_menu = row.menu_actions()
    assert all((a in on_buttons) != (a in in_menu) for a in every), [a.text() for a in every]
    assert w.act_dist_h.shortcut().toString() == "Alt+Shift+H" and w.act_dist_h in in_menu
    assert row.menu.toolTipsVisible()
    assert row.menu_button.text() == "Arrange" and row.menu_button.focusPolicy() & QtCore.Qt.TabFocus
    if scale == 1.0:
        assert on_buttons == list(w.align_actions)


# ------------------------------------------------------------------ metadata
def test_every_sheet_tab_stays_in_view_on_a_narrow_window(fx_page, themed):
    """A window too narrow for the titles: the tabs narrow, the last (Metadata) is never
    hidden behind scroll arrows."""
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.objprops import ObjectPropertiesDialog

    themed(1.5)
    doc = EditableDocument.open(fx_page("FxShapes"))
    dlg = ObjectPropertiesDialog(doc, RECT)
    try:
        dlg.show()
        _pump()
        bar = dlg._tabs.tabBar()
        assert not bar.usesScrollButtons()
        for width in (bar.width(), 520):
            bar.resize(width, bar.height())
            _pump()
            last = bar.tabRect(bar.count() - 1)
            assert bar.tabText(bar.count() - 1) == "Metadata" and last.right() < bar.width() + 1
    finally:
        dlg.reject()
        dlg.deleteLater()


def test_the_panel_lists_metadata_and_offers_to_add_it(win):
    from ctgedit.ui.panels.properties_parts import METADATA

    w = win
    doc = w.doc
    try:
        assert not doc.metadata(RECT)
        w._set_selection([RECT])
        _pump()
        p = w.props
        assert any(key == METADATA for _label, key, _d in p._addable(RECT, dict(doc.object_properties(RECT))))
        got = []
        p.editPage.connect(lambda i, pid: got.append((i, pid)))
        from ctgedit.ui.panels.properties_widgets import AddAnimationCombo

        combo = p.widget().findChildren(AddAnimationCombo)[0]
        combo.fill()
        k = next(n for n in range(combo.count()) if combo.itemText(n) == "Metadata")
        p._on_add_animation(RECT, combo, k)
        assert got == [(RECT, "metadata")]
        # with metadata: its section lists the rows, the add entry goes
        doc.set_metadata(RECT, [("Room_EQ", "Plant.Area1")])
        p.refresh()
        _pump()
        titles = [lab.text() for lab in p.widget().findChildren(QtWidgets.QLabel)]
        assert "Room_EQ" in titles and "Plant.Area1" in titles
        assert not any(key == METADATA for _l, key, _d in p._addable(RECT, dict(doc.object_properties(RECT))))
    finally:
        doc.dirty = False  # (no Save Changes question on close)
