"""Simulate options: setting keys and defaults."""

from __future__ import annotations

from typing import Any, Dict, Tuple

#: name -> (setting key, default)
OPTIONS: Dict[str, Tuple[str, Any]] = {
    # a page change in a window (PageDisplay, PageGoto, a menu ...) opens the new page in a
    # tab of its own; the tab of the page it left keeps its last picture
    "new_tab_per_page": ("sim/new_tab_per_page", False),
    # the clock runs as soon as a page opens in the Simulate window
    "autorun": ("sim/autorun", True),
    # who is logged in when a simulation starts: 'full', 'none' or 'user:<name>'
    "user": ("sim/user", "full"),
    "simulate_undefined": ("sim/simulate_undefined", False),
    # a simulation ctgedit starts runs what the runtime runs at a client's start: the startup
    # page in window 0, Include's _CitectBegin and the project's StartupCode, then the page
    "run_startup": ("sim/run_startup", True),
    # the page, a library or a .ci file changed in the editor or on disk: the simulator
    # compiles the changed Cicode again and opens the page again about a second after the last
    # change (a simulator another client started is left to that client)
    "reload_changes": ("sim/reload_changes", True),
    # Page Keys: the keys typed while the page has the focus go to the simulation (its
    # keyboard commands); off, they stay ctgedit's (its shortcuts)
    "keys_to_page": ("sim/keys_to_page", True),
    # whether the simulation may load DLLs (DLLOpen, DllClassCreate) and reach SQL databases
    # (SQLConnect ...): 'off' (neither is reached: the calls fail as for a missing file or a
    # database that is down), 'ask' (a question first, see the allowed lists) or 'on'. Off by
    # default: a simulated page must not run foreign code or change a real database by itself
    "dll_access": ("sim/dll_access", "off"),
    "sql_access": ("sim/sql_access", "off"),
    # what Ask does not ask about (JSON lists): DLLs by their full path, databases by the
    # name the question shows (the connection string's source without user and password)
    "dll_allowed": ("sim/dll_allowed", "[]"),
    "sql_allowed": ("sim/sql_allowed", "[]"),
    # seconds a DLL call may take before the simulator ends the library and fails the call;
    # 0 = as long as it takes, as the runtime (a message box a DLL shows waits for its click)
    "dll_timeout": ("sim/dll_timeout", 0),
    # the Watch tab's watches (one a line: a tag, or one function call)
    "watch_list": ("sim/watch_list", ""),
    # the Outputs log shows the same line from the same place once, with a count
    "log_group": ("sim/log_group", True),
    # the Outputs log's filters: the severities shown, the types turned off, the messages
    # hidden from a row's menu (JSON rules)
    "log_severities": ("sim/log_severities", "error,warning,info"),
    # Task lines (every task started / ended: thousands a minute) are off until asked for
    "log_types_off": ("sim/log_types_off", "task"),
    "log_hidden": ("sim/log_hidden", "[]"),
}

#: the Outputs log lines each tab keeps
LOG_LINES = 5000
#: the tags the Inputs panel lists at most (and one search fetches)
TAG_ROWS = 2000

#: the status strip's speeds (times real time)
SPEEDS = (0.25, 0.5, 1.0, 2.0, 5.0, 10.0)


def speed_label(v: float) -> str:
    """A speed as the status strip names it ('0.25x', '1x', '10x')."""
    return ("%g" % v) + "x"


#: the stored texts of a check box option (anything else is its default: _coerce)
TRUE_TEXTS = ("1", "true", "yes", "on")
FALSE_TEXTS = ("0", "false", "no", "off")


def _coerce(value: Any, default: Any) -> Any:
    if isinstance(default, bool):
        # (a garbled value is the default, not off)
        v = str(value).strip().lower()
        return True if v in TRUE_TEXTS else False if v in FALSE_TEXTS else default
    if isinstance(default, float):
        try:
            return float(value)
        except TypeError, ValueError:
            return default
    if isinstance(default, int):
        try:
            return int(float(value))
        except TypeError, ValueError:
            return default
    return "" if value is None else str(value)


#: options where an empty stored value is a choice, not 'not set' (no log type hidden)
EMPTY_IS_A_VALUE = frozenset({"log_types_off"})


def get(name: str) -> Any:
    key, default = OPTIONS[name]
    try:
        from ..prefs.settings import app_settings

        v = app_settings().value(key, None)
    except Exception:  # noqa: BLE001  # swallow-ok: a setting is a convenience: the default
        return default
    if v == "" and name in EMPTY_IS_A_VALUE:
        return ""
    if v is None or v == "":
        return default
    return _coerce(v, default)


def put(name: str, value: Any) -> None:
    key, default = OPTIONS[name]
    if isinstance(default, bool):
        value = "true" if value else "false"
    try:
        from ..prefs.settings import app_settings

        app_settings().setValue(key, value)
    except Exception:  # noqa: BLE001  # swallow-ok: a setting is a convenience
        pass


#: the choices of dll_access / sql_access
ACCESS_MODES = ("off", "ask", "on")


def access(name: str) -> str:
    """``dll_access`` / ``sql_access`` as 'off', 'ask' or 'on' (anything else is off)."""
    v = str(get(name)).strip().lower()
    return v if v in ACCESS_MODES else "off"


DLL_TIMEOUT_MAX = 3600


def dll_timeout() -> int:
    """``dll_timeout`` in seconds, 0 (no limit) to DLL_TIMEOUT_MAX."""
    return max(0, min(DLL_TIMEOUT_MAX, int(get("dll_timeout"))))


def parse_list(text: Any) -> list:
    """A stored list (JSON) as its texts, without empty ones or repeats (case ignored)."""
    import json

    try:
        items = json.loads(text) if isinstance(text, str) else list(text or ())
    except TypeError, ValueError:
        items = []
    out, seen = [], set()
    for x in items if isinstance(items, list) else []:
        x = str(x).strip()
        if x and x.lower() not in seen:
            seen.add(x.lower())
            out.append(x)
    return out


def get_list(name: str) -> list:
    """``dll_allowed`` / ``sql_allowed`` as a list of texts."""
    return parse_list(get(name))


def put_list(name: str, items) -> None:
    import json

    put(name, json.dumps(parse_list(list(items))))


def add_to_list(name: str, item: str) -> bool:
    """Add one entry; False when it was there already."""
    items = get_list(name)
    if not str(item).strip() or str(item).strip().lower() in {x.lower() for x in items}:
        return False
    put_list(name, items + [str(item).strip()])
    return True
