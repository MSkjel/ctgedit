"""Project > Check Project as a source of the Findings panel, and Rename Pages' Replace
References."""

from __future__ import annotations

from ...infra.paths import path_key

from ..names import plural

import os
from typing import Callable, Dict, List, Optional

from PySide6 import QtWidgets

from . import panel_kit
from .findings import IN_GENIE, LEVEL_RANK, Row, Source, set_in
from .findings_sources import NOT_BY_FIELD, field_text, place_text

STOP_CHECK = "Stop checking: the findings so far stay"
STOP_REPLACE = "Stop replacing after the current page; the pages saved so far stay changed"


class ProjectSource(Source):
    """Check Page on every page of a project, run in a helper process. After Rename Pages
    (:attr:`renames`) it can replace the references to the renamed pages."""

    name, title = "project", "Project"
    help_topic = "troubleshooting#check-project"
    run_tip = "Check the project's saved pages, tables and Cicode files"

    def __init__(
        self,
        parent=None,
        *,
        documents: Optional[Callable] = None,
        open_page: Optional[Callable] = None,
        goto: Optional[Callable] = None,
        replaced: Optional[Callable] = None,
        properties: Optional[Callable] = None,
        definition: Optional[Callable] = None,
        project_dir: Optional[Callable] = None,
    ):
        super().__init__(parent)
        #: Rename Pages' renames, {old lower case: new}
        self.renames: Dict[str, str] = {}
        #: () -> the open documents
        self._documents = documents or (lambda: [])
        #: open_page(path) -> its document (raises, the reason in its text);
        #: goto(doc, index, row): show the object; properties(doc, index, field);
        #: definition(genie, page): edit it
        self._open_page, self._goto, self._show_properties = open_page, goto, properties
        self._edit_definition = definition
        #: replaced(docs): the open pages a replace changed
        self._replaced = replaced
        #: () -> the project the picker starts on
        self._start_dir = project_dir or (lambda: "")
        self._rows: List[dict] = []
        #: the Row of each of them, by its id, as long as it is listed
        self._made: Dict[int, Row] = {}
        self._listed: List[Row] = []
        #: the last check's answer (its counts and what it could not read)
        self._answer: dict = {}
        #: Replace References in the open pages: (replaced, read only, problems)
        self._open_result = (0, 0, [])
        #: the last replace's summary, shown before the next check's; that check's status line
        self._after_check = self._before = self._said = ""
        #: '' not checked yet, 'checked', 'stopped' (part checked), 'failed'
        self._checked = ""
        #: what the filter hid when the last check started (not looked for)
        self._checked_off: frozenset = frozenset()
        from ..jobs.helper_job import DialogJob
        from ..style.theme import note_label
        from .check_filter import signals as _filter_signals

        self._line = QtWidgets.QWidget()
        row = self._line_row = QtWidgets.QHBoxLayout(self._line)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(QtWidgets.QLabel("Project:"))
        self._scope: Optional[QtWidgets.QWidget] = None
        self._only_refs = QtWidgets.QCheckBox("Only references to renamed pages")
        self._only_refs.toggled.connect(lambda _on: self._update())
        self._b_replace = panel_kit.panel_button(
            "Replace References",
            self.replace_references,
            tip="Give each reference shown the page's new name. Files and tables are backed up first",
        )
        row.addWidget(self._only_refs)
        row.addWidget(self._b_replace)
        row.addStretch(1)
        self._status_line = QtWidgets.QWidget()
        self._status = note_label("", "text_dim", self._status_line)
        srow = QtWidgets.QHBoxLayout(self._status_line)
        srow.setContentsMargins(0, 0, 0, 0)
        srow.addWidget(self._status, 1)
        self._helper = DialogJob(self._status, STOP_CHECK)
        srow.addWidget(self._helper.stop_button)
        srow.addWidget(self._helper.log_button)
        self._set_renames({})
        _filter_signals.changed.connect(self._filter_changed)

    def lines(self) -> list:
        return [self._line, self._status_line]

    # -- the project -------------------------------------------------------------------------
    def scope(self):
        """The project picker (made when it is first needed: it lists the install's projects)."""
        if self._scope is None:
            self._make_scope(self._start_dir())
        return self._scope

    def _make_scope(self, project_dir: str, fixed: bool = False, includes: bool = False) -> None:
        from ..pick_fields import ProjectScopeField

        old = self._scope
        self._scope = ProjectScopeField(
            os.path.join(project_dir, "_") if project_dir else "",
            what="The project whose pages are checked",
            horizontal=True,
            remember="check",
            fixed=fixed,
        )
        if fixed:
            self._scope.includes.setChecked(includes)
        self._project = self._scope.project()
        self._scope.changed.connect(self._scope_changed)
        self._line_row.insertWidget(1, self._scope)
        if old is not None:
            old.hide()
            old.deleteLater()

    def open_for(self, project_dir: str = "", includes: bool = False, renames=None) -> None:
        """Project > Check Project: the findings held stay. With ``renames`` ({old: new}, Rename
        Pages) the check of ``project_dir`` starts, for the references to the renamed pages."""
        if self._helper.running():
            return
        if renames:
            self._make_scope(project_dir, fixed=True, includes=includes)
            self._rows, self._checked = [], ""
            self._set_renames(renames)
            self.check()
            return
        self._set_renames({})
        if not self._checked:
            self._make_scope(project_dir)
        self._update()

    def _set_renames(self, renames) -> None:
        self.renames = {k.lower(): v for k, v in (renames or {}).items()}
        for w in (self._only_refs, self._b_replace):
            w.setVisible(bool(self.renames))
        self._only_refs.blockSignals(True)
        self._only_refs.setChecked(bool(self.renames))
        self._only_refs.blockSignals(False)

    def _scope_changed(self) -> None:
        if self._helper.running() and self._helper.job.label == "Check Project":
            self._helper.close()  # (its findings are another project's)
        if self._scope.project() != self._project:
            self._project = self._scope.project()
            self._set_renames({})
        self._rows, self._answer = [], {}
        self._checked = ""
        self._helper.say("")
        self._update()

    # -- the rows ----------------------------------------------------------------------------
    def rows(self) -> List[Row]:
        got = self.references() if self._only_refs.isChecked() else self._rows
        many = len({r.get("project", "") for r in self._rows}) > 1
        had, self._made = self._made, {}
        for r in got:
            page = "%s (%s)" % (r["name"], r["project"]) if many else r["name"]
            row = had.get(id(r))
            self._made[id(r)] = row if row is not None and row.page == page else self._row(r, page)
        return list(self._made.values())

    @staticmethod
    def _row(r: dict, page: str) -> Row:
        fixed = r.get("table") or r.get("file")
        key, code, genie = r.get("field") or "", r.get("code", ""), r.get("genie", "")
        if fixed or code in NOT_BY_FIELD or int(r.get("index") or 0) < 0:
            place = ""
        elif genie:
            place = set_in(genie, r["given"], r["input"], r["root"])
        else:
            place = place_text(key)
        return Row(
            r.get("level", ""),
            r["message"],
            page=page,
            object=r["object"],
            field=r.get("label") or (key if fixed or code == "genie_input_empty" else field_text(key)),
            code=code,
            data=r,
            tip=r["page"],
            place=place,
            go=not fixed,
            props=not fixed,
            subject=r.get("subject", ""),
            **({k: r[name] for k, name in IN_GENIE.items()} if genie else {}),
        )

    def placed(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for page in (self._answer.get("placed") or {}).values():
            for name, n in page.items():
                out[name] = out.get(name, 0) + n
        return out

    def references(self) -> List[dict]:
        """The rows naming a renamed page the project no longer has."""
        return [
            r for r in self._rows if r.get("code") == "page" and r.get("subject", "").lower() in self.renames
        ]

    def has_page(self, path: str) -> bool:
        """The last check found something on page ``path``."""
        key = path_key(path)
        return any(path_key(r["page"]) == key for r in self._rows)

    def page_checked(self, path: str, rows: List[dict], whole: bool, placed: Dict[str, int]) -> None:
        """Page ``path`` was checked again after a save: its rows are ``rows`` now; the ones
        of the engine stay until it has looked too (``whole``). ``placed``: its genies."""
        from ...features import check_kinds as CK

        key = path_key(path)
        mine = [r for r in self._rows if path_key(r["page"]) == key]
        if not mine:
            return
        kept = [] if whole else [r for r in mine if r.get("code") in CK.ENGINE_CODES]
        new = [r for r in rows if whole or r.get("code") not in CK.ENGINE_CODES] + kept
        pages = self._answer.setdefault("placed", {})
        at = next((p for p in pages if path_key(p) == key), path)
        # (a row that is as it was stays the same one: only the others are listed again)
        had = {frozenset(r.items()): r for r in mine}
        new = [had.get(frozenset(r.items()), r) for r in new]
        gone = {id(r) for r in mine}
        if {id(r) for r in new} == gone and pages.get(at) == placed:
            return
        pages[at] = placed
        self._rows = [r for r in self._rows if id(r) not in gone] + new
        self._sort()
        self._say_answer()
        self._update()

    def _sort(self) -> None:
        self._rows.sort(
            key=lambda r: (
                LEVEL_RANK.get(r["level"], 3),
                r["project"].lower(),
                r["name"].lower(),
                r["index"],
            )
        )

    def filter_off(self, off) -> frozenset:
        """With renamed pages, the references to them are always looked for (Replace
        References changes them)."""
        if self.renames:
            return frozenset(off) - {"page", "level:warning"}
        return frozenset(off)

    def not_looked_for(self) -> frozenset:
        return self._checked_off

    def _filter_changed(self, off) -> None:
        """What the last check skipped needs another check."""
        try:
            if self._checked and set(self._checked_off) - set(self.filter_off(off)):
                self._helper.say("Check again to look for what the filter shows now.")
        except RuntimeError:  # swallow-ok: the window is being destroyed
            pass

    def listed(self, rows: List[Row]) -> None:
        self._listed = rows
        if self._said and self._status.text() == self._said:
            self._say_answer()
        self._b_replace.setEnabled(not self._helper.running() and bool(self.shown_references()))

    def shown_references(self) -> List[dict]:
        """The references the list shows: those Replace References changes."""
        refs = {id(r) for r in self.references()}
        return [r.data for r in self._listed if id(r.data) in refs]

    def _update(self) -> None:
        """The state changed: the controls, then the table."""
        busy = self._helper.running()
        if self._scope is not None:
            # (a check stops when the project changes; a replace runs to its end)
            self._scope.setEnabled(not (busy and self._helper.job.label != "Check Project"))
        self.changed.emit()

    def has_results(self) -> bool:
        return self._checked in ("checked", "stopped")

    def run_blocked(self) -> str:
        if self._helper.running():
            return "%s is running." % self._helper.job.label
        return "" if self.scope().project_dirs() else "Pick a project first."

    def empty_text(self) -> str:
        """Why there are no findings: not checked yet, checking, or none found."""
        job = self._helper.job
        if job is not None and job.label == "Check Project":
            return "Checking the project…"
        if self._checked == "failed":
            return "The pages could not be checked. The line above says why."
        if not self.has_results():
            return "Not checked yet. Click Check to check the project."
        if self._rows:
            return "No references to renamed pages found."
        if self._checked == "stopped":
            return "Stopped. No problems found in the pages checked so far."
        return "No problems found."

    # -- checking ----------------------------------------------------------------------------
    def check(self) -> bool:
        """Check the project's pages in a helper process (False: one runs already)."""
        from ...infra.paths import data_dir
        from ...workers import check_worker as CW
        from ..simulate.window import engine_setting

        if self._helper.running():
            return False
        from ..panels.check_filter import checks_off

        off = self.filter_off(checks_off())
        req = {
            "format": CW.FORMAT,
            "projects": self.scope().project_dirs(),
            "engine": engine_setting() or "",
            # (the kinds and levels the filter hides: not looked for)
            "off": sorted(off),
        }
        # (several helpers, each on its share of the work, as far as the budget of every job's
        # helpers goes: Settings > General > Helper processes)
        from ..jobs import helper_budget
        from ..jobs.helper_job import HelperJobs

        unread: list = []
        total = len(CW.pages_of(req["projects"], unread))
        parts = helper_budget.parts_for(total, "check")
        work = req["work"] = CW.work_of(req["projects"], parts, [])
        req["unread"] = unread
        job = HelperJobs(
            self,
            CW.command,
            req,
            data_dir("check"),
            parts,
            total,
            lambda answers: CW.merge(answers, work),
            label="Check Project",
            stream=True,
            reads=True,
        )
        if not self._helper.run(
            job,
            finished=self.take,
            failed="The pages could not be checked.",
            progress=lambda i, n, name: (
                "Checking the project's tables…"
                if name == CW.TABLES
                else "Checking page %d of %d (%s)…" % (i + 1, n, name)
            ),
        ):
            return False
        self._checked_off = off
        self._rows, self._answer, self._checked = [], {}, ""
        self._update()
        return True

    def run(self) -> None:
        self.check()

    def stop(self) -> None:
        self._helper.stop()

    def searching(self) -> bool:
        return self._helper.running()

    def take(self, res: dict) -> None:
        """Show a check's answer (check_worker.check)."""
        if res.get("error"):
            self._rows, self._answer = [], {}
            self._checked = "failed"
            self._helper.say("The pages could not be checked: %s" % res["error"], failed=True)
            self._update()
            return
        self._checked = "stopped" if res.get("stopped") else "checked"
        self._rows, self._answer = list(res.get("rows") or ()), res
        self._sort()
        self._before, self._after_check = self._after_check, ""
        self._listed = self.rows()
        self._say_answer()
        self._update()

    def _say_answer(self) -> None:
        """The status line of the check held, with how many of its findings are listed."""
        res = self._answer
        parts = [self._before] if self._before else []
        parts.append(
            "%s on %s checked."
            % (
                panel_kit.count_text(len(self._listed), len(self._rows), "finding"),
                plural(int(res.get("checked") or 0), "page"),
            )
        )
        if self.renames:
            parts.append("%s to renamed pages." % plural(len(self.references()), "reference"))
        if res.get("more"):
            parts.append("Only the first %d are listed." % len(res.get("rows") or ()))
        for proj, why in (res.get("engine") or {}).items():
            parts.append("The Cicode of %s was not compiled: %s." % (proj, str(why).rstrip(".")))
        if res.get("failed"):
            parts.append("Not read: %s." % "; ".join(res["failed"][:3]))
        if res.get("stopped"):
            parts.append("Stopped before every page was checked.")
        self._said = " ".join(parts)
        self._helper.say(self._said)

    # -- going to a finding --------------------------------------------------------------------
    def _open_at(self, r: dict):
        """(the page of row ``r`` opened, where its object is on it now), None when said why
        not."""
        if r.get("table") or r.get("file") or self._open_page is None:
            return None
        try:
            doc = self._open_page(r["page"])
        except Exception as e:  # noqa: BLE001 -- swallow-ok: said in the status line
            self._helper.say("%s could not be opened: %s" % (r["name"], e), failed=True)
            return None
        index = int(r["index"])
        an = int(r.get("an") or -1)
        if index >= 0 and an >= 1:
            # (the page may have changed since the check: its AN, not its place)
            at = [i for i, o in enumerate(doc.page.objects) if getattr(o, "an", -1) == an]
            if len(at) != int(r.get("an_count") or 1):
                self._helper.say(
                    "%s has changed since the check: the object with AN %d is not certain. Check again."
                    % (r["name"], an),
                    failed=True,
                )
                return None
            index = at[int(r.get("an_at") or 0)]
        return doc, index

    def go_to(self, row: Row) -> None:
        got = self._open_at(row.data)
        if got is not None and self._goto is not None:
            self._goto(*got, row.data)

    def properties(self, row: Row) -> None:
        got = self._open_at(row.data)
        if got is not None and self._show_properties is not None:
            self._show_properties(*got, row.data)

    def edit_definition(self, row: Row) -> None:
        if self._edit_definition is not None:
            self._edit_definition(row.genie, row.data["page"])

    # -- replacing the references ------------------------------------------------------------
    def _open_doc(self, path: str):
        key = path_key(path)
        for d in self._documents() or ():
            if getattr(d, "path", "") and path_key(d.path) == key:
                return d
        return None

    def replace_references(self) -> bool:
        """Give each listed reference the new name: open pages in their tabs, closed pages in a
        helper process (backed up, then saved). False when there is nothing to do."""
        from ...workers import check_worker as CW

        refs = self.shown_references()
        if not refs or self._helper.running():
            return False
        from ..jobs.update_run import UpdatePagesRun

        running = UpdatePagesRun.busy_text("Replace the references")
        if running:
            self._helper.say(running, failed=True, log=False)
            return False
        tables = [
            {
                "table": r["table"],
                "record": r["record"],
                "field": r["field"],
                "line": r.get("line", 0),
                "column": r.get("column", 0),
                "old": r["subject"],
                "new": self.renames[r["subject"].lower()],
                "name": r["name"],
                "object": r["object"],
            }
            for r in refs
            if r.get("table")
        ]
        files = [
            {
                "file": r["file"],
                "line": r.get("line", 0),
                "column": r.get("column", 0),
                "old": r["subject"],
                "new": self.renames[r["subject"].lower()],
            }
            for r in refs
            if r.get("file")
        ]
        edits: Dict[str, list] = {}
        for r in refs:
            if (
                r.get("table")
                or r.get("file")
                or r["an"] < 1
                or not r["field"]
                or int(r.get("column") or 0) < 1
            ):
                continue
            edits.setdefault(r["page"], []).append(
                {
                    "page": r["page"],
                    "name": r["name"],
                    "an": r["an"],
                    "field": r["field"],
                    "old": r["subject"],
                    "new": self.renames[r["subject"].lower()],
                    "line": r.get("line", 0),
                    "column": r.get("column", 0),
                    "input": r.get("input", ""),
                    "root": r.get("root", -1),
                }
            )
        from ...infra import backups

        backup = backups.new_folder("references")
        self._backup = backup
        changed, read_only = [], 0
        replaced, problems = CW.replace_in_tables(tables, backup) if tables else (0, [])
        if files:
            k, more = CW.replace_in_files(files, backup)
            replaced += k
            problems += more
        closed = []
        for path, es in edits.items():
            doc = self._open_doc(path)
            if doc is None:
                closed.extend(es)
                continue
            rep = CW.replace_in(doc, es)
            replaced += rep.replaced
            read_only += rep.read_only
            problems += rep.problems
            if rep.replaced:
                changed.append(doc)
        if changed and self._replaced is not None:
            self._replaced(changed)
        self._open_result = (replaced, read_only, problems)
        if not closed:
            self._replace_done({})
            return True
        from ...infra.paths import data_dir
        from ..jobs.helper_job import HelperJob, builder_open_pages

        req = {
            "format": CW.FORMAT,
            "mode": "replace",
            "edits": closed,
            "backup": backup,
            "builder_open": builder_open_pages(),
        }
        job = HelperJob(
            self,
            CW.command,
            req,
            data_dir("check"),
            skip_paths=lambda: [d.path for d in self._documents() or ()],
            label="Replace References",
            writes="Replace References",
        )
        self._helper.stop_button.setToolTip(STOP_REPLACE)
        self._replacing = True
        if not self._helper.run(
            job,
            finished=self._replace_done,
            failed="The closed pages could not be changed.",
            progress=lambda i, n, name: "Replacing in page %d of %d (%s)…" % (i + 1, n, name),
        ):
            self._replacing = False
            self._helper.stop_button.setToolTip(STOP_CHECK)
            return False
        self._update()
        return True

    #: Replace References runs in its helper (closing the window waits for its answer)
    _replacing = False
    #: the window is closing: the answer goes to the window's messages only
    _closing = False
    #: the backup of the last Replace References ('' none)
    _backup = ""

    def _replace_done(self, res: dict) -> None:
        """Say what Replace References did, then check again (the list shows what is left);
        when it was stopped, say so and leave the check to the user. The result also goes to
        the window's messages, with the pages saved."""
        self._replacing = False
        self._helper.stop_button.setToolTip(STOP_CHECK)
        replaced, read_only, problems = self._open_result
        replaced += int(res.get("replaced") or 0)
        read_only += int(res.get("read_only") or 0)
        problems = problems + list(res.get("problems") or ())
        parts = []
        if replaced or not res.get("updated"):  # (a run that failed gives the pages only)
            parts.append(
                "%d reference%s given the new name%s."
                % (replaced, "" if replaced == 1 else "s", "" if replaced == 1 else "s")
            )
        if read_only:
            parts.append("%d cannot be changed here: change them in their genie." % read_only)
        if res.get("updated"):
            parts.append(
                "Saved %d closed page%s, each backed up first."
                % (len(res["updated"]), "" if len(res["updated"]) == 1 else "s")
            )
        if res.get("failed"):
            parts.append("Could not change: %s." % "; ".join(res["failed"][:3]))
        if res.get("skipped_open"):
            parts.append("Left (opened in the editor meanwhile): %s." % ", ".join(res["skipped_open"]))
        if res.get("open_in_builder"):
            parts.append("Left (open in the Graphics Builder): %s." % ", ".join(res["open_in_builder"]))
        parts.extend(problems[:3])
        if res.get("error"):
            what = "other closed pages" if res.get("updated") else "closed pages"
            parts.append("The %s could not be changed: %s" % (what, res["error"]))
        if res.get("stopped"):
            parts.append("Stopped before every page was changed. Click Check Again to list what is left.")
        said = " ".join(parts)
        self._tell_replaced(said, res)
        if self._closing:
            return
        self._update()
        if not res.get("stopped") and self.check():
            self._after_check = said
        else:
            self._helper.say(said)

    def _tell_replaced(self, said: str, res: dict) -> None:
        """Replace References' result in the window's messages: it stays after this window
        closes, with the pages saved and the backup."""
        from ...infra import backups
        from ..notify import notify

        backup = self._backup if os.path.isdir(self._backup) else ""
        if backup:
            try:
                backups.seal(backup)
                backups.prune()
            except Exception:  # noqa: BLE001
                from ...infra.logsetup import note_exception

                note_exception("findings_project._tell_replaced")
        saved = [str(x) for x in res.get("updated") or ()]
        detail = "\n".join(
            x
            for x in (
                "Saved: %s." % ", ".join(saved) if saved else "",
                "Backup: %s" % backup if backup else "",
            )
            if x
        )
        failed = bool(res.get("failed") or res.get("error") or res.get("stopped"))
        notify(
            self.parent(),
            "Replace References: " + said,
            "warning" if failed else "success",
            key="references",
            detail=detail,
        )

    def close(self) -> None:
        """The window closes: a check stops; the closed pages being changed are waited for (it
        stops after the page in hand, and what was saved is told in the window's messages)."""
        if self._replacing and self._helper.running():
            self._closing = True
            self._helper.close(wait=True)
        else:
            self._helper.close()
