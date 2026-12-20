"""Settings > Path mappings: the rule table and where each registered project is found."""

from __future__ import annotations

import os
from typing import List, Optional, Tuple

from PySide6 import QtCore, QtGui, QtWidgets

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

    def __init__(self, text: str, shared_folder: str = "", parent=None, maps_env: Optional[str] = None):
        """``shared_folder``: the shared install the next start uses ('' = this computer's).
        ``maps_env``: CTG_PATH_MAP of the launch environment, used at a start over these rows."""
        super().__init__(parent)
        self.setWindowTitle("Path Mappings")
        self._shared = (shared_folder or "").strip()
        self._checked = False
        self._checked_text = ""
        lay = QtWidgets.QVBoxLayout(self)
        intro = QtWidgets.QLabel(
            "The install's files may name folders as another computer sees them. Each row reads "
            "a folder they name as a folder this computer reaches. The longest matching folder "
            "wins."
        )
        intro.setWordWrap(True)
        lay.addWidget(intro)
        if maps_env is not None:
            env = theme.note_label(
                "%s where ctgedit is started sets the rules used at a start (%s). These rows are "
                "kept for when it does not." % (install.MAP_ENV, maps_env or "no rules"),
                "warn",
                self,
            )
            env.setWordWrap(True)
            lay.addWidget(env)

        self.table = QtWidgets.QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Folder in the install's files", "Folder on this computer"])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(theme.row_height())
        from ..tables import make_resizable

        make_resizable(self.table, "PathMappingsDialog/rules", stretch=DST)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.setToolTip("For example D:\\Projects and \\\\server\\Projects")
        lay.addWidget(self.table, 1)

        from .lists import list_buttons, result_view

        row = list_buttons(
            self.table,
            add=lambda: self._add("", ""),
            remove=self._remove,
            texts={"add": "Add"},
            tips={"add": "Add an empty row", "remove": "Remove the chosen rows"},
        )
        self.b_add, self.b_remove = row.buttons["add"], row.buttons["remove"]
        self.b_browse = QtWidgets.QPushButton("Browse…")
        self.b_browse.setAutoDefault(False)
        self.b_browse.setToolTip("Pick the folder on this computer for the selected row, or for a new row")
        row.insertWidget(row.count() - 1, self.b_browse)
        lay.addLayout(row)

        self.problem = theme.note_label("", "danger", self)
        self.problem.setVisible(False)
        lay.addWidget(self.problem)

        lay.addWidget(theme.section_heading("Registered projects"))
        bl = lay
        self.projects = QtWidgets.QTreeWidget()
        self.projects.setColumnCount(3)
        self.projects.setHeaderLabels(["Project", "Path in the project list", "Found at"])
        result_view(self.projects, "PathMappingsDialog/projects", stretch=P_FOLDER)
        self._no_projects = theme.empty_overlay(self.projects, "Click Check Projects to find each project.")
        bl.addWidget(self.projects, 1)
        crow = QtWidgets.QHBoxLayout()
        self.summary = theme.note_label("")
        crow.addWidget(self.summary, 1)
        self.b_check = QtWidgets.QPushButton("Check Projects")
        self.b_check.setAutoDefault(False)
        self.b_check.setToolTip("Read the install's project list with these rows and find each project")
        crow.addWidget(self.b_check)
        bl.addLayout(crow)

        self.buttons = dialog_buttons(self)
        lay.addWidget(self.buttons)

        self.b_browse.clicked.connect(self._browse)
        self.b_check.clicked.connect(self.check_projects)
        self.table.itemChanged.connect(lambda _i: self._rules_changed())
        for src, dst in _entries_of(text):
            self._add(src, dst)
        self.table.clearSelection()
        self._selection_changed()
        self._validate()
        self.resize(self.sizeHint().expandedTo(QtCore.QSize(theme.sp(640), theme.sp(480))))

    # -- the rules -----------------------------------------------------------------------------
    def _add(self, src: str, dst: str) -> None:
        n = self.table.rowCount()
        self.table.insertRow(n)
        self.table.setItem(n, SRC, QtWidgets.QTableWidgetItem(src))
        self.table.setItem(n, DST, QtWidgets.QTableWidgetItem(dst))
        if not src and not dst:
            self.table.selectRow(n)
            self.table.editItem(self.table.item(n, SRC))
        self._rules_changed()

    def _selected_rows(self) -> List[int]:
        return sorted({i.row() for i in self.table.selectionModel().selectedRows()})

    def _selection_changed(self) -> None:
        self.b_remove.setEnabled(bool(self._selected_rows()))

    def _remove(self) -> None:
        for r in reversed(self._selected_rows()):
            self.table.removeRow(r)
        self._rules_changed()

    def _browse(self) -> None:
        rows = self._selected_rows()
        r = rows[0] if len(rows) == 1 else None
        cur = self.table.item(r, DST).text().strip() if r is not None and self.table.item(r, DST) else ""
        from .. import remember

        path = QtWidgets.QFileDialog.getExistingDirectory(
            self,
            "Folder on This Computer",
            cur if cur and os.path.isdir(cur) else remember.last_folder("path_maps"),
        )
        if not path:
            return
        remember.keep_folder("path_maps", os.path.join(path, "_"))
        if r is None:
            # no row or several: a new row, shown selected
            self.table.blockSignals(True)
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, SRC, QtWidgets.QTableWidgetItem(""))
            self.table.setItem(r, DST, QtWidgets.QTableWidgetItem(""))
            self.table.blockSignals(False)
            self.table.selectRow(r)
        self.table.item(r, DST).setText(os.path.normpath(path))
        self._rules_changed()

    def _rows(self) -> List[Tuple[int, str, str]]:
        """(table row, from, to) of each row that is not blank."""
        out = []
        for r in range(self.table.rowCount()):
            src = (self.table.item(r, SRC).text() if self.table.item(r, SRC) else "").strip()
            dst = (self.table.item(r, DST).text() if self.table.item(r, DST) else "").strip()
            if src or dst:
                out.append((r, src, dst))
        return out

    def _problem_cells(self) -> List[Tuple[int, int, str]]:
        """(table row, column, problem) of each cell that keeps the rows from being rules."""
        out = []
        seen = {}
        for r, src, dst in self._rows():
            n = r + 1
            if not src or not dst:
                out.append((r, SRC if not src else DST, "Row %d needs both folders." % n))
                continue
            if install.ARROW in src + dst or install.BETWEEN in src + dst:
                col = SRC if install.ARROW in src or install.BETWEEN in src else DST
                out.append(
                    (r, col, "Row %d: a folder cannot hold %s or %s." % (n, install.ARROW, install.BETWEEN))
                )
                continue
            key = install.normal(src).lower()
            if key in seen:
                first, first_dst = seen[key]
                if install.normal(first_dst).lower() != install.normal(dst).lower():
                    out.append(
                        (
                            r,
                            SRC,
                            "Rows %d and %d read the same folder as different folders. Keep one."
                            % (first + 1, n),
                        )
                    )
            else:
                seen[key] = (r, dst)
        return out

    def problems(self) -> List[str]:
        """What keeps the rows from being rules (empty when they all are)."""
        return [p for _r, _c, p in self._problem_cells()]

    def _validate(self) -> None:
        cells = self._problem_cells()
        bad = {(r, c) for r, c, _p in cells}
        self.table.blockSignals(True)
        for r in range(self.table.rowCount()):
            for c in (SRC, DST):
                it = self.table.item(r, c)
                if it is not None:
                    it.setBackground(_mark() if (r, c) in bad else QtGui.QBrush())
        self.table.blockSignals(False)
        self.problem.setText(" ".join(p for _r, _c, p in cells))
        self.problem.setVisible(bool(cells))
        ok = self.buttons.button(QtWidgets.QDialogButtonBox.Ok)
        if ok is not None:
            ok.setEnabled(not cells)
        self.b_check.setEnabled(not cells)

    def _rules_changed(self) -> None:
        self._validate()
        if self._checked and self.text() != self._checked_text:
            # what the list shows was found with other rows
            self._checked = False
            self.projects.clear()
            self.summary.setText("The rows changed. Check the projects again.")

    def path_map(self) -> install.PathMap:
        return install.PathMap(install.PathRule.of(s, d) for _r, s, d in self._rows() if s and d)

    def text(self) -> str:
        """The rules in the text form ('from>to|from>to'), in the table's order."""
        return install.BETWEEN.join(s + install.ARROW + d for _r, s, d in self._rows() if s and d)

    # -- the check -----------------------------------------------------------------------------
    def resolved(self) -> install.Install:
        """The install these rules give at the next start."""
        maps = self.path_map()
        m = install.mode()
        # CTG_SCADA_ROOT wins over the settings at a start
        if m == "fake":
            return install.resolve_folder(install.current().folder or "", maps, m)
        if m == "none":
            return install.Install("none", None, None, None, maps)
        if self._shared:
            return install.resolve_folder(self._shared, maps)
        return install.resolve_machine(maps)

    def check_projects(self) -> None:
        """List each project of the install's MASTER.DBF and where it is found."""
        from ..busy import wait_cursor

        from ...format.projects import is_project_dir

        self.projects.clear()
        self._checked = True
        self._checked_text = self.text()
        with wait_cursor():
            try:
                inst = self.resolved()
                problem = _project_list_problem(inst.user_dir) if inst.user_dir else None
                rows = inst.registered(inst.user_dir) if inst.user_dir and not problem else []
            except Exception as e:  # noqa: BLE001 -- a share that cannot be read: said in the window
                _note_exc("path_maps.check_projects")
                self.summary.setText("The install could not be read: %s" % e)
                return
            if not inst.user_dir:
                self.summary.setText("No User folder was found with these rows.")
                return
            if problem:
                self.summary.setText(problem)
                return
            missing = 0
            for p in rows:
                if is_project_dir(p.folder):
                    where = p.folder
                elif os.path.isdir(p.folder):
                    where = "Not a project folder (no pages.DBF)"
                else:
                    where = "Not found"
                ok = where == p.folder
                missing += not ok
                it = QtWidgets.QTreeWidgetItem([p.name, p.written or "(blank)", where])
                it.setToolTip(P_FOLDER, p.folder)
                if not ok:
                    it.setForeground(P_FOLDER, theme.color("danger"))
                self.projects.addTopLevelItem(it)
        from ..tables import refit

        refit(self.projects)
        self.summary.setText(_summary(len(rows), missing, inst.user_dir))


