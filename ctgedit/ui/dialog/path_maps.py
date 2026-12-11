"""Settings > Path mappings: the rule table and where each registered project is found."""

from __future__ import annotations

import os
from typing import List, Optional, Tuple

from PySide6 import QtCore, QtWidgets

from ...infra import install
from ...infra.logsetup import note_exception as _note_exc
from ..dialog_buttons import dialog_buttons
from ..style import theme

#: the rule table's columns
SRC, DST = 0, 1
#: the project list's columns
P_NAME, P_WRITTEN, P_FOLDER = 0, 1, 2


class PathMappingsDialog(QtWidgets.QDialog):
    """Edit the path mappings and see where each registered project is found with them."""

    def __init__(self, text: str, shared_folder: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Path Mappings")
        self._shared = (shared_folder or "").strip()
        lay = QtWidgets.QVBoxLayout(self)
        intro = QtWidgets.QLabel(
            "The install's files may name folders as another computer sees them. Each row reads "
            "a folder they name as a folder this computer reaches. The longest matching folder "
            "wins."
        )
        intro.setWordWrap(True)
        lay.addWidget(intro)

        self.table = QtWidgets.QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Folder in the install's files", "Folder on this computer"])
        self.table.verticalHeader().setVisible(False)
        from ..tables import make_resizable

        make_resizable(self.table, "PathMappingsDialog/rules", stretch=DST)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setToolTip("For example D:\\Projects and \\\\server\\Projects")
        lay.addWidget(self.table, 1)

        row = QtWidgets.QHBoxLayout()
        self.b_add = QtWidgets.QPushButton("Add Row")
        self.b_remove = QtWidgets.QPushButton("Remove Row")
        self.b_browse = QtWidgets.QPushButton("Browse…")
        self.b_browse.setToolTip("Pick the folder on this computer for the selected row")
        for b in (self.b_add, self.b_remove, self.b_browse):
            b.setAutoDefault(False)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

        self.problem = theme.note_label("", "danger", self)
        self.problem.setVisible(False)
        lay.addWidget(self.problem)

        box = QtWidgets.QGroupBox("Registered projects")
        bl = QtWidgets.QVBoxLayout(box)
        self.projects = QtWidgets.QTreeWidget()
        self.projects.setColumnCount(3)
        self.projects.setHeaderLabels(["Project", "Path in the project list", "Found at"])
        self.projects.setRootIsDecorated(False)
        self.projects.setUniformRowHeights(True)
        make_resizable(self.projects, "PathMappingsDialog/projects", stretch=P_FOLDER)
        bl.addWidget(self.projects, 1)
        crow = QtWidgets.QHBoxLayout()
        self.summary = theme.note_label("")
        crow.addWidget(self.summary, 1)
        self.b_check = QtWidgets.QPushButton("Check Projects")
        self.b_check.setAutoDefault(False)
        self.b_check.setToolTip("Read the install's project list with these rows and find each project")
        crow.addWidget(self.b_check)
        bl.addLayout(crow)
        lay.addWidget(box, 1)

        self.buttons = dialog_buttons(self)
        lay.addWidget(self.buttons)

        self.b_add.clicked.connect(lambda: self._add("", ""))
        self.b_remove.clicked.connect(self._remove)
        self.b_browse.clicked.connect(self._browse)
        self.b_check.clicked.connect(self.check_projects)
        self.table.itemChanged.connect(lambda _i: self._validate())
        for r in _rules_of(text):
            self._add(r.src, r.dst)
        self._validate()
        self.resize(self.sizeHint().expandedTo(QtCore.QSize(theme.sp(640), theme.sp(480))))

    # -- the rules -----------------------------------------------------------------------------
    def _add(self, src: str, dst: str) -> None:
        n = self.table.rowCount()
        self.table.insertRow(n)
        self.table.setItem(n, SRC, QtWidgets.QTableWidgetItem(src))
        self.table.setItem(n, DST, QtWidgets.QTableWidgetItem(dst))
        if not src:
            self.table.setCurrentCell(n, SRC)
            self.table.editItem(self.table.item(n, SRC))
        self._validate()

    def _remove(self) -> None:
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for r in rows:
            self.table.removeRow(r)
        self._validate()

    def _browse(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            self._add("", "")
            r = self.table.rowCount() - 1
        cur = self.table.item(r, DST).text().strip() if self.table.item(r, DST) else ""
        path = QtWidgets.QFileDialog.getExistingDirectory(self, "Folder on This Computer", cur)
        if path:
            self.table.item(r, DST).setText(os.path.normpath(path))

    def _rows(self) -> List[Tuple[str, str]]:
        out = []
        for r in range(self.table.rowCount()):
            src = (self.table.item(r, SRC).text() if self.table.item(r, SRC) else "").strip()
            dst = (self.table.item(r, DST).text() if self.table.item(r, DST) else "").strip()
            if src or dst:
                out.append((src, dst))
        return out

    def problems(self) -> List[str]:
        """What keeps the rows from being rules (empty when they all are)."""
        out = []
        for n, (src, dst) in enumerate(self._rows(), 1):
            if not src or not dst:
                out.append("Row %d needs both folders." % n)
            elif install.ARROW in src + dst or install.BETWEEN in src + dst:
                out.append("Row %d: a folder cannot hold %s or %s." % (n, install.ARROW, install.BETWEEN))
        return out

    def _validate(self) -> None:
        bad = self.problems()
        self.problem.setText(" ".join(bad))
        self.problem.setVisible(bool(bad))
        ok = self.buttons.button(QtWidgets.QDialogButtonBox.Ok)
        if ok is not None:
            ok.setEnabled(not bad)
        self.b_check.setEnabled(not bad)

    def path_map(self) -> install.PathMap:
        return install.PathMap(install.PathRule.of(s, d) for s, d in self._rows() if s and d)

    def text(self) -> str:
        """The rules in the text form ('from>to|from>to'), in the table's order."""
        return install.BETWEEN.join(s + install.ARROW + d for s, d in self._rows() if s and d)

    # -- the check -----------------------------------------------------------------------------
    def resolved(self) -> install.Install:
        """The install these rules give at the next start."""
        maps = self.path_map()
        if self._shared:
            return install.resolve_folder(self._shared, maps)
        m = install.mode()
        if m in ("fake", "shared"):
            return install.resolve_folder(install.current().folder or "", maps, m)
        if m == "none":
            return install.Install("none", None, None, None, maps)
        return install.resolve_machine(maps)

    def check_projects(self) -> None:
        """List each project of the install's MASTER.DBF and where it is found."""
        from ..busy import wait_cursor

        self.projects.clear()
        with wait_cursor():
            try:
                inst = self.resolved()
                rows = inst.registered(inst.user_dir) if inst.user_dir else []
            except Exception as e:  # noqa: BLE001 -- a share that cannot be read: said in the window
                _note_exc("path_maps.check_projects")
                self.summary.setText("The install could not be read: %s" % e)
                return
            if not inst.user_dir:
                self.summary.setText("No User folder was found with these rows.")
                return
            missing = 0
            for p in rows:
                found = os.path.isdir(p.folder)
                missing += not found
                it = QtWidgets.QTreeWidgetItem(
                    [p.name, p.written or "(blank)", p.folder if found else "Not found"]
                )
                it.setToolTip(P_FOLDER, p.folder)
                if not found:
                    it.setForeground(P_FOLDER, theme.color("danger"))
                self.projects.addTopLevelItem(it)
        from ..tables import refit

        refit(self.projects)
        if not rows:
            self.summary.setText("The project list in %s is empty." % inst.user_dir)
        elif missing:
            self.summary.setText("%d of %d projects were not found." % (missing, len(rows)))
        else:
            self.summary.setText("All %d projects were found." % len(rows))


def _rules_of(text: str) -> List[install.PathRule]:
    out = []
    for t in (text or "").split(install.BETWEEN):
        if not t.strip():
            continue
        try:
            out.append(install.PathMap.rule(t))
        except ValueError:  # swallow-ok: a garbled stored rule is left out of the table
            continue
    return out


def edit_path_maps(parent, text: str, shared_folder: str = "") -> Optional[str]:
    """The Path Mappings dialog: the new rules' text, None on Cancel."""
    dlg = PathMappingsDialog(text, shared_folder, parent)
    return dlg.text() if dlg.exec() == QtWidgets.QDialog.Accepted else None
