"""Every row of the Settings window, declared once (docs/UI_GUIDE.md, 'State').

A row is a :class:`SettingRow`: its page, its section, the setting it shows, its label, its
kind and what applies a change. The window lays the pages and sections out in the order of
:data:`ROWS` and builds each row's field from its kind:

- 'bool': a check box (the label is its text), 'choice': a drop-down of ``choices``
  ((value, label) pairs), 'int' / 'float': a number field (``span``, ``step``, ``suffix``,
  ``special`` = the text of the lowest value), 'text': a text box (``special`` = its
  placeholder), 'colour': named colours and Custom (setting_fields.ColourChoice), 'list':
  a list of commands (command_list.CommandListField), 'widget': a field of its own made by
  ``widget(dialog, row)`` (setting_fields: one value, or a dict of ``keys``), 'action': a
  widget that is no setting (Clear…).
- ``choices``, ``span`` and ``label`` may be a function of the editor window (None: no
  editor window is open), read when the window opens. A 'widget' row's ``choices`` say how
  its values read: the search (dialog/palette.settings_index) lists the rows from here.
- ``sub`` indents the row under the one before it; ``enable_with`` names the check box it
  needs.
- ``apply``: what a change needs, one name or a tuple of them: 'action:<act>' (a View menu
  toggle of every editor window), 'window:<method>' (called on every editor window),
  'dialog:<method>' (the Settings window's, once), 'call:<module>:<function>' (once).
  Other modules register what a key needs with settings_pages.register_apply.
- ``tip``: every row has one (tests/test_settings_dialog_ux.py). Units: px, ms, s, min.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Any, List, Union

#: Settings > Canvas > Mouse (opt/touchpad_pans, off by default): Windows sends a
#: touchpad's two-finger scroll as steps smaller than one notch, and a smooth-scrolling mouse
#: or a Remote Desktop connection sends such steps too (ui/editor/viewnav.wheel_is_touchpad)
TOUCHPAD_TEXT = "Touchpad: two fingers pan, a pinch zooms"
TOUCHPAD_TIP = "A smooth-scrolling mouse and Remote Desktop pan too"


@dataclass(frozen=True)
class SettingRow:
    """One settings row (see the module)."""

    page: str
    section: str
    key: str
    label: Union[str, Any]
    kind: str = "bool"
    choices: Any = ()
    span: Any = (0, 100)
    suffix: str = ""
    special: str = ""
    tip: str = ""
    apply: Any = ""
    sub: bool = False
    step: Any = 1
    enable_with: str = ""
    extra: str = ""
    widget: Any = None
    keys: tuple = ()
    bare: bool = False
    #: the default of a key declared without one (its reader's own)
    default: Any = None

    def applies(self) -> tuple:
        """The names of :attr:`apply` as a tuple."""
        a = self.apply
        return tuple(x for x in ((a,) if isinstance(a, str) else tuple(a or ())) if x)

    def all_keys(self) -> tuple:
        """The settings the row shows: ``keys``, else its own key."""
        return tuple(self.keys) or (self.key,)


def resolve(value, window=None):
    """A row's ``choices`` / ``span`` / ``label``: called when it is a function."""
    return value(window) if callable(value) else value


def _lazy(module: str, name: str):
    """A value of ``ctgedit.ui.<module>``, read when the window opens (no import cycle)."""

    def get(_window=None):
        return getattr(importlib.import_module("ctgedit.ui." + module), name)

    return get


def _theme():
    from ..style import theme

    return theme


# -- choices and labels read when the window opens -------------------------------------------
def _accents(_window=None):
    return _theme().ACCENT_CHOICES


def _themes(_window=None):
    return _fields().ThemeTiles.CHOICES


def _access_modes(_window=None):
    from ..simulate.outside_access import MODES

    return tuple((value, label) for label, value in MODES)


def _surrounds(_window=None):
    from .settings import SURROUND_LABELS

    labels = list(SURROUND_LABELS)
    try:
        from ...render.scene import SURROUND_MODES

        if "desk" in SURROUND_MODES and "desk" not in dict(labels):
            labels.insert(0, ("desk", "Desk with a page shadow"))
    except ImportError:  # swallow-ok: the modes of the labels then
        pass
    return tuple(labels)


def _sim_users(_window=None):
    from ..simulate import options

    out = [("full", "Full access"), ("none", "Not logged in")]
    cur = str(options.get("user"))
    if cur.startswith("user:"):
        out.append((cur, cur[5:]))
    return tuple(out)


