"""The Workspace Checks panel: page_checks.ChecksPanel with :data:`WORKSPACE_CHECKS`."""

from __future__ import annotations

from ..prefs.settings import app_settings
from .page_checks import ChecksKind

#: setting: run the checks when a page with panes is saved
CHECK_ON_SAVE = "sa/check_on_save"

#: page-property field -> the Page Properties tab that edits it
PAGE_TABS = {"On page shown": "Events", "HasPanes": "Environment", "Content type": "General"}


def check_on_save() -> bool:
    try:
        return bool(app_settings().value(CHECK_ON_SAVE, True, type=bool))
    except Exception:  # noqa: BLE001  # swallow-ok: a garbled setting reads as the default
        return True


def has_panes(doc) -> bool:
    """Whether the page has Situational Awareness panes (the workspace checks apply)."""
    try:
        from ...features import sa_workspace as SA

        return bool(SA.model_panes(doc.page))
    except Exception:  # noqa: BLE001
        from ...infra.logsetup import note_exception as _note_exc

        _note_exc("sa_checks.has_panes")
        return True


def _summary(report, new) -> str:
    if not report.panes:
        return "%s has no Situational Awareness panes." % report.page
    from ...features.page_checks import count_summary

    kind = "workspace master page" if report.master else "page"
    found = count_summary(lambda lv: sum(1 for f in new if f.level == lv))
    text = "%s (%s, %d pane%s): %s." % (
        report.page,
        kind,
        len(report.panes),
        "" if len(report.panes) == 1 else "s",
        found if found else "no problems found",
    )
    hidden = len(report.findings) - len(new)
    if hidden:
        text += " %d hidden by the filter." % hidden
    return text


#: the Situational Awareness checks of the open page
WORKSPACE_CHECKS = ChecksKind(
    columns=("Pane", "Problem"),
    cells=lambda f: [(f.pane.name or "(no name)") if f.pane is not None else "(page)", f.message],
    summary=_summary,
    table_key="WorkspaceChecksPanel/problems",
    help_topic="situational-awareness#workspace-checks",
    empty_text="Save a page with Situational Awareness panes, or use Tools > Check Workspace.",
    again_tip="Check the open page's panes now (without saving)",
    levels_only=True,
    check_on_save=True,
)


def run_checks(doc):
    """sa_workspace.check_document, never raising (None when it failed)."""
    try:
        from ...features import sa_workspace as SA

        return SA.check_document(doc)
    except Exception:  # noqa: BLE001 -- an aid: never in the way of a save
        from ...infra import logsetup

        logsetup.get("sa").exception("workspace checks failed")
        return None
