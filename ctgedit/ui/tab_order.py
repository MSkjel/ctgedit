"""Tab walks a window in the order it reads. Qt's own order is the one the widgets were made in,
which a page built when it is first shown, or a row made again, breaks."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

_DIRECT = QtCore.Qt.FindDirectChildrenOnly


def _in_layout(lay) -> list:
    out = []
    order = range(lay.count())
    if isinstance(lay, QtWidgets.QGridLayout):
        order = sorted(order, key=lambda i: lay.getItemPosition(i)[:2])
    elif isinstance(lay, QtWidgets.QFormLayout):
        order = sorted(order, key=lambda i: lay.getItemPosition(i)[0])
    for i in order:
        item = lay.itemAt(i)
        if item.widget() is not None:
            out.append(item.widget())
        elif item.layout() is not None:
            out += _in_layout(item.layout())
    return out


def _parts(w) -> list:
    """The shown child widgets of ``w`` as they read; a button box's own buttons come first."""
    out = _in_layout(w.layout()) if w.layout() is not None else []
    placed = set(map(id, out))
    rest = [c for c in w.findChildren(QtWidgets.QWidget, options=_DIRECT) if id(c) not in placed]
    out += sorted(rest, key=lambda c: (c.y(), c.x()))
    extra = set(map(id, getattr(w, "extra", ()) if isinstance(w, QtWidgets.QDialogButtonBox) else ()))
    return sorted((c for c in out if c.isVisible() and not c.isWindow()), key=lambda c: id(c) in extra)


def stops(w) -> list:
    """The widgets inside ``w`` that Tab goes to, in order."""
    out = []
    for c in _parts(w):
        if c.isEnabled() and c.focusPolicy() & QtCore.Qt.TabFocus and c.focusProxy() is None:
            out.append(c)
        out += stops(c)
    return out


def step(window, forward: bool) -> bool:
    """The keyboard to the next (or previous) stop of ``window``: its focusNextPrevChild."""
    order = stops(window)
    if not order:
        return False
    fw = window.focusWidget()
    at = [k for k, w in enumerate(order) if w is fw or (fw is not None and w.isAncestorOf(fw))]
    k = at[-1] if at else (-1 if forward else 0)
    order[(k + (1 if forward else -1)) % len(order)].setFocus(
        QtCore.Qt.TabFocusReason if forward else QtCore.Qt.BacktabFocusReason
    )
    return True
