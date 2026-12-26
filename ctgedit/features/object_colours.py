"""The fill, line and text colour of page objects, read and set by part."""

from __future__ import annotations

from typing import Dict, Iterable, Optional, Tuple

from ..format import geometry as G
from ..model.document import ObjectKind

FILL, LINE, TEXT = "fill", "line", "text"
_SHAPES = (ObjectKind.RECTANGLE, ObjectKind.ELLIPSE, ObjectKind.POLYGON)
_LINES = (ObjectKind.LINE, ObjectKind.PIPE)
_TEXTS = (ObjectKind.TEXT, ObjectKind.NUMBER, ObjectKind.BUTTON)
#: a hollow shape's fill
HOLLOW = -1


def parts(obj) -> Tuple[str, ...]:
    """The colours ``obj`` has of its own; a genie, a symbol and a group have none."""
    if obj.kind in _SHAPES:
        return (FILL, LINE)
    if obj.kind in _LINES:
        return (LINE,)
    return (TEXT,) if obj.kind in _TEXTS else ()


def colour(obj, part: str) -> int:
    """The colour of ``part`` (0x00RRGGBB); HOLLOW for the fill of a hollow shape."""
    s = obj.style
    if part == FILL:
        return (s.fill_colour or 0) & 0xFFFFFF if s.filled else HOLLOW
    return ((s.line_colour if part == LINE else s.text_colour) or 0) & 0xFFFFFF


def common(objects: Iterable) -> Dict[str, Optional[int]]:
    """{part: the colour the objects share, None when they differ} of the parts they have."""
    out: Dict[str, Optional[int]] = {}
    for obj in objects:
        for part in parts(obj):
            c = colour(obj, part)
            out[part] = c if out.get(part, c) == c else None
    return out


def put(doc, index: int, part: str, value: int) -> bool:
    """Set ``part`` of object ``index``; HOLLOW empties a shape, a colour fills it. False
    when the object cannot take it (its library element has the colours)."""
    obj = doc.page.objects[index]
    if part not in parts(obj):
        return False
    if part == FILL:
        if value == HOLLOW:
            return doc.set_filled(index, False)
        filled = obj.style.filled or doc.set_filled(index, True)
        return bool(filled) and doc.set_colour_slot(index, G.SLOT_FILL, value, value, label="fill colour")
    if part == TEXT:
        return doc.set_foreground(index, value, value)
    if obj.kind in _SHAPES:
        return doc.set_colour_slot(index, G.SLOT_LINE, value, value, label="line colour")
    if obj.kind is ObjectKind.PIPE and doc.set_pipe_colour(index, value, value):
        return True
    return doc.set_colour(index, value, line=True)
