"""The findings panels: Page Checks (Tools > Check Page) and Workspace Checks (the Situational
Awareness checks) are one :class:`ChecksPanel`, each with its :class:`ChecksKind`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Tuple

from PySide6 import QtCore, QtGui, QtWidgets

from ..style import theme
from . import panel_kit


def _finding_key(f):
    """The same finding again after a refresh (its object or pane, field and message)."""
    pane = getattr(f, "pane", None)
    where = getattr(f, "label", "") or (getattr(pane, "name", "") if pane is not None else "")
    return (f.level, where, f.field, f.message, getattr(f, "record", None))


def level_text(level: str) -> str:
    """A finding's level as the messages name it (notify.LEVEL_NAME)."""
    from ..notify import LEVEL_NAME

    return LEVEL_NAME.get(level, level.capitalize())


@dataclass(frozen=True)
class ChecksKind:
    """What one findings panel lists: its columns, its rows and its summary."""

    #: the columns after the level ('Object', 'Field', 'Problem')
    columns: Tuple[str, ...]
    #: f -> the texts of ``columns``
    cells: Callable
    #: (report, findings shown) -> the status line
    summary: Callable
    #: the remembered column widths (tables.make_resizable)
    table_key: str
    help_topic: str
    #: the empty note before a check ran
    empty_text: str
    #: Check Again's tool tip
    again_tip: str
    #: the filter lists the levels only (the findings have no kinds of the catalogue)
    levels_only: bool = False
    #: the header has Check Page Display
    display_check: bool = False
    #: the header has Check when saving (sa_checks.CHECK_ON_SAVE)
    check_on_save: bool = False


def _page_summary(report, new) -> str:
    from ...features.page_checks import count_summary

    found = count_summary(lambda lv: sum(1 for f in new if f.level == lv))
    text = "%s: %s." % (report.page, found if found else "no problems found")
    hidden = len(report.findings) - len(new)
    if hidden:
        text += " %d hidden by the filter." % hidden
    if report.expressions:
        if report.compiled < report.expressions and not report.engine_note:
            text += " Compiling %d of %d expressions…" % (report.compiled, report.expressions)
        elif report.engine_note:
            text += " " + report.engine_note
        else:
            text += " %d expression%s compiled." % (
                report.expressions,
                "" if report.expressions == 1 else "s",
            )
    return text


#: Tools > Check Page
PAGE_CHECKS = ChecksKind(
    columns=("Object", "Field", "Problem"),
    cells=lambda f: [f.label or "(page)", f.field or "", f.message],
    summary=_page_summary,
    table_key="PageChecksPanel/problems",
    help_topic="troubleshooting#check-page",
    empty_text="Use Tools > Check Page to check the open page.",
    again_tip="Run the checks on the open page now",
    display_check=True,
)


