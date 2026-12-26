"""The menu bar by keyboard: Alt and a letter, Alt alone, then letters and arrows."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import re  # noqa: E402

import pytest  # noqa: E402
from PySide6 import QtTest, QtWidgets  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from qtkit import app as _app  # noqa: E402


def _pump(n=6):
    for _ in range(n):
        _app().processEvents()


@pytest.fixture
def win(fx_page):
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.style import theme

    theme.apply_theme(_app(), "dark", 1.0)  # (its style sheet draws the focus ring)
    w = MainWindow()
    w.resize(1366, 740)
    w.show()
    w.open_document(fx_page("FxShapes"))
    w.activateWindow()
    _pump()
    yield w
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()


def _key(k, mod=Qt.NoModifier):
    QtTest.QTest.keyClick(_app().activePopupWidget() or _app().focusWidget(), k, mod)
    _pump()


def _tap_alt():
    QtTest.QTest.keyPress(_app().focusWidget(), Qt.Key_Alt, Qt.AltModifier)
    QtTest.QTest.keyRelease(_app().focusWidget(), Qt.Key_Alt)
    _pump()


def _open_menu() -> str:
    m = _app().activePopupWidget()
    return m.title().replace("&", "") if m is not None else ""


def test_alt_and_a_letter_opens_its_menu_and_it_stays(win):
    tree = win.objects_dock.findChild(QtWidgets.QTreeWidget)
    for start in (win.view, tree):
        start.setFocus(Qt.TabFocusReason)
        for letter, title in ((Qt.Key_F, "File"), (Qt.Key_X, "Text"), (Qt.Key_T, "Tools")):
            _key(letter, Qt.AltModifier)
            assert _open_menu() == title
            _app().activePopupWidget().close()
            _key(Qt.Key_Escape)
        assert start.hasFocus()


def test_alt_alone_then_a_letter_or_the_arrows(win):
    bar = win.menuBar()
    win.view.setFocus()
    _tap_alt()
    assert bar.hasFocus() and bar.activeAction().text() == "&File"
    # a letter opens its menu, not the drawing tool that has the same key
    _key(Qt.Key_F)
    assert _open_menu() == "File" and win.view.tool() == "select"
    _key(Qt.Key_Escape)
    _key(Qt.Key_Right)
    assert bar.activeAction().text() == "&Edit"
    _key(Qt.Key_Left)
    _key(Qt.Key_Down)
    assert _open_menu() == "File"
    _key(Qt.Key_Escape)
    _key(Qt.Key_Escape)
    assert win.view.hasFocus() and bar.activeAction() is None


def test_no_two_menus_share_a_letter(win):
    letters = [re.search("&(.)", a.text()).group(1).lower() for a in win.menuBar().actions()]
    assert len(set(letters)) == len(letters), letters
