"""The command search (Ctrl+K): what a name typed finds, and what Enter does with it."""

import json
import os
import re
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from qtkit import app as _app

INVENTORY = os.path.join(os.path.dirname(__file__), "..", "docs", "ctdraw_inventory.json")


def _pump(n=4):
    for _ in range(n):
        _app().processEvents()


@pytest.fixture()
def win(fx_page, tmp_path):
    """A window with a page of its own open and nothing selected."""
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1600, 1000)
    w.show()
    page = tmp_path / "Mixer.ctg"
    shutil.copyfile(fx_page("FxAnim"), page)
    w.open_document(str(page))
    w._set_selection([])
    _pump()
    yield w
    w.palette_popup.hide()
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _pump()


def _select_one(w):
    w._set_selection([w.doc.page.roots()[1]])
    _pump()


def _find(w, text):
    """The command rows of ``text``."""
    p = w.palette_popup
    if not p.isVisible():
        p.open_at()
    p._edit.setText(text)
    return [r for r in p._list.rows() if r.kind == "command"]


def _enter(w, text, mods=QtCore.Qt.NoModifier):
    _find(w, text)
    e = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Return, mods, "")
    QtWidgets.QApplication.sendEvent(w.palette_popup._edit, e)
    _pump()


# --------------------------------------------------------------------------- exact names
@pytest.mark.parametrize(
    "name, tool", [("Text", "text"), ("button", "button"), ("Symbol", "symbol"), ("Line", "line")]
)
def test_a_tools_name_and_enter_arm_the_tool(win, name, tool, monkeypatch):
    from ctgedit.ui.browser.dialog import PageBrowserDialog

    # (the Symbol tool asks which symbol first)
    monkeypatch.setattr(
        PageBrowserDialog, "get_library_element", staticmethod(lambda *a, **k: ("fx.ctl", "one", "symbol"))
    )
    _enter(win, name)
    assert win.tool_actions[tool].isChecked()
    assert win.sel_filter.currentText() == "Everything"


def test_a_tools_name_half_typed_finds_the_tool(win):
    for text, cid in (("tex", "tool.text"), ("butt", "tool.button"), ("symb", "tool.symbol")):
        assert _find(win, text)[0].cid == cid, text


def test_the_choices_of_select_only_say_so_and_come_after_the_commands(win):
    rows = _find(win, "text")
    k = next(k for k, r in enumerate(rows) if r.cid == "sel.filter.textandnumbers")
    assert rows[k].text == "Select Only: Text and numbers"
    assert k > max(i for i, r in enumerate(rows) if r.cid in ("tool.text", "act_edit_text"))
    assert _find(win, "select only button")[0].cid == "sel.filter.buttons"
    _select_one(win)
    win.palette_popup.hide()
    assert _find(win, "library element")[0].text == "Select Same: Library Element"


def test_whole_first_words_come_before_a_word_begun(win):
    cids = [r.cid for r in _find(win, "run")]
    assert cids.index("act_run") < cids.index("external.runtime_manager")


# --------------------------------------------------------------------------- the panels
PANELS = {
    "Library": "dock_library",
    "Tags": "dock_tags",
    "Objects": "dock_objects",
    "Properties": "dock_props",
    "History": "dock_history",
    "Changes": "dock_changes",
    "Findings": "dock_findings",
    "Preview States": "dock_preview_states",
    "Navigator": "dock_navigator",
}


@pytest.mark.parametrize("name", PANELS)
def test_a_panels_name_goes_to_the_panel_and_never_hides_it(win, name):
    dock = getattr(win, PANELS[name])
    for shown in (True, False):
        dock.setVisible(shown)
        _pump()
        win.view.setFocus()
        r = _find(win, name)[0]
        # (Preview States is a command of View too: that one row)
        assert r.cid in ("panel." + PANELS[name][len("dock_") :], "act_preview_states")
        assert r.check is None  # (no switch: it goes there)
        assert r.tip == "Go to the %s panel." % dock.windowTitle()
        _enter(win, name)
        assert not dock.isHidden() and not dock.visibleRegion().isEmpty()
        fw = win.focusWidget()
        assert fw is not None and (fw is dock or dock.isAncestorOf(fw))


