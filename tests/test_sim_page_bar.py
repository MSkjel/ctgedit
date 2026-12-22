"""The Simulate window in a narrow window and with large text: every button of its page bar
stays in reach, and no tab of its panels is cut off."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402
from PySide6 import QtWidgets  # noqa: E402
from qtkit import app as _app  # noqa: E402


def _pump(n=6):
    app = _app()
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def sim():
    app = _app()
    from ctgedit.ui.simulate.window import SimulateWindow
    from ctgedit.ui.style import theme

    theme.apply_theme(app, "dark", 1.0)
    w = SimulateWindow()
    w.resize(1366, 740)
    w.show()
    _pump()
    yield w
    theme.apply_theme(app, "dark", 1.0)
    w.close()
    w.deleteLater()


def _entries(entries):
    out = []
    for e in entries:
        menu = e if isinstance(e, QtWidgets.QMenu) else (e.menu() if e is not None else None)
        if menu is not None:
            out += _entries(menu.actions())
        elif e is not None and not e.isSeparator():
            out.append(e)
    return out


def _commands(bar):
    return [a for a in bar.row.actions()] + _entries([bar.scenario_menu, bar.panels_menu])


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_every_command_of_the_page_bar_is_in_reach_at_any_width(sim, scale):
    from ctgedit.ui.style import theme

    theme.apply_theme(_app(), "dark", scale)
    _pump()
    row = sim.page_bar.row
    every = _commands(sim.page_bar)
    assert len(every) >= 14
    for width in (1366, 1024, 900, 683, 500, 400):
        row.resize(width, row.height())
        shown = row.shown_widgets()
        boxes = [w.geometry() for w in shown]
        assert all(row.rect().contains(b) for b in boxes), width
        assert all(a.right() < b.left() for a, b in zip(boxes, boxes[1:])), width
        assert all(w.width() >= w.minimumSizeHint().width() for w in shown), width
        on_row = [a for w in shown if w is not row.more_button() for a in _entries(w.commands())]
        lost = [a.text() for a in every if a not in on_row + _entries(row.overflow_entries("left"))]
        assert not lost, width
        # the way back to a closed panel always stays
        assert sim.page_bar.panels_button in shown, width


def test_the_names_go_before_the_buttons(sim):
    row = sim.page_bar.row
    row.resize(1600, row.height())
    assert all(w.named() for w in row.shown_widgets())
    n = len(row.shown_widgets())
    row.resize(520, row.height())
    assert len(row.shown_widgets()) == n and not any(w.named() for w in row.shown_widgets())


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_no_tab_of_the_panels_is_cut_off(sim, scale):
    from ctgedit.ui.style import theme

    theme.apply_theme(_app(), "dark", scale)
    for width in (1366, 911):
        sim.resize(width, 700)
        _pump(10)
        tabs = [t for t in sim.findChildren(QtWidgets.QTabWidget) if "Watch" in _titles(t)]
        assert tabs
        for t in tabs:
            bar = t.tabBar()
            assert bar.width() >= bar.sizeHint().width(), width
            last = bar.tabRect(bar.count() - 1)
            assert bar.mapTo(sim, last.bottomRight()).x() < sim.width(), width
            area = t.parentWidget()  # (the scroll area's viewport)
            assert t.x() >= 0 and bar.mapTo(area, last.bottomRight()).x() <= area.width(), width


def _titles(tabs):
    return [tabs.tabText(k) for k in range(tabs.count())]
