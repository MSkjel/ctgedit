"""The Findings panel: what Check Page, Check Workspace, Check Project and Compile found, in one
table with one set of keys. Each is a :class:`Source`; the panel shows one at a time and keeps
the others' last results until their next run."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from PySide6 import QtCore, QtGui, QtWidgets

from ..style import theme
from . import panel_kit

#: the order of the levels in a list
LEVEL_RANK = {"error": 0, "warning": 1, "info": 2}


@dataclass
class Row:
    """One finding as the table shows it."""

    level: str
    message: str
    page: str = ""
    object: str = ""
    field: str = ""
    code: str = ""
    #: the source's own finding
    data: object = None
    #: the page cell's tool tip (its file)
    tip: str = ""
    #: where to set it ('Properties > Input > Up command')
    place: str = ""
    #: Go To can show it
    go: bool = True
    #: it has properties to open
    props: bool = True
    #: why it may no longer be there: listed dim, passed by Next Finding
    dim: str = ""
    #: it is about the page shown
    strong: bool = False

    @property
    def key(self) -> Tuple[str, ...]:
        """The same finding again after a refresh."""
        return (self.level, self.tip or self.page, self.object, self.field, self.message)


def _sentence(text: str) -> str:
    """``text`` ending in a full stop, for another sentence after it."""
    return text if not text or text[-1] in ".!?…" else text + "."


def level_text(level: str) -> str:
    """A finding's level as the messages name it (notify.LEVEL_NAME)."""
    from ..notify import LEVEL_NAME

    return LEVEL_NAME.get(level, level.capitalize())


class Source(QtCore.QObject):
    """What one kind of check gives the panel."""

    #: the rows, the summary or the state changed
    changed = QtCore.Signal()

    name = ""
    #: its entry in the panel's list
    title = ""
    #: the headers of the page, object and field columns ('' = the column is hidden)
    columns: Tuple[str, str, str] = ("Page", "Object", "Field")
    help_topic = ""
    #: the filter lists the levels only (the findings have no kinds of the catalogue)
    levels_only = False
    run_tip = ""

    def rows(self) -> List[Row]:
        """Every finding, before the filter."""
        return []

    def summary(self, shown: List[Row]) -> str:
        """The status line ('' = none)."""
        return ""

    def empty_text(self) -> str:
        """What the empty table says when the source has no findings at all."""
        return ""

    def filter_off(self, off) -> frozenset:
        """The shared filter's entries as this source applies them."""
        return frozenset(off)

    def has_results(self) -> bool:
        return False

    def run(self) -> None:
        """Check, Check Again or Compile."""

    def run_text(self) -> str:
        return "Check Again" if self.has_results() else "Check"

    def listed(self, rows: List[Row]) -> None:
        """The table lists ``rows`` of it now (its filter and search text applied)."""

    def run_blocked(self) -> str:
        """Why it cannot run now ('' = it can)."""
        return ""

    def widgets(self) -> list:
        """Its own controls in the panel's first row."""
        return []

    def lines(self) -> list:
        """Its own lines under the first row."""
        return []

    def go_to(self, row: Row) -> None:
        """Show the finding: its page, its object in the middle of the canvas, its field."""

    def properties(self, row: Row) -> None:
        """Open the window where the finding is set."""