def test_every_preview_states_row_goes_to_the_panel(win):
    win.dock_preview_states.show()
    _pump()
    rows = _find(win, "preview states")
    k = next(k for k, r in enumerate(rows) if r.cid == "act_preview_states")
    win.palette_popup._list.setCurrentRow(k)
    win.palette_popup._run_current()
    _pump()
    assert not win.dock_preview_states.isHidden() and win.act_preview_states.isChecked()


def test_shift_enter_shows_a_panel_and_keeps_the_search_open(win):
    win.dock_tags.hide()
    _enter(win, "tags", QtCore.Qt.ShiftModifier)
    assert not win.dock_tags.isHidden() and win.palette_popup.isVisible()
    _enter(win, "tags", QtCore.Qt.ShiftModifier)
    assert not win.dock_tags.isHidden()


def test_properties_is_the_objects_with_one_selected_else_the_panel_then_the_pages(win):
    cids = [r.cid for r in _find(win, "Properties")]
    assert cids[:2] == ["panel.props", "act_page_props"]
    win.palette_popup.hide()
    _select_one(win)
    cids = [r.cid for r in _find(win, "Properties")]
    assert cids[:2] == ["act_obj_props", "panel.props"]


# --------------------------------------------------------------------------- the words
def test_us_and_uk_spelling_are_the_same():
    from ctgedit.ui import search_rows as SR

    for us, uk in (
        ("Colors", "Colours"),
        ("Edit Favorite Colors", "Edit Favourite Colours"),
        ("Centered", "Centred"),
        ("Align Horizontal Centers", "Align Horizontal Centres"),
        ("centering", "centring"),
        ("gray", "grey"),
        ("customize", "customise"),
        ("labeled", "labelled"),
        ("dialog", "dialogue"),
        ("Behavior", "Behaviour"),
    ):
        assert SR.same(us, uk) and SR.same(uk, us), (us, uk)
        assert SR.rank(us, uk) == SR.rank(uk, us) == 0, (us, uk)
        # each letter typed on the way, in the text's own spelling
        for k in range(1, len(uk) + 1):
            assert SR.rank(uk[:k], uk) == 0, uk[:k]
    assert SR.rank("cente", "Centred") == 0
    # the letters found are the text's own
    assert SR.match("color", "Fill Colour")[1] == [5, 6, 7, 8, 9, 10]
    assert SR.match("colours", "FillColors")[1] == [4, 5, 6, 7, 8, 9]
    assert SR.match("red", "COLORRed")[1] == [5, 6, 7]
    # a part of another word is no spelling
    assert not SR.same("percenter", "percentre") and SR.rank("error", "PercentError") == 10 + 1
    assert SR.rank("gray", "Great") == -1


def test_the_us_names_find_the_colour_commands(win):
    found = [r.cid for r in _find(win, "color")]
    assert {"act_swap_colors", "act_adjust_colors", "act_fav_colors"} <= set(found)
    assert _find(win, "swap color")[0].cid == "act_swap_colors"
    assert _find(win, "favorite")[0].cid == "act_fav_colors"


def test_the_words_beside_another_name_count(win):
    _select_one(win)
    assert [r.cid for r in _find(win, "Mirror vertical")] == ["act_flip_v"]
    assert _find(win, "mirror horizontal")[0].cid == "act_flip_h"
    assert [r.cid for r in _find(win, "mirror")][:2] == ["act_flip_h", "act_flip_v"]
    assert [r.cid for r in _find(win, "Setup Wizard")] == ["external.setup_wizard"]
    # letters in order are for one word ('dh'): this is no Show Selection Toolbar
    assert _find(win, "Show Tool Bar") == []


