"""The command buttons' tool tips, their arrows, F1 over them, and the toolbox."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402
from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from qtkit import app as _app

#: the page the need-a-page tests open: FxSa's FxSaContent in the fake install (a content
#: page on the fx_sa template: genies, an alarm genie, a symbol)
PAGE = ("FxSaContent", "FxSa")


def _pump(n=6):
    app = _app()
    for _ in range(n):
        app.processEvents()


@pytest.fixture()
def win(fx_install, tmp_path):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1600, 1000)
    w.show()
    _pump()
    w._test_fx = fx_install
    w._test_tmp = tmp_path
    yield w
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()


def _open(w, monkeypatch):
    w.open_document(w._test_fx.page(*PAGE))  # (the fake install's copy)
    _pump()


def _button(w, action):
    """The tool row's or the menu bar's button of ``action`` (a shown one first)."""
    buttons = w.tool_row.findChildren(QtWidgets.QToolButton) + w.header_buttons
    found = [b for b in buttons if b.defaultAction() is action]
    shown = [b for b in found if b.isVisible()]
    return (shown or found or [None])[0]


# --------------------------------------------------------------------------- rich tool tips
def test_the_rectangle_tip_names_its_key_and_says_what_it_does(win):
    from ctgedit.ui.style import tips

    a = win.tool_actions["rectangle"]
    text = tips.rich_tip(a, _button(win, a))
    assert ">Rectangle<" in text and ">R<" in text
    assert "Drag on the page to draw a filled rectangle." in text
    assert "F1 for help" in text
    # the plain tip with the setting off
    from ctgedit.ui.prefs.settings import app_settings

    app_settings().setValue(tips.SETTING, False)
    assert tips.tip_for(_button(win, a)) == "Rectangle (R)"
    app_settings().setValue(tips.SETTING, True)


def test_a_greyed_command_says_what_it_needs(win):
    from ctgedit.ui.style import tips

    a = win.align_actions[0]
    assert not a.isEnabled()
    assert "Select two or more objects." in tips.rich_tip(a)
    assert "Open a page first." in tips.rich_tip(win.act_goto)
    assert "Select an object first." in tips.rich_tip(win.act_dup)
    assert "nothing to undo" in tips.rich_tip(win.act_undo)


def test_the_tip_follows_a_key_bound_since(win):
    from ctgedit.ui.style import tips

    b = _button(win, win.act_dup)
    assert "Ctrl+D" in tips.tip_for(b)
    win.act_dup.setShortcut(QtGui.QKeySequence("Ctrl+Alt+D"))
    assert "Ctrl+Alt+D" in tips.tip_for(b)
    assert "Shortcut: Ctrl+Alt+D" in b.accessibleDescription()


def test_hovering_a_button_shows_the_rich_tip(win):
    b = _button(win, win.act_compile)
    pos = b.rect().center()
    ev = QtGui.QHelpEvent(QtCore.QEvent.ToolTip, pos, b.mapToGlobal(pos))
    QtWidgets.QApplication.sendEvent(b, ev)
    _pump()
    shown = QtWidgets.QToolTip.text()
    QtWidgets.QToolTip.hideText()
    assert ">Compile Project<" in shown


def test_every_command_button_has_the_rich_tip(win):
    from ctgedit.ui.style import tips

    for b in win.tool_row.findChildren(QtWidgets.QToolButton) + win.header_buttons:
        if b.defaultAction() is not None:
            assert b.property("ctgRichTip"), b.defaultAction().text()
    # the sentences pass the UI text rules (no dashes)
    from ctgedit.ui.main_window_base import DESCRIPTIONS, NEEDS_CUSTOM

    for text in list(DESCRIPTIONS.values()) + list(NEEDS_CUSTOM.values()):
        assert "\u2014" not in text and "\u2013" not in text and " -- " not in text
        assert text.endswith("."), text
    assert tips.NEEDS["multi"] == "Select two or more objects."


def test_the_accessible_description_names_the_key(win):
    b = _button(win, win.tool_actions["rectangle"])
    assert "Shortcut: R" in b.accessibleDescription()


# --------------------------------------------------------------------------- the sentences
def test_the_outline_sentences_name_no_key(win):
    """The tip's key cap follows a rebound key; the sentence must not name a fixed one."""
    from ctgedit.ui.style import tips
    from ctgedit.ui.main_window_base import DESCRIPTIONS

    for k in ("tool.rectangle", "tool.ellipse"):
        assert "Shift+" not in DESCRIPTIONS[k], k
    a = win.tool_actions["rectangle_outline"]
    a.setShortcut(QtGui.QKeySequence("Ctrl+Alt+R"))
    text = tips.rich_tip(win.tool_actions["rectangle"])
    assert "Shift+R" not in text and "The arrow offers the outline." in text


