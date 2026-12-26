"""Panel settings."""

import gc
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from qtkit import app as _app

#: the pages the tests open (FxMain's)
GENIES, MANY, SECOND = "FxGenies", "FxMany", "FxShapes"

LEFT = QtCore.Qt.LeftButton
NOMOD = QtCore.Qt.NoModifier
EDITING = QtWidgets.QAbstractItemView.EditingState


def _pump(n=6):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


@pytest.fixture(autouse=True, scope="module")
def _collect_at_the_end():
    """The windows these tests made are deleted and collected before the next module (a
    late collection on the GUI thread holds up the next module's timers)."""
    yield
    for _ in range(2):
        QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
        _pump(3)
        gc.collect()


def _close(w):
    from ctgedit.ui.main_window import MainWindow

    for d in list(getattr(w, "_dialogs", {}).values()):
        try:
            d.close()
        except RuntimeError:
            pass
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()


def _window():
    _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.prefs.settings import app_settings

    for k in ("auto_update",):
        app_settings().setValue("opt/" + k, False)
    w = MainWindow()
    w.resize(1280, 800)
    return w


@pytest.fixture()
def win():
    w = _window()
    yield w
    _close(w)


def _page(win, fx_page, page=GENIES):
    """FxMain's ``page`` (of the test's fx_install copy) open in ``win``."""
    win.open_document(fx_page(page))
    win.show()
    _pump()
    return win.doc


def _settings(win, values: dict) -> None:
    """Change rows of the Settings window and apply them, as its Apply does."""
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog

    d = SettingsDialog(win)
    try:
        for key, value in values.items():
            assert key in d._row_widgets, key
            d._set_row_value(key, value)
            assert d._row_value(key) == value, key
        d._apply(accept=False)
    finally:
        d.close()
        d.deleteLater()
    _pump(2)


def _idx(doc, name):
    hits = doc.find_objects_by_name(name)
    assert len(hits) == 1, (name, hits)
    return hits[0]


def _select(win, ix):
    """The canvas's selection (as a click on the page makes it)."""
    win._on_canvas_selection(list(ix))
    win.view.set_selection(list(ix))
    _pump(3)


def _rect(win, colour=0x808080, box=(300, 100, 380, 160)):
    i = win.doc.create_object("rectangle", box, None, colour=colour)
    win._refresh()
    _pump(2)
    return i


def _mouse(widget, kind, pos, mods=NOMOD):
    t = {
        "press": QtCore.QEvent.MouseButtonPress,
        "move": QtCore.QEvent.MouseMove,
        "release": QtCore.QEvent.MouseButtonRelease,
        "double": QtCore.QEvent.MouseButtonDblClick,
    }[kind]
    buttons = QtCore.Qt.NoButton if kind == "release" else LEFT
    p = QtCore.QPointF(pos)
    ev = QtGui.QMouseEvent(
        t,
        p,
        QtCore.QPointF(widget.mapToGlobal(pos)),
        QtCore.Qt.NoButton if kind == "move" else LEFT,
        buttons,
        mods,
    )
    QtWidgets.QApplication.sendEvent(widget, ev)


def _double_click(widget, pos):
    """A double-click as Qt delivers one: press, release, press, double-click, release."""
    for kind in ("press", "release", "press", "double", "release"):
        _mouse(widget, kind, pos)
    _pump(3)


# ------------------------------------------------------------------ the Objects panel
def _row_rect(dock, idx):
    tree = dock._tree
    item = dock._items[idx]
    tree.scrollToItem(item)
    _pump(2)
    return tree.visualRect(tree.indexFromItem(item, 0))


def _text_pos(dock, idx):
    look = dock._looks[idx]
    return dock._delegate.zones(_row_rect(dock, idx), idx, look.flags)["text"].center()


def _end_edit(tree):
    """Esc in the name editor that is open (the window may not be the active one)."""
    if tree.state() == EDITING:
        eds = [e for e in tree.viewport().findChildren(QtWidgets.QLineEdit) if e.isVisible()]
        assert eds, "no name editor"
        QTest.keyClick(eds[0], QtCore.Qt.Key_Escape)
        _pump(2)
        assert tree.state() != EDITING


def _shown(win, idx) -> bool:
    """Object ``idx`` lies in the canvas's viewport."""
    l, t, r, b = win.doc.selection_extent([idx], bounds=True)
    box = win.view.mapFromScene(QtCore.QRectF(l, t, r - l, b - t)).boundingRect()
    return win.view.viewport().rect().intersects(box)


