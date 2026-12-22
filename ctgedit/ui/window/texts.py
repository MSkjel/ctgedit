"""The texts the window's commands share: one wording for a fact said in many places
(docs/UI_GUIDE.md, "Text"). A text that names a key or a menu takes it from the live keymap."""

from __future__ import annotations

from ..prefs.keymap import key_text, menu_path

#: a command that needs a page, run with none open
OPEN_PAGE_FIRST = "Open a page first."
#: an object a list row or a check points at was deleted meanwhile
NO_LONGER_ON_PAGE = "That object is no longer on the page."
#: a command that works on one placed genie
SELECT_ONE_GENIE = "Select one placed genie first."
#: a list of checks whose object went: the list is out of date
CHECK_AGAIN = "Use Check Again to update the list."


def lock_hint(win) -> str:
    """How to unlock a locked object, with the key Edit > Lock or Unlock Selection has now."""
    act = getattr(win, "act_lock_toggle", None)
    key = key_text(act, win) if act is not None else ""
    how = "point at it and press %s, or click its padlock in the Objects panel" % key
    return "To unlock it, %s." % (how if key else "click its padlock in the Objects panel")


def command_path(where, attr: str, name: str) -> str:
    """Where the window's command ``attr`` ('act_restore_backup') is in the menus now
    ('Project > Restore Backup'), for a text said in or over the editor window of ``where``;
    ``name`` when there is no such window (a tool)."""
    from ..notify import editor_window

    win = editor_window(where)
    act = getattr(win, attr, None) if win is not None else None
    return (menu_path(act, win) or name) if act is not None else name


def restore_hint(where=None) -> str:
    """'Project > Restore Backup puts them back': after a run that made a backup."""
    return "%s puts them back" % command_path(where, "act_restore_backup", "Restore Backup")
