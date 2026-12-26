"""Commands named in a dialog's texts: where they are in the menus and their keys as the
user's keymap has them now (docs/UI_GUIDE.md: never a key or a menu path written into a
text, it goes stale when the user rebinds or the menus move)."""

from __future__ import annotations


def _window(where):
    """The editor window of ``where`` (a widget), None when there is none."""
    from PySide6 import QtWidgets

    from ..notify import editor_window

    try:
        win = editor_window(where if isinstance(where, QtWidgets.QWidget) else None)
    except RuntimeError:  # swallow-ok: the widget is being destroyed
        return None
    return win if isinstance(win, QtWidgets.QMainWindow) else None


def command(where, command_id: str, name: str) -> str:
    """The menu path of the editor window's command ``command_id`` ('Project > Restore
    Backup'), for a text in ``where`` (a dialog or a widget of one); its plain ``name``
    ('Restore Backup') when no editor window has it."""
    from ..prefs.keymap import menu_path

    win = _window(where)
    path = menu_path(command_id, win) if win is not None else ""
    return path or name


def command_with_key(where, command_id: str, name: str) -> str:
    """:func:`command` with its key when it has one: 'Edit > Lock (Ctrl+L)'."""
    from ..prefs.keymap import command_text

    win = _window(where)
    text = command_text(command_id, win) if win is not None else ""
    return text or name


def key(where, command_id: str) -> str:
    """The key of the editor window's command ``command_id`` now ('Ctrl+L'), '' for none."""
    from ..prefs.keymap import key_text

    win = _window(where)
    return key_text(command_id, win) if win is not None else ""
