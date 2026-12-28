"""Find and Replace across a project's closed pages, in a helper process."""

from __future__ import annotations

from ..infra.paths import path_key

#: the registered pages of the projects (folders), in project then name order
from .batchjob import project_pages as pages_of

import functools
import json
import os
from typing import List, Optional

#: the request / answer format (both sides check it)
FORMAT = "ctgedit-find/1"
#: at most this many rows come back (the list says when there were more)
MAX_ROWS = 20000


def options_to_json(opts) -> dict:
    return {
        "text": opts.text,
        "scopes": sorted(opts.scopes),
        "match": opts.match,
        "inside_genies": opts.inside_genies,
        "inside_templates": opts.inside_templates,
        "template_editable": opts.template_editable,
        "break_lock": opts.break_lock,
        "regex": opts.regex,
        "conditions": [[c.field, c.operator, c.value] for c in opts.conditions],
        "match_any": opts.match_any,
        "also": opts.also,
        "also_to": opts.also_to,
        "template": opts.template,
        "filters": {k: [f.include, f.exclude] for k, f in _filters(opts).items()},
    }


def _filters(opts) -> dict:
    return {"pages": opts.pages, "fields": opts.fields, "genies": opts.genies, "objects": opts.objects}


def options_from_json(d: dict):
    from ..features.find_replace import FindOptions, GenieCondition, NameFilter

    filters = {
        k: NameFilter(str(v[0] or ""), str(v[1] or ""))
        for k, v in (d.get("filters") or {}).items()
        if k in ("pages", "fields", "genies", "objects")
    }
    return FindOptions(
        str(d["text"]),
        scopes=frozenset(d.get("scopes") or ()),
        match=str(d.get("match") or "part"),
        inside_genies=bool(d.get("inside_genies", True)),
        inside_templates=bool(d.get("inside_templates", False)),
        template_editable=bool(d.get("template_editable", False)),
        break_lock=bool(d.get("break_lock", False)),
        regex=bool(d.get("regex", False)),
        conditions=tuple(GenieCondition(*row) for row in d.get("conditions", ())),
        match_any=bool(d.get("match_any", False)),
        also=str(d.get("also") or ""),
        also_to=d.get("also_to"),
        template=bool(d.get("template", False)),
        **filters,
    )


def open_page(path: str, prefilter=None):
    """The page as a document, or None when ``prefilter`` (find_replace.PagePrefilter) says
    it cannot hold a hit (it is then not parsed)."""
    from ..editing import EditableDocument, read_with_identity

    # (with the identity of the file read: Replace All's batch save checks it)
    data, identity = read_with_identity(path)
    if prefilter is not None and not prefilter.may_match(path, data):
        return None
    return EditableDocument.from_bytes(data, path, identity=identity)


def search_page(path: str, opts, prefilter=None) -> Optional[list]:
    """The answer rows of the page at ``path``, None when ``prefilter`` says that it cannot
    hold a hit (it is not read then). Its rows are matched as a search of Find's index matches
    them."""
    from ..features import find_index as FI

    form = index_page(path, prefilter)
    return None if form is None else FI.page_rows(path, form, opts)


def index_page(path: str, prefilter=None) -> Optional[dict]:
    """Put the page at ``path`` in Find's index of the closed pages (features/find_index) with
    what its read read; its form there, or None when ``prefilter`` leaves it out."""
    from ..editing import EditableDocument, read_with_identity
    from ..features import find_index as FI
    from ..format.symbols import held_libraries

    before = os.stat(path)
    data, identity = read_with_identity(path)
    if prefilter is not None and not prefilter.may_match(path, data):
        return None
    with held_libraries() as hold:
        doc = EditableDocument.from_bytes(data, path, identity=identity)
        form = FI.kept_form(doc, path, (before.st_mtime_ns, before.st_size), hold)
    after = os.stat(path)
    if (after.st_mtime_ns, after.st_size) == (before.st_mtime_ns, before.st_size) and not hold.changed():
        FI.write(form)  # (a file written while it was read is read again next time)
    return form


def fill_index(req: dict, progress=None, skip_now=None) -> dict:
    """Put ``req['pages']`` in Find's index (ui/jobs/index_fill): the pages a search left out.
    Each page done is a record of the request's records file."""
    from ..features import find_index as FI

    for i, path in enumerate(req["pages"]):
        if progress is not None and progress(i, len(req["pages"]), "") is False:
            break
        try:
            index_page(path)
        except Exception:  # noqa: BLE001 -- swallow-ok: a search of the page reports it
            pass
        _append(req["records_file"], path)
    FI.trim()
    return {"format": FORMAT}


def _append(records_file: str, record) -> None:
    """A record for batchjob.read_records, on disk when the process is ended."""
    with open(records_file, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"record": record}) + "\n")