def test_double_click_a_row(win, fx_page):
    doc = _page(win, fx_page, MANY)
    dock, tree = win.objects_dock, win.objects_dock._tree
    r = _idx(doc, "FxPlainRect")  # a plain rectangle
    view = win.view

    def away():
        # (far from the object, zoomed out: framing it zooms in)
        view.frame_rect(QtCore.QRectF(6000, 6000, 3000, 3000))
        _pump(2)
        assert not _shown(win, r)
        return view.transform().m11()

    # Renames it (the default)
    _double_click(tree.viewport(), _text_pos(dock, r))
    assert tree.state() == EDITING
    _end_edit(tree)
    # Zooms to the object
    _settings(win, {"objects/double_click": "zoom"})
    zoom = away()
    _double_click(tree.viewport(), _text_pos(dock, r))
    assert _shown(win, r) and view.transform().m11() > zoom
    assert tree.state() != EDITING
    # Scrolls to it: at the zoom it had
    _settings(win, {"objects/double_click": "scroll"})
    zoom = away()
    _double_click(tree.viewport(), _text_pos(dock, r))
    assert _shown(win, r) and view.transform().m11() == pytest.approx(zoom)
    assert win._modeless_for("objprops", r) is None and tree.state() != EDITING
    # Opens its properties, as Enter does
    _settings(win, {"objects/double_click": "props"})
    _double_click(tree.viewport(), _text_pos(dock, r))
    sheet = win._modeless_for("objprops", r)
    assert sheet is not None and sheet.isVisible()
    sheet.close()
    _pump(2)


def test_the_panel_shows_a_selection_made_elsewhere(win, fx_page):
    """Edit > Go to Object picks a genie's member (the tree opens the genie and scrolls to
    it); a click on the page selects an object far down the list (the tree scrolls). On
    FxMany (more than 50 roots)."""
    doc = _page(win, fx_page, MANY)
    dock, tree = win.objects_dock, win.objects_dock._tree
    g = _idx(doc, "FxEquipGenie2")  # the last genie of the page
    m = doc.page.objects[g].members[0]
    bar = tree.verticalScrollBar()

    def reset():
        _select(win, [])
        dock._items[g].setExpanded(False)
        tree.scrollToTop()
        _pump(2)
        assert bar.maximum() > 0 and bar.value() == 0

    def row_visible(i):
        item = dock._items[i]
        rect = tree.visualItemRect(item)
        return not rect.isEmpty() and tree.viewport().rect().intersects(rect)

    reset()
    win._goto_preview(m, centre=False)
    _pump(3)
    assert dock._items[g].isExpanded() and row_visible(m) and bar.value() > 0
    # a click on the page (the genie's own centre)
    reset()
    l, t, r, b = doc.selection_extent([g], bounds=True)
    win.view.pan_to(QtCore.QPointF((l + r) / 2, (t + b) / 2))
    _pump(2)
    pos = win.view.mapFromScene(QtCore.QPointF((l + r) / 2, (t + b) / 2))
    QTest.mouseClick(win.view.viewport(), LEFT, NOMOD, pos)
    _pump(3)
    assert win._sel == [g] and row_visible(g) and bar.value() > 0


def test_the_filter_comes_back_at_a_start(win, fx_page):
    _page(win, fx_page)
    dock = win.objects_dock
    next(a for a in dock._filter.menu_actions() if a.text().startswith("Genies (")).trigger()
    assert dock.filters() == ["kind:genie"]
    again = _window()  # ctgedit starts again
    try:
        assert again.objects_dock.filters() == ["kind:genie"]
    finally:
        _close(again)


# ------------------------------------------------------------------ styles
def _clean_styles():
    from ctgedit.ui.panels import styles_gallery as SG
    from ctgedit.ui.prefs.settings import app_settings

    for k in ("styles/list", "styles/shared_file"):
        app_settings().remove(k)
    SG.store().reload()


def test_pointing_at_a_style_previews_it(win, fx_page):
    from ctgedit.ui.panels.styles_gallery import StylesGallery

    _clean_styles()
    try:
        _page(win, fx_page)
        a = _rect(win)
        b = _rect(win, 0x404040, (420, 100, 500, 160))
        win.doc.set_line_width(a, 4)
        _select(win, [a])
        win.save_style("Thick")
        _pump(2)
        _select(win, [b])
        _pump(2)
        tile = win.props.findChild(StylesGallery).tiles[0]

        def point(on):
            ev = (
                QtGui.QEnterEvent(
                    QtCore.QPointF(4, 4),
                    QtCore.QPointF(4, 4),
                    QtCore.QPointF(tile.mapToGlobal(QtCore.QPoint(4, 4))),
                )
                if on
                else QtCore.QEvent(QtCore.QEvent.Leave)
            )
            QtWidgets.QApplication.sendEvent(tile, ev)
            _pump(2)

        point(True)
        assert win._style_preview is not None and win._style_preview[1] == [b]
        point(False)
        assert win._style_preview is None

        def strip_tips():
            strips = win.props.findChildren(QtWidgets.QWidget, "panelStyles")
            assert strips, "no style tiles in the Properties panel"
            return {g.toolTip() for g in strips}

        assert strip_tips() == {"Click a style to apply it. Point at one to see it on the page"}
        n = len(win.doc._undo)
        tile.click()
        assert len(win.doc._undo) == n + 1 and win.doc.appearance_of(b)["line_width"] == 4
    finally:
        _clean_styles()
