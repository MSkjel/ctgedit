"""The shared UI pieces: theme tokens, banner, segmented control, empty overlay, buttons,
questions, feedback, rows, cards and key names."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtCore, QtGui, QtTest, QtWidgets  # noqa: E402
from qtkit import app as _app


def _pump(n=6):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


# ------------------------------------------------------------------ theme tokens
def test_the_radius_and_accent_scales():
    _app()
    from ctgedit.ui.style import theme as T

    assert set(T.RADIUS) == {"control", "surface"}
    assert T.radius("surface") >= T.radius("control") >= 1
    assert T.radius_qss("surface") == "border-radius: %dpx;" % T.RADIUS["surface"]
    assert T.ACCENT_ALPHA["wash"] < T.ACCENT_ALPHA["tint"] < T.ACCENT_ALPHA["strong"]
    c = T.accent_colour("wash")
    assert c.alpha() == T.accent_alpha("wash")
    assert T.accent_rgba("tint").startswith("rgba(77, 163, 255, ")


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_the_banner_levels_read(scheme):
    from ctgedit.ui.style import theme as T

    c = T._scheme_colours(scheme)
    for level, (bg, edge, text) in T.BANNER_LEVELS.items():
        assert T.contrast(c[text], c[bg]) >= 4.5, (level, text, bg)
        assert edge in c


def test_the_dim_colour_and_the_row_height_follow_the_theme():
    _app()
    from ctgedit.ui.style import theme as T

    assert T.dim_colour().name() == T.COLORS["text_dim"]
    assert T.dim_colour(True).name() == T.COLORS["sel_text_dim"]
    T._state["density"] = "compact"
    small = T.row_height()
    T._state["density"] = "touch"
    big = T.row_height()
    T._state["density"] = "comfortable"
    assert small < T.row_height() < big
    assert T.row_height(lines=2) > T.row_height()


def test_the_qss_builders_name_their_widget_and_take_the_tokens():
    from ctgedit.ui.style import theme as T

    assert "QFrame#Pop" in T.surface_qss("Pop") and T.radius_qss("surface") in T.surface_qss("Pop")
    for level in T.BANNER_LEVELS:
        assert "QFrame#B" in T.banner_qss("B", level)
    assert ":checked" in T.toggle_qss("QToolButton#x")
    assert "QToolButton#c" in T.chip_qss("QToolButton#c")
    assert 'segPos="first"' in T.segmented_qss("S")


def test_the_menu_arrow_is_centred_at_the_right_of_a_text_button():
    app = _app()
    from ctgedit.ui.style import theme as T

    T.apply_theme(app)
    sheet = app.styleSheet()
    assert 'QToolButton[popupMode="2"]::menu-indicator' in sheet
    assert "subcontrol-position: center right" in sheet
    assert "QPushButton::menu-indicator" in sheet


def test_the_section_heading_and_the_search_placeholder():
    _app()
    from ctgedit.ui.style import theme as T

    h = T.section_heading("Security")
    assert h.objectName() == "SectionHeading" and h.text() == "Security"
    assert T.search_placeholder("tags") == "Search tags"
    assert T.search_placeholder("") == "Search"
    f = T.search_field(T.search_placeholder("pages"))
    assert f.placeholderText() == "Search pages" and f.regex_toggle is not None


def test_the_match_proxy_filters_by_the_search_rule():
    _app()
    from ctgedit.ui.style import theme as T

    m = QtGui.QStandardItemModel()
    for t in ("Pump1", "Valve2", "pump_3"):
        m.appendRow(QtGui.QStandardItem(t))
    proxy = T.MatchProxy()
    proxy.setSourceModel(m)
    proxy.set_matcher(T.TextMatch("pump"))
    assert proxy.rowCount() == 2
    proxy.set_matcher(T.TextMatch("^v", regex=True))
    assert proxy.rowCount() == 1
    f = T.SearchField("Search things", delay_ms=0)
    proxy.bind(f)
    f.setText("valve")
    f.flush()
    assert proxy.rowCount() == 1


# ------------------------------------------------------------------ empty states
def test_the_empty_overlay_shows_while_the_view_is_empty():
    _app()
    from ctgedit.ui.style import theme as T

    view = QtWidgets.QListWidget()
    view.resize(300, 200)
    view.show()
    ov = T.empty_overlay(view, "No pages.", "search")
    _pump()
    assert ov.is_shown() and ov.state.label.text() == "No pages."
    assert ov.state.testAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
    view.addItem("a")
    _pump()
    assert not ov.is_shown()
    view.clear()
    _pump()
    assert ov.is_shown()
    ov.set_text("No match.")
    assert ov.state.label.text() == "No match."
    flag = {"on": False}
    ov2 = T.empty_overlay(view, "Filtered out.", when=lambda: flag["on"])
    assert not ov2.is_shown()
    flag["on"] = True
    ov2.refresh()
    assert ov2.is_shown()
    view.close()


# ------------------------------------------------------------------ banner, segmented
def test_the_banner_levels_and_actions():
    _app()
    from ctgedit.ui.banner import Banner

    hits = []
    b = Banner("Read only.", "readonly", [("Unlock", lambda: hits.append(1), "Unlock it")], closable=True)
    assert b.level() == "readonly" and b.text() == "Read only."
    assert [x.text() for x in b.buttons] == ["Unlock"]
    b.buttons[0].click()
    assert hits == [1]
    b.set_level("error")
    assert b.property("bannerLevel") == "error"
    b.set_level("nonsense")
    assert b.level() == "info"
    b.show_message("Paused.", "warning", actions=())
    assert b.isVisibleTo(b.parentWidget() or b) and not b.buttons
    b.close_button.click()
    assert b.isHidden()


def test_the_segmented_control():
    _app()
    from ctgedit.ui.segmented import SegmentedControl

    s = SegmentedControl(accessible_name="View")
    got = []
    s.changed.connect(got.append)
    s.add_segment("tree", "Tree")
    s.add_segment("flat", "Flat")
    s.add_segment("grid", icon=QtGui.QIcon(), tip="Grid")
    assert s.current() == "tree" and s.keys() == ["tree", "flat", "grid"]
    assert [s.button(k).property("segPos") for k in s.keys()] == ["first", "middle", "last"]
    s.set_current("flat")
    assert got == ["flat"]
    s.set_current("grid", emit=False)
    assert s.current() == "grid" and got == ["flat"]
    s.button("grid").setFocus()
    ev = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Left, QtCore.Qt.NoModifier)
    assert s.eventFilter(s.button("grid"), ev)
    assert s.current() == "flat"
    assert s.button("grid").accessibleName() == "Grid"


# ------------------------------------------------------------------ dialog buttons
def test_dialog_buttons_safe_default_extra_left_and_help():
    _app()
    from ctgedit.ui.dialog_buttons import close_buttons, dialog_buttons

    B = QtWidgets.QDialogButtonBox
    dlg = QtWidgets.QDialog()
    helped = []
    box = dialog_buttons(
        dlg, ok="Delete", safe_default=True, extra=[("Copy Details", None)], help=lambda: helped.append(1)
    )
    assert box.button(B.Ok).text() == "Delete"
    assert [box.buttonRole(b) for b in box.extra] == [B.ResetRole]
    box.button(B.Help).click()
    assert helped == [1]
    box2 = dialog_buttons(dlg)
    assert box2.button(B.Ok).isDefault()
    box3 = close_buttons(dlg, extra=[QtWidgets.QPushButton("Open Folder")])
    assert box3.button(B.Close) is not None and box3.button(B.Ok) is None
    assert box3.buttonRole(box3.extra[0]) == B.ResetRole


@pytest.mark.parametrize("field", [False, True])
def test_enter_never_runs_an_action_with_a_safe_default(field):
    _app()
    from ctgedit.ui.dialog_buttons import dialog_buttons

    B = QtWidgets.QDialogButtonBox
    dlg = QtWidgets.QDialog()
    lay = QtWidgets.QVBoxLayout(dlg)
    edit = QtWidgets.QLineEdit()
    if field:
        lay.addWidget(edit)
    box = dialog_buttons(dlg, ok="Delete", safe_default=True)
    lay.addWidget(box)
    dlg.show()
    assert not box.button(B.Ok).isDefault()
    assert box.button(B.Cancel).isDefault() is not field  # (typed text is not lost to Enter)
    QtTest.QTest.keyClick(edit if field else dlg, QtCore.Qt.Key_Return)
    assert dlg.result() == QtWidgets.QDialog.Rejected and dlg.isVisible() is field
    dlg.deleteLater()


# ------------------------------------------------------------------ questions
def test_the_filled_button_stays_the_action():
    """Tab to Cancel, or OK off: the fill never goes to Cancel."""
    app = _app()
    from ctgedit.ui.dialog_buttons import dialog_buttons
    from ctgedit.ui.style import theme

    theme.apply_theme(app, "dark", 1.0)
    B = QtWidgets.QDialogButtonBox

    def filled(b):
        return b.grab().toImage().pixelColor(5, b.height() // 2) == theme.color("accent")

    for safe in (False, True):
        dlg = QtWidgets.QDialog()
        box = dialog_buttons(dlg, safe_default=safe)
        QtWidgets.QVBoxLayout(dlg).addWidget(box)
        dlg.show()
        dlg.activateWindow()
        app.processEvents()
        ok, cancel = box.button(B.Ok), box.button(B.Cancel)
        assert filled(ok) and not filled(cancel)
        cancel.setFocus(QtCore.Qt.TabFocusReason)
        app.processEvents()
        assert cancel.isDefault() and filled(ok) and not filled(cancel)
        ok.setEnabled(False)
        app.processEvents()
        assert not filled(ok) and not filled(cancel)
        dlg.close()
        dlg.deleteLater()


def test_ask_save_answers_and_defaults():
    _app()
    from ctgedit.ui import messages as M

    def click(label):
        def run(box):
            assert box.defaultButton().text() in ("Save", "Cancel", "&Cancel")
            for b in box.buttons():
                if b.text().replace("&", "") == label:
                    b.click()
                    return

        return run

    assert M.ask_save(None, "Close", "Save?", exec_=click("Save")) == M.SAVE
    assert M.ask_save(None, "Close", "Save?", exec_=click("Discard")) == M.DISCARD
    assert M.ask_save(None, "Close", "Save?", exec_=click("Cancel")) is None

    def default_is_cancel(box):
        assert box.defaultButton() is box.escapeButton()

    assert M.ask_save(None, "Close", "Save?", default="cancel", exec_=default_is_cancel) is None


def test_confirm_destructive_defaults_to_cancel(monkeypatch):
    from ctgedit.ui import messages as M

    seen = {}

    def fake_choose(parent, title, text, actions, default=None, detail="", warning=False):
        seen.update(actions=actions, default=default, warning=warning)
        return None

    monkeypatch.setattr(M, "choose", fake_choose)
    assert M.confirm_destructive(None, "Delete", "Delete it?", "Delete") is False
    assert seen == {"actions": ["Delete"], "default": None, "warning": True}


def test_error_box_keeps_the_details():
    _app()
    from ctgedit.ui.messages import ErrorBox

    box = ErrorBox(None, "Save", "The page could not be saved.", details="disk full")
    assert box.details.startswith("disk full")
    box.deleteLater()


# ------------------------------------------------------------------ feedback
class _Win(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.doc_tabs = None
        self.act_undo = QtGui.QAction("Undo", self)


def test_say_keeps_a_level_and_offers_undo_and_hint_is_not_kept():
    _app()
    from ctgedit.ui import notify as N

    w = _Win()

    class Step:
        pass

    class Doc:
        _undo = [Step()]

    w.doc = Doc()
    m = N.say(w, "Locked 3 objects", "success", undo=True)
    assert m.text == "Locked 3 objects." and m.level == "success"
    assert [a.label for a in m.actions] == ["Undo"] and m.actions[0].can_run()
    assert N.centre(w).entries[-1] is m
    N.hint(w, "Shift: keep the angle")
    assert len(N.centre(w).entries) == 1
    assert w.statusBar().currentMessage() == "Shift: keep the angle"


# ------------------------------------------------------------------ rows, cards
def test_the_note_row_delegate_paints_and_sizes_by_density():
    _app()
    from ctgedit.ui.rows import CountRole, LabelRole, NoteRole, NoteRowDelegate
    from ctgedit.ui.style import theme as T

    tree = QtWidgets.QTreeWidget()
    tree.setItemDelegate(NoteRowDelegate(tree))
    it = QtWidgets.QTreeWidgetItem(tree, ["x"])
    it.setData(0, LabelRole, "AVeryLongProjectName_" * 3)
    it.setData(0, NoteRole, "included by A, B")
    it.setData(0, CountRole, 12)
    tree.resize(400, 200)
    tree.show()
    _pump()
    opt = QtWidgets.QStyleOptionViewItem()
    opt.rect = QtCore.QRect(0, 0, 300, 20)
    assert tree.itemDelegate().sizeHint(opt, tree.indexFromItem(it)).height() >= T.row_height()
    img = tree.viewport().grab()
    assert not img.isNull()
    tree.close()


def test_the_card_painters_draw():
    _app()
    from ctgedit.ui import cards
    from ctgedit.ui.style import theme as T

    img = QtGui.QImage(200, 200, QtGui.QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QtGui.QPainter(img)
    r = cards.card_rect(QtCore.QRect(0, 0, 200, 200))
    cards.paint_card_frame(p, r, selected=True, hovered=False)
    well = r.adjusted(4, 4, -4, -80)
    cards.paint_well(p, well, None, None, "No preview")
    sz = cards.badge_size("Hidden")
    cards.paint_badge(p, QtCore.QRect(well.topLeft(), sz), "Hidden", T.fixed("badge_grey"))
    cards.paint_card_text(
        p, QtCore.QRect(r.left(), well.bottom() + 4, r.width(), cards.text_height()), "Name", "Lib"
    )
    p.end()
    assert QtGui.QColor(img.pixel(r.center().x(), r.top() + 1)).alpha() > 0
    assert sz.height() >= T.px(15)


# ------------------------------------------------------------------ key names
def test_key_text_and_menu_path_come_from_the_live_window():
    _app()
    from ctgedit.ui.prefs import keymap as K

    w = QtWidgets.QMainWindow()
    menu = w.menuBar().addMenu("&Edit")
    a = QtGui.QAction("&Lock", w)
    a.setObjectName("act_lock")
    a.setShortcut(QtGui.QKeySequence("Ctrl+L"))
    menu.addAction(a)
    assert K.key_text(a) == QtGui.QKeySequence("Ctrl+L").toString(QtGui.QKeySequence.NativeText)
    assert K.key_text("act_lock", w) == K.key_text(a)
    assert K.menu_path(a, w) == "Edit > Lock"
    assert K.command_text(a, w) == "Edit > Lock (%s)" % K.key_text(a)
    a.setShortcut(QtGui.QKeySequence())
    assert K.key_text(a) == "" and K.command_text(a, w, where=False) == "Lock"
