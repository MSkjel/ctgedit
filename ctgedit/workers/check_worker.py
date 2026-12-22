"""Check Project and Replace References in a helper process."""

from __future__ import annotations

#: the registered pages of the projects (folders), in project then name order
from .batchjob import TABLE_ERRORS, table_problem
from .batchjob import project_pages as pages_of

import os
from typing import List

#: the request / answer format (both sides check it)
FORMAT = "ctgedit-check/1"
#: at most this many rows come back (the answer says when there were more)
MAX_ROWS = 20000
#: the Cicode of the project tables checked with the pages: {table: columns}
TABLE_CICODE = {
    "pages.dbf": ("ENTRY_FUNC", "EXIT_FUNC", "BGND_FUNC", "READY_FUNC", "ACT_FUNC", "DEACT_FUNC"),
    "pagemenu.dbf": ("COMMAND",),
    "keyboard.dbf": ("CMD",),
}


def _row(path: str, ans: List[int], f) -> dict:
    """A finding's row; ``ans``: the AN of each object of the page."""
    an, an_at, an_count = -1, 0, 0
    if f.index is not None and 0 <= f.index < len(ans):
        an = ans[f.index]
        # (a record and its part can share an AN: Go To finds the object by both)
        an_at, an_count = ans[: f.index].count(an), ans.count(an)
    return {
        "page": path,
        "name": os.path.splitext(os.path.basename(path))[0],
        "project": os.path.basename(os.path.dirname(path)),
        "index": -1 if f.index is None else f.index,
        "an": an,
        "an_at": an_at,
        "an_count": an_count,
        "object": f.label or ("Page" if f.index is None else ""),
        "level": f.level,
        "code": f.code,
        "message": f.message,
        "field": f.field,
        "subject": f.subject,
        "column": f.column,
    }


def page_rows(doc, findings) -> List[dict]:
    """The rows of ``findings`` (page_checks.Finding) of page ``doc``."""
    from ..format import geometry as G

    ans = [G.live_an(o) for o in doc.parsed.page.objects] if findings else []
    return [_row(doc.path, ans, f) for f in findings]


def _table_labels(table: str, row: dict, col: str):
    """(name, object, field label) a table value is listed under."""
    from ..features.find_replace import PAGE_COLUMN_NAMES
    from ..io.project import MENU_LEVELS

    if table == "pages.dbf":
        return row.get("NAME", "").strip(), "Page Properties", PAGE_COLUMN_NAMES.get(col, col)
    if table == "pagemenu.dbf":
        path = ".".join(v for v in (row.get(c, "").strip() for c in MENU_LEVELS) if v)
        return "Menu %s" % row.get("PAGE", "").strip(), path, "Command"
    return "Keyboard commands", "Key %s" % row.get("KEY_SEQ", "").strip(), "Command"


def table_fields(project_dir: str, failed: List[str]) -> List[dict]:
    """The Cicode in ``project_dir``'s tables (TABLE_CICODE), one dict per value: table, record,
    field, text, name, object, label. A table that cannot be read is named in ``failed``."""
    from ..format.dbf import Dbf
    from ..format.fileio import find_ci

    out = []
    for table, cols in TABLE_CICODE.items():
        path = find_ci(project_dir, table)
        if path is None:
            continue
        try:
            with Dbf(path, writable=False) as d:
                use = [c for c in cols if c in d.fmap]
                for i in range(d.nrec):
                    r = d.read(i)
                    if r[:1] == b"*":
                        continue
                    for c in use:
                        text = d.field(r, c)
                        if text.strip():
                            name, obj, label = _table_labels(table, d.decode(r), c)
                            out.append(
                                {
                                    "table": path,
                                    "record": i,
                                    "field": c,
                                    "text": text,
                                    "name": name,
                                    "object": obj,
                                    "label": label,
                                }
                            )
        except TABLE_ERRORS as e:
            why = table_problem(path, e)
            if why.lower() not in [
                f.lower() for f in failed
            ]:  # (pages.DBF: the list of the pages read it too)
                failed.append(why)
    return out