class ChecksPanel(QtWidgets.QWidget):
    """A findings list: the filter and Check Again, the summary, the findings with their
    level, the selected one's whole message, Show on Page and Properties."""

    #: Show on Page (a double-click or Enter on a finding about an object or a pane)
    findingActivated = QtCore.Signal(object)
    #: Properties: where the finding's field is set (a page finding's double-click too)
    propertiesRequested = QtCore.Signal(object)
    #: Check Again
    recheckRequested = QtCore.Signal()
    #: Check Page Display
    displayCheckRequested = QtCore.Signal()

    def __init__(self, kind: ChecksKind, parent=None):
        super().__init__(parent)
        self.kind = kind
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(theme.sp(1), theme.sp(1), theme.sp(1), theme.sp(1))
        lay.setSpacing(theme.sp(1))
        from .check_filter import CheckFilterButton, signals as _filter_signals

        self.filter = CheckFilterButton(self, levels_only=kind.levels_only)
        # ('Check' until a report shows: 'Again' for a first run is wrong)
        self.again = panel_kit.panel_button(
            "Check", self.recheckRequested.emit, icon_name="sync", tip=kind.again_tip, parent=self
        )
        heads = [self.filter, self.again]
        self.display = None
        if kind.display_check:
            self.display = panel_kit.panel_button(
                "Check Page Display",
                self.displayCheckRequested.emit,
                icon_name="check_display",
                tip=("Compare this window's drawing with a fresh read of the page"),
                parent=self,
            )
            heads.append(self.display)
        self.on_save = None
        if kind.check_on_save:
            from .sa_checks import CHECK_ON_SAVE, check_on_save
            from ..prefs.settings import app_settings

            self.on_save = QtWidgets.QCheckBox("Check when saving", self)
            self.on_save.setToolTip("Check the workspace when a page with panes is saved")
            self.on_save.setChecked(check_on_save())
            self.on_save.toggled.connect(lambda on: app_settings().setValue(CHECK_ON_SAVE, bool(on)))
            heads.append(self.on_save)
        lay.addLayout(panel_kit.header_row(*heads, stretch_first=False))
        self.summary = panel_kit.status_line(self)
        lay.addWidget(self.summary)
        self.tree = QtWidgets.QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(False)
        self.tree.setWordWrap(True)
        self.tree.setColumnCount(1 + len(kind.columns))
        self.tree.setHeaderLabels(["Level", *kind.columns])
        from ..tables import enable_row_copy, make_resizable

        make_resizable(self.tree, kind.table_key)
        # the commands of the row, then Copy (right-click)
        self.show_act = self._row_action(
            "Show on Page", "Select the object and bring it into view", self._show
        )
        self.props_act = self._row_action(
            "Properties…", "Open the properties where the field is set", self._properties
        )
        sep = QtGui.QAction(self.tree)
        sep.setSeparator(True)
        self.tree.addAction(sep)
        enable_row_copy(self.tree)
        self.tree.itemActivated.connect(self._activated)
        self.tree.currentItemChanged.connect(self._show_detail)
        lay.addWidget(self.tree, 1)
        # (no warning sign: an empty list is no problem, and a page not checked has none yet)
        self.empty = theme.empty_overlay(self.tree, kind.empty_text)
        bottom = QtWidgets.QHBoxLayout()
        bottom.setSpacing(theme.sp(1))
        self.detail = QtWidgets.QLabel()
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        bottom.addWidget(self.detail, 1)
        self.show_btn = panel_kit.panel_button(action=self.show_act, parent=self)
        self.props_btn = panel_kit.panel_button(action=self.props_act, parent=self)
        bottom.addWidget(self.show_btn, 0, QtCore.Qt.AlignTop)
        bottom.addWidget(self.props_btn, 0, QtCore.Qt.AlignTop)
        lay.addLayout(bottom)
        self.report = None
        self.clear(kind.empty_text)
        # (the filter changed here or in another window: the report shown again through it)
        _filter_signals.changed.connect(self._refilter)
        try:
            from ..help import set_help

            set_help(self, kind.help_topic)
        except Exception:  # noqa: BLE001  # swallow-ok: the help link is an aid
            pass

    def _row_action(self, text: str, tip: str, slot):
        a = QtGui.QAction(text, self.tree)
        a.setToolTip(tip)
        a.triggered.connect(lambda _c=False: slot())
        self.tree.addAction(a)
        return a

    def clear(self, text: str = "") -> None:
        """No report: the list is empty and says ``text`` (why, or what to do)."""
        self.report = None
        self.tree.clear()
        self.detail.setText("")
        self.summary.setText("")
        self.summary.hide()
        self.again.setText("Check")
        self.empty.set_text(text or self.kind.empty_text)
        self.empty.refresh()
        self._update_buttons()

    def show_report(self, report) -> None:
        """Show ``report`` (a page_checks or sa_workspace Report); called again as the engine
        adds rows. The finding being read stays selected (and the list where it was
        scrolled)."""
        cur = self._current()
        keep = _finding_key(cur) if cur is not None else None
        scroll = self.tree.verticalScrollBar().value()
        self.report = report
        from ...features import check_kinds as CK
        from .check_filter import checks_off

        new = CK.keep(report.findings, checks_off())
        self.summary.setText(self.kind.summary(report, new))
        self.summary.show()
        self.again.setText("Check Again")
        self.empty.set_text(
            "No problems found." if not report.findings else "The filter hides every finding."
        )
        # the rows the list has are kept as far as they are the report's first ones; the
        # rest goes and the new ones are added
        tree = self.tree
        have = tree.topLevelItemCount()
        same = 0
        while same < have and same < len(new) and _finding_key(self.finding(same)) == _finding_key(new[same]):
            tree.topLevelItem(same).setData(0, QtCore.Qt.UserRole, new[same])
            same += 1
        tree.setUpdatesEnabled(False)
        try:
            for k in range(have - 1, same - 1, -1):
                tree.takeTopLevelItem(k)
            from ..notify import level_icon

            rows = []
            for f in new[same:]:
                cells = self.kind.cells(f)
                it = QtWidgets.QTreeWidgetItem([level_text(f.level), *cells])
                it.setIcon(0, level_icon(f.level if f.level in ("error", "warning") else "info"))
                it.setToolTip(len(cells), f.message)
                it.setData(0, QtCore.Qt.UserRole, f)
                rows.append(it)
            if rows:
                tree.addTopLevelItems(rows)
        finally:
            tree.setUpdatesEnabled(True)
        self.empty.refresh()
        n = tree.topLevelItemCount()
        now = self._current()
        if now is not None and keep is not None and _finding_key(now) == keep:
            self._update_buttons()  # (the row read is still there: it and its details stay)
            return
        self.detail.setText("")
        pick = None
        if keep is not None:
            pick = next(
                (tree.topLevelItem(i) for i in range(n) if _finding_key(self.finding(i)) == keep),
                None,
            )
        if pick is None and n:
            pick = tree.topLevelItem(0)
        if pick is not None:
            tree.setCurrentItem(pick)
        if keep is not None:
            tree.verticalScrollBar().setValue(scroll)
        self._update_buttons()

    def _refilter(self, _off=None) -> None:
        try:
            if self.report is not None:
                self.show_report(self.report)
        except RuntimeError:  # swallow-ok: the panel is being destroyed
            pass

    def finding(self, row: int):
        it = self.tree.topLevelItem(row)
        return it.data(0, QtCore.Qt.UserRole) if it is not None else None

    def _current(self):
        it = self.tree.currentItem()
        return it.data(0, QtCore.Qt.UserRole) if it is not None else None

    def _update_buttons(self) -> None:
        f = self._current()
        self.show_act.setEnabled(f is not None and f.index is not None)
        self.props_act.setEnabled(f is not None)

    def _show_detail(self, item, _prev=None) -> None:
        f = item.data(0, QtCore.Qt.UserRole) if item is not None else None
        self.detail.setText(f.message if f is not None else "")
        self._update_buttons()

    def _show(self) -> None:
        f = self._current()
        if f is not None and f.index is not None:
            self.findingActivated.emit(f)

    def _properties(self) -> None:
        f = self._current()
        if f is not None:
            self.propertiesRequested.emit(f)

    def _activated(self, item, _col: int = 0) -> None:
        """A double-click or Enter: Show on Page; a finding about the page: Properties."""
        f = item.data(0, QtCore.Qt.UserRole) if item is not None else None
        if f is None:
            return
        if f.index is not None:
            self.findingActivated.emit(f)
        else:
            self.propertiesRequested.emit(f)

    def activate_row(self, row: int) -> None:
        """What a double-click on row ``row`` does (tests / keyboard)."""
        it = self.tree.topLevelItem(row)
        if it is not None:
            self._activated(it)
