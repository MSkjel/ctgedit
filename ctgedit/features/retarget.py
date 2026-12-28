"""Retarget Page: every tag, genie input, label and object name of a page (or of some of its objects) in
one table, old and new, applied by Find and Replace's engine as one undo step."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence

from . import find_replace as FR
from . import page_checks as PC
from . import tag_uses as TU

TAG, INPUT, LABEL, NAME = "tag", "input", "label", "name"
KIND_NAMES = {TAG: "Tag", INPUT: "Genie input", LABEL: "Label", NAME: "Object name"}
#: how each kind is replaced: (Find's scopes, how it matches)
_FIND = {
    TAG: ({FR.SCOPE_EXPR, FR.SCOPE_PAGE}, FR.MATCH_WORD),
    LABEL: ({FR.SCOPE_TEXT, FR.SCOPE_NAME, FR.SCOPE_PAGE}, FR.MATCH_WHOLE),
    NAME: ({FR.SCOPE_NAME}, FR.MATCH_WHOLE),
    INPUT: ({FR.SCOPE_PARAM}, FR.MATCH_WHOLE),
}
#: the page's own columns that are text; the others are Cicode or page names
_PAGE_LABELS = frozenset(("TITLE", "COMMENT"))
_PAGE_COMMANDS = frozenset(("ENTRY_FUNC", "EXIT_FUNC", "BGND_FUNC", "READY_FUNC", "ACT_FUNC", "DEACT_FUNC"))

_PART = re.compile(r"[^\W\d_]+|\d+|[^\w\s.-]+")


def _key(kind: str, text: str) -> str:
    """What tells a text of ``kind`` from another: a tag's name has no case."""
    return text.lower() if kind == TAG else text


@dataclass
class Row:
    """One text of the page and what it becomes."""

    kind: str
    old: str
    new: str = ""
    count: int = 0  # how many fields have it
    objects: List[int] = field(default_factory=list)
    uses: List[object] = field(default_factory=list)  # an input's: the names the genies make of it
    done: bool = False

    @property
    def changed(self) -> bool:
        return self.new != self.old


