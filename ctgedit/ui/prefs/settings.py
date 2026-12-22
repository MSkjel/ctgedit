"""The settings store."""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from typing import Optional

from PySide6 import QtCore

ORG, APP = "ctgedit", "editor"


#: one QSettings per thread (a QSettings object is not shared between threads; one per
#: call would make hundreds on a page open)
_LOCAL = threading.local()


def app_settings() -> QtCore.QSettings:
    ini = os.environ.get("CTG_SETTINGS_INI") or ""
    try:
        held = _LOCAL.settings
        if held[0] == ini:
            return held[1]
    except AttributeError:
        pass
    s = QtCore.QSettings(ini, QtCore.QSettings.Format.IniFormat) if ini else QtCore.QSettings(ORG, APP)
    _LOCAL.settings = (ini, s)
    return s


#: every on / off option (``opt/<key>``) and its default. The Graphics Builder's own options
#: keep the defaults CtDraw registers for them ([CtDraw.RSC] in citect.ini), but DspAttNew (off
#: here: the Properties panel shows a new object already): ModifyAN 0, CompileEnquiry 0,
#: OldTools 0, XPButtonsDefault 1.
OPTION_DEFAULTS = {
    # the Graphics Builder's Tools > Options
    "props_on_new": False,
    "modify_an": False,
    "compile_enquiry": False,
    "show_legacy_tools": False,
    "xp_buttons": True,
    # ctgedit's own
    # a double-click on a text edits its words on the page (off: it opens the properties, as the
    # Graphics Builder does)
    "dblclick_edits_text": True,
    # the objects of the page's template can be selected and edited
    "unlock_template": False,
    # an open page takes the new versions of its template, symbols and genies: when it opens and
    # when one is saved in another tab, in the Graphics Builder or by another program
    "auto_update": True,
    # after a library is saved, the Graphics Builder is closed (ui/builder_close): it reads the
    # library again when it next opens; with a page open there it asks first
    "auto_close_builder": False,
    # the mouse wheel scrolls the page (Ctrl + the wheel zooms); off: the wheel zooms
    "wheel_scrolls": False,
    # a touchpad's two fingers and other scroll steps smaller than one notch pan, a pinch zooms
    # (off: they do what the wheel does; a smooth-scrolling mouse and a Remote Desktop
    # connection send such steps too, and nothing tells them from a touchpad's: viewnav)
    "touchpad_pans": False,
    # a drawing tool, or a symbol or genie being placed, stays chosen after each object (Esc or
    # Select goes back); off: back to Select after each
    "keep_tool": True,
    # the installed ctgedit looks for a newer version on GitHub when it starts, at most once a
    # day (ui/dialog/updates)
    "check_updates": True,
}


