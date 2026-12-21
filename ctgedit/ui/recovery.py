"""Crash recovery and backups."""

from __future__ import annotations

from ..infra.logsetup import note_exception as _note_exc

from ..infra.paths import path_key

import os
import time
from typing import List, Optional

from PySide6 import QtCore, QtWidgets

from .prefs.settings import app_settings
from .style.theme import px
from ..editing import ui_state

TICK_MS = 5000  # how often the controller looks (at most: a shorter pause halves it)
IDLE_SECONDS = 10.0  # a pause this long after an edit writes the copy (the default of
#                         Settings > Editing > Safety > Also after a pause in editing of:
#                         opt/autosave_idle_s, 0 = only by the minutes; ui/prefs/timing_options)
DEFAULT_MINUTES = 2  # ... and at the latest this often while editing


def _now() -> float:
    return time.monotonic()


def autosave_minutes() -> int:
    from .prefs.settings import AUTOSAVE_MINUTES_RANGE

    try:
        v = int(app_settings().value("opt/autosave_minutes", DEFAULT_MINUTES, type=int))
    except TypeError, ValueError:
        return DEFAULT_MINUTES
    return max(AUTOSAVE_MINUTES_RANGE[0], min(AUTOSAVE_MINUTES_RANGE[1], v))


def autosave_idle_seconds() -> float:
    """The pause in editing after which a recovery copy is written (s; 0 = none: only the
    minutes write one)."""
    from .prefs import timing_options

    return float(timing_options.AUTOSAVE_IDLE_S)


def tick_ms() -> int:
    """How often the controller looks: every TICK_MS, or half the idle pause when that is
    shorter (a copy comes within the pause the user chose), at least once a second."""
    idle = autosave_idle_seconds()
    if idle <= 0:
        return TICK_MS
    return max(1000, min(TICK_MS, int(idle * 500)))


def _signature(doc) -> tuple:
    """Changes whenever the document's content does (every edit, undo and
    redo moves its undo stacks)."""
    return (
        id(doc._undo[-1]) if doc._undo else 0,
        len(doc._undo),
        len(doc._redo),
        bool(doc.dirty),
        path_key(doc.path),
    )


class AutosaveController(QtCore.QObject):
    """Writes recovery copies of unsaved documents (see the module doc)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(tick_ms())
        self._timer.timeout.connect(self.tick)
        self._timer.start()
        self._session_key = None
        app = QtWidgets.QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._timer.stop)

    def apply_settings(self) -> None:
        """Settings > Editing > Safety changed: the controller looks as often as the idle
        pause needs (ui/prefs/timing_options' hook)."""
        ms = tick_ms()
        if ms != self._timer.interval():
            self._timer.setInterval(ms)

    @staticmethod
    def documents() -> list:
        from .main_window import MainWindow

        out = []
        for w in list(MainWindow.instances):
            try:
                out += [e["doc"] for e in w._docs]
            except RuntimeError:  # a window being destroyed
                continue
        return out

    def tick(self, force: bool = False) -> List[str]:
        """Write the copies that are due; returns the documents written."""
        from ..infra import autosave, logsetup

        minutes = autosave_minutes()
        written = []
        now = _now()
        for doc in self.documents():
            key = ui_state(doc).autosave_key
            # (an earlier version shown read-only has its page's path: its copy would be
            # offered as the page's own recovery)
            if not doc.dirty or ui_state(doc).version_view is not None:
                if key:
                    autosave.remove(key)
                    doc.ui.autosave_key = None
                continue
            if minutes <= 0 and not force:
                continue
            sig = _signature(doc)
            if sig != ui_state(doc).as_sig:
                doc.ui.as_sig = sig
                doc.ui.as_changed_at = now
                if doc.ui.as_saved_at is None:
                    doc.ui.as_saved_at = now
            if sig == ui_state(doc).as_saved_sig:
                continue
            pause = autosave_idle_seconds()
            idle = pause > 0 and now - (doc.ui.as_changed_at or now) >= pause
            due = now - (doc.ui.as_saved_at or now) >= minutes * 60.0
            if not (force or idle or due):
                continue
            try:
                snap = autosave.save_document(doc)
            except Exception as e:  # noqa: BLE001 -- never disturb editing
                logsetup.get("autosave").warning("could not write the recovery copy of %s: %s", doc.path, e)
                continue
            if key and key != snap.key:
                autosave.remove(key)  # the document moved (Save As)
            doc.ui.autosave_key = snap.key
            doc.ui.as_saved_sig = sig
            doc.ui.as_saved_at = now
            # (the status bar's document state tells when: ui/panels/status_items.DocStateButton)
            doc.ui.recovery_at = time.time()
            written.append(doc.path)
        if written:
            logsetup.get("autosave").info(
                "recovery copies written: %s", ", ".join(os.path.basename(p) for p in written)
            )
        self._write_session()
        return written

    def _write_session(self) -> None:
        """The tab list, merged with other ctgedit processes' (a crash keeps
        it; see MainWindow.merged_session_files)."""
        from .main_window import MainWindow

        try:
            # no editor window showing = starting or closing: the last
            # window's own save_prefs wrote the session, keep it
            if not any(w.isVisible() for w in MainWindow.instances):
                return
            st = app_settings()
            files = MainWindow.merged_session_files(st)
            # (the tabs' order, pins and library elements too: window/shell.session_tabs)
            import json

            tabs, _cur = MainWindow.session_tabs(st)
            rows = json.dumps([[r.get(k) for k in ("path", "element", "pinned")] for r in tabs])
            if (files, rows) != self._session_key:
                st.setValue("session/open_files", files)
                st.setValue("session/tabs", json.dumps(tabs))
                st.setValue("session/pinned", [r["path"] for r in tabs if r.get("pinned")])
                self._session_key = (files, rows)
        except Exception:  # noqa: BLE001 -- best effort
            _note_exc("recovery._write_session")
            pass

    @staticmethod
    def forget(doc) -> None:
        """``doc`` was saved / closed / discarded / reverted."""
        from ..infra import autosave

        try:
            autosave.forget_document(doc)
        except Exception:  # noqa: BLE001
            _note_exc("recovery.forget")
            pass
        doc.ui.autosave_key = None
        doc.ui.as_saved_sig = None
        doc.ui.recovery_at = None


_controller: List[AutosaveController] = []


def has_controller() -> bool:
    """A controller was made (controller() makes one: a settings hook asks first)."""
    return bool(_controller)


def controller() -> AutosaveController:
    """The application's controller (created on first use)."""
    if not _controller:
        _controller.append(AutosaveController(QtWidgets.QApplication.instance()))
    return _controller[0]


def when_text(t: float) -> str:
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t))


