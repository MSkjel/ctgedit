"""The animations of objects, by kind: add one, clear one, copy them from one object and
paste them on others (the Properties panel, Edit > Styles)."""

from __future__ import annotations

import dataclasses
from typing import Dict, List, Sequence, Tuple

from ...format import dspval as DV
from ...format import fillcolour as FC
from ...format import inputs as IN
from ...format.cnum import is_digits
from .properties_parts import DISPLAY_VALUE, FAMILY_DISPLAY

#: a kind of animation: (id, ((its Object Properties page, the key that says it is set), ...),
#: every key it stores ('COL_STA_*' = numbered)). The pages of one kind exclude each other: a
#: movement and the slider on its axis
Kind = Tuple[str, Tuple[Tuple[str, str], ...], Tuple[str, ...]]

DISPLAY_KEYS = frozenset(k for k, _l, _kind in FAMILY_DISPLAY) | {"TXT_STR"}


def bag_kinds() -> Tuple[Kind, ...]:
    """The kinds stored in the object's own values (not the display value and the commands)."""
    from ..objprops import access as AC, appearance as AP, motion as MO

    def both(a, b):
        return tuple(dict.fromkeys(tuple(a.family) + tuple(b.family)))

    return (
        ("visibility", (("visibility", "VISIBLE"),), tuple(AP.VISIBILITY_SUB.family)),
        ("fill_color", (("fill_color", "COL_MAXON"),), tuple(FC.KEYS)),
        ("fill_level", (("fill_level", "FIL"),), tuple(FC.LEVEL_KEYS)),
        ("x", (("slider_h", "MVXSL"), ("move_h", "MVX")), both(MO.MOVE_H, MO.SLIDER_H)),
        ("y", (("slider_v", "MVYSL"), ("move_v", "MVY")), both(MO.MOVE_V, MO.SLIDER_V)),
        ("turn", (("slider_rot", "ROTSL"), ("move_rot", "ROT")), both(MO.MOVE_ROT, MO.SLIDER_ROT)),
        ("width", (("scale_h", "SZX"),), tuple(MO.SCALE_H.family)),
        ("height", (("scale_v", "SZY"),), tuple(MO.SCALE_V.family)),
        ("disable", (("disable", "DISABLED"),), tuple(AC.DISABLE.family)),
    )


def stored_keys(props, keys) -> List[str]:
    """Those of ``keys`` that ``props`` holds, the numbered ones ('COL_STA_*') spelled out."""
    out: List[str] = []
    for key in keys:
        if key.endswith("*"):
            pre = key[:-1]
            out.extend(k for k in props if k.startswith(pre) and is_digits(k[len(pre) :]))
        elif key in props and key not in out:
            out.append(key)
    return out


def _page_of(kind: Kind, values: Dict[str, str]) -> str:
    """The Object Properties page ``values`` belong to ('' = nothing is animated)."""
    if kind[0] == "fill_color":
        return "fill_color" if stored_keys(values, kind[2]) else ""
    return next((page for page, key in kind[1] if (values.get(key) or "").strip()), "")


def has_display_value(props) -> bool:
    return any(k in props for k in DISPLAY_KEYS)


# --------------------------------------------------------------------------- one object
def fill_level_companions(props: dict) -> list:
    """The keys the object sheet's Fill > Level page stores with a NEW level expression
    (LevelEditor.apply): FILMINPC 0 and FILMAXPC 100 when absent, and the
    background FILCOL when absent; in its order."""
    have = {k.upper() for k in props}
    out = []
    for k, v in (("FILMINPC", "0"), ("FILMAXPC", "100")):
        if k not in have:
            out.append((k, v))
    if "FILCOL" not in have:
        out.append(("FILCOL", FC.fmt_pair(FC.level_background(props))))
    return out


def add_animation(doc, index: int, key: str, default: str, label: str = "") -> bool:
    """Add animation ``key`` with the values the object sheet stores for a new one (its
    expression is typed next)."""
    if key == DISPLAY_VALUE:
        before = doc.text_display(index)
        after = dataclasses.replace(before, mode=DV.NUMERIC, expression="", fmt="")
        return bool(doc.apply_text_display(index, before, after))
    if key == "FIL":
        with doc.batch("add fill level"):
            if not doc.ensure_property(index, "FIL", ""):
                return False
            edits = fill_level_companions(doc.object_properties(index))
            if edits and not doc.set_fill_keys(index, edits, label="fill level"):
                return False
        return "FIL" in doc.object_properties(index)
    from ..objprops.motion import companion_defaults

    with doc.batch("add %s" % (label or key).lower()):
        ok = doc.ensure_property(index, key, default)
        if ok:
            for ck, cv in companion_defaults(key, doc.object_properties(index)):
                doc.ensure_property(index, ck, cv)
    return bool(ok)