# -- the fields of the 'widget' rows ---------------------------------------------------------
def _fields():
    from . import setting_fields

    return setting_fields


def _theme_tiles(_dialog, _row):
    return _fields().ThemeTiles()


def _keymap(dialog, _row):
    from .keymap_page import KeymapPage

    page = KeymapPage(dialog.editor, dialog)
    page.setProperty("ctgNoState", True)  # (it reports its own changes: changed)
    return page


def _history_use(_dialog, _row):
    return _fields().HistoryUseRow()


def _fast_display(_dialog, _row):
    return _fields().FastDisplayField()


def _library_folders(_dialog, _row):
    return _fields().PathField("folders", "Extra Library Folder")


def _shared_install(_dialog, _row):
    from ...infra import install

    return _fields().PathField(
        "folder",
        "Shared Install",
        "This computer",
        env=install.SHARE_ENV,
        env_none="this computer's install",
    )


def _path_maps(_dialog, _row):
    from ...infra import install

    f = _fields()
    return f.PathField(
        "edit", "Path Mappings", edit=f.edit_path_maps, env=install.MAP_ENV, env_none="no rules"
    )


def _shared_styles(_dialog, _row):
    from ..panels.styles_gallery import FILE_FILTER

    return _fields().PathField("file", "Shared Styles File", filter=FILE_FILTER)


def _access_dll(_dialog, _row):
    return _fields().AccessField("dll")


def _access_sql(_dialog, _row):
    return _fields().AccessField("sql")


def _helper_tip() -> str:
    from .settings import HELPER_MB

    least, most = min(HELPER_MB.values()), max(HELPER_MB.values())
    return "Automatic: half the processors, at most 4. Each takes %d to %d MB, never more than is free" % (
        least,
        most,
    )


HELPER_TIP = _helper_tip()

#: the pages in their order, with the note under each title
PAGE_NOTES = {
    "Appearance": "These change at once and are never saved into a page.",
    "Simulate": "The Simulate window takes these at once.",
}

