"""The tool row: what it shows for which selection, that it always fits, its keyboard, and
the commands beside the menus."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402
from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from qtkit import app as _app  # noqa: E402

#: the row's groups, column by column
SELECT = ["Undo", "Redo", "Select", "Find", "Lock"]
DRAW = ["Text", "Line", "Rectangle", "Ellipse", "Polygon", "Pipe", "Button", "Number"]
PLACE = ["Genie", "Symbol", "Insert"]
OBJECT = ["Properties", "Styles", "Duplicate", "Delete", "Parameters", "Edit Definition"]
ALIGN = ["Align Left", "Align Top", "Align Horizontal Centres", "Align Vertical Centres", "Align Right"]
ALIGN += ["Align Bottom", "Distribute Horizontally", "Distribute Vertically", "Align To", "Spacing"]
ALIGN += ["Group", "Ungroup"]
ORDER = ["To Front", "To Back", "Forward", "Backward"]
ROTATE = ["Rotate 90° Anticlockwise", "Rotate 90° Clockwise", "Flip Horizontal", "Flip Vertical"]
TEXT = ["Edit Text", "Font", "Bold", "Left Justified", "Italic", "Centred", "Underline"]
TEXT += ["Right Justified", "Strikeout", "Effect"]


def _pump(n=6):
    app = _app()
    for _ in range(n):
        app.processEvents()


@pytest.fixture
def win(fx_page):
    app = _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.style import theme

    theme.apply_theme(app, "dark", 1.0)
    w = MainWindow()
    w.resize(1920, 1000)
    w.show()
    w.open_document(fx_page("FxTplLinked"))
    _pump()
    yield w
    app_settings().setValue("ui/density", "comfortable")
    theme.apply_theme(app, "dark", 1.0)
    for e in w._docs:
        e["doc"].dirty = False
    MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()


def _names(w):
    row = w.tool_row
    out = []
    for b in row.shown_widgets():
        if b is w.new_colours:
            out.append("colours")
        else:
            out.append(b.accessibleName() if b is row.more_button() else b.label())
    return out


def _entries(entries):
    """The commands of a menu's entries, the submenus' too."""
    out = []
    for e in entries:
        if isinstance(e, QtWidgets.QMenu):
            out += _entries(e.actions())
        elif e is not None and not e.isSeparator():
            out += _entries(e.menu().actions()) if e.menu() is not None else [e]
    return out


def _commands(row):
    """Every command of the row, shown or not."""
    return [a for g in row._groups for a in row.commands_of(g) if a is not None and a.isVisible()]


def _select(w, members):
    w._set_selection(members)
    _pump()


def _genie(w):
    objs = w.doc.page.objects
    return next(i for i in w.doc.page.roots() if objs[i].is_genie)


def _new(w, kind, *args, **kw):
    i = w.doc.create_object(kind, *args, **kw)
    w._refresh()
    return i


def _rects(w, n):
    return [
        _new(w, "rectangle", (100 + 60 * k, 100, 140 + 60 * k, 140), None, colour=0x00AA8800)
        for k in range(n)
    ]


# --------------------------------------------------------------------------- what shows
def test_every_command_has_a_button_in_a_wide_window(win):
    win.tool_row.resize(2400, win.tool_row.height())
    names = _names(win)
    assert names == SELECT + DRAW + PLACE + ["colours"] + OBJECT + ALIGN + ORDER + ROTATE + TEXT
    named = [b.label() for b in win.tool_row.shown_widgets() if b is not win.new_colours and b.named()]
    assert set(SELECT[2:] + DRAW + PLACE + OBJECT + ORDER + ["Align To", "Group", "Font"]) <= set(named)


def test_what_cannot_run_is_grey_and_nothing_moves_with_the_selection(win):
    a, b = _rects(win, 2)
    t = _new(win, "text", (110, 210, 190, 230), None, text="Level")
    row = win.tool_row

    def boxes():
        return [(w, w.geometry()) for w in row.shown_widgets()]

    def on(*names):
        return [_button(win, n).isEnabled() for n in names]

    for width in (820, 1366, 1920, 2560):
        row.resize(width, row.height())
        _select(win, [])
        before = boxes()
        for sel in ([a], [a, b], [t], [_genie(win)]):
            _select(win, sel)
            assert boxes() == before, (width, len(sel))
    probe = ("Properties", "To Front", "Align Left", "Spacing", "Group", "Edit Text", "Effect", "Parameters")
    _select(win, [])
    assert on(*probe) == [False] * 8
    _select(win, [a])
    assert on(*probe) == [True, True, False, True, False, False, False, False]
    _select(win, [a, b])
    assert on(*probe) == [True, True, True, True, True, False, False, False]
    _select(win, [t])
    assert on(*probe) == [True, True, False, True, False, True, True, False]
    _select(win, [_genie(win)])
    assert on("Parameters", "Edit Definition", "Edit Text") == [True, True, False]
    assert on("Text", "Genie", "Insert", "Styles", "Align To") == [True] * 5


def test_names_go_first_and_the_drawing_tools_fold_last(win):
    row = win.tool_row
    lost, folded = {}, {}
    for width in range(2400, 700, -20):
        row.resize(width, row.height())
        for g in row._groups:
            if g.state != "open":
                folded.setdefault(g.title, width)
            for c in g.columns:
                for w in c.widgets:
                    if c.unname and not w.named():
                        lost.setdefault(w.label(), width)
    assert lost["To Front"] >= lost["Group"] >= lost["Delete"] >= lost["Properties"] >= lost["Number"]
    assert lost["Properties"] < 1920  # (named on a common screen)
    assert max(folded.values()) == folded["Text Style"] < 1920
    assert folded["Draw"] < folded["Align"] and folded["Draw"] < 1366


def test_a_folded_group_is_one_button_with_its_commands(win):
    _select(win, _rects(win, 2))
    row = win.tool_row
    row.resize(1024, row.height())
    b = _button(win, "Align")
    assert b.isEnabled() and not _button(win, "Text Style").isEnabled()
    b.menu().aboutToShow.emit()
    listed = _entries(b.menu().actions())
    assert set(win.align_actions + win.align_to.actions + [win.act_group, win.act_same_size]) <= set(listed)
    n = len(win.doc.page.roots())
    win.act_group.trigger()
    _pump()
    assert len(win.doc.page.roots()) == n - 1


def test_big_buttons_have_their_name_under_the_icon(win):
    text, polygon = _button(win, "Text"), _button(win, "Polygon")
    assert text.toolButtonStyle() == QtCore.Qt.ToolButtonTextUnderIcon
    assert polygon.toolButtonStyle() == QtCore.Qt.ToolButtonTextBesideIcon
    assert text.height() > 2 * polygon.height() and text.iconSize().width() > polygon.iconSize().width()
    win.tool_row.resize(1366, win.tool_row.height())
    assert text.named() and polygon.toolButtonStyle() == QtCore.Qt.ToolButtonIconOnly
    assert polygon.accessibleName() == "Polygon" and ">Polygon<" in _tip(polygon)


def _tip(button):
    from ctgedit.ui.style import tips

    return tips.tip_for(button)


# --------------------------------------------------------------------------- it always fits
@pytest.mark.parametrize("density", ["compact", "comfortable", "touch"])
@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_nothing_is_cut_off_and_nothing_is_lost_at_any_width(win, density, scale):
    """1366 px at 150 % and 200 % of a screen's scale is a window 911 and 683 px wide."""
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.style import theme

    app_settings().setValue("ui/density", density)
    theme.apply_theme(_app(), "dark", scale)
    _pump()
    row = win.tool_row
    a, b = _rects(win, 2)
    t = _new(win, "text", (110, 210, 190, 230), None, text="Level")
    for sel in ([], [a, b], [t, a], [_genie(win)]):
        _select(win, sel)
        for width in (683, 911, 1024, 1280, 1366, 1920):
            row.resize(width, row.height())
            case = (width, len(sel))
            shown = row.shown_widgets()
            boxes = [w.geometry() for w in shown]
            assert len({(b.x(), b.y()) for b in boxes}) == len(boxes), case
            for w, box in zip(shown, boxes):
                assert row.rect().contains(box), (case, w)
                assert box.width() >= w.minimumWidth() and box.height() >= w.minimumHeight(), (case, w)
                if w is not win.new_colours:
                    asks = w.minimumSizeHint()
                    assert box.width() >= asks.width() and box.height() >= asks.height(), (case, w)
            for k, one in enumerate(boxes):
                assert not any(one.intersects(two) for two in boxes[k + 1 :]), case
            listed = [c for w in shown if hasattr(w, "commands") for c in _entries(w.commands())]
            lost = [c.text() for c in _commands(row) if c not in listed]
            if win.new_colours in shown:
                lost = [n for n in lost if n not in _colour_names(win)]
            assert not lost, case
            # the ones that always stay
            assert {"Select", "Undo", "Find"} <= set(_names(win)), case


