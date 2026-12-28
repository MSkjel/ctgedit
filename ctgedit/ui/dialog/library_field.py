"""The one library chooser of the dialogs: the project (ProjectScopeField), then a library of
it (an editable list: a new name makes a new library), New Library… and Browse….

Copy to Library / Save Element As and Make Library Symbol (Find Duplicate Pictures) use it.
"""

from __future__ import annotations

import os
from typing import Iterable, List, Optional, Tuple

from PySide6 import QtCore, QtWidgets

from ...infra.logsetup import note_exception as _note_exc
from ...infra.paths import folder_key, path_key
from ..names import plural

#: the file filters of the library kinds
LIBRARY_TYPES = {
    "ctl": "Symbol libraries (*.ctl)",
    "ctm": "Genie libraries (*.ctm)",
    "ctt": "Template libraries (*.ctt)",
}


def _shipped(path: str) -> Optional[str]:
    try:
        from ...format.template_place import shipped_project

        return shipped_project(path)
    except Exception:  # noqa: BLE001
        _note_exc("library_field._shipped", path=path)
        return None


def _chain(folder: str) -> List[str]:
    """The folders of ``folder``'s project and of the projects it includes (itself when the
    install does not list it)."""
    if not folder:
        return []
    try:
        from ...io.catalog import catalog_for

        cat = catalog_for()
        info = cat.project_for_dir(folder) or cat.folder(folder)
        return [p.dir for p in cat.closure(info)] or [folder]
    except Exception:  # noqa: BLE001
        _note_exc("library_field._chain", folder=folder)
        return [folder]