#: what a job is called -> the command that does it, or a page of Object Properties
WORDS = {
    "page size": "act_page_props",
    "page colour": "act_page_props",
    "background color": "act_page_props",
    "change template": "act_page_props",
    "find a page": "act_quick_open",
    "goto page": "act_quick_open",
    "delete page": "act_open",
    "import bitmap": "act_import",
    "insert picture": "act_import",
    "find tag": "act_go_tags",
    "attach symbol": "act_attach_super",
    "unlink": "act_cut_link",
    "save as symbol": "act_copy_to_lib",
    "create genie": "act_copy_to_lib",
    "object number": "act_goto",
    "an number": "act_goto",
    "find object": "act_goto",
    "move object": "act_adjust",
    "nudge": "act_adjust",
    "grid spacing": "act_grid_setup",
    "toolbox": "act_show_tools",
    "toolbar": "act_show_tools",
    "slow keys": "act_slow_keys",
    "eyedropper": "act_copy_appearance",
    "pick up colour": "act_copy_appearance",
    "copy colour": "act_copy_appearance",
    "project editor": "external.studio",
    "citect explorer": "external.studio",
    "database exchange": "insert.activex",
    "cut link": "act_cut_link",
    "ungroup": "act_ungroup",
    "polyline": "tool.polygon",
    "circle": "tool.ellipse",
    "grid": "act_grid_setup",
    "options": "act_options",
    "thickness": "Appearance > General",
    "line width": "Appearance > General",
    "rounded corners": "Appearance > General",
    "gradient": "Appearance > General",
    "visibility": "Appearance > Visibility",
    "animation point": "Access > General",
    "tool tip": "Access > General",
    "privilege": "Access > General",
    "area": "Access > General",
    "disable": "Access > Disable",
    "slider": "Slider > Horizontal",
    "movement": "Movement > Horizontal",
    "touch command": "Input > Touch",
    "keyboard command": "Input > Keyboard Commands",
}


def _first(w, text):
    _find(w, text)
    r = w.palette_popup._list.rows()[0]
    return r.text.removeprefix("Object Properties > ") if r.kind == "property" else r.cid


def test_a_jobs_words_give_its_command_first(win):
    for select in (False, True):
        if select:
            win.palette_popup.hide()
            kinds = [win.doc.page.objects[i].kind.value for i in win.doc.page.roots()]
            win._set_selection([win.doc.page.roots()[kinds.index("rectangle")]])
            _pump()
        assert {text: _first(win, text) for text in WORDS} == WORDS


def test_words_in_any_order_find_a_command_before_the_manual(win):
    # (the label's, the other names', the search words' and the menu path's)
    assert _first(win, "size page") == "act_page_props"
    assert _first(win, "guidelines snap") == "act_snap_guides"
    assert _first(win, "layout tools") == "act_show_tools"


def test_every_word_belongs_to_a_command(win):
    from ctgedit.ui.main_window_base import BUILDER_NAMES, COMMAND_WORDS

    names = {name for name, _a in win._command_actions()}
    assert not (set(COMMAND_WORDS) | set(BUILDER_NAMES)) - names - {"tool.db_exchange"}


# --------------------------------------------------------------------------- the object's properties
def test_a_property_opens_the_sheet_on_its_page_at_its_field(win, monkeypatch):
    opened = []
    monkeypatch.setattr(win, "edit_object_page", lambda *a: opened.append(a))
    _find(win, "tool tip")
    r = win.palette_popup._list.rows()[0]
    assert not r.enabled and r.reason == "Select an object first."
    _enter(win, "tool tip")
    assert win.palette_popup.isVisible() and not opened
    assert win.palette_popup.footer_text().endswith("Select an object first.")
    win.palette_popup.hide()
    _select_one(win)
    _enter(win, "tool tip")
    assert not win.palette_popup.isVisible()
    assert opened == [(win._sel[0], "access#COMMENT")]


