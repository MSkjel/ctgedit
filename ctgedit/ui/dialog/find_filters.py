"""Find and Replace > Options > Filters."""

from __future__ import annotations

import re
from typing import Dict, List

from PySide6 import QtCore, QtWidgets

from ...features import field_template as FT
from ...features import find_replace as FR
from ..completion import enter_keeps_name
from ..style.theme import sp as _sp

#: (FindOptions field, label, tool tip) of each filter kind
FILTER_KINDS = [
    ("pages", "Pages", "The page's name, such as Mixing_L3"),
    (
        "fields",
        "Fields",
        "A field key or name, such as CMD or Tag",
    ),
    (
        "genies",
        "Genies and symbols",
        "The genie or symbol's library and element, such as pumps.pump_1",
    ),
    ("objects", "Objects", "An object name or AN, or the name of its group or genie"),
]
_LABEL = {k: label for k, label, _t in FILTER_KINDS}
#: the RegexToggle key of the rows' text boxes
_REGEX_KEY = "Find filter"


class FilterRow(QtWidgets.QWidget):
    """One filter: [what] [match / do not match] [text .*] [remove]."""

    changed = QtCore.Signal()
    removeRequested = QtCore.Signal(object)

    def __init__(self, kind: str = "pages", exclude: bool = False, text: str = "", regex: bool = False):
        super().__init__()
        from ..style.theme import RegexToggle, icon

        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(_sp(2))
        self.kind_box = QtWidgets.QComboBox()
        for k, label, tip in FILTER_KINDS:
            self.kind_box.addItem(label, k)
            self.kind_box.setItemData(self.kind_box.count() - 1, tip, QtCore.Qt.ToolTipRole)
        self.kind_box.setAccessibleName("Filter on")
        self.mode_box = QtWidgets.QComboBox()
        self.mode_box.addItem("match", False)
        self.mode_box.addItem("do not match", True)
        self.mode_box.setAccessibleName("Keep or leave out")
        self.edit = QtWidgets.QLineEdit(text)
        self.edit.setAccessibleName("Filter text")
        self.edit.setPlaceholderText("Part of the name (not case-sensitive)")
        self.edit.setToolTip("Matches anywhere in the name; with .* on, a regular expression")
        self.regex = RegexToggle(self.edit, _REGEX_KEY)
        self.regex.set_on(regex)
        self.remove = QtWidgets.QToolButton()
        self.remove.setIcon(icon("close"))
        self.remove.setAutoRaise(True)
        self.remove.setToolTip("Remove this filter")
        self.remove.setAccessibleName("Remove filter")
        lay.addWidget(self.kind_box)
        lay.addWidget(self.mode_box)
        lay.addWidget(self.edit, 1)
        lay.addWidget(self.remove)
        self.kind_box.setCurrentIndex(max(0, self.kind_box.findData(kind)))
        self.mode_box.setCurrentIndex(1 if exclude else 0)
        self._tip()
        self.kind_box.currentIndexChanged.connect(lambda _i: self._tip())
        self.mode_box.currentIndexChanged.connect(lambda _i: self.changed.emit())
        self.edit.textChanged.connect(lambda _t: self.changed.emit())
        self.regex.toggled.connect(lambda _on: self.changed.emit())
        self.remove.clicked.connect(lambda: self.removeRequested.emit(self))

    def _tip(self) -> None:
        """The kind box says what its choice looks at."""
        self.kind_box.setToolTip(dict((k, t) for k, _l, t in FILTER_KINDS).get(self.kind(), ""))
        self.changed.emit()

    def kind(self) -> str:
        return self.kind_box.currentData()

    def exclude(self) -> bool:
        return bool(self.mode_box.currentData())

    def pattern(self) -> str:
        """The row as a regular expression ('' = no condition)."""
        text = self.edit.text().strip()
        if not text:
            return ""
        return text if self.regex.on else re.escape(text)

    def problem(self) -> str:
        if not (self.regex.on and self.edit.text().strip()):
            return ""
        try:
            re.compile(self.edit.text().strip())
        except re.error as e:
            return str(e)
        return ""

    def summary(self) -> str:
        text = self.edit.text().strip()
        if not text:
            return ""
        return "%s %s %s" % (
            _LABEL.get(self.kind(), self.kind()).lower(),
            "not matching" if self.exclude() else "matching",
            text,
        )

    def state(self) -> dict:
        return {
            "kind": self.kind(),
            "exclude": self.exclude(),
            "text": self.edit.text(),
            "regex": self.regex.on,
        }


def template_problem(text: str) -> str:
    """Why the {{ }} in ``text`` cannot be read ('' = it can, or there is none)."""
    why = FT.problem(text)
    return "Not a valid template (%s)" % why if why else ""


