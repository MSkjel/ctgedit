"""Find in a project beside its pages: the rows of its tables that name the text (alarms,
trends, menus ...) and the lines of its Cicode files. They are changed in Plant SCADA Studio."""

from __future__ import annotations

import os
from typing import Iterator, List, Sequence, Tuple

from ..format.dbf import Dbf
from ..format.fileio import find_ci
from ..format.textcodec import dec
from . import field_template as FT
from . import find_replace as FR

REASON = "Change it in Plant SCADA Studio."
#: a row's kind (find_replace has the pages')
K_TABLE, K_CICODE = "table", "cicode"
#: at most this many rows are listed
MAX_ROWS = 1000

_CALLS = {"EXPR": "Expression", "TRIG": "Trigger", "EQUIP": "Equipment"}
_ALARM = {
    "VAR": "Variable tag",
    "VAR_A": "Var Tag A",
    "VAR_B": "Var Tag B",
    "VAR_C": "Var Tag C",
    "EXPR": "Expression",
    "SETPOINT": "Setpoint",
    "HIGHHIGH": "High high",
    "HIGH": "High",
    "LOW": "Low",
    "LOWLOW": "Low low",
    "DEVIATION": "Deviation",
    "RATE": "Rate",
    "DEADBAND": "Deadband",
    "ONFUNC": "On function",
    "OFFFUNC": "Off function",
    "HELP": "Help",
    "EQUIP": "Equipment",
}
#: {table: (what a row is, the columns that name it, {column that names other things: label})}
TABLES = {
    **{
        "%s.dbf" % t: ("Alarm", ("TAG", "NAME"), _ALARM)
        for t in ("digalm", "anaalm", "advalm", "hresalm", "tsdig", "tsana", "argdig", "argana", "dbptalm")
    },
    "category.dbf": (
        "Alarm category",
        ("CATEGORY",),
        {"ACTION": "On action", "OFF_ACTION": "Off action", "ACK_ACTION": "Acknowledge action"},
    ),
    "trend.dbf": ("Trend", ("NAME",), _CALLS),
    "spc.dbf": ("SPC trend", ("NAME",), _CALLS),
    "accums.dbf": (
        "Accumulator",
        ("NAME",),
        {
            "TRIGGER": "Trigger",
            "VALUE": "Value",
            "RUNNING": "Running",
            "STARTS": "Starts",
            "INTEGRATE": "Totaliser",
            "EQUIP": "Equipment",
        },
    ),
    "events.dbf": ("Event", ("NAME",), {"TRIG": "Trigger", "EVENT": "Action"}),
    "reports.dbf": ("Report", ("NAME",), {"TRIG": "Trigger", "REPORT": "Report format file"}),
    "devices.dbf": ("Device", ("NAME",), {"FORMAT": "Format", "FILENAME": "File name"}),
    "labels.dbf": ("Label", ("NAME",), {"EXPR": "Expression"}),
    "keyboard.dbf": ("Keyboard command", ("KEY_SEQ",), {"CMD": "Command", "MSG_LOG": "Log message"}),
    "roles.dbf": ("Role", ("NAME",), {"ENTRY_FUNC": "Entry command", "EXIT_FUNC": "Exit command"}),
    "eqstate.dbf": (
        "Equipment state",
        ("EQUIPMENT", "NAME"),
        {"ENTRY": "Entry action", "REPEAT": "Repeat action"},
    ),
    "equip.dbf": ("Equipment", ("NAME",), {"PAGE": "Page", "HELP": "Help", "CONTENT": "Content"}),
    "pagemenu.dbf": (
        "Menu",
        ("PAGE", "LEVEL1", "LEVEL2", "LEVEL3", "LEVEL4", "LEVEL5", "LEVEL6"),
        {
            "PAGE": "Page",
            "COMMAND": "Command",
            "TARGETPAGE": "Target page",
            "HIDDEN": "Hidden when",
            "DISABLED": "Disabled when",
            "CHECKED": "Checked when",
            "EQUIP": "Equipment",
        },
    ),
}
#: the columns that hold a name, not Cicode
_NAMES = frozenset(("PAGE", "TARGETPAGE", "EQUIP", "HELP", "CONTENT", "REPORT", "FILENAME"))


