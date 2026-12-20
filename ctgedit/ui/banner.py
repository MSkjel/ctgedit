"""The one banner: a line above a page, a form or a list that the user should read first."""

from __future__ import annotations

from typing import Iterable, List, Optional

from PySide6 import QtCore, QtWidgets

from .style import theme

#: the banner levels and the icon each shows (notify's level marks; read-only: the lock)
LEVELS = ("info", "warning", "error", "readonly")


class Banner(QtWidgets.QFrame):
    """A framed note in the colours of its ``level`` (info, warning, error, readonly: the
    theme's :data:`~ctgedit.ui.style.theme.BANNER_LEVELS`), with the level's icon, a word
    wrapped text and optional buttons on its right (``actions``: (label, slot[, tip])).
    ``closable``: a close button that hides it. Hidden by :meth:`hide`, shown again by
    :meth:`show_message`. Follows the theme.

    Use it for: a read-only page or object, a state the work depends on ('Paused by the
    debugger', 'The simulator is not installed'), a preview's warning. Not for the result of
    a command (ui/notify.say) or a question (ui/messages)."""

    #: the frame's objectName (the stylesheet's selector)
    NAME = "Banner"

    def __init__(
        self,
        text: str = "",
        level: str = "info",
        actions: Iterable = (),
        closable: bool = False,
        parent: Optional[QtWidgets.QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName(self.NAME)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self._level = level if level in LEVELS else "info"
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(theme.sp(2), theme.sp(1), theme.sp(1), theme.sp(1))
        lay.setSpacing(theme.sp(2))
        self.icon_label = QtWidgets.QLabel(self)
        lay.addWidget(self.icon_label, 0, QtCore.Qt.AlignTop)
        self.label = QtWidgets.QLabel(text, self)
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse | QtCore.Qt.LinksAccessibleByMouse)
        lay.addWidget(self.label, 1)
        self._btn_lay = QtWidgets.QHBoxLayout()
        self._btn_lay.setSpacing(theme.sp(1))
        lay.addLayout(self._btn_lay)
        self.buttons: List[QtWidgets.QPushButton] = []
        self.close_button = None
        if closable:
            b = QtWidgets.QToolButton(self)
            b.setAutoRaise(True)
            b.setIcon(theme.icon("close"))
            b.setToolTip("Hide this note")
            b.setAccessibleName("Hide this note")
            b.clicked.connect(self.hide)
            lay.addWidget(b, 0, QtCore.Qt.AlignTop)
            self.close_button = b
        self.set_actions(actions)
        self._apply()

    # -- content -------------------------------------------------------------------------
    def level(self) -> str:
        return self._level

    def text(self) -> str:
        return self.label.text()

    def set_text(self, text: str) -> None:
        self.label.setText(text)
        self.setAccessibleName(text)

    def set_level(self, level: str) -> None:
        """Another level (its colours and icon)."""
        level = level if level in LEVELS else "info"
        if level != self._level:
            self._level = level
            self._apply()

    def set_actions(self, actions: Iterable) -> None:
        """The buttons at the right end: (label, slot[, tip]) each; () = none."""
        for b in self.buttons:
            b.hide()
            b.deleteLater()
        self.buttons = []
        for a in actions or ():
            b = QtWidgets.QPushButton(a[0], self)
            b.setAutoDefault(False)
            if len(a) > 2 and a[2]:
                b.setToolTip(a[2])
            if a[1] is not None:
                b.clicked.connect(lambda _=False, f=a[1]: f())
            self._btn_lay.addWidget(b, 0, QtCore.Qt.AlignVCenter)
            self.buttons.append(b)

    def show_message(
        self, text: str, level: Optional[str] = None, actions: Optional[Iterable] = None
    ) -> None:
        """Say ``text`` (at ``level``, with ``actions`` when given) and show the banner."""
        self.set_text(text)
        if level is not None:
            self.set_level(level)
        if actions is not None:
            self.set_actions(actions)
        self.show()

    # -- look ----------------------------------------------------------------------------
    def _apply(self) -> None:
        self.setStyleSheet(theme.banner_qss(self.NAME, self._level))
        self.setProperty("bannerLevel", self._level)
        self._theme_changed()

    def _theme_changed(self) -> None:
        n = theme.px(16)
        if self._level == "readonly":
            ic = theme.icon("lock")
        else:
            from .notify import level_icon

            ic = level_icon(self._level, n)
        self.icon_label.setPixmap(ic.pixmap(n, n))
        self.icon_label.setFixedSize(n, max(n, self.label.fontMetrics().height()))


def banner(text: str = "", level: str = "info", actions: Iterable = (), closable: bool = False, parent=None):
    """A :class:`Banner` (see there)."""
    return Banner(text, level, actions, closable, parent)
