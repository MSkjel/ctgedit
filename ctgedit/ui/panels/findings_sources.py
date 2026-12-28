"""The findings of the page shown (Check Page, Check Workspace) and of the last compile, as
sources of the Findings panel (ui/panels/findings). ``host``: the editor window."""

from __future__ import annotations

import os
from typing import List

from PySide6 import QtWidgets

from ...infra.paths import path_key
from . import panel_kit
from .findings import IN_GENIE, LEVEL_RANK, Row, Source, set_in


#: the kinds whose field is not where they are set (one names a genie's input itself)
NOT_BY_FIELD = ("click_covered", "genie_levels_wrong", "genie_levels_stale", "genie_input_empty")


def found_text(rows) -> str:
    """'2 errors, 1 warning' of ``rows``, else 'no problems found'."""
    from ...features.page_checks import count_summary

    return count_summary(lambda lv: sum(1 for r in rows if r.level == lv)) or "no problems found"


def place_text(key: str) -> str:
    """'Properties > Input > Up command' for a field the Properties panel has a row for."""
    from .properties_parts import field_place

    section, _key, label = field_place(key)
    return "Properties > %s > %s" % (section, label) if section else ""


def field_text(key: str) -> str:
    """The Field column of stored key ``key``."""
    from .properties_parts import field_place

    return field_place(key)[2] if key else ""


class _DocSource(Source):
    """The last report of the page shown (kept with its document)."""

    #: DocumentUiState's attribute that holds the report
    report_key = ""

    def __init__(self, host):
        super().__init__(host)
        self._host = host

    def report(self):
        from ...editing import ui_state

        doc = self._host.doc
        return getattr(ui_state(doc), self.report_key) if doc is not None else None

    def has_results(self) -> bool:
        return self.report() is not None

    def _page(self) -> str:
        return os.path.splitext(os.path.basename(self._host.doc.path))[0]

    def _element_text(self) -> str:
        from ...editing import ElementDocument

        doc = self._host.doc
        if isinstance(doc, ElementDocument):
            return "%s is a library element. These checks are for pages." % doc.display_name
        return ""

    def run_blocked(self) -> str:
        if self._host.doc is None:
            return "Open a page first."
        return "These checks are for pages." if self._element_text() else ""


class PageSource(_DocSource):
    """Project > Check Page."""

    name, title = "page", "Page"
    columns = ("", "Object", "Field")
    help_topic = "troubleshooting#check-page"
    run_tip = "Run the checks on the open page now"
    report_key = "page_report"

    def __init__(self, host):
        super().__init__(host)
        self.display = panel_kit.panel_button(
            "Check Page Display",
            lambda: host._check_page_display(),
            icon_name="check_display",
            tip="Compare this window's drawing with a fresh read of the page",
        )

    def widgets(self) -> list:
        return [self.display]

    def rows(self) -> List[Row]:
        rep = self.report()
        if rep is None:
            return []
        out = []
        for f in rep.shown():
            out.append(
                Row(
                    f.level,
                    f.message,
                    object=f.label or "(page)",
                    field=field_text(f.field) if f.code != "genie_input_empty" else f.field,
                    code=f.code,
                    data=f,
                    place=self._place(f),
                    subject=f.subject,
                    **{k: getattr(f, name) for k, name in IN_GENIE.items()},
                )
            )
        return out

    def placed(self) -> dict:
        rep = self.report()
        return rep.placed if rep is not None else {}

    def _place(self, f) -> str:
        if f.code in NOT_BY_FIELD or f.index is None:
            return ""
        if f.genie:
            return set_in(f.genie, f.given, f.input, f.root)
        return place_text(f.field)

    def summary(self, shown: List[Row]) -> str:
        rep = self.report()
        if rep is None:
            return ""
        text = "%s: %s." % (rep.page, found_text(shown))
        hidden = len(rep.shown()) - len(shown)
        if hidden:
            text += " %d hidden by the filter." % hidden
        if rep.expressions:
            if rep.engine_note:
                text += " " + rep.engine_note
            elif rep.compiled < rep.expressions:
                text += " Compiling %d of %d expressions…" % (rep.compiled, rep.expressions)
            else:
                text += " %d expression%s compiled." % (rep.expressions, "" if rep.expressions == 1 else "s")
        return text

    def empty_text(self) -> str:
        if self._host.doc is None:
            return "Open a page to check it."
        if self._element_text():
            return self._element_text()
        if self.report() is None:
            return "%s has not been checked yet. Click Check to check it." % self._page()
        return "No problems found."

    def run(self) -> None:
        self._host._check_page(show=True)

    def go_to(self, row: Row) -> None:
        self._host._goto_page_finding(row.data)

    def properties(self, row: Row) -> None:
        self._host._page_finding_properties(row.data)

    def edit_definition(self, row: Row) -> None:
        self._host._edit_finding_definition(row.genie, self._host.doc.path)


