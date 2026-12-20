"""The editor window's unified pieces: the questions (save over, a notice, a destructive
choice), the shared texts, the command icons and names, the ribbon's group names, the canvas
chip and washes."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from qtkit import app as _app


def _pump(n=3):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


@pytest.fixture()
def win():
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1200, 800)
    w.show()
    _pump()
    yield w
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


def _answer(monkeypatch, label, seen):
    """QMessageBox.exec answered by the button ``label`` (None: Esc), the box kept in ``seen``."""

    def run(box):
        seen.append(box)
        for b in box.buttons():
            if label is not None and b.text().replace("&", "") == label:
                b.click()
                return 0
        box.reject()
        return 0

    monkeypatch.setattr(QtWidgets.QMessageBox, "exec", run)


# ------------------------------------------------------------------ questions
@pytest.mark.parametrize(
    "label, want", [("Save As…", "save_as"), ("Replace", "overwrite"), ("Cancel", None), (None, None)]
)
def test_ask_save_over_names_the_three_answers_and_enter_is_cancel(monkeypatch, label, want):
    _app()
    from ctgedit.ui import messages as M

    seen = []
    _answer(monkeypatch, label, seen)
    assert M.ask_save_over(None, "Page Already Exists", "Tank.ctg is there.", "Replace") == want
    box = seen[0]
    labels = [b.text() for b in box.buttons()]
    assert {"Save As…", "Replace", "Cancel"} <= set(labels)
    assert box.icon() == QtWidgets.QMessageBox.Warning
    replace = next(b for b in box.buttons() if b.text() == "Replace")
    assert box.buttonRole(replace) == QtWidgets.QMessageBox.DestructiveRole
    assert box.defaultButton() is not replace and box.defaultButton().text() == "Cancel"


def test_ask_save_over_without_a_copy_has_two_buttons(monkeypatch):
    _app()
    from ctgedit.ui import messages as M

    seen = []
    _answer(monkeypatch, "Save Here Anyway", seen)
    assert (
        M.ask_save_over(None, "Standard Library", "It is supplied.", "Save Here Anyway", save_as="")
        == M.OVERWRITE
    )
    assert sorted(b.text() for b in seen[0].buttons()) == ["Cancel", "Save Here Anyway"]


def test_choose_marks_the_destructive_action_and_shows_the_details(monkeypatch):
    _app()
    from ctgedit.ui import messages as M

    seen = []
    _answer(monkeypatch, "Delete", seen)
    got = M.choose(
        None, "Delete", "Delete fx_pump?", ["Delete"], destructive="Delete", details="Page A\nPage B"
    )
    assert got == "Delete"
    box = seen[0]
    delete = next(b for b in box.buttons() if b.text() == "Delete")
    assert box.buttonRole(delete) == QtWidgets.QMessageBox.DestructiveRole
    assert box.defaultButton() is not delete
    assert box.detailedText() == "Page A\nPage B"


def test_a_notice_box_does_not_block_and_goes_when_closed():
    _app()
    from ctgedit.ui import messages as M

    box = M.notice_box(None, "Graphics Builder Is Open", "Close it first.", warning=True)
    assert not box.isModal() and box.testAttribute(QtCore.Qt.WA_DeleteOnClose)
    assert box.icon() == QtWidgets.QMessageBox.Warning
    assert [b.text() for b in box.buttons()] == ["OK"]
    box.deleteLater()


# ------------------------------------------------------------------ shared texts
def test_the_shared_texts_name_the_live_keys_and_menus(win):
    from ctgedit.ui.prefs.keymap import key_text, menu_path
    from ctgedit.ui.window import texts

    assert key_text(win.act_lock_toggle) in texts.lock_hint(win)
    assert texts.command_path(win, "act_restore_backup", "Restore Backup") == menu_path(
        win.act_restore_backup
    )
    assert texts.restore_hint(win).endswith("puts them back")
    # (a menu path has no ellipsis and no key)
    path = menu_path(win.act_options)
    assert path.endswith("Settings") and "…" not in path and "\t" not in path
    for t in (texts.OPEN_PAGE_FIRST, texts.NO_LONGER_ON_PAGE, texts.SELECT_ONE_GENIE, texts.CHECK_AGAIN):
        assert t.endswith(".") and "–" not in t and "—" not in t


# ------------------------------------------------------------------ commands
def test_every_command_icon_is_painted_and_the_view_commands_have_one(win):
    from ctgedit.ui.style import glyphs_nav, theme
    from ctgedit.ui.style.glyphs_cmd import ACTION_ICONS

    for attr, name in ACTION_ICONS.items():
        assert theme.has_glyph(name) or name in glyphs_nav.GLYPHS, (attr, name)
    for attr in (
        "act_prev_view",
        "act_next_view",
        "act_rulers",
        "act_navigator",
        "act_save_view",
        "act_pixel_grid",
        "act_pin_tab",
        "act_move_to_window",
        "act_next_page",
        "act_prev_page",
        "act_collapse_ribbon",
    ):
        assert not getattr(win, attr).icon().isNull(), attr


def test_unrelated_commands_have_their_own_icon():
    from ctgedit.ui.style.glyphs_cmd import ACTION_ICONS as I

    for a, b in (
        ("act_refresh", "act_close_builder"),
        ("act_refresh", "act_repeat"),
        ("act_import", "act_check_updates"),
        ("act_help", "act_getting_started"),
        ("act_help", "act_differences"),
        ("act_slow_mouse", "act_click_map"),
        ("act_paste_genie", "act_replace_genie"),
        ("act_update_users", "act_compose_nested"),
        ("act_pack_libs", "act_pack_db"),
        ("act_navigator", "act_manage_views"),
    ):
        assert I[a] != I[b], (a, b)


def test_view_toggles_read_show_x_and_a_dialog_command_ends_in_an_ellipsis(win):
    for attr in (
        "act_rulers",
        "act_navigator",
        "act_pixel_grid",
        "act_show_guides",
        "act_pane_labels",
        "act_selection_hud",
        "act_grid",
        "act_status_bar",
    ):
        assert getattr(win, attr).text().startswith("Show "), attr
    assert win.act_bitmap_editor.text() == "Bitmap Editor…"


def test_the_ribbon_groups_take_the_menu_names(win):
    titles = win.ribbon.tab_titles()
    assert "Tools" in titles and "Utilities" not in titles
    menus = [a.text().replace("&", "") for a in win.menuBar().actions()]
    assert "Tools" in menus
    tools = next(
        m for m in win.menuBar().findChildren(QtWidgets.QMenu) if m.title().replace("&", "") == "Tools"
    )
    subs = {a.text() for a in tools.actions() if a.menu() is not None}
    assert {"Colours", "Pictures", "External Tools"} <= subs
    edit = next(
        m for m in win.menuBar().findChildren(QtWidgets.QMenu) if m.title().replace("&", "") == "Edit"
    )
    assert "Library" in {a.text() for a in edit.actions() if a.menu() is not None}


def test_a_disabled_view_history_command_follows_one_rule(win):
    """Previous / Next View are enabled in one place (navigation): the window's update and
    the view's history signal give the same answer."""
    win._update_actions()
    assert not win.act_prev_view.isEnabled() and not win.act_next_view.isEnabled()