# --------------------------------------------------------------------------- arrows
def _ink_mask(img, bg):
    out = set()
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if (
                abs(c.red() - bg.red())
                + abs(c.green() - bg.green())
                + abs(c.blue() - bg.blue())
                + abs(c.alpha() - bg.alpha())
                > 60
            ):
                out.add((x, y))
    return out


def _is_magenta(c):
    return c.alpha() > 30 and c.red() > 120 and c.blue() > 120 and c.green() < 0.6 * c.red()


def test_menu_arrows_never_sit_on_their_icon_or_text(win, monkeypatch):
    from ctgedit.ui.style import theme

    theme.apply_theme(_app(), "dark", 1.0)  # (the flat look the editor runs with)
    _open(win, monkeypatch)
    arrow_png = QtGui.QImage(16, 8, QtGui.QImage.Format_ARGB32)
    arrow_png.fill(QtGui.QColor(255, 0, 255))
    magenta = str(win._test_tmp / "magenta.png").replace("\\", "/")
    arrow_png.save(magenta)
    checked = with_arrow = 0
    win._set_selection(win.doc.page.roots()[-3:])
    _pump()
    for b in win.tool_row.findChildren(QtWidgets.QToolButton):
        if b.menu() is None or not b.isVisible() or b.property("bareMenu"):
            continue
        if b.popupMode() == QtWidgets.QToolButton.MenuButtonPopup:
            opt = QtWidgets.QStyleOptionToolButton()
            b.initStyleOption(opt)
            st = b.style()
            menu = st.subControlRect(
                QtWidgets.QStyle.CC_ToolButton, opt, QtWidgets.QStyle.SC_ToolButtonMenu, b
            )
            # the arrow's own 12 px part at the right edge, beside the icon and the text
            assert menu.width() <= 14 and menu.right() >= b.width() - 2, (b.defaultAction().text(), menu)
            label = QtCore.QRect(0, 0, b.width() - menu.width(), b.height())
            icon_w = b.iconSize().width()
            if b.toolButtonStyle() != QtCore.Qt.ToolButtonTextBesideIcon:
                assert (label.width() - icon_w) // 2 + icon_w <= menu.left(), b.defaultAction().text()
        # in pixels: the arrow drawn in magenta; its pixels keep apart from the label's
        sheet = b.styleSheet()
        b.setStyleSheet(
            sheet + '\nQToolButton::menu-indicator { image: url("%s"); }'
            '\nQToolButton::menu-arrow { image: url("%s"); }' % (magenta, magenta)
        )
        img = b.grab().toImage()
        b.setStyleSheet(sheet)
        from collections import Counter

        bg = QtGui.QColor.fromRgba(
            Counter(img.pixel(x, y) for y in range(img.height()) for x in range(img.width())).most_common(1)[
                0
            ][0]
        )
        ink = _ink_mask(img, bg)
        arrow = {(x, y) for x, y in ink if _is_magenta(img.pixelColor(x, y))}
        label = ink - arrow
        name = b.text() or (b.defaultAction().text() if b.defaultAction() else b.objectName())
        if arrow and label:
            ax = [x for x, _y in arrow]
            ay = [y for _x, y in arrow]
            box = QtCore.QRect(min(ax), min(ay), max(ax) - min(ax) + 1, max(ay) - min(ay) + 1)
            lx = [x for x, _y in label]
            ly = [y for _x, y in label]
            lab = QtCore.QRect(min(lx), min(ly), max(lx) - min(lx) + 1, max(ly) - min(ly) + 1)
            assert not box.intersects(lab), (name, box, lab)
            with_arrow += 1
        checked += 1
    assert checked >= 6 and with_arrow >= checked // 2, (checked, with_arrow)


