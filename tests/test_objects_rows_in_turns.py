"""The Objects rows of a large page come in turns of the event loop, after the page shows."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtWidgets  # noqa: E402
from qtkit import app as _app


@pytest.fixture()
def page(fx_install):
    """FxLarge: 1,191 records in few top-level objects (genies)."""
    from ctgedit.editing import EditableDocument

    return EditableDocument.open(fx_install.page("FxLarge", "FxPerf")).page


@pytest.fixture()
def dock(monkeypatch):
    _app()
    from ctgedit.ui.panels.objects_dock import ObjectsDock

    monkeypatch.setattr(ObjectsDock, "BATCH_FROM", 1000)
    monkeypatch.setattr(ObjectsDock, "BATCH_ROWS", 60)
    d = ObjectsDock()
    d.resize(300, 400)
    d.show()
    yield d
    d.set_page(None, [])
    d.hide()


def _turns(dock):
    """Run the event loop until every row is made."""
    for _ in range(1000):
        if not dock.rows_coming():
            return
        QtWidgets.QApplication.processEvents()
    raise AssertionError("the rows never end")


def _rows(dock):
    return [(i, it.text(0), dock._row_parent[i]) for i, it in sorted(dock._items.items())]


def _whole(page):
    """The rows as one go makes them (a panel that does not show)."""
    from ctgedit.ui.panels.objects_dock import ObjectsDock

    d = ObjectsDock()
    d.set_page(page, [])
    assert not d.rows_coming()
    return d


def test_a_page_of_many_records_in_few_objects_gets_its_rows_in_turns(page, dock):
    from ctgedit.ui.panels.panel_kit import count_text

    whole = _rows(_whole(page))
    largest = max(len(dock._unit_rows(page, r)) for r in page.roots())
    limit = dock.BATCH_ROWS + largest
    assert len(page.roots()) < 1000 < len(page.objects)
    assert len(whole) > 2 * limit
    dock.set_page(page, [])
    assert dock.rows_coming() and 0 < len(dock._items) < limit
    # (the count is the page's from the start)
    assert dock._count.text() == count_text(len(whole), len(whole), "object")
    _turns(dock)
    assert _rows(dock) == whole


def test_the_page_s_selection_does_not_make_the_rows_at_once(page, dock):
    """A click on the page while its rows come: they go on in turns, then its row is
    selected and in view."""
    dock.set_page(page, [])
    late = max(r for r in page.roots() if r not in dock._items)
    first = len(dock._items)
    dock.set_selection([late])
    assert dock.rows_coming() and len(dock._items) == first
    _turns(dock)
    assert dock._selected_indices() == [late] == dock.selection_order()
    item = dock._items[late]
    assert dock._tree.viewport().rect().intersects(dock._tree.visualItemRect(item))
    # a row chosen in the panel meanwhile stays chosen
    dock.set_page(page, [])
    early = min(dock._items)
    dock._items[early].setSelected(True)
    _turns(dock)
    assert dock._selected_indices() == [early]


def test_a_reader_meanwhile_sees_every_row(page, dock):
    want = _whole(page).listed()
    dock.set_page(page, [want[-1]])
    assert dock.rows_coming()
    assert dock.listed() == want
    assert not dock.rows_coming() and dock._selected_indices() == [want[-1]]
    # a tab left meanwhile: a part of the rows is never kept
    dock.set_page(page, [])
    assert dock.rows_coming()
    assert dock.detach_rows() is None and dock._tree.topLevelItemCount() == 0
    QtWidgets.QApplication.processEvents()
    assert not dock._items


def test_a_search_meanwhile_applies_to_every_row(page, dock):
    dock.set_page(page, [])
    made = len(dock._items)
    dock._search.setText("AN 1")
    dock._search.flush()
    assert dock.rows_coming() and len(dock._items) == made
    _turns(dock)
    got = dock.listed()
    ref = _whole(page)
    ref._search.setText("AN 1")
    ref._search.flush()
    assert got and got == ref.listed()


def test_with_a_filter_on_no_row_shows_before_it_is_known_which_do(page, dock):
    roots = page.roots()
    dock._filter_keys = ["state:selected"]
    dock.set_page(page, [roots[-1]])
    assert dock.rows_coming() and dock._tree.topLevelItemCount() == 0
    _turns(dock)
    shown = [i for i, it in dock._items.items() if not dock._row_hidden(it) and it.parent() is None]
    assert shown == [roots[-1]]


def test_the_tag_and_library_lists_start_after_the_rows(monkeypatch, fx_install):
    """A large page opened: the panels come in turns of their own, and no thread reads tables
    for the Tags and Library panels before the Objects rows are made."""
    import time

    _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.panels.library_panel import LibraryPanel
    from ctgedit.ui.panels.objects_dock import ObjectsDock
    from ctgedit.ui.panels.properties import PropertyPanel
    from ctgedit.ui.panels.tags_dock import _Loader

    monkeypatch.setattr(MainWindow, "DEFER_POST_OPEN", True)
    monkeypatch.setattr(MainWindow, "PANELS_AFTER_PAINT", 1000)
    monkeypatch.setattr(ObjectsDock, "BATCH_FROM", 1000)
    monkeypatch.setattr(ObjectsDock, "BATCH_ROWS", 60)
    w = MainWindow()
    w.resize(1400, 900)
    seen = []

    def note(owner, name, what):
        fn = getattr(owner, name)

        def run(self, *a, **k):
            if w.doc is not None:
                seen.append((what, w._page_opening(), len(w.objects_dock._items)))
            return fn(self, *a, **k)

        monkeypatch.setattr(owner, name, run)

    note(_Loader, "start", "tags")
    note(LibraryPanel, "ensure_loaded", "library")
    note(PropertyPanel, "set_target", "form")
    try:
        w.show()
        w.dock_tags.show()
        w.dock_tags.raise_()
        QtWidgets.QApplication.processEvents()
        w.open_document(fx_install.page("FxLarge", "FxPerf"))
        assert seen == [] and w._page_opening()
        end = time.perf_counter() + 20
        while time.perf_counter() < end and not any(s[0] == "tags" for s in seen):
            QtWidgets.QApplication.processEvents()
        total = len(w.objects_dock._items)
        assert not w._page_opening()
        form = next(s for s in seen if s[0] == "form")
        assert 0 < form[2] < total  # (a turn of its own, between the rows)
        assert all(s[1:] == (False, total) for s in seen if s[0] in ("tags", "library"))
    finally:
        for e in w._docs:
            e["doc"].dirty = False
        MainWindow.instances.remove(w)
        w.hide()