# ------------------------------------------------------------------ the canvas
def test_one_chip_look_and_one_wash_scale():
    _app()
    from ctgedit.ui.editor import canvas_paint as CP
    from ctgedit.ui.editor.canvas_look import wash
    from ctgedit.ui.style import theme

    small = CP.chip_size("12")
    wide = CP.chip_size("12", 16)
    assert wide.width() == small.width() + 16 and wide.height() == small.height()
    img = QtGui.QImage(80, 30, QtGui.QImage.Format_ARGB32)
    img.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(img)
    CP.paint_chip(p, QtCore.QRectF(2, 2, small.width(), small.height()), "12")
    p.end()
    assert img.pixelColor(int(2 + small.width() / 2), int(2 + small.height() / 2)).alpha() > 0
    for base in (theme.color("accent"), QtGui.QColor("red")):
        assert wash(base).alpha() == theme.accent_alpha("wash")
    assert wash(theme.color("accent"), "tint").alpha() == theme.accent_alpha("tint")


def test_the_toast_takes_the_overlay_opacity(win, monkeypatch):
    from ctgedit.ui.editor import navbar
    from ctgedit.ui.toast import _toast_qss

    monkeypatch.setattr(navbar, "overlay_opacity", lambda: 60)
    assert navbar.overlay_background() in _toast_qss()
    assert ", 153)" in navbar.overlay_background()
    assert "radius: 8px" not in _toast_qss() and "radius: 8px" not in navbar.surface_qss("NavBar")
