"""The Situational Awareness checks of the open page (Project > Check Workspace, after a save)."""

from __future__ import annotations

from ..prefs.settings import app_settings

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


def run_checks(doc):
    """sa_workspace.check_document, never raising (None when it failed)."""
    try:
        from ...features import sa_workspace as SA

        return SA.check_document(doc)
    except Exception:  # noqa: BLE001 -- an aid: never in the way of a save
        from ...infra import logsetup

        logsetup.get("sa").exception("workspace checks failed")
        return None