def _colour_names(win):
    row = win.tool_row
    group = next(g for g in row._groups if any(win.new_colours in c.widgets for c in g.columns))
    return [a.text() for a in row.commands_of(group) if a is not None]


def test_the_row_is_as_high_as_the_density_asks(win):
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.style import theme

    for density, height in (("compact", 64), ("comfortable", 76), ("touch", 100)):
        app_settings().setValue("ui/density", density)
        theme.apply_theme(_app(), "dark", 1.0)
        _pump()
        assert win.tool_row.height() == height
    theme.apply_theme(_app(), "dark", 1.5)
    _pump()
    assert win.tool_row.height() == 2 * theme.px(44) + theme.px(2) + 2 * theme.px(5) > 140


def test_the_window_is_never_made_wider_by_the_row(win):
    win.resize(1000, 700)
    _select(win, _rects(win, 2))
    assert win.width() == 1000
    assert win.tool_row.width() <= 1000


# --------------------------------------------------------------------------- the menus
def _menu_commands(bar):
    return set(_entries(bar.actions()))


def test_every_command_of_the_row_is_in_the_menus_too(win):
    menus = _menu_commands(win.menuBar())
    hosted = _commands(win.tool_row)
    hosted += [b.defaultAction() for b in win.header_buttons]
    missing = [a.text() for a in hosted if a not in menus]
    assert len(hosted) > 60 and not missing, missing


