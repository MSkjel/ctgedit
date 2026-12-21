"""Tools > Check Project, and Rename Pages' Replace References."""

from __future__ import annotations

from ...infra.paths import path_key

from ..names import plural

import os
from typing import Callable, Dict, List, Optional

from PySide6 import QtCore, QtWidgets


_LEVEL_ORDER = {"error": 0, "warning": 1, "info": 2}
STOP_CHECK = "Stop checking: the findings so far stay"
STOP_REPLACE = "Stop replacing after the current page; the pages saved so far stay changed"


class CheckProjectDialog(QtWidgets.QDialog):
    """Check Page on every page of a project, run in a helper process. With ``renames``
    (Rename Pages' {old: new}) it can replace the references to the renamed pages."""

    def __init__(
        self,
        parent=None,
        project_dir: str = "",
        *,
        renames: Optional[Dict[str, str]] = None,
        includes: bool = False,
        documents: Optional[Callable] = None,
        open_page: Optional[Callable] = None,
        goto: Optional[Callable] = None,
        replaced: Optional[Callable] = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Check Project")
        #: Rename Pages' renames, {old lower case: new}
        self.renames = {k.lower(): v for k, v in (renames or {}).items()}
        #: () -> the open documents
        self._documents = documents or (lambda: [])
        #: open_page(path) -> its document (raises, the reason in its text); goto(doc, index)
        self._open_page, self._goto = open_page, goto
        #: replaced(docs): the open pages a replace changed
        self._replaced = replaced
        self._rows: List[dict] = []
        #: Replace References in the open pages: (replaced, read only, problems)
        self._open_result = (0, 0, [])
        #: the last replace's summary, shown before the next check's
        self._after_check = ""
        from ..pick_fields import ProjectScopeField
        from ..style.theme import SearchField, note_label, search_placeholder, set_primary

        lay = QtWidgets.QVBoxLayout(self)
        top = QtWidgets.QFormLayout()
        self._scope = ProjectScopeField(
            os.path.join(project_dir, "_") if project_dir else "",
            what="The project whose pages are checked",
            horizontal=True,
            remember="check",
            fixed=bool(self.renames),
        )
        if self.renames:
            self._scope.includes.setChecked(bool(includes))
        top.addRow("Project:", self._scope)
        self._filter = SearchField(
            search_placeholder("findings"), regex_key="Check Project filter", enter_filters=True
        )
        self._filter.setToolTip("Show only the findings whose page, object or text contains this")
        self._only_refs = QtWidgets.QCheckBox("Only references to renamed pages")
        self._only_refs.setVisible(bool(self.renames))
        self._only_refs.setChecked(bool(self.renames))
        show = QtWidgets.QHBoxLayout()
        show.addWidget(self._filter, 1)
        show.addWidget(self._only_refs)
        from ..panels.check_filter import CheckFilterButton, signals as _filter_signals

        self._kinds = CheckFilterButton(self)
        show.addWidget(self._kinds)
        top.addRow("Show:", show)
        lay.addLayout(top)

        self._list = QtWidgets.QTreeWidget()
        self._list.setColumnCount(3)
        self._list.setHeaderLabels(["Page", "Object", "Problem"])
        self._list.setMinimumHeight(self._list.fontMetrics().height() * 12)
        from .lists import result_view

        result_view(self._list, "CheckProjectDialog/findings")
        self._list.itemDoubleClicked.connect(lambda *_a: self.go_to())
        self._list.currentItemChanged.connect(lambda *_a: self._sync_buttons())
        from ..style.theme import empty_state

        # (an empty list says why: not checked yet, checking, no problems, or all filtered out)
        self._empty = empty_state("", "")
        self._results = QtWidgets.QStackedWidget()
        self._results.addWidget(self._list)
        self._results.addWidget(self._empty)
        #: '' not checked yet, 'checked', 'stopped' (part checked), 'failed'
        self._checked = ""
        #: what the filter hid when the last check started (not looked for)
        self._checked_off: frozenset = frozenset()
        lay.addWidget(self._results, 1)

        self._status = note_label("", "text_dim", self)
        self._status.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        srow = QtWidgets.QHBoxLayout()
        srow.addWidget(self._status, 1)
        from ..jobs.helper_job import DialogJob

        self._helper = DialogJob(self._status, STOP_CHECK)
        srow.addWidget(self._helper.stop_button)
        srow.addWidget(self._helper.log_button)
        lay.addLayout(srow)

        self._b_check = QtWidgets.QPushButton("Check")
        self._b_check.setToolTip("Check the project's saved pages, tables and Cicode files")
        self._b_check.clicked.connect(self.check)
        self._b_goto = QtWidgets.QPushButton("Go To")
        self._b_goto.setToolTip("Open the page of the selected row and select its object")
        self._b_goto.clicked.connect(self.go_to)
        self._b_replace = QtWidgets.QPushButton("Replace References")

        self._b_replace.setToolTip(
            "Give each reference shown the page's new name. Files and tables are backed up first"
        )
        self._b_replace.clicked.connect(self.replace_references)
        from ..dialog_buttons import close_buttons

        # (Go To and Replace References left; Check, the window's run, right beside Close, as
        # Rename Pages has Rename)
        box = close_buttons(self, extra=(self._b_goto, self._b_replace))
        box.addButton(self._b_check, QtWidgets.QDialogButtonBox.AcceptRole)
        self._b_replace.setVisible(bool(self.renames))  # (after the box showed its buttons)
        box.button(QtWidgets.QDialogButtonBox.Close).setDefault(False)
        box.button(QtWidgets.QDialogButtonBox.Close).setAutoDefault(False)
        self._b_goto.setAutoDefault(False)
        self._b_replace.setAutoDefault(False)
        set_primary(self._b_check).setDefault(True)
        lay.addWidget(box)

        self._filter.searchChanged.connect(lambda _t: self._fill())
        self._filter.regex_toggle.toggled.connect(lambda _on: self._fill())
        self._only_refs.toggled.connect(lambda _on: self._fill())
        _filter_signals.changed.connect(self._filter_changed)
        self._scope.changed.connect(self._scope_changed)
        self.setMinimumWidth(640)
        self.resize(900, 560)
        # (the check starts when asked: it reads every page of the project; the empty list
        # says how)
        self._sync_empty()
        self._sync_buttons()

    # -- the rows ------------------------------------------------------------------------
    def rows(self) -> List[dict]:
        """The findings (check_worker's rows), as the list holds them."""
        return list(self._rows)

    def references(self) -> List[dict]:
        """The rows naming a renamed page the project no longer has."""
        return [
            r for r in self._rows if r.get("code") == "page" and r.get("subject", "").lower() in self.renames
        ]

    def _shown(self) -> List[dict]:
        from ...features import check_kinds as CK
        from ..panels.check_filter import checks_off

        rows = self.references() if self._only_refs.isChecked() else self._rows
        m = self._filter.matcher()
        off = self._off_for(checks_off())
        return [
            r
            for r in rows
            if CK.shown(r.get("code", ""), r.get("level", ""), off)
            and m(r["name"], r["object"], r["message"], r.get("project", ""))
        ]

    def _off_for(self, off) -> frozenset:
        """The filter as this window applies it: with renamed pages, the references to them
        are always looked for (Replace References changes them)."""
        if self.renames:
            return frozenset(off) - {"page", "level:warning"}
        return frozenset(off)

    def _filter_changed(self, off) -> None:
        """The filter changed: the list shows through it; what the last check skipped needs
        another check."""
        try:
            self._fill()
            if self._checked and set(self._checked_off) - set(self._off_for(off)):
                self._helper.say("Check again to look for what the filter shows now.")
        except RuntimeError:  # swallow-ok: the window is being destroyed
            pass

    def shown_references(self) -> List[dict]:
        """The references the list shows: those Replace References changes."""
        refs = {id(r) for r in self.references()}
        return [r for r in self._shown() if id(r) in refs]

    def _fill(self) -> None:
        from ..notify import level_icon

        self._list.clear()
        items = []
        for r in self._shown():
            it = QtWidgets.QTreeWidgetItem([r["name"], r["object"], r["message"]])
            it.setIcon(2, level_icon(r["level"]))
            it.setToolTip(0, r["page"])
            it.setToolTip(2, r["message"])
            it.setData(0, QtCore.Qt.UserRole, r)
            items.append(it)
        self._list.addTopLevelItems(items)
        from ..tables import refit

        refit(self._list)
        self._sync_empty()
        self._sync_buttons()

    def empty_text(self) -> str:
        """What the empty list says ('' when it lists findings)."""
        if self._list.topLevelItemCount():
            return ""
        if (
            self._helper.running()
            and self._helper.job is not None
            and self._helper.job.label == "Check Project"
        ):
            return "Checking the project…"
        if self._checked == "failed":
            return "The pages could not be checked. The line below says why."
        if self._checked not in ("checked", "stopped"):
            return "Not checked yet. Click Check to check the project."
        if not self._rows:
            if self._checked == "stopped":
                return "Stopped. No problems found in the pages checked so far."
            return "No problems found."
        if self._only_refs.isChecked() and not self.references():
            return "No references to renamed pages found."
        return "No findings match the filter."

    def _sync_empty(self) -> None:
        text = self.empty_text()
        self._empty.set_text(text)
        self._results.setCurrentWidget(self._empty if text else self._list)

    def current_row(self) -> Optional[dict]:
        it = self._list.currentItem()
        return it.data(0, QtCore.Qt.UserRole) if it is not None else None

    def _sync_buttons(self) -> None:
        from ..style.theme import enable

        busy = self._helper.running()
        # (a check stops when the project changes; a replace runs to its end)
        self._scope.setEnabled(not (busy and self._helper.job.label != "Check Project"))
        enable(
            self._b_check,
            not busy and bool(self._scope.project_dirs()),
            "" if busy else "Pick a project first.",
        )
        row = self.current_row()
        enable(
            self._b_goto,
            row is not None and not row.get("table") and not row.get("file"),
            "Pick a finding on a page."
            if row is None
            else "This finding is in a project table or a Cicode file.",
        )
        self._b_replace.setEnabled(not busy and bool(self.shown_references()))

    def _scope_changed(self) -> None:
        if self._helper.running() and self._helper.job.label == "Check Project":
            self._helper.close()  # (its findings are another project's)
        self._rows = []
        self._checked = ""
        self._fill()
        self._helper.say("")

    # -- checking ----------------------------------------------------------------------------
    def check(self) -> bool:
        """Check the project's pages in a helper process (False: one runs already)."""
        from ...infra.paths import data_dir
        from ...workers import check_worker as CW
        from ..jobs.helper_job import HelperJob
        from ..simulate.window import engine_setting

        if self._helper.running():
            return False
        from ..panels.check_filter import checks_off

        off = self._off_for(checks_off())
        req = {
            "format": CW.FORMAT,
            "projects": self._scope.project_dirs(),
            "engine": engine_setting() or "",
            # (the kinds and levels the filter hides: not looked for)
            "off": sorted(off),
        }
        # (several helpers, each on a run of pages, as far as the budget of every job's
        # helpers goes: Settings > Jobs > Helper processes)
        from ..jobs import helper_budget
        from ..jobs.helper_job import HelperJobs

        try:
            total = len(CW.pages_of(req["projects"]))
        except Exception:  # noqa: BLE001 -- swallow-ok: one helper then, which says what failed
            total = 0
        parts = helper_budget.parts_for(total)
        if parts > 1:
            job = HelperJobs(
                self, CW.command, req, data_dir("check"), parts, total, CW.merge, label="Check Project"
            )
        else:
            job = HelperJob(self, CW.command, req, data_dir("check"), label="Check Project")
        if not self._helper.run(
            job,
            finished=self.take,
            failed="The pages could not be checked.",
            progress=lambda i, n, name: (
                "Checking the project's tables…"
                if i >= n
                else "Checking page %d of %d (%s)…" % (i + 1, n, name)
            ),
        ):
            return False
        self._checked_off = off
        self._rows = []
        self._fill()
        return True

    def stop(self) -> None:
        self._helper.stop()

    def searching(self) -> bool:
        return self._helper.running()

    def take(self, res: dict) -> None:
        """Show a check's answer (check_worker.check)."""
        if res.get("error"):
            self._rows = []
            self._checked = "failed"
            self._fill()
            self._helper.say("The pages could not be checked: %s" % res["error"], failed=True)
            return
        self._checked = "stopped" if res.get("stopped") else "checked"
        rows = list(res.get("rows") or ())
        rows.sort(
            key=lambda r: (
                _LEVEL_ORDER.get(r["level"], 3),
                r["project"].lower(),
                r["name"].lower(),
                r["index"],
            )
        )
        self._rows = rows
        self._fill()
        parts = []
        n = int(res.get("checked") or 0)
        parts.append(
            "%d finding%s on %d page%s checked."
            % (len(rows), "" if len(rows) == 1 else "s", n, "" if n == 1 else "s")
        )
        if self.renames:
            k = len(self.references())
            parts.append("%s to renamed pages." % (plural(k, "reference")))
        if res.get("more"):
            parts.append("Only the first %d are listed." % len(rows))
        for proj, why in (res.get("engine") or {}).items():
            parts.append("The Cicode of %s was not compiled: %s." % (proj, str(why).rstrip(".")))
        if res.get("failed"):
            parts.append("Not read: %s." % "; ".join(res["failed"][:3]))
        if res.get("stopped"):
            parts.append("Stopped before every page was checked.")
        before, self._after_check = self._after_check, ""
        self._helper.say(" ".join(([before] if before else []) + parts))

    # -- going to a finding --------------------------------------------------------------------
    def go_to(self) -> None:
        r = self.current_row()
        if r is None or r.get("table") or r.get("file") or self._open_page is None:
            return
        try:
            doc = self._open_page(r["page"])
        except Exception as e:  # noqa: BLE001 -- swallow-ok: said in the status line
            self._helper.say("%s could not be opened: %s" % (r["name"], e), failed=True)
            return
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
                return
            index = at[int(r.get("an_at") or 0)]
        if self._goto is not None:
            self._goto(doc, index)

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

        self._filter.flush()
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
                    "column": r.get("column", 0),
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
        job = HelperJob(self, CW.command, req, data_dir("check"), label="Replace References")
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
        self._sync_buttons()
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
        parts = [
            "%d reference%s given the new name%s."
            % (replaced, "" if replaced == 1 else "s", "" if replaced == 1 else "s")
        ]
        if read_only:
            parts.append("%d cannot be changed here: change them in their genie." % read_only)
        if res.get("updated"):
            parts.append(
                "Saved %d closed page%s, each backed up first."
                % (len(res["updated"]), "" if len(res["updated"]) == 1 else "s")
            )
        if res.get("failed"):
            parts.append("Could not change: %s." % "; ".join(res["failed"][:3]))
        if res.get("open_in_builder"):
            parts.append("Left (open in the Graphics Builder): %s." % ", ".join(res["open_in_builder"]))
        parts.extend(problems[:3])
        if res.get("error"):
            parts.append("The closed pages could not be changed: %s" % res["error"])
        if res.get("stopped"):
            parts.append("Stopped before every page was changed. Click Check to list what is left.")
        said = " ".join(parts)
        self._tell_replaced(said, res)
        if self._closing:
            return
        self._sync_buttons()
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

                note_exception("check_project._tell_replaced")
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

    def done(self, r) -> None:
        if self._replacing and self._helper.running():
            # (the closed pages being changed: stopped after the page in hand, and what was
            # saved is told in the window's messages)
            self._closing = True
            self._helper.close(wait=True)
        else:
            self._helper.close()
        super().done(r)
