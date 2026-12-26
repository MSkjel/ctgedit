"""Super genie dialogs."""

from __future__ import annotations

from ..dialog_buttons import dialog_buttons

import os
from typing import Callable, List, Optional, Sequence

from PySide6 import QtCore, QtWidgets

from ...infra.logsetup import note_exception as _note_exc


def library_token(lib_path: str) -> str:
    """The library name a reference writes for ``lib_path``: its file stem,
    lower-cased when the file name is all capitals (the shipped CONTROLS.CTM /
    VALVES.CTM are referenced as 'controls' / 'valves')."""
    stem = os.path.splitext(os.path.basename(lib_path))[0]
    return stem.lower() if stem.isupper() else stem


def supergenie_name_advice(name: str) -> str:
    """The advice for a new super genie name ('' when there is none): start
    it with '!' (help 1172237): the page it creates keeps that name, and
    '!' pages are system pages."""
    name = (name or "").strip()
    if not name or name.startswith("!"):
        return ""
    return (
        "Super genie names usually start with '!' (for example '!%s'). The page it "
        "creates takes that name." % name.split("@", 1)[0]
    )


class AttachSuperGeniesDialog(QtWidgets.QDialog):
    """Tools > Genies and Symbols > Attach Super Genies."""

    def __init__(
        self,
        attachments: Sequence[str],
        parent=None,
        *,
        genie: str = "",
        project_dir: Optional[str] = None,
        problem: Optional[Callable[[str], Optional[str]]] = None,
        pick: Optional[Callable[[], Optional[str]]] = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Attach Super Genies" + (" - %s" % genie if genie else ""))
        self._problem = problem
        self._pick = pick
        self._project_dir = project_dir
        self._initial = [a for a in attachments]
        lay = QtWidgets.QVBoxLayout(self)
        from ..style.theme import note_label, px

        intro = QtWidgets.QLabel("Super genies this genie opens.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self._list = QtWidgets.QListWidget()
        self._list.setMinimumWidth(px(320))
        from ..style.theme import empty_overlay

        self._empty = empty_overlay(self._list, "No super genie is attached.")
        lay.addWidget(self._list, 1)
        from .lists import list_buttons

        row = list_buttons(
            self._list,
            add=self._add,
            remove=self._remove,
            up=lambda: self._move(-1),
            down=lambda: self._move(1),
            tips={"add": "Choose a super genie"},
            can=self._can,
        )
        self._buttons_row = row
        b = row.buttons
        self.btn_add, self.btn_remove, self.btn_up, self.btn_down = b["add"], b["remove"], b["up"], b["down"]
        lay.addLayout(row)
        self._msg = note_label("", "danger", self)
        lay.addWidget(self._msg)
        buttons = dialog_buttons(self)
        lay.addWidget(buttons)
        self._list.currentRowChanged.connect(lambda _r: self._sync())
        for name in attachments:
            self._append(name)
        self._sync()

    # -- rows --------------------------------------------------------------------------
    def _append(self, name: str) -> None:
        from ...format import supergenie as SG

        lib, _, elem = name.rpartition(".")  # (the last dot, as CtDraw splits a link)
        it = QtWidgets.QListWidgetItem(name)
        it.setData(QtCore.Qt.UserRole, name)
        why = None
        if self._problem is not None:
            try:
                why = self._problem(name)
            except Exception:  # noqa: BLE001 -- a hint only
                _note_exc("supergenie_dialogs._append", name=name)
                why = None
        page = SG.page_name(elem) or elem
        if why:
            from ..style.theme import color

            it.setForeground(color("warn"))
            it.setToolTip(why)
            it.setText("%s (not found)" % name)
        else:
            it.setToolTip("Creates page '%s' when the genie is placed" % page)
        self._list.addItem(it)

    def names(self) -> List[str]:
        return [self._list.item(i).data(QtCore.Qt.UserRole) for i in range(self._list.count())]

    def add_name(self, name: str) -> bool:
        """Add ``name`` ('library.name', '@SUPER' optional). False (with the
        reason shown) when it is already listed or cannot be attached."""
        name = (name or "").strip().split("@", 1)[0]
        if not name:
            return False
        if name.lower() in {n.lower() for n in self.names()}:
            self._msg.setText("'%s' is already attached." % name)
            return False
        if self._problem is not None:
            why = self._problem(name)
            if why:
                self._msg.setText(why)
                return False
        self._append(name)
        self._list.setCurrentRow(self._list.count() - 1)
        self._msg.setText("")
        self._sync()
        return True

    def _default_pick(self) -> Optional[str]:
        from ..browser import PageBrowserDialog

        got = PageBrowserDialog.get_library_element(
            self, self._project_dir, "supergenie", title="Select Super Genie"
        )
        if got is None:
            return None
        path, element = got
        return "%s.%s" % (library_token(path), element.split("@", 1)[0])

    def _add(self) -> None:
        pick = self._pick or self._default_pick
        name = pick()
        if name:
            self.add_name(name)

    def _remove(self) -> None:
        r = self._list.currentRow()
        if r >= 0:
            self._list.takeItem(r)
        self._msg.setText("")
        self._sync()

    def _move(self, step: int) -> None:
        r = self._list.currentRow()
        k = r + step
        if r < 0 or not 0 <= k < self._list.count():
            return
        it = self._list.takeItem(r)
        self._list.insertItem(k, it)
        self._list.setCurrentRow(k)
        self._sync()

    def _can(self, key: str) -> bool:
        r = self._list.currentRow()
        n = self._list.count()
        return {"add": True, "remove": r >= 0, "up": r > 0, "down": 0 <= r < n - 1}[key]

    def _sync(self) -> None:
        self._buttons_row.sync()


# ------------------------------------------------------------ open guard
class SuperGeniePageQuestion:
    """Asked before a page created from a super genie opens (see the module docstring):
    messages.choose with the ways it can open. ``choice()`` after :meth:`exec`: 'edit'
    (open it for editing), 'view' (read-only), 'definition' (open the super genie) or
    'cancel'."""

    TITLE = "Page Created from a Super Genie"

    def __init__(
        self, page: str, supergenie: str, allow_edit: bool, parent=None, can_open_definition: bool = True
    ):
        self._parent = parent
        self._choice = "cancel"
        if allow_edit:
            self.text = (
                "'%s' was created from super genie '%s'. Update Pages creates it again "
                "and overwrites your changes. Open it for editing anyway?" % (page, supergenie)
            )
        else:
            self.text = (
                "'%s' was created from super genie '%s'. To change it, edit the super "
                "genie. You can also open the page read-only." % (page, supergenie)
            )
        self.detail = "Set by [CtDraw.RSC] AllowEditSuperGeniePage in citect.ini (now %d)." % (
            1 if allow_edit else 0
        )
        #: the answers offered: key -> the button's text (Cancel too)
        self.buttons = {}
        if can_open_definition:
            self.buttons["definition"] = "Edit Super Genie"
        if allow_edit:
            self.buttons["edit"] = "Open Page"
        self.buttons["view"] = "Open Read-Only"
        self.buttons["cancel"] = "Cancel"
        #: what Enter picks: the safe answer, never editing the generated page
        self.default = "definition" if can_open_definition else "view"

    def exec(self) -> str:
        from ..messages import choose

        actions = [t for k, t in self.buttons.items() if k != "cancel"]
        got = choose(
            self._parent,
            self.TITLE,
            self.text,
            actions,
            default=self.buttons[self.default],
            detail=self.detail,
        )
        self._choice = next((k for k, t in self.buttons.items() if t == got), "cancel")
        return self._choice

    def choice(self) -> str:
        return self._choice

    def choose(self, key: str) -> None:
        """Tests: the answer ``key`` as if clicked."""
        self._choice = key
