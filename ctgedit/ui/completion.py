"""What every list of suggestions under a field shares."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

_ENTER = (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter)


def typed_in_full(c: QtWidgets.QCompleter) -> bool:
    """The text typed is one of ``c``'s names already."""
    typed, model = c.completionPrefix(), c.model()
    if not typed:
        return False
    if hasattr(model, "is_whole"):  # (a tag scope's list holds only some of its names)
        return model.is_whole(typed)
    first = model.index(0, c.completionColumn())
    return bool(model.match(first, c.completionRole(), typed, 1, QtCore.Qt.MatchFixedString))


class _EnterKeepsName(QtCore.QObject):
    """Enter with a name typed in full and no row chosen closes the list and is the field's
    own Enter: the first row is not taken for it."""

    def eventFilter(self, popup, ev) -> bool:  # noqa: N802 -- Qt naming
        if ev.type() != QtCore.QEvent.KeyPress or ev.key() not in _ENTER:
            return False
        c = self.parent()
        if popup.selectionModel().hasSelection() or not typed_in_full(c):
            return False
        popup.hide()
        # (posted: the field's own event filters and its dialog see it as any other key)
        key = QtGui.QKeyEvent(ev.type(), ev.key(), ev.modifiers(), ev.text())
        QtCore.QCoreApplication.postEvent(c.widget(), key)
        return True


def enter_keeps_name(c: QtWidgets.QCompleter) -> None:
    """Let Enter keep a name typed in full, in the list of ``c`` as it is now."""
    c.popup().installEventFilter(_EnterKeepsName(c))


def names_completer(names, parent, rows: int = 14) -> QtWidgets.QCompleter:
    """A completer over ``names`` (a list or a model): the names that hold the text typed."""
    if not isinstance(names, QtCore.QAbstractItemModel):
        names = QtCore.QStringListModel(list(names), parent)
    c = QtWidgets.QCompleter(names, parent)
    c.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
    c.setFilterMode(QtCore.Qt.MatchContains)
    c.setMaxVisibleItems(rows)
    enter_keeps_name(c)
    return c
