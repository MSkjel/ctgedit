"""The ribbon's layout."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from qtkit import app as _app

#: the page a window opens (the ribbon's layout does not depend on the page: any page gives
#: it a document window); the fake install's FxShapes (FxMain)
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
    w.ribbon._tabs.setCurrentIndex(0)
    _pump()
    return w


def _close(w):
    from ctgedit.ui.main_window import MainWindow

    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()


def _resize(w, width, height=1000):
    w.resize(width, height)
    _pump()
    w.ribbon._reflow()
    return w.ribbon.layout_states()


# --------------------------------------------------------------------------- plan_layout
def test_plan_layout_is_a_pure_function_of_the_width():
    from ctgedit.ui.ribbon import plan_layout

    groups = [
        (2, {"full": 300, "compact": 200, "collapsed": 80}),  # Select
        (2, {"full": 300, "compact": 120, "collapsed": 80}),  # Place
        (1, {"full": 400, "compact": 250, "collapsed": 70}),  # Create
        (3, {"full": 200, "compact": 90, "collapsed": 60}),
    ]  # Data
    gap = 4
    full = 1200 + 3 * gap
    assert plan_layout(full, groups, gap) == ["full"] * 4
    # the highest priority number first, then right to left within a priority
    assert plan_layout(full - 1, groups, gap) == ["full", "full", "full", "compact"]
    assert plan_layout(full - 120, groups, gap) == ["full", "compact", "full", "compact"]
    # every group goes compact before any collapses (big buttons drop labels first)
    assert plan_layout(700, groups, gap) == ["compact"] * 4
    states = plan_layout(650, groups, gap)
    assert states == ["compact", "compact", "compact", "collapsed"]
    assert plan_layout(650, groups, gap) == states  # (no state kept)
    # a group collapses only when that makes it narrower
    odd = [(2, {"full": 100, "compact": 60, "collapsed": 90})]
    assert plan_layout(10, odd) == ["compact"]


# --------------------------------------------------------------------------- the window
def test_the_same_width_gives_the_same_layout_whatever_the_resize_path(fx_page):
    w = _window(fx_page)
    try:
        fresh = _resize(w, 1600)
        assert _resize(w, 1024) != fresh
        assert _resize(w, 1600) == fresh
        _resize(w, 2400)
        assert _resize(w, 1600) == fresh
        at_1280 = _resize(w, 1280, 720)
        _resize(w, 1366, 720)
        assert _resize(w, 1280, 720) == at_1280
    finally:
        _close(w)


def test_at_1600_no_design_group_is_collapsed_and_arrange_keeps_labels(fx_page):
    w = _window(fx_page)
    try:
        states = dict(_resize(w, 1600, 1000))
        assert "collapsed" not in states.values(), states
        assert states["Arrange"] == "full", states
    finally:
        _close(w)


def test_the_commands_a_user_looks_for_keep_their_labels_at_1366(fx_page):
    """Go To, Find, Paste Genie, Object and Page Properties keep their names down to
    1366 px; the groups whose icons say enough (Create, Modify, Styles) narrow first."""
    w = _window(fx_page)
    try:
        for width in (1366, 1600, 1920):
            states = dict(_resize(w, width, 900))
            for caption in ("Select", "Place", "Properties"):
                assert states[caption] == "full", (width, states)
        for act in (w.act_goto, w.act_find, w.act_paste_genie, w.act_obj_props, w.act_page_props):
            btns = [b for b in w.ribbon.findChildren(QtWidgets.QToolButton) if b.defaultAction() is act]
            assert btns and btns[0].toolButtonStyle() != QtCore.Qt.ToolButtonIconOnly, act.text()
    finally:
        _close(w)


def test_the_selection_filter_is_a_menu_not_two_fields(fx_page):
    """Filter and Box are one small menu (in Edit > Select too); a filter in force shows on
    the button."""
    w = _window(fx_page)
    try:
        sel = next(g for g in w.ribbon.groups_of("Design") if g.caption == "Select")
        assert not sel._fields
        btn = w._sel_filter_btn
        assert [a.text() for a in btn.menu().actions() if not a.isSeparator()][:2] == [
            "Everything",
            "Lines and pipes",
        ]
        w.sel_filter.actions[3].trigger()
        assert w.sel_filter.currentIndex() == 3 and btn.text() == "Filter: Text and numbers"
        assert w.view._kind_filter is not None
        w.sel_marquee.actions[2].trigger()
        assert w.view._marquee_mode == "touch"
        w.sel_filter.setCurrentIndex(0)
        w.sel_marquee.setCurrentIndex(0)
        assert btn.text() == "Filter" and w.view._kind_filter is None
    finally:
        _close(w)


def test_at_1280_the_select_and_symbol_tools_are_buttons(fx_page):
    w = _window(fx_page)
    try:
        for width in (1280, 1024, 800):
            _resize(w, width, 720)
            for tool in ("select", "symbol"):
                act = w.tool_actions[tool]
                btns = [
                    b
                    for b in w.ribbon.findChildren(QtWidgets.QToolButton)
                    if b.defaultAction() is act and b.isVisible()
                ]
                assert btns, (width, tool)
                # pinned: labelled even when its group folds
                assert btns[0].toolButtonStyle() == QtCore.Qt.ToolButtonTextUnderIcon
    finally:
        _close(w)


def test_place_never_folds_and_the_help_says_the_order_the_groups_fold_in(fx_page):
    """Place's folded width (its pinned Symbol tool + the fold button) is never narrower than
    its icons: it keeps them at every width, and the manual says so."""
    w = _window(fx_page)
    try:
        for width in (602, 700, 800, 1024, 1280):
            states = dict(_resize(w, width, 720))
            assert states["Place"] != "collapsed", (width, states)
        narrow = dict(_resize(w, 602, 720))
        assert narrow["Place"] == "compact", narrow
        assert all(narrow[c] == "collapsed" for c in ("Properties", "Styles", "Arrange")), narrow
    finally:
        _close(w)
    md = open(
        os.path.join(os.path.dirname(__file__), "..", "ctgedit", "help", "pages", "the-window.md"),
        encoding="utf-8",
    ).read()
    text = " ".join(md.split())
    assert (
        "Then groups fold into one button: Properties and Styles first, then Arrange and Modify, then Create."
        in text
    )
    assert "Place keeps its Symbol tool and shows its other commands as icons." in text
    assert "then Place and Select" not in text


def _hosted(groups):
    out = []
    for g in groups:
        out += [a for a in g.menu_actions() if a is not None]
    return out


def test_every_command_the_ribbon_hosts_has_an_icon():
    w = _window(page=False)
    try:
        rb = w.ribbon
        missing = []
        for title in rb.tab_titles():
            for a in _hosted(rb.groups_of(title)):
                if a.icon().isNull():
                    missing.append("%s: %s" % (title, a.text()))
        for b in rb.findChildren(QtWidgets.QToolButton):
            a = b.defaultAction()
            if a is not None and a.icon().isNull() and a is not w.act_collapse_ribbon:
                missing.append(a.text())
        assert not missing, missing
        # the Tools tab shows icons
        util = rb.groups_of("Tools")
        assert util and all(not a.icon().isNull() for a in _hosted(util))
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


def test_widths_are_measured_once_and_again_after_a_text_size_change(fx_page):
    from ctgedit.ui.style import theme

    app = _app()
    theme.apply_theme(app, "dark", 1.0)
    w = _window(fx_page)
    try:
        _resize(w, 1600)
        g = w.ribbon.groups_of("Design")[2]
        before = g.widths()
        assert g._widths == before  # cached
        theme.apply_theme(app, "dark", 1.5)
        _pump()
        assert g.widths()["full"] > before["full"]  # measured again, bigger
    finally:
        theme.apply_theme(app, "dark", 1.0)
        _close(w)


def test_a_small_growth_keeps_the_layout_a_shrink_recomputes(fx_page):
    w = _window(fx_page)
    try:
        rb = w.ribbon
        _resize(w, 1400)
        before = rb.layout_states()
        last = rb._last_layout
        _resize(w, 1410)  # less than 24 px wider
        assert rb._last_layout == last and rb.layout_states() == before
        _resize(w, 1000)
        assert rb._last_layout != last
    finally:
        _close(w)


def test_the_caption_menus_list_every_command_and_the_extras():
    w = _window(page=False)
    try:
        rb = w.ribbon
        by = {g.caption: g for g in rb.groups_of("Design")}
        menu = by["Modify"]._caption_btn.menu()
        menu.aboutToShow.emit()
        acts = [a for a in menu.actions() if not a.isSeparator()]
        assert w.act_rot_ccw in acts and w.act_flip_v in acts and w.act_ungroup in acts
        assert w.act_dup in acts and w.act_del in acts
        arrange = by["Arrange"].menu_actions()
        assert all(a in arrange for a in w.align_actions)
        assert w.act_fwd in arrange and w.act_bwd in arrange
        place = by["Place"].menu_actions()
        assert w.act_paste_symbol in place and w.act_paste_flash in place and w.act_paste_super in place
        assert by["Modify"]._caption_btn.text() == "Modify"
        assert by["Modify"]._caption_btn.popupMode() == QtWidgets.QToolButton.InstantPopup
    finally:
        _close(w)


def test_dividers_between_groups_and_none_after_the_last(fx_page):
    w = _window(fx_page)
    try:
        _resize(w, 1600)
        groups = [g for g in w.ribbon.groups_of("Design") if not g.hidden_by_user]
        assert [g.divider for g in groups] == [True] * (len(groups) - 1) + [False]
    finally:
        _close(w)


def test_rotate_and_flip_offer_both_directions_and_remember_the_last():
    from ctgedit.ui.ribbon import VariantButton
    from ctgedit.ui.prefs.settings import app_settings

    w = _window(page=False)
    try:
        vbs = {b._key: b for b in w.ribbon.findChildren(VariantButton)}
        rot, flip = vbs["ui/variant/rotate"], vbs["ui/variant/flip"]
        assert rot._actions == [w.act_rot_cw, w.act_rot_ccw]
        assert flip._actions == [w.act_flip_h, w.act_flip_v]
        rot._remember(w.act_rot_ccw)
        assert rot.defaultAction() is w.act_rot_ccw
        assert app_settings().value("ui/variant/rotate") == w.act_rot_ccw.text()
    finally:
        _close(w)


def test_a_big_split_button_fits_its_label_and_arrow():
    from ctgedit.ui.ribbon import VariantButton, _label_width

    w = _window(page=False)
    try:
        for b in w.ribbon.findChildren(VariantButton):
            if b.toolButtonStyle() != QtCore.Qt.ToolButtonTextUnderIcon:
                continue
            label = _label_width(b, [b.defaultAction().text()])
            assert b.minimumWidth() >= label + 14, b.defaultAction().text()
    finally:
        _close(w)


def test_a_folded_group_keeps_its_pinned_tool_and_shows_an_icon():
    _app()
    from ctgedit.ui.ribbon import RibbonGroup

    host = QtWidgets.QWidget()
    QtWidgets.QHBoxLayout(host)
    from ctgedit.ui.style.theme import icon

    a1, a2, a3 = (
        QtGui.QAction(icon(n), t, host) for n, t in (("select", "Pick"), ("goto", "Go"), ("find", "Look"))
    )
    g = RibbonGroup("Select", 2, host)
    host.layout().addWidget(g)
    pin = g.add_big(a1, pinned=True)
    big = g.add_big(a2)
    small = g.add_small(a3)
    host.show()
    g.set_collapsed(True)
    _pump()
    assert pin.isVisible() and not big.isVisible() and not small.isVisible()
    fold = g._collapsed_btn
    assert fold is not None and fold.isVisible()
    assert fold.icon().cacheKey() == a2.icon().cacheKey()
    assert fold.text() == "Select"
    assert a1 not in [a for a in g.menu_actions(with_pinned=False)]
    g.set_collapsed(False)
    _pump()
    assert big.isVisible() and small.isVisible() and g._collapsed_btn is None
    host.deleteLater()


def test_a_folded_group_whose_only_big_button_is_pinned_never_repeats_it():
    """The Select group: Select is pinned and its only big button. The fold button shows
    another command's icon, not a second Select arrow."""
    _app()
    from ctgedit.ui.ribbon import RibbonGroup
    from ctgedit.ui.style.theme import icon

    host = QtWidgets.QWidget()
    QtWidgets.QHBoxLayout(host)
    a1, a2, a3 = (
        QtGui.QAction(icon(n), t, host) for n, t in (("select", "Pick"), ("goto", "Go"), ("find", "Look"))
    )
    g = RibbonGroup("Select", 2, host)
    host.layout().addWidget(g)
    g.add_big(a1, pinned=True)
    g.add_small(a2)
    g.add_small(a3)
    host.show()
    g.set_collapsed(True)
    _pump()
    fold = g._collapsed_btn
    assert fold is not None and fold.isVisible()
    assert fold.icon().cacheKey() != a1.icon().cacheKey()
    assert fold.icon().cacheKey() == a2.icon().cacheKey()
    host.deleteLater()