class WorkspaceSource(_DocSource):
    """Project > Check Workspace: the Situational Awareness panes of the page shown."""

    name, title = "workspace", "Workspace"
    columns = ("", "Pane", "")
    help_topic = "situational-awareness#workspace-checks"
    levels_only = True
    run_tip = "Check the open page's panes now (without saving)"
    report_key = "sa_report"

    def __init__(self, host):
        super().__init__(host)
        from ..prefs.settings import app_settings
        from .sa_checks import CHECK_ON_SAVE, check_on_save

        self.on_save = QtWidgets.QCheckBox("Check when saving")
        self.on_save.setToolTip("Check the workspace when a page with panes is saved")
        self.on_save.setChecked(check_on_save())
        self.on_save.toggled.connect(lambda on: app_settings().setValue(CHECK_ON_SAVE, bool(on)))

    def widgets(self) -> list:
        return [self.on_save]

    def rows(self) -> List[Row]:
        rep = self.report()
        return [
            Row(
                f.level,
                f.message,
                object=(f.pane.name or "(no name)") if f.pane is not None else "(page)",
                data=f,
            )
            for f in (rep.findings if rep is not None else ())
        ]

    def summary(self, shown: List[Row]) -> str:
        from ..names import plural

        rep = self.report()
        if rep is None or not rep.panes:
            return ""
        kind = "workspace master page" if rep.master else "page"
        text = "%s (%s, %s): %s." % (rep.page, kind, plural(len(rep.panes), "pane"), found_text(shown))
        hidden = len(rep.findings) - len(shown)
        return text + (" %d hidden by the filter." % hidden if hidden else "")

    def empty_text(self) -> str:
        from .sa_checks import has_panes

        doc, rep = self._host.doc, self.report()
        if doc is None:
            return "Open a page to check it."
        if self._element_text():
            return self._element_text()
        if (rep is not None and not rep.panes) or (rep is None and not has_panes(doc)):
            return "%s has no Situational Awareness panes." % self._page()
        if rep is None:
            return "%s has not been checked yet. Click Check to check it." % self._page()
        return "No problems found."

    def run(self) -> None:
        self._host._check_workspace(show=True)

    def go_to(self, row: Row) -> None:
        if row.data.pane is not None:
            self._host._goto_sa_finding(row.data)
        else:
            self.properties(row)

    def properties(self, row: Row) -> None:
        self._host._sa_finding_properties(row.data)


class CompileSource(Source):
    """The messages of the window's last compile (Logs\\errs): errors first, those of the page
    it was started from first among them, in bold."""

    name, title = "compile", "Compile"
    columns = ("File", "Context", "")
    help_topic = "compile-and-run#compile-results"
    levels_only = True
    run_tip = "Compile the project again"

    def __init__(self, host):
        super().__init__(host)
        self._host = host
        #: backend/compiler's result, None before the first compile
        self.result = None
        self._page = ""
        #: path keys of the pages saved since
        self._saved: set = set()

    def show_result(self, result, page: str = "") -> None:
        """The messages of ``result``, compiled with page ``page`` shown."""
        self.result, self._page, self._saved = result, (page or "").lower(), set()
        self.changed.emit()

    def page_saved(self, path: str) -> None:
        """Page ``path`` was saved: its messages may be fixed."""
        if self.result is not None:
            self._saved.add(path_key(path))
            self.changed.emit()

    def has_results(self) -> bool:
        return self.result is not None

    def _is_saved(self, m) -> bool:
        base = os.path.dirname(os.path.abspath(str(getattr(self.result, "project_dir", "") or "")))
        page = os.path.join(base, m.project, os.path.splitext(m.file)[0] + ".ctg")
        return bool(m.file) and path_key(page) in self._saved

    def rows(self) -> List[Row]:
        if self.result is None:
            return []
        out = []
        for m in self.result.messages:
            level = m.severity if m.severity in LEVEL_RANK else "info"
            file = m.file if not m.line else "%s, line %s" % (m.file, m.line)
            own = bool(self._page) and os.path.splitext(m.file)[0].lower() == self._page
            if m.project and m.project.lower() != str(self.result.project).lower():
                file = "%s (%s)" % (file, m.project)
            out.append(
                Row(
                    level,
                    ": ".join(x for x in (m.code, m.message) if x),
                    page=file,
                    object=m.context or "",
                    data=m,
                    tip="Project %s" % m.project if m.project else "",
                    go=bool(m.file),
                    props=False,
                    dim="Saved since this compile. Compile again to check it." if self._is_saved(m) else "",
                    strong=own,
                )
            )
        out.sort(key=lambda r: (LEVEL_RANK[r.level], not r.strong))
        return out

    def summary(self, shown: List[Row]) -> str:
        from ..jobs.run_stats import duration_text
        from ..names import plural

        r = self.result
        if r is None:
            return ""
        text = "%s: compile %s in %s, %s, %s." % (
            r.project,
            r.outcome,
            duration_text(r.seconds),
            plural(len(r.errors), "error"),
            plural(len(r.warnings), "warning"),
        )
        if r.note:
            text += " " + str(r.note).replace("\n", " ")
        hidden = len(r.messages) - len(shown)
        return text + (" %d hidden by the filter." % hidden if hidden else "")

    def empty_text(self) -> str:
        return "Not compiled yet. Click Compile." if self.result is None else "The compiler gave no messages."

    def run_text(self) -> str:
        return "Compile Again" if self.result is not None else "Compile"

    def run_blocked(self) -> str:
        return "" if self._host._compile_target() is not None else "Open a page first."

    def run(self) -> None:
        self._host.compile_project_command()

    def go_to(self, row: Row) -> None:
        self._host._compile_go_to(row.data, str(getattr(self.result, "project_dir", "") or ""))
