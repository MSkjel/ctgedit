"""One Object Properties sheet follows the selection; a pinned one stays on its object and
its object is marked on the canvas."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtWidgets  # noqa: E402
from qtkit import app as _app


def _pump(n=3):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


@pytest.fixture()
def win(fx_install):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1200, 800)
    w.show()
    w.open_document(fx_install.page("FxShapes"))
    _pump()
    yield w
    for dlg in list(w._dialogs.values()):
        dlg._ctg_dropped = True
        dlg.reject()
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _pump()


def _rects(win, n=2):
    out = [
        win.doc.create_object("rectangle", (20 + 60 * k, 20, 60 + 60 * k, 50), None, colour=0x336699)
        for k in range(n)
    ]
    win._refresh()
    return out


def _sheets(win):
    from ctgedit.ui.objprops import ObjectPropertiesDialog

    return [d for d in win._dialogs.values() if isinstance(d, ObjectPropertiesDialog)]


def test_the_sheet_follows_the_selection_and_applies_what_was_typed(win):
    a, b = _rects(win)
    win._set_selection([a])
    win.object_properties(a)
    sa = win._dialogs.get(("objprops", a))
    sa.move(max(0, sa.x() - 40), sa.y() + 30)
    geom = sa.geometry()
    sa._editors["COMMENT"].setText("typed")
    win._set_selection([b])  # typed values not applied: it stays, its object marked
    assert _sheets(win) == [sa] and win.view._sheet_marks == (a,)
    assert sa._editors["COMMENT"].text() == "typed"
    win.object_properties(b)  # asked for another object: applied first, then it moves on
    assert win.doc.object_properties(a).get("COMMENT") == "typed"
    sb = win._dialogs.get(("objprops", b))
    assert sb is not None and _sheets(win) == [sb]
    assert sb.geometry().topLeft() == geom.topLeft()  # where the sheet was
    assert win.view._sheet_marks == ()  # (its object is the one selected)
    win._set_selection([a])  # nothing typed: it follows
    assert [s._ctg_index for s in _sheets(win)] == [a]
    win._set_selection([a, b])  # several: it stays
    assert [s._ctg_index for s in _sheets(win)] == [a]
    win._set_selection([b])
    win.object_properties(a)  # another object's sheet: the same one window
    assert [s._ctg_index for s in _sheets(win)] == [a]


def test_a_pinned_sheet_stays_and_its_object_is_marked(win):
    a, b, c = _rects(win, 3)
    win._set_selection([a])
    win.object_properties(a)
    sa = win._dialogs.get(("objprops", a))
    sa.set_pinned(True)
    assert win.view._sheet_marks == (a,)
    win.view.viewport().grab()  # (the mark paints)
    win._set_selection([b])
    assert _sheets(win) == [sa]  # pinned: it does not follow, no other opens by itself
    win.object_properties(b)
    sb = win._dialogs.get(("objprops", b))
    assert sb is not None and set(_sheets(win)) == {sa, sb}
    win._set_selection([c])
    assert win._dialogs.get(("objprops", c)) is not None and sa in _sheets(win)
    sa.set_pinned(False)  # it follows now; the other following sheet goes
    assert _sheets(win) == [sa] and win.view._sheet_marks == (a,)  # (not the one selected)
    win._set_selection([b])
    assert [s._ctg_index for s in _sheets(win)] == [b] and win.view._sheet_marks == ()
    sa = _sheets(win)[0]
    sa.reject()
    _pump()
    assert not _sheets(win)


def test_the_following_sheet_keeps_its_page_and_scroll(win):
    a, b = _rects(win)
    win._set_selection([a])
    win.object_properties(a)
    sheet = _sheets(win)[0]
    first = sheet.current_page_id()
    page = "fill_level" if "fill_level" in sheet.page_ids() else sheet.page_ids()[-1]
    assert page != first
    sheet.show_page(page)
    _pump()
    sheet.resize(sheet.width(), 260)
    _pump()
    outer = sheet._tabs.currentWidget()
    bar = outer.currentWidget().verticalScrollBar()
    bar.setValue(bar.maximum())
    at = bar.value()
    assert at > 0
    win._set_selection([b])
    _pump()
    now = _sheets(win)
    assert now == [sheet] and sheet.isVisible()  # the same window
    assert sheet._ctg_index == b and sheet.current_page_id() == page
    assert sheet._tabs.currentWidget().currentWidget().verticalScrollBar().value() == at
    assert win._dialogs.get(("objprops", b)) is sheet and win._dialogs.get(("objprops", a)) is None


def test_the_reused_sheet_edits_the_object_it_shows(win):
    a, b = _rects(win)
    win.doc.ensure_property(a, "COMMENT", "first")
    win._refresh()
    win._set_selection([a])
    win.object_properties(a)
    sheet = _sheets(win)[0]
    assert sheet._editors["COMMENT"].text() == "first"
    win._set_selection([b])
    assert sheet._editors["COMMENT"].text() == "" and not sheet.has_pending_edits()
    sheet._editors["COMMENT"].setText("second")
    assert sheet.apply()
    assert win.doc.object_properties(a).get("COMMENT") == "first"
    assert win.doc.object_properties(b).get("COMMENT") == "second"
    win._set_selection([a])
    assert sheet._editors["COMMENT"].text() == "first" and not sheet.has_pending_edits()


def test_an_object_of_another_kind_keeps_the_page_when_it_has_it(win):
    a, b = _rects(win)
    t = win.doc.create_object("text", (20, 120, 80, 140), None, colour=0x336699, text="abc")
    win._refresh()
    win._set_selection([a])
    win.object_properties(a)
    sheet = _sheets(win)[0]
    common = "visibility"
    assert common in sheet.page_ids()
    sheet.show_page(common)
    win._set_selection([t])
    _pump()
    place = sheet.geometry()
    (sheet,) = _sheets(win)
    assert sheet._ctg_index == t and sheet.current_page_id() == common
    assert sheet.geometry() == place
    # a page only a text has, then a rectangle, then the text again: the page comes back
    sheet.show_page("display_value")
    win._set_selection([b])
    (sheet,) = _sheets(win)
    assert sheet._ctg_index == b and sheet.current_page_id() == sheet.page_ids()[0]
    win._set_selection([t])
    (sheet,) = _sheets(win)
    assert sheet.current_page_id() == "display_value"