def test_a_small_split_button_keeps_its_width_when_its_face_changes():
    """Rotate and Flip are small split buttons: a face change never gives them the big
    buttons' minimum width (the group would fold earlier than on a fresh start). As icons
    they keep room for the icon and the arrow beside it."""
    _app()
    from ctgedit.ui.ribbon import RibbonGroup, VariantButton
    from ctgedit.ui.style.theme import icon

    host = QtWidgets.QWidget()
    QtWidgets.QHBoxLayout(host)
    a1, a2 = (
        QtGui.QAction(icon(n), t, host) for n, t in (("rotate_cw", "Turn right"), ("rotate_ccw", "Turn left"))
    )
    g = RibbonGroup("Modify", 2, host)
    host.layout().addWidget(g)
    vb = VariantButton([a1, a2], "test_small_split")
    g.add_small_widget(vb)
    host.show()
    g.set_compact(True)
    _pump()
    assert vb.small and vb.toolButtonStyle() == QtCore.Qt.ToolButtonIconOnly
    before = vb.minimumWidth()
    vb._remember(a2)
    _pump()
    assert vb.defaultAction() is a2
    assert vb.minimumWidth() == before == vb.iconSize().width() + 22
    assert vb.minimumSizeHint().width() <= vb.sizeHint().width()
    g.set_compact(False)
    vb._remember(a1)
    _pump()
    assert vb.minimumWidth() == 0
    host.deleteLater()


