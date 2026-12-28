"""Rename Pages in a helper process."""

from __future__ import annotations

import os
from typing import List

#: the request / answer format (both sides check it)
FORMAT = "ctgedit-rename/1"


def backup_tables(backup: str, project_dir: str, pairs, req: dict) -> None:
    """Back up the project tables whose rows a rename of ``pairs`` [(old, new)] may change,
    other than the renamed pages' own: the links of the other projects (pages.DBF) and the
    tables that name pages (equipment, menus, alarm help, [Page] parameters). Only a table
    that holds one of the old names (with or without a resolution suffix) is copied."""
    from ..format.textcodec import CODEC
    from ..format.fileio import find_ci
    from ..infra import backups
    from ..io.project import PAGE_NAME_COLUMNS, RESOLUTION_SUFFIX
    from ..infra.paths import path_key

    olds = [RESOLUTION_SUFFIX.sub("", o.lower()) for o, _n in pairs]
    here = path_key(project_dir)
    others = [d for d in req.get("link_dirs") or () if path_key(d) != here]
    names = list(PAGE_NAME_COLUMNS) + ["param.dbf"] if req.get("names", True) else []
    links = ["pages.DBF"] if req.get("links", True) else []
    for d in [project_dir] + others:
        for t in names + (links if d is not project_dir else []):
            path = find_ci(d, t)
            if path is None:
                continue
            try:
                with open(path, "rb") as fh:
                    data = fh.read()
            except OSError:  # swallow-ok: an unreadable table is not renamed in either
                continue
            low = data.decode(CODEC, "replace").lower()
            if any(o in low for o in olds):
                backups.backup_file(backup, "rename", path, data, once=True, what="table")


def rename(req: dict, progress=None, skip_now=None) -> dict:
    """Rename ``req['pairs']`` [(folder, old, new)], each project in one go
    (io.project.rename_pages). Answers the renames done, the projects that failed and the
    links and table entries changed."""
    from ..io.project import RenameStopped, rename_pages
    from .batchjob import note_saved

    by_dir: dict = {}
    for d, old, new in req.get("pairs") or ():
        by_dir.setdefault(d, []).append((old, new))
    ans: dict = {"format": FORMAT, "done": [], "failed": [], "changed": [], "errors": []}
    followed: set = set()  # (each link is renamed once: for the page it named)
    for j, (d, pairs) in enumerate(by_dir.items()):
        project = os.path.basename(os.path.normpath(d))

        def step(i, n, what, j=j, project=project):
            if progress is None:
                return True
            return progress(j, len(by_dir), "%s: %s" % (project, what))

        try:
            if req.get("backup"):
                backup_tables(req["backup"], d, pairs, req)
            rep = rename_pages(
                d,
                pairs,
                links=bool(req.get("links", True)),
                names=bool(req.get("names", True)),
                link_dirs=req.get("link_dirs") or (),
                progress=step,
                done=followed,
            )
        except RenameStopped:
            break
        except Exception as e:  # noqa: BLE001  # swallow-ok: said as a failure, the other projects go on
            ans["failed"].append("%s: %s" % (project, e))
            continue
        for o, n in rep["renamed"]:
            note_saved(req, ans, done=[d, o, n])
        ans["changed"] += [list(x) for x in rep["links"] + rep["names"]]
        ans["errors"] += rep["errors"]
    return ans


def command(request: str, answer: str) -> List[str]:
    from ..infra import workers

    return workers.command("--rename", "ctgedit.workers.rename_worker", "main", [request, answer])


def main(argv=None) -> int:
    """``ctgedit --rename <request.json> <answer.json>``."""
    from .batchjob import helper_main

    return helper_main(argv, "--rename", FORMAT, rename)