def table_rows(project_dir: str, f: dict, result: dict) -> List[dict]:
    """check_worker rows of one engine check of table value ``f`` (table_fields)."""
    base = {
        "page": f["table"],
        "name": f["name"],
        "project": os.path.basename(project_dir),
        "index": -1,
        "an": -1,
        "object": f["object"],
        "field": f["field"],
        "table": f["table"],
        "record": f["record"],
    }
    rows = []
    for w in result.get("warnings") or ():
        rows.append(
            dict(
                base,
                level="warning",
                code=str(w.get("kind") or "compile"),
                message="%s: %s" % (f["label"], w.get("message") or ""),
                subject=str(w.get("name") or ""),
                line=int(w.get("line") or 0),
                column=int(w.get("column") or 0),
            )
        )
    for e in result.get("errors") or ():
        line, col = int(e.get("line") or 0), int(e.get("column") or 0)
        where = " at line %d, column %d" % (line, col) if line and col else ""
        rows.append(
            dict(
                base,
                level="error",
                code="compile",
                message="%s does not compile%s: %s"
                % (f["label"], where, e.get("message") or e.get("name") or ""),
                subject="",
                line=0,
                column=0,
            )
        )
    return rows


def function_rows(project_dir: str, result: dict) -> List[dict]:
    """check_worker rows of the engine's check of the project's Cicode files
    (ctsim/checkFunctions)."""
    rows = []
    for level, problems in (("warning", result.get("warnings") or ()), ("error", result.get("errors") or ())):
        for w in problems:
            path, line = str(w.get("file") or ""), int(w.get("line") or 0)
            where = "%s, line %d" % (w["function"], line) if w.get("function") else "Line %d" % line
            rows.append(
                {
                    "page": path,
                    "name": os.path.basename(path),
                    "project": str(w.get("project") or os.path.basename(project_dir)),
                    "index": -1,
                    "an": -1,
                    "object": where if line else "",
                    "level": level,
                    "code": str(w.get("kind") or "compile") if level == "warning" else "compile",
                    "message": str(w.get("message") or w.get("name") or ""),
                    "field": "",
                    "subject": str(w.get("name") or "") if level == "warning" else "",
                    "line": line,
                    "column": int(w.get("column") or 0),
                    "file": path,
                }
            )
    return rows


def _folder(d: str) -> str:
    return os.path.normcase(os.path.abspath(d))