#: every other settings key ctgedit reads or writes by its name, with the default it is read
#: with (None: computed where it is read). Keys built at run time ('geometry/<class>',
#: 'columns/<window class>/<table>' = the column widths the user set in that table, one
#: per logical column then 'v<the view's width>', 'w0,w1,...,v432' (ui/tables.py),
#: 'guides/<page>', 'views/<page>', 'underlay/<page>' = the page's
#: underlay, JSON (ui/editor/underlay.py), 'updatepages/ticks/<root project, lower case>' = the
#: projects Update Pages left unticked for that root, JSON (ui/dialog/dialogs.UpdatePagesDialog),
#: 'pagebrowser/<purpose>/...',
#: 'view/last/<path>' = the zoom and place a page was left at, JSON, at most 200,
#: 'keys/<command id>' = the user's own keys of a command, a list of key strings, '' = no
#: key: ui/prefs/keymap) and the Simulate
#: window's options (ui/simulate/options.OPTIONS) are not listed. tests/test_settings_keys.py
#: fails on a key read or written by a name that is not here (or in OPTION_DEFAULTS as
#: 'opt/<name>'), or read with another default.
SETTINGS_KEYS = {
    # Arrange > Space Equally… and Arrange in Grid…: their last values
    "arrange/grid_by_rows": True,
    "arrange/grid_columns": 2,
    "arrange/grid_hgap": 10,
    "arrange/grid_vgap": 10,
    "arrange/space_axis": "h",
    "arrange/space_gap": 10,
    # Space Equally: a gap of so many pixels (else the room shared between the outer two)
    "arrange/space_fixed": False,
    "colour/adjust/hue_from": 0,
    "colour/adjust/hue_range": 0,
    "colour/adjust/hue_to": 0,
    "colour/adjust/light_selected": None,
    "colour/adjust/lightness": None,
    "colour/adjust/sat_selected": None,
    "colour/adjust/saturation": None,
    "colour/swap/any": False,
    "colour/swap/from": None,
    "colour/swap/range": False,
    "colour/swap/to": None,
    "goto/columns": None,
    # Find and Replace: its Options (Include, Search in, Match, Direction) shown
    "find/options_shown": False,
    # Rename Objects / Rename Pages: the last naming choices (JSON, NamingPanel)
    "rename/objects": None,
    "rename/pages": None,
    # File > Import: the recent and favourite pictures, the picture options' last choices
    "import/favourites": [],
    "import/recent": [],
    "import/size_mode": "own",
    "import/store_at_size": True,
    "import/threshold": 128,
    "import/tolerance": 0,
    "library/copy_preview": True,
    "library/paste_linked": True,
    "newpage/linked": True,
    "opt/autosave_minutes": None,
    "opt/codepage": "auto",
    "opt/library_folders": "",
    # read at a start (infra/install.SHARE_ENV)
    "opt/shared_install": "",
    # 'from>to|from>to', read at a start (infra/install.MAP_ENV)
    "opt/path_maps": "",
    # 'last' / 'fit' / '100' (OPEN_ZOOM)
    "opt/open_zoom": "last",
    # what opens when ctgedit starts (doc_tabs.STARTUP)
    "opt/startup": "session",
    # the earlier versions each save keeps of a page (0 = none) and all of them together at
    # most (MB): infra/history.py, File > Page History
    "opt/history_versions": 10,
    "opt/history_mb": 200,
    # the helper processes that run at once, for every job together (0 = Automatic:
    # helper_processes; ui/jobs/helper_budget)
    "opt/helper_processes": 0,
    # Project > Update Pages: the root project it last ran on (its name; its folder when it is
    # no listed project: picked with Browse, or a loose page's)
    "updatepages/root": "",
    "updatepages/root_dir": "",
    # the box 'Save the library genies and templates in the chain first' (genieusage.
    # chain_plan): on by default, as the Graphics Builder's Update Pages saves an outer
    # template before the pages that use it
    "updatepages/chain": True,
    # its sub box 'Also compose their nested genies again where they differ from their
    # libraries' (genieusage.chain_plan compose_all): slow, so off by default
    "updatepages/chain_compose_all": False,
    # after a genie, symbol or template is saved, the closed pages and the library genies that
    # use it (element_save_pages: ask / always / never)
    "opt/element_save_pages": "ask",
    # a page or library another program changed (disk_reload: ask / always / never)
    "opt/disk_reload": "ask",
    # the Properties panel: labels beside / above the fields ('auto': above under 300 px),
    # the folded sections (by title), the Graphics Builder's own notes ('!*' keys) under All
    # properties, the aspect lock of W / H
    "props/label_layout": "auto",
    "props/collapsed": ["All properties"],
    "props/show_private_keys": False,
    "props/lock_aspect": False,
    "pagedefaults/background": None,
    "pagedefaults/resolution": None,
    "pagedefaults/style": None,
    "pagedefaults/title_bar": None,
    "dir/export": "",  # the folder of the last Export Page
    "export/png_scale": 100,  # Export Page's PNG scale (percent)
    # the named styles (Edit > Styles): JSON [{name, appearance}]
    "styles/list": "[]",  # the named styles (Edit > Styles): JSON [{name, appearance}]
    "sel/filter": 0,
    "sel/marquee": 0,
    "session/last_file": "",
    "session/open_files": [],
    # the session's tabs as JSON rows {path, element, transform, scroll, pinned}, and the
    # index of the current one (session/open_files says which files were open)
    "session/tabs": "",
    "session/current": -1,
    "session/pinned": [],
    # the template File > New used last for a page ('style|element|resolution|title bar')
    "pagebrowser/new/template": "",
    "sim/docked": "false",
    "simulate/dock_area": None,
    "simulate/dock_floating": "false",
    "simulate/dock_size": 0,
    "simulate/docked_state": None,
    "simulate/float_rect": "",
    "simulate/geometry": None,
    "simulate/log_details_height": 0,
    "simulate/not_simulated_details_height": 0,
    "simulate/state": None,
    # the point of a box the X / Y fields show (the Properties panel's reference point)
    "ui/geometry_reference": "top_left",
    "ui/palette_mru": [],
    # the command palette's tool box (S on the page): its commands as ids (unset: the
    # drawing tools; ui/dialog/palette.pins)
    "ui/palette_pins": None,
    # the manual: its text size (steps of 10 %) and the width of its contents pane
    "help/zoom": 0,
    "help/splitter": None,
    # the look (ui/style/theme.APPEARANCE_DEFAULTS: read there by name)
    "ui/accent": "blue",
    "ui/density": "comfortable",
    "ui/search_regex": [],
    # Check Page and Check Project: the kinds of finding and the levels their filter hides
    # (features/check_kinds: codes and 'level:<level>'; ui/panels/check_filter)
    "checks/off": [],
    # the navigation bar's buttons ([] = all)
    "ui/navbar_buttons": [],
    # View > Show Tools: right-click > Show Labels (one column of icon and name)
    "ui/toolbox_labels": False,
    "view/aliased_text": False,
    "view/crosshair": False,
    "view/navbar_pos": "bottom_centre",
    "view/rulers": True,
    "view/navigator": True,
    "view/navigator_collapsed": False,
    "view/grid": True,
    # Grid Setup: a major grid line every N grid steps (0 = none), the grid style ('lines' /
    # 'dots'), the pixel grid at 800 % and more (View > Grid)
    "view/grid_major": 8,
    "view/grid_style": "lines",
    "view/pixel_grid": True,
    "view/grid_origin_x": 0,
    "view/grid_origin_y": 0,
    "view/grid_size": 8,
    "view/grid_y": 0,
    "view/guides_visible": True,
    "view/label_mode": "literal",
    "view/nudge_step": 1,
    "view/pane_labels": True,
    "view/selection_hud": True,
    "view/slow_keys": False,
    "view/slow_mouse": False,
    "view/smart_guides": True,
    "view/snap": True,
    "view/snap_guides": True,
    "view/status_bar": True,
    "view/surround": None,
    "view/toolbox": False,
    "view/toolbox_geometry": None,
    "view/zoom_window_factor": 4,
    "win/geometry": None,
    "win/state": None,
    # View > Layout > More Room for Drawing (ui/window/drawing_room): on, the layout from
    # before it
    "win/drawing_room": False,
    "win/drawing_room_state": None,
    # Settings > Keyboard: the keymap preset ('ctgedit' | 'builder' | 'design')
    "ui/prefs/keymap": "ctgedit",
    # the first run's status hint naming Ctrl+K and Ctrl+/ was shown
    "ui/keys_hint_shown": False,
    # the last check for a newer ctgedit (seconds since 1970) and the version the user said to
    # skip (ui/dialog/updates)
    "updates/last_check": 0.0,
    "updates/skip_version": "",
    "ui/message_time": "normal",  # short / normal / long
    # the status bar's fields ('+name' / '-name': ui/panels/status_items)
    "ui/statusbar_items": [],
    # the Objects panel (ui/panels/objects_dock.py): its columns and filters
    "objects/columns": ["object"],
    "objects/filter": [],
    # the modifier keys of drawing, resizing and moving ('builder' / 'design')
    "canvas/modifier_scheme": "builder",
    # pointing at a locked object shows a padlock beside the pointer
    "canvas/locked_pointer": False,
    # Replace Genie > Line up by: the top-left corner (else the hot spot)
    "edit/replace_genie_topleft": False,
    # Insert ActiveX Control: the control inserted last (its CLSID), selected next time
    "edit/last_activex": "",
    # a run's result window (Update Pages, Pack Libraries ...): its details shown last time
    "edit/run_details": False,
    # the look of new objects (ui/editor/draw_styles): a style per tool (JSON {tool: {field:
    # value}}, '{}' = the factory look), the last used look per kind, which of the two new
    # objects take ('tool' | 'last'), the fill / line / text colours (packed
    # 0x00RRGGBB; 'auto' contrasts with the page until a colour is picked: 'fixed'), new
    # shapes hollow
    "draw/style": "{}",
    "draw/last_style": "{}",
    "opt/new_object_style": "tool",
    "draw/fill_colour": 0xC0C0C0,
    "draw/line_colour": 0x202020,
    "draw/text_colour": 0x202020,
    "draw/colour_mode": "auto",
    "draw/no_fill": False,
    # the Properties panel: several objects' X / Y / W / H apply to the selection box or to
    # each object
    "props/multi_apply": "selection",
    # a JSON file of styles shared by a team (Edit > Styles lists them read-only)
    "styles/shared_file": "",
    # the folder of the last picture underlaid (ui/editor/underlay.py)
    "dir/underlay": "",
    # a double-click where no object is ('nothing' / 'page_props')
    "opt/page_double_click": "nothing",
    # what Align lines the objects up with ('selection' / 'last' / 'page')
    "opt/align_to": "selection",
    # the backups kept of each file batch changes write (infra/backups)
    "opt/backup_keep": 10,
    # ui/prefs/toolbar_commands.py: the commands (ids) of the right-click menu's quick row
    # ([] = none) and of the selection toolbar
    "ui/menu_quick_row": ["align.left", "align.hcentre", "align.right", "act_group", "act_front", "act_back"],
    "ui/hud_buttons": ["act_obj_props", "act_group", "act_front", "act_back", "act_del"],
    # a double-click on a row of the Objects panel ('rename' / 'zoom' / 'scroll' / 'props')
    "objects/double_click": "rename",
    # the template picker's card width (None: thumbs.CARD_SIZE)
    "pagebrowser/template/card_size": None,
    # the selection toolbar's settle pause (ms)
}

