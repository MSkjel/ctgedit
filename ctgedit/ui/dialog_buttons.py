"""The button row of a dialog: the one place a QDialogButtonBox is made.

The rule (docs/UI_GUIDE.md): the dialog's own actions (Copy Details, Open Folder, Reset)
sit on the left; OK / Cancel / Apply / Close and Help together on the right. Enter is a
default button, and the safe one when the action discards or overwrites.

- :func:`dialog_buttons`: OK (named for its action) and Cancel, with Apply.
- :func:`close_buttons`: Close only (a window that shows, or applies as you go).
- ``extra``: the dialog's own buttons, placed left (``ResetRole``).
- OK is filled with the accent (:func:`..style.theme.set_primary`) whatever Enter picks;
  Cancel and Close never are.
- ``help``: a Help button (``HelpRole``) that runs the given slot.
- :func:`page_buttons`: the buttons a simulated page's own form names.
"""

from __future__ import annotations

from typing import Callable, Iterable, List, Optional

from PySide6 import QtWidgets

from .style.theme import set_primary

B = QtWidgets.QDialogButtonBox


def _add_extra(box: QtWidgets.QDialogButtonBox, extra: Iterable) -> List[QtWidgets.QAbstractButton]:
    """The dialog's own buttons on the left: each a button or (text, slot[, tip])."""
    out = []
    for e in extra or ():
        if isinstance(e, QtWidgets.QAbstractButton):
            box.addButton(e, B.ResetRole)
            b = e
        else:
            text, slot = e[0], e[1]
            b = box.addButton(text, B.ResetRole)
            b.setAutoDefault(False)
            if len(e) > 2 and e[2]:
                b.setToolTip(e[2])
            if slot is not None:
                b.clicked.connect(lambda _=False, f=slot: f())
        out.append(b)
    return out


def _add_help(box: QtWidgets.QDialogButtonBox, help: Optional[Callable]) -> None:  # noqa: A002
    if help is not None:
        b = box.addButton(B.Help)
        b.setAutoDefault(False)
        b.clicked.connect(lambda _=False: help())


def dialog_buttons(
    dlg: QtWidgets.QDialog,
    *,
    ok: str = "",
    accept: Optional[Callable] = None,
    reject: Optional[Callable] = None,
    apply: Optional[Callable] = None,
    safe_default: bool = False,
    extra: Iterable = (),
    help: Optional[Callable] = None,  # noqa: A002
) -> QtWidgets.QDialogButtonBox:
    """OK and Cancel, with Apply when ``apply`` is given: OK named after its action (``ok``,
    'Paste', 'Resize') when that is clearer; ``accept`` / ``reject`` / ``apply`` run on the
    buttons (by default the dialog's accept() and reject()). ``safe_default``: Enter is
    Cancel (the action discards, deletes or overwrites); ``extra``: the dialog's own
    buttons, left (a button or (text, slot[, tip])); ``help``: a Help button. Add the box to
    the dialog's layout; ``box.extra`` lists the extra buttons."""
    box = B(B.Ok | B.Cancel | (B.Apply if apply is not None else B.NoButton), dlg)
    if ok:
        box.button(B.Ok).setText(ok)
    box.accepted.connect(accept or dlg.accept)
    box.rejected.connect(reject or dlg.reject)
    if apply is not None:
        box.button(B.Apply).clicked.connect(apply)
    box.extra = _add_extra(box, extra)
    _add_help(box, help)
    okb, cancel = set_primary(box.button(B.Ok)), box.button(B.Cancel)
    if safe_default:
        okb.setAutoDefault(False)
        okb.setDefault(False)
        cancel.setDefault(True)
    else:
        okb.setDefault(True)
    return box


def close_buttons(
    dlg: QtWidgets.QDialog,
    *,
    close: Optional[Callable] = None,
    extra: Iterable = (),
    help: Optional[Callable] = None,  # noqa: A002
) -> QtWidgets.QDialogButtonBox:
    """Close only: a dialog that shows something, or applies each change as it is made
    (never OK / Cancel there). ``close`` runs on Close and Esc (default: the dialog's
    reject()); ``extra`` and ``help`` as :func:`dialog_buttons`. ``box.extra`` lists the
    extra buttons."""
    box = B(B.Close, dlg)
    box.rejected.connect(close or dlg.reject)
    box.extra = _add_extra(box, extra)
    _add_help(box, help)
    box.button(B.Close).setDefault(True)
    return box


def page_buttons(dlg: QtWidgets.QDialog) -> QtWidgets.QDialogButtonBox:
    """An empty button row for a form a simulated page's Cicode shows (FormNew, FormButton):
    the runtime's form, so its buttons are the ones the page names; the caller adds them."""
    return B(dlg)