# --------------------------------------------------------------------------- greyed, no page
def test_greyed_commands_look_greyed(win):
    from ctgedit.ui.style import theme

    theme.apply_theme(_app(), "dark", 1.0)
    assert "QToolButton:disabled" in _app().styleSheet()
    assert theme.DISABLED_ICON_OPACITY <= 0.4


# --------------------------------------------------------------------------- text size
def test_the_restart_note_names_only_the_selection_toolbar():
    import inspect
    from ctgedit.ui.prefs import settings_dialog

    src = inspect.getsource(settings_dialog)
    assert "Some buttons keep their size" not in src
    md = open(
        os.path.join(os.path.dirname(settings_dialog.__file__), "..", "..", "help", "pages", "settings.md"),
        encoding="utf-8",
    ).read()
    assert "some buttons keep their size" not in md


# --------------------------------------------------------------------------- the toolbox
def test_the_toolbox_has_groups_distinct_icons_and_a_labels_mode(win):
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.editor.toolbox import LABELS_KEY

    win.act_show_tools.setChecked(True)
    win._toggle_toolbox()
    _pump()
    tb = win._toolbox
    assert len(tb.separators) >= 3
    special = [
        win.special_tool_actions[k]
        for k in ("process_analyst", "scheduler", "db_exchange", "pelco")
        if k in win.special_tool_actions
    ]
    keys = {a.icon().cacheKey() for a in special}
    assert len(keys) == len(special)
    assert win.special_tool_actions["activex"].icon().cacheKey() not in keys
    assert all(b.property("ctgRichTip") for b in tb.buttons)
    cols = {tb._grid.getItemPosition(tb._grid.indexOf(b))[1] for b in tb.buttons}
    assert cols == {0, 1}
    tb.set_labels(True)
    _pump()
    assert app_settings().value(LABELS_KEY, type=bool) is True
    # (one column while it fits the screen; the groups go on in a further column, whole,
    # rather than below the screen)
    cols = [tb.column_of(b) for b in tb.buttons]
    assert cols[0] == 0 and cols == sorted(cols)
    room = tb._room()
    for c in set(cols):
        assert sum(w.sizeHint().height() for w, k in tb._columns.items() if k == c) <= room or (
            sum(1 for k in tb._columns.values() if k == c) == 1
        )
    assert all(b.toolButtonStyle() == QtCore.Qt.ToolButtonTextBesideIcon for b in tb.buttons)
    assert [h.text() for h in tb.headings][:3] == ["Draw", "Text and data", "Place"]
    tb.set_labels(False)
    win.act_show_tools.setChecked(False)
    win._toggle_toolbox()


# --------------------------------------------------------------------------- F1 while pointing
@pytest.fixture()
def cursor():
    """The mouse goes back where it was (a later test's F1 must not find a button under it)."""
    pos = QtGui.QCursor.pos()
    yield
    QtGui.QCursor.setPos(pos)
    _pump()


def _f1_over(win, button, monkeypatch):
    """F1 as a real key (QTest goes through the shortcut map) with the mouse over ``button``
    and the keyboard focus on the canvas: the topics the manual is asked to open."""
    from ctgedit.ui import help as UH

    shown = []
    monkeypatch.setattr(UH, "show_help", lambda topic="index", *a, **k: shown.append(topic))
    win.activateWindow()
    win.view.setFocus()
    _pump()
    QtGui.QCursor.setPos(button.mapToGlobal(button.rect().center()))
    _pump()
    assert QtWidgets.QApplication.widgetAt(QtGui.QCursor.pos()) is button
    QTest.keyClick(win.view, QtCore.Qt.Key_F1)
    _pump()
    return shown