#: Settings > Export… / Import…: the group of each key, by its longest matching prefix
#: (tests/test_settings_keys.py: every declared key has one). GROUP_NAMES is their order.
GROUP_NAMES = (
    "Options",
    "Keyboard shortcuts",
    "Toolbars and menus",
    "Window layout and workspaces",
    "Styles",
    "Favourite colours",
    "Recent pages and folders",
    "Guidelines and grid",
)
KEY_GROUPS = (
    ("opt/", "Options"),
    ("view/", "Options"),
    ("ui/", "Options"),
    ("arrange/", "Options"),
    ("colour/", "Options"),
    ("draw/", "Options"),
    ("export/", "Options"),
    ("library/", "Options"),
    ("newpage/", "Options"),
    ("pagedefaults/", "Options"),
    ("sel/", "Options"),
    ("sim/", "Options"),
    ("goto/", "Options"),
    ("find/", "Options"),
    ("rename/", "Options"),
    ("import/", "Options"),
    ("objects/", "Options"),
    ("scope/", "Options"),
    ("remember/", "Options"),
    ("tags/", "Options"),
    ("browser/", "Options"),
    ("checks/", "Options"),
    ("pagebrowser/", "Options"),
    ("help/", "Options"),
    ("props/", "Options"),
    ("canvas/", "Options"),
    ("edit/", "Options"),
    ("updates/", "Options"),
    ("keys/", "Keyboard shortcuts"),
    ("ui/prefs/keymap", "Keyboard shortcuts"),
    ("ui/palette_", "Toolbars and menus"),
    ("win/", "Window layout and workspaces"),
    ("geometry/", "Window layout and workspaces"),
    ("columns/", "Window layout and workspaces"),
    ("simulate/", "Window layout and workspaces"),
    ("sim/docked", "Window layout and workspaces"),
    ("view/toolbox", "Window layout and workspaces"),
    ("ui/statusbar_items", "Window layout and workspaces"),
    ("help/splitter", "Window layout and workspaces"),
    ("ui/autohide/", "Window layout and workspaces"),
    ("workspaces/", "Window layout and workspaces"),
    ("ui/workspace", "Window layout and workspaces"),
    ("styles/", "Styles"),
    ("colour/favourites", "Favourite colours"),
    ("mru", "Recent pages and folders"),
    ("dir/", "Recent pages and folders"),
    ("import/recent", "Recent pages and folders"),
    ("import/favourites", "Recent pages and folders"),
    ("session/", "Recent pages and folders"),
    ("guides/", "Guidelines and grid"),
    ("view/grid", "Guidelines and grid"),
    ("view/snap", "Guidelines and grid"),
    ("view/guides_visible", "Guidelines and grid"),
    ("view/smart_guide", "Guidelines and grid"),
    ("views/", "Guidelines and grid"),
    ("view/last/", "Guidelines and grid"),
    ("underlay/", "Guidelines and grid"),
    # the command lists
    ("ui/menu_quick_row", "Toolbars and menus"),
    ("ui/hud_buttons", "Toolbars and menus"),
    ("objprops/", "Options"),
    # Project > Update Pages: the root project and the ticks per root
    ("updatepages/", "Options"),
)


