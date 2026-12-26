"""A menu's headings show their text."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402
from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402
from qtkit import app as _app  # noqa: E402


@pytest.fixture
def menu():
    from ctgedit.ui.style import theme

    theme.apply_theme(_app(), "dark", 1.0)
    m = QtWidgets.QMenu()
    yield m
    m.close()
    m.deleteLater()


def _labels(m):
    return [w for w in m.findChildren(QtWidgets.QLabel) if w.objectName() == "MenuHeading"]


def test_a_heading_shows_its_text_above_its_commands(menu):
    from ctgedit.ui.menu_heading import add_heading

    assert len(add_heading(menu, "First")) == 1  # (no line at the top)
    one = menu.addAction("One")
    line, _heading = add_heading(menu, "Second")
    two = menu.addAction("Two")
    assert line.isSeparator()
    menu.popup(QtCore.QPoint(10, 10))
    _app().processEvents()
    first, second = _labels(menu)
    assert first.isVisible() and first.text() == "First" and first.height() >= first.sizeHint().height()
    assert first.y() < menu.actionGeometry(one).top() < second.y() < menu.actionGeometry(two).top()


def test_the_arrow_keys_pass_a_heading_by(menu):
    from ctgedit.ui.menu_heading import add_heading

    add_heading(menu, "First")
    one = menu.addAction("One")
    add_heading(menu, "Second")
    two = menu.addAction("Two")
    menu.popup(QtCore.QPoint(10, 10))
    _app().processEvents()
    seen = []
    for _ in range(3):
        QtTest.QTest.keyClick(menu, QtCore.Qt.Key_Down)
        seen.append(menu.activeAction())
    assert seen == [one, two, one]


def test_the_window_menu_keeps_one_heading_each_time_it_opens(fx_page):
    from ctgedit.ui.main_window import MainWindow

    win = MainWindow()
    try:
        win.open_document(fx_page("FxShapes"))
        for _ in range(3):
            win._fill_window_list()
            _app().sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete)
        assert [w.text() for w in _labels(win._window_menu)] == ["Pages"]
    finally:
        MainWindow.instances.remove(win)
        win.deleteLater()
