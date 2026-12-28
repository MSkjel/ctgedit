"""The window's side of the Findings panel: Check Page, Check Workspace, the checks after a save,
Next Finding and what Go To shows (ui/panels/findings lists them)."""

from __future__ import annotations

import contextlib
import os
import re

from PySide6 import QtCore, QtWidgets

from ...infra.logsetup import note_exception as _note_exc
from ..main_window_base import ElementDocument, editor_windows
from ..notify import say
from ..prefs.keymap import menu_path
from .open_tabs import window_with
from .texts import CHECK_AGAIN, NO_LONGER_ON_PAGE, OPEN_PAGE_FIRST


class FindingsCommands:
    """MainWindow's checks and their findings."""

    def _build_findings_dock(self) -> None:
        """The Findings panel (hidden: a check or a compile opens it)."""
        from ..panels.findings import FindingsPanel
        from ..panels.findings_project import ProjectSource
        from ..panels.findings_sources import CompileSource, PageSource, WorkspaceSource

        project = ProjectSource(
            self,
            documents=self.all_open_documents,
            open_page=self.open_shown,
            goto=self._goto_project_finding,
            replaced=self._find_replaced,
            properties=self._project_finding_properties,
            definition=self._edit_finding_definition,
            project_dir=self._shown_project_dir,
        )
        self.findings = FindingsPanel(
            [PageSource(self), project, CompileSource(self), WorkspaceSource(self)], self
        )
        d = QtWidgets.QDockWidget("Findings", self)
        d.setObjectName("dock_findings")
        d.setWidget(self.findings)
        self.addDockWidget(QtCore.Qt.BottomDockWidgetArea, d)
        d.hide()
        self.dock_findings = d

    def _shown_project_dir(self) -> str:
        """The folder of the page shown ('' for none, or a library element)."""
        path = str(getattr(self.doc, "path", "") or "")
        return os.path.dirname(os.path.abspath(path)) if path.lower().endswith(".ctg") else ""

    def _check_project_command(self, project_dir: str = "", includes: bool = False, renames=None) -> None:
        """Project > Check Project; with ``renames`` (Rename Pages) it checks at once."""
        project = self.findings.sources["project"]
        project.open_for(project_dir or self._shown_project_dir(), includes, renames)
        self._show_findings("project")

    def _check_workspace(self, show: bool = True, doc=None):
        """Project > Check Workspace: the workspace checks of ``doc`` (default:
        the open page) into the Findings panel (sa_workspace; they
        only report). Returns the report (None = could not run)."""
        doc = doc if doc is not None else self.doc
        from ..notify import notify, open_log_action

        if doc is None or isinstance(doc, ElementDocument):
            if show:
                say(self, OPEN_PAGE_FIRST, "warning")
            return None
        from ..panels.sa_checks import run_checks

        rep = run_checks(doc)
        if rep is None:
            if show:
                notify(
                    self,
                    "The workspace checks could not run.",
                    "error",
                    actions=[open_log_action()],
                    key="checks:workspace",
                )
            return None
        doc.ui.sa_report = rep  # the panel shows it again on this tab
        self._follow_findings()
        if show:
            self._show_findings("workspace")
            if not rep.panes:
                notify(self, "%s has no Situational Awareness panes." % rep.page, key="checks:workspace")
            else:
                summary = rep.summary()
                notify(
                    self,
                    "%s in the workspace of %s." % (summary or "No problems found", rep.page),
                    "warning" if summary else "success",
                    key="checks:workspace",
                )
        return rep

    # ---------------------------------------- Project > Check Page
    def _check_page(self, show: bool = True, doc=None):
        """Project > Check Page: the page checks (ctgedit.features.page_checks) of ``doc`` (default: the
        open page) into the Findings panel, the workspace checks of a page with panes
        added, then the engine compiles every expression and command (ui/expression_check)
        and its errors and warnings (tags and pages the project does not have) are added as
        they come; the last check's stay until then. Returns the report (None = no page)."""
        doc = doc if doc is not None else self.doc
        if doc is None or isinstance(doc, ElementDocument):
            if show:
                say(self, OPEN_PAGE_FIRST, "warning")
            return None
        from ...features import page_checks as PC

        rep = PC.check_document(doc)
        # (the records as checked: a row finds its object again after an edit, PC.resolve)
        records = list(doc.parsed.page.objects)
        # the workspace checks of a page with panes, as rows of the same list
        from ...features import sa_workspace as SA

        if SA.has_panes(doc):
            sa = self._check_workspace(show=False, doc=doc)
            if sa is not None:
                for f in sa.findings:
                    rep.findings.append(
                        PC.Finding(
                            f.level,
                            "Workspace: " + f.message,
                            f.index,
                            f.field,
                            "workspace",
                            (f.pane.name or "(no name)") if f.pane is not None else "(page)",
                        )
                    )
        PC.stamp_records(rep.findings, records)
        rep.carry(doc.ui.page_report)
        doc.ui.page_report = rep
        self._page_report_changed(doc, rep)
        if show:
            self._show_findings("page")
            from ..notify import notify

            summary = rep.summary()
            notify(
                self,
                "%s in %s." % (summary or "No problems found", rep.page),
                "warning" if summary else "success",
                key="checks:page:%s" % doc.path,
            )
        self._compile_page_fields(doc, rep, records)
        return rep

    def _compile_page_fields(self, doc, rep, records=None) -> None:
        """The engine phase: every expression and command field compiled one after the
        other on the project's checker; the errors go into ``rep`` and the panel follows."""
        from ...features import page_checks as PC
        from ..expression_check import checker_for_document

        fields = rep.fields  # (check_document's: the page as checked)
        rep.expressions = len(fields)
        if not fields:
            rep.carried = []
            self._page_report_changed(doc, rep, whole=True)
            return
        checker = checker_for_document(doc)
        if checker is None:
            rep.engine_note = "The expressions were not compiled (no project folder)."
            self._page_report_changed(doc, rep)
            return
        queue = list(fields)
        engine = PC.EngineCheck(doc)
        token = object()
        doc.ui.page_check_token = token
        from ..jobs import tasks

        name = os.path.splitext(os.path.basename(doc.path))[0]

        def stop():
            if getattr(doc.ui, "page_check_token", None) is token:
                doc.ui.page_check_token = None
                rep.engine_note = "The expression check was stopped after %d of %d." % (
                    rep.compiled,
                    rep.expressions,
                )
                self._page_report_changed(doc, rep)
            tasks.end(task)

        task = tasks.begin("expressions", "Checking expressions of %s:" % name, cancel=stop, window=self)
        tasks.progress(task, 0, len(fields))

        def step():
            if getattr(doc.ui, "page_check_token", None) is not token:
                tasks.drop(task)  # (a newer check of the page took over)
                return
            if not queue:
                rep.carried = []
                self._page_report_changed(doc, rep, whole=True)
                tasks.end(task, summary="Checked %d expressions of %s." % (rep.compiled, name))
                return
            f = queue.pop(0)

            def done(result, f=f):
                if getattr(doc.ui, "page_check_token", None) is not token:
                    tasks.drop(task)
                    return
                if result.get("error"):
                    rep.engine_note = "The expressions were not compiled: %s" % result["error"]
                    rep.compiled = rep.expressions
                    queue.clear()
                    self._page_report_changed(doc, rep)
                    tasks.end(
                        task,
                        ok=False,
                        summary="The expressions of %s were not "
                        "compiled: %s." % (name, str(result["error"]).rstrip(".")),
                    )
                    return
                rep.compiled += 1
                tasks.progress(task, rep.compiled, rep.expressions)
                new = engine.add(f, result)
                if records is not None:
                    PC.stamp_records(new, records)
                if new:
                    rep.findings.extend(new)
                    rep.findings.sort(
                        key=lambda x: (
                            {PC.ERROR: 0, PC.WARNING: 1, PC.INFO: 2}.get(x.level, 3),
                            -1 if x.index is None else x.index,
                        )
                    )
                if new or rep.compiled % 10 == 0:
                    self._follow_everywhere()
                step()

            try:
                checker.check(f.text, f.kind, done)
            except Exception:
                tasks.end(task, ok=False)  # (its task does not stay behind)
                raise

        step()

    def _page_report_changed(self, doc, rep, whole: bool = False) -> None:
        """Page ``doc``'s report has more (``whole``: the engine is done): the Findings panel of
        every window follows, and Check Project's findings of a saved page with it."""
        from ...workers.check_worker import page_rows

        self._follow_everywhere()
        if doc.dirty:
            return  # (Check Project's rows are of saved pages)
        for w in editor_windows():
            with contextlib.suppress(RuntimeError):  # (a window being destroyed)
                project = w.findings.sources["project"]
                if project.has_page(doc.path):
                    project.page_checked(doc.path, page_rows(doc, rep.findings), whole, rep.placed)

    def _follow_everywhere(self) -> None:
        for w in editor_windows():
            with contextlib.suppress(RuntimeError):  # (a window being destroyed)
                w._follow_findings()

    def _follow_findings(self) -> None:
        """The Findings panel lists the page shown (its last report)."""
        src = self.findings.source()
        if src.name in ("page", "workspace"):
            src.changed.emit()

    def _show_findings(self, source: str) -> None:
        """Open the Findings panel on ``source`` (a modest height the first time it opens
        docked: the canvas keeps most of the window)."""
        d = self.dock_findings
        self.findings.show_source(source)
        opening = d.isHidden()
        d.show()
        d.raise_()
        if opening and not d.isFloating():
            with contextlib.suppress(Exception):
                self.resizeDocks([d], [min(270, self.height() * 36 // 100)], QtCore.Qt.Vertical)

    def next_finding(self) -> None:
        self._step_finding(1)

    def previous_finding(self) -> None:
        self._step_finding(-1)

    def _step_finding(self, by: int) -> None:
        """Next / Previous Finding: the next row of the Findings panel, shown or not."""
        self._flush_text_edit()
        got = self.findings.step(by)
        if got is None:
            say(
                self,
                "No findings to go to. %s lists them." % menu_path(self.act_check_page, self),
            )
            return
        say(self, "Finding %d of %d: %s" % (*got, self.findings.current().message))

    # ---------------------------------------- going to a finding
    def _show_finding_field(self, index: int, field: str) -> None:
        """Object ``index`` selected in the middle of the canvas, its ``field`` ready to type in
        in the Properties panel."""
        self._goto_preview(index)
        self._reveal_field(field)

    def _reveal_field(self, field: str) -> None:
        from ..panels.properties_parts import field_place

        self.dock_props.show()
        self.dock_props.raise_()
        self.props.reveal_field(field_place(field)[1] or field)

    def _finding_at(self, f):
        """Where the object of page finding ``f`` is now; None, said, when it is gone."""
        from ...features import page_checks as PC

        i = PC.resolve(self.doc, f)
        if i is None:
            say(self, "%s %s" % (NO_LONGER_ON_PAGE, CHECK_AGAIN), "warning")
        return i

    def _goto_page_finding(self, f) -> None:
        """A row of Check Page: its object and field; one about the page: the page's own
        properties."""
        if self.doc is None or f is None:
            return
        if f.index is None:
            self._set_selection([])
            self._reveal_field(f.field)
            return
        i = self._finding_at(f)
        if i is not None:
            self._show_finding_field(*self._where_set(self.doc, i, f.field, f.given))

    @staticmethod
    def _where_set(doc, index: int, field: str, given: bool) -> tuple:
        """(object, field) where a finding of object ``index`` is set: with ``given`` in the
        inputs of the genie the object is in."""
        root = doc.page.outermost_genie(index) if given else None
        return (index, field) if root is None else (root, "")

    def _page_finding_properties(self, f) -> None:
        """Properties of a Check Page row: the object's sheet, or Page Properties."""
        if self.doc is None or f is None:
            return
        i = self._finding_at(f) if f.index is not None else -1
        if i is not None:
            self._finding_sheet(*self._where_set(self.doc, i, f.field, f.given))

    def _edit_finding_definition(self, name: str, page: str) -> None:
        """Open genie or template ``name`` ('library.element') as page ``page`` finds it."""
        from ...format.symbols import SymbolResolver

        library, _dot, element = name.partition(".")
        res = SymbolResolver.for_page_env(page)
        for ext in ("ctl", "ctm", "ctt") if res is not None else ():
            for lib in res.libraries(library, ext):
                if lib.element(element) is not None:
                    self._open_element(lib.path, element)
                    return
        say(self, "%s is not in the libraries of the project." % name, "warning")

    def _finding_sheet(self, index: int, field: str) -> None:
        """Object Properties of object ``index`` (an input field: its owner's Input tab; a
        genie: its inputs), or Page Properties (-1)."""
        if index < 0:
            self.page_properties()
        elif self.doc.page.objects[index].is_genie:
            self._edit_genie_at(index)
        elif (field or "").upper() in ("CMD", "DOWN_CMD", "REPEAT_CMD", "DBLCLK_CMD", "KEY_SEQ"):
            self.edit_input(self._owner_of(index))
        else:
            self._open_sheet_of(index)

    def _goto_project_finding(self, doc, index: int, row: dict) -> None:
        """A row of Check Project: its page's tab, its object and field."""
        win = window_with(doc, first=self)
        if win is not None and win is not self:
            win.bring_to_front()
            win._goto_project_finding(doc, index, row)
            return
        index, field = self._where_set(doc, index, row.get("field") or "", bool(row.get("given")))
        self._find_goto(doc, index)
        if index >= 0 and self.doc is doc:
            self._reveal_field(field)

    def _project_finding_properties(self, doc, index: int, row: dict) -> None:
        win = window_with(doc, first=self)
        if win is not None and win is not self:
            win.bring_to_front()
            win._project_finding_properties(doc, index, row)
            return
        index, field = self._where_set(doc, index, row.get("field") or "", bool(row.get("given")))
        if index >= 0:
            self._find_goto(doc, index)
        if self.doc is doc:
            self._finding_sheet(index, field)

    def _owner_of(self, index: int) -> int:
        from ...format import inputs

        obj = self.doc.page.objects[index]
        if obj.raw.get("_type_code") in inputs.INPUT_TCS and obj.parent is not None:
            return obj.parent
        return index

    def _after_save_checks(self, errors=None) -> None:
        """After a page was saved: a page with findings listed is checked again. One with SA
        panes gets its workspace checks (the panel opens when they find an error or a
        warning; 'Check when saving' in the panel turns this off). The save is never
        changed."""
        from ..panels.sa_checks import check_on_save
        from ...features import sa_workspace as SA

        self._sa_note = ""  # only this save's findings are reported
        doc = self.doc
        if doc is not None and not isinstance(doc, ElementDocument):
            self._recheck_saved(doc)
        if doc is None or isinstance(doc, ElementDocument) or not check_on_save() or not SA.has_panes(doc):
            return
        rep = self._check_workspace(show=False, doc=doc)
        if rep is None:
            return
        serious = rep.count(SA.ERROR) + rep.count(SA.WARNING)
        if not serious:
            return
        found = ", ".join(p for p in rep.summary().split(", ") if "note" not in p)
        if errors is not None:  # Save All: in its summary
            errors.append("%s: the workspace checks found %s (see the Findings panel)." % (rep.page, found))
        else:  # Save / Save As: in their status message
            self._sa_note = "Workspace checks: %s (see the Findings panel)" % found
        self._show_findings("workspace")

    def _recheck_saved(self, doc) -> None:
        """Page ``doc`` was saved: the findings listed of it are looked for again (once the
        save is through), and the last compile's messages of it may be fixed."""
        held = doc.ui.page_report is not None
        for w in editor_windows():
            with contextlib.suppress(RuntimeError):  # (a window being destroyed)
                w.findings.sources["compile"].page_saved(doc.path)
                held = held or w.findings.sources["project"].has_page(doc.path)
        if held:
            QtCore.QTimer.singleShot(0, self, lambda: self._check_page(show=False, doc=doc))

    def _pop_sa_note(self) -> str:
        """The workspace-checks note of the save that just ran, as a
        status-message suffix; '' when none."""
        note, self._sa_note = getattr(self, "_sa_note", ""), ""
        return note

    def _goto_sa_finding(self, f) -> None:
        """A Check Workspace row: select its pane's genie -- found on the
        page as it is NOW (an edit since the check moves records), not by
        the record index the check saw."""
        if self.doc is None or f is None or getattr(f, "pane", None) is None:
            return
        from ...features import sa_workspace as SA

        p = SA.locate_pane(self.doc.page, f.pane)
        if p is None:
            say(
                self,
                "%s is no longer on the page. %s" % (f.pane.label(), CHECK_AGAIN),
                "warning",
            )
            return
        self._goto_preview(p.root)

    def _sa_finding_properties(self, f) -> None:
        """Properties of a Check Workspace row: its pane's sheet, or Page Properties on the
        tab that edits a page finding's field."""
        if self.doc is None or f is None:
            return
        if getattr(f, "pane", None) is None:
            from ..panels.sa_checks import PAGE_TABS

            self._page_properties_tab(PAGE_TABS.get(f.field, ""))
            return
        from ...features import sa_workspace as SA

        p = SA.locate_pane(self.doc.page, f.pane)
        if p is None:
            self._goto_sa_finding(f)  # (says the pane is gone)
            return
        self._open_sheet_of(p.root)

    def _page_properties_tab(self, tab: str = "") -> None:
        """Open Page Properties on ``tab`` (a workspace-check row of the page)."""
        self.page_properties()
        dlg = self._modeless_for("pageprops")
        tabs = getattr(dlg, "_tabs", None)
        if tab and isinstance(tabs, QtWidgets.QTabWidget):
            for k in range(tabs.count()):
                if tabs.tabText(k).replace("&", "") == tab:
                    tabs.setCurrentIndex(k)
                    break

    # ---------------------------------------- compile messages
    def _show_compile_results(self, result, page: str = "") -> None:
        """The messages of a compile in the Findings panel. ``result.project_dir``: the project
        compiled from (its siblings are the messages' projects)."""
        self.findings.sources["compile"].show_result(result, page)
        self._show_findings("compile")

    #: an object's AN in a compile message's context ("AN 45", "AN: 45")
    _AN_RE = re.compile(r"\bAN\s*:?\s*(\d+)\b", re.IGNORECASE)

    def _compile_go_to(self, m, pdir: str = "") -> bool:
        """Go To on a compile message: the page of message ``m`` opened, and its object
        selected when the message names its AN; a Cicode file opened in its program."""
        from ...format.fileio import find_ci

        base = os.path.dirname(os.path.abspath(pdir)) if pdir else ""
        folders = [os.path.join(base, m.project)] if base and m.project else []
        if pdir:
            folders.append(pdir)
        stem, ext = os.path.splitext(m.file)
        found = None
        for d in folders:
            if not os.path.isdir(d):
                continue
            if ext.lower() == ".ci":
                found = find_ci(d, m.file)
            else:
                found = find_ci(d, stem + ".ctg")
            if found:
                break
        if not found:
            say(self, "%s was not found in project %s." % (m.file, m.project or "?"), "warning")
            return False
        if ext.lower() == ".ci":
            from ..dialog.quick_open import open_cicode_file

            open_cicode_file(self, found)
            if m.line:
                say(self, "The message is at line %d of %s." % (m.line, os.path.basename(found)))
            return True
        try:
            doc = self.open_shown(found)
        except Exception as e:  # noqa: BLE001 -- said
            _note_exc("findings_commands._compile_go_to")
            say(self, "%s could not be opened: %s" % (os.path.basename(found), e), "warning")
            return False
        hit = self._AN_RE.search(" ".join((m.context or "", m.message or "")))
        if hit is None:
            return True
        an = int(hit.group(1))
        at = [i for i, o in enumerate(doc.page.objects) if getattr(o, "an", -1) == an]
        if not at:
            say(self, "No object has AN %d on %s now." % (an, os.path.basename(found)), "warning")
            return True
        self._find_goto(doc, at[0])
        return True