def find(req: dict, progress=None, skip_now=None) -> dict:
    """The rows of every closed page's hits (``req['pages']``: of these pages only, the
    ones Find's index does not hold as they are now). A request with ``part`` = [k, n]
    searches the pages k, k + n, k + 2n, ... (one of n helper processes searching at once:
    the Find dialog) and answers with each page's record;
    :func:`merge` makes of the n answers the one of a search of every page."""
    part = req.get("part")
    k, n = (int(part[0]), int(part[1])) if part else (0, 1)
    ans = _find_part(req, k, n, progress, skip_now)
    return ans if part else merge([ans])


def _find_part(req: dict, k: int, n: int, progress=None, skip_now=None) -> dict:
    """The records of pages k, k + n, ...: [page index, 'skip'] (open in an editor, or left
    out by the Pages filter), [index, 'failed', why], [index, 'out'] (it cannot hold the text,
    so it was not read) or [index, 'hits', rows]; in the request's records file as they come,
    when it has one. Stops after a page that brings its rows past MAX_ROWS: the merged list is
    full by that page, its later pages are never read."""
    from ..features import find_index as FI
    from ..features import find_replace as FR

    opts = options_from_json(req["options"])
    skip = {path_key(p) for p in req.get("skip") or ()}
    unread: list = []  # (projects)
    pages = list(req["pages"]) if req.get("pages") is not None else pages_of(req["projects"], unread)
    mine = range(k, len(pages), n)
    prefilter = FR.PagePrefilter(opts)
    records: list = []
    stream = req.get("records_file")
    record = functools.partial(_append, stream) if stream else records.append
    found = 0
    for j, i in enumerate(mine):
        path = pages[i]
        name = os.path.splitext(os.path.basename(path))[0]
        if progress is not None and progress(j, len(mine), name) is False:
            break
        if (
            path_key(path) in skip
            or (skip_now is not None and skip_now(path))
            or not FR.page_allowed(opts, path)  # (left out by the Pages filter: not read)
        ):
            record([i, "skip"])
            continue
        try:
            rows = search_page(path, opts, prefilter)
        except Exception as e:  # noqa: BLE001 -- swallow-ok: the page is reported, the search goes on
            record([i, "failed", "%s: %s" % (name, e)])
            continue
        if rows is None:
            record([i, "out"])
            continue
        record([i, "hits", rows])
        found += len(rows)
        if found > MAX_ROWS:
            break
    FI.trim()
    return {"format": FORMAT, "part": [k, n], "pages": len(pages), "records": records, "unread": unread}


def merge(answers: List[dict]) -> dict:
    """The answer of a search of every page from the answers of its parts (find with
    ``part``): the pages in their order, the rows up to MAX_ROWS (more = there were more),
    the pages searched until then, the ones that could not be read, and the numbers of the ones
    left out unread ('out'). A part's error is the answer; of parts that stopped (Stop) it holds
    what they found so far."""
    for a in answers:
        if a.get("error") or a.get("format") != FORMAT:
            return a if a.get("error") else {"format": FORMAT, "error": "format %r" % a.get("format")}
    total = max((int(a.get("pages", 0)) for a in answers), default=0)
    by_page = {}
    for a in answers:
        for rec in a.get("records") or [r["record"] for r in a.get("streamed") or ()]:
            by_page[rec[0]] = rec
    # (every part names the same projects)
    rows, failed, searched = [], list(dict.fromkeys(p for a in answers for p in a.get("unread") or ())), 0
    more, left_out = False, []
    for i, rec in sorted(by_page.items()):
        if rec[1] == "skip":
            continue
        if rec[1] == "failed":
            failed.append(rec[2])
            continue
        searched += 1
        if rec[1] == "out":
            left_out.append(i)
            continue
        for row in rec[2]:
            if len(rows) >= MAX_ROWS:
                more = True
                break
            rows.append(row)
        if more:
            break
    out = {
        "format": FORMAT,
        "rows": rows,
        "pages": total,
        "searched": searched,
        "failed": failed,
        "more": more,
        "out": left_out,
    }
    if any(a.get("stopped") for a in answers):
        out["stopped"] = True
    return out


