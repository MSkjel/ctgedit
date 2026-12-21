"""The result window of a run that wrote files."""

from __future__ import annotations

import os
from typing import Callable, Iterable, List, Optional

from PySide6 import QtCore, QtWidgets

#: what became of a page, by its record's outcome (io/updatepages.OUTCOMES)
OUTCOME_WORDS = {
    "updated": "Updated",
    "unchanged": "Left as it was",
    "failed": "Failed",
    "skipped_open": "Open in a tab",
    "open_in_builder": "Open in the Graphics Builder",
    "changed_meanwhile": "Changed by another save",
    "db_in_use": "Project database in use",
    "deferred": "Not checked",
    "not_checked": "Not checked",
}
#: a record's counts, and what they say changed on the page
_WHAT = (
    ("instances", "genies"),
    ("placeholders", "placeholder genies"),
    ("symbols", "symbols"),
    ("templates", "template"),
    ("supergenies", "super genie"),
    ("composites", "composite genies"),
)


def page_rows(records, tabs=None) -> List[dict]:
    """The rows of a run's page table from its page records (io/updatepages.page_record)
    and the open tabs' step (``tabs``: an OpenTabsUpdate): {page, project, outcome, what,
    path}; pages that were already current are left out."""
    rows = []
    for r in records or ():
        word = OUTCOME_WORDS.get(str(r.get("outcome") or ""))
        if word is None:
            continue
        what = ", ".join(
            "%d %s" % (int(r.get(k) or 0), w) if k not in ("templates", "supergenies") else w
            for k, w in _WHAT
            if int(r.get(k) or 0)
        )
        rows.append(
            {
                "page": str(r.get("name") or ""),
                "project": str(r.get("project") or ""),
                "outcome": word,
                "what": what or str(r.get("detail") or ""),
                "path": str(r.get("path") or ""),
            }
        )
    if tabs is not None:
        for attr, word in (
            ("saved", "Updated in its tab and saved"),
            ("updated", "Updated in its tab, not saved"),
            ("auto", "Updated in its tab, not saved"),
            ("unchanged", "Open in a tab, left as it was"),
            ("failed", "Open in a tab, failed"),
            ("left", "Open in a tab, not updated"),
        ):
            for path in getattr(tabs, attr, ()) or ():
                rows.append(
                    {
                        "page": os.path.splitext(os.path.basename(path))[0],
                        "project": os.path.basename(os.path.dirname(os.path.abspath(path))),
                        "outcome": word,
                        "what": "",
                        "path": path,
                    }
                )
    # (what failed first, then as OUTCOME_WORDS lists them)
    order: dict = {}
    for w in ["Failed"] + list(OUTCOME_WORDS.values()):
        order.setdefault(w, len(order))
    rows.sort(key=lambda x: (order.get(x["outcome"], 99), x["project"].lower(), x["page"].lower()))
    return rows