def test_insert_lists_the_tools_without_a_button(win):
    menu = _button(win, "Insert").menu()
    menu.aboutToShow.emit()
    assert set(win.modern_v34_actions + win.insert_actions) <= set(menu.actions())


def test_a_command_in_the_overflow_menu_runs(win):
    _select(win, _rects(win, 2))
    row = win.tool_row
    row.resize(420, row.height())
    menu = row.more_button().menu()
    menu.aboutToShow.emit()
    assert win.act_rot_cw in _entries(menu.actions())
    n = len(win.doc.page.roots())
    next(c for c in _entries(menu.actions()) if c is win.act_group).trigger()
    _pump()
    assert len(win.doc.page.roots()) == n - 1


# --------------------------------------------------------------------------- select, lock, find
def _button(w, label):
    return next(b for b in w.tool_row.shown_widgets() if getattr(b, "label", str)() == label)


def _headings(menu):
    """The headings of ``menu``, each with the commands under it."""
    out = {}
    for a in menu.actions():
        if isinstance(a, QtWidgets.QWidgetAction) and isinstance(a.defaultWidget(), QtWidgets.QLabel):
            under = out.setdefault(a.defaultWidget().text(), [])
        elif out and not a.isSeparator():
            under.append(a.text())
    return out


def test_the_arrow_of_select_says_what_can_be_selected(win):
    r = _rects(win, 1)[0]
    select = _button(win, "Select")
    assert _headings(select.menu()) == {
        "Select only": [a.text() for a in win.sel_filter.actions],
        "Selection box": ["Auto", "Enclose", "Touch"],
    }
    next(a for a in select.menu().actions() if a.text() == "Text and numbers").trigger()
    assert win.sel_filter.currentText() == "Text and numbers"
    assert win.view._kind_filter(r) is False
    next(a for a in select.menu().actions() if a.text() == "Touch").trigger()
    assert win.view._marquee_mode == "touch"


def test_select_shows_that_something_cannot_be_selected(win):
    select = _button(win, "Select")
    plain = select.grab().toImage()
    win.sel_filter.setCurrentIndex(2)
    assert select.grab().toImage() != plain
    assert "Only shapes can be selected." in _tip(select)
    assert select.accessibleName() == "Select, only shapes"
    win.sel_filter.setCurrentIndex(0)
    assert select.grab().toImage() == plain
    assert "can be selected" not in _tip(select) and select.accessibleName() == "Select"


def test_the_lock_button_says_what_it_does(win):
    r = _rects(win, 1)[0]
    _select(win, [r])
    lock = _button(win, "Lock")
    closed = lock.grab().toImage()
    assert lock.accessibleName() == "Lock Object"
    lock.click()
    _pump()
    assert lock.accessibleName() == "Unlock Object" and ">Unlock Object<" in _tip(lock)
    assert lock.grab().toImage() != closed
    lock.click()
    _pump()
    assert not win._ct_locked(r) and lock.accessibleName() == "Lock Object"


