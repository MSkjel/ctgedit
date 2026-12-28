"""The Inputs Table: several placed copies of one genie, one row per copy and one column per
input, filled down, numbered or pasted from a spreadsheet; one undo step."""

from __future__ import annotations

import os
from typing import Dict, List, Optional, Sequence

from PySide6 import QtCore, QtGui, QtWidgets

from ...features import genie_uses as GU
from ...features import tag_uses as TU
from ...features.genie_steps import series_values
from ...features.object_labels import object_label
from ..dialog_buttons import dialog_buttons
from ..number_field import NumberField
from ..panels.sa_pickers import equipment_completer, is_equipment_param, unknown_equipment
from ..style.theme import color, px
from ..tables import fit_rows_to_fields, make_resizable


class _CellDelegate(QtWidgets.QStyledItemDelegate):
    """A cell edited with the tags of the page's scope to complete, where the input takes one."""

    def __init__(self, table: "InputsTableDialog"):
        super().__init__(table)
        self._table = table

    def createEditor(self, parent, option, index):  # noqa: N802 -- Qt naming
        return self._table.cell_editor(parent, index.column())

    def setEditorData(self, editor, index):  # noqa: N802 -- Qt naming
        editor.setText(index.data(QtCore.Qt.EditRole) or "")

    def setModelData(self, editor, model, index):  # noqa: N802 -- Qt naming
        model.setData(index, editor.text())

    def eventFilter(self, editor, ev):  # noqa: N802 -- Qt naming
        """Enter goes on to the cell below."""
        if ev.type() != QtCore.QEvent.KeyPress or ev.key() not in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            return super().eventFilter(editor, ev)
        self.commitData.emit(editor)
        self.closeEditor.emit(editor, QtWidgets.QAbstractItemDelegate.NoHint)
        t = self._table.table
        if t.currentRow() + 1 < t.rowCount():
            t.setCurrentCell(t.currentRow() + 1, t.currentColumn())
        return True