def test_only_the_pages_the_object_has_are_found(win):
    from ctgedit.ui.objprops import registry

    _select_one(win)
    _find(win, "general")
    shown = [r.data.title for r in win.palette_popup._list.rows() if r.kind == "property"]
    has = registry.pages_for(registry.SheetContext.for_object(win.doc, win._sel[0]))
    assert shown and set(shown) <= {p.title for p in has}


# --------------------------------------------------------------------------- the reasons
def test_edit_composite_genie_finds_edit_definition_with_its_reason(win):
    for select in (False, True):
        if select:
            _select_one(win)
        r = _find(win, "Edit Composite Genie")[0]
        assert r.cid == "act_edit_definition" and not r.enabled
        assert r.reason == "Select one genie or symbol of a library first."
        win.palette_popup.hide()


#: a sentence: a capital letter first, more than one word, a full stop
SENTENCE = re.compile(r"[A-Z][^ ]* .+\.")


def test_every_rule_has_a_sentence():
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui.style import tips

    for rule in MainWindow.ENABLE_WHEN:
        assert SENTENCE.fullmatch(tips.need_of("act_none", rule)), rule
    for name in MainWindow.CUSTOM_ENABLE:
        assert SENTENCE.fullmatch(tips.need_of(name)), name
    for key, text in tips.NEEDS.items():
        assert SENTENCE.fullmatch(text), key


def test_every_greyed_command_says_why_in_the_tips_the_status_bar_and_the_search(win):
    from ctgedit.ui.dialog.palette import needs_text
    from ctgedit.ui.style import tips

    def check():
        win.palette_popup._harvest()
        off = [c for c in win.palette_popup._commands if not c.enabled()]
        for c in off:
            need = tips.needs(c.action)
            assert SENTENCE.fullmatch(need), (c.cid, need)
            assert needs_text(c.action) == need
            tip = c.action.statusTip()
            # a full stop, then the reason
            assert re.search(r"[.?!)] %s$" % re.escape(need), tip), (c.cid, tip)
        return {c.cid for c in off}

    off = check()
    assert {"act_new_from_last", "act_repeat", "act_prev_view", "act_next_view", "act_next_page"} <= off
    assert {"act_close_others", "act_close_right", "act_reopen_closed", "act_group", "act_dup"} <= off
    _select_one(win)
    check()
    win.doc.dirty = False
    win.close_current_document()
    _pump()
    assert win.doc is None
    assert {"act_copy_page_name", "act_run", "act_save", "tool.line"} <= check()


def test_a_status_tip_gets_its_reason_and_loses_it_again(win):
    from ctgedit.ui.style import tips

    a = win._act("Try", lambda: None)
    a.setStatusTip("Save it as a file")
    a.setProperty(tips.NEEDS_PROP, tips.NEEDS["tab"])
    a.setEnabled(False)
    tips.show_need_in_status_tip(a)
    assert a.statusTip() == "Save it as a file. Open a page first."
    assert tips.description(a) == "Save it as a file."
    a.setEnabled(True)
    assert a.statusTip() == "Save it as a file"