def key_group(key: str, fallback: Optional[str] = "Options") -> Optional[str]:
    """The Export / Import group of the settings key ``key`` (its longest prefix in
    :data:`KEY_GROUPS`); ``fallback`` when none matches."""
    best, group = -1, fallback
    for prefix, g in KEY_GROUPS:
        if key.startswith(prefix) and len(prefix) > best:
            best, group = len(prefix), g
    return group


def option(key: str, default: Optional[bool] = None) -> bool:
    """The on / off option ``opt/<key>`` (its :data:`OPTION_DEFAULTS` default
    when it was never set)."""
    if default is None:
        default = OPTION_DEFAULTS.get(key, False)
    try:
        return stored_bool(app_settings().value("opt/" + key, default), default)
    except Exception:  # noqa: BLE001  # swallow-ok: a garbled value reads as the default
        return bool(default)


def stored_bool(value, default: bool) -> bool:
    """A stored on / off value: a boolean, or true / false / 1 / 0 in any case; ``default``
    for anything else (a garbled value reads as the default, not as on)."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        v = value.strip().lower()
        if v in ("true", "1"):
            return True
        if v in ("false", "0"):
            return False
    return bool(default)


def set_option(key: str, on: bool) -> None:
    app_settings().setValue("opt/" + key, bool(on))


def choice(key: str, choices, default: str) -> str:
    """A stored choice of ``choices`` ((value, label) pairs); ``default`` when it is unset
    or not one of them."""
    try:
        v = str(app_settings().value(key, default, type=str) or default)
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as its default
        return default
    return v if v in dict(choices) else default


#: the zoom a page opens at ('last': the zoom and place it was left at,
#: view/last/<path>; a page never opened, or of another size now, is fitted)
OPEN_ZOOM = (("last", "Where I left it"), ("fit", "Fit the page in the window"), ("100", "100 %"))
OPEN_ZOOM_DEFAULT = "last"

#: the helper processes at once (0 = Automatic) and the memory one helper of each job takes in
#: MB (ui/jobs/helper_budget; the tool tip says it too; Check Project's with its simulator)
HELPER_PROCESSES_RANGE = (0, 16)
HELPER_MB = {"find": 400, "update": 400, "check": 600}


def helper_processes() -> int:
    """The Helper processes setting as stored (0 = Automatic; a garbled value reads as 0;
    clamped to HELPER_PROCESSES_RANGE)."""
    lo, hi = HELPER_PROCESSES_RANGE
    try:
        # (as text: Qt reads a garbled number as 0, not as an error)
        v = int(str(app_settings().value("opt/helper_processes", 0)).strip())
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as automatic
        v = 0
    return max(lo, min(hi, v))


def helper_limit() -> int:
    """The most helper processes that run at once: the setting, else (Automatic) half the
    processors, at most 4 (free memory may hold fewer: ui/jobs/helper_budget)."""
    return helper_processes() or max(1, min(4, (os.cpu_count() or 2) // 2))


#: the pages a helper of a page job gets at least: a run over fewer starts fewer
PAGES_PER_HELPER = 8


def page_job_parts(pages: int) -> int:
    """How many helpers a job over ``pages`` pages wants: one for each PAGES_PER_HELPER,
    at most helper_limit() (the budget may give it fewer: ui/jobs/helper_budget.parts_for)."""
    return max(1, min(helper_limit(), int(pages) // PAGES_PER_HELPER))


# -- editing ------------------------------------------------------------------------------
#: what Align lines the objects up with
ALIGN_TO = ("selection", "last", "page")
#: Settings > Pages: the backups of batch changes kept
BACKUP_KEEP_RANGE = (3, 100)
#: the recovery copies' minutes (0 = off)
AUTOSAVE_MINUTES_RANGE = (0, 1440)
#: the whole numbers above and their spans (the Settings window shows a stored number outside
#: its span as the default, as whole() reads it)
WHOLE_SPANS = {
    "opt/backup_keep": BACKUP_KEEP_RANGE,
}


def whole(key: str, span) -> int:
    """The whole number ``key`` holds within ``span`` (lo, hi); its declared default when it
    is unset, garbled or outside the span (a stored -5 is not the lowest value's 'No limit'
    or 'Never')."""
    default = SETTINGS_KEYS[key]
    try:
        # (as text: Qt reads a garbled number as 0, not as an error)
        v = int(str(app_settings().value(key, default)).strip())
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as its default
        return default
    return v if span[0] <= v <= span[1] else default


def one_of(key: str, values) -> str:
    """The stored choice ``key`` when it is one of ``values``, else its declared default."""
    default = SETTINGS_KEYS[key]
    try:
        v = app_settings().value(key, default)
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as its default
        return default
    for allowed in values:
        if str(v) == str(allowed):
            return allowed
    return default


def apply_backup_limit() -> None:
    """Settings: how many backups of batch changes infra/backups keeps. The next prune uses
    it."""
    from ...infra import backups

    backups.KEEP = whole("opt/backup_keep", BACKUP_KEEP_RANGE)


#: Settings > Pages: the code pages page text can be decoded with ('auto' = the
#: Windows ANSI code page; format/textcodec)
CODEPAGES = (
    ("auto", "As Windows (its ANSI code page)"),
    ("1252", "1252 Western European"),
    ("1250", "1250 Central European"),
    ("1251", "1251 Cyrillic"),
    ("1253", "1253 Greek"),
    ("1254", "1254 Turkish"),
    ("1257", "1257 Baltic"),
    ("932", "932 Japanese"),
    ("936", "936 Chinese (Simplified)"),
    ("949", "949 Korean"),
    ("950", "950 Chinese (Traditional)"),
)

#: the CTG_LIB_PATH the process started with (a deployment's own folders come first)
_LIB_PATH_AT_START = os.environ.get("CTG_LIB_PATH", "")


def library_folders() -> list:
    """Settings > Libraries: the extra folders the library search looks in after
    the page's project (opt/library_folders, separated by ';')."""
    raw = str(app_settings().value("opt/library_folders", "", type=str) or "")
    return [p.strip() for p in raw.split(";") if p.strip()]


