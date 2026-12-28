"""Whose fault a finding is: the page's own, the genie's (its definition has it, at every place
of it) or that of the values one place gives the genie. The Findings panel lists each fault once."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Sequence

from ..format import geometry as G
from ..format import genie_place as GP
from ..format.symbols import reference_from_object
from .genie_uses import expand, spans

#: a finding that depends on a place's values is the genie's when so many of its places have it
GENIES_SHARE = 0.25
#: the kinds a value given to a genie can cause
_BY_VALUE = frozenset(("compile", "tag", "page", "extra_dot", "no_command", "no_expression", "caption_wide"))
#: what makes one name of a field's template: name characters and '%parameter%'
_NAME = re.compile(r"(?:%[^%\s]*%|[\w.\[\]\\?!:-])+")
_STRING = re.compile(r'"([^"]*)"')


def _is_genie(record) -> bool:
    return bool(record.subtype_size & 0x200)


def _definition(record) -> str:
    """'library.element' a placed genie (or template) is made from, '' when it is not named."""
    ref = reference_from_object(record)
    if ref is None or "_compositioncaches" in (ref.library or "").lower():
        return ""  # (a composite genie's cache: its options are the page's)
    return "%s.%s" % (ref.library, ref.element)


def _template(doc) -> str:
    _i, ref = doc.template_reference()
    return "%s.%s" % (ref.library, ref.element) if ref is not None else ""


def placed(doc) -> Dict[str, int]:
    """How many of each genie page ``doc`` has, by its lower-case definition; its template once."""
    names = Counter(_definition(r) for r in doc.parsed.page.objects if _is_genie(r))
    names[_template(doc)] += 1
    return {n.lower(): k for n, k in names.items() if n}


def locate(doc, findings) -> None:
    """Give each finding of ``doc`` its definition (Finding.genie) and what it is there."""
    objs, records = doc.page.objects, doc.parsed.page.objects
    for f in findings:
        if f.index is None or not 0 <= f.index < len(records) or f.genie:
            continue
        genies = [a for a in doc.page.ancestors(f.index) if a < len(records) and _is_genie(records[a])]
        if genies:
            _locate_member(records, f, genies)
        elif objs[f.index].raw.get("_from_template"):
            f.genie, f.fault = _template(doc), f.subject


def _locate_member(records, f, genies: List[int]) -> None:
    """:func:`locate` for finding ``f`` of an object in ``genies`` (nearest first)."""
    try:
        levels = GP.decode(records[f.index]).entries or []
    except Exception:  # noqa: BLE001  # swallow-ok: a record that does not decode has no templates
        levels = []
    text = (levels[0][2].get(f.field) or levels[0][1].get(f.field) or "") if levels else ""
    # the field as each definition around it writes it: the member's own, then with the values the
    # next one gives the genie, ... and last with those of the page
    at, inner = 0, text
    if f.code == "click_covered":
        at = len(genies)  # (by an object of the page or of the genie)
    elif f.code in _BY_VALUE:
        while at < len(genies) and not (_names(text, f.subject) if f.subject else "%" not in text):
            at, inner = at + 1, text
            text = expand(text, levels[at]) if at < len(levels) else text
    f.given = at >= len(genies)
    names = [_definition(records[g]) for g in genies]
    near = next((k for k in range(0 if f.given else at, len(genies)) if names[k]), None)
    if near is None:
        f.given = False
        return
    f.genie, f.place, f.root = names[near], genies[near], genies[-1]
    top = next((n for n in reversed(names) if n), "")
    f.inside = "Genie AN %d %s" % (G.live_an(records[genies[-1]]), top)
    f.fault = f.subject
    if f.given:
        part = _name_template(f, levels)
        if part:
            f.fault = inner = part
            for bag in levels[1 : len(genies)]:
                inner = expand(inner, bag)
        f.input = next((name for _s, _e, name in spans(inner) if name.lower() != "an"), "")


def _names(text: str, name: str) -> bool:
    """A field's ``text`` holds ``name`` itself: '?Equip?.' is not in '?Equip?.%Item%', whose
    input gives the rest."""
    goes_on = "(?!%)" if name.endswith(".") else ""
    return re.search(re.escape(name) + goes_on, text, re.IGNORECASE) is not None


def _name_template(f, levels) -> str:
    """How the definition writes the name finding ``f`` is about ('%Pump%_CMD'), '' when it is
    not one name there."""
    text = (levels[0][2].get(f.field) or "") if levels else ""
    for part in [*_NAME.findall(text), *_STRING.findall(text)]:
        whole = part
        for bag in levels[1:]:
            whole = expand(whole, bag)
        if whole.strip().lower() == f.subject.lower():
            return part
    return ""


@dataclass
class Group:
    """Rows that are one fault. ``kind``: 'genie' (of its definition), 'place' (the values one
    place gives the genie), or '' (one row, the page's own)."""

    kind: str
    rows: list = field(default_factory=list)
    #: at how many places of the genie, of how many there are
    places: int = 0
    placed: int = 0

    @property
    def key(self) -> tuple:
        """The same fault after another check."""
        r = self.rows[0]
        if self.kind == "genie":
            return ("genie", r.genie.lower(), r.code, (r.fault or r.field).lower())
        return ("place", r.tip, r.root, r.code)


def group(rows: Sequence, counts: Dict[str, int]) -> List[Group]:
    """``rows`` (findings.Row) as faults: the page's own and those of a place's values in their
    order, then the genies', the one with the most places first. ``counts``: :func:`placed` of
    the pages checked."""
    faults: Dict[tuple, Group] = {}
    for r in rows:
        if r.genie:
            g = Group("genie", [r])
            faults.setdefault(g.key, Group("genie")).rows.append(r)
    own: Dict[object, Group] = {}
    taken = set()
    for g in faults.values():
        g.places = len({(r.tip, r.spot) for r in g.rows})
        g.placed = max(g.places, counts.get(g.rows[0].genie.lower(), 0))
        if any(not r.given for r in g.rows) or (g.places > 1 and g.places >= GENIES_SHARE * g.placed):
            taken.update(id(r) for r in g.rows)
        else:
            g.kind = ""
    for r in rows:
        if id(r) in taken:
            continue
        if r.genie:
            g = Group("place", [r])
            own.setdefault(g.key, Group("place")).rows.append(r)
        else:
            own[id(r)] = Group("", [r])
    for g in own.values():
        if len(g.rows) == 1:
            g.kind = ""
    genies = sorted((g for g in faults.values() if g.kind), key=lambda g: (-g.places, g.key))
    return [*own.values(), *genies]
