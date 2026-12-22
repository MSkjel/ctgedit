"""Settings > Canvas: what a change of its settings needs (the rows are in
prefs/setting_rows)."""

from __future__ import annotations


def editor_windows(also=None) -> list:
    """The open editor windows (MainWindow.editor_windows), and ``also`` when it is not one
    of them."""
    try:
        from ..main_window import MainWindow

        wins = list(MainWindow.editor_windows())
    except ImportError:  # swallow-ok: no editor windows
        wins = []
    if also is not None and all(w is not also for w in wins):
        wins.append(also)
    return wins


def apply_canvas_nav(also=None) -> None:
    """Settings > Canvas's mouse choices (stored) to every open editor window's canvas
    (:func:`editor_windows`): a second window and a window a tab moved to too."""
    for w in editor_windows(also):
        view = getattr(w, "view", None)
        try:
            if view is not None and hasattr(view, "apply_nav_options"):
                view.apply_nav_options()
        except RuntimeError:  # swallow-ok: a window being closed
            continue


def apply_navbar_position(window) -> None:
    """Settings > Canvas > Navigation bar (stored) to ``window``'s bar."""
    nb = getattr(window, "navbar", None)
    if nb is not None:
        nb.set_position(nb.stored_position())


def apply_page_double_click(window) -> None:
    """Settings > Canvas > Double-click on the empty page (stored) to ``window``'s canvas."""
    from ..prefs.settings import app_settings

    what = app_settings().value("opt/page_double_click", "nothing")
    window.view.EMPTY_DOUBLE_CLICK = "page_props" if what == "page_props" else "nothing"


def wire_canvas_settings(window) -> None:
    """At a window's start: its canvas's double-click on the empty page reaches the window's
    command, and the settings apply."""
    window.view.pageDoubleClicked.connect(lambda: _trigger(window, "act_page_props"))
    apply_page_double_click(window)


def _trigger(window, name: str) -> None:
    a = getattr(window, name, None)
    if a is not None and a.isEnabled():
        a.trigger()


def _register_settings_hooks() -> None:
    from ..prefs import settings_pages as SP

    for key, fn in (
        ("opt/page_double_click", apply_page_double_click),
        ("view/navbar_pos", apply_navbar_position),
    ):
        if fn not in SP.APPLY_HOOKS.get(key, []):
            SP.register_apply(key, fn)


_register_settings_hooks()