class InputBox(QtWidgets.QComboBox):
    requested = QtCore.Signal()

    def showPopup(self) -> None:  # noqa: N802
        self.requested.emit()
        super().showPopup()


class ConditionRow(QtWidgets.QWidget):
    changed = QtCore.Signal()
    removeRequested = QtCore.Signal(object)

    def __init__(self, condition: FR.GenieCondition):
        super().__init__()
        from ..style.theme import icon

        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(_sp(2))
        self.field = InputBox()
        self.field.setEditable(True)
        self.field.setInsertPolicy(QtWidgets.QComboBox.NoInsert)
        self.field.completer().setCompletionMode(QtWidgets.QCompleter.PopupCompletion)
        enter_keeps_name(self.field.completer())
        self.field.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.field.setMinimumContentsLength(8)
        self.field.setAccessibleName("Genie input name")
        self.field.lineEdit().setPlaceholderText("Input name")
        self.field.setEditText(condition.field)
        self.field.setToolTip("An input name of the outermost Genie, in any case")
        self.operator = QtWidgets.QComboBox()
        self.operator.setAccessibleName("Input comparison")
        for key, label in FR.CONDITION_OPERATORS.items():
            self.operator.addItem(label, key)
        self.operator.setCurrentIndex(self.operator.findData(condition.operator))
        self.edit = QtWidgets.QLineEdit(condition.value)
        self.edit.setPlaceholderText("Value (case-insensitive)")
        self.edit.setAccessibleName("Genie input value")
        self.remove = QtWidgets.QToolButton()
        self.remove.setIcon(icon("close"))
        self.remove.setAutoRaise(True)
        self.remove.setToolTip("Remove condition")
        self.remove.setAccessibleName("Remove Genie condition")
        lay.addWidget(self.field, 2)
        lay.addWidget(self.operator)
        lay.addWidget(self.edit, 3)
        lay.addWidget(self.remove)
        self._sync()
        self.operator.currentIndexChanged.connect(self._sync)
        self.edit.textChanged.connect(self._sync)
        self.field.currentTextChanged.connect(lambda _text: self.changed.emit())
        self.remove.clicked.connect(lambda: self.removeRequested.emit(self))

    def _sync(self) -> None:
        from ..style.theme import mark_invalid

        op = self.operator.currentData()
        self.edit.setVisible(op not in FR.VALUELESS)
        self.edit.setPlaceholderText("Regular expression" if op == "regex" else "Value (case-insensitive)")
        text = self.edit.text()
        mark_invalid(self.edit, template_problem(text) or (FR.regex_problem(text) if op == "regex" else ""))
        self.changed.emit()

    def condition(self) -> FR.GenieCondition:
        op = self.operator.currentData() or ""
        return FR.GenieCondition(
            self.field.currentText().strip(), op, "" if op in FR.VALUELESS else self.edit.text()
        )

    def suggest(self, names) -> None:
        field = self.field
        if field.count() == len(names) and all(field.itemText(i) == name for i, name in enumerate(names)):
            return
        text = field.currentText()
        cursor = field.lineEdit().cursorPosition()
        with QtCore.QSignalBlocker(field):
            field.clear()
            field.addItems(names)
            field.setCurrentIndex(-1)
            field.setEditText(text)
            field.lineEdit().setCursorPosition(cursor)