def clear_keys(doc, index: int, keys: Sequence[str], fill: bool, label: str) -> bool:
    """Remove ``keys`` (the fill keys through the fill writer), one undo step."""
    if fill:
        return bool(doc.set_fill_keys(index, [(k, None) for k in keys], label=label))
    ok = True
    with doc.batch(label):
        for k in keys:
            ok = doc.remove_property(index, k) and ok
    return bool(ok)


# --------------------------------------------------------------------------- copy and paste
def copy_animation(doc, index: int) -> dict:
    """What moves, shows, fills, disables or commands object ``index``, for
    :func:`paste_animation`; {} when nothing does."""
    props = dict(doc.object_properties(index))
    out: dict = {}
    for kind in bag_kinds():
        values = {k: props[k] for k in props if k in set(stored_keys(props, kind[2]))}
        if _page_of(kind, values):
            out[kind[0]] = values
    if has_display_value(props):
        out["display_value"] = doc.text_display(index)
    info = doc.input_commands(index)
    if info["touch"]:
        out["touch"] = dict(info["touch"])
    if info["keys"]:
        out["keys"] = [{k: v for k, v in d.items() if k in IN.KEYBOARD_KEYS} for d in info["keys"]]
    return out


def paste_animation(doc, indices: Sequence[int], anim: dict) -> Tuple[int, List[str]]:
    """Give the objects ``indices`` the animations of ``anim``, those their class can take, in
    place of their own of the same kinds; one undo step. Returns how many took something, and
    why a command could not be stored."""
    taken, problems = 0, []
    with doc.batch("paste animation"):
        # (from the last object: a command is a record of its own, after its object)
        for i in sorted(set(indices), reverse=True):
            taken += 1 if _paste_one(doc, i, anim, problems) else 0
    return taken, list(dict.fromkeys(problems))


def _paste_one(doc, i: int, anim: dict, problems: List[str]) -> bool:
    from ..objprops import registry as R

    ctx = R.SheetContext.for_object(doc, i)
    never = R.CLASS_DISABLED.get(ctx.type_code, {})

    def takes(page_id: str) -> bool:
        return bool(ctx.mask & R.PAGE_BY_ID[page_id].bit) and page_id not in never

    got = False
    kinds = {k[0]: k for k in bag_kinds()}
    for name, values in anim.items():
        kind = kinds.get(name)
        if kind is None:
            continue
        page = _page_of(kind, values)
        if not takes(page) or any(doc._genie_root_drops(i, k) for k in values):
            continue
        props = dict(doc.object_properties(i))
        if name in ("fill_color", "fill_level"):
            gone = [(k, None) for k in stored_keys(props, kind[2]) if k not in values]
            got = bool(doc.set_fill_keys(i, gone + list(values.items()), label="fill")) or got
            continue
        gone = [k for k in stored_keys(props, kind[2]) if k not in values]
        for other in kinds.values():
            # (a rotational slider and a sliding axis exclude each other)
            if other is not kind and _page_of(other, props) in R.EXCLUDES.get(page, ()):
                gone += stored_keys(props, other[2])
        for k in gone:
            doc.remove_property(i, k)
        for k, v in values.items():
            got = bool(doc.ensure_property(i, k, v)) or got
    td = anim.get("display_value")
    if td is not None and takes("display_value"):
        before = doc.text_display(i)
        after = td.copy()
        after.static = before.static
        if after.states:
            after.states[0] = before.static
        if after.array:
            after.array[0] = before.static
        got = bool(doc.apply_text_display(i, before, after)) or got
    touch, keys = anim.get("touch"), anim.get("keys")
    if touch is not None and not takes("touch"):
        touch = None
    if keys is not None and not takes("keyboard"):
        keys = None
    if touch is not None and doc.input_commands(i)["button"]:
        touch = {k: v for k, v in touch.items() if k in IN.BUTTON_TOUCH_KEYS}
    if touch is not None or keys is not None:
        try:
            got = bool(doc.set_input_commands(i, touch=touch, keys=keys)) or got
        except ValueError as exc:  # swallow-ok: said (the rest is pasted)
            problems.append(str(exc))
    return got
