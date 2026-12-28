"""The '{ }' button of a text box that takes templates: a menu of what can go in one."""

from __future__ import annotations

from typing import Callable, Iterable, Sequence, Tuple

from PySide6 import QtCore, QtGui, QtWidgets

from ...features import field_template as FT
from ..style.theme import toggle_icon

HELP_TOPIC = "selecting-and-arranging#templates-in-find-and-replace"


class TemplateMenu(QtCore.QObject):
    """Puts the chosen genie input at the cursor of ``edit`` as {{ Name }}. ``names()``: the
    inputs to offer; ``extra``: (label, template) of what else the box takes."""

    def __init__(
        self,
        edit: QtWidgets.QLineEdit,
        names: Callable[[], Iterable[str]],
        extra: Sequence[Tuple[str, str]] = (),
    ):
        super().__init__(edit)
        self._edit, self._names, self._extra = edit, names, tuple(extra)
        self.action = QtGui.QAction(toggle_icon("{}", False), "Insert Genie Input", edit)
        self.action.setToolTip("Insert a genie input, such as {{ Tag }}")
        self.action.triggered.connect(self.popup)
        edit.addAction(self.action, QtWidgets.QLineEdit.TrailingPosition)

    def menu(self) -> QtWidgets.QMenu:
        menu = QtWidgets.QMenu(self._edit)
        menu.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        names = sorted({n.strip() for n in self._names()}, key=str.casefold)
        for name in names:
            self._entry(menu, name, FT.reference(name))
        if not names:
            menu.addAction("No Genie Inputs").setEnabled(False)
        menu.addSeparator()
        for label, template in self._extra:
            self._entry(menu, label, template)
        menu.addAction("Help on Templates").triggered.connect(self._help)
        return menu

    def _entry(self, menu: QtWidgets.QMenu, label: str, template: str) -> None:
        act = menu.addAction(label.replace("&", "&&"))
        act.triggered.connect(lambda _=False: self.insert(template))

    def insert(self, template: str) -> None:
        self._edit.insert(template)
        self._edit.setFocus()

    def popup(self) -> None:
        menu = self.menu()
        edit = self._edit
        at = QtCore.QPoint(max(0, edit.width() - menu.sizeHint().width()), edit.height())
        menu.popup(edit.mapToGlobal(at))

    def _help(self) -> None:
        from .. import help as UH

        UH.show_help(HELP_TOPIC, main=UH.owning_main(self._edit.window()))