def test_f1_while_pointing_at_a_command_button_opens_its_topic(win, monkeypatch, cursor):
    _open(win, monkeypatch)
    win.tool_actions["select"].trigger()
    assert _f1_over(win, _button(win, win.tool_actions["rectangle"]), monkeypatch) == ["drawing#rectangles"]
    assert _f1_over(win, _button(win, win.tool_actions["text"]), monkeypatch) == ["drawing#text"]
    assert _f1_over(win, _button(win, win.act_paste_genie), monkeypatch) == ["the-window#the-tool-row"]
    # the toolbox's buttons too, while the editor window is the active one
    win.act_show_tools.setChecked(True)
    win._toggle_toolbox()
    _pump()
    try:
        pipe = next(b for b in win._toolbox.buttons if b.defaultAction() is win.tool_actions["pipe"])
        assert _f1_over(win, pipe, monkeypatch) == ["drawing#pipes"]
    finally:
        win.act_show_tools.setChecked(False)
        win._toggle_toolbox()
        _pump()
    # away from the buttons F1 is the editor's context (the Select tool, nothing selected)
    from ctgedit.ui import help as UH

    shown = []
    monkeypatch.setattr(UH, "show_help", lambda topic="index", *a, **k: shown.append(topic))
    win.activateWindow()
    win.view.setFocus()
    QtGui.QCursor.setPos(win.view.mapToGlobal(win.view.rect().center()))
    _pump()
    QTest.keyClick(win.view, QtCore.Qt.Key_F1)
    _pump()
    assert shown == [win.context_help_topic()] and shown != ["drawing#rectangles"]
    # a click on Help > ctgedit Help (the mouse where the menu was) opens the context too
    rect = _button(win, win.tool_actions["rectangle"])
    QtGui.QCursor.setPos(rect.mapToGlobal(rect.rect().center()))
    _pump()
    shown.clear()
    win.act_help.trigger()
    assert shown == [win.context_help_topic()]


def test_f1_in_another_window_puts_the_button_under_the_mouse_before_the_focus(win, monkeypatch, cursor):
    """The application's F1 rule (a dialog or the toolbox window active): a command button
    under the mouse wins over the focused widget (the Objects panel here)."""
    _open(win, monkeypatch)
    f1 = QtWidgets.QApplication.instance()._ctg_f1
    b = _button(win, win.tool_actions["rectangle"])
    win.dock_objects.show()
    win.activateWindow()
    field = next(
        w
        for w in win.dock_objects.findChildren(QtWidgets.QWidget)
        if w.focusPolicy() != QtCore.Qt.NoFocus and w.isVisible()
    )
    field.setFocus()
    _pump()
    assert QtWidgets.QApplication.focusWidget() is field
    QtGui.QCursor.setPos(b.mapToGlobal(b.rect().center()))
    _pump()
    assert f1.resolve() == "drawing#rectangles"
    QtGui.QCursor.setPos(win.view.mapToGlobal(win.view.rect().center()))
    _pump()
    assert f1.resolve() == "objects-panel"
    # a dialog over the editor: a button behind it is not what F1 is about
    from ctgedit.ui import help as UH

    dlg = QtWidgets.QDialog(win)
    UH.set_help(dlg, "page-properties")
    dlg.setGeometry(win.geometry().center().x(), win.geometry().center().y(), 200, 100)
    dlg.show()
    dlg.activateWindow()
    edit = QtWidgets.QLineEdit(dlg)
    edit.show()
    edit.setFocus()
    _pump()
    try:
        assert QtWidgets.QApplication.activeWindow() is dlg
        QtGui.QCursor.setPos(b.mapToGlobal(b.rect().center()))
        _pump()
        assert QtWidgets.QApplication.widgetAt(QtGui.QCursor.pos()) is b
        assert f1.resolve() == "page-properties"
    finally:
        dlg.close()
        dlg.deleteLater()
        _pump()


# --------------------------------------------------------------------------- widths
# --------------------------------------------------------------------------- the legend
# --------------------------------------------------------------------------- the flyout hooks
# --------------------------------------------------------------------------- insert and V3/V4
def test_insert_activex_and_the_old_kinds_say_what_they_do_and_need(win):
    from ctgedit.ui.style import tips

    assert win.doc is None
    a = next(a for kind, a in win.insert_kinds if kind == "activex")
    text = tips.rich_tip(a)
    assert "Choose an ActiveX control, then drag on the page to place it." in text
    assert "Open a page first." in text
    tools = {id(t) for t in win.tool_actions.values()}
    legacy = [a for a in win.v34_actions if id(a) not in tools]
    assert legacy
    for a in legacy:
        assert a.statusTip().endswith("."), a.text()
        assert "Open a page first." in tips.rich_tip(a), a.text()
