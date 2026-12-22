"""The menus: their icons, their size and the selection filter's choices."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore  # noqa: E402
from qtkit import app as _app

#: the page a window opens (any page gives it a document
#: window); the fake install's FxShapes (FxMain)
PAGE = "FxShapes"


def _pump(n=6):
    app = _app()
    for _ in range(n):
        app.processEvents()


def _window(fx_page=None, page=True):
    """A shown MainWindow; with ``fx_page`` (the fixture) and ``page`` it opens PAGE of the
    test's copy of the fake install."""
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.show()
    if page and fx_page is not None:
        w.open_document(fx_page(PAGE))
    _pump()
    return w


def _close(w):
    from ctgedit.ui.main_window import MainWindow

    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()


# --------------------------------------------------------------------------- plan_layout
# --------------------------------------------------------------------------- the window
def test_the_selection_filter_is_two_groups_of_choices(fx_page):
    """Edit > Select > Select Only and Selection Box."""
    w = _window(fx_page)
    try:
        assert [a.text() for a in w.sel_filter.actions][:2] == ["Everything", "Lines and pipes"]
        w.sel_filter.actions[3].trigger()
        assert w.sel_filter.currentIndex() == 3
        assert w.view._kind_filter is not None
        w.sel_marquee.actions[2].trigger()
        assert w.view._marquee_mode == "touch"
        w.sel_filter.setCurrentIndex(0)
        w.sel_marquee.setCurrentIndex(0)
        assert w.view._kind_filter is None
    finally:
        _close(w)


def test_every_menu_command_has_an_icon_and_checkables_show_a_check():
    w = _window(page=False)
    try:
        # the menus filled at run time (recent pages, styles, labels, the window list)
        dynamic = {
            id(m) for m in (w._mru_menu, w._import_recent_menu, w.styles_menu, w.labels_menu, w._window_menu)
        }
        no_icon, checkable = [], []

        def walk(menu):
            if id(menu) in dynamic:
                return
            for a in menu.actions():
                if a.menu() is not None:
                    walk(a.menu())
                elif a.isSeparator():
                    continue
                elif a.isCheckable():
                    checkable.append(a)
                elif a.icon().isNull():
                    no_icon.append(a.text())

        for top in w.menuBar().actions():
            if top.menu() is not None:
                walk(top.menu())
        assert not no_icon, no_icon
        assert all(not a.isIconVisibleInMenu() for a in checkable)
    finally:
        _close(w)


def test_the_menus_fit_a_small_laptop_and_their_icons_stand_clear_of_the_edge():
    """1920x1080 at 150 % leaves 680 px above the taskbar."""
    from ctgedit.ui.style import theme

    theme.apply_theme(_app(), "dark", 1.0)
    w = _window(page=False)
    try:
        for a in w.menuBar().actions():
            if a.menu():
                a.menu().ensurePolished()
                assert a.menu().sizeHint().height() <= 680, a.text()
        m = w.menuBar().actions()[0].menu()
        m.popup(QtCore.QPoint(0, 0))
        _pump(2)
        img = m.grab().toImage()
        row = m.actionGeometry(w.act_open)
        m.close()
        ground = theme.color("panel").rgb()
        used = [
            x
            for x in range(2, 120)
            if any(img.pixel(x, y) != ground for y in range(row.top() + 2, row.bottom() - 1))
        ]
        gaps = [b - a for a, b in zip(used, used[1:]) if b - a > 6]
        assert used[0] >= 8, "the icon touches the menu's edge"
        assert gaps and gaps[0] <= 14, "the text stands far from its icon"
    finally:
        _close(w)
