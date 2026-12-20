"""The lists of the dialogs: one look for a result list, one row of list buttons.

- :func:`result_view`: a read-only list, tree or table of results (whole rows selected,
  alternating rows, no grid, Ctrl+C copies the rows, remembered column widths). Rename
  Pages and Rename Objects, Find and Duplicate Pictures, Used By ... all look the same.
- :func:`list_buttons`: Add… / Edit… / Remove / Move Up / Move Down beside a list, on
  when a row is chosen.
"""

from __future__ import annotations

from typing import Callable, Dict, Optional

from PySide6 import QtWidgets

from ..style.theme import row_height, sp
from ..tables import enable_row_copy, make_resizable

#: the buttons :func:`list_buttons` makes, in their order: key -> (text, needs a row)
LIST_BUTTONS = (
    ("add", "Add…", False),
    ("edit", "Edit…", True),
    ("remove", "Remove", True),
    ("up", "Move Up", True),
    ("down", "Move Down", True),
)


def result_view(
    view: QtWidgets.QAbstractItemView, key: str, *, copy: bool = True, flat: bool = True, **columns
):
    """Set up ``view`` as a result list: read-only, whole rows, alternating rows, no grid,
    rows as high as the text size and Density want; ``copy``: Ctrl+C and the context menu
    copy the chosen rows; ``flat``: a tree without branch lines (a list of rows). ``key``
    and ``columns`` go to tables.make_resizable (remembered widths). Its column state."""
    view.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
    view.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
    view.setAlternatingRowColors(True)
    if isinstance(view, QtWidgets.QTableView):
        view.verticalHeader().hide()
        view.verticalHeader().setDefaultSectionSize(row_height())
        view.setShowGrid(False)
        view.setWordWrap(False)
    elif isinstance(view, QtWidgets.QTreeView):
        view.setUniformRowHeights(True)
        if flat:
            view.setRootIsDecorated(False)
    state = make_resizable(view, key, **columns)
    if copy:
        enable_row_copy(view)
    return state


def list_buttons(
    view: QtWidgets.QAbstractItemView,
    *,
    add: Optional[Callable] = None,
    edit: Optional[Callable] = None,
    remove: Optional[Callable] = None,
    up: Optional[Callable] = None,
    down: Optional[Callable] = None,
    texts: Optional[Dict[str, str]] = None,
    tips: Optional[Dict[str, str]] = None,
    can: Optional[Callable[[str], bool]] = None,
) -> QtWidgets.QHBoxLayout:
    """The one row of buttons under a list: those given of Add… / Edit… / Remove / Move Up /
    Move Down, left, in that order; each but Add is on only while a row is chosen.
    ``texts`` renames one ('add': 'Add Row…'); ``tips`` gives tool tips; ``can(key)``
    decides instead when each is on (Move Up off on the first row). The row's
    ``buttons`` maps each key to its button; ``sync()`` updates them (after a change the
    selection does not signal)."""
    row = QtWidgets.QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(sp(2))
    given = {"add": add, "edit": edit, "remove": remove, "up": up, "down": down}
    buttons: Dict[str, QtWidgets.QPushButton] = {}
    for k, text, _needs in LIST_BUTTONS:
        fn = given[k]
        if fn is None:
            continue
        b = QtWidgets.QPushButton((texts or {}).get(k, text))
        b.setAutoDefault(False)
        if tips and tips.get(k):
            b.setToolTip(tips[k])
        b.clicked.connect(lambda _=False, f=fn: f())
        row.addWidget(b)
        buttons[k] = b
    row.addStretch(1)

    def sync() -> None:
        try:
            sm = view.selectionModel()
            has = bool(sm is not None and sm.selectedRows()) or bool(
                sm is not None and sm.currentIndex().isValid() and sm.selectedIndexes()
            )
        except RuntimeError:  # swallow-ok: the view went with its dialog
            return
        for k, _t, needs in LIST_BUTTONS:
            if k in buttons and (needs or can is not None):
                buttons[k].setEnabled(bool(can(k)) if can is not None else has)

    def hook() -> None:
        sm = view.selectionModel()
        if sm is not None:
            sm.selectionChanged.connect(lambda *_a: sync())
            sm.currentChanged.connect(lambda *_a: sync())

    hook()
    if view.model() is not None and hasattr(view.model(), "modelReset"):
        view.model().modelReset.connect(lambda: sync())
    sync()
    row.buttons = buttons
    row.sync = sync
    return row
