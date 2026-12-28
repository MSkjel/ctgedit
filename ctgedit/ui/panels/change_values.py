"""What differs between an object and the same object in an earlier state of its page, in
words with the old and new values ('Hidden when: 'Tag_A' to 'Tag_B''): the Changes panel's
last column."""

from __future__ import annotations

from typing import Dict, List

from ..objprops.fields import LINE_STYLES
from .properties_parts import KEY_LABELS, TOUCH_ROWS, is_colour_pair, parse_colour_pair

#: (Style field, words) of a style change
_STYLE_WORDS = (
    ("line_width", "line width"),
    ("line_style", "line style"),
    ("line_colour", "line colour"),
    ("filled", "filled"),
    ("fill_colour", "fill colour"),
    ("three_d", "3D effect"),
    ("three_d_depth", "3D depth"),
    ("shadow_colour", "shadow colour"),
    ("hilight_colour", "highlight colour"),
    ("lolight_colour", "lowlight colour"),
    ("rectangle_style", "rectangle style"),
    ("corner_radius", "corner radius"),
    ("gradient_mode", "gradient"),
    ("gradient_colour", "gradient colour"),
    ("ellipse_style", "ellipse style"),
    ("start_angle", "start angle"),
    ("end_angle", "end angle"),
    ("polygon_open", "polygon style"),
    ("font", "font"),
    ("font_size", "font size"),
    ("text_colour", "text colour"),
    ("justify", "justification"),
    ("bold", "bold"),
    ("italic", "italic"),
    ("underline", "underline"),
    ("strikeout", "strikeout"),
    ("vertical", "vertical text"),
)
#: the style fields whose stored number says nothing to the user: named only
_NAMED_ONLY = frozenset(("three_d", "rectangle_style", "gradient_mode", "ellipse_style", "polygon_open"))
#: (Animations field, words): what the stored keys of a change do not say
_ANIM_WORDS = (
    ("visibility", "Hidden when"),
    ("movement", "movement"),
    ("fill_colour", "colour animation"),
    ("fill_level", "fill level"),
    ("symbol_set", "symbol set"),
    ("display_value", "display value"),
    ("touch", "touch commands"),
    ("keyboard", "keyboard commands"),
    ("access_general", "name and tool tip"),
    ("access_disable", "disable"),
    ("trend", "trend"),
    ("cicode_expression", "Cicode"),
)
_TOUCH_KEYS = frozenset(k for k, _label in TOUCH_ROWS) | {"ACTION"}


def one_line(v, n: int = 40) -> str:
    """``v`` on one line of at most ``n`` characters."""
    s = " ".join(str(v if v is not None else "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def _quoted(v) -> str:
    s = one_line(v)
    return "'%s'" % s if s else "blank"


def _from_to(words: str, old: str, new: str) -> str:
    return "%s: %s to %s" % (words, old, new)


def _style_value(attr: str, v) -> str:
    from ..colour_picker import short_text

    if attr.endswith("_colour"):
        return short_text(v) or "none"
    if isinstance(v, bool):
        return "on" if v else "off"
    if attr == "line_style" and isinstance(v, int) and 0 <= v < len(LINE_STYLES):
        return LINE_STYLES[v].lower()
    if isinstance(v, float):
        return "%g" % v
    return str(getattr(v, "value", v)) or "none"


def _property_value(v) -> str:
    if is_colour_pair(v):
        from ..colour_picker import short_text

        return short_text(*parse_colour_pair(v)) or "none"
    return _quoted(v)


def _dict_changes(old: Dict[str, str], new: Dict[str, str], label, value=_quoted) -> List[str]:
    out = []
    for k in [*new, *(k for k in old if k not in new)]:
        a, b = str(old.get(k) or ""), str(new.get(k) or "")
        if a != b:
            out.append(_from_to(label(k), value(a), value(b)))
    return out


def _key_label(key: str) -> str:
    from .properties_widgets import sheet_labels

    return KEY_LABELS.get(key) or sheet_labels().get(key.upper()) or key


def _properties(doc, i: int) -> Dict[str, str]:
    """The object's stored settings but its name, its commands and the Graphics Builder's own
    notes ('!*')."""
    return {
        k: v
        for k, v in dict(doc.object_properties(i)).items()
        if not k.startswith("!*") and k != "__AN_NAME__" and k not in _TOUCH_KEYS
    }


def _commands(doc, i: int) -> Dict[str, str]:
    """The object's touch and keyboard commands by the name the Properties panel gives them."""
    got = doc.input_commands(i)
    labels = dict(TOUCH_ROWS)
    out = {labels[k]: v for k, v in (got.get("touch") or {}).items() if k in labels}
    for row in got.get("keys") or ():
        out["Key %s" % (row.get("KEY_SEQ") or "")] = row.get("CMD") or ""
    return out


def differences(doc, i: int, was, j: int) -> List[str]:
    """What differs between object ``i`` of ``doc`` and object ``j`` of ``was`` (documents of
    one page), a phrase each: its genie inputs, text, look, name, settings and commands."""
    now, old = doc.page.objects[i], was.page.objects[j]
    out = _dict_changes(
        dict(getattr(old, "genie_params", {}) or {}), dict(getattr(now, "genie_params", {}) or {}), str
    )
    genie = bool(out)
    if now.style.text != old.style.text:
        out.append(_from_to("text", _quoted(old.style.text), _quoted(now.style.text)))
    for attr, words in _STYLE_WORDS:
        a, b = getattr(old.style, attr, None), getattr(now.style, attr, None)
        if a != b:
            named = attr in _NAMED_ONLY
            out.append(words if named else _from_to(words, _style_value(attr, a), _style_value(attr, b)))
    if genie:
        return out  # (its settings are its inputs, named above)
    n = len(out)
    try:
        if doc.object_name(i) != was.object_name(j):
            out.append(_from_to("name", _quoted(was.object_name(j)), _quoted(doc.object_name(i))))
        out += _dict_changes(_properties(was, j), _properties(doc, i), _key_label, _property_value)
        out += _dict_changes(_commands(was, j), _commands(doc, i), str)
    except Exception:  # noqa: BLE001  # swallow-ok: a record without settings is named by the words below
        pass
    if len(out) == n:
        out += [
            words
            for attr, words in _ANIM_WORDS
            if getattr(now.animations, attr, None) != getattr(old.animations, attr, None)
        ]
    return out