def _cut(group):
    """The group's buttons and fields that stick out of it."""
    from ctgedit.ui.ribbon import _layout_widgets

    box = group.contentsRect()
    return [
        (w.accessibleName() or type(w).__name__, w.geometry().getRect())
        for w in _layout_widgets(group.layout())
        if w.isVisible() and (w.y() < box.top() or w.geometry().bottom() > box.bottom())
    ]


def test_no_density_or_text_size_cuts_the_ribbon(fx_page):
    """Every command of every tab lies inside its group, and two fields of a column never
    touch."""
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.ribbon import big_height, small_height
    from ctgedit.ui.style import theme

    app = _app()
    w = _window(fx_page)
    try:
        w.resize(1920, 1000)
        rb = w.ribbon
        rb.set_context_tabs(["Text", "Shape", "Genie"])
        for name, table in theme.DENSITY.items():
            app_settings().setValue("ui/density", name)
            for scale in (1.0, 1.5):
                theme.apply_theme(app, "dark", scale)
                _pump()
                assert (big_height(), small_height()) == (
                    theme.px(table["big_h"]),
                    theme.px(table["small_h"]),
                )
                for k in range(rb._tabs.count()):
                    rb._tabs.setCurrentIndex(k)
                    _pump(2)
                    for g in rb._groups[rb._stack.currentIndex()]:
                        if not g.isVisible():
                            continue
                        assert not _cut(g), (name, scale, g.caption)
                        ys = [f.geometry() for _lb, f in g._fields if f.isVisible()]
                        assert not any(a.intersects(b) for a in ys for b in ys if a is not b)
                        for _lb, f in g._fields:
                            assert f.height() >= f.sizeHint().height(), (name, scale, g.caption)
    finally:
        app_settings().setValue("ui/density", "comfortable")
        theme.apply_theme(app, "dark", 1.0)
        _close(w)


