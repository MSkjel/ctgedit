"""A heading in a menu, over the commands that follow it."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from .style.theme import DARK, density, px, type_qss


def add_heading(menu: QtWidgets.QMenu, title: str) -> list:
    """``title`` at the end of ``menu``, under a line when something stands before it. The
    actions it added. (QMenu.addSection shows a line only: a menu with a stylesheet never
    draws a section's text.)"""
    out = [menu.addSeparator()] if not menu.isEmpty() else []
    label = QtWidgets.QLabel(title, menu)
    label.setObjectName("MenuHeading")
    pad = density("menu_pad")
    label.setContentsMargins(px(14), pad, px(24), pad // 2)
    label.setStyleSheet(
        "QLabel#MenuHeading { color: %s; background: transparent; %s }"
        % (DARK["text_dim"], type_qss("caption_strong"))
    )
    label.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)  # (a click there does nothing)
    heading = QtWidgets.QWidgetAction(menu)
    heading.setDefaultWidget(label)
    heading.setEnabled(False)  # (the arrow keys pass it by)
    menu.addAction(heading)
    return out + [heading]