def check(req: dict, progress=None, skip_now=None) -> dict:
    """The findings of every page of ``req['projects']``: Check Page's checks, then the engine's
    check of each expression and command, of the projects' table Cicode and of their Cicode
    files (``req['engine']``: the simulator, '' = bundled). With ``req['part']`` [k, n] it
    checks the k-th of n runs of pages in a row, and part 0 the tables and functions
    (:func:`merge` puts the parts together); each row has its page's place in '_i'. The pages
    come project by project, so a helper runs one simulator at a time: it stops a project's
    when it moves to the next."""
    from ..editing import EditableDocument
    from ..features import page_checks as PC
    from ..sim import client as C
    from ..sim.checks import CHECK_TIMEOUT_S, check_field, check_text

    from ..features import check_kinds as CK

    # (the kinds and levels the filter turns off: their checks skipped, their rows left out)
    off = CK.normalise(req.get("off"))
    failed: List[str] = []
    pages = pages_of(req["projects"], failed)
    k, n = req.get("part") or (0, 1)
    k, n = int(k), max(1, int(n))
    mine = list(range(len(pages) * k // n, len(pages) * (k + 1) // n))
    ans: dict = {
        "format": FORMAT,
        "rows": [],
        "pages": len(pages),
        "checked": 0,
        "failed": failed,
        "engine": {},
    }
    # (the one engine running: {folder: session}; None = it could not start or failed, said once)
    sessions: dict = {}
    dead: set = set()

    def close_others(d: str) -> None:
        for other in [o for o in sessions if o != d]:
            s = sessions.pop(other)
            if s is not None:
                try:
                    s.close()
                except Exception:  # noqa: BLE001  # swallow-ok: a session that is gone already
                    pass

    def session(d: str):
        """The engine of project folder ``d``, the only one running (None: it could not
        start or failed; said once)."""
        key = _folder(d)
        close_others(key)
        if key in dead:
            return None
        if key in sessions:
            return sessions[key]
        try:
            # (its own server: one another helper started is stopped when that helper ends)
            s = C.open_session(d, engine_path=req.get("engine") or None, viewer=False, attach=False)
        except Exception as e:  # noqa: BLE001  # swallow-ok: the answer says it, the other checks go on
            ans["engine"][os.path.basename(d)] = str(e).strip() or type(e).__name__
            s = None
            dead.add(key)
        sessions[key] = s
        return s

    stopped = False

    def stop_asked() -> bool:
        """Stop was asked for while the tables are checked."""
        return progress is not None and progress(len(mine), len(mine), "tables") is False

    try:
        for j, i in enumerate(mine):
            path = pages[i]
            name = os.path.splitext(os.path.basename(path))[0]
            if progress is not None and progress(j, len(mine), name) is False:
                stopped = True
                break
            try:
                doc = EditableDocument.open(path)
                rep = PC.check_document(doc, off=off)
            except Exception as e:  # noqa: BLE001  # swallow-ok: the page is reported, the check goes on
                ans["failed"].append("%s: %s" % (name, e))
                continue
            findings = list(rep.findings)
            d = os.path.dirname(os.path.abspath(path))
            s = session(d) if rep.fields else None
            for f in rep.fields if s is not None else ():
                try:
                    result = check_field(s, f.text, f.kind)
                except Exception as e:  # noqa: BLE001  # swallow-ok: the answer says it
                    ans["engine"][os.path.basename(d)] = str(e).strip() or type(e).__name__
                    dead.add(_folder(d))
                    break
                findings.extend(CK.keep(PC.engine_findings(doc, f, result), off))
            ans["checked"] += 1
            for row in page_rows(doc, findings):
                if len(ans["rows"]) >= MAX_ROWS:
                    ans["more"] = True
                    return ans
                ans["rows"].append(dict(row, _i=i) if req.get("part") else row)
        # (the project whose engine runs first: it is not started again)
        tables = sorted(req["projects"], key=lambda d: _folder(d) not in sessions)
        for d in tables if not stopped and not CK.ENGINE_CODES <= off and k == 0 else ():
            if stop_asked():
                break
            s = session(d)
            if s is None:
                continue
            for f in table_fields(d, failed):
                if stop_asked():
                    stopped = True
                    break
                try:
                    result = check_text(s, f["text"], "command")
                except Exception as e:  # noqa: BLE001  # swallow-ok: the answer says it
                    ans["engine"][os.path.basename(d)] = str(e).strip() or type(e).__name__
                    dead.add(_folder(d))
                    break
                ans["rows"].extend(
                    r for r in table_rows(d, f, result) if CK.shown(r["code"], r["level"], off)
                )
                if len(ans["rows"]) >= MAX_ROWS:
                    ans["more"] = True
                    return ans
            if stopped or stop_asked():
                break
            if _folder(d) in dead:
                continue
            try:
                result = s.request(
                    "checkFunctions",
                    {"project": os.path.basename(os.path.normpath(d))},
                    timeout=CHECK_TIMEOUT_S,
                )
            except Exception as e:  # noqa: BLE001  # swallow-ok: the answer says it
                ans["engine"][os.path.basename(d)] = str(e).strip() or type(e).__name__
                continue
            ans["rows"].extend(
                r for r in function_rows(d, result or {}) if CK.shown(r["code"], r["level"], off)
            )
    finally:
        close_others("")
    return ans


def merge(answers: List[dict]) -> dict:
    """The answer of a check in parts (:func:`check` with ``part``): the pages' rows in page
    order, then the tables' and functions', up to MAX_ROWS. A part that failed is named in
    'failed'; the answer is an error when every part failed."""
    errors = {}
    for k, a in enumerate(answers):
        if a.get("error") or a.get("format") != FORMAT:
            errors[k] = a.get("error") or "format %r" % a.get("format")
    if errors and len(errors) == len(answers):
        return {"format": FORMAT, "error": next(iter(errors.values()))}
    out: dict = {"format": FORMAT, "rows": [], "checked": 0, "failed": [], "engine": {}}
    out["pages"] = total = max((int(a.get("pages", 0)) for a in answers), default=0)
    for k, why in errors.items():
        first, last = total * k // len(answers) + 1, total * (k + 1) // len(answers)
        what = "pages %d to %d of %d" % (first, last, total)
        out["failed"].append("%s%s: %s" % (what, "" if k else " and the project tables", why))
    rows = []
    for a in (a for k, a in enumerate(answers) if k not in errors):
        rows += a.get("rows") or ()
        out["checked"] += int(a.get("checked", 0))
        out["failed"] += list(a.get("failed") or ())
        out["engine"].update(a.get("engine") or {})
        for flag in ("more", "stopped"):
            if a.get(flag):
                out[flag] = True
    # (the pages' rows by page, each page's in its order; the rest after them)
    rows.sort(key=lambda r: r.get("_i", out["pages"]))
    if len(rows) > MAX_ROWS:
        rows, out["more"] = rows[:MAX_ROWS], True
    out["failed"] = list(dict.fromkeys(out["failed"]))  # (every part names a project it cannot read)
    out["rows"] = [{kk: v for kk, v in r.items() if kk != "_i"} for r in rows]
    return out


def reference_options(name: str, an: int, field: str, old: str, column: int):
    """FindOptions matching only the quoted ``old`` at ``column`` (the engine's, 1-based) of
    field ``field`` of object AN ``an`` on page ``name``."""
    import re

    from ..features import find_replace as FR

    return FR.FindOptions(
        '^(.{%d})"%s"' % (column - 1, re.escape(old)),
        regex=True,
        scopes=frozenset({FR.SCOPE_EXPR}),
        pages=FR.NameFilter("^%s$" % re.escape(name)),
        objects=FR.NameFilter("^AN%d$" % an),
        fields=FR.NameFilter("^%s$" % re.escape(field)),
    )


def replace_in(doc, edits):
    """Give ``doc``'s references ``edits`` their new names, the last in a field first; one
    ReplaceReport."""
    from ..features import find_replace as FR

    total = FR.ReplaceReport()
    for e in sorted(edits, key=lambda e: (int(e["an"]), e["field"], -int(e["column"]))):
        if int(e["column"]) < 1:
            continue  # (where it is not known: not changed)
        opts = reference_options(e["name"], int(e["an"]), e["field"], e["old"], int(e["column"]))
        hits = FR.find_hits(doc, opts)
        total.add(
            FR.replace_hits(doc, hits, opts, r'\g<1>"%s"' % e["new"], label="replace references", fresh=True)
        )
    return total


def _offset(text: str, line: int, column: int):
    """The index of (line, column), both 1-based, in ``text``; None when it is not in it."""
    if line < 1 or column < 1:
        return None
    starts = [0] + [i + 1 for i, ch in enumerate(text) if ch == "\n"]
    if line > len(starts):
        return None
    at = starts[line - 1] + column - 1
    return at if at < len(text) else None


def replace_in_tables(edits, backup: str = "") -> tuple:
    """Give the table references ``edits`` (table, record, field, line, column, old, new) their
    new names, the last in a value first, each table backed up into ``backup`` first (Restore
    Backup puts it back). A table in use or damaged stays as it was, named in the problems.
    Returns (replaced, problems)."""
    from ..format import journal, projectlock
    from ..infra import backups
    from ..io import pgregister

    replaced, problems = 0, []
    by_table: dict = {}
    for e in edits:
        by_table.setdefault(e["table"], {}).setdefault(int(e["record"]), []).append(e)
    for path, records in by_table.items():
        d_dir = os.path.dirname(path)
        try:
            with projectlock.project(d_dir), journal.transaction("replace references"):
                if backup:
                    backups.backup_file(backup, "references", path, once=True, what="table")
                changed = _replace_in_table(path, records, problems)
                if changed:
                    pgregister.mark_uncompiled(d_dir)
        except TABLE_ERRORS as e:
            problems.append(table_problem(path, e))
            continue
        replaced += changed
    return replaced, problems


def _replace_in_table(path: str, records: dict, problems: list) -> int:
    """replace_in_tables in one table (its locks held): the references replaced."""
    from ..format.dbf import Dbf

    changed = 0
    with Dbf(path) as d:
        for rec, es in records.items():
            stored = d.read(rec)
            row = d.decode(stored) if stored[:1] == b" " else {}  # (deleted since the check)
            n = 0
            for e in sorted(es, key=lambda e: (e["field"], -int(e["line"]), -int(e["column"]))):
                text = row.get(e["field"], "")
                old, new = '"%s"' % e["old"], '"%s"' % e["new"]
                at = _offset(text, int(e["line"]), int(e["column"]))
                if at is None or text[at : at + len(old)] != old:
                    problems.append("%s, %s: it no longer holds %s there." % (e["name"], e["object"], old))
                    continue
                row[e["field"]] = text[:at] + new + text[at + len(old) :]
                n += 1
            if not n:
                continue
            encoded = d.encode(row)
            if any(d.field(encoded, f) != row[f].rstrip(" ") for f in {e["field"] for e in es}):
                problems.append("%s, %s: the new name would not fit." % (es[0]["name"], es[0]["object"]))
                continue
            d.write(rec, encoded)
            changed += n
        if changed:
            d.touch()
    return changed


def replace_in_files(edits, backup: str) -> tuple:
    """Give the Cicode file references ``edits`` (file, line, column, old, new) their new names,
    the last in a file first, each file backed up into ``backup`` first. Returns (replaced,
    problems)."""
    from ..format import projectlock
    from ..format.fileio import write_atomic
    from ..infra import backups

    replaced, problems = 0, []
    by_file: dict = {}
    for e in edits:
        by_file.setdefault(e["file"], []).append(e)
    for path, es in by_file.items():
        name = os.path.basename(path)
        try:
            with projectlock.file(path):
                with open(path, "rb") as fh:
                    data = fh.read()
                text = data.decode("cp1252")
                n = 0
                for e in sorted(es, key=lambda e: (-int(e["line"]), -int(e["column"]))):
                    old, new = '"%s"' % e["old"], '"%s"' % e["new"]
                    at = _offset(text, int(e["line"]), int(e["column"]))
                    if at is None or text[at : at + len(old)] != old:
                        problems.append(
                            "%s line %d: it no longer holds %s there." % (name, int(e["line"]), old)
                        )
                        continue
                    text = text[:at] + new + text[at + len(old) :]
                    n += 1
                if not n:
                    continue
                out = text.encode("cp1252")
                backups.backup_file(backup, "references", path, data)
                write_atomic(path, out)
                replaced += n
        except (OSError, UnicodeError) as e:
            problems.append("%s: %s" % (name, getattr(e, "strerror", None) or e))
    return replaced, problems


def replace_references(req: dict, progress=None, skip_now=None) -> dict:
    """Replace References on closed pages: ``req['edits']``, each page backed up, then saved."""
    from . import batchjob
    from .find_worker import open_page

    by_page: dict = {}
    for e in req.get("edits") or ():
        by_page.setdefault(e["page"], []).append(e)
    out = batchjob.batch_answer(FORMAT, req.get("backup"), replaced=0, read_only=0, problems=[])

    def edit(path):
        doc = open_page(path)
        rep = replace_in(doc, by_page[path])
        out["read_only"] += rep.read_only
        out["problems"].extend("%s: %s" % (batchjob.page_name(path), p) for p in rep.problems)
        return (doc, rep) if rep.replaced else None

    for _name, rep in batchjob.edit_pages(
        list(by_page), edit, out, req=req, kind="references", progress=progress, skip_now=skip_now
    ):
        out["replaced"] += rep.replaced
    return out


def command(request: str, answer: str) -> List[str]:
    from ..infra import workers

    return workers.command("--check", "ctgedit.workers.check_worker", "main", [request, answer])


def main(argv=None) -> int:
    """``ctgedit --check <request.json> <answer.json>``."""
    from .batchjob import helper_main

    def dispatch(req, progress, skip_now):
        if req.get("mode") == "replace":
            return replace_references(req, progress, skip_now)
        return check(req, progress, skip_now)

    return helper_main(argv, "--check", FORMAT, dispatch)