class FilterList(QtWidgets.QWidget):
    """The filter rows and Add Filter. A name passes when it matches one 'match' row of its
    kind (if any) and no 'do not match' row."""

    changed = QtCore.Signal()

    inputsRequested = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lay = QtWidgets.QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(_sp(1))
        self.rows: List[FilterRow] = []
        self.conditions: list[ConditionRow] = []
        self.header = QtWidgets.QWidget()
        head = QtWidgets.QHBoxLayout(self.header)
        head.setContentsMargins(0, 0, 0, 0)
        self.condition_label = QtWidgets.QLabel()
        head.addWidget(self.condition_label)
        self.combine = QtWidgets.QComboBox()
        self.combine.addItems(["all conditions", "any condition"])
        self.combine.setAccessibleName("Match Genie conditions")
        self.combine.currentIndexChanged.connect(lambda _i: self.changed.emit())
        head.addWidget(self.combine)
        head.addStretch()
        self.input_note = QtWidgets.QLabel()
        head.addWidget(self.input_note)
        self.header.hide()
        self._lay.addWidget(self.header)
        foot = QtWidgets.QHBoxLayout()
        self.add_button = QtWidgets.QPushButton("Add Filter")
        self.add_button.setAutoDefault(False)
        self.add_button.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        self.add_button.setToolTip("Include or leave out pages, fields, genies or objects by name")
        self.add_button.clicked.connect(lambda: self.add().edit.setFocus())
        self.add_condition_button = QtWidgets.QPushButton("Add Genie Condition")
        self.add_condition_button.setAutoDefault(False)
        self.add_condition_button.setToolTip(
            "Only find fields on Genies whose inputs match these conditions."
        )
        self.add_condition_button.clicked.connect(lambda: self.add_condition().field.setFocus())
        self.note = QtWidgets.QLabel("No filters applied.")
        from ..style.theme import set_note_role

        set_note_role(self.note)
        foot.addWidget(self.add_button)
        foot.addWidget(self.add_condition_button)
        foot.addWidget(self.note, 1)
        foot.addStretch(0)
        self._lay.addLayout(foot)

    def add(
        self, kind: str = "pages", text: str = "", exclude: bool = False, regex: bool = False
    ) -> FilterRow:
        row = FilterRow(kind, exclude, text, regex)
        row.changed.connect(self.changed)
        row.removeRequested.connect(self.remove)
        self._lay.insertWidget(len(self.rows), row)
        self.rows.append(row)
        self._sync()
        self.changed.emit()
        return row

    def remove(self, row: FilterRow) -> None:
        if row in self.rows:
            self.rows.remove(row)
            row.setParent(None)
            row.deleteLater()
            self._sync()
            self.changed.emit()

    def add_condition(self, field="", operator="contains", value="") -> ConditionRow:
        row = ConditionRow(FR.GenieCondition(field, operator, value))
        row.changed.connect(self.changed)
        row.field.requested.connect(self.inputsRequested)
        row.removeRequested.connect(self.remove_condition)
        self.conditions.append(row)
        self._lay.insertWidget(self._lay.count() - 1, row)
        self._sync()
        self.changed.emit()
        self.inputsRequested.emit()
        return row

    def remove_condition(self, row) -> None:
        self.conditions.remove(row)
        row.setParent(None)
        row.deleteLater()
        self._sync()
        self.changed.emit()

    def clear(self) -> None:
        for row in list(self.conditions):
            self.remove_condition(row)
        self.combine.setCurrentIndex(0)
        for row in list(self.rows):
            self.remove(row)

    def _sync(self) -> None:
        self.note.setVisible(not self.rows and not self.conditions)
        self.header.setVisible(bool(self.conditions))
        multiple = len(self.conditions) > 1
        self.condition_label.setText("On the same Genie, match" if multiple else "Only on Genies where")
        self.combine.setVisible(multiple)

    def values(self) -> Dict[str, FR.NameFilter]:
        """{FindOptions field: NameFilter} of the rows."""
        inc: Dict[str, List[str]] = {}
        exc: Dict[str, List[str]] = {}
        for row in self.rows:
            pat = row.pattern()
            if pat:
                (exc if row.exclude() else inc).setdefault(row.kind(), []).append("(?:%s)" % pat)
        return {
            k: FR.NameFilter("|".join(inc.get(k, ())), "|".join(exc.get(k, ()))) for k, _l, _t in FILTER_KINDS
        }

    def problem(self) -> str:
        for row in self.conditions:
            if error := row.condition().problem():
                return error.rstrip(".")
        for row in self.rows:
            err = row.problem()
            if err:
                return "The %s filter is not a regular expression (%s)" % (
                    _LABEL.get(row.kind(), row.kind()).lower(),
                    err,
                )
        return ""

    def summary(self) -> List[str]:
        notes = [s for s in (row.summary() for row in self.rows) if s]
        if self.conditions:
            joiner = " or " if self.combine.currentIndex() else " and "
            parts = []
            for row in self.conditions:
                c = row.condition()
                parts.append(" ".join((c.field or "input", row.operator.currentText(), c.value)).rstrip())
            notes.append("Genie " + joiner.join(parts))
        return notes

    def state(self) -> list:
        rows = [row.state() for row in self.rows]
        for row in self.conditions:
            c = row.condition()
            rows.append(
                {
                    "kind": "condition",
                    "field": c.field,
                    "operator": c.operator,
                    "value": c.value,
                    "any": bool(self.combine.currentIndex()),
                }
            )
        return rows

    def set_state(self, rows) -> None:
        self.blockSignals(True)
        try:
            self.clear()
            for r in rows or ():
                if isinstance(r, dict) and r.get("kind") == "condition":
                    self.combine.setCurrentIndex(int(bool(r.get("any"))))
                    self.add_condition(
                        str(r.get("field", "")), str(r.get("operator", "")), str(r.get("value", ""))
                    )
                elif isinstance(r, dict) and r.get("kind") in _LABEL:
                    self.add(
                        r["kind"], str(r.get("text") or ""), bool(r.get("exclude")), bool(r.get("regex"))
                    )
        finally:
            self.blockSignals(False)
        self.changed.emit()
