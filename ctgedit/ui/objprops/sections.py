"""The look of a property page: its sections are headings, not frames, and its labels share
one column (docs/UI_GUIDE.md, 'Sections'), as Page Properties has them.

The page modules build their sections as QGroupBoxes (a title, a layout, a check box some
pages use); :func:`flatten_page` draws them as headings without a frame and lines the
labels of every form on the page up in one column."""

from __future__ import annotations

from PySide6 import QtWidgets

from ..style.theme import color, sp, type_qss


def section_qss() -> str:
    """A QGroupBox drawn as a section heading: no frame, the title in the head colour, more
    room above it than below."""
    return (
        "QGroupBox { border: none; margin-top: 1.9em; padding-top: 0px; } "
        "QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; "
        "left: 0px; padding: %(above)dpx 0px 0px 0px; color: %(head)s; %(font)s }"
        % {"above": sp(2) + 2, "head": color("head").name(), "font": type_qss("body_strong")}
    )


def flatten_page(page: QtWidgets.QWidget) -> None:
    """``page``'s sections as headings (their rows flush with them) and one label column for
    all of its forms."""
    if page is None:
        return
    qss = section_qss()
    for box in page.findChildren(QtWidgets.QGroupBox):
        box.setFlat(True)
        box.setStyleSheet(qss)
        lay = box.layout()
        if lay is not None:
            lay.setContentsMargins(0, 2, 0, sp(1))
    align_labels(page)


def align_labels(page: QtWidgets.QWidget) -> None:
    """The labels of every form on ``page`` as wide as the widest: their fields start at one
    x (each QFormLayout would size its own label column)."""
    labels = []
    for form in page.findChildren(QtWidgets.QFormLayout):
        for r in range(form.rowCount()):
            item = form.itemAt(r, QtWidgets.QFormLayout.LabelRole)
            w = item.widget() if item is not None else None
            if isinstance(w, QtWidgets.QLabel) and w.text():
                labels.append(w)
    if len(labels) < 2:
        return
    width = max(w.sizeHint().width() for w in labels)
    for w in labels:
        w.setMinimumWidth(width)