class InputsTableDialog(QtWidgets.QDialog):
    """The inputs of the placed genies ``indices`` of ``doc``; OK writes the changed ones."""

    RESIZE = "both"

    def __init__(self, doc, indices: Sequence[int], context=None, parent=None):
        super().__init__(parent)
        self._doc = doc
        self._context = context
        self.indices = list(indices)
        self._was: List[Dict[str, str]] = [dict(doc.genie_all_params(i)) for i in self.indices]
        self.names = list(dict.fromkeys(k for v in self._was for k in v))
        self.ref = "%s.%s" % tuple(doc.genie_link(self.indices[0])[:2])
        self._uses = doc.genie_param_uses(self.indices[0]) or {}
        self._no_tags = doc.tag_index().empty()  # (no tag list: nothing is unknown)
        self.setWindowTitle("Inputs Table - %s" % self.ref)

        self.table = t = QtWidgets.QTableWidget(len(self.indices), len(self.names), self)
        t.setHorizontalHeaderLabels(self.names)
        t.setVerticalHeaderLabels([self._row_name(i) for i in self.indices])
        t.setItemDelegate(_CellDelegate(self))
        t.setEditTriggers(QtWidgets.QAbstractItemView.AllEditTriggers)
        t.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        for r, values in enumerate(self._was):
            for c, name in enumerate(self.names):
                t.setItem(r, c, QtWidgets.QTableWidgetItem(values.get(name) or ""))
        make_resizable(t, "inputs_table", stretch=len(self.names) - 1)
        fit_rows_to_fields(t)
        t.itemChanged.connect(self._mark)
        t.itemSelectionChanged.connect(self._selection_changed)

        self.fill_button = b = QtWidgets.QPushButton("Fill Down")
        b.setToolTip("Copy the top selected cell of each column to the cells below it (Ctrl+D)")
        b.clicked.connect(lambda _=False: self.fill_down())
        self.series_button = s = QtWidgets.QPushButton("Number Series")
        s.setToolTip("Number the selected cells of each column on from the top one")
        s.clicked.connect(lambda _=False: self.number_series())
        self.step_field = NumberField(self, lo=1, hi=1000, value=1)
        step = QtWidgets.QLabel("Step:")
        step.setBuddy(self.step_field)
        bar = QtWidgets.QHBoxLayout()
        for w in (b, s, step, self.step_field):
            bar.addWidget(w)
        for button in (b, s):
            button.setAutoDefault(False)
        bar.addStretch(1)
        self.note = QtWidgets.QLabel()
        bar.addWidget(self.note)

        for key, slot in (
            (QtGui.QKeySequence("Ctrl+D"), self.fill_down),
            (QtGui.QKeySequence(QtGui.QKeySequence.Copy), self.copy_cells),
            (QtGui.QKeySequence(QtGui.QKeySequence.Paste), self.paste_cells),
            (QtGui.QKeySequence(QtGui.QKeySequence.Delete), self.clear_cells),
        ):
            sc = QtGui.QShortcut(key, t, slot)
            sc.setContext(QtCore.Qt.WidgetShortcut)
        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(bar)
        lay.addWidget(t, 1)
        lay.addWidget(dialog_buttons(self))
        self.resize(px(760), px(420))
        self._mark()
        t.selectColumn(0)
        t.setCurrentCell(0, 0, QtCore.QItemSelectionModel.NoUpdate)

    def _row_name(self, index: int) -> str:
        label = object_label(self._doc, index)
        return label[label.find(" AN") + 1 :] if " AN" in label else label

    # -- cells -----------------------------------------------------------------------------
    def _takes_tags(self, column: int) -> bool:
        use = self._uses.get(self.names[column].lower())
        return use is None or use.role not in (GU.ROLE_TEXT, GU.ROLE_OTHER)

    def cell_editor(self, parent, column: int) -> QtWidgets.QWidget:
        if self._context is None or not self._takes_tags(column):
            return QtWidgets.QLineEdit(parent)
        from ..objprops.expression import ExpressionField

        if is_equipment_param(self.names[column]):
            ed = QtWidgets.QLineEdit(parent)
            ed.setCompleter(equipment_completer(self._context.project_dir, ed))
            return ed

        ed = ExpressionField(self._context, parent, field_kind="tag")
        ed.set_names(self._context.completion_model())
        return ed

    def value(self, row: int, column: int) -> str:
        item = self.table.item(row, column)
        return item.text() if item is not None else ""

    def _set(self, cells: Dict[tuple, str]) -> None:
        blocked = self.table.blockSignals(True)
        for (r, c), text in cells.items():
            self.table.item(r, c).setText(text)
        self.table.blockSignals(blocked)
        self.table.viewport().update()
        self._mark()

    def _picked(self) -> Dict[int, List[int]]:
        """The selected rows of each column with a selection."""
        out: Dict[int, List[int]] = {}
        for ix in sorted(self.table.selectedIndexes(), key=lambda i: (i.column(), i.row())):
            out.setdefault(ix.column(), []).append(ix.row())
        return out

    def _selection_changed(self) -> None:
        several = any(len(rows) > 1 for rows in self._picked().values())
        self.fill_button.setEnabled(several)
        self.series_button.setEnabled(several)

    def _unknown(self, row: int, column: int) -> List[str]:
        """The equipment or tags the cell's value names that the page's scope does not have."""
        value = self.value(row, column).strip()
        if is_equipment_param(self.names[column]):
            return [value] if value in self._unknown_equipment else []
        if self._no_tags:
            return []
        names = TU.input_tags(self._uses.get(self.names[column].lower()), value)
        return [n for n in names if self._doc.tag_entry(n) is None]

    def _mark(self, *_a) -> None:
        """Colour the cells whose tags or equipment are not known, and count them."""
        rows = [
            {name: self.value(r, c) for c, name in enumerate(self.names)}
            for r in range(self.table.rowCount())
        ]
        folder = os.path.dirname(os.path.abspath(self._doc.path)) if self._doc.path else ""
        self._unknown_equipment = unknown_equipment(folder, rows)
        blocked = self.table.blockSignals(True)
        bad = 0
        for r in range(self.table.rowCount()):
            for c in range(self.table.columnCount()):
                unknown = self._unknown(r, c)
                item = self.table.item(r, c)
                item.setData(QtCore.Qt.ForegroundRole, color("warn") if unknown else None)
                item.setToolTip("Not in the project: %s" % ", ".join(unknown[:3]) if unknown else "")
                bad += bool(unknown)
        self.table.blockSignals(blocked)
        self.note.setText("" if not bad else "%d unknown" % bad)
        self.note.setToolTip("Tags and equipment the project does not have" if bad else "")

    # -- filling ---------------------------------------------------------------------------
    def fill_down(self) -> None:
        self._set({(r, c): self.value(rows[0], c) for c, rows in self._picked().items() for r in rows[1:]})

    def number_series(self) -> None:
        """Every selected column numbered on from its top selected cell."""
        cells, counted = {}, False
        for c, rows in self._picked().items():
            name = self.names[c]
            first, step = self.value(rows[0], c), self.step_field.value()
            if first.isascii() and first.isdigit():  # (a plain number: no tag or label)
                series = [str(int(first) + step * k).zfill(len(first)) for k in range(len(rows))]
            else:
                series = [v[name] for v in series_values({name: first}, len(rows), step, {})]
            cells.update({(r, c): v for r, v in zip(rows, series)})
            counted |= len(set(series)) > 1
        self._set(cells)
        if cells and not counted:
            self.note.setText("No number to count on from")

    def clear_cells(self) -> None:
        self._set({(r, c): "" for c, rows in self._picked().items() for r in rows})

    def copy_cells(self) -> None:
        picked = self._picked()
        rows = sorted({r for got in picked.values() for r in got})
        QtWidgets.QApplication.clipboard().setText(
            "\n".join("\t".join(self.value(r, c) for c in sorted(picked)) for r in rows)
        )

    def paste_cells(self) -> None:
        """Rows and columns of text from the clipboard, from the top left selected cell; one
        value fills the whole selection."""
        text = QtWidgets.QApplication.clipboard().text().replace("\r\n", "\n").rstrip("\n")
        picked = self._picked()
        if not text or not picked:
            return
        grid = [line.split("\t") for line in text.split("\n")]
        if len(grid) == 1 and len(grid[0]) == 1:
            self._set({(r, c): grid[0][0] for c, rows in picked.items() for r in rows})
            return
        top, left = min(rows[0] for rows in picked.values()), min(picked)
        self._set(
            {
                (top + r, left + c): v
                for r, line in enumerate(grid)
                for c, v in enumerate(line)
                if top + r < self.table.rowCount() and left + c < self.table.columnCount()
            }
        )

    # -- the edit --------------------------------------------------------------------------
    def changes(self) -> Dict[int, Dict[str, str]]:
        """{genie: {input: new value}} of the changed cells."""
        out: Dict[int, Dict[str, str]] = {}
        for r, i in enumerate(self.indices):
            for c, name in enumerate(self.names):
                v = self.value(r, c)
                if v != (self._was[r].get(name) or ""):
                    out.setdefault(i, {})[name] = v
        return out

    def accept(self) -> None:
        """OK: a value the page cannot store keeps the table, and what is typed in it, open."""
        from .genie_dialogs import refuse_unstorable

        if not refuse_unstorable(self, (kv for got in self.changes().values() for kv in got.items())):
            super().accept()

    def apply(self) -> int:
        """Write the changed inputs as one undo step. How many genies changed."""
        todo = self.changes()
        done = 0
        with self._doc.batch("genie inputs"):
            for i in sorted(todo, reverse=True):  # (a genie may change its number of records)
                done += bool(self._doc.set_genie_bindings(i, todo[i]))
        return done


def edit_inputs_table(doc, indices: Sequence[int], context=None, parent=None) -> Optional[int]:
    """Show the table; how many genies changed, None when it was cancelled."""
    dlg = InputsTableDialog(doc, indices, context, parent)
    if dlg.exec() != QtWidgets.QDialog.Accepted:
        return None
    return dlg.apply()