def test_lock_opens_its_menu_when_nothing_is_selected(win, monkeypatch):
    _select(win, [])
    lock = _button(win, "Lock")
    shown = []
    monkeypatch.setattr(lock, "showMenu", lambda: shown.append(1))
    QTest.mouseClick(lock, QtCore.Qt.LeftButton)
    assert shown == [1]


def test_align_to_shows_what_it_aligns_to(win):
    to = _button(win, "Align To")
    plain = to.grab().toImage()
    to.menu().aboutToShow.emit()
    assert to.menu().actions() == win.align_to.actions
    win.align_to.actions[2].trigger()
    assert win._align_to == "page" and "the page" in _tip(to)
    assert to.grab().toImage() != plain
    win.align_to.actions[0].trigger()
    assert win._align_to == "selection" and to.grab().toImage() == plain


# --------------------------------------------------------------------------- the colours
def _pick_colour(win, monkeypatch, part, do):
    """Click ``part`` of the colours and answer the picker with ``do(picker)``."""
    from ctgedit.ui.colour_swatches import PartColourPicker

    seen = []
    monkeypatch.setattr(PartColourPicker, "open_under", lambda self, *_a: seen.append(self))
    pair = win.new_colours
    QTest.mouseClick(pair, QtCore.Qt.LeftButton, pos=pair.part_rect(part).center().toPoint())
    if seen:
        do(seen[0])
        _pump()
    return seen


def test_the_colours_are_the_selections_and_change_it_in_one_step(win, monkeypatch):
    from ctgedit.ui.editor import draw_styles as DS

    a, b = _rects(win, 2)
    new = DS.colours(win.doc.page)
    _select(win, [a, b])
    st = win.new_colours.state()
    assert st["selection"] and st["fill"] == 0xAA8800 and set(st["can"]) == {"fill", "line"}
    assert win.new_colours.accessibleName() == "Colours of the selection"
    seen = _pick_colour(win, monkeypatch, "fill", lambda p: p.pick_pair(0x123456))
    assert seen[0].head.text() == "Fill colour of the selection" and seen[0].auto.isHidden()
    look = [win.doc.page.objects[i].style for i in (a, b)]
    assert [s.fill_colour for s in look] == [0x123456] * 2
    assert DS.colours(win.doc.page) == new  # (new objects keep theirs)
    win.act_undo.trigger()
    _pump()
    assert [win.doc.page.objects[i].style.fill_colour for i in (a, b)] == [0xAA8800] * 2


def test_no_fill_and_a_colour_that_fills_again(win, monkeypatch):
    a = _rects(win, 1)[0]
    _select(win, [a])
    _pick_colour(win, monkeypatch, "fill", lambda p: p.no_fill.setChecked(True))
    assert not win.doc.page.objects[a].style.filled and win.new_colours.state()["no_fill"]
    _pick_colour(win, monkeypatch, "fill", lambda p: p.pick_pair(0x00FF00))
    s = win.doc.page.objects[a].style
    assert s.filled and s.fill_colour == 0x00FF00


def test_swap_changes_fill_and_line_of_the_selection(win, monkeypatch):
    a = _rects(win, 1)[0]
    _select(win, [a])
    _pick_colour(win, monkeypatch, "line", lambda p: p.pick_pair(0x0000FF))
    _pick_colour(win, monkeypatch, "fill", lambda p: p.swap.click())
    s = win.doc.page.objects[a].style
    assert (s.fill_colour, s.line_colour) == (0x0000FF, 0xAA8800)


def test_a_colour_nothing_selected_has_is_dim_and_does_nothing(win, monkeypatch):
    t = _new(win, "text", (110, 210, 190, 230), None, text="Level")
    _select(win, [t])
    assert win.new_colours.state()["can"] == ("text",)
    assert not _pick_colour(win, monkeypatch, "fill", lambda p: None)
    _pick_colour(win, monkeypatch, "text", lambda p: p.pick_pair(0xFF0000))
    assert win.doc.page.objects[t].style.text_colour == 0xFF0000
    _select(win, [_genie(win)])
    assert win.new_colours.state()["can"] == ()


def test_colours_that_differ_show_as_mixed(win):
    a, b = _rects(win, 2)
    win.doc.set_colour(a, 0x000000FF)
    _select(win, [a, b])
    assert win.new_colours.state()["fill"] is None
    assert "fill mixed" in win.new_colours.accessibleDescription()


def test_each_colour_is_big_enough_to_hit(win):
    for part in ("fill", "line", "text"):
        box = win.new_colours.part_rect(part)
        assert box.width() >= 24 and box.height() >= 24


