"""The commands of the right-click menu's quick row and of the selection toolbar."""

from __future__ import annotations

from typing import List

from .settings import SETTINGS_KEYS, app_settings

#: the command list settings (:func:`command_ids`)
LIST_KEYS = ("ui/menu_quick_row", "ui/hud_buttons")


def _ids(key: str) -> List[str]:
    """The command ids of the list setting ``key`` ([] is a choice: none)."""
    st = app_settings()
    if not st.contains(key):
        return list(SETTINGS_KEYS[key])
    try:
        raw = st.value(key, SETTINGS_KEYS[key], type=list)
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as its default
        return list(SETTINGS_KEYS[key])
    return [str(x) for x in (raw or []) if str(x)]


def actions_of(win, ids) -> list:
    """The window's commands named by ``ids``, in order (a command it does not have is
    left out, each once)."""
    from . import keymap

    out = []
    for cid in ids:
        a = keymap.find_action(win, cid)
        if a is not None and not any(a is b for b in out):
            out.append(a)
    return out


def command_ids(win, key: str) -> List[str]:
    """The command ids of the list setting ``key`` as the window uses them: the stored list,
    or the default when the stored one names no command of ``win`` (a garbled value; an
    empty list stays: none)."""
    from . import keymap

    ids = _ids(key)
    if ids and all(keymap.find_action(win, cid) is None for cid in ids):
        return list(SETTINGS_KEYS[key])
    return ids


def menu_quick_actions(win) -> list:
    return actions_of(win, command_ids(win, "ui/menu_quick_row"))


def hud_actions(win) -> list:
    return actions_of(win, command_ids(win, "ui/hud_buttons"))


def _apply_hud(win) -> None:
    hud = getattr(win, "hud", None)
    if hud is not None:
        hud.set_actions(hud_actions(win))
        sched = getattr(win, "_schedule_hud", None)
        if callable(sched):
            sched()


def _register() -> None:
    from . import settings_pages as SP

    if _apply_hud not in SP.APPLY_HOOKS.get("ui/hud_buttons", []):
        SP.register_apply("ui/hud_buttons", _apply_hud)


_register()
