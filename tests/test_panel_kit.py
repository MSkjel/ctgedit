"""The panels' shared pieces (ui/panels/panel_kit): the count line, the Filter button, and
the one checks panel that Page Checks and Workspace Checks both are."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtWidgets  # noqa: E402


def _app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_the_count_line_says_shown_of_total():
    from ctgedit.ui.panels.panel_kit import count_text

    assert count_text(40, 40, "tag") == "40 tags"
    assert count_text(3, 40, "tag") == "3 of 40 tags"
    assert count_text(0, 0, "tag") == "No tags"


def test_the_filter_button_counts_its_filters_and_clears_them():
    from ctgedit.ui.panels.panel_kit import CLEAR_FILTERS, FilterButton

    _app()

    class Two(FilterButton):
        def __init__(self):
            self.on = set()
            super().__init__()

        def sections(self):
            return [("Kinds", [(k, k.title(), k in self.on, True, "") for k in ("a", "b")])]

        def set_entry(self, key, checked):
            (self.on.add if checked else self.on.discard)(key)

        def clear_all(self):
            self.on.clear()

        def active(self):
            return len(self.on)

    f = Two()
    f.sync()
    assert f.text() == "Filter"
    next(a for a in f.menu_actions() if a.text() == "A").trigger()
    assert f.on == {"a"} and f.text() == "Filter (1)"
    clear = next(a for a in f.menu_actions() if a.text() == CLEAR_FILTERS)
    assert clear.isEnabled()
    clear.trigger()
    assert not f.on and f.text() == "Filter"

    # a click on a tick box switches it and the menu stays; one on the name is that one alone
    from PySide6 import QtCore
    from PySide6.QtTest import QTest

    f._fill()
    f.menu_.popup(QtCore.QPoint(0, 0))
    a, b = f.menu_.actions()[1:3]

    def click(act, on_tick):
        r, tick = f.menu_.actionGeometry(act), f.menu_.tick_rect(act)
        at = tick.center() if on_tick else QtCore.QPoint(tick.right() + 8, r.center().y())
        QTest.mouseClick(f.menu_, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, at)

    click(a, True)
    click(b, True)
    assert f.on == {"a", "b"} and f.menu_.isVisible() and f.menu_.actions()[-1].isEnabled()
    QTest.keyClick(f.menu_, QtCore.Qt.Key_Space)  # (the one the mouse is on)
    assert f.on == {"a"} and f.menu_.isVisible()
    click(b, False)
    assert f.on == {"b"} and not f.menu_.isVisible() and f.text() == "Filter (1)"
    f.menu_.popup(QtCore.QPoint(0, 0))
    click(f.menu_.actions()[2], False)
    assert not f.on
