"""Where the keys go: Delete, Esc and Tab with the focus in a panel, and the focus that comes
back to the page after a tool is armed or a colour picked."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402
from test_canvas_select_ux import _close, _open, _pump  # noqa: E402

Key = QtCore.Qt.Key


@pytest.fixture()
def win(tmp_path, fx_page):
    w = _open(tmp_path, fx_page("FxTplBlank"))
    w.activateWindow()
    _pump()
    yield w
    _close(w)


def _focus():
    return QtWidgets.QApplication.focusWidget()


def _on_page(w):
    return _focus() is w.view


def _press(key, mods=QtCore.Qt.NoModifier):
    QtTest.QTest.keyClick(_focus(), key, mods)
    _pump(3)


def _rect(w):
    i = w.doc.create_object("rectangle", (100, 420, 160, 460), None, colour=0x3366CC)
    w._refresh()
    w._set_selection([i])
    return i


def _show(dock, widget):
    dock.show()
    dock.raise_()
    _pump(4)
    widget.setFocus()
    _pump(2)
    assert _focus() is widget


@pytest.mark.parametrize("panel", ["library", "tags", "history"])
def test_delete_in_a_panel_leaves_the_page_alone(win, panel):
    from PySide6.QtWidgets import QAbstractItemView

    _rect(win)
    n = len(win.doc.page.objects)
    dock = getattr(win, "dock_" + panel)
    dock.show()
    dock.raise_()
    _pump(4)
    inner = next(v for v in dock.findChildren(QAbstractItemView) if v.isVisible())
    _show(dock, inner)
    _press(Key.Key_Delete)
    assert len(win.doc.page.objects) == n
    # floating, the panel is a window of its own
    dock.setFloating(True)
    dock.activateWindow()
    _show(dock, inner)
    _press(Key.Key_Delete)
    assert len(win.doc.page.objects) == n
    win.act_del.trigger()  # (the command itself: its menu item, a button)
    assert len(win.doc.page.objects) == n - 1


@pytest.mark.parametrize("where", ["canvas", "objects"])
def test_delete_on_the_page_and_in_the_objects_panel_deletes(win, where):
    _rect(win)
    n = len(win.doc.page.objects)
    if where == "canvas":
        win.view.setFocus()
    else:
        _show(win.dock_objects, win.objects_dock._tree)
    _press(Key.Key_Delete)
    assert len(win.doc.page.objects) == n - 1


def test_a_tool_armed_from_a_panel_gives_the_page_the_focus(win):
    _show(win.dock_library, win.library_dock.search_field())
    win._arm_symbol_placement("fx_lib", "fx_lamp", "ctm")
    _pump(2)
    assert _on_page(win) and win.view.tool() == "symbol"
    _press(Key.Key_Escape)
    assert win.view.tool() == "select"


@pytest.mark.parametrize("panel", ["library", "tags", "objects", "history"])
def test_esc_in_a_panel_disarms_the_tool_and_returns_to_the_page(win, panel):
    from PySide6.QtWidgets import QAbstractItemView

    i = _rect(win)
    win._set_tool("rectangle")
    dock = getattr(win, "dock_" + panel)
    dock.show()
    dock.raise_()
    _pump(4)
    _show(dock, next(v for v in dock.findChildren(QAbstractItemView) if v.isVisible()))
    _press(Key.Key_Escape)
    assert win.view.tool() == "select" and _on_page(win)
    assert win._sel == [i]  # (the next Esc deselects)
    _press(Key.Key_Escape)
    assert win._sel == []


def test_a_colour_picked_in_properties_gives_the_page_the_focus(win, monkeypatch):
    from ctgedit.ui import colour_picker
    from ctgedit.ui.colour_picker import ColourButton

    i = _rect(win)
    _pump(4)
    swatches = [
        b
        for b in win.props.findChildren(ColourButton)
        if b.isVisible() and b.focusPolicy() & QtCore.Qt.TabFocus
    ]
    b = swatches[0]
    # closed without a colour: the focus stays in the panel
    monkeypatch.setattr(colour_picker, "choose_colour", lambda *_a, **_k: None)
    b.setFocus()
    b.click()
    assert win.props.isAncestorOf(_focus())
    monkeypatch.setattr(colour_picker, "choose_colour", lambda *_a, **_k: (0xFF0000, None))
    b.click()
    _pump(4)
    assert _on_page(win)
    x = win.doc.page.objects[i].geometry.x
    _press(Key.Key_Right)
    win.commit_nudge()
    assert win.doc.page.objects[i].geometry.x > x


def _dock_of(w):
    while w is not None and not isinstance(w, QtWidgets.QDockWidget):
        w = w.parentWidget()
    return w


@pytest.mark.parametrize("back", [False, True])
def test_tab_skips_the_panels_behind_a_tab_and_leaves_tables(win, back):
    hidden = {win.dock_library, win.dock_tags}
    win.dock_objects.raise_()
    _pump(4)
    assert all(d.visibleRegion().isEmpty() and d.isVisible() for d in hidden)
    win.objects_dock._tree.setFocus()
    seen = set()
    for _ in range(120):
        _press(Key.Key_Backtab if back else Key.Key_Tab, *([QtCore.Qt.ShiftModifier] if back else []))
        f = _focus()
        assert _dock_of(f) not in hidden, f
        seen.add(f)
        if _on_page(win):
            break
    assert _on_page(win) or len(seen) > 5
    # shown, the Tags panel is reached and Tab leaves its table
    win.dock_tags.raise_()
    _pump(4)
    table = win.tags_dock._table
    table.setFocus()
    _press(Key.Key_Tab)
    assert _focus() is not table


def test_tab_leaves_every_table():
    from ctgedit.ui import tables

    t = QtWidgets.QTableWidget(2, 2)
    tables.make_resizable(t, "test/focus")
    assert not t.tabKeyNavigation()


def test_the_keys_reach_a_floating_panel_and_leave_it(win):
    win.dock_objects.show()
    win.dock_objects.setFloating(True)
    _pump(4)
    win.activateWindow()
    win.view.setFocus()
    _pump(2)
    _press(Key.Key_1, QtCore.Qt.AltModifier)
    assert win.dock_objects.isAncestorOf(_focus()) and win.dock_objects.isActiveWindow()
    _press(Key.Key_4, QtCore.Qt.AltModifier)
    assert win.dock_props.isAncestorOf(_focus()) and win.isActiveWindow()
    _press(Key.Key_1, QtCore.Qt.AltModifier)
    _press(Key.Key_0, QtCore.Qt.AltModifier)
    assert _on_page(win) and win.isActiveWindow()
    # Next Panel: round every panel shown and back to the page
    seen = []
    while not seen or not _on_page(win):
        _press(Key.Key_F6, QtCore.Qt.ControlModifier)
        dock = _dock_of(_focus())
        seen.append(dock.objectName() if dock is not None else "")
        assert len(seen) < 8, seen
    assert {"dock_objects", "dock_library", "dock_props"} <= set(seen)
