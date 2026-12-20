"""A section of a dialog: a heading above its rows, no frame (docs/UI_GUIDE.md, 'Sections').
The place a titled QGroupBox had: :func:`section` gives the widget and the layout of its
rows."""

from __future__ import annotations

from typing import Tuple, Type

from PySide6 import QtWidgets

from ..style.theme import section_heading, sp


class Section(QtWidgets.QWidget):
    """A heading (:attr:`heading`) above :attr:`body`, which holds the section's rows."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(sp(1))
        self.heading = section_heading(title, self)
        outer.addWidget(self.heading)
        self.body = QtWidgets.QWidget(self)
        outer.addWidget(self.body, 1)
        self.setAccessibleName(title)

    def title(self) -> str:
        return self.heading.text()

    def setTitle(self, text: str) -> None:  # noqa: N802 -- as QGroupBox's
        self.heading.setText(text)
        self.heading.setAccessibleName(text)
        self.setAccessibleName(text)


def section(
    title: str, layout: Type[QtWidgets.QLayout] = QtWidgets.QVBoxLayout, parent=None
) -> Tuple[Section, QtWidgets.QLayout]:
    """(the section, the ``layout`` of its rows): the rows sit under the heading, flush
    with it."""
    sec = Section(title, parent)
    lay = layout(sec.body)
    lay.setContentsMargins(0, 0, 0, 0)
    return sec, lay
