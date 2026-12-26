"""Which pages an object opens, and what opens a page: the page names in commands, genie
parameters, the pages' own links and the menus."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Iterable, List, Sequence, Set, Tuple

from ..format import dbfcols
from ..format.fileio import find_ci
from ..infra.paths import path_key
from . import find_replace as FR
from .page_checks import COMMAND_KEYS, input_commands

_STRING = re.compile(r'"((?:\^.|[^"^])*)"')
#: a page's own fields that name no page
_NO_LINK = frozenset(("TITLE", "COMMENT"))
_MENU_LEVELS = tuple("LEVEL%d" % n for n in range(1, 7))


def names_in(text: str) -> List[str]:
    """What can be a page's name in a field: all of it, and each string in its Cicode."""
    return [text.strip(), *_STRING.findall(text)]


def _texts(doc, index: int) -> Iterable[str]:
    o = doc.page.objects[index]
    yield from o.genie_params.values()
    yield from o.substitutions.values()
    given = input_commands(doc, index)
    for fields in (given.get("touch") or {}, *(given.get("keys") or ())):
        for key, text in fields.items():
            if key in COMMAND_KEYS:
                yield text


def opened_pages(doc, roots: Iterable[int]) -> List[Tuple[str, str]]:
    """(name, file) of each page the objects ``roots`` and their members name in a command or
    a genie parameter, of the projects compiled with the document's."""
    from ..io import tagscope
    from ..io.project import chain_page_names

    if not doc.path:
        return []
    named = {
        name.lower(): None
        for root in roots
        for i in doc.page.subtree(root)
        for text in _texts(doc, i)
        for name in names_in(str(text))
        if name
    }
    folder = os.path.dirname(doc.path)
    known = {n.lower(): n for n in chain_page_names(folder)} if named else {}
    out = []
    for name in named:
        if name not in known:
            continue
        files = (find_ci(d, known[name] + ".ctg") for d in tagscope.scope(folder).dirs())
        path = next((f for f in files if f), None)
        if path and path_key(path) != path_key(doc.path):
            out.append((known[name], path))
    return out


@dataclass
class Openers:
    """What opens a page: the other pages that do, and a line for each place."""

    pages: Set[str] = field(default_factory=set)
    menu_items: int = 0
    places: List[str] = field(default_factory=list)


def openers(path: str, dirs: Sequence[str], rows: Sequence[dict]) -> Openers:
    """What opens the page at ``path``: of Find's ``rows`` for its name the commands, genie
    parameters and page links, and the menu items of the projects ``dirs``."""
    name = FR.page_name_of(path).lower()
    out = Openers()
    for r in rows:
        if path_key(r["page"]) == path_key(path) or name not in (n.lower() for n in names_in(r["value"])):
            continue
        if r["scope"] == FR.SCOPE_EXPR and r["key"].upper() not in COMMAND_KEYS:
            continue
        if r["scope"] == FR.SCOPE_PAGE and (r["kind"] == FR.K_ASSOC or r["key"].upper() in _NO_LINK):
            continue
        out.pages.add(path_key(r["page"]))
        out.places.append("%s: %s, %s" % (r["name"], r["object"], r["label"]))
    for d in dirs:
        table = find_ci(d, "pagemenu.dbf")
        t = dbfcols.column_table(table, (*_MENU_LEVELS, "COMMAND", "TARGETPAGE")) if table else None
        if t is None:
            continue
        levels = [t.column(c) for c in _MENU_LEVELS]
        for k, (command, target) in enumerate(zip(t.column("COMMAND"), t.column("TARGETPAGE"))):
            if name in (n.lower() for n in (target, *names_in(command))):
                out.menu_items += 1
                out.places.append("Menu: " + " > ".join(c[k] for c in levels if c[k]))
    out.places = list(dict.fromkeys(out.places))
    return out