class FindingsPanel(QtWidgets.QWidget):
    """The table of the findings of one :class:`Source` at a time."""

    COLUMNS = ("Level", "Page", "Object", "Field", "Problem")

    def __init__(self, sources, parent=None):
        super().__init__(parent)
        self.sources = {s.name: s for s in sources}
        self._source: Source = sources[0]
        #: the row last gone to: Next Finding goes to the current row when it is another
        self._gone_to: Optional[tuple] = None
        self._shown: List[Row] = []
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(theme.sp(1), theme.sp(1), theme.sp(1), theme.sp(1))
        lay.setSpacing(theme.sp(1))
        from .check_filter import CheckFilterButton, signals as _filter_signals

        self.picker = QtWidgets.QComboBox(self)
        self.picker.setToolTip("Whose findings to list. Each keeps its last results")
        self.picker.setAccessibleName("Findings of")
        for s in sources:
            self.picker.addItem(s.title, s.name)
        self.picker.activated.connect(lambda _k: self.show_source(self.picker.currentData()))
        self.search = theme.SearchField(
            theme.search_placeholder("findings"), regex_key="Findings filter", enter_filters=True
        )
        self.search.setToolTip("Show only the findings whose page, object or text contains this")
        self.search.searchChanged.connect(lambda _t: self.refresh())
        self.search.regex_toggle.toggled.connect(lambda _on: self.refresh())
        self.filter = CheckFilterButton(self)
        self.run_btn = panel_kit.panel_button("Check", self._run, icon_name="sync", parent=self)
        head = QtWidgets.QHBoxLayout()
        head.setSpacing(theme.sp(1))
        head.addWidget(self.picker)
        head.addWidget(self.run_btn)
        for s in sources:
            for w in s.widgets():
                w.setParent(self)
                head.addWidget(w)
        head.addWidget(self.search, 1)
        head.addWidget(self.filter)
        lay.addLayout(head)
        for s in sources:
            for w in s.lines():
                w.setParent(self)
                lay.addWidget(w)
        self.summary = panel_kit.status_line(self)
        lay.addWidget(self.summary)
        self.tree = QtWidgets.QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(False)
        self.tree.setWordWrap(True)
        self.tree.setColumnCount(len(self.COLUMNS))
        self.tree.setHeaderLabels(list(self.COLUMNS))
        self.search.set_list_view(self.tree)
        from ..tables import enable_row_copy, make_resizable

        make_resizable(self.tree, "FindingsPanel/findings")
        self.go_act = self._row_action(
            "Go To", "Show the object in the middle of the page and its field in Properties", self.go_to
        )
        self.props_act = self._row_action(
            "Properties…", "Open the window where the field is set", self._properties
        )
        sep = QtGui.QAction(self.tree)
        sep.setSeparator(True)
        self.tree.addAction(sep)
        enable_row_copy(self.tree)
        # (Enter and a double-click)
        self.tree.itemActivated.connect(lambda *_a: self.go_to())
        self.tree.currentItemChanged.connect(lambda *_a: self._show_detail())
        lay.addWidget(self.tree, 1)
        self.empty = theme.empty_overlay(self.tree, "")
        bottom = QtWidgets.QHBoxLayout()
        bottom.setSpacing(theme.sp(1))
        self.detail = QtWidgets.QLabel()
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        bottom.addWidget(self.detail, 1)
        self.go_btn = panel_kit.panel_button(action=self.go_act, parent=self)
        self.props_btn = panel_kit.panel_button(action=self.props_act, parent=self)
        self._foot = [self.go_btn, self.props_btn]
        for b in self._foot:
            bottom.addWidget(b, 0, QtCore.Qt.AlignTop)
        lay.addLayout(bottom)
        self._bottom = bottom
        for s in sources:
            s.changed.connect(lambda s=s: self._source_changed(s))
        # (the filter changed here or in another window)
        _filter_signals.changed.connect(self._refilter)
        self.show_source(sources[0].name)

    def _row_action(self, text: str, tip: str, slot):
        a = QtGui.QAction(text, self.tree)
        a.setToolTip(tip)
        a.triggered.connect(lambda _c=False: slot())
        self.tree.addAction(a)
        return a

    def set_step_actions(self, *actions) -> None:
        """Previous and Next Finding, as buttons beside Go To."""
        for k, a in enumerate(actions):
            b = panel_kit.panel_button(action=a, parent=self)
            b.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)
            self._foot.append(b)
            self._bottom.insertWidget(1 + k, b, 0, QtCore.Qt.AlignTop)

    # -- the source ------------------------------------------------------------------------
    def source(self) -> Source:
        return self._source

    def show_source(self, name: str) -> Source:
        """List the findings of source ``name``."""
        new = self.sources[name]
        if new is not self._source:
            self._gone_to = None
        self._source = new
        self.picker.setCurrentIndex(self.picker.findData(name))
        for s in self.sources.values():
            for w in [*s.widgets(), *s.lines()]:
                w.setVisible(s is new)
        self.filter.levels_only = new.levels_only
        self.filter.sync()
        head = self.tree.headerItem()
        for k, text in enumerate(new.columns, 1):
            head.setText(k, text)
            self.tree.setColumnHidden(k, not text)
        try:
            from ..help import set_help

            set_help(self, new.help_topic)
        except Exception:  # noqa: BLE001  # swallow-ok: the help link is an aid
            pass
        self.refresh()
        self._fit_columns()
        return new

    def _source_changed(self, s: Source) -> None:
        try:
            if s is self._source:
                self.refresh()
        except RuntimeError:  # swallow-ok: the panel is being destroyed
            pass

    def _refilter(self, _off=None) -> None:
        try:
            self.refresh()
        except RuntimeError:  # swallow-ok: the panel is being destroyed
            pass

    def _run(self) -> None:
        self._source.run()

    # -- the rows --------------------------------------------------------------------------
    def shown_rows(self) -> List[Row]:
        """The source's rows that pass the filter and the search text, in order."""
        from ...features import check_kinds as CK
        from .check_filter import checks_off

        off = self._source.filter_off(checks_off())
        m = self.search.matcher()
        return [
            r
            for r in self._source.rows()
            if CK.shown(r.code, r.level, off) and m(r.page, r.object, r.field, r.message)
        ]

    def refresh(self) -> None:
        """The source's rows shown again. The one being read stays the current one (the list
        where it was scrolled); one that is gone gives way to the row now at its place."""
        tree, src = self.tree, self._source
        cur, at = self.current(), tree.indexOfTopLevelItem(tree.currentItem()) if tree.currentItem() else -1
        scroll = tree.verticalScrollBar().value()
        old, new = self._shown, self.shown_rows()
        self._shown = new
        src.listed(new)
        text = src.summary(new)
        self.summary.setText(text)
        self.summary.setVisible(bool(text))
        self._sync_run()
        self.empty.set_text(
            ("No findings match the filter." if src.rows() else src.empty_text()) if not new else ""
        )
        # the rows the list has are kept as far as they are the first ones
        same = 0
        while same < len(old) and same < len(new) and old[same] == new[same]:
            tree.topLevelItem(same).setData(0, QtCore.Qt.UserRole, new[same])
            same += 1
        tree.blockSignals(True)
        tree.setUpdatesEnabled(False)
        try:
            for k in range(tree.topLevelItemCount() - 1, same - 1, -1):
                tree.takeTopLevelItem(k)
            tree.addTopLevelItems([self._item(r) for r in new[same:]])
            if new:
                pick = None
                if cur is not None:
                    pick = next((k for k, r in enumerate(new) if r.key == cur.key), None)
                    if pick is None:
                        pick = min(max(at, 0), len(new) - 1)
                tree.setCurrentItem(tree.topLevelItem(pick or 0))
        finally:
            tree.setUpdatesEnabled(True)
            tree.blockSignals(False)
        if cur is not None:
            tree.verticalScrollBar().setValue(scroll)
        self.empty.refresh()
        self._show_detail()
        if new and not old:
            self._fit_columns()

    def _fit_columns(self) -> None:
        """The columns fitted to another list's texts (not when the user set their widths)."""
        from ..tables import refit

        refit(self.tree)

    @staticmethod
    def _item(r: Row) -> QtWidgets.QTreeWidgetItem:
        from ..notify import level_icon

        it = QtWidgets.QTreeWidgetItem([level_text(r.level), r.page, r.object, r.field, r.message])
        it.setIcon(0, level_icon(r.level if r.level in ("error", "warning") else "info"))
        it.setToolTip(1, r.tip)
        it.setToolTip(4, r.dim or r.message)
        it.setData(0, QtCore.Qt.UserRole, r)
        for c in range(it.columnCount()):
            if r.dim:
                it.setForeground(c, theme.color("text_dim"))
            if r.strong:
                it.setFont(c, theme.font("body_strong"))
        return it

    def row(self, k: int) -> Optional[Row]:
        it = self.tree.topLevelItem(k)
        return it.data(0, QtCore.Qt.UserRole) if it is not None else None

    def current(self) -> Optional[Row]:
        it = self.tree.currentItem()
        return it.data(0, QtCore.Qt.UserRole) if it is not None else None

    def _sync_run(self) -> None:
        src = self._source
        self.run_btn.setText(src.run_text())
        why = src.run_blocked()
        self.run_btn.setEnabled(not why)
        self.run_btn.setToolTip(why or src.run_tip)

    def _show_detail(self) -> None:
        r = self.current()
        parts = (
            [_sentence(r.message), r.dim, "Set it in %s." % r.place if r.place else ""]
            if r is not None
            else []
        )
        self.detail.setText(" ".join(p for p in parts if p))
        self.go_act.setEnabled(r is not None and r.go)
        self.props_act.setEnabled(r is not None and r.props)

    # -- going to a finding ----------------------------------------------------------------
    def go_to(self) -> bool:
        """Go to the current row. False when there is none to go to."""
        r = self.current()
        if r is None or not r.go:
            return False
        self._gone_to = r.key
        self._source.go_to(r)
        return True

    def _properties(self) -> None:
        r = self.current()
        if r is not None and r.props:
            self._source.properties(r)

    def step(self, by: int) -> Optional[Tuple[int, int]]:
        """Next (1) or Previous (-1) Finding: (its place from 1, how many), None when there is
        none. A row not gone to yet (picked, or now at a fixed one's place) comes first."""
        can = [k for k, r in enumerate(self._shown) if r.go and not r.dim]
        if not can:
            return None
        cur = self.current()
        at = self.tree.indexOfTopLevelItem(self.tree.currentItem()) if cur is not None else -1
        if by > 0:
            fresh = cur is not None and cur.key != self._gone_to
            k = next((k for k in can if (k >= at if fresh else k > at)), can[0])
        else:
            k = next((k for k in reversed(can) if k < at), can[-1])
        self.tree.setCurrentItem(self.tree.topLevelItem(k))
        self.go_to()
        return can.index(k) + 1, len(can)