class RunResultsDialog(QtWidgets.QDialog):
    """See the module notes. ``lines`` = the summary (the first is its headline);
    ``attention`` = the lines that need the user (what was left undone: shown under the
    headline); ``backup`` = the run's backup folder ('' = none); ``compile_offer`` = pages
    changed, so a compile is offered. Every line is in the details, shown on demand."""

    RESIZE = "both"
    #: the result of exec() when Compile Project was clicked
    COMPILE = 2
    #: ... when Restore was clicked (Restore Backup opens on this run's backup)
    RESTORE = 3
    #: how much of a line needing attention is shown before the details (a list of names)
    SHORT = 180
    #: the lines needing attention shown before 'and N more in the details'
    MOST = 4
    DETAILS_KEY = "edit/run_details"

    def __init__(
        self,
        title: str,
        lines: Iterable[str],
        parent=None,
        backup: str = "",
        compile_offer: bool = False,
        attention: Iterable[str] = (),
        pages: Iterable[dict] = (),
        open_page: Optional[Callable[[str], None]] = None,
        restore_offer: bool = False,
    ):
        super().__init__(parent)
        self.setWindowTitle(title)
        #: the page table's rows (:func:`page_rows`)
        self.pages = [dict(p) for p in pages]
        self._open_page = open_page
        lines = [str(x) for x in lines]
        self._text = "\n".join(lines)
        self.backup = backup or ""
        first = lines[0] if lines else ""
        attention = [str(x) for x in attention if str(x) and str(x) != first]
        lay = QtWidgets.QVBoxLayout(self)
        # the headline with what it means at a glance, then only what needs the user
        head = QtWidgets.QHBoxLayout()
        icon = QtWidgets.QLabel(self)
        from ..notify import level_icon

        icon.setPixmap(level_icon("warning" if attention else "success", 32).pixmap(32, 32))
        icon.setAlignment(QtCore.Qt.AlignTop)
        head.addWidget(icon)
        self.headline = QtWidgets.QLabel(first or "Done.", self)
        self.headline.setWordWrap(True)
        self.headline.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        from ..style.theme import font

        self.headline.setFont(font("body_strong"))
        head.addWidget(self.headline, 1)
        lay.addLayout(head)
        self.attention: list = []
        shown = attention[: self.MOST]
        for x in shown:
            lab = QtWidgets.QLabel("\u2022 " + self._short(x), self)
            lab.setWordWrap(True)
            lab.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            lab.setToolTip(x if len(x) > self.SHORT else "")
            lay.addWidget(lab)
            self.attention.append(lab)
        more = len(attention) - len(shown)
        rest = len(lines) - 1 - len(shown)
        if more > 0:
            note = "%d more that %s you in the details." % (more, "needs" if more == 1 else "need")
        elif not attention and rest > 0:
            note = "Nothing needs your attention."
        else:
            note = ""
        from ..style.theme import note_label, px

        self.note = note_label(note, "text_dim", self)
        self.note.setVisible(bool(note))
        lay.addWidget(self.note)
        # the pages it touched, each one a double-click away
        self.table: Optional[QtWidgets.QTreeWidget] = None
        if self.pages:
            t = QtWidgets.QTreeWidget(self)
            t.setRootIsDecorated(False)
            t.setColumnCount(4)
            t.setHeaderLabels(["Page", "Project", "Outcome", "What changed"])
            t.setAccessibleName("Pages")
            for p in self.pages:
                it = QtWidgets.QTreeWidgetItem([p["page"], p["project"], p["outcome"], p["what"]])
                it.setToolTip(0, p["path"])
                it.setData(0, QtCore.Qt.UserRole, p["path"])
                t.addTopLevelItem(it)
            from ..tables import make_resizable

            make_resizable(t, "RunResultsDialog/pages", stretch=3)
            t.setMinimumHeight(px(140))
            if open_page is not None:
                t.setToolTip("Double-click a page to open it")
                t.itemDoubleClicked.connect(lambda it, _c: self.open_row(it))
            lay.addWidget(t, 2)
            self.table = t
            self._text += "\n\nPages:\n" + "\n".join(
                "\t".join(x for x in (p["page"], p["project"], p["outcome"], p["what"])) for p in self.pages
            )
        # every line, on demand
        self._box = QtWidgets.QPlainTextEdit(self)
        self._box.setReadOnly(True)
        self._box.setPlainText(self._text)
        self._box.setAccessibleName("Result")
        self._box.setMinimumHeight(px(160))
        lay.addWidget(self._box, 1)
        self._spacer = QtWidgets.QWidget(self)
        self._spacer.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Expanding)
        lay.addWidget(self._spacer, 1)
        self.details = QtWidgets.QPushButton("Show Details", self)
        self.details.setCheckable(True)
        self.details.setToolTip("Every line of the result")
        self.details.toggled.connect(self._show_details)
        self._copy = QtWidgets.QPushButton("Copy", self)
        self._copy.setToolTip("Copy the result to the clipboard")
        self._copy.clicked.connect(self.copy)
        self._log = QtWidgets.QPushButton("Open Log", self)
        self._log.setToolTip("Open the activity log (it says what was done to each file)")
        self._log.clicked.connect(self.open_log)
        own = [self.details, self._copy, self._log]
        self._restore: Optional[QtWidgets.QPushButton] = None
        if restore_offer and self.backup:
            self._restore = QtWidgets.QPushButton("Restore…", self)
            self._restore.setToolTip("Put back files from this run's backup")
            self._restore.clicked.connect(lambda: self.done(self.RESTORE))
            own.append(self._restore)
        self._folder: Optional[QtWidgets.QPushButton] = None
        if self.backup:
            from ..dialog.menu_text import command

            self._folder = QtWidgets.QPushButton("Open Backup Folder", self)
            self._folder.setToolTip(
                "Show the backup's files (%s puts them back)"
                % command(parent, "act_restore_backup", "Restore Backup")
            )
            self._folder.clicked.connect(self.open_backup_folder)
            own.append(self._folder)
        for b in own:
            b.setAutoDefault(False)
        from ..dialog_buttons import close_buttons

        # (the window's own buttons left; Compile Project, which closes it, beside Close)
        bb = close_buttons(self, extra=own)
        # (after it is in the row: adding a button shows it)
        self.details.setVisible(len(lines) > 1)
        self._compile: Optional[QtWidgets.QPushButton] = None
        if compile_offer:
            self._compile = bb.addButton("Compile Project", QtWidgets.QDialogButtonBox.AcceptRole)
            self._compile.setAutoDefault(False)
            self._compile.setToolTip(
                "Close this window and compile the project, so the runtime shows the changes"
            )
            self._compile.clicked.connect(lambda: self.done(self.COMPILE))
        lay.addWidget(bb)
        # (the details as the user left them last time; one line only: nothing more to show)
        on = False
        if len(lines) > 1:
            try:
                from ..prefs.settings import app_settings

                on = app_settings().value(self.DETAILS_KEY, False, type=bool)
            except Exception:  # noqa: BLE001  # swallow-ok: a remembered state is a convenience
                on = False
        self.details.blockSignals(True)
        self.details.setChecked(on)
        self.details.blockSignals(False)
        self._show_details(on, store=False)

    def _short(self, line: str) -> str:
        """``line`` cut at a word before :attr:`SHORT` characters (a long list of names)."""
        if len(line) <= self.SHORT:
            return line
        cut = line[: self.SHORT].rsplit(" ", 1)[0].rstrip(",;:")
        return cut + " \u2026"

    def _show_details(self, on: bool, store: bool = True) -> None:
        from ..style.theme import px

        self._box.setVisible(on)
        self._spacer.setVisible(not on)
        self.details.setText("Hide Details" if on else "Show Details")
        if store:
            try:
                from ..prefs.settings import app_settings

                app_settings().setValue(self.DETAILS_KEY, bool(on))
            except Exception:  # noqa: BLE001  # swallow-ok: a remembered state is a convenience
                pass
        self.adjustSize()
        self.resize(max(self.width(), px(520)), max(self.height(), px(380)) if on else self.height())

    def open_row(self, it) -> None:
        """A page row double-clicked: its page opens (the window stays)."""
        path = it.data(0, QtCore.Qt.UserRole) if it is not None else ""
        if path and self._open_page is not None:
            self._open_page(str(path))

    def details_shown(self) -> bool:
        return not self._box.isHidden()

    def text(self) -> str:
        """The result as shown (tests)."""
        return self._text

    def copy(self) -> None:
        QtWidgets.QApplication.clipboard().setText(self._text)

    @staticmethod
    def open_log() -> None:
        from ..notify import open_log

        open_log()

    def open_backup_folder(self) -> None:
        """Show the backup folder in Explorer (a seam: tests replace it)."""
        if self.backup and os.path.isdir(self.backup):
            from ..messages import open_folder

            open_folder(self.backup)

    def buttons(self) -> list:
        """The action buttons' labels, in order (tests)."""
        return [
            b.text()
            for b in (self._copy, self._log, self._restore, self._folder, self._compile)
            if b is not None
        ]
