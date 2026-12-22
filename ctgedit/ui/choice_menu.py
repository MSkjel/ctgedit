"""One choice out of a few, as a menu of checkable commands."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets


class ChoiceMenu(QtCore.QObject):
    """The selection's Select Only and Selection Box (Edit > Select): the part of a combo
    box's API the window uses (currentIndex, setCurrentIndex, currentText,
    currentIndexChanged), as a menu."""

    currentIndexChanged = QtCore.Signal(int)

    def __init__(self, title: str, items, id_prefix: str, parent=None, icon_name: str = ""):
        super().__init__(parent)
        self.menu = QtWidgets.QMenu(title, parent)
        if icon_name:
            from .style.theme import icon

            self.menu.setIcon(icon(icon_name))
        self._group = QtGui.QActionGroup(self)
        self._group.setExclusive(True)
        self.actions: list[QtGui.QAction] = []
        for k, text in enumerate(items):
            a = self.menu.addAction(text)
            a.setCheckable(True)
            a.setIconVisibleInMenu(False)  # (the check mark shows the choice)
            a.setChecked(k == 0)
            a.setObjectName("%s.%s" % (id_prefix, "".join(c for c in text.lower() if c.isalnum())))
            a.setStatusTip("%s: %s." % (title, text.lower()))
            self._group.addAction(a)
            a.triggered.connect(lambda _=False, k=k: self.setCurrentIndex(k))
            self.actions.append(a)
        self._index = 0

    def count(self) -> int:
        return len(self.actions)

    def currentIndex(self) -> int:  # noqa: N802 -- the combo box's name
        return self._index

    def currentText(self) -> str:  # noqa: N802 -- the combo box's name
        return self.actions[self._index].text() if self.actions else ""

    def setCurrentIndex(self, k: int) -> None:  # noqa: N802 -- the combo box's name
        if not 0 <= k < len(self.actions):
            return
        self.actions[k].setChecked(True)
        if k != self._index:
            self._index = k
            self.currentIndexChanged.emit(k)
