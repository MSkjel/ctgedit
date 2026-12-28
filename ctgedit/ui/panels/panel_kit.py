"""The pieces every dock panel shares (docs/UI_GUIDE.md, 'Panels'):

- :func:`panel_button`: a panel's command (Check Again, Undo, Show on Page): a flat tool
  button, icon beside the text when it has one; a window action keeps its own text and icon.
- :func:`link_button`: a small command inside a text line ('Select 12').
- :func:`status_line`: what the list shows ('3 of 40 tags'), dim caption text under the
  panel's search or header; :func:`count_text` words it.
- :class:`FilterButton`: the one filter control: 'Filter' with a menu of check entries by
  section and Clear Filters (Objects, Findings, Preview States).

The empty note of a list is theme.empty_overlay; the search is theme.SearchField."""

from __future__ import annotations

from typing import Callable, List, Optional, Sequence, Tuple

from PySide6 import QtCore, QtGui, QtWidgets

from ..names import plural, plural_word
from ..style import theme

#: the reset entry of every filter menu
CLEAR_FILTERS = "Clear Filters"
#: a filter menu's tick boxes, from the menu's edge to the names (at 100 %)
TICK_WIDTH = 26


def panel_button(
    text: str = "",
    slot: Optional[Callable] = None,
    *,
    icon_name: str = "",
    tip: str = "",
    action: Optional[QtGui.QAction] = None,
    parent: Optional[QtWidgets.QWidget] = None,
) -> QtWidgets.QToolButton:
    """A panel's command button: flat (the application's tool button look), the icon beside
    the text. ``action`` = a window action (its text, icon, tip and enabled state)."""
    b = QtWidgets.QToolButton(parent)
    b.setAutoRaise(True)
    if action is not None:
        b.setDefaultAction(action)
        has_icon = not action.icon().isNull()
    else:
        b.setText(text)
        if icon_name:
            b.setIcon(theme.icon(icon_name))
        if tip:
            b.setToolTip(tip)
        if slot is not None:
            b.clicked.connect(lambda _c=False: slot())
        has_icon = bool(icon_name)
    b.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon if has_icon else QtCore.Qt.ToolButtonTextOnly)
    return b


def link_qss() -> str:
    """The link button's look (QToolButton#panelLink), in the design colours."""
    acc = theme.DARK["accent"]
    return (
        "QToolButton#panelLink { border: 1px solid transparent; background: transparent; "
        "color: %(a)s; padding: 0px 2px; }"
        "QToolButton#panelLink:hover { text-decoration: underline; }"
        "QToolButton#panelLink:disabled { color: %(d)s; }"
        'QToolButton#panelLink[kbdFocus="true"] { border-color: %(a)s; }'
        % {"a": acc, "d": theme.DARK["disabled"]}
    )


def link_button(
    text: str = "",
    slot: Optional[Callable] = None,
    *,
    tip: str = "",
    parent: Optional[QtWidgets.QWidget] = None,
) -> QtWidgets.QToolButton:
    """A command written as a link in a line of text (the accent colour, underlined on
    hover)."""
    b = QtWidgets.QToolButton(parent)
    b.setObjectName("panelLink")
    b.setText(text)
    b.setCursor(QtCore.Qt.PointingHandCursor)
    b.setStyleSheet(link_qss())
    if tip:
        b.setToolTip(tip)
    if slot is not None:
        b.clicked.connect(lambda _c=False: slot())
    return b


def status_line(parent: Optional[QtWidgets.QWidget] = None) -> QtWidgets.QLabel:
    """The line that says what a panel's list shows: dim caption text, word-wrapped."""
    lab = theme.note_label("", "text_dim", parent)
    lab.setObjectName("panelStatus")
    lab.setFont(theme.font("caption"))
    return lab


def count_text(shown: int, total: int, thing: str) -> str:
    """'40 tags', '3 of 40 tags' (some are filtered out), 'No tags'."""
    if total <= 0:
        return "No %s" % plural_word(2, thing)
    if shown >= total:
        return plural(total, thing)
    return "%d of %s" % (shown, plural(total, thing))


