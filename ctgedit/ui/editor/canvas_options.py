"""Settings > Canvas and Mouse: what a change of their settings needs (the rows are in
prefs/setting_rows)."""

from __future__ import annotations

from PySide6 import QtWidgets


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


def apply_canvas_nav_everywhere(also=None) -> None:
    """Settings > Canvas's navigation choices (stored) to every open editor window's canvas
    and overlays (:func:`editor_windows`): a second window and a window a tab moved to too."""
    for w in editor_windows(also):
        try:
            apply_canvas_nav(w)
        except RuntimeError:  # swallow-ok: a window being closed
            continue


def apply_canvas_nav(window) -> None:
    """Settings > Canvas's navigation choices (stored) to ``window``'s canvas and overlays."""
    view = getattr(window, "view", None)
    if view is not None and hasattr(view, "apply_nav_options"):
        view.apply_nav_options()
    nb = getattr(window, "navbar", None)
    if nb is not None:
        nb.set_position(nb.stored_position())
        nb._theme_changed()
    hud = getattr(window, "hud", None)
    if hud is not None:
        hud._theme_changed()  # (the selection toolbar: Overlay opacity)
    nav = getattr(window, "navigator", None)
    if nav is not None:
        from ..prefs.settings import app_settings

        nav.autohide = bool(app_settings().value("view/navigator_autohide", True, type=bool))
        nav._theme_changed()
        nav.refresh()


# ------------------------------------------------------------- the canvas settings
#: the canvas settings: Settings > Canvas (Mouse, Selecting, Grid and guidelines, Zoom and
#: scroll, Navigation), Editing (New objects, Moving and resizing, Text) and Appearance >
#: Canvas (Guideline colour). Their rows are in prefs/setting_rows.ROWS; a change
#: applies at once (apply_canvas_settings, an apply hook of each), and at a window's start
#: (wire_canvas_settings)
CANVAS_AUDIT_KEYS = (
    "canvas/pointer_reach",
    "canvas/drag_start",
    "opt/mouse_back_forward",
    "opt/page_double_click",
    "view/hover_outline",
    "view/guide_snap",
    "view/guide_colour",
    "view/frame_zoom_max",
    "opt/edge_scroll_speed",
    "view/navigator_size",
    "view/navigator_corner",
    "opt/esc_while_drawing",
    "view/slow_mouse_factor",
    "opt/text_enter",
    "view/control_pictures",
)
#: Zoom to an object zooms in at most (%, '0' = no limit)
FRAME_ZOOM_MAX = (("100", "100 %"), ("200", "200 %"), ("400", "400 %"), ("800", "800 %"), ("0", "No limit"))


def apply_canvas_settings(window) -> None:
    """Read the settings of :data:`CANVAS_AUDIT_KEYS` into the canvas modules and
    ``window``'s canvas and navigator (once at the start, then after each change)."""
    from . import canvas_look, inplace_text, navigator, viewnav
    from ..prefs.settings import app_settings

    st = app_settings()

    def text(key, default):
        try:
            return str(st.value(key, default) or default)
        except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as its default
            return default

    canvas_look.set_pointer_options(text("canvas/pointer_reach", "near"), text("canvas/drag_start", "short"))
    from ...render import control_pictures

    try:
        control_pictures.set_enabled(bool(st.value("view/control_pictures", True, type=bool)))
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as its default
        control_pictures.set_enabled(True)
    canvas_look.set_slow_mouse_factor(text("view/slow_mouse_factor", "quarter"))
    canvas_look.set_guide_colour(text("view/guide_colour", "default"))
    viewnav.set_edge_options(speed=text("opt/edge_scroll_speed", "normal"))
    inplace_text.set_enter_stores(text("opt/text_enter", "newline") == "store")
    if isinstance(window, QtWidgets.QWidget):
        # the text fields already built name the keys anew (the others when they show)
        from .caption_edit import CaptionEdit

        for ed in window.findChildren(CaptionEdit):
            ed.refresh_tip()
    navigator.set_panel_options(
        text("view/navigator_size", "medium"), text("view/navigator_corner", "bottom_right")
    )
    v = getattr(window, "view", None)
    if v is not None:
        try:
            v.HOVER_OUTLINE = bool(st.value("view/hover_outline", True, type=bool))
        except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as its default
            v.HOVER_OUTLINE = True
        v.GUIDE_SNAP_PX = v.GUIDE_SNAPS.get(text("view/guide_snap", "normal"), type(v).GUIDE_SNAP_PX)
        cap = text("view/frame_zoom_max", "400")
        cap = cap if cap in dict(FRAME_ZOOM_MAX) else "400"
        v.FRAME_ZOOM_MAX = int(cap) / 100.0 if cap != "0" else v.ZOOM_MAX
        side = text("opt/mouse_back_forward", "view")
        v.SIDE_BUTTONS = side if side in ("view", "tabs", "nothing") else "view"
        v.EMPTY_DOUBLE_CLICK = (
            "page_props" if text("opt/page_double_click", "nothing") == "page_props" else "nothing"
        )
        v.ESC_FINISHES = text("opt/esc_while_drawing", "finish") == "finish"
        v.viewport().update()
    nav = getattr(window, "navigator", None)
    if nav is not None:
        nav.settings_changed()
    rulers = getattr(window, "rulers", None)
    if rulers is not None:
        for r in (getattr(rulers, "top", None), getattr(rulers, "left", None)):
            if isinstance(r, QtWidgets.QWidget):
                r.update()  # (the guidelines' marks: their colour)


def wire_canvas_settings(window) -> None:
    """At a window's start: its canvas's mouse back / forward buttons and its double-click on
    the empty page reach the window's commands, and the settings apply."""
    v = window.view
    v.pageStepRequested.connect(lambda step: _step_tab(window, step))
    v.pageDoubleClicked.connect(lambda: _trigger(window, "act_page_props"))
    apply_canvas_settings(window)
    from . import view_consistency

    view_consistency.apply_consistency_settings(window)


def _step_tab(window, step: int) -> None:
    """The tab before / after the one shown, along the tabs (Window > Previous / Next Page
    without the Ctrl+Tab order)."""
    fn = getattr(window, "switch_page", None)
    if fn is not None:
        fn(step, via_tab=False)


def _trigger(window, name: str) -> None:
    a = getattr(window, name, None)
    if a is not None and a.isEnabled():
        a.trigger()


def _register_settings_hooks() -> None:
    from ..prefs import settings_pages as SP
    from . import view_consistency  # noqa: F401 -- (its own hooks register on import)

    for key in CANVAS_AUDIT_KEYS:
        if apply_canvas_settings not in SP.APPLY_HOOKS.get(key, []):
            SP.register_apply(key, apply_canvas_settings)


_register_settings_hooks()
