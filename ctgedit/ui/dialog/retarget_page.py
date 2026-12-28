"""Tools > Retarget Page: the page's tags, genie inputs and labels with their new texts, filled
by a find and replace pattern or typed, applied as one undo step."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from ...features import retarget as RT
from .. import messages
from ..dialog_buttons import dialog_buttons
from ..names import plural

from ..style.theme import color, empty_overlay, font, px, set_note_role
from ..tables import fit_rows_to_fields, make_resizable

_KIND, _OLD, _NEW, _STATE = range(4)


class RetargetPageDialog(QtWidgets.QDialog):
    """The table of a page. ``indices``: the selected objects ([] = none)."""

    #: the page was changed
    applied = QtCore.Signal()
    RESIZE = "both"

    def __init__(self, doc, indices=(), parent=None, **flags):
        super().__init__(parent)
        self._doc = doc
        self._indices = list(indices)
        self._flags = flags
        self.changed = 0  # how many fields were changed
        self.setWindowTitle("Retarget Page")

        self.find_edit = QtWidgets.QLineEdit()
        self.find_edit.setPlaceholderText("P101")
        self.find_edit.setToolTip("Also finds the text written with -, _ or a space")
        self.replace_edit = QtWidgets.QLineEdit()
        self.replace_edit.setPlaceholderText("P102")
        self.fill_button = QtWidgets.QPushButton("Fill")
        self.fill_button.setToolTip("Replace the text in the New column")
        self.fill_button.clicked.connect(lambda _=False: self.fill())
        bar = QtWidgets.QHBoxLayout()
        for text, w in (("Find:", self.find_edit), ("Replace with:", self.replace_edit)):
            lab = QtWidgets.QLabel(text)
            lab.setBuddy(w)
            bar.addWidget(lab)
            bar.addWidget(w, 1)
        for w in (self.find_edit, self.replace_edit):
            w.installEventFilter(self)
        self.find_edit.textChanged.connect(lambda t: self.fill_button.setEnabled(bool(t.strip())))
        self.fill_button.setEnabled(False)
        bar.addWidget(self.fill_button)

        self.selected_box = QtWidgets.QCheckBox("Selected objects only")
        self.selected_box.setChecked(bool(self._indices))
        self.selected_box.setVisible(bool(self._indices))
        self.selected_box.toggled.connect(lambda _on: self._load())

        self.table = t = QtWidgets.QTableWidget(0, 4, self)
        t.setHorizontalHeaderLabels(["Kind", "Old", "New", "State"])
        t.verticalHeader().hide()
        t.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        t.setEditTriggers(QtWidgets.QAbstractItemView.AllEditTriggers)
        make_resizable(t, "retarget_page", stretch=_NEW, fit_view=True, caps={_OLD: 0.45})
        fit_rows_to_fields(t)
        empty_overlay(t, "No tags, genie inputs or labels.")
        t.itemChanged.connect(self._typed)

        self.note = QtWidgets.QLabel()
        self.note.setWordWrap(True)
        self.buttons = dialog_buttons(self, ok="Retarget", accept=self.apply)
        lay = QtWidgets.QVBoxLayout(self)
        lay.addLayout(bar)
        lay.addWidget(self.selected_box)
        lay.addWidget(t, 1)
        lay.addWidget(self.note)
        lay.addWidget(self.buttons)
        self.resize(px(720), px(520))
        self._load()
        self.find_edit.setFocus()

    def eventFilter(self, obj, e) -> bool:  # noqa: N802 -- Qt API
        """Enter in Find or Replace with is Fill, elsewhere Retarget."""
        if e.type() in (QtCore.QEvent.FocusIn, QtCore.QEvent.FocusOut):
            retarget = self.buttons.button(QtWidgets.QDialogButtonBox.Ok)
            (self.fill_button if e.type() == QtCore.QEvent.FocusIn else retarget).setDefault(True)
        return super().eventFilter(obj, e)

    # -- the table -------------------------------------------------------------------------
    def _load(self) -> None:
        only = self._indices if self.selected_box.isChecked() else None
        self.model = RT.Retarget(self._doc, only or None, **self._flags)
        self._show(self.model.rows)

    def _show(self, rows, done: bool = False) -> None:
        """Fill the table with ``rows``; ``done``: they were applied."""
        self.rows = list(rows)
        t = self.table
        blocked = t.blockSignals(True)
        t.setRowCount(len(self.rows))
        for r, row in enumerate(self.rows):
            for c, text in enumerate((RT.KIND_NAMES[row.kind], row.old, row.new, "")):
                item = QtWidgets.QTableWidgetItem(text.replace("\r\n", " "))
                if c != _NEW or done or "\n" in row.new:  # (a text of several lines: Fill only)
                    item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
                t.setItem(r, c, item)
            self._mark(r)
        t.blockSignals(blocked)
        self._count()

    def _mark(self, r: int) -> None:
        """Row ``r``'s state: an unknown tag, a change, or how many fields have the text."""
        row, t = self.rows[r], self.table
        unknown = self.model.unknown(row)
        state = plural(row.count, "use")
        if self.changed:
            state = "Changed" if row.done else "Not changed"
        if unknown:
            state = "Unknown tag"
        item, new = t.item(r, _STATE), t.item(r, _NEW)
        item.setText(state)
        item.setToolTip(", ".join(unknown[:5]))
        item.setData(QtCore.Qt.ForegroundRole, color("warn") if unknown else None)
        new.setData(QtCore.Qt.ForegroundRole, color("warn") if unknown else None)
        new.setFont(font("body_strong" if row.changed else "body"))

    def _count(self) -> None:
        n = sum(r.changed for r in self.model.rows)
        self.buttons.button(QtWidgets.QDialogButtonBox.Ok).setEnabled(bool(n) and not self.changed)
        if not self.changed:
            self.note.setText("%s to change" % plural(n, "text") if n else "")

    def _typed(self, item) -> None:
        if item.column() != _NEW:
            return
        row = self.rows[item.row()]
        row.new = item.text() or row.old  # (an emptied cell: the text stays as it is)
        blocked = self.table.blockSignals(True)
        item.setText(row.new)
        self._mark(item.row())
        self.table.blockSignals(blocked)
        self._count()

    # -- the edit --------------------------------------------------------------------------
    def fill(self) -> None:
        find = self.find_edit.text().strip()
        if not find or self.changed:
            return
        n = self.model.fill(find, self.replace_edit.text().strip())
        self._show(self.model.rows)
        if not n:
            self.note.setText("'%s' is not in the New column." % find)

    def apply(self) -> None:
        """Write the changed texts; the table then shows what changed."""
        problem = self.model.problem()
        if problem:
            self._say(problem, "danger")
            return
        unknown = {n.lower() for r in self.model.rows if r.changed for n in self.model.unknown(r)}
        if unknown:
            is_ = "is" if len(unknown) == 1 else "are"
            text = "%s %s not in the project. Retarget anyway?" % (plural(len(unknown), "name"), is_)
            if not messages.confirm(self, self.windowTitle(), text, "Retarget", warning=True):
                return
        rep = self.model.apply()
        self.changed = rep.replaced
        self._show([r for r in self.model.rows if r.changed], done=bool(rep.replaced))
        text = "Changed %s." % plural(rep.replaced, "field")
        self._say(" ".join([text] + rep.problems[:3]), "warn" if rep.problems else "ok")
        if not rep.replaced:
            return
        for w in (self.find_edit, self.replace_edit, self.fill_button, self.selected_box):
            w.setEnabled(False)
        self.buttons.button(QtWidgets.QDialogButtonBox.Cancel).setText("Close")
        self.applied.emit()

    def _say(self, text: str, role: str) -> None:
        self.note.setText(text)
        set_note_role(self.note, role)