class Retarget:
    """The rows of a page and their edit. ``indices``: only those objects (and theirs)."""

    def __init__(
        self,
        doc,
        indices: Optional[Iterable[int]] = None,
        *,
        break_lock: bool = False,
        template_editable: bool = False,
    ):
        self.doc = doc
        self.only = None if indices is None else set(indices)
        self._flags = {
            "break_lock": break_lock,
            "template_editable": template_editable,
            "inside_templates": template_editable,
        }
        self.rows: List[Row] = self._read()
        self._no_tags = doc.tag_index().empty()  # (no tag list: nothing is unknown)

    # -- reading ---------------------------------------------------------------------------
    def _takes(self, e) -> bool:
        """The fields of ``e`` (find_replace.ObjectEntry) can be changed here."""
        if e.template and not self._flags["template_editable"]:
            return False
        if e.locked and not self._flags["break_lock"]:
            return False
        return self.only is None or e.index in self.only or any(a in self.only for a in e.anc)

    def _read(self) -> List[Row]:
        rows: Dict[tuple, Row] = {}

        def add(kind: str, text: str, index: int) -> Row:
            row = rows.setdefault((kind, _key(kind, text)), Row(kind, text, text))
            row.count += 1
            if index >= 0 and index not in row.objects:
                row.objects.append(index)
            return row

        def add_tags(text: str, command: bool, index: int) -> None:
            for low, name in {n.lower(): n for n, _w in TU.names_in(text, command)}.items():
                add(TAG, name, index)

        pf = FR.page_fields(self.doc)
        for e in pf.entries:
            if not self._takes(e):
                continue
            if e.root and not pf.composite(e.index):
                uses = self.doc.genie_param_uses(e.index) or {}
                for name, value in pf.params(e.index).items():
                    if value.strip():
                        row = add(INPUT, value, e.index)
                        if name.lower() in uses:
                            row.uses.append(uses[name.lower()])
            if e.outer is not None or e.inside:
                continue  # (its genie's inputs, or the library's)
            for scope, kind, key, value, _label in pf.fields(e):
                up = key.upper()
                if scope == FR.SCOPE_EXPR and (up in PC.EXPRESSION_KEYS or up in PC.COMMAND_KEYS):
                    add_tags(value, up in PC.COMMAND_KEYS, e.index)
                elif scope == FR.SCOPE_TEXT or (scope == FR.SCOPE_NAME and kind != FR.K_META):
                    if any(c.isalnum() for c in value):  # (not a number's '###.#')
                        add(NAME if kind == FR.K_NAME else LABEL, value, e.index)
        if self.only is None:
            record, keys = FR.page_rows(self.doc)
            for col in FR.PAGE_COLUMNS:
                value = ((record or {}).get(col) or "").rstrip()
                if value and col in _PAGE_LABELS:
                    add(LABEL, value, -1)
                elif value and col in _PAGE_COMMANDS:
                    add_tags(value, True, -1)
            for key in keys:
                add_tags(key.get("CMD") or "", True, -1)
        order = {TAG: 0, INPUT: 1, LABEL: 2, NAME: 3}
        return sorted(rows.values(), key=lambda r: (order[r.kind], _natural(r.old)))

    def unknown(self, row: Row) -> List[str]:
        """The tags ``row``'s new text names that the page's project does not have."""
        names: List[str] = []
        if row.kind == TAG:
            names = [row.new]
        elif row.kind == INPUT:
            names = [n for use in row.uses for n in TU.input_tags(use, row.new)]
        if self._no_tags:
            return []
        return [n for n in dict.fromkeys(names) if self.doc.tag_entry(n) is None]

    # -- the edit --------------------------------------------------------------------------
    def fill(self, find: str, replacement: str) -> int:
        """The new texts with ``find`` replaced (:func:`loose_replace`); how many changed."""
        n = 0
        for row in self.rows:
            new = loose_replace(row.new, find, replacement)
            if new != row.new:
                row.new, n = new, n + 1
        return n

    def problem(self) -> str:
        """Why the table cannot be applied ('' = it can)."""
        from ..editing import UnencodableTextError, guard_text

        for row in self.rows:
            if row.changed:
                try:
                    guard_text(row.new)
                except UnencodableTextError as exc:
                    return str(exc)
        return ""

    def apply(self) -> FR.ReplaceReport:
        """Write the changed rows as one undo step; each row says whether it was."""
        rep = FR.ReplaceReport()
        with self.doc.batch("retarget page"):
            # (the inputs last: a genie composed again may move the records after it)
            for kind in (TAG, LABEL, NAME, INPUT):
                rep.add(self._apply(kind))
        left = {(r.kind, _key(r.kind, r.old)) for r in self._read()}
        put = {(r.kind, _key(r.kind, r.new)) for r in self.rows if r.changed}
        for r in self.rows:
            key = (r.kind, _key(r.kind, r.old))
            r.done = r.changed and (key not in left or key in put)  # (still there: refused)
        return rep

    def _apply(self, kind: str) -> FR.ReplaceReport:
        rows = {_key(kind, r.old): r for r in self.rows if r.kind == kind and r.changed}
        if not rows:
            return FR.ReplaceReport()
        scopes, match = _FIND[kind]
        # (the longest first: a tag before the tag its name begins with)
        text = "|".join(re.escape(old) for old in sorted(rows, key=len, reverse=True))
        opts = FR.FindOptions(text, frozenset(scopes), match, regex=True, inside_genies=False, **self._flags)

        def new_text(m) -> str:
            row = rows.get(_key(kind, m.group(0)))
            if kind == TAG and m.span() not in {(a, b) for a, b, _w in TU.name_spans(m.string)}:
                row = None  # (a part of a longer name, a function, a text: not what the row lists)
            return m.group(0) if row is None else row.new

        pf = FR.page_fields(self.doc)
        takes = {e.index for e in pf.entries if self._takes(e)}
        hits = [h for h in FR.find_hits(self.doc, opts) if self._wanted(h, kind, takes)]
        return FR.replace_hits(self.doc, hits, opts, new_text, label="retarget page", fresh=True)

    def _wanted(self, h: FR.Hit, kind: str, takes: set) -> bool:
        key = h.key.upper()
        if h.index < 0:
            if self.only is not None:
                return False
            if h.kind == FR.K_PAGEREC:
                return key in (_PAGE_LABELS if kind == LABEL else _PAGE_COMMANDS)
            return h.kind == FR.K_PAGEKEY and key == "CMD" and kind == TAG
        if h.index not in takes or h.kind == FR.K_META:
            return False
        if kind == TAG:
            return key in PC.EXPRESSION_KEYS or key in PC.COMMAND_KEYS
        return kind == INPUT or (h.kind == FR.K_NAME) == (kind == NAME)


def _natural(text: str) -> list:
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.findall(r"\d+|\D+", text.lower())]


def loose_replace(text: str, find: str, replacement: str) -> str:
    """``text`` with ``find`` replaced, also where it is written with other separators ('-',
    '_', '.', a space or none): P101 to P102 turns 'P-101' into 'P-102'. A number is matched
    whole (P10 is not in P101)."""
    parts = _PART.findall(find)
    if not parts:
        return text.replace(find, replacement) if find else text
    new_parts = _PART.findall(replacement)
    body = r"([-_. ]?)".join(re.escape(p) for p in parts)
    pattern = "%s%s%s" % (
        r"(?<!\d)" if parts[0].isdigit() else "",
        body,
        r"(?!\d)" if parts[-1].isdigit() else "",
    )

    def one(m) -> str:
        if m.group(0) == find or len(new_parts) != len(parts):
            return replacement
        found = _parts_of(m)
        out: Sequence[str] = [
            was if new == part else new for was, part, new in zip(found, parts, new_parts)
        ]  # (a part that stays keeps its case: 'Pump 101' to 'Pump 102')
        seps = list(m.groups()) + [""]
        return "".join(p + s for p, s in zip(out, seps))

    def _parts_of(m) -> List[str]:
        got, at = [], m.start()
        for k in range(len(parts)):
            end = m.start(k + 1) if k + 1 < len(parts) else m.end()
            got.append(m.string[at:end])
            at = m.end(k + 1) if k + 1 < len(parts) else end
        return got

    return re.sub(pattern, one, text, flags=re.IGNORECASE)
