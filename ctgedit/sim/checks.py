"""The engine's check of a field's Cicode (ctsim/checkExpression)."""

from __future__ import annotations

import os
from typing import Sequence

from .. import cicode_lex as L

#: seconds one check may take (a simulator starting up takes a few)
CHECK_TIMEOUT_S = 60.0


def check_field(session, text: str, kind: str, project: str = "", inputs: bool = True) -> dict:
    """``text`` compiled by ``session``'s engine as the pages of ``project`` (a folder of its
    unit) see it: {ok, errors, warnings, alwaysTrue, vba}. Genie parameters compile as placeholder
    names, of which the engine says nothing. ``inputs`` False: a page's field, where a %Name%
    nothing filled in is an error."""
    filled, names = L.fill_template(text) if inputs else (text, [])
    result = check_text(session, filled, kind, project, names)
    dots = [_extra_dot(text, m) for m in L.extra_dots(text)]
    return dict(result, warnings=[*(result.get("warnings") or ()), *dots]) if dots else result


def _extra_dot(text: str, m) -> dict:
    """The warning for '?Equip?..Item' and '?Equip?.': it compiles, and no tag has that name."""
    if ".." in m.group(1):
        says = "%s has two dots. It compiles, but the runtime finds no tag for it. Use one dot."
    else:
        says = "%s has no item after the dot. It compiles, but no tag has that name."
    return {
        "kind": "extra_dot",
        "name": m.group(0),
        "message": says % m.group(0),
        "line": text.count("\n", 0, m.start()) + 1,
        "column": m.start() - text.rfind("\n", 0, m.start()),
    }


def check_text(session, text: str, kind: str, project: str = "", inputs: Sequence[str] = ()) -> dict:
    """``text`` compiled as it is by ``session``'s engine: {ok, errors, warnings, alwaysTrue, vba}
    (vba: a CiVBA field, of which nothing is checked).
    ``inputs``: the names in it that a genie's inputs make."""
    args: dict = {"text": text, "kind": kind}
    if inputs:
        args["inputs"] = list(inputs)
    if project:
        args["project"] = os.path.basename(os.path.normpath(project))
    body = session.request("checkExpression", args, timeout=CHECK_TIMEOUT_S) or {}
    return {
        "ok": bool(body.get("ok")),
        "errors": list(body.get("errors") or ()),
        "warnings": list(body.get("warnings") or ()),
        "alwaysTrue": bool(body.get("alwaysTrue")),
        "vba": bool(body.get("vba")),
    }