class LibraryField(QtCore.QObject):
    """See the module notes. ``start_dir``: the project folder it starts in; ``exts``: the
    library kinds it lists (the first is the one a new name makes); ``choose_project``: the
    project row (else the library is one of ``start_dir``'s); ``browse``: Browse… for a
    library file elsewhere; ``more_projects``: folders listed beside the install's projects
    (the projects of the open pages). :meth:`rows` gives the form rows."""

    #: the library (or its project) changed
    changed = QtCore.Signal()

    def __init__(
        self,
        start_dir: str,
        exts: Iterable[str] = ("ctl",),
        parent: Optional[QtWidgets.QWidget] = None,
        *,
        choose_project: bool = True,
        browse: bool = True,
        more_projects: Iterable[str] = (),
    ):
        super().__init__(parent)
        self._parent = parent
        self._start_dir = start_dir
        self.exts = tuple(exts)
        self.scope = None
        if choose_project:
            from ..pick_fields import ProjectScopeField

            self.scope = ProjectScopeField(
                os.path.join(start_dir, "_") if start_dir else "",
                what="The project whose library gets the element",
                fixed=True,
            )
            # (a library is of one project: the includes do not apply)
            self.scope.includes.hide()
            # (the projects it includes too, Include and System among them: the Graphics
            # Builder's search order; then the projects of the open pages)
            self._add_folders(_chain(start_dir) + [d for p in more_projects or () for d in _chain(p)])
            self._describe_projects()
            self.scope.changed.connect(self._project_changed)
        self.combo = QtWidgets.QComboBox()
        self.combo.setEditable(True)
        self.combo.setInsertPolicy(QtWidgets.QComboBox.NoInsert)
        self.combo.lineEdit().setPlaceholderText("Library name")
        self.combo.setAccessibleName("Library")
        self.combo.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.btn_new = QtWidgets.QPushButton("New Library…")
        self.btn_new.setAutoDefault(False)
        self.btn_new.setToolTip("Make a library in the chosen project")
        self.btn_new.clicked.connect(self.new_library)
        self.btn_browse = None
        self.row = QtWidgets.QWidget()
        lay = QtWidgets.QHBoxLayout(self.row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.combo, 1)
        lay.addWidget(self.btn_new)
        if browse:
            self.btn_browse = QtWidgets.QPushButton("Browse…")
            self.btn_browse.setAutoDefault(False)
            self.btn_browse.setToolTip("Choose a library file in another folder")
            self.btn_browse.clicked.connect(self.browse)
            lay.addWidget(self.btn_browse)
        self.fill()
        self.combo.editTextChanged.connect(lambda _t: self.changed.emit())

    # -- the projects ---------------------------------------------------------------------
    def _add_folders(self, folders: Iterable[str]) -> None:
        """List ``folders`` the install's projects do not have (their folder's name)."""
        combo = self.scope.combo
        have = {path_key(str(combo.itemData(k) or "")) for k in range(combo.count())}
        for d in folders or ():
            if not d or path_key(d) in have:
                continue
            have.add(path_key(d))
            name = os.path.basename(os.path.normpath(d)) or d
            if combo.findText(name) >= 0:
                name = "%s (%s)" % (name, d)
            combo.addItem(name, d)

    def _describe_projects(self) -> None:
        """Each project's tool tip: its folder, its libraries, and whether it is supplied with
        Plant SCADA."""
        combo = self.scope.combo
        for k in range(combo.count()):
            d = str(combo.itemData(k) or "")
            parts = [plural(self._library_count(d), "library")]
            if _shipped(os.path.join(d, "x.ctl")):
                parts.append("supplied with Plant SCADA")
            text = ", ".join(parts)
            combo.setItemData(k, "%s%s\n%s" % (text[:1].upper(), text[1:], d), QtCore.Qt.ToolTipRole)

    def _library_count(self, d: str) -> int:
        try:
            return sum(1 for n in os.listdir(d) if os.path.splitext(n)[1].lower().lstrip(".") in self.exts)
        except OSError:
            return 0

    def project_dir(self) -> str:
        if self.scope is not None:
            return self.scope.project_dir() or self._start_dir
        return self._start_dir

    def project_name(self) -> str:
        if self.scope is not None and self.scope.project():
            return self.scope.project()
        return os.path.basename(os.path.normpath(self.project_dir()))

    def _project_changed(self) -> None:
        self.fill()
        self.changed.emit()

    def set_project_dir(self, folder: str) -> bool:
        """Choose the project of ``folder`` when it is listed."""
        if self.scope is None:
            return False
        combo = self.scope.combo
        key = path_key(folder)
        for k in range(combo.count()):
            if path_key(str(combo.itemData(k) or "")) == key:
                combo.setCurrentIndex(k)
                return True
        return False

    def rows(self) -> List[Tuple[str, QtWidgets.QWidget]]:
        """(label, widget) of the form rows: Project (when it is chosen here), Library."""
        out = [("Project:", self.scope)] if self.scope is not None else []
        return out + [("Library:", self.row)]

    # -- the libraries ----------------------------------------------------------------------
    def fill(self) -> None:
        """List the project's libraries (the text typed stays)."""
        d = self.project_dir()
        keep = self.combo.currentText()
        self.combo.blockSignals(True)
        self.combo.clear()
        try:
            for n in sorted(os.listdir(d), key=str.lower):
                if os.path.splitext(n)[1].lower().lstrip(".") in self.exts:
                    self.combo.addItem(n, os.path.join(d, n))
        except OSError:
            pass
        self.combo.setCurrentIndex(-1)
        self.combo.setEditText(keep if not os.path.dirname(keep) else "")
        self.combo.blockSignals(False)

    def set_exts(self, exts: Iterable[str]) -> None:
        """List and make libraries of the kinds ``exts`` from now on."""
        self.exts = tuple(exts)
        if self.scope is not None:
            self._describe_projects()
        self.fill()

    def text(self) -> str:
        return self.combo.currentText().strip()

    def set_text(self, text: str) -> None:
        self.combo.setEditText(text)

    def set_library(self, path: str) -> None:
        """Choose the library file ``path``: its own project first."""
        self.set_project_dir(os.path.dirname(os.path.abspath(path)))
        key = path_key(path)
        for k in range(self.combo.count()):
            if path_key(str(self.combo.itemData(k))) == key:
                self.combo.setCurrentIndex(k)
                return
        self.combo.setEditText(path)

    def library_path(self) -> str:
        """The library file chosen or typed ('' none): a name or a relative path is in the
        project; a name without the extension gets the first kind's."""
        text = self.text()
        if not text:
            return ""
        k = self.combo.findText(text, QtCore.Qt.MatchFixedString)
        if k >= 0 and self.combo.itemData(k):
            return str(self.combo.itemData(k))
        if not os.path.isabs(text):
            text = os.path.normpath(os.path.join(self.project_dir(), text))
        if os.path.splitext(text)[1].lower().lstrip(".") not in self.exts:
            text += "." + self.exts[0]
        return text

    def in_project(self) -> bool:
        """The library chosen is in the project's own folder."""
        p = self.library_path()
        return bool(p) and folder_key(p) == path_key(self.project_dir())

    def browse(self) -> None:
        """A library file anywhere (the dialog starts where the last one was chosen)."""
        from .. import remember

        path, _f = QtWidgets.QFileDialog.getSaveFileName(
            self._parent,
            "Choose Library",
            remember.last_folder("library", self.project_dir()),
            ";;".join(LIBRARY_TYPES[e] for e in self.exts if e in LIBRARY_TYPES),
            options=QtWidgets.QFileDialog.DontConfirmOverwrite,
        )
        if path:
            remember.keep_folder("library", path)
            self.set_library(path)

    def new_library_problem(self, text: str) -> str:
        """Why a New Library name cannot be used ('' = it can)."""
        from ...format.element import check_library_name

        text = (text or "").strip()
        if not text:
            return "Type a name."
        err = check_library_name(text)
        if not err and os.path.exists(os.path.join(self.project_dir(), "%s.%s" % (text, self.exts[0]))):
            err = "%s.%s already exists in this project." % (text, self.exts[0])
        return err

    def new_library(self) -> None:
        """CtDraw's New Library dialog (NEWLIBRARY): a name, checked by its rules as it is
        typed (OK waits for a usable one); the library is made when the element is saved."""
        prompt = "Name of the new library in project %s:" % self.project_name()
        dlg = QtWidgets.QInputDialog(self._parent)
        dlg.setWindowTitle("New Library")
        dlg.setLabelText(prompt)
        dlg.setTextValue("")

        def check(text: str) -> None:
            err = self.new_library_problem(text) if text.strip() else ""
            dlg.setLabelText(prompt + ("\n" + err if err else ""))
            box = dlg.findChild(QtWidgets.QDialogButtonBox)
            ok = box.button(QtWidgets.QDialogButtonBox.Ok) if box is not None else None
            if ok is not None:
                ok.setEnabled(bool(text.strip()) and not err)

        dlg.textValueChanged.connect(check)
        QtCore.QTimer.singleShot(0, dlg, lambda: check(dlg.textValue()))
        if dlg.exec() != QtWidgets.QDialog.Accepted:
            return
        text = dlg.textValue().strip()
        if self.new_library_problem(text):
            return
        self.combo.setEditText(text)
