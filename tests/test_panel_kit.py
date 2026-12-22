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
