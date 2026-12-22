"""Show what a page open found."""

from __future__ import annotations

from ..style.theme import set_note_role


from ..names import plural

import contextlib
import logging
import os
import time
from typing import Optional

from PySide6 import QtCore, QtWidgets

from ...infra import logsetup
from ...editing import ui_state
from ..messages import inform
from .. import notify

DISPLAY_OUT_OF_DATE = "The display of this page may be out of date. Use View > Refresh."


def _is_page_doc(doc) -> bool:
    from ...editing import EditableDocument, ElementDocument

    return isinstance(doc, EditableDocument) and not isinstance(doc, ElementDocument)


class UnresolvedReferencesDialog(QtWidgets.QDialog):
    """The library references of a page that did not resolve: reference,
    reason, objects, and the folders that were searched, with Copy."""

    def __init__(self, report, parent=None):
        super().__init__(parent)
        self.report = report
        page = os.path.splitext(os.path.basename(report.path or ""))[0]
        self.setWindowTitle("Symbols Not Found - %s" % page if page else "Symbols Not Found")
        lay = QtWidgets.QVBoxLayout(self)
        n = len(report.unresolved)
        head = QtWidgets.QLabel(
            "%d library reference%s on %s %s not found. Include the project that has the "
            "library, or relink the objects."
            % (n, "" if n == 1 else "s", os.path.basename(report.path), "was" if n == 1 else "were")
        )
        head.setWordWrap(True)
        lay.addWidget(head)
        self.table = QtWidgets.QTableWidget(n, 4)
        self.table.setHorizontalHeaderLabels(["Reference", "Library file", "Reason", "Objects"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        for r, u in enumerate(report.unresolved):
            for c, v in enumerate((u.reference, "%s.%s" % (u.library, u.ext), u.reason, str(u.count))):
                it = QtWidgets.QTableWidgetItem(v)
                if c == 2 and u.files:
                    it.setToolTip("Searched: " + "\n".join(u.files))
                self.table.setItem(r, c, it)
        # the Reason column takes the extra width (UI guide section 9); the
        # others fit their text as the window's style draws it
        from ..tables import enable_row_copy, make_resizable

        make_resizable(self.table, "UnresolvedReferencesDialog/references", stretch=2)
        enable_row_copy(self.table)
        lay.addWidget(self.table, 1)
        lay.addWidget(QtWidgets.QLabel("Folders searched, in order:"))
        self.folders = QtWidgets.QPlainTextEdit("\n".join(report.search_paths))
        self.folders.setReadOnly(True)
        self.folders.setMaximumHeight(160)
        lay.addWidget(self.folders)
        missing = [name for name, _via, dirs in report.includes if not dirs]
        if missing:
            warn = QtWidgets.QLabel("Included projects not found on this computer: %s" % ", ".join(missing))
            set_note_role(warn, "warn", "padding: 0 4px;")
            warn.setWordWrap(True)
            lay.addWidget(warn)
        # (a reason that points at the log comes with the button that opens it)
        from ...diag.open_report import REASON_UNREADABLE
        from ..dialog_buttons import close_buttons
        from ..notify import open_log

        extra = [("Copy", self.copy, "Copy the list of references not found")]
        log = any(u.reason == REASON_UNREADABLE for u in report.unresolved)
        if log:
            extra.append(
                (
                    "Open Log",
                    open_log,
                    "Open ctgedit's activity log, which says why the library could not be read",
                )
            )
        bb = close_buttons(self, extra=extra)
        self.btn_copy = bb.extra[0]
        if log:
            self.btn_log = bb.extra[1]
        lay.addWidget(bb)
        self.resize(760, 460)

    def text(self) -> str:
        rep = self.report
        out = ["Library references not found on %s:" % rep.path]
        out += ["  %s" % u.text() for u in rep.unresolved]
        for u in rep.unresolved:
            if u.files:
                out.append("  %s: searched %s" % (u.reference, ", ".join(u.files)))
        missing = [name for name, _via, dirs in rep.includes if not dirs]
        if missing:
            out.append("Included projects not found: %s" % ", ".join(missing))
        out.append("Folders searched (%d):" % len(rep.search_paths))
        out += ["  " + p for p in rep.search_paths]
        return "\n".join(out)

    def copy(self) -> str:
        t = self.text()
        QtWidgets.QApplication.clipboard().setText(t)
        return t


class DiagnosticsMixin:
    """MainWindow's diagnostics (see the module docstring)."""

    # -- the status bar -----------------------------------------------------------
    def _build_diag_chips(self, lay) -> tuple:
        """The status bar's problem chips, into ``lay`` (the Problems field of
        ui/panels/status_items.py): 'N symbols not found', 'Display may be out of date'."""
        self._refs_chip = QtWidgets.QToolButton(self)
        self._refs_chip.setAutoRaise(True)
        self._refs_chip.setVisible(False)
        set_note_role(self._refs_chip, "warn", "padding: 0 4px;")
        self._refs_chip.setAccessibleName("Symbols not found")
        self._refs_chip.clicked.connect(self._show_unresolved)
        lay.addWidget(self._refs_chip)
        self._display_chip = QtWidgets.QToolButton(self)
        self._display_chip.setAutoRaise(True)
        self._display_chip.setVisible(False)
        set_note_role(self._display_chip, "warn", "padding: 0 4px;")
        self._display_chip.setAccessibleName("Display may be out of date")
        self._display_chip.clicked.connect(self._on_display_chip)
        lay.addWidget(self._display_chip)
        return self._refs_chip, self._display_chip

    @staticmethod
    def _diag_report_current(doc) -> bool:
        """Whether ``doc``'s open report is of the page as derived now (open_report.report_for
        then reads no record)."""
        rep = getattr(getattr(doc, "ui", None), "diag_report", None)
        return rep is not None and rep.serial == getattr(doc, "derive_serial", -1)

    def _diag_after_paint(self, doc):
        """What _activate_doc leaves for after the page painted: the switch's log line (when
        it would have written one now) and the chips of the page then shown."""
        log = _is_page_doc(doc) and bool(ui_state(doc).diag_open_logged)

        def run() -> None:
            if log:
                self._log_switch(doc)
            self._update_diag_chips()

        return run

    def _hide_diag_chips(self) -> None:
        """Hide the status bar's diagnostic chips until _update_diag_chips shows the page's
        (they told of the page shown before)."""
        for name in ("_refs_chip", "_display_chip"):
            chip = getattr(self, name, None)
            if chip is not None:
                chip.setVisible(False)

    def _update_diag_chips(self) -> None:
        doc = getattr(self, "doc", None)
        chip = getattr(self, "_refs_chip", None)
        rep = None
        if chip is not None:
            if _is_page_doc(doc):
                from ...diag import open_report as OR

                rep = OR.report_for(doc)
            n = len(rep.unresolved) if rep is not None else 0
            chip.setVisible(n > 0)
            if n:
                objs = sum(u.count for u in rep.unresolved)
                chip.setText("⚠ %s not found" % (plural(n, "symbol")))
                chip.setToolTip(
                    "%d library reference%s (%d object%s) not found. Click to see "
                    "the list." % (n, "" if n == 1 else "s", objs, "" if objs == 1 else "s")
                )
        disp = getattr(self, "_display_chip", None)
        if disp is not None:
            out = ui_state(doc).display_check if doc is not None else None
            # (about the page as it was derived then: a re-derive may have mended it)
            show = bool(
                out is not None
                and out.ok
                and not out.identical
                and out.serial == getattr(doc, "derive_serial", 0)
            )
            disp.setVisible(show)
            if show:
                disp.setText("⚠ Display may be out of date")
                disp.setToolTip(out.text() + "\n\nClick to redraw the page (View > Refresh).")

    def _show_unresolved(self) -> Optional[UnresolvedReferencesDialog]:
        from ...diag import open_report as OR

        rep = OR.report_for(self.doc) if _is_page_doc(self.doc) else None
        if rep is None or not rep.unresolved:
            return None
        old = getattr(self, "_unresolved_dlg", None)
        if old is not None:
            with contextlib.suppress(RuntimeError):
                old.close()
        dlg = UnresolvedReferencesDialog(rep, self)
        dlg.setModal(False)
        dlg.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        dlg.show()
        self._unresolved_dlg = dlg
        return dlg

    def _on_display_chip(self) -> None:
        self._refresh_view()

    # -- opens, switches, closes ----------------------------------------------------
    def _open_page_file(self, path: str, checks: bool = False):
        """EditableDocument.open with the open's swallowed errors counted and
        its time kept (the open's log line reports both). ``checks`` = the open checks
        follow (_post_open_checks): a remembered genie update is applied before the
        page's derive (files._genie_answer_before_derive)."""
        from ...editing import EditableDocument

        t0 = time.perf_counter()
        counts = logsetup.begin_error_scope()
        hook = getattr(self, "_genie_answer_before_derive", None) if checks else None
        try:
            doc = EditableDocument.open(path, before_derive=hook)
        except Exception as e:
            logsetup.get("open").warning("could not open %s: %s: %s", path, type(e).__name__, e)
            raise
        finally:
            logsetup.end_error_scope(counts)
        doc.ui.open_diag = {
            "open_s": time.perf_counter() - t0,
            "swallowed": dict(counts),
            "derive_s": getattr(doc, "_derive_seconds", None),
        }
        return doc

    def _log_page_open(self, doc, verb: str = "opened") -> None:
        """The page open's line in the activity log (after the open checks)."""
        if not _is_page_doc(doc):
            return
        try:
            from ...diag import open_report as OR

            rep = OR.report_for(doc)
            if rep is None:
                return
            diag = ui_state(doc).open_diag or {}
            text = OR.open_log_text(
                doc,
                rep,
                open_s=diag.get("open_s"),
                swallowed=diag.get("swallowed"),
                verb=verb,
                derive_s=diag.get("derive_s"),
            )
            logsetup.get("open").info(text)
            logsetup.remember(
                "open",
                "%s: %d objects, %s%s"
                % (
                    doc.path,
                    rep.objects,
                    rep.unresolved_text(3),
                    "; unsaved changes after the open checks" if doc.dirty else "",
                ),
            )
            doc.ui.diag_open_logged = True
        except Exception:  # noqa: BLE001 -- a diagnostic never breaks an open
            logsetup.note_exception("diag_ui._log_page_open", page=getattr(doc, "path", ""))
        if doc is getattr(self, "doc", None):
            self._update_diag_chips()

    def _log_switch(self, doc) -> None:
        if not _is_page_doc(doc) or not ui_state(doc).diag_open_logged:
            return
        try:
            from ...diag import open_report as OR

            rep = OR.report_for(doc)
            n = len(rep.unresolved) if rep is not None else 0
            state = "unsaved changes" if doc.dirty else "unmodified"
            text = "switched to %s (%d objects, %d reference(s) not found, %s)" % (
                doc.path,
                len(doc.page.objects),
                n,
                state,
            )
            logsetup.get("open").info(text)
            logsetup.remember("switch", text[len("switched to ") :])
        except Exception:  # noqa: BLE001
            logsetup.note_exception("diag_ui._log_switch")

    def _log_close(self, doc) -> None:
        if not _is_page_doc(doc):
            return
        try:
            state = "its unsaved changes discarded" if doc.dirty else "no unsaved changes"
            logsetup.get("open").info("closed %s (%s)", doc.path, state)
            logsetup.remember("close", "%s (%s)" % (doc.path, state))
        except Exception:  # noqa: BLE001
            logsetup.note_exception("diag_ui._log_close")

    # -- automatic changes of the open checks --------------------------------------------
    def _auto_step(self, doc, what: str, fn, *args):
        """Run the open check's mutator ``fn`` and log what it changed (the
        records, the undo step it made, and -- a WARNING -- when the page's
        art count changed). Exceptions pass through after being logged."""
        from ...diag import open_report as OR

        try:
            snap = OR.change_snapshot(doc)
        except Exception:  # noqa: BLE001
            logsetup.note_exception("diag_ui._auto_step")
            snap = None
        steps = len(getattr(doc, "_undo", ()) or ())
        try:
            res = fn(*args)
        except Exception:
            logsetup.note_exception("open check: " + what, page=getattr(doc, "path", ""))
            raise
        note = getattr(self, "_note_auto_change", None)
        if note is not None:
            undo = getattr(doc, "_undo", None) or []
            note(doc, what, undo[-1] if len(undo) > steps else None, changed=len(undo) > steps)
        if snap is not None:
            try:
                ch = OR.describe_change(doc, snap)
                if ch["changed"] or ch["label"] is not None:
                    msg = (
                        "automatic change when opening %s: %s; undo step %s, %d record(s) "
                        "changed (%d -> %d records), %d -> %d objects with art%s"
                        % (
                            doc.path,
                            what,
                            "'%s'" % ch["label"] if ch["label"] else "none",
                            ch["changed"],
                            ch["before"],
                            ch["after"],
                            ch["art_before"],
                            ch["art_after"],
                            "; the page now has unsaved changes" if ch["dirty"] else "",
                        )
                    )
                    art_changed = ch["art_before"] != ch["art_after"]
                    logsetup.get("open").log(
                        logging.WARNING if art_changed else logging.INFO,
                        msg + ("; the page's art changed" if art_changed else ""),
                    )
                    logsetup.remember(
                        "auto",
                        "%s: %s (%d records%s)"
                        % (
                            os.path.basename(doc.path),
                            what,
                            ch["changed"],
                            ", art %d -> %d" % (ch["art_before"], ch["art_after"]) if art_changed else "",
                        ),
                    )
            except Exception:  # noqa: BLE001
                logsetup.note_exception("diag_ui._auto_step")
        return res

    # -- the display check -----------------------------------------------------------------
    def _record_display_outcome(self, doc, out) -> None:
        out.serial = getattr(doc, "derive_serial", 0)
        doc.ui.display_check = out
        log = logsetup.get("check")
        if out.error:
            log.warning(out.text())
        elif out.identical:
            log.info(
                "display check of %s: identical to a fresh read (%d objects; %s, fresh read %.2f s)",
                doc.path,
                out.count,
                out.where,
                out.fresh_derive_s,
            )
            logsetup.remember("check", "%s: identical (%s)" % (doc.path, out.where))
        else:
            diag = ui_state(doc).open_diag or {}
            hist = logsetup.recent_events(("open", "switch", "close", "auto", "recovery"), 15)
            log.warning(
                "%s\n    page: %s\n    swallowed errors at its open here: %s\n    undo steps: "
                "%s\n    recent pages / automatic changes this run:\n      %s",
                out.text(),
                doc.path,
                logsetup.format_counts(diag.get("swallowed") or {}) or "none",
                " | ".join(logsetup.undo_labels(doc)) or "none",
                "\n      ".join(hist) or "(none)",
            )
            logsetup.remember("check", "%s: differs: %s" % (doc.path, "; ".join(out.differences[:3])))
            if doc is getattr(self, "doc", None):
                notify.say(self, DISPLAY_OUT_OF_DATE, "warning")
        if doc is getattr(self, "doc", None):
            self._update_diag_chips()

    def _check_page_display(self, in_process: bool = False, show: bool = True):
        """Tools > Check Page Display: the display check of the current page
        now (a page with unsaved changes is checked against its current
        bytes). Returns the Outcome (None when there is nothing to check or
        it was cancelled)."""
        from ...diag.display_check import DisplayCheck, outcome_of

        doc = getattr(self, "doc", None)
        if not _is_page_doc(doc):
            inform(self, "Check Page Display", "Open a page first.")
            return None
        # (an earlier version's tab, File > Page History, is checked against its own bytes:
        # the page's file on disk is another version)
        version = getattr(getattr(doc, "ui", None), "version_view", None) is not None
        changed = bool(doc.dirty or doc.can_undo() or doc.changed_on_disk() or version)
        chk = DisplayCheck(doc.path, data=doc.serialize() if changed else None)
        res = None
        if not in_process:
            res = self._wait_for_check(chk)
            if res is False:
                notify.say(self, "Check Page Display cancelled.")
                return None
        fallback = ""
        if res is None or "error" in res:
            if res is not None:
                fallback = str(res.get("error"))
                logsetup.get("check").warning(
                    "the display check process for %s failed (%s): checking in this process",
                    doc.path,
                    fallback,
                )
            res = chk.run_in_process()
        out = outcome_of(doc.page, res, doc.path)
        out.fallback = fallback
        self._record_display_outcome(doc, out)
        if show:
            self._show_display_outcome(out)
        return out

    def _wait_for_check(self, chk):
        """Run a check's process with a progress window."""
        from ..jobs import taskbar
        from ..jobs.helper_job import POLL_MS
        from ..jobs.job_progress import JobProgress

        prog = JobProgress(self, "Check Page Display", "Checking the page display…")
        bar = taskbar.ProgressReporter(prog.prog, self)
        try:
            while not chk.start():
                if not prog.wait(POLL_MS):
                    return False
            while True:
                res = chk.poll()
                if res is not None:
                    return res
                if not prog.wait(POLL_MS):
                    chk.cancel()
                    return False
        finally:
            bar.finish()
            prog.close()

    def _show_display_outcome(self, out) -> QtWidgets.QMessageBox:
        """The outcome in the messages' result box (ui/messages.ErrorBox: Copy Details and
        Open Log), shown without blocking."""
        from ..messages import ErrorBox

        old = getattr(self, "_display_check_box", None)
        if old is not None:
            with contextlib.suppress(RuntimeError):
                old.close()
        stale = out.ok and not out.identical
        box = ErrorBox(
            self,
            "Check Page Display",
            out.text(),
            next_steps=[DISPLAY_OUT_OF_DATE] if stale else (),
            actions=[("Refresh Now", self._refresh_view)] if stale else (),
            icon=QtWidgets.QMessageBox.Information
            if out.identical and out.ok
            else QtWidgets.QMessageBox.Warning,
        )
        box.show_modeless()
        self._display_check_box = box
        return box

    def _drop_art_caches(self) -> None:
        """View > Refresh: forget the process-wide art caches too (the parsed
        libraries -- a failed element read is cached as 'missing' --, the
        metafile pictures, the decoded bitmaps, the art twins, the genie
        element memo), so the page is drawn from the files again."""
        from ...infra import caches, noop_memo

        caches.clear("refresh")  # (every cache read from files: infra/caches.py)
        # (and what genie updates remembered on disk: the pages compose them again)
        with contextlib.suppress(Exception):
            noop_memo.forget_all()
        for e in getattr(self, "_docs", []):
            with contextlib.suppress(Exception):
                e["doc"].ui.display_check = None