def header_row(*widgets, stretch_first: bool = True) -> QtWidgets.QHBoxLayout:
    """A panel's header row: the first widget takes the room, the rest sit right."""
    row = QtWidgets.QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(theme.sp(1))
    for k, w in enumerate(widgets):
        if w is None:
            continue
        if isinstance(w, QtWidgets.QLayout):
            row.addLayout(w)
        else:
            row.addWidget(w, 1 if (k == 0 and stretch_first) else 0)
    if not stretch_first:
        row.addStretch(1)
    return row


#: one entry of a filter menu: (key, text, checked, enabled, tip)
Entry = Tuple[str, str, bool, bool, str]


class FilterMenu(QtWidgets.QMenu):
    """A filter's menu: a click on an entry's tick box (or Space) switches it and the menu stays
    open; one on its name (or Enter) picks that entry alone."""

    #: the name of this entry was clicked
    picked = QtCore.Signal(QtGui.QAction)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pressed: Optional[QtGui.QAction] = None

    def _entry(self, a: Optional[QtGui.QAction]) -> bool:
        return a is not None and a.isCheckable() and a.isEnabled()

    def tick_rect(self, a: QtGui.QAction) -> QtCore.QRect:
        """Where a click switches entry ``a``: its tick box, from the menu's edge to its name."""
        r = self.actionGeometry(a)
        return QtCore.QRect(r.left(), r.top(), theme.px(TICK_WIDTH), r.height())

    def initStyleOption(self, option, action):  # noqa: N802
        super().initStyleOption(option, action)
        option.checked = False  # (paintEvent draws the boxes)

    def paintEvent(self, e):  # noqa: N802
        super().paintEvent(e)
        S = QtWidgets.QStyle
        painter, at = QtGui.QPainter(self), self.mapFromGlobal(QtGui.QCursor.pos())
        side = self.style().pixelMetric(S.PM_IndicatorWidth)
        for a in self.actions():
            if not a.isCheckable():
                continue
            area, opt = self.tick_rect(a), QtWidgets.QStyleOptionButton()
            opt.rect = QtCore.QRect(area.right() + 1 - side - theme.px(4), 0, side, side)
            opt.rect.moveTop(area.center().y() - side // 2)
            opt.state = S.State_On if a.isChecked() else S.State_Off
            if a.isEnabled():
                opt.state |= S.State_Enabled
            if area.contains(at):
                opt.state |= S.State_MouseOver
            self.style().drawPrimitive(S.PE_IndicatorCheckBox, opt, painter, self)
        painter.end()

    def mouseMoveEvent(self, e):  # noqa: N802
        super().mouseMoveEvent(e)
        self.update()

    def mousePressEvent(self, e):  # noqa: N802
        self._pressed = self.actionAt(e.position().toPoint())
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):  # noqa: N802
        at = e.position().toPoint()
        a, pressed, self._pressed = self.actionAt(at), self._pressed, None
        if not self._entry(a) or a is not pressed or e.button() != QtCore.Qt.LeftButton:
            super().mouseReleaseEvent(e)
        elif self.tick_rect(a).contains(at):
            a.toggle()
        else:
            self._pick(a)

    def keyPressEvent(self, e):  # noqa: N802
        a = self.activeAction()
        if self._entry(a) and e.key() == QtCore.Qt.Key_Space:
            a.toggle()
        elif self._entry(a) and e.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            self._pick(a)
        else:
            super().keyPressEvent(e)

    def _pick(self, a: QtGui.QAction) -> None:
        self.close()
        self.picked.emit(a)