def apply_library_folders() -> bool:
    """CTG_LIB_PATH = the folders it started with + :func:`library_folders` (the resolver
    reads it at each search). True when it changed (the caller forgets the libraries)."""
    parts = [p for p in _LIB_PATH_AT_START.split(os.pathsep) if p]
    for p in library_folders():
        if p not in parts:
            parts.append(p)
    new = os.pathsep.join(parts)
    if new == os.environ.get("CTG_LIB_PATH", ""):
        return False
    if new:
        os.environ["CTG_LIB_PATH"] = new
    else:
        os.environ.pop("CTG_LIB_PATH", None)
    return True


def shared_install() -> str:
    """Settings > Libraries > Shared install: the folder holding Config and User of
    another computer's install ('' = this computer's own)."""
    try:
        return str(app_settings().value("opt/shared_install", "", type=str) or "").strip()
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as none
        return ""


def path_maps_text() -> str:
    """Settings > Libraries > Path mappings: 'from>to|from>to' ('' = none)."""
    try:
        return str(app_settings().value("opt/path_maps", "", type=str) or "").strip()
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as none
        return ""


#: CTG_SCADA_SHARE / CTG_PATH_MAP as the launch environment set them, before the settings were
#: applied (None until apply_shared_install_at_start runs)
_LAUNCH_INSTALL_ENV: Optional[dict] = None


