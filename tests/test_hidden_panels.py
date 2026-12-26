"""The Objects and Properties panels: what an edit or a selection reads again, and nothing
at all while the window hides them."""

import weakref

import pytest
from qtkit import app as _app, collect


def _pump(n=6):
    from PySide6 import QtCore, QtWidgets

    for _ in range(n):
        QtWidgets.QApplication.processEvents()
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)


@pytest.fixture()
def win(fx_page):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1300, 850)
    w.show()
    w.open_document(fx_page("FxLarge", "FxPerf"))
    _pump()
    yield w
    for e in w._docs:
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


def _counted(monkeypatch, obj, name):
    calls, real = [], getattr(obj, name)
    monkeypatch.setattr(obj, name, lambda *a, **k: calls.append(a) or real(*a, **k))
    return calls


def _plain(w, n=1):
    page = w.doc.page
    return [
        i
        for i in page.roots()
        if page.objects[i].kind.value in ("rectangle", "ellipse", "line", "text")
        and not page.objects[i].raw.get("_from_template")
        and not w._unit_locked(i)
    ][:n]


def _rows(dock):
    from ctgedit.ui.panels.objects_dock import _A11Y_ROLE, KEYWORDS_ROLE

    out, stack = [], [dock._tree.invisibleRootItem()]
    while stack:
        it = stack.pop()
        for k in range(it.childCount()):
            c = it.child(k)
            texts = tuple(c.text(n) for n in range(dock._tree.columnCount()))
            out.append((c.data(0, 0x100), texts, c.data(0, KEYWORDS_ROLE), c.data(0, _A11Y_ROLE)))
            stack.append(c)
    return sorted(out, key=lambda r: r[0]), dict(dock._looks)


def _fresh(w):
    from ctgedit.ui.panels.objects_dock import ObjectsDock

    dock = ObjectsDock()
    dock.genie_values, dock.selectable = w.objects_dock.genie_values, w.objects_dock.selectable
    dock.set_page(w.doc.page, list(w._sel), hidden=w._hidden_roots)
    return _rows(dock)


@pytest.mark.parametrize("columns", [["object"], ["object", "an", "tag", "position"]])
def test_a_structural_edit_reads_only_the_rows_that_changed(win, monkeypatch, columns):
    dock = win.objects_dock
    try:
        dock.set_columns(columns)
        win._refresh()  # (other columns: every row again)
        many = len(dock._items)
        assert many > 500
        # (every edit rebuilds the tree, as one that moves most of the page's rows does)
        monkeypatch.setattr(dock, "PATCH_SHARE", 0)
        read = _counted(monkeypatch, dock, "_row_look")
        win._set_selection(_plain(win))
        for step in (win.act_front.trigger, win.undo, win.act_del.trigger, win.undo):
            read.clear()
            step()
            assert len(read) < many / 20, step
            assert _rows(dock) == _fresh(win)
    finally:
        dock.set_columns(["object"])


def test_the_hidden_objects_panel_follows_when_it_shows(win, monkeypatch):
    dock = win.objects_dock
    win.dock_objects.hide()
    _pump()
    read = _counted(monkeypatch, dock, "_row_look")
    one = _plain(win)
    win._set_selection(one)
    win.act_del.trigger()
    win.act_dup.trigger()
    _pump()
    assert not read and one[0] not in win._sel
    win.dock_objects.show()
    _pump()
    assert _rows(dock) == _fresh(win)
    # something reading a hidden panel's rows gets the page as it is
    win.dock_objects.hide()
    win._set_selection(_plain(win))
    win.act_del.trigger()
    assert dock.filter_counts() is not None
    assert _rows(dock) == _fresh(win)


def test_the_hidden_properties_panel_builds_nothing_until_it_shows(win, monkeypatch):
    props = win.props
    built = _counted(monkeypatch, props, "_build_root")
    win.dock_props.hide()
    _pump()
    for i in _plain(win, 5):
        win._set_selection([i])
        _pump()
    assert not built and props._geom == {}
    win.dock_props.show()
    _pump()
    assert len(built) == 1 and props._built_key == props._build_key()
    x = win.doc.page.objects[win._sel[0]].geometry
    assert x is not None and props._geom


def test_hidden_panels_keep_no_closed_page(win, fx_page):
    from ctgedit.infra import gcguard

    gcguard.install()  # (as the program: the open page is set aside)
    win.dock_objects.hide()
    win.dock_props.hide()
    first = weakref.ref(win.doc)
    win._set_selection(_plain(win))
    win.act_del.trigger()
    win.doc.dirty = False
    assert win.open_page(fx_page("FxShapes"))
    assert win._close_doc_tab(0)
    _pump()
    collect()
    assert first() is None
