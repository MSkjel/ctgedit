"""How the canvas looks and reacts: handle size, outline widths, reaches, the guideline
colour and the modifier keys."""

from __future__ import annotations

from PySide6 import QtCore, QtGui


#: the sizing handles' size on screen, in px (the edge handles are 2 px smaller, the one
#: under the pointer 2 px larger); the hit tests use it too
HANDLE_PX = 8.0
#: a node is caught within CtDraw's 7 x 7 box round it, at least
NODE_BOX_PX = 7.0
#: the rotation grip sits this many screen px above the top-middle handle
GRIP_GAP_PX = 18.0
#: the curved-arrow zone just outside a corner of the selection: this far past the handle
#: (where no other object is: a press there on an object still selects it)
ROTATE_ZONE_PX = 9.0
#: a guideline's width on screen, and how near a press must be to it to grab it (screen px)
GUIDE_PX = 1.0
GUIDE_REACH_PX = 3.0
#: the width on screen in px of the selected objects' outlines, the box round several, the
#: hover outline and the outlines a selection box will select
OUTLINE_PX = 1.0
#: how far the pointer moves after a press before a click becomes a drag (screen px)
DRAG_START_PX = 3
#: Mouse Slow Speed: the part of the pointer's travel a drag follows
SLOW_MOUSE_FACTOR = 0.25


def still() -> bool:
    """Nothing on the canvas changes on its own (CTG_NO_ANIMATION, the tests): no glide, no
    fade, and a note stays until it is ended (:func:`start_note`)."""
    import os

    return bool(os.environ.get("CTG_NO_ANIMATION"))


def start_note(timer: QtCore.QTimer, ms: int) -> None:
    """``timer`` (the end of a note the canvas shows) set to ``ms`` and started; with
    :func:`still` it is set but not started."""
    timer.setInterval(ms)
    if still():
        timer.stop()
    else:
        timer.start()


def note_ms(ms: float) -> int:
    """``ms`` times Settings > Appearance > Messages stay (ui/notify.TIME_FACTOR: short 0.7,
    normal 1, long 1.6): how long the canvas's notes stay (the arrow keys' readout, an
    Alt+click's note and its flash, the alignment lines after an arrow key)."""
    from ..notify import TIME_FACTOR, message_time

    return max(1, int(round(float(ms) * TIME_FACTOR[message_time()])))


def wash(colour, level: str = "wash") -> QtGui.QColor:
    """``colour`` at the theme's accent alpha of ``level`` (theme.accent_alpha: 'wash' for a
    fill over the page, 'tint' for a band over a ruler): every see-through fill over the
    canvas takes it (the marquee, the zoom box, a preview, the click map, the tag marks, the
    navigator's frame)."""
    from ..style.theme import accent_alpha

    c = QtGui.QColor(colour)
    c.setAlpha(accent_alpha(level))
    return c


def guide_colour(alpha: int = 255) -> QtGui.QColor:
    """The guidelines' colour with ``alpha``: the canvas draws them with it, the rulers their
    marks."""
    from ..style.theme import fixed

    c = fixed("guide")
    c.setAlpha(int(alpha))
    return c


#: Settings > Canvas > Keys held while dragging (canvas/modifier_scheme): read by :func:`modifier_roles`
MODIFIER_SCHEMES = ("builder", "design")
KEY_ROLES = {"scheme": "builder"}


def set_modifier_scheme(scheme: str) -> None:
    """The keys the canvas reads: 'builder' (Ctrl keeps proportions, constrains and copies a
    drag, Shift works from the centre: the Graphics Builder's draw keys) or 'design' (Shift
    keeps proportions and constrains, Alt works from the centre and copies a drag)."""
    KEY_ROLES["scheme"] = scheme if scheme in MODIFIER_SCHEMES else "builder"


def modifier_scheme() -> str:
    return KEY_ROLES["scheme"]


def free_drag_keys() -> str:
    """The keys held to drag past the smart guides."""
    return "Alt+Shift" if modifier_scheme() == "design" else "Alt"


def modifier_roles(mods, moving: bool = False) -> frozenset:
    """What the held modifier keys mean on the canvas."""
    ctrl = bool(mods & QtCore.Qt.ControlModifier)
    shift = bool(mods & QtCore.Qt.ShiftModifier)
    alt = bool(mods & (QtCore.Qt.AltModifier | QtCore.Qt.MetaModifier))
    design = KEY_ROLES["scheme"] == "design"
    out = set()
    prop_key = shift if design else ctrl
    if prop_key:
        out.add("proportional")
    if alt if design else shift:
        out.add("centre")
    constrain = prop_key
    if moving:
        if alt if design else ctrl:
            out.add("copy")
        if not design:
            constrain = shift  # (Ctrl copies: Shift constrains the move)
    if constrain:
        out.add("constrain")
    if alt and (shift or not design):
        out.add("free")
    return frozenset(out)


def signed(v: float) -> str:
    """An offset for a readout: '+40', '-3', '0'."""
    n = int(round(v))
    return "%+d" % n if n else "0"