def install_env_override(var: str) -> Optional[str]:
    """The value the launch environment gives ``var`` (CTG_SCADA_SHARE or CTG_PATH_MAP): it
    wins over the setting at a start. None when the setting is used."""
    if _LAUNCH_INSTALL_ENV is None:
        return os.environ.get(var)
    return _LAUNCH_INSTALL_ENV.get(var)


def apply_shared_install_at_start() -> None:
    """Before anything looks for the install (app.main): opt/shared_install as
    CTG_SCADA_SHARE and opt/path_maps as CTG_PATH_MAP, each unless the environment names one
    already (a deployment's choice wins). Takes effect at a start (helper processes inherit
    them)."""
    global _LAUNCH_INSTALL_ENV
    from ...infra import install

    _LAUNCH_INSTALL_ENV = {
        k: os.environ[k] for k in (install.SHARE_ENV, install.MAP_ENV) if os.environ.get(k) is not None
    }
    if os.environ.get(install.SHARE_ENV) is None:
        v = shared_install()
        if v:
            os.environ[install.SHARE_ENV] = v
    if os.environ.get(install.MAP_ENV) is None:
        v = path_maps_text()
        if v:
            os.environ[install.MAP_ENV] = v


def apply_codepage_at_start() -> None:
    """Before anything decodes page text (app.main): opt/codepage as CTG_CODEPAGE, unless the
    environment names one already (a deployment's choice wins). Takes effect at a start."""
    if os.environ.get("CTG_CODEPAGE"):
        return
    v = choice("opt/codepage", CODEPAGES, "auto")
    if v != "auto":
        os.environ["CTG_CODEPAGE"] = v