def files_of(folder: str, opts: FR.FindOptions) -> List[str]:
    """The tables and Cicode files of the project ``folder`` that ``opts`` search: none when
    they look in chosen pages, objects or genies."""
    if not opts.text or opts.conditions or any(f.on for f in (opts.pages, opts.genies, opts.objects)):
        return []
    tables = [p for p in (find_ci(folder, t) for t in TABLES) if p]
    try:
        cicode = sorted(n for n in os.listdir(folder) if n.lower().endswith(".ci"))
    except OSError:
        cicode = []
    return tables + [os.path.join(folder, n) for n in cicode]


def rows_in(path: str, opts: FR.FindOptions) -> Iterator[dict]:
    """The rows (as find_index.rows_of makes a page's) of the matches in one of
    :func:`files_of`."""
    needles = FR.PagePrefilter(opts).needles
    opts = FR.filled(opts, FT.Context())  # (a row is of no genie)
    if opts is None:
        return
    matches = FR.field_test(opts)
    found = _cicode if path.lower().endswith(".ci") else _table
    for what, name, col, label, value, kind in found(path, opts, needles, matches):
        if opts.fields.allows((col, label)):
            yield {
                "page": path,
                "name": what,
                "index": -1,
                "object": name,
                "scope": FR.SCOPE_NAME if col in _NAMES else FR.SCOPE_EXPR,
                "kind": kind,
                "key": col,
                "value": value,
                "label": label,
                "reason": REASON,
            }


def _table(path: str, opts, needles: Sequence[bytes], matches) -> Iterator[Tuple[str, ...]]:
    what, named, columns = TABLES[os.path.basename(path).lower()]
    with Dbf(path, writable=False) as t:
        cols = [
            (c, label)
            for c, label in columns.items()
            if c in t.fmap and (FR.SCOPE_NAME if c in _NAMES else FR.SCOPE_EXPR) in opts.scopes
        ]
        if not cols:
            return
        t.fh.seek(t.hlen)
        data = t.fh.read()
        for n in _records(data, t.rlen, needles):
            rec = data[n * t.rlen : (n + 1) * t.rlen]
            if rec[:1] == b"*":
                continue
            for c, label in cols:
                value = t.field(rec, c).strip()
                if value and matches(value):
                    names = (t.field(rec, k).strip() for k in named if k in t.fmap)
                    name = " > ".join(dict.fromkeys(v for v in names if v))
                    yield what, name, c, label, value, K_TABLE


def _records(data: bytes, size: int, needles: Sequence[bytes]) -> Iterator[int]:
    """The numbers of the records of ``data`` that hold one of ``needles`` (none: all)."""
    count = len(data) // size if size else 0
    if not needles:
        yield from range(count)
        return
    low, end = data.lower(), count * size
    at = [low.find(n) for n in needles]
    while here := [a for a in at if 0 <= a < end]:
        n = min(here) // size
        yield n
        after = (n + 1) * size
        at = [low.find(needle, after) if 0 <= a < after else a for needle, a in zip(needles, at)]


def _cicode(path: str, opts, needles: Sequence[bytes], matches) -> Iterator[Tuple[str, ...]]:
    if FR.SCOPE_EXPR not in opts.scopes:
        return
    with open(path, "rb") as fh:
        data = fh.read()
    if needles and not any(n in data.lower() for n in needles):
        return
    for n, line in enumerate(data.split(b"\n"), 1):
        text = dec(line).strip()
        if text and matches(text):
            yield os.path.basename(path), "Line %d" % n, "", "Cicode", text, K_CICODE


def counted(hits) -> str:
    """'2 uses in the project's tables, 1 in its Cicode files' of ``hits`` ('' = none)."""
    tables = sum(1 for h in hits if h.kind == K_TABLE)
    cicode = sum(1 for h in hits if h.kind == K_CICODE)
    parts = []
    for n, where in ((tables, "tables"), (cicode, "Cicode files")):
        if n:
            more = " or more" if tables + cicode >= MAX_ROWS else ""
            parts.append("%d%s use%s in the project's %s" % (n, more, "" if n == 1 else "s", where))
    return " and ".join(parts)