def test_lock_locks_and_its_arrow_unlocks_without_a_selection(win):
    r = _rects(win, 1)[0]
    _select(win, [r])
    lock = _button(win, "Lock")
    lock.click()
    _pump()
    assert win._ct_locked(r)
    _select(win, [])
    assert lock.isEnabled() and win.act_unlock_all in lock.menu().actions()
    win.act_unlock_all.trigger()
    _pump()
    assert not win._ct_locked(r)


def test_find_has_replace_and_go_to_under_its_arrow(win):
    find = _button(win, "Find")
    assert find.defaultAction() is win.act_find
    assert find.menu().actions() == [win.act_replace, win.act_goto]


def test_the_styles_button_shows_the_styles_as_tiles(win):
    from ctgedit.ui.panels.styles_gallery import Style, StyleTile, store

    a, b = _rects(win, 2)
    win.doc.set_colour(a, 0x000000FF)
    look = win.doc.appearance_of(a)
    before = store().user_styles()
    store().put_user_styles([Style("Alarm", look, "rectangle")])
    try:
        _select(win, [b])
        menu = _button(win, "Styles").menu()
        menu.aboutToShow.emit()
        tile = next(t for w in menu.actions() if (d := _widget(w)) for t in d.findChildren(StyleTile))
        assert {win.act_copy_appearance, win.act_paste_appearance} <= set(menu.actions())
        tile.hoverChanged.emit("Alarm")
        assert win._style_preview is not None
        menu.aboutToHide.emit()
        assert win._style_preview is None
        assert win.doc.appearance_of(b) != look
        tile.click()
        _pump()
        assert win.doc.appearance_of(b) == look
    finally:
        store().put_user_styles(before)


def _widget(action):
    return action.defaultWidget() if isinstance(action, QtWidgets.QWidgetAction) else None


# --------------------------------------------------------------------------- the tools
def test_the_button_of_the_active_tool_is_lit(win):
    ellipse, select = _button(win, "Ellipse"), _button(win, "Select")
    assert select.isChecked() and not ellipse.isChecked()
    # a tool picked elsewhere becomes the face of its button
    outline = win.tool_actions["ellipse_outline"]
    outline.trigger()
    assert ellipse.defaultAction() is outline and ellipse.isChecked()
    assert not select.isChecked() and ellipse.text() == "Ellipse"
    win.tool_actions["select"].trigger()
    assert select.isChecked() and not ellipse.isChecked()
    assert ellipse.defaultAction() is outline  # (the one used last)


def test_bold_is_lit_for_a_bold_text(win):
    t = _new(win, "text", (110, 210, 190, 230), None, text="Level")
    r = _rects(win, 1)[0]
    _select(win, [t])
    bold = _button(win, "Bold")
    assert not bold.isChecked()
    bold.click()
    _pump()
    assert win.doc.page.objects[t].style.bold and bold.isChecked()
    _select(win, [r])
    assert not win.text_flag_actions[0].isChecked()
    _select(win, [t])
    assert bold.isChecked()
    win.act_undo.trigger()
    _pump()
    assert not win.doc.page.objects[t].style.bold and not bold.isChecked()