#: after a save of a genie, symbol or template: what uses it in the libraries and the CLOSED
#: pages (setting opt/element_save_pages; open pages are always updated in their tabs)
ELEMENT_SAVE_PAGES = (
    ("ask", "Ask me"),
    ("always", "Update them in the background"),
    ("never", "Leave them (they update when opened)"),
)


#: what happens after a save, or a change on disk: ask / always / never
SAVE_MODES = ("ask", "always", "never")


def _mode(key: str) -> str:
    return one_of(key, SAVE_MODES)


def _set_mode(key: str, mode: str) -> None:
    if mode in SAVE_MODES:
        app_settings().setValue(key, mode)


def element_save_pages() -> str:
    """'ask', 'always' or 'never' (:data:`ELEMENT_SAVE_PAGES`)."""
    return _mode("opt/element_save_pages")


def set_element_save_pages(mode: str) -> None:
    _set_mode("opt/element_save_pages", mode)


#: a page or library open here that another program changed (the Graphics Builder saved it):
#: setting opt/disk_reload. One with unsaved changes here is always asked about.
DISK_RELOAD = (
    ("ask", "Ask me"),
    ("always", "Reload it (ask if it has unsaved changes)"),
    ("never", "Do nothing"),
)


def disk_reload() -> str:
    """'ask' | 'always' | 'never' (opt/disk_reload)."""
    return _mode("opt/disk_reload")


#: view settings that are not on / off options, and their defaults
VIEW_DEFAULTS = {
    # View > Outside the Page: what the canvas paints around the page
    "view/surround": "desk",
    # View > Rulers (Ctrl+R) and View > Navigator (Ctrl+Shift+N)
    "view/rulers": True,
    "view/navigator": True,
}

#: View > Outside the Page (render.scene.SURROUND_MODES) with its labels, in
#: menu order: the page as a card on the desk colour (the default), the page
#: colour shaded toward the window's workspace colour, the page colour
#: everywhere (the Graphics Builder's own canvas: its page brush fills the whole
#: window), the workspace colour
SURROUND_LABELS = (
    ("desk", "Desk with the page on it"),
    ("shaded", "Shaded page colour"),
    ("page", "Page colour (as the Graphics Builder)"),
    ("workspace", "Workspace colour"),
)

#: Grid Setup: the grid styles (render.scene)
GRID_STYLES = (("lines", "Lines"), ("dots", "Dots"))
#: 'Major line every:' (grid steps; 0 = no major lines, 1 = every line a major one)
GRID_MAJOR_RANGE = (0, 100)


def canvas_look() -> dict:
    """The grid's look from the settings (render.scene.PageScene.set_look): grid_major,
    grid_style, pixel_grid."""
    st = app_settings()
    lo, hi = GRID_MAJOR_RANGE
    try:
        # (as text: Qt reads a garbled number as 0, not as an error)
        major = int(str(st.value("view/grid_major", 8)).strip())
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as its default
        major = 8
    return {
        "grid_major": max(lo, min(hi, major)),
        "grid_style": choice("view/grid_style", GRID_STYLES, "lines"),
        "pixel_grid": bool(st.value("view/pixel_grid", True, type=bool)),
    }


def surround_mode() -> str:
    """The stored View > Outside the Page choice ('shaded' when unset or
    unknown)."""
    default = VIEW_DEFAULTS["view/surround"]
    try:
        mode = str(app_settings().value("view/surround", default, type=str) or default)
    except Exception:  # noqa: BLE001  # swallow-ok: a garbled value reads as the default
        return default
    return mode if mode in dict(SURROUND_LABELS) else default