# --------------------------------------------------------------------------- the Graphics Builder's names
#: the menus of the inventory that are the editor's (its context menu repeats them) -> the
#: command each label is in ctgedit
BUILDER = {
    "File": {
        "New": "act_new",
        "Open": "act_open",
        "Close": "act_close_doc",
        "Find": "act_find",
        "Save": "act_save",
        "Save As": "act_save_as",
        "Save All": "act_save_all",
        "Import": "act_import",
        "Import As Flashing": "act_import_flash",
        "Properties": "act_page_props",
        "Defaults": "act_page_defaults",
        "Compile": "act_compile",
        "Run": "act_run",
        "Print": "act_print",
        "Print Setup": "act_print_setup",
        "Exit": "act_exit",
    },
    "Edit": {
        "Undo": "act_undo",
        "Redo": "act_redo",
        "Cut": "act_cut",
        "Copy": "act_copy",
        "Paste": "act_paste",
        "Paste Special": "act_paste_special",
        "Insert ActiveX Control": "insert.activex",
        "Insert Database Exchange": "insert.activex",
        "Insert Process Analyst": "tool.process_analyst",
        "Delete": "act_del",
        "Duplicate": "act_dup",
        "Select All": "act_sel_all",
        "Find": "act_find",
        "Replace": "act_replace",
        "Cut Link": "act_cut_link",
        "Paste Symbol": "tool.symbol",
        "Paste Symbol As Flashing": "act_paste_flash",
        "Paste Genie": "act_paste_genie",
        "Paste Composite Genie": "act_paste_composite",
        "Copy to Library": "act_copy_to_lib",
        "Attach Super Genies": "act_attach_super",
        "Lock object": "act_lock_toggle",
        "Unlock Object": "act_lock_toggle",
        "Break Lock Mode": "act_break_lock",
        "Properties": "act_obj_props",
        "Genie Parameters": "act_genie_params",
        "Edit Composite Genie": "act_edit_definition",
    },
    "View": {
        "Refresh": "act_refresh",
        "Grid Setup": "act_grid_setup",
        "Snap to Grid": "act_snap",
        "Guidelines Setup": "act_guidelines",
        "Snap to Guidelines": "act_snap_guides",
        "Show Tools": "act_show_tools",
        "Show Zoom": "act_zoom_window",
        "Show Status Bar": "act_status_bar",
        "Cross Hair Cursor": "act_crosshair",
        "Cursor Keys Slow Speed": "act_slow_keys",
    },
    "Objects": {
        "Free Hand Line": "tool.freehand",
        "Straight Line": "tool.line",
        "Rectangle": "tool.rectangle",
        "Ellipse": "tool.ellipse",
        "Polygon": "tool.polygon",
        "Pipe": "tool.pipe",
        "Text": "tool.text",
        "Number": "tool.number",
        "Button": "tool.button",
        "Symbol Set": "tool.symbol_set",
        "Trend": "tool.trend",
        "Cicode Object": "tool.cicode_object",
        "Web Content": "tool.web_content",
        "Scheduler": "tool.scheduler",
    },
    "Text": {
        "Font": "act_font_dialog",
        "Bold": "textflag.bold",
        "Italic": "textflag.italic",
        "Underline": "textflag.underline",
        "Strikeout": "textflag.strikeout",
        "Left Justified": "justify.left",
        "Centered": "justify.centre",
        "Right Justified": "justify.right",
        "Normal": "effect.normal",
        "Shadowed": "effect.shadowed",
        "Raised": "effect.raised",
        "Lowered": "effect.lowered",
        "Embossed": "effect.embossed",
    },
    "Arrange": {
        "Adjust Position and Size": "act_adjust",
        "Align": "act_align_dialog",
        "Rotate": "act_rot_cw",
        "Mirror": "act_flip_h",
        "Group Objects": "act_group",
        "Ungroup Objects": "act_ungroup",
        "Bring to Front": "act_front",
        "Send to Back": "act_back",
        "Bring Forwards": "act_fwd",
        "Send Backwards": "act_bwd",
    },
    "Tools": {
        "Goto Object": "act_goto",
        "Swap Colors": "act_swap_colors",
        "Adjust Colors": "act_adjust_colors",
        "Edit Favorite Colors": "act_fav_colors",
        "Convert to Bitmap": "act_to_bitmap",
        "Bitmap Editor": "act_bitmap_editor",
        "Update Pages in Active and Included Projects": "act_update_pages",
        "Pack Libraries in Active Project": "act_pack_libs",
        "Pack Libraries in Active and Included Projects": "act_pack_libs",
        "Plant SCADA Studio": "external.studio",
        "Cicode Editor": "external.cicode_editor",
        "Computer Setup Wizard": "external.setup_wizard",
        "Computer Setup Editor": "external.setup_editor",
        "Runtime Manager": "external.runtime_manager",
        "Options": "act_options",
    },
    "Window": {"Cascade": "act_cascade", "Tile Horizontally": "act_tile_h", "Tile Vertically": "act_tile_v"},
    "Help": {
        "Help": "act_help",
        "Online Help": "act_help",
        "Graphics Builder Help": "act_help",
        "Cicode Functions": "act_cicode_ref",
        "About": "act_about",
    },
    "Canvas context menu (right-click)": {
        "Cut": "act_cut",
        "Copy": "act_copy",
        "Paste": "act_paste",
        "Group": "act_group",
        "Ungroup": "act_ungroup",
        "Properties": "act_obj_props",
        "Genie Parameters": "act_genie_params",
        "Edit Composite Genie": "act_edit_definition",
        "Page Properties": "act_page_props",
    },
    "Zoom window (F10)": {"Zoom In": "act_zoom_in", "Zoom Out": "act_zoom_out"},
    "Legacy V3/V4 'Objects' menu strings (shown only with 'Show version 3.xx/4.xx tools' option)": {
        "Number": "tool.number",
        "Digital Text": "legacy.digital_text",
        "Symbol": "tool.symbol",
        "Color Flood": "legacy.color_flood",
        "Bar Graph": "legacy.bar_graph",
        "Trend": "tool.trend",
        "Button": "tool.button",
        "String": "legacy.string",
        "Animated Symbol": "legacy.animated_symbol",
        "Slider": "legacy.slider",
        "Animation Keyboard": "legacy.animation_keyboard",
        "Pagewide Keyboard": "legacy.pagewide_keyboard",
        "Cicode Object": "tool.cicode_object",
        "Variable Tags": "act_go_tags",
    },
}
#: the labels that find no command of theirs, and why
NOT_HERE = {
    ("View", "Show Tool Bar"): "the tool row always shows",
    ("View", "Show Scroll Bars"): "the scroll bars always show",
    ("Objects", "Pelco Camera Viewer"): "offered only when a page of the install holds one",
    ("Window", "Arrange Icons"): "pages are tabs: there are no icons",
}
#: the menus whose commands are another window's
OTHER_WINDOWS = {"Bitmap Editor menus (embedded editor)": "the bitmap editor's own buttons"}