ROWS: List[SettingRow] = [
    # -------------------- Appearance
    SettingRow(
        "Appearance",
        "Window",
        "ui/style/theme",
        "Theme:",
        kind="widget",
        widget=_theme_tiles,
        choices=_themes,
        tip="Dark, Light or as Windows is. Pages keep their own colours",
        apply="dialog:apply_appearance",
    ),
    SettingRow(
        "Appearance",
        "Window",
        "ui/accent",
        "Accent colour:",
        kind="colour",
        choices=_accents,
        tip="Selections, focus rings and checked buttons",
        apply="dialog:apply_appearance",
    ),
    SettingRow(
        "Appearance",
        "Window",
        "ui/density",
        "Density:",
        kind="choice",
        choices=_lazy("style.theme", "DENSITIES"),
        tip="The space around menu items, list rows, tabs and buttons",
        apply="dialog:apply_appearance",
    ),
    SettingRow(
        "Appearance",
        "Window",
        "ui/text_size",
        "Text size:",
        kind="int",
        span=_lazy("style.theme", "TEXT_SIZE_RANGE"),
        step=5,
        suffix=" %",
        tip="Menus, panels, dialogs and the canvas's readouts",
        apply="dialog:apply_appearance",
    ),
    SettingRow(
        "Appearance",
        "Messages",
        "ui/message_time",
        "Messages stay:",
        kind="choice",
        choices=(("short", "Short"), ("normal", "Normal"), ("long", "Long")),
        tip="How long a message stays in the status bar",
    ),
    SettingRow(
        "Appearance",
        "Toolbars",
        "ui/hud_buttons",
        "Toolbar beside the selection:",
        kind="list",
        tip="View > Canvas > Show Selection Toolbar turns it off",
    ),
    # -------------------- General
    SettingRow(
        "General",
        "Starting ctgedit",
        "opt/startup",
        "When ctgedit starts:",
        kind="choice",
        choices=_lazy("panels.doc_tabs", "STARTUP"),
        tip="A page named on the command line always opens",
    ),
    SettingRow(
        "General",
        "Starting ctgedit",
        "opt/check_updates",
        "Look for a new version when ctgedit starts",
        tip="Once a day at most, on GitHub",
    ),
    SettingRow(
        "General",
        "Compile and run",
        "opt/compile_enquiry",
        "Ask whether to compile before Run",
        tip="When the project has changes that are not compiled",
        extra="Graphics Builder: Compile enquiry message",
    ),
    SettingRow(
        "General",
        "Background jobs",
        "opt/helper_processes",
        "Helper processes at once, for all jobs:",
        kind="int",
        span=_lazy("prefs.settings", "HELPER_PROCESSES_RANGE"),
        special="Automatic",
        tip=HELPER_TIP,
    ),
    # -------------------- Canvas
    SettingRow(
        "Canvas",
        "Page and grid",
        "view/grid",
        "Show the grid",
        tip="The grid over the page",
        apply="action:act_grid",
    ),
    SettingRow(
        "Canvas",
        "Page and grid",
        "view/snap",
        "Snap to the grid",
        tip="Moved and drawn objects land on the grid",
        apply="action:act_snap",
    ),
    SettingRow(
        "Canvas",
        "Page and grid",
        "view/surround",
        "Outside the page:",
        kind="choice",
        choices=_surrounds,
        tip="The colour around the page. Never saved or printed",
        apply="dialog:apply_surround",
    ),
    SettingRow(
        "Canvas",
        "Page and grid",
        "opt/open_zoom",
        "Open a page at:",
        kind="choice",
        choices=_lazy("prefs.settings", "OPEN_ZOOM"),
        tip="A tab you come back to keeps its zoom",
        apply="window:apply_canvas_options",
    ),
    SettingRow(
        "Canvas",
        "Guidelines",
        "view/guides_visible",
        "Show the guidelines",
        tip="The guidelines over the page",
        apply="action:act_show_guides",
    ),
    SettingRow(
        "Canvas",
        "Guidelines",
        "view/snap_guides",
        "Snap to the guidelines",
        tip="Moved and drawn objects land on a guideline near them",
        apply="action:act_snap_guides",
    ),
    SettingRow(
        "Canvas",
        "Guidelines",
        "view/smart_guides",
        "Show smart guides while dragging",
        tip="Objects snap to each other's edges and centres. Hold Alt to drag freely",
        apply="action:act_smart_guides",
    ),
    SettingRow(
        "Canvas",
        "Mouse",
        "opt/wheel_scrolls",
        "Mouse wheel:",
        kind="choice",
        choices=((False, "Zoom"), (True, "Scroll (Ctrl+wheel zooms)")),
        tip="When it scrolls, Shift+wheel scrolls sideways",
        apply="dialog:apply_canvas_nav",
    ),
    SettingRow(
        "Canvas",
        "Mouse",
        "opt/touchpad_pans",
        TOUCHPAD_TEXT,
        tip=TOUCHPAD_TIP,
        apply="dialog:apply_canvas_nav",
    ),
    SettingRow(
        "Canvas",
        "Mouse",
        "opt/page_double_click",
        "Double-click on the empty page:",
        kind="choice",
        choices=(("nothing", "Does nothing"), ("page_props", "Opens Page Properties")),
        tip="Where there is no object or guideline",
    ),
    SettingRow(
        "Canvas",
        "Mouse",
        "canvas/modifier_scheme",
        "Keys held while dragging:",
        kind="choice",
        choices=(("builder", "Graphics Builder"), ("design", "Design tools")),
        tip="Graphics Builder: Ctrl keeps the proportions, Shift goes from the centre. Design tools: Shift and Alt",
        apply="window:apply_select_options",
    ),
    SettingRow(
        "Canvas",
        "Mouse",
        "canvas/locked_pointer",
        "Show a padlock pointer over locked objects",
        tip="Ctrl+L unlocks the object under the pointer",
        apply="window:apply_select_options",
    ),
    SettingRow(
        "Canvas",
        "Navigation bar",
        "view/navbar_pos",
        "Show the navigation bar:",
        kind="choice",
        choices=_lazy("editor.navbar", "POSITIONS"),
        tip="Where the zoom and page bar sits over the canvas",
        apply="dialog:apply_canvas_nav",
    ),
    # -------------------- Keyboard
    SettingRow(
        "Keyboard",
        "Keys",
        "ui/prefs/keymap",
        "",
        kind="widget",
        widget=_keymap,
        extra="keyboard shortcuts keys keymap record keys Graphics Builder S = Symbol Design tools Simulate window Run Pause Step",
        tip="Pick a keymap, then change the keys of any command",
    ),
    SettingRow(
        "Keyboard",
        "Arrow keys",
        "view/nudge_step",
        "An arrow key moves the selection by:",
        kind="int",
        span=(1, 256),
        suffix=" px",
        tip="Ctrl and an arrow key moves it 10 times as far",
        apply="window:apply_canvas_options",
    ),
    # -------------------- Editing
    SettingRow(
        "Editing",
        "Tools",
        "opt/keep_tool",
        "Keep the tool after drawing or placing an object",
        tip="Also a symbol or genie you place. Esc goes back to Select",
        apply="window:apply_editing_options",
    ),
    SettingRow(
        "Editing",
        "Tools",
        "opt/show_legacy_tools",
        "Show the old V3 and V4 tools",
        tip="String, Bar Graph, Slider, Animated Symbol and others",
        extra="Graphics Builder: Show version 3.xx/4.xx tools",
        apply="window:_apply_surface_options",
    ),
    SettingRow(
        "Editing",
        "New objects",
        "opt/props_on_new",
        "New objects open their properties",
        tip="After you draw an object or paste a symbol",
        extra="Graphics Builder: Display properties on new",
    ),
    SettingRow(
        "Editing",
        "Objects",
        "opt/dblclick_edits_text",
        "Double-click a text to edit it in place",
        tip="Off: a double-click opens the text's properties",
    ),
    SettingRow(
        "Editing",
        "Objects",
        "objects/double_click",
        "Double-click a row of the Objects panel:",
        kind="choice",
        choices=(
            ("rename", "Renames it"),
            ("zoom", "Zooms to the object"),
            ("scroll", "Scrolls to it"),
            ("props", "Opens its properties"),
        ),
        tip="Opens its properties: a genie opens its parameters",
        apply="window:_objects_panel_settings",
    ),
    SettingRow(
        "Editing",
        "Objects",
        "opt/modify_an",
        "Allow changing an object's AN",
        tip="On Access > General. The object's touch and keyboard commands follow it",
        extra="Graphics Builder: Modify AN field",
    ),
    SettingRow(
        "Editing",
        "Objects",
        "opt/unlock_template",
        "Allow editing template objects on pages",
        tip="Lets you select and change the template's objects on a page",
    ),
    # -------------------- Pages
    SettingRow(
        "Pages",
        "Keeping pages up to date",
        "opt/auto_update",
        "Update a page when its libraries changed",
        tip="It takes the new versions of its template, symbols and genies. Undo puts them back",
    ),
    SettingRow(
        "Pages",
        "Keeping pages up to date",
        "opt/disk_reload",
        "When another program changes an open page:",
        kind="choice",
        choices=_lazy("prefs.settings", "DISK_RELOAD"),
        tip="A page with unsaved changes is always asked about",
    ),
    SettingRow(
        "Pages",
        "Recovery and history",
        "opt/autosave_minutes",
        "Save a recovery copy every:",
        kind="int",
        span=_lazy("prefs.settings", "AUTOSAVE_MINUTES_RANGE"),
        special="Off",
        suffix=" min",
        tip="While a page has unsaved changes. After a crash, ctgedit offers to restore them",
        default=2,
    ),
    SettingRow(
        "Pages",
        "Recovery and history",
        "opt/history_versions",
        "Keep earlier versions of each page:",
        kind="int",
        suffix=" saves",
        special="Off",
        tip="Each save keeps the page as it was before",
    ),
    SettingRow(
        "Pages",
        "Recovery and history",
        "opt/history_mb",
        "Earlier versions use at most:",
        kind="int",
        span=(10, 10000),
        suffix=" MB",
        tip="All pages together. Past it, the oldest versions go first",
    ),
    SettingRow(
        "Pages",
        "Recovery and history",
        "@history_use",
        "Earlier versions now use:",
        kind="action",
        widget=_history_use,
        tip="What the earlier versions of every page take on disk",
    ),
    SettingRow(
        "Pages",
        "Recovery and history",
        "opt/backup_keep",
        "Backups kept of each batch change:",
        kind="int",
        span=(3, 100),
        suffix=" backups",
        tip="For Update Pages, Replace All and the other batch changes",
        apply="window:apply_editing_options",
    ),
    SettingRow(
        "Pages",
        "Text",
        "opt/codepage",
        "Text code page (restart needed):",
        kind="choice",
        choices=_lazy("prefs.settings", "CODEPAGES"),
        tip="Change it only for projects made on Windows set to another language",
    ),
    # -------------------- Libraries
    SettingRow(
        "Libraries",
        "After saving",
        "citect/fast_display",
        "Write fast display files (.ctF)",
        kind="widget",
        widget=_fast_display,
        tip="Stored in citect.ini, not with the other settings",
        extra="Graphics Builder: Fast runtime display. citect.ini [Animator] FastDisplay",
    ),
    SettingRow(
        "Libraries",
        "After saving",
        "opt/element_save_pages",
        "Closed pages that use a saved symbol, genie or template:",
        kind="choice",
        choices=_lazy("prefs.settings", "ELEMENT_SAVE_PAGES"),
        tip="The library genies that use it too. Open pages are updated in their tabs",
        extra="Graphics Builder: Save template warning",
    ),
    SettingRow(
        "Libraries",
        "After saving",
        "opt/auto_close_builder",
        "Close the Graphics Builder after saving a library",
        tip="It keeps the old symbols and genies until it closes",
    ),
    SettingRow(
        "Libraries",
        "Folders and files",
        "opt/library_folders",
        "Extra library folders:",
        kind="widget",
        widget=_library_folders,
        tip="Searched after the page's projects. Separate folders with ;",
        apply="dialog:apply_libraries",
    ),
    SettingRow(
        "Libraries",
        "Folders and files",
        "styles/shared_file",
        "Shared styles file:",
        kind="widget",
        widget=_shared_styles,
        tip="A styles file your team shares. Its styles are read-only",
        apply="dialog:apply_shared_styles",
    ),
    SettingRow(
        "Libraries",
        "Folders and files",
        "opt/shared_install",
        "Shared install (restart needed):",
        kind="widget",
        widget=_shared_install,
        tip="Another computer's Plant SCADA data folder. Compile and the runtime are then off",
    ),
    SettingRow(
        "Libraries",
        "Folders and files",
        "opt/path_maps",
        "Path mappings (restart needed):",
        kind="widget",
        widget=_path_maps,
        tip="Read folders the install names as folders this computer reaches",
    ),
    # -------------------- Simulate
    SettingRow(
        "Simulate",
        "Starting a simulation",
        "sim/user",
        "User at start:",
        kind="choice",
        choices=_sim_users,
        tip="The toolbar's User box changes it while it runs",
        apply="dialog:apply_simulate",
    ),
    SettingRow(
        "Simulate",
        "Starting a simulation",
        "sim/autorun",
        "Run the clock when a page opens",
        tip="Off: wait for Run",
        apply="dialog:apply_simulate",
    ),
    SettingRow(
        "Simulate",
        "Starting a simulation",
        "sim/run_startup",
        "Run the project's startup code",
        tip="The startup page, _CitectBegin and StartupCode, then your page",
        apply="dialog:apply_simulate",
    ),
    SettingRow(
        "Simulate",
        "Starting a simulation",
        "sim/simulate_undefined",
        "Simulate undefined tags",
        tip="Setting a value for an unknown tag in the Tags panel creates it",
        apply="dialog:apply_simulate",
    ),
    SettingRow(
        "Simulate",
        "While it runs",
        "sim/new_tab_per_page",
        "Open each page in a new tab",
        tip="When page code shows another page. The old page keeps running",
        apply="dialog:apply_simulate",
    ),
    SettingRow(
        "Simulate",
        "While it runs",
        "sim/reload_changes",
        "Reload what changed in the editor or on disk",
        tip="Pages, libraries and Cicode. Tags, alarms and the clock keep their state",
        apply="dialog:apply_simulate",
    ),
    SettingRow(
        "Simulate",
        "DLLs and databases",
        "sim/dll_access",
        "DLLs:",
        kind="widget",
        widget=_access_dll,
        choices=_access_modes,
        keys=("sim/dll_access", "sim/dll_allowed", "sim/dll_timeout"),
        tip="Whether the page's Cicode may load DLLs",
        apply="dialog:apply_simulate",
    ),
    SettingRow(
        "Simulate",
        "DLLs and databases",
        "sim/sql_access",
        "SQL databases:",
        kind="widget",
        widget=_access_sql,
        choices=_access_modes,
        keys=("sim/sql_access", "sim/sql_allowed"),
        tip="Whether the page's Cicode may reach SQL databases",
        apply="dialog:apply_simulate",
    ),
]
