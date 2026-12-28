"""Where a page uses a tag: every expression and command field that names it, and whether
the field reads it or writes it (the Tags panel's On This Page list and the canvas marks).

A command writes a tag it assigns (``Tag = 1``), toggles (``Toggle(Tag)``) or names to
TagWrite; a slider reads and writes its tag; everything else reads. Names are matched as the
compiler reads them (case does not count); ``Pump1.Value`` is a use of ``Pump1``, and a tag's
``Equipment.Item`` is the tag."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .. import cicode_lex as L
from ..format import codes as _codes
from . import find_replace as FR
from . import genie_uses as GU
from . import page_checks as PC

READS, WRITES, BOTH, MAY = "reads", "writes", "reads and writes", "may use"

#: the functions that write the tag they are given (as a name or as a string)
WRITE_FUNCTIONS = frozenset(("toggle", "tagwrite", "tagwriteex", "tagwriteintarray", "tagwriteeventque"))
#: the functions that take a tag's name as a string (the first argument)
NAME_FUNCTIONS = WRITE_FUNCTIONS | frozenset(
    ("tagread", "tagreadex", "taggetproperty", "tagsubscribe", "tagsetoverride", "tagresolve", "taginfo")
)
#: the page's own properties that are commands
_PAGE_COMMANDS = ("ENTRY_FUNC", "EXIT_FUNC", "BGND_FUNC", "READY_FUNC", "ACT_FUNC", "DEACT_FUNC")
_ASSOCIATION = re.compile(r"\?[^?\"]*\?")
#: a name with a part that is known when the page runs ('?Equip?.Speed')
_RUN_TIME = re.compile(r"[\w.]*(?:\?[^?\"]*\?[\w.]*)+")
#: a string, and whether another text is put before or after it
_STRING = re.compile(r'(\+\s*)?"([^"]*)"(\s*\+)?')
#: fewer known characters than this say nothing of the tag
MIN_KNOWN = 3
SLIDER_KEYS = frozenset(("MVXSL", "MVYSL", "ROTSL"))
#: the keywords a statement starts after
_STATEMENT_WORDS = frozenset(("then", "else", "do"))


@dataclass(frozen=True)
class TagUse:
    """One field that uses a tag: its object (a touch or keyboard command's object for one of
    those), the field's key and label, reads or writes, and the field's text."""

    index: int
    key: str
    label: str
    access: str
    text: str


def names_in(text: str, command: bool) -> List[Tuple[str, bool]]:
    """(name, written) of each tag name ``text`` uses."""
    return [(text[a:b], written) for a, b, written in name_spans(text, command)]


def name_spans(text: str, command: bool = False) -> List[Tuple[int, int, bool]]:
    """(start, end, written) of each tag name ``text`` uses."""
    toks = [t for t in L.tokenize(text) if t.kind != L.COMMENT]
    out: List[Tuple[int, int, bool]] = []
    for k, t in enumerate(toks):
        word = text[t.start : t.end]
        prev = toks[k - 1] if k > 0 else None
        nxt = toks[k + 1] if k + 1 < len(toks) else None
        if t.kind == L.NAME:
            written = False
            if command and nxt is not None and nxt.kind == L.OPERATOR and text[nxt.start : nxt.end] == "=":
                start = prev is None or (
                    (prev.kind == L.PUNCT and text[prev.start : prev.end] == ";")
                    or (prev.kind == L.KEYWORD and text[prev.start : prev.end].lower() in _STATEMENT_WORDS)
                )
                written = start
            call = _call_of(text, toks, k)
            if call in WRITE_FUNCTIONS:
                written = True
            out.append((t.start, t.end, written))
        elif t.kind == L.STRING:
            call = _call_of(text, toks, k)
            if call in NAME_FUNCTIONS and prev is not None and text[prev.start : prev.end] == "(":
                inner = word[1:-1] if len(word) >= 2 and word.endswith('"') else word[1:]
                if inner and '"' not in inner:
                    out.append((t.start + 1, t.start + 1 + len(inner), call in WRITE_FUNCTIONS))
    return out


def input_tags(use, value: str) -> List[str]:
    """The tags a genie input's ``value`` names, by what the genie does with it (``use``, a
    genie_uses.ParamUses): the names in an expression, the names it makes a part of."""
    if use is None or use.role in (GU.ROLE_TEXT, GU.ROLE_OTHER):
        return []
    names = use.names(value)
    if use.role in (GU.ROLE_COMMAND, GU.ROLE_EXPRESSION):
        names += [n for n, _w in names_in(value, use.role == GU.ROLE_COMMAND)]
    return list(dict.fromkeys(names))


def _call_of(text: str, toks, k: int) -> str:
    """The function (lower case) whose first argument token ``k`` is, or ''."""
    if k >= 2 and text[toks[k - 1].start : toks[k - 1].end] == "(" and toks[k - 2].kind == L.FUNCTION:
        return text[toks[k - 2].start : toks[k - 2].end].lower()
    return ""


class PageTagUses:
    """The tag uses of one document. ``tags`` (io.project.TagIndex): a tag and its Equip.Item
    are one; without it a name counts for itself and each dotted prefix."""

    def __init__(self, doc, tags=None):
        self.doc = doc
        self._tags = tags if tags is not None and not tags.empty() else None
        self._index: Dict[str, List[TagUse]] = {}
        self._keys_of: Dict[str, tuple] = {}
        #: a whole text a function or another page is given -> its uses
        self._given: Dict[str, List[TagUse]] = {}
        #: (what is known of a name made when the page runs, its use)
        self._made: List[Tuple[re.Pattern, TagUse]] = []
        #: the fields that get their whole tag when the page runs
        self.open_fields = 0
        self._build()

    def _build(self) -> None:
        doc = self.doc
        objs = doc.page.objects
        recs = doc.parsed.page.objects
        for f in PC.expression_fields(doc):
            target = f.index
            if recs[f.index].type_code in _codes.INPUT_TCS and objs[f.index].parent is not None:
                target = objs[f.index].parent
            self._add(
                target, f.key, _label(PC.object_label(doc, target), f.label), f.kind == "command", f.text
            )
        rec, keys = FR.page_rows(doc)
        for col in _PAGE_COMMANDS:
            text = str((rec or {}).get(col) or "").strip()
            if text:
                self._add(-1, col, _label("Page", FR.PAGE_COLUMN_NAMES[col]), True, text)
        for row in keys or ():
            text = str(row.get("CMD") or "").strip()
            if text:
                seq = str(row.get("KEY_SEQ") or "").strip()
                self._add(-1, "CMD", "Page: keyboard command %s" % seq, True, text)
        # what a page opened from here is given
        fields = FR.page_fields(doc)
        for e in fields.entries:
            for _scope, kind, key, value, label in fields.fields(e, with_text=False):
                if kind == FR.K_META:
                    what = _label(PC.object_label(doc, e.index), label)
                    self._give(value, TagUse(e.index, key, what, MAY, value))
        for name, *parts in fields.associations():
            for value in parts[:2]:
                self._give(value, TagUse(-1, name, "Page: association %s" % name, MAY, value))

    def _give(self, value: str, use: TagUse) -> None:
        if value.strip():
            self._given.setdefault(value.strip().lower(), []).append(use)

    def _add(self, target: int, key: str, label: str, command: bool, text: str) -> None:
        seen: Dict[str, bool] = {}
        for name, written in names_in(text, command):
            for k in self._keys(name.lower()):
                seen[k] = seen.get(k, False) or written
        for k, written in seen.items():
            access = BOTH if key.upper() in SLIDER_KEYS else WRITES if written else READS
            self._index.setdefault(k, []).append(TagUse(target, key, label, access, text))
        use = TagUse(target, key, label, MAY, text)
        whole = False
        for m in _RUN_TIME.finditer(text):
            known = _ASSOCIATION.split(m.group())
            if len("".join(known)) < MIN_KNOWN:
                whole = True
            else:
                self._made.append((_known(*known), use))
        self.open_fields += whole
        for before, value, after in _STRING.findall(text):
            if "?" in value or len(value) < MIN_KNOWN:
                continue
            if before or after:
                self._made.append((_known(*[""] * bool(before), value, *[""] * bool(after)), use))
            else:
                self._give(value, use)

    def _keys(self, low: str) -> tuple:
        got = self._keys_of.get(low)
        if got is None:
            tag = self._tags.tag_of(low).lower() if self._tags is not None else ""
            parts = low.split(".")
            got = (tag,) if tag else tuple(".".join(parts[:n]) for n in range(len(parts), 0, -1))
            self._keys_of[low] = got
        return got

    def uses(self, tag: str) -> List[TagUse]:
        """The fields that use ``tag``, in page order, then the ones that may use it: they put
        its name together when the page runs, or give another page its equipment."""
        low = str(tag or "").strip().lower()
        if not low:
            return []
        out = list(self._index.get(self._keys(low)[0], ()))
        names = [low]
        if self._tags is not None:
            names += [n for n in self._tags.both_names(low) if n]
            names += [n.rpartition(".")[0] for n in names[2:]]
        may = [u for n in names for u in self._given.get(n.lower(), ())]
        may += [use for known, use in self._made if any(known.fullmatch(n) for n in names)]
        seen = {(u.index, u.key, u.text) for u in out}
        for u in sorted(may, key=lambda u: u.index):
            if (u.index, u.key, u.text) not in seen:
                seen.add((u.index, u.key, u.text))
                out.append(u)
        return out


def _label(what: str, field: str) -> str:
    field = field.rsplit(" (", 1)[0] if field.endswith(")") else field
    return "%s: %s" % (what, field[:1].lower() + field[1:])


def _known(*parts: str) -> re.Pattern:
    """A name that has ``parts`` in it, with anything between them."""
    return re.compile(".*".join(re.escape(p) for p in parts), re.IGNORECASE)


def count_text(uses: List[TagUse]) -> str:
    """'3 reads, 1 write' of ``uses`` ('' = none)."""
    r = sum(1 for u in uses if u.access in (READS, BOTH))
    w = sum(1 for u in uses if u.access in (WRITES, BOTH))
    may = sum(1 for u in uses if u.access == MAY)
    parts = []
    if r:
        parts.append("%d read%s" % (r, "" if r == 1 else "s"))
    if w:
        parts.append("%d write%s" % (w, "" if w == 1 else "s"))
    if may:
        parts.append("%d maybe" % may)
    return ", ".join(parts)