def _mark() -> QtGui.QColor:
    c = QtGui.QColor(theme.color("danger"))
    c.setAlpha(70)
    return c


def _entries_of(text: str) -> List[Tuple[str, str]]:
    """(from, to) of each entry of the text form; one that is no rule is kept as it is, for
    the table to mark."""
    out = []
    for t in (text or "").split(install.BETWEEN):
        if not t.strip():
            continue
        try:
            r = install.PathMap.rule(t)
            out.append((r.src, r.dst))
        except ValueError:
            src, _arrow, dst = t.partition(install.ARROW)
            out.append((src.strip(), dst.strip()))
    return out


def _project_list_problem(user_dir: str) -> Optional[str]:
    """Why the project list of ``user_dir`` cannot be read, or None."""
    from ...format.dbf import Dbf

    path = install.master_of(user_dir)
    if path is None:
        return "There is no project list (MASTER.DBF) in %s." % user_dir
    try:
        with Dbf(path, writable=False) as d:
            fields = set(d.fmap)
    except (OSError, ValueError) as e:
        return "The project list %s could not be read: %s" % (path, e)
    lack = [f for f in ("NAME", "PATH") if f not in fields]
    if lack:
        return "The project list %s has no %s column." % (path, " or ".join(lack))
    return None


def _summary(total: int, missing: int, user_dir: str) -> str:
    if not total:
        return "The project list in %s has no projects." % user_dir
    if not missing:
        return "The project was found." if total == 1 else "All %d projects were found." % total
    if total == 1:
        return "The project was not found."
    return "%d of %d projects %s not found." % (missing, total, "was" if missing == 1 else "were")


def edit_path_maps(
    parent, text: str, shared_folder: str = "", maps_env: Optional[str] = None
) -> Optional[str]:
    """The Path Mappings dialog: the new rules' text, None on Cancel."""
    dlg = PathMappingsDialog(text, shared_folder, parent, maps_env)
    return dlg.text() if dlg.exec() == QtWidgets.QDialog.Accepted else None
