"""The tool row: what it shows for which selection, that it always fits, its keyboard, and
the commands beside the menus."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest  # noqa: E402
from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from qtkit import app as _app  # noqa: E402

DRAWING = ["Undo", "Redo", "Select", "Text", "Line", "Shape", "Polygon", "Pipe", "Button", "Number"]
DRAWING += ["Genie", "Library", "colours", "More tools"]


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


def _names(w, side):
    row = w.tool_row
    out = []
    for b in row.shown_widgets(side):
        if b is w.new_colours:
            out.append("colours")
        elif b is row.more_button(side):
            out.append(b.accessibleName())
        else:
            out.append(b.label())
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


def _wanted(row, side):
    """Every command of the buttons that apply now, on the row or not."""
    return [a for p in row._sides[side] if p.wanted() for a in p.entries_fn() if a is not None]


def _select(w, members):
    w._set_selection(members)
    _pump()


def _pick(w, *want):
    """The first own root of each kind in ``want``."""
    objs = w.doc.page.objects
    roots = [i for i in w.doc.page.roots() if not objs[i].raw.get("_from_template")]
    out = []
    for kind in want:
        out.append(next(i for i in roots if objs[i].kind.value == kind and i not in out))
    return out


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
def test_with_nothing_selected_only_the_drawing_tools_show(win):
    _select(win, [])
    assert _names(win, "left") == DRAWING
    assert _names(win, "right") == []


def test_a_selection_brings_the_commands_that_apply_to_it(win):
    a, b = _rects(win, 2)
    _select(win, [a])
    assert _names(win, "right") == ["Order", "Rotate", "Duplicate", "Delete"]
    _select(win, [a, b])
    assert _names(win, "right") == ["Align", "Distribute", "Order", "Rotate", "Group", "Duplicate", "Delete"]
    win.act_group.trigger()
    _pump()
    assert "Ungroup" in _names(win, "right") and "Group" not in _names(win, "right")


def test_a_text_brings_the_text_commands(win):
    t = _new(win, "text", (110, 210, 190, 230), None, text="Level")
    _select(win, [t])
    names = _names(win, "right")
    assert names[:6] == ["Edit Text", "Font", "Bold", "Italic", "Underline", "Justify"]
    assert "Parameters" not in names


def test_a_genie_brings_its_parameters_first(win):
    _select(win, [_genie(win)])
    names = _names(win, "right")
    assert names[0] == "Parameters" and "Edit Text" not in names


def test_every_button_at_the_right_has_a_command_that_can_run(win):
    a, b = _rects(win, 2)
    t = _new(win, "text", (110, 210, 190, 230), None, text="Level")
    for sel in ([a], [a, b], [t], [a, t], [_genie(win)]):
        _select(win, sel)
        for w in win.tool_row.shown_widgets("right"):
            if w is not win.tool_row.more_button("right"):
                assert any(c is not None and c.isEnabled() for c in w.commands()), w.label()


def test_the_drawing_tools_do_not_move_when_the_selection_changes(win):
    a, b = _rects(win, 2)
    for width in (1024, 1366, 1920):
        win.resize(width, 900)
        _select(win, [])
        before = [(n, w.geometry()) for n, w in zip(_names(win, "left"), win.tool_row.shown_widgets("left"))]
        _select(win, [a, b])
        now = [(n, w.geometry()) for n, w in zip(_names(win, "left"), win.tool_row.shown_widgets("left"))]
        assert now == before, width


def test_names_show_in_a_wide_window_only(win):
    select = next(b for b in win.tool_row.shown_widgets("left") if getattr(b, "label", str)() == "Select")
    assert select.named() and select.toolButtonStyle() == QtCore.Qt.ToolButtonTextBesideIcon
    win.resize(1366, 900)
    _pump()
    assert not select.named() and select.toolButtonStyle() == QtCore.Qt.ToolButtonIconOnly
    assert select.accessibleName() == "Select" and ">Select<" in _tip(select)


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
            for w, box in zip(shown, boxes):
                assert row.rect().contains(box), (case, w)
                assert box.width() >= w.minimumWidth() and box.height() >= w.minimumHeight(), (case, w)
                if w is not win.new_colours:
                    asks = w.minimumSizeHint()
                    assert box.width() >= asks.width() and box.height() >= asks.height(), (case, w)
            for one, two in zip(boxes, boxes[1:]):
                assert one.right() < two.left(), case
            for side in ("left", "right"):
                on_row = [
                    c
                    for w in row.shown_widgets(side)
                    if w is not row.more_button(side) and hasattr(w, "commands")
                    for c in w.commands()
                ]
                in_menu = _entries(row.overflow_entries(side))
                lost = [c.text() for c in _wanted(row, side) if c not in on_row + in_menu]
                if side == "left" and win.new_colours in shown:
                    lost = [n for n in lost if n not in _colour_names(win)]
                assert not lost, (case, side)
                if row.overflow_entries(side):
                    assert row.more_button(side) in shown, case
            # the ones that always stay
            assert "Select" in _names(win, "left") and "Undo" in _names(win, "left"), case
            assert not sel or "Delete" in _names(win, "right"), case


def _colour_names(win):
    place = next(p for p in win.tool_row._sides["left"] if p.widget is win.new_colours)
    return [a.text() for a in place.entries_fn() if a is not None]


def test_the_row_is_as_high_as_the_density_asks(win):
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.style import theme

    for density, height in (("compact", 38), ("comfortable", 46), ("touch", 60)):
        app_settings().setValue("ui/density", density)
        theme.apply_theme(_app(), "dark", 1.0)
        _pump()
        assert win.tool_row.height() == height
    theme.apply_theme(_app(), "dark", 1.5)
    _pump()
    assert win.tool_row.height() == theme.px(60) > 60


def test_the_window_is_never_made_wider_by_the_row(win):
    win.resize(1000, 700)
    _select(win, _rects(win, 2))
    assert win.width() == 1000
    assert win.tool_row.width() <= 1000


# --------------------------------------------------------------------------- the menus
def _menu_commands(bar):
    return set(_entries(bar.actions()))


def test_every_command_of_the_row_is_in_the_menus_too(win):
    row = win.tool_row
    menus = _menu_commands(win.menuBar())
    hosted = [a for side in ("left", "right") for p in row._sides[side] for a in p.entries_fn() if a]
    hosted += [a for a in win.modern_v34_actions + win.insert_actions + win.legacy_actions]
    hosted += [b.defaultAction() for b in win.header_buttons]
    missing = [a.text() for a in hosted if a not in menus]
    assert len(hosted) > 60 and not missing, missing


def test_the_dots_list_the_tools_without_a_button(win):
    row = win.tool_row
    more = row.more_button("left")
    assert more.isVisible() and more.accessibleName() == "More tools"
    listed = _entries(row.overflow_entries("left"))
    for a in win.modern_v34_actions + win.insert_actions:
        assert a in listed
    menu = more.menu()
    menu.aboutToShow.emit()
    assert set(win.insert_actions) <= set(_entries(menu.actions()))


def test_a_command_in_the_overflow_menu_runs(win):
    _select(win, _rects(win, 2))
    win.tool_row.resize(420, win.tool_row.height())
    row = win.tool_row
    assert win.act_rot_cw in _entries(row.overflow_entries("right"))
    menu = row.more_button("right").menu()
    menu.aboutToShow.emit()
    n = len(win.doc.page.roots())
    next(c for c in _entries(menu.actions()) if c is win.act_group).trigger()
    _pump()
    assert len(win.doc.page.roots()) == n - 1


# --------------------------------------------------------------------------- the tools
def test_the_button_of_the_active_tool_is_lit(win):
    row = win.tool_row
    shape = next(b for b in row.shown_widgets("left") if getattr(b, "label", str)() == "Shape")
    select = next(b for b in row.shown_widgets("left") if getattr(b, "label", str)() == "Select")
    assert select.isChecked() and not shape.isChecked()
    # a tool picked elsewhere becomes the face of its button
    win.tool_actions["ellipse"].trigger()
    assert shape.defaultAction() is win.tool_actions["ellipse"] and shape.isChecked()
    assert not select.isChecked() and shape.text() == "Shape"
    win.tool_actions["select"].trigger()
    assert select.isChecked() and not shape.isChecked()
    assert shape.defaultAction() is win.tool_actions["ellipse"]  # (the one used last)


def test_bold_is_lit_for_a_bold_text(win):
    t = _new(win, "text", (110, 210, 190, 230), None, text="Level")
    r = _rects(win, 1)[0]
    _select(win, [t])
    bold = next(b for b in win.tool_row.shown_widgets("right") if b.label() == "Bold")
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
    b = next(b for b in win.tool_row.shown_widgets("left") if getattr(b, "label", str)() == "Text")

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
    stops = [w for w in row.shown_widgets() if w.isEnabled()]
    assert len([w for w in stops if w.focusPolicy() != QtCore.Qt.NoFocus]) == 1
    win.activateWindow()
    row.focus_row()
    QTest.keyClick(QtWidgets.QApplication.focusWidget(), QtCore.Qt.Key_Home)
    assert [w for w in stops if w.focusPolicy() != QtCore.Qt.NoFocus] == [stops[0]]
    for w in stops[1:]:
        QTest.keyClick(QtWidgets.QApplication.focusWidget(), QtCore.Qt.Key_Right)
        assert QtWidgets.QApplication.focusWidget() is w
    QTest.keyClick(stops[-1], QtCore.Qt.Key_Home)
    assert QtWidgets.QApplication.focusWidget() is stops[0]
    QTest.keyClick(stops[0], QtCore.Qt.Key_Left)
    assert QtWidgets.QApplication.focusWidget() is stops[-1]
    QTest.keyClick(stops[-1], QtCore.Qt.Key_Escape)
    _pump()
    assert QtWidgets.QApplication.focusWidget() is win.view


def test_the_keyboard_stays_on_the_row_when_its_button_goes(win):
    _select(win, _rects(win, 1))
    row = win.tool_row
    win.activateWindow()
    row.focus_row()
    QTest.keyClick(QtWidgets.QApplication.focusWidget(), QtCore.Qt.Key_End)
    last = QtWidgets.QApplication.focusWidget()
    assert last.defaultAction() is win.act_del
    win.act_del.trigger()  # (nothing is selected any more: the button is gone)
    _pump()
    assert not last.isVisible()
    assert QtWidgets.QApplication.focusWidget() in row.shown_widgets("left")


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

    before = win.tool_row.named_from()
    theme.apply_theme(_app(), "dark", 1.5)
    _pump()
    assert win.tool_row.named_from() > before * 1.2


def test_the_icons_of_the_row_are_drawn(win):
    _select(win, _rects(win, 2))
    for w in win.tool_row.shown_widgets() + win.header_buttons:
        if w is not win.new_colours:
            assert not w.icon().isNull(), w.accessibleName()
            assert isinstance(w.icon(), QtGui.QIcon)