class RecoveryDialog(QtWidgets.QDialog):
    """'ctgedit did not close normally': the recovery copies it kept."""

    RESTORE, DISCARD, LATER = "restore", "discard", "later"

    def __init__(self, snaps, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Recover Unsaved Changes")
        self.snaps = list(snaps)
        self.choice = self.LATER
        lay = QtWidgets.QVBoxLayout(self)
        msg = QtWidgets.QLabel(
            "ctgedit did not close normally last time. These pages had unsaved changes. "
            "Restore opens them again."
        )
        msg.setWordWrap(True)
        lay.addWidget(msg)
        self.list = QtWidgets.QListWidget()
        for s in self.snaps:
            where = os.path.basename(os.path.dirname(s.path)) or s.path
            what = "%s %s" % (s.element_kind or "element", s.title) if s.kind == "element" else s.title
            text = "%s   (%s, copy of %s)" % (what, where, when_text(s.saved_at))
            if s.changed_on_disk():
                text += "  (the page on disk has changed since)"
            it = QtWidgets.QListWidgetItem(text)
            it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
            it.setCheckState(QtCore.Qt.Checked)
            it.setToolTip(s.path)
            self.list.addItem(it)
        lay.addWidget(self.list)
        from .dialog_buttons import dialog_buttons

        # (Discard Selected is the window's own action, left; Restore and Decide Later right)
        bb = dialog_buttons(
            self,
            ok="Restore Selected",
            accept=lambda: self._done(self.RESTORE),
            reject=lambda: self._done(self.LATER),
            extra=(
                ("Discard Selected", lambda: self._done(self.DISCARD), "Delete the ticked recovery copies"),
            ),
        )
        B = QtWidgets.QDialogButtonBox
        self.btn_restore, self.btn_later = bb.button(B.Ok), bb.button(B.Cancel)
        self.btn_later.setText("Decide Later")
        self.btn_later.setToolTip("Keep the recovery copies: ctgedit asks again at its next start")
        self.btn_discard = bb.extra[0]
        lay.addWidget(bb)
        self.setMinimumWidth(px(560))

    def _done(self, choice: str) -> None:
        if choice == self.DISCARD and self.selected():
            from .messages import confirm_destructive
            from .names import plural

            if not confirm_destructive(
                self,
                "Discard Recovered Changes",
                "Delete the %s? Those changes are then lost."
                % plural(len(self.selected()), "ticked recovery copy", "ticked recovery copies"),
                "Discard",
            ):
                return
        self.choice = choice
        (self.accept if choice != self.LATER else self.reject)()

    def selected(self) -> list:
        return [s for k, s in enumerate(self.snaps) if self.list.item(k).checkState() == QtCore.Qt.Checked]


class RestoreBackupDialog(QtWidgets.QDialog):
    """Tools > Restore Backup: pick a backup a run took and the files of it to restore. A file
    edited since the run is marked and left unticked; the files a restore replaces are
    backed up first (a "Restore Backup" backup), so a restore can be undone."""

    #: what a row of a file edited after the run says
    EDITED = "edited since"

    def __init__(self, backups_list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Restore Backup")
        self.backups = list(backups_list)
        lay = QtWidgets.QVBoxLayout(self)
        from ..infra.backups import kept_text

        msg = QtWidgets.QLabel(
            "Put back the files a run changed. The files you replace are backed up first. %s" % kept_text()
        )
        msg.setWordWrap(True)
        lay.addWidget(msg)
        from .style.theme import empty_overlay, section_heading

        split = QtWidgets.QHBoxLayout()
        self.list = QtWidgets.QListWidget()
        for b in self.backups:
            it = QtWidgets.QListWidgetItem(b.title)
            it.setToolTip("%s\n%.1f MB" % (b.path, b.size / 1048576.0))
            self.list.addItem(it)
        empty_overlay(self.list, "No backup was taken yet.")
        self.contents = QtWidgets.QListWidget()
        self.contents.setAccessibleName("Files to restore")
        self.contents.itemChanged.connect(lambda *_a: self._sync())
        for head, w in (("Backups", self.list), ("Files to restore", self.contents)):
            col = QtWidgets.QVBoxLayout()
            col.addWidget(section_heading(head))
            col.addWidget(w, 1)
            split.addLayout(col, 1)
        lay.addLayout(split, 1)
        self.list.currentRowChanged.connect(self._show)
        from .dialog_buttons import dialog_buttons

        # (Open Folder left; Restore, which asks first, and Cancel right)
        bb = dialog_buttons(
            self,
            ok="Restore",
            accept=self._restore,
            extra=(("Open Folder", self._open_folder, "Show the backup's files"),),
        )
        self.btn_restore = bb.button(QtWidgets.QDialogButtonBox.Ok)
        self.btn_folder = bb.extra[0]
        lay.addWidget(bb)
        self.setMinimumSize(px(640), px(360))
        if self.backups:
            self.list.setCurrentRow(0)
        self._sync()

    def current(self):
        k = self.list.currentRow()
        return self.backups[k] if 0 <= k < len(self.backups) else None

    @staticmethod
    def entry_text(e: dict) -> str:
        if e.get("page"):
            proj = os.path.basename(e.get("project", ""))
            return "%s  (%s)" % (e.get("page", "?"), proj) if proj else e.get("page", "?")
        return os.path.basename(e.get("original", "")) or "?"

    def _show(self, _k: int) -> None:
        self.contents.blockSignals(True)
        self.contents.clear()
        b = self.current()
        if b is not None:
            for k, e in enumerate(b.entries):
                edited = b.edited_since(e)
                text = self.entry_text(e) + ("  (%s)" % self.EDITED if edited else "")
                it = QtWidgets.QListWidgetItem(text)
                it.setData(QtCore.Qt.UserRole, k)
                it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                it.setCheckState(QtCore.Qt.Unchecked if edited else QtCore.Qt.Checked)
                if edited:
                    it.setToolTip("Changed after the run. Restoring it loses those changes.")
                self.contents.addItem(it)
        self.contents.blockSignals(False)
        self._sync()

    def picked(self) -> List[int]:
        """The indices of the backup's entries ticked."""
        return [
            int(self.contents.item(r).data(QtCore.Qt.UserRole))
            for r in range(self.contents.count())
            if self.contents.item(r).checkState() == QtCore.Qt.Checked
        ]

    def _sync(self) -> None:
        self.btn_restore.setEnabled(bool(self.current() is not None and self.picked()))

    def _open_folder(self) -> None:
        from .messages import open_folder

        b = self.current()
        if b is not None:
            open_folder(b.path)

    def _restore(self) -> None:
        b = self.current()
        picked = self.picked()
        if b is None or not picked:
            return
        n = len(picked)
        from ..infra.backups import KINDS

        what = b.noun if n == len(b.entries) else ("file" if n == 1 else "files")
        edited = sum(1 for k in picked if b.edited_since(b.entries[k]))
        lost = (
            " %d of them %s edited since. Those changes are lost."
            % (edited, "was" if edited == 1 else "were")
            if edited
            else ""
        )
        from .messages import confirm_destructive

        if confirm_destructive(
            self,
            "Restore Backup",
            "Put the %d %s back as %s before %s ran?%s"
            % (n, what, "it was" if n == 1 else "they were", KINDS.get(b.kind, b.kind), lost),
            "Restore",
            detail="The current files are backed up first.",
        ):
            self.chosen = b
            self.chosen_entries = picked
            self.accept()

    chosen: Optional[object] = None
    #: the entries of :attr:`chosen` to restore (indices)
    chosen_entries: Optional[List[int]] = None