@pytest.mark.parametrize("theme_name", ["dark", "light"])
def test_the_active_tool_looks_different(win, theme_name):
    from ctgedit.ui.style import theme

    theme.apply_theme(_app(), theme_name, 1.0)
    _pump()
    b = next(b for b in win.tool_row.shown_widgets() if getattr(b, "label", str)() == "Text")

    def ground():
        return b.grab().toImage().pixelColor(b.width() // 2, 4)

    off = ground()
    win.tool_actions["text"].trigger()
    _pump()
    on = ground()
    apart = sum(abs(x - y) for x, y in zip(off.getRgb()[:3], on.getRgb()[:3]))
    assert apart > 40, (off.name(), on.name())


# --------------------------------------------------------------------------- the keyboard
def test_the_row_is_one_tab_stop_and_the_arrows_go_along_it(win):
    _select(win, _rects(win, 2))
    row = win.tool_row
    focus = QtWidgets.QApplication.focusWidget

    def press(key, *mods):
        QTest.keyClick(focus(), key, *mods)
        return getattr(focus(), "label", lambda: "colours")()

    stops = [w for w in row.shown_widgets() if w.isEnabled()]
    assert len([w for w in stops if w.focusPolicy() != QtCore.Qt.NoFocus]) == 1
    win.activateWindow()
    row.focus_row()
    # along the upper line, a grey button passed over
    assert press(QtCore.Qt.Key_Home) == "Undo"
    along = [press(QtCore.Qt.Key_Right) for _ in range(9)]
    assert along == ["Select", "Find", "Text", "Line", "Rectangle", "Ellipse", "Polygon", "Button", "Genie"]
    assert press(QtCore.Qt.Key_Left) == "Button"
    # to the lower line and along it
    assert press(QtCore.Qt.Key_Down) == "Number" and press(QtCore.Qt.Key_Left) == "Pipe"
    assert press(QtCore.Qt.Key_Up) == "Polygon"
    assert press(QtCore.Qt.Key_End) == "Flip Horizontal"
    assert press(QtCore.Qt.Key_Right) == "Undo"
    assert [w for w in stops if w.focusPolicy() != QtCore.Qt.NoFocus] == [stops[0]]
    QTest.keyClick(focus(), QtCore.Qt.Key_Escape)
    _pump()
    assert focus() is win.view


def test_down_opens_a_menu(win, monkeypatch):
    row, opened = win.tool_row, []
    win.activateWindow()
    row.focus_row()
    for name, mods in (("Rectangle", QtCore.Qt.NoModifier), ("Find", QtCore.Qt.AltModifier)):
        b = _button(win, name)
        monkeypatch.setattr(b, "showMenu", lambda name=name: opened.append(name))
        QTest.keyClick(b, QtCore.Qt.Key_Down, mods)
    assert opened == ["Rectangle", "Find"]


def test_the_keyboard_stays_on_the_row_when_its_button_goes_grey(win):
    _select(win, _rects(win, 1))
    row = win.tool_row
    win.activateWindow()
    row.focus_row()
    delete = _button(win, "Delete")
    row._pick_tab_stop(delete)
    delete.setFocus(QtCore.Qt.TabFocusReason)
    win.act_del.trigger()  # (nothing is selected any more)
    _pump()
    assert not delete.isEnabled()
    now = QtWidgets.QApplication.focusWidget()
    assert now is not delete and now in row.shown_widgets()


def test_every_button_is_named_for_a_screen_reader(win):
    _select(win, _rects(win, 2))
    from ctgedit.ui.style.accessibility import accessible_name

    assert win.tool_row.accessibleName() == "Tools"
    for w in win.tool_row.shown_widgets() + win.header_buttons:
        assert accessible_name(w), w
        assert w is win.new_colours or w.toolTip() or _tip(w), w


def test_the_status_bar_keeps_its_fields_while_the_pointer_crosses_the_row(win):
    from ctgedit.ui.panels import status_items

    a = _rects(win, 1)[0]
    _select(win, [a])
    for b in win.tool_row.shown_widgets() + win.header_buttons:
        pos = QtCore.QPointF(b.rect().center())
        QtWidgets.QApplication.sendEvent(b, QtGui.QEnterEvent(pos, pos, QtCore.QPointF(b.mapToGlobal(pos))))
        assert status_items.field(win, "selection").isVisible() and win.statusBar().field.isVisible(), b


# --------------------------------------------------------------------------- the bar
def test_the_tool_row_cannot_be_hidden_by_a_right_click_or_moved(win):
    bar = win._tool_bar
    assert not bar.isMovable() and not bar.isFloatable()
    assert not bar.toggleViewAction().isVisible()
    assert bar.contextMenuPolicy() == QtCore.Qt.PreventContextMenu


def test_focus_mode_hides_the_menus_and_keeps_the_tools(win):
    win.act_focus_mode.trigger()
    _pump()
    try:
        assert win.tool_row.isVisible() and win.menuBar().height() == 0
    finally:
        win.act_focus_mode.trigger()
        _pump()
    assert win.menuBar().height() > 0


def test_a_text_size_change_measures_the_names_again(win):
    from ctgedit.ui.style import theme

    genie = _button(win, "Genie")
    before = genie.width()
    theme.apply_theme(_app(), "dark", 1.5)
    win.tool_row.resize(3000, win.tool_row.height())
    assert genie.named() and genie.width() > before * 1.2


def test_the_icons_of_the_row_are_drawn(win):
    _select(win, _rects(win, 2))
    for w in win.tool_row.shown_widgets() + win.header_buttons:
        if w is not win.new_colours:
            assert not w.icon().isNull(), w.accessibleName()
            assert isinstance(w.icon(), QtGui.QIcon)
