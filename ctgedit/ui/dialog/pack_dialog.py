"""Project > Pack Libraries and Pack Database: confirm, and pick a project."""

from __future__ import annotations

from typing import List

from PySide6 import QtWidgets


class PackLibrariesDialog(QtWidgets.QDialog):
    """See the module notes."""

    RESIZE = "width"
    TITLE = "Pack Libraries"
    INTRO = "Compact the project's libraries and remove composite genie instances no page uses"
    WHAT = "The project whose libraries are packed"
    INCLUDES_WHAT = "the libraries"

    def __init__(self, parent=None, current_path: str = ""):
        super().__init__(parent)
        self.setWindowTitle(self.TITLE)
        from ..pick_fields import ProjectScopeField

        lay = QtWidgets.QVBoxLayout(self)
        intro = QtWidgets.QLabel(self.INTRO)
        intro.setWordWrap(True)
        lay.addWidget(intro)
        form = QtWidgets.QFormLayout()
        self.scope = ProjectScopeField(
            current_path, what=self.WHAT, includes_what=self.INCLUDES_WHAT, remember="pack"
        )
        form.addRow("Project:", self.scope)
        lay.addLayout(form)
        from ..dialog_buttons import dialog_buttons
        from ..style.theme import enable

        # (Enter is Cancel: it rewrites every library)
        bb = dialog_buttons(self, ok="Pack", safe_default=True)
        enable(
            bb.button(QtWidgets.QDialogButtonBox.Ok),
            self.scope.has_projects(),
            "No project of this computer was found.",
        )
        lay.addWidget(bb)

    def project_dirs(self) -> List[str]:
        return self.scope.project_dirs()


class PackDatabaseDialog(PackLibrariesDialog):
    """Project > Pack Database."""

    TITLE = "Pack Database"
    INTRO = (
        "Remove deleted rows from the project's tables and rebuild their indexes. Close Plant SCADA "
        "Studio and the Graphics Builder first."
    )
    WHAT = "The project whose database is packed"
    INCLUDES_WHAT = "the database tables"