def _inventory():
    """(menu, label) of every command of the Graphics Builder's menus."""
    with open(INVENTORY, encoding="utf-8") as f:
        menus = json.load(f)["menus"]["menus"]
    out = []
    for m in menus:
        for item in m["items"]:
            if not item.startswith("---"):
                label = re.split(r"\s+[(\[]", item)[0].rstrip(".")
                if (m["menu"], label) not in out:
                    out.append((m["menu"], label))
    return out


def test_every_graphics_builder_name_finds_its_command(win):
    from ctgedit.ui.prefs.settings import app_settings

    app_settings().setValue("opt/show_legacy_tools", True)
    win._apply_surface_options()
    names = [x for x in _inventory() if x[0] not in OTHER_WINDOWS]
    listed = {(menu, label) for menu, rows in BUILDER.items() for label in rows} | set(NOT_HERE)
    assert set(names) == listed
    lost = []
    for select in (False, True):
        if select:
            win.palette_popup.hide()
            _select_one(win)
        for menu, label in names:
            if (menu, label) in NOT_HERE:
                continue
            cid = BUILDER[menu][label]
            first = [r.cid for r in _find(win, label)[:3]]
            if cid not in first:
                lost.append((label, cid, first))
    assert not lost
    for _menu, label in NOT_HERE:
        assert _find(win, label) == [], label