@dataclass(frozen=True)
class CtDrawOption:
    """One option of the Graphics Builder's Tools > Options dialog."""

    label: str  # its name in the Graphics Builder
    ini_key: str  # where CtDraw keeps it (citect.ini section / key)
    default: object  # CtDraw's default
    setting: str  # where ctgedit keeps it: 'opt/<key>', a citect.ini value, '' = n/a
    note: str  # what it does in ctgedit, or why it is not needed


#: CtDraw's Options dialog in its own order (label -> key;
#: the keys live in [CtDraw.RSC] and are written only when they differ from
#: the default, -- except FastDisplay, [Animator] in citect.ini,
#: read by the runtime too). Every option maps to a ctgedit setting except
#: ActiveX Automatic Page Saving (see its note).
CTDRAW_OPTIONS = (
    CtDrawOption(
        "Display properties on new",
        "[CtDraw.RSC] DspAttNew",
        1,
        "opt/props_on_new",
        "Open an object's properties after you draw it or paste a symbol. A genie with "
        "parameters asks for them before it is placed.",
    ),
    CtDrawOption(
        "Display properties on copy",
        "[CtDraw.RSC] DspAttCopy",
        0,
        "",
        "Not needed: the Properties panel shows what you pasted or duplicated.",
    ),
    CtDrawOption(
        "Save template warning",
        "[CtDraw.RSC] DspTmpWarn",
        1,
        "opt/element_save_pages",
        "After you save a template, symbol or genie, ask whether to update the closed pages that use it.",
    ),
    CtDrawOption(
        "Modify AN field",
        "[CtDraw.RSC] ModifyAN",
        0,
        "opt/modify_an",
        "Let the AN on Access > General be changed. The object's touch and keyboard "
        "commands take the new AN with it.",
    ),
    CtDrawOption(
        "Disable genie forms",
        "[CtDraw.RSC] DisableMacroForms",
        0,
        "",
        "Not needed: a genie always asks for its parameters in its form.",
    ),
    CtDrawOption(
        "Display group button",
        "[CtDraw.RSC] DspGroupButton",
        0,
        "",
        "Not needed: the Objects panel lists the genie's members.",
    ),
    CtDrawOption(
        "Compile enquiry message",
        "[CtDraw.RSC] CompileEnquiry",
        0,
        "opt/compile_enquiry",
        "Run asks whether to compile the project first when it has changes that are not compiled.",
    ),
    CtDrawOption(
        "Fast runtime display",
        "[Animator] FastDisplay",
        1,
        "citect.ini [Animator] FastDisplay",
        "A Plant SCADA setting shared with the runtime and the Graphics Builder. On: "
        "saves keep the runtime's fast-display files (.ctF) up to date. Off: saves "
        "remove them and the runtime draws each page from its .ctg.",
    ),
    CtDrawOption(
        "List system pages",
        "[CtDraw.RSC] ListSystemPages",
        0,
        "",
        "Not needed: type a system page's name in the Previous and Next page fields.",
    ),
    CtDrawOption(
        "Show version 3.xx/4.xx tools",
        "[CtDraw.RSC] OldTools",
        0,
        "opt/show_legacy_tools",
        "Show the old creation tools (String, Bar Graph, Slider, Animated Symbol and "
        "others) in the Objects menu.",
    ),
    CtDrawOption(
        "XP style buttons by default",
        "[CtDraw.RSC] XPButtonsDefault",
        1,
        "",
        "Not needed: the Button tool's options in the Properties panel have it.",
    ),
    CtDrawOption(
        "Transparent paste",
        "[CtDraw.RSC] TransparentPaste",
        0xFF000000,
        "",
        "Not needed: Tools > Colours > Transparent Paste Colour sets it.",
    ),
    CtDrawOption(
        # the Graphics Builder saves the page before it inserts an ActiveX
        # control, because running a faulty control can crash it; ctgedit copies
        # a control's saved state and never runs it
        "ActiveX automatic page saving",
        "[CtDraw.RSC] AutoPageRecovery",
        0,
        "",
        "Not needed: ctgedit never runs an ActiveX control when you insert it.",
    ),
)

#: the group an exported settings file carries (and an import requires)
EXPORT_GROUP = "ctgedit_export"
EXPORT_FORMAT = 1


#: settings that belong to this computer's running session (the open tabs),
#: never exported and kept as they are by an import: another computer's tab
#: list would be reopened as 'another editor's' pages
LOCAL_PREFIXES = ("session/",)


class SettingsFileError(ValueError):
    """A settings file that cannot be exported to / imported from."""