def test_compact_density_hides_the_captions():
    app = _app()
    from ctgedit.ui.prefs.settings import app_settings
    from ctgedit.ui.style import theme
    from ctgedit.ui.ribbon import RibbonGroup

    host = QtWidgets.QWidget()
    QtWidgets.QHBoxLayout(host)
    g = RibbonGroup("Colours", 2, host)
    host.layout().addWidget(g)
    g.add_big(QtGui.QAction(theme.icon("swap_colours"), "Swap", host))
    host.show()
    _pump()
    assert g._caption_btn.isVisible()
    app_settings().setValue("ui/density", "compact")
    try:
        theme.apply_theme(app, "dark", 1.0)
        g.apply_metrics()
        _pump()
        assert not g._caption_btn.isVisible()
    finally:
        app_settings().setValue("ui/density", "comfortable")
        theme.apply_theme(app, "dark", 1.0)
        host.deleteLater()


def _header(w):
    hs = w.ribbon._tabs
    return (w.header_search.state, w.header_search.companions_named(), hs.width(), hs.sizeHint().width())


def test_a_contextual_tab_fits_the_header_as_a_resize_does(fx_page):
    """A genie selected at a fixed width: the header is laid out as when the window is
    resized to that width with the tab already there."""
    from ctgedit.ui.style import theme

    app = _app()
    theme.apply_theme(app, "dark", 1.5)
    w = _window(fx_page)
    try:
        for width in (1280, 1180, 1100):
            w.ribbon.set_context_tabs([])
            _resize(w, width, 720)
            w.ribbon.set_context_tabs(["Genie"])
            _pump()
            first = _header(w)
            _resize(w, 1024, 720)
            _resize(w, width, 720)
            assert _header(w) == first, width
            assert first[2] >= first[3], "the tab names fit"
    finally:
        theme.apply_theme(app, "dark", 1.0)
        _close(w)