class FilterButton(QtWidgets.QToolButton):
    """The one filter control of the panels: the filter icon and 'Filter', or 'Filter (2)'
    while two entries filter; its menu (:class:`FilterMenu`) lists check entries by section,
    then Clear Filters. A panel subclasses it: :meth:`sections`, :meth:`set_entry`,
    :meth:`clear_all` and :meth:`active` say what it filters; :meth:`sync` after the filter
    changed elsewhere."""

    #: the user changed the filter (an entry or Clear Filters)
    changed = QtCore.Signal()

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None, tip: str = ""):
        super().__init__(parent)
        self.setObjectName("panelFilter")
        self.setAutoRaise(True)
        self.setIcon(theme.icon("filter"))
        self.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        self.setProperty("ctgMenu", True)
        self._tip = tip or "Choose what the list shows"
        self.menu_ = FilterMenu(self)
        self.menu_.setToolTipsVisible(True)
        self.menu_.picked.connect(lambda a: self._only(a.data()))
        #: the menu's entries follow the filter (not the user's clicks)
        self._following = False
        self.menu_.aboutToShow.connect(self._fill)
        self.setMenu(self.menu_)
        self.setAccessibleName("Filter")

    # -- what a panel says ------------------------------------------------------------------
    def sections(self) -> List[Tuple[str, Sequence[Entry]]]:
        """[(section title, entries)] of the menu."""
        return []

    def set_entry(self, key: str, on: bool) -> None:
        """An entry was ticked (``on``) or cleared."""

    def set_only(self, key: str) -> None:
        """An entry's name was clicked: only it filters; again: nothing does."""
        alone = [k for _t, entries in self.sections() for k, _x, on, _e, _tip in entries if on] == [key]
        self.clear_all()
        if not alone:
            self.set_entry(key, True)

    def clear_all(self) -> None:
        """Clear Filters: the list shows everything."""

    def active(self) -> int:
        """How many entries filter now (0 = the list shows everything)."""
        return 0

    def describe(self) -> str:
        """What the filter does now, for the tool tip ('' = nothing)."""
        return ""

    # -- the button -------------------------------------------------------------------------
    def sync(self) -> None:
        """The text and tip after the filter changed."""
        try:
            n = self.active()
            self.setText("Filter (%d)" % n if n else "Filter")
            what = self.describe()
            self.setToolTip("%s. %s" % (what, self._tip) if what else self._tip)
        except RuntimeError:  # swallow-ok: the button is being destroyed
            pass

    def _fill(self) -> None:
        from ..menu_heading import add_heading

        m = self.menu_
        m.clear()
        for title, entries in self.sections():
            if title:
                add_heading(m, title)
            for key, text, checked, enabled, tip in entries:
                a = m.addAction(text)
                a.setData(key)
                a.setCheckable(True)
                a.setChecked(bool(checked))
                a.setEnabled(bool(enabled))
                if tip:
                    a.setToolTip(tip)
                a.toggled.connect(lambda on, k=key: self._entry(k, on))
        m.addSeparator()
        a = m.addAction(CLEAR_FILTERS)
        a.setObjectName("clearFilters")
        a.setEnabled(bool(self.active()))
        a.triggered.connect(self._clear)

    def _entry(self, key: str, on: bool) -> None:
        if self._following:
            return
        self.set_entry(key, on)
        self._follow()
        self.sync()
        self.changed.emit()

    def _follow(self) -> None:
        """The entries of the menu that is open, after one of them changed the filter."""
        now = {e[0]: e for _title, entries in self.sections() for e in entries}
        self._following = True
        try:
            for a in self.menu_.actions():
                if a.data() in now:
                    _key, text, checked, enabled, _tip = now[a.data()]
                    a.setText(text)
                    a.setChecked(bool(checked))
                    a.setEnabled(bool(enabled))
                elif a.objectName() == "clearFilters":
                    a.setEnabled(bool(self.active()))
        finally:
            self._following = False

    def _only(self, key: str) -> None:
        self.set_only(key)
        self.sync()
        self.changed.emit()

    def _clear(self) -> None:
        self.clear_all()
        self.sync()
        self.changed.emit()

    def menu_actions(self) -> List[QtGui.QAction]:
        """The menu's entries as it would open now (tests, keyboard)."""
        self._fill()
        return [a for a in self.menu_.actions() if not a.isSeparator() and a.text()]