def replace(req: dict, progress=None, skip_now=None) -> dict:
    """Replace All on the closed pages of ``req['projects']``; each changed page backed up
    and saved (a batch save: a page another save changed meanwhile, or whose project
    database is in use, is left and reported)."""
    from . import batchjob
    from ..features import find_replace as FR

    opts = options_from_json(req["options"])
    replacement = str(req.get("replacement") or "")
    rows: dict = {}  # page -> its rows, kept once the page is saved
    out = batchjob.batch_answer(
        FORMAT, req.get("backup"), replaced=0, parameters=0, read_only=0, problems=[], changes=[]
    )
    pages = list(req.get("pages") or pages_of(req["projects"], out["failed"]))
    prefilter = FR.PagePrefilter(opts)

    def edit(path):
        if not FR.page_allowed(opts, path):
            return None  # (left out by the Pages filter)
        doc = open_page(path, prefilter)
        if doc is None:
            return None  # (it cannot hold the text: nothing to replace)
        hits = FR.find_hits(doc, opts)
        rep = FR.replace_hits(doc, hits, opts, replacement, "replace all", fresh=True)
        out["read_only"] += rep.read_only
        out["problems"].extend("%s: %s" % (batchjob.page_name(path), p) for p in rep.problems)
        rows[path] = hit_rows(path, doc, rep.rows)
        # (figures only: the answers of all the pages wait for the end)
        return (doc, (path, rep.replaced, rep.parameters)) if rep.replaced else None

    done = batchjob.edit_pages(
        pages, edit, out, req=req, kind="replace", progress=progress, skip_now=skip_now
    )
    for _name, (path, replaced, parameters) in done:
        out["replaced"] += replaced
        out["parameters"] += parameters
    saved = {path for _name, (path, _r, _p) in done}
    for path, found in rows.items():
        out["changes"] += found if path in saved else [r for r in found if r["reason"]]
    del out["changes"][MAX_ROWS:]
    # (the uses beside the pages, which it does not change)
    out["tables"], out["unread"] = [], []
    for _path in table_rows(req.get("projects") or (), opts, out["tables"], out["unread"]):
        pass
    return out


def table_rows(projects, opts, rows: list, unread: list):
    """Put the uses in the tables and Cicode files of ``projects`` in ``rows`` (at most
    table_uses.MAX_ROWS); the path of each file once it is read."""
    from ..features import table_uses as TU
    from .batchjob import TABLE_ERRORS, table_problem

    for folder in projects:
        for path in TU.files_of(folder, opts):
            try:
                for row in TU.rows_in(path, opts):
                    if len(rows) >= TU.MAX_ROWS:
                        return
                    rows.append(row)
            except TABLE_ERRORS as e:
                unread.append(table_problem(path, e))
            yield path


def hit_rows(path: str, doc, hits) -> List[dict]:
    """The answer rows of ``hits`` (find_replace.Hit) of ``doc``, the page at ``path``."""
    from ..features import find_index as FI
    from ..features.object_labels import object_label

    # (the inputs as they were before the replace: a number for each genie)
    contexts, roots = [], {}
    for h in hits:
        if h.context.genie and id(h.context.inputs) not in roots:
            roots[id(h.context.inputs)] = len(contexts)
            contexts.append(h.context)
    return FI.rows_of(
        path,
        lambda i: object_label(doc, i),
        [
            (h.index, h.scope, h.kind, h.key, h.value, h.label, h.reason, None, h.params, h.sub, "")
            + (roots.get(id(h.context.inputs)),)
            for h in hits
        ],
        contexts.__getitem__,
    )


def input_names(req, progress=None, skip_now=None):
    """Collect input suggestions without building a list of search results."""
    from ..features import find_index as FI
    from ..features import find_replace as FR

    opts = options_from_json(req["options"])
    kept = FI.KeptSearch(opts)
    unread: list = []
    pages = pages_of(req["projects"], unread)
    skip = {path_key(p) for p in req.get("skip", ())}
    names = set()
    failed = len(unread)
    for i, path in enumerate(pages):
        if progress and progress(i, len(pages), FR.page_name_of(path)) is False:
            break
        if path_key(path) in skip or (skip_now and skip_now(path)) or not FR.page_allowed(opts, path):
            continue
        try:
            found = kept.input_names(path)
            if found is None:
                found = FR.input_names(FR.PageFields(open_page(path)), opts)
            names.update(found)
        except Exception:  # noqa: BLE001 -- swallow-ok: suggestions from the other pages still apply
            failed += 1
    return {"format": FORMAT, "names": sorted(names), "failed_pages": failed}


def command(request: str, answer: str) -> List[str]:
    from ..infra import workers

    return workers.command("--find", "ctgedit.workers.find_worker", "main", [request, answer])


def main(argv=None) -> int:
    """``ctgedit --find <request.json> <answer.json>``: a find or a replace (the run's
    include chains and genie declarations are read once: infra/runmemo)."""
    from .batchjob import helper_main

    def dispatch(req, progress, skip_now):
        if req.get("mode") == "input_names":
            return input_names(req, progress, skip_now)
        if req.get("mode") == "index":
            return fill_index(req, progress, skip_now)
        return (
            replace(req, progress, skip_now)
            if req.get("mode") == "replace"
            else find(req, progress, skip_now)
        )

    return helper_main(argv, "--find", FORMAT, dispatch, memo=True)
