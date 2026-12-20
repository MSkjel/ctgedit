"""One Save Changes question for several unsaved pages."""

from __future__ import annotations

from ..names import plural

from PySide6 import QtCore, QtWidgets

#: the columns of the list
COLUMNS = ("Page", "Project", "Changes", "Folder")


class SaveChangesDialog(QtWidgets.QDialog):
    """``rows`` = [(key, page, project, changes, folder, ticked)]: ``key`` is handed back by
    :meth:`selected` for the ticked rows. :meth:`exec_choice` returns SAVE, DISCARD or
    CANCEL."""

    SAVE, DISCARD, CANCEL = 1, 2, 0
    RESIZE = "both"

    def __init__(self, rows, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Unsaved Changes - ctgedit")
        self._keys = [r[0] for r in rows]
        self.choice = self.CANCEL
        lay = QtWidgets.QVBoxLayout(self)
        intro = QtWidgets.QLabel("Save the changes to these pages?")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.table = QtWidgets.QTableWidget(len(rows), len(COLUMNS), self)
        self.table.setHorizontalHeaderLabels(list(COLUMNS))
        # one line a row: a long folder loses its middle, not all but 'C:' (the tool tip
        # has it all)
        self.table.setTextElideMode(QtCore.Qt.ElideMiddle)
        self.table.setAccessibleName("Pages with unsaved changes")
        for r, (_key, page, project, changes, folder, ticked) in enumerate(rows):
            for c, text in enumerate((page, project, changes, folder)):
                it = QtWidgets.QTableWidgetItem(text)
                it.setToolTip(text)
                if c == 0:
                    it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                    it.setCheckState(QtCore.Qt.Checked if ticked else QtCore.Qt.Unchecked)
                self.table.setItem(r, c, it)
        from .lists import result_view

        result_view(self.table, "SaveChangesDialog/pages", stretch=3)
        lay.addWidget(self.table, 1)
        # what the save button does now, in words (the unticked pages lose their changes)
        from ..style.theme import note_label

        self.outcome = note_label("", "text_dim", self)
        self.outcome.setAccessibleName("What saving does")
        lay.addWidget(self.outcome)
        from ..dialog_buttons import dialog_buttons

        # (Discard All is the dialog's own action, left; Save and Cancel right)
        bb = dialog_buttons(
            self,
            ok="Save All",
            accept=lambda: self._done(self.SAVE),
            reject=lambda: self._done(self.CANCEL),
            extra=(
                (
                    "Discard All",
                    lambda: self._done(self.DISCARD),
                    "Close every page in the list without saving",
                ),
            ),
        )
        B = QtWidgets.QDialogButtonBox
        self.btn_save, self.btn_cancel = bb.button(B.Ok), bb.button(B.Cancel)
        self.btn_discard = bb.extra[0]
        self.btn_save.setToolTip("Save the ticked pages. Unticked pages are closed without saving")
        lay.addWidget(bb)
        self.table.itemChanged.connect(lambda _it: self._sync())
        self._sync()
        self.resize(640, min(440, 160 + 26 * len(rows)))

    def _sync(self) -> None:
        """Save only with a ticked page (with none it would close them all unsaved:
        Don't Save says that), and the outcome in words beside the buttons."""
        n = len(self.selected())
        total = len(self._keys)

        def pages(k: int) -> str:
            return plural(k, "page")

        if n == 0:
            text = "No page is ticked. Tick the pages to save, or choose Discard All."
            label = "Save"
        elif n == total:
            text = "Save %s." % pages(n)
            label = "Save All" if n > 1 else "Save"
        else:
            text = "Save %s and discard the changes to %s." % (pages(n), pages(total - n))
            # (the button says it discards too: 'Save Selected' read as 'the others stay')
            label = "Save %d, Discard %d" % (n, total - n)
        self.outcome.setText(text)
        self.btn_save.setText(label)
        self.btn_save.setEnabled(n > 0)
        # (Enter never discards: with nothing ticked, or some unticked, it is Cancel)
        self.btn_save.setDefault(0 < n == total)
        self.btn_cancel.setDefault(not 0 < n == total)

    def set_ticked(self, row: int, on: bool) -> None:
        it = self.table.item(row, 0)
        if it is not None:
            it.setCheckState(QtCore.Qt.Checked if on else QtCore.Qt.Unchecked)

    def selected(self) -> list:
        """The keys of the ticked rows, in list order."""
        return [
            k
            for r, k in enumerate(self._keys)
            if self.table.item(r, 0) is not None and self.table.item(r, 0).checkState() == QtCore.Qt.Checked
        ]

    def _done(self, choice: int) -> None:
        self.choice = choice
        (self.reject if choice == self.CANCEL else self.accept)()

    def exec_choice(self) -> int:
        self.exec()
        return self.choice
