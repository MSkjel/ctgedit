"""The kinds of finding Check Page and Check Project report (page_checks.Finding.code), by
group, and the filter that turns kinds and levels off (the setting CHECKS_OFF_KEY: a list of
codes and 'level:<level>' entries)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Collection, Iterable, List, Tuple

#: the setting that holds what the filter turns off (ui/prefs/settings.SETTINGS_KEYS)
CHECKS_OFF_KEY = "checks/off"


@dataclass(frozen=True)
class Kind:
    code: str
    group: str
    label: str


#: every kind, in the order the filter menu lists them
KINDS: Tuple[Kind, ...] = (
    Kind("compile", "Cicode", "Cicode that doesn't compile"),
    Kind("tag", "Cicode", "Tags the project doesn't define"),
    Kind("page", "Cicode", "Pages the project doesn't have"),
    Kind("extra_dot", "Cicode", "Names with a dot too many"),
    Kind("no_command", "Objects", "Buttons without commands"),
    Kind("no_expression", "Objects", "Objects without an expression or symbols"),
    Kind("missing_element", "Objects", "Symbols and genies not found"),
    Kind("off_page", "Objects", "Objects off the page"),
    Kind("caption_wide", "Objects", "Captions wider than their button"),
    Kind("constant_condition", "Conditions", "Hidden when or Disable when that never changes"),
    Kind("state_gap", "Conditions", "Multi-state conditions left empty"),
    Kind("state_repeat", "Conditions", "Multi-state conditions given twice"),
    Kind("hidden_like_group", "Conditions", "Hidden when the same as its group's"),
    Kind("dup_key", "Keys and clicks", "Duplicate key sequences"),
    Kind("click_covered", "Keys and clicks", "Clicks that never reach an object"),
    Kind("genie_input_empty", "Genies", "Empty genie inputs"),
    Kind("genie_levels_wrong", "Genies", "Genie values already wrong"),
    Kind("genie_levels_stale", "Genies", "Genie values the Graphics Builder will change"),
    Kind("workspace", "Situational Awareness", "Workspace checks"),
)

#: the levels, as the filter menu names them
LEVELS: Tuple[Tuple[str, str], ...] = (("error", "Errors"), ("warning", "Warnings"), ("info", "Information"))

#: the kinds the engine reports (Cicode compiled in the simulator)
ENGINE_CODES = frozenset(("compile", "tag", "page", "extra_dot"))

_BY_CODE = {k.code: k for k in KINDS}


def kind_of(code: str) -> Kind:
    """The kind of ``code`` (one the catalogue does not know: group Other, labelled by it)."""
    return _BY_CODE.get(code) or Kind(code, "Other", code.replace("_", " ").capitalize())


def groups() -> List[Tuple[str, List[Kind]]]:
    """[(group, its kinds)] in catalogue order."""
    out: List[Tuple[str, List[Kind]]] = []
    for k in KINDS:
        if not out or out[-1][0] != k.group:
            out.append((k.group, []))
        out[-1][1].append(k)
    return out


def level_entry(level: str) -> str:
    return "level:" + level


def normalise(off: Iterable) -> frozenset:
    """The filter's entries as a set of strings (QSettings gives a list of one as a string)."""
    if off is None:
        return frozenset()
    if isinstance(off, str):
        off = [off] if off else []
    return frozenset(str(x) for x in off if str(x))


def shown(code: str, level: str, off: Collection[str]) -> bool:
    """Whether a finding of ``code`` and ``level`` passes the filter ``off``."""
    return code not in off and level_entry(level) not in off


def keep(findings, off: Collection[str]) -> list:
    """The findings (page_checks.Finding) the filter lets through."""
    if not off:
        return list(findings)
    return [f for f in findings if shown(f.code, f.level, off)]


def describe(off: Collection[str]) -> str:
    """What the filter hides, as a short sentence ('' = nothing)."""
    left = [k for k in KINDS if k.code not in off]
    if len(left) == 1:
        return "Only %s." % (left[0].label[:1].lower() + left[0].label[1:])
    levels = [name.lower() for lv, name in LEVELS if level_entry(lv) in off]
    kinds = sum(1 for c in off if not c.startswith("level:"))
    parts = []
    if levels:
        parts.append(" and ".join(levels))
    if kinds:
        parts.append("%d kind%s of finding" % (kinds, "" if kinds == 1 else "s"))
    return "Hidden by the filter: %s." % ", ".join(parts) if parts else ""
