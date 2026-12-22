"""The status bar's '3 pages out of date [update]': the library elements saved in this session
whose pages and genies were not updated, until they are. Shared by every window; a save or a
run reads the users again (open_tabs.refresh_stale_used_by)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from PySide6 import QtCore, QtWidgets

from ...infra import caches as _caches
from ...infra.paths import path_key
from .status_items import ModeChip, fields


@dataclass
class Left:
    """One saved library element with users out of date."""

    lib: str
    element: str
    pages: Dict[str, str] = field(default_factory=dict)  # path key -> the page's label
    elements: Dict[tuple, str] = field(default_factory=dict)  # Ref.key -> 'lib.element'
    #: its users are read again at the next look
    stale: bool = False

    @property
    def label(self) -> str:
        return "%s.%s" % (os.path.splitext(os.path.basename(self.lib))[0], self.element)


#: (library file key, element) -> Left
_LEFT: Dict[Tuple[str, str], Left] = {}


def left() -> List[Left]:
    """The elements with users known to be out of date, in the order they were saved."""
    return [e for e in _LEFT.values() if e.pages or e.elements]


def note(lib: str, element: str, usage) -> None:
    """Take what ``usage`` (genieusage.Usage) says about the users of the element."""
    from ...io.genieusage import update_plan

    plan = update_plan(usage)
    e = Left(
        lib,
        element,
        {path_key(u.ref.path): u.ref.label for u in plan.pages},
        {u.ref.key: u.ref.label for u in plan.elements},
    )
    key = (path_key(lib), element.lower())
    if e.pages or e.elements:
        _LEFT[key] = e
    else:
        _LEFT.pop(key, None)
    refresh_windows()


def watch(lib: str, element: str) -> None:
    """The element's users were left without being read: they are at the next look."""
    _LEFT.setdefault((path_key(lib), element.lower()), Left(lib, element)).stale = True


def set_stale() -> bool:
    """A save or a run may have updated them. True when there is something to read again."""
    for e in _LEFT.values():
        e.stale = True
    return bool(_LEFT)


def read_stale(window) -> None:
    """Read the users of the stale elements again."""
    for e in [e for e in _LEFT.values() if e.stale]:
        e.stale = False
        usage = window._element_users(e.lib, e.element, title="Pages Out of Date")
        if usage is not None:
            note(e.lib, e.element, usage)
    refresh_windows()


def clear() -> None:
    _LEFT.clear()
    refresh_windows()


def refresh_windows() -> None:
    from ..main_window_base import editor_windows

    for w in editor_windows():
        f = fields(w).get("outdated")
        if f is not None:
            f.inner.refresh(w)


class OutdatedChip(ModeChip):
    """'3 pages out of date  [update]'; a click updates them (several elements: a menu)."""

    def __init__(self, window):
        super().__init__(window, "outdated")
        self.clicked.connect(self._update)

    def state(self, window) -> tuple:
        from ..names import name_list, plural

        got = left()
        pages: Dict[str, str] = {}
        elements: Dict[tuple, str] = {}
        for e in got:
            pages.update(e.pages)
            elements.update(e.elements)
        if not pages and not elements:
            return "", ""
        n, words = (len(pages), "page") if pages else (len(elements), "library element")
        lines = ["They show an old version of %s:" % name_list([e.label for e in got], 5)]
        lines += [name_list(list(names.values()), 10) for names in (elements, pages) if names]
        lines.append("Click to update them")
        return "%s out of date  [update]" % plural(n, words), "\n".join(lines)

    def menu(self) -> QtWidgets.QMenu:
        """The elements to update the users of, when there are several."""
        from ..names import plural

        m = QtWidgets.QMenu(self)
        for e in left():
            n, words = (len(e.pages), "page") if e.pages else (len(e.elements), "library element")
            m.addAction("Update Users of %s (%s)" % (e.label, plural(n, words)), lambda e=e: self._run(e))
        return m

    def _update(self) -> None:
        got = left()
        if len(got) == 1:
            self._run(got[0])
        elif got:
            m = self.menu()
            m.aboutToHide.connect(m.deleteLater)
            at = self.mapToGlobal(QtCore.QPoint(0, 0))
            m.popup(QtCore.QPoint(at.x(), at.y() - m.sizeHint().height()))

    def _run(self, e: Left) -> None:
        w = self._win
        usage = w._element_users(e.lib, e.element, title="Update Users")
        if usage is not None:
            note(e.lib, e.element, usage)
            w._update_element_users(usage)


_caches.register("outdated_chip.left", _LEFT, clear=clear, on=("tests",))
