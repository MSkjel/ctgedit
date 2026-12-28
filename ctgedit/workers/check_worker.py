"""Check Project and Replace References in a helper process."""

from __future__ import annotations

#: the registered pages of the projects (folders), in project then name order
from .batchjob import TABLE_ERRORS, append_record, table_problem
from .batchjob import project_pages as pages_of

import os
from typing import List

#: the request / answer format (both sides check it)
FORMAT = "ctgedit-check/1"
#: at most this many rows come back (the answer says when there were more)
MAX_ROWS = 20000
#: the progress name of a project's tables and Cicode files (no page has it)
TABLES = ""
#: the Cicode of the project tables checked with the pages: {table: columns}
TABLE_CICODE = {
    "pages.dbf": ("ENTRY_FUNC", "EXIT_FUNC", "BGND_FUNC", "READY_FUNC", "ACT_FUNC", "DEACT_FUNC"),
    "pagemenu.dbf": ("COMMAND",),
    "keyboard.dbf": ("CMD",),
}


#: what a row holds of finding_groups.locate, when its object is in a genie
_IN_GENIE = ("genie", "fault", "given", "input", "place", "root", "inside")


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
        "line": f.line,
        "column": f.column,
        **{k: getattr(f, k) for k in _IN_GENIE if f.genie},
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
    from ..features.page_checks import warning_text

    base = {
        "page": f["table"],
        "name": f["name"],
        "project": os.path.basename(project_dir),
        "index": -1,
        "an": -1,
        "object": f["object"],
        "field": f["field"],
        "label": f["label"],
        "table": f["table"],
        "record": f["record"],
    }
    rows = []
    for w in result.get("warnings") or ():
        rows.append(
            dict(
                base,
                level="info" if w.get("handled") else "warning",
                code=str(w.get("kind") or "compile"),
                message=warning_text(w),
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
    (ctsim/checkFunctions). The first error of a project it includes is one of them
    ('included'): the compiler stops there before it reaches this project."""
    from ..features.page_checks import warning_text

    rows = []
    for level, problems in (("warning", result.get("warnings") or ()), ("error", result.get("errors") or ())):
        for w in problems:
            path, line = str(w.get("file") or ""), int(w.get("line") or 0)
            where = "%s, line %d" % (w["function"], line) if w.get("function") else "Line %d" % line
            mild = level == "warning" and w.get("handled")
            rows.append(
                {
                    "page": path,
                    "name": os.path.basename(path),
                    "project": str(w.get("project") or os.path.basename(project_dir)),
                    "index": -1,
                    "an": -1,
                    "object": where if line else "",
                    "level": "info" if mild else level,
                    "code": str(w.get("kind") or "compile") if level == "warning" else "compile",
                    "message": warning_text(w),
                    "field": "",
                    "subject": str(w.get("name") or "") if level == "warning" else "",
                    "line": line,
                    "column": int(w.get("column") or 0),
                    "file": path,
                }
            )
    if result.get("included"):
        (row,) = function_rows(project_dir, {"errors": [result["included"]]})
        says = "%s No project that includes %s compiles." % (row["message"], row["project"])
        rows.append(dict(row, message=says, included=True))
    return rows


def _folder(d: str) -> str:
    return os.path.normcase(os.path.abspath(d))


#: how far, in shares, a share's end moves to keep a project whole
WHOLE_PROJECT = 0.1


def work_of(projects, parts: int, unread: List[str]) -> List[list]:
    """The pages, the tables and the Cicode files of ``projects`` in ``parts`` shares of about
    as many bytes: each a list of [place, project, page], page '' = the project's tables and
    Cicode files; ``place`` orders the rows (the pages, then the tables, project by project).
    The projects one simulator answers for stay together, then each project's pages. A project
    whose pages cannot be listed is named in ``unread``."""
    from ..io import tagscope

    pages, by_root = 0, {}
    for k, d in enumerate(projects):
        mine = [[pages + i, d, p] for i, p in enumerate(pages_of([d], unread))]
        pages += len(mine)
        root = tagscope.scope(d).root or os.path.basename(os.path.normpath(d))
        by_root.setdefault(root.lower(), []).append((k, d, mine))
    steps, ends, at = [], [], [0]  # (at: the bytes before each step)
    for k, d, mine in (w for group in by_root.values() for w in group):
        for step in mine + [[pages + k, d, ""]]:
            steps.append(step)
            at.append(at[-1] + _weight(d, step[2]))
        ends.append(len(steps))
    share = at[-1] / parts
    cuts = [0]
    for k in range(1, parts):
        want = k * share
        cut = min(range(len(at)), key=lambda i: abs(at[i] - want))
        end = min(ends, key=lambda i: abs(at[i] - want), default=cut)
        if abs(at[end] - want) <= WHOLE_PROJECT * share:
            cut = end
        elif cut < len(steps) and not steps[cut][2]:
            cut += 1  # (the tables go with the last page: their simulator runs there)
        cuts.append(max(cut, cuts[-1]))
    return [steps[x:y] for x, y in zip(cuts, cuts[1:] + [len(steps)])]


def _weight(project_dir: str, page: str) -> int:
    """The bytes a step of :func:`work_of` reads: the page, or the project's Cicode files."""
    try:
        if page:
            return os.path.getsize(page)
        with os.scandir(project_dir) as it:
            return sum(e.stat().st_size for e in it if e.name.lower().endswith(".ci"))
    except OSError:  # swallow-ok: the check of it says why
        return 0


class _Questions:
    """One project's questions to the simulator of its compiled project, each asked once."""

    def __init__(self, session, project_dir: str, answers: dict):
        self._session, self._answers = session, answers
        self._project = os.path.basename(os.path.normpath(project_dir))

    def request(self, name: str, args: dict, timeout=None):
        args = dict(args, project=self._project)
        if name != "checkExpression":
            return self._session.request(name, args, timeout=timeout)
        key = (self._project, args["text"], args["kind"])
        if key not in self._answers:
            self._answers[key] = self._session.request(name, args, timeout=timeout)
        return self._answers[key]


def check(req: dict, progress=None, skip_now=None) -> dict:
    """The findings of every page of ``req['projects']``: Check Page's checks, then the engine's
    check of each expression and command, of the projects' table Cicode and of their Cicode
    files (``req['engine']``: the simulator, '' = bundled). With ``req['part']`` [k, n] it
    checks the k-th of n shares (``req['work']``: the shares, else :func:`work_of`), and each row
    has its place in '_i' (:func:`merge` puts the parts together). A helper runs one simulator
    at a time, for all the projects of one compiled project. A page or table that cannot be
    read is named in 'failed' (``req['unread']``: those already known) and the rest goes on.
    What each step finds goes to ``req['records_file']`` as it is done, when there is one."""
    from ..editing import EditableDocument
    from ..features import check_kinds as CK
    from ..features import page_checks as PC
    from ..io import tagscope
    from ..sim import client as C
    from ..sim.checks import CHECK_TIMEOUT_S, check_field, check_text

    # (the kinds and levels the filter turns off: their checks skipped, their rows left out)
    off = CK.normalise(req.get("off"))
    unread: List[str] = list(req.get("unread") or ())
    k, n = req.get("part") or (0, 1)
    work = req.get("work") or work_of(req["projects"], max(1, int(n)), unread)
    steps = work[int(k)]
    mine = [p for _i, _d, p in steps if p]
    ans: dict = {"format": FORMAT, "rows": [], "checked": 0, "failed": unread, "engine": {}, "placed": {}}
    ans["pages"] = sum(1 for share in work for step in share if step[2])
    # (the one engine running: {compiled project: (session, its answers)})
    sessions: dict = {}
    runs_as: dict = {}  # {project: its compiled project, or itself when it runs alone}
    dead: set = set()
    done = 0

    def close() -> None:
        while sessions:
            try:
                sessions.popitem()[1][0].close()
            except Exception:  # noqa: BLE001  # swallow-ok: a session that is gone already
                pass

    def session(d: str):
        """Project folder ``d``'s questions to its engine, the only one running (None: it could
        not start or failed; said once)."""
        if _folder(d) in dead:
            return None
        root = runs_as.get(_folder(d))
        if root is None:
            root = runs_as[_folder(d)] = C.root_key(tagscope.scope(d).root) or _folder(d)
        if root not in sessions:
            close()
            try:
                # (its own server: one another helper started is stopped when that helper ends)
                s = C.open_session(d, engine_path=req.get("engine") or None, viewer=False, attach=False)
            except Exception as e:  # noqa: BLE001  # swallow-ok: the answer says it, the other checks go on
                engine_failed(d, e)
                return None
            if C.root_key(s.root) != root:
                root = runs_as[_folder(d)] = _folder(d)  # (it runs as another: this project's only)
            sessions[root] = (s, {})
        return _Questions(sessions[root][0], d, sessions[root][1])

    def engine_failed(d: str, e: Exception) -> None:
        """Project ``d``'s engine could not start or answer: the next project starts its own."""
        ans["engine"][os.path.basename(d)] = str(e).strip() or type(e).__name__
        dead.add(_folder(d))
        close()

    def stop_asked(name: str) -> bool:
        return progress is not None and progress(done, len(mine), name) is False

    def check_page(i: int, path: str) -> None:
        name = os.path.splitext(os.path.basename(path))[0]
        try:
            doc = EditableDocument.open(path)
            rep = PC.check_document(doc, off=off)
        except Exception as e:  # noqa: BLE001  # swallow-ok: the page is reported, the check goes on
            ans["failed"].append("%s: %s" % (name, e))
            return
        findings = list(rep.findings)
        d = os.path.dirname(os.path.abspath(path))
        s = session(d) if rep.fields else None
        engine = PC.EngineCheck(doc)
        for f in rep.fields if s is not None else ():
            try:
                result = check_field(s, f.text, f.kind, inputs=False)
            except Exception as e:  # noqa: BLE001  # swallow-ok: the answer says it
                engine_failed(d, e)
                break
            findings.extend(CK.keep(engine.add(f, result), off))
        ans["checked"] += 1
        ans["placed"][path] = rep.placed
        ans["rows"].extend(dict(r, _i=i) for r in page_rows(doc, findings))

    def check_tables(i: int, d: str) -> bool:
        """The Cicode of project ``d``'s tables and files; False: Stop was asked for."""
        s = session(d)
        if s is None:
            return True
        for f in table_fields(d, ans["failed"]):
            if stop_asked(TABLES):
                return False
            try:
                result = check_text(s, f["text"], "command")
            except Exception as e:  # noqa: BLE001  # swallow-ok: the answer says it
                engine_failed(d, e)
                return True
            keep(i, table_rows(d, f, result))
        if stop_asked(TABLES):
            return False
        try:
            result = s.request("checkFunctions", {}, timeout=CHECK_TIMEOUT_S)
        except Exception as e:  # noqa: BLE001  # swallow-ok: the answer says it
            engine_failed(d, e)
            return True
        # (an included project that is checked too has the row of its own)
        mine = {os.path.basename(_folder(p)) for p in req["projects"]}
        rows = function_rows(d, result or {})
        keep(i, [r for r in rows if not (r.get("included") and r["project"].lower() in mine)])
        return True

    def keep(i: int, rows) -> None:
        ans["rows"].extend(dict(r, _i=i) for r in rows if CK.shown(r["code"], r["level"], off))

    told = [0, 0]

    def tell(path: str = "") -> None:
        """What the step just done found, for a check that Stop ends."""
        if not req.get("records_file"):
            return
        rows, failed = ans["rows"][told[0] :], ans["failed"][told[1] :]
        told[:] = len(ans["rows"]), len(ans["failed"])
        placed = {path: ans["placed"][path]} if path in ans["placed"] else {}
        step = {"rows": rows, "failed": failed, "engine": ans["engine"], "placed": placed}
        append_record(req["records_file"], dict(step, checked=len(placed)))

    def full(left) -> bool:
        """MAX_ROWS rows come before those of every step ``left``."""
        if len(ans["rows"]) < MAX_ROWS:
            return False
        first = min(step[0] for step in left)
        return sum(r["_i"] < first for r in ans["rows"]) >= MAX_ROWS

    try:
        for j, (i, d, path) in enumerate(steps):
            if full(steps[j:]):
                ans["more"] = True
                break
            if stop_asked(os.path.splitext(os.path.basename(path))[0] if path else TABLES):
                break
            if path:
                check_page(i, path)
                done += 1
            elif not CK.ENGINE_CODES <= off and not check_tables(i, d):
                break
            tell(path)
    finally:
        close()
    return ans if req.get("part") else merge([ans])


def _share_text(share) -> str:
    """What a share of :func:`work_of` holds, for the user: '12 pages of A, B and the tables of A'."""

    def names(dirs) -> str:
        return ", ".join(dict.fromkeys(os.path.basename(os.path.normpath(d)) for d in dirs))

    pages = [d for _i, d, p in share if p]
    tables = [d for _i, d, p in share if not p]
    out = ["%d page%s of %s" % (len(pages), "" if len(pages) == 1 else "s", names(pages))] if pages else []
    return " and ".join(out + (["the tables of %s" % names(tables)] if tables else []))


def _ended(a: dict) -> dict:
    """The answer of a part that Stop ended, from the steps it had done."""
    out: dict = dict(a, rows=[], checked=0, failed=[], engine={}, placed={})
    for step in (r["record"] for r in a.get("streamed") or ()):
        out["rows"] += step["rows"]
        out["failed"] += step["failed"]
        out["checked"] += step["checked"]
        out["engine"].update(step["engine"])
        out["placed"].update(step["placed"])
    return out


def _included_once(rows: List[dict]) -> List[dict]:
    """``rows`` with one row for an included project's error, however many of the checked
    projects include it."""
    told, out = set(), []
    for r in rows:
        if r.get("included"):
            key = (r["file"], r["line"], r["column"], r["message"])
            if key in told:
                continue
            told.add(key)
        out.append(r)
    return out


def merge(answers: List[dict], work=()) -> dict:
    """The answer of a check in parts (:func:`check` with ``part``): the rows by place
    (:func:`work_of`), up to MAX_ROWS. A part that failed is named in 'failed' by its share of
    ``work``; the answer is an error when every part failed. A part that Stop ended gives what
    it had found."""
    answers = [_ended(a) if a.get("stopped") and "rows" not in a else a for a in answers]
    errors = {}
    for k, a in enumerate(answers):
        if a.get("error") or a.get("format") != FORMAT:
            errors[k] = a.get("error") or "format %r" % a.get("format")
    if errors and len(errors) == len(answers):
        return {"format": FORMAT, "error": next(iter(errors.values()))}
    out: dict = {"format": FORMAT, "rows": [], "checked": 0, "failed": [], "engine": {}, "placed": {}}
    out["pages"] = max((int(a.get("pages", 0)) for a in answers), default=0)
    for k, why in errors.items():
        what = _share_text(work[k]) if work else "part %d of %d" % (k + 1, len(answers))
        out["failed"].append("%s: %s" % (what, why))
    rows = []
    for a in (a for k, a in enumerate(answers) if k not in errors):
        rows += a.get("rows") or ()
        out["checked"] += int(a.get("checked", 0))
        out["failed"] += list(a.get("failed") or ())
        out["engine"].update(a.get("engine") or {})
        out["placed"].update(a.get("placed") or {})
        for flag in ("more", "stopped"):
            if a.get(flag):
                out[flag] = True
    rows = _included_once(sorted(rows, key=lambda r: r["_i"]))
    if len(rows) > MAX_ROWS:
        rows, out["more"] = rows[:MAX_ROWS], True
    out["failed"] = list(dict.fromkeys(out["failed"]))  # (every part names a project it cannot read)
    out["rows"] = [{kk: v for kk, v in r.items() if kk != "_i"} for r in rows]
    return out


def reference_options(name: str, an: int, field: str, old: str, line: int, column: int):
    """FindOptions matching only the quoted ``old`` at ``line`` and ``column`` (the engine's,
    1-based) of field ``field`` of object AN ``an`` on page ``name``."""
    import re

    from ..features import find_replace as FR

    return FR.FindOptions(
        # (the engine was asked without the blanks before the text)
        r'^(\s*+(?:[^\n]*\n){%d}[^\n]{%d})"%s"' % (line - 1, column - 1, re.escape(old)),
        regex=True,
        scopes=frozenset({FR.SCOPE_EXPR}),
        pages=FR.NameFilter("^%s$" % re.escape(name)),
        objects=FR.NameFilter("^AN%d$" % an),
        fields=FR.NameFilter("^%s$" % re.escape(field)),
    )


def replace_in(doc, edits):
    """Give ``doc``'s references ``edits`` their new names, the last in a field first; one
    ReplaceReport. One a genie's input gives (``input``) is changed there."""
    from ..features import find_replace as FR

    total = FR.ReplaceReport()
    inputs: dict = {}  # {input of one genie: its references were given the new name}
    for e in sorted(edits, key=lambda e: (int(e["an"]), e["field"], -int(e["line"]), -int(e["column"]))):
        if min(int(e["line"]), int(e["column"])) < 1:
            continue  # (where it is not known: not changed)
        name = (e.get("input") or "").lower()
        key = (e.get("root"), name, e["old"].lower())
        if key in inputs:  # (every field the input reaches changed with it)
            total.replaced += inputs[key]
            total.read_only += not inputs[key]
            continue
        if name:
            rep = _replace_in_input(doc, e)
            inputs[key] = bool(rep.replaced)
            total.add(rep)
            continue
        opts = reference_options(
            e["name"], int(e["an"]), e["field"], e["old"], int(e["line"]), int(e["column"])
        )
        hits = FR.find_hits(doc, opts)
        total.add(
            FR.replace_hits(doc, hits, opts, r'\g<1>"%s"' % e["new"], label="replace references", fresh=True)
        )
    return total


def _replace_in_input(doc, e):
    """Give the input ``e["input"]`` of the genie that object AN ``e["an"]`` is in the new name,
    where its value is the old one or holds it in quotes; else the reference is read-only."""
    import re

    from ..features import find_replace as FR

    page, rep = doc.page, FR.ReplaceReport()
    genies = {page.outermost_genie(i) for i, o in enumerate(page.objects) if o.an == int(e["an"])}
    for an in {page.objects[g].an for g in genies if g is not None}:
        opts = FR.FindOptions(
            r'(^\s*|")%s(?=\s*$|")' % re.escape(e["old"]),
            regex=True,
            scopes=frozenset({FR.SCOPE_PARAM}),
            objects=FR.NameFilter("^AN%d$" % an),
            fields=FR.NameFilter("^%s$" % re.escape(e["input"])),
        )
        new = r"\g<1>" + e["new"]
        rep.add(FR.replace_hits(doc, FR.find_hits(doc, opts), opts, new, "replace references", fresh=True))
    if not rep.replaced:
        rep.read_only += 1
    return rep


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
