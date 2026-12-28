"""The Findings panel: what Check Page, Check Workspace, Check Project and Compile found, in one
table with one set of keys. Each is a :class:`Source`; the panel shows one at a time and keeps
the others' last results until their next run."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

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
    #: the tag or page it names
    subject: str = ""
    # an object in a genie (features/finding_groups.locate)
    genie: str = ""
    fault: str = ""
    given: bool = False
    spot: int = -1
    root: int = -1
    inside: str = ""
    #: the findings of a fault that has several, and what it is after another check
    rows: Tuple["Row", ...] = ()
    fault_key: tuple = ()

    @property
    def key(self) -> tuple:
        """The same finding again after a refresh."""
        return self.fault_key or (
            self.level,
            self.tip or self.page,
            self.object,
            self.field,
            self.message,
        )


#: Row's fields of an object in a genie, by the finding's
IN_GENIE = {k: k for k in ("genie", "fault", "given", "root", "inside")} | {"spot": "place"}


def set_in(genie: str, given: bool, value: str, root: int) -> str:
    """Where a finding of an object in ``genie`` is set (Row.place)."""
    if given:
        return "the genie's input %s" % value if value else "the genie's inputs"
    return "the %s: Edit Definition" % ("genie" if root >= 0 else "template")


def _lacks(what: str, names: List[str]) -> str:
    """'The project does not define the tag A' of the names of one fault."""
    verb = "does not define" if what == "tag" else "does not have"
    if len(names) == 1:
        return "The project %s the %s %s" % (verb, what, names[0])
    more = " and %d more" % (len(names) - 3) if len(names) > 3 else ""
    return "The project %s %d %ss: %s%s" % (verb, len(names), what, ", ".join(names[:3]), more)


def fault_row(g) -> Row:
    """The row of ``g`` (finding_groups.Group): its only finding, or the fault they are."""
    from ...features.check_kinds import kind_of
    from ..names import plural

    rows = g.rows
    if not g.kind:
        return rows[0]
    r = rows[0]
    if r.code in ("tag", "page"):
        said = _lacks(r.code, list(dict.fromkeys(x.fault if g.kind == "genie" else x.subject for x in rows)))
    elif all(x.message == r.message for x in rows):
        said = r.message.rstrip(".")
    else:
        said = kind_of(r.code).label
    said += "."
    if g.kind == "genie":
        of = "all %d places" % g.placed if g.places == g.placed else "%d of %d places" % (g.places, g.placed)
        if g.placed == 1:
            of = "its only place"
        many = len(rows) > g.places
        said += " %s at %s." % (plural(len(rows), "finding"), of) if many else " At %s." % of
    pages = len({x.tip for x in rows})
    fields = {x.field for x in rows}
    name = "%s %s" % ("Genie" if r.root >= 0 else "Template", r.genie)
    return Row(
        min((x.level for x in rows), key=lambda lv: LEVEL_RANK.get(lv, 3)),
        said,
        page=r.page if pages == 1 else plural(pages, "page"),
        object=name if g.kind == "genie" else r.inside,
        field=r.field if len(fields) == 1 else "",
        code=r.code,
        data=r.data,
        tip=r.tip if pages == 1 else "",
        place=set_in(r.genie, False, "", r.root) if g.kind == "genie" and r.place else r.place,
        go=r.go,
        props=r.props,
        genie=r.genie,
        rows=tuple(rows),
        fault_key=g.key,
    )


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

    def placed(self) -> Dict[str, int]:
        """How many of each genie the pages checked have (finding_groups.placed)."""
        return {}

    def summary(self, shown: List[Row]) -> str:
        """The status line ('' = none)."""
        return ""

    def empty_text(self) -> str:
        """What the empty table says when the source has no findings at all."""
        return ""

    def filter_off(self, off) -> frozenset:
        """The shared filter's entries as this source applies them."""
        return frozenset(off)

    def not_looked_for(self) -> frozenset:
        """The filter's entries the last check left out."""
        return frozenset()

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

    def edit_definition(self, row: Row) -> None:
        """Open the genie (or template) the finding's object is made by."""


class FindingsPanel(QtWidgets.QWidget):
    """The table of the findings of one :class:`Source` at a time."""

    COLUMNS = ("Level", "Page", "Object", "Field", "Problem")

    def __init__(self, sources, parent=None):
        super().__init__(parent)
        self.sources = {s.name: s for s in sources}
        self._source: Source = sources[0]
        #: the row last gone to: Next Finding goes to the current row when it is another
        self._gone_to: Optional[tuple] = None
        #: the lines of the table (a fault of several findings is one), and the faults open
        self._shown: List[Row] = []
        self._open: set = set()
        #: something changed while the panel was not on the screen: listed when it is needed
        self._stale = False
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
        self.filter = CheckFilterButton(self, self._counts)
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
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.setAlternatingRowColors(True)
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
        self.edit_act = self._row_action(
            "Edit Definition", "Open the genie the object is made by", self._edit_definition
        )
        sep = QtGui.QAction(self.tree)
        sep.setSeparator(True)
        self.tree.addAction(sep)
        enable_row_copy(self.tree)
        # (Enter and a double-click)
        self.tree.itemActivated.connect(lambda *_a: self.go_to())
        self.tree.currentItemChanged.connect(lambda *_a: self._show_detail())
        self.tree.itemExpanded.connect(self._opened)
        self.tree.itemCollapsed.connect(lambda it: self._open.discard(self._row_of(it).key))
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
        self.edit_btn = panel_kit.panel_button(action=self.edit_act, parent=self)
        self._foot = [self.go_btn, self.props_btn, self.edit_btn]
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
            if s is not self._source:
                return
            if self.isVisible():
                self.refresh()
            else:
                self._stale = True
        except RuntimeError:  # swallow-ok: the panel is being destroyed
            pass

    def _refilter(self, _off=None) -> None:
        self._source_changed(self._source)

    def showEvent(self, e) -> None:  # noqa: N802
        super().showEvent(e)
        self._catch_up()

    def _catch_up(self) -> None:
        if self._stale:
            self.refresh()

    def _run(self) -> None:
        self._source.run()

    def _counts(self) -> dict:
        """The findings of each entry of the filter (CheckFilterButton)."""
        from ...features import check_kinds as CK
        from .check_filter import checks_off, entry_counts

        src = self._source
        if not src.has_results():
            return {}
        entries = [k.code for k in CK.KINDS] + [CK.level_entry(lv) for lv, _name in CK.LEVELS]
        got = entry_counts(src.rows(), src.filter_off(checks_off()))
        return {e: got[e] for e in entries if e not in src.not_looked_for()}

    # -- the rows --------------------------------------------------------------------------
    def lines(self) -> List[Row]:
        """The table's rows: the source's findings that pass the filter and the search text, each
        fault once (finding_groups.group), by level."""
        from ...features import check_kinds as CK
        from ...features.finding_groups import group
        from .check_filter import checks_off

        src = self._source
        off = src.filter_off(checks_off())
        rows = [r for r in src.rows() if CK.shown(r.code, r.level, off)]
        m = self.search.matcher()

        def found(r: Row) -> bool:
            return bool(m(r.page, r.object, r.field, r.message))

        if not any(r.genie for r in rows):
            return [r for r in rows if found(r)]
        out = []
        for g in group(rows, src.placed()):
            line = fault_row(g)
            if not found(line):
                g.rows = [r for r in g.rows if found(r)]
                if not g.rows:
                    continue
                line = fault_row(g)
            out.append(line)
        out.sort(key=lambda r: LEVEL_RANK.get(r.level, 3))
        return out

    def shown_rows(self) -> List[Row]:
        """The findings of :meth:`lines`, one by one."""
        return [x for r in self.lines() for x in r.rows or (r,)]

    def refresh(self) -> None:
        """The source's rows shown again: those that did not change are left alone. The one
        being read stays the current one (the list where it was scrolled); one that is gone
        gives way to the row now at its place."""
        self._stale = False
        tree, src = self.tree, self._source
        cur, at = self.current(), self._line_of(tree.currentItem())
        scroll = tree.verticalScrollBar().value()
        old, new = self._shown, self.lines()
        self._shown = new
        shown = [x for r in new for x in r.rows or (r,)]
        src.listed(shown)
        text = src.summary(shown)
        self.summary.setText(text)
        self.summary.setVisible(bool(text))
        self._sync_run()
        self.empty.set_text(
            ("No findings match the filter." if src.rows() else src.empty_text()) if not new else ""
        )
        if new != old:
            tree.blockSignals(True)
            tree.setUpdatesEnabled(False)
            try:
                self._list(old, new)
                tree.setRootIsDecorated(any(r.rows for r in new))
                if new:
                    tree.setCurrentItem(
                        self._item_like(cur) or tree.topLevelItem(min(max(at, 0), len(new) - 1))
                    )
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

    def _list(self, old: List[Row], new: List[Row]) -> None:
        """Turn the table's lines ``old`` into ``new``: only what differs is taken out or put in."""
        tree, at = self.tree, {r.key: i for i, r in enumerate(new)}
        k = 0

        def put(rows: List[Row]) -> None:
            nonlocal k
            tree.insertTopLevelItems(k, [self._item(r) for r in rows])
            for r in rows:
                if r.rows and r.key in self._open:
                    tree.topLevelItem(k).addChildren([self._item(x) for x in r.rows])
                    tree.topLevelItem(k).setExpanded(True)
                k += 1

        done = 0
        for r in old:
            i = at.get(r.key, -1)
            if i < done or new[i] != r:
                tree.takeTopLevelItem(k)
                continue
            put(new[done:i])
            k, done = k + 1, i + 1
        put(new[done:])

    def _opened(self, it: QtWidgets.QTreeWidgetItem) -> None:
        r = self._row_of(it)
        self._open.add(r.key)
        if not it.childCount():
            it.addChildren([self._item(x) for x in r.rows])
            self._fit_columns()

    def _line_of(self, it: Optional[QtWidgets.QTreeWidgetItem]) -> int:
        """Which line item ``it`` is, or is in; -1 none."""
        return self.tree.indexOfTopLevelItem(it.parent() or it) if it is not None else -1

    def _item_like(self, r: Optional[Row]) -> Optional[QtWidgets.QTreeWidgetItem]:
        """The item of the finding ``r`` is, None when it is not listed."""
        if r is None:
            return None
        for k, line in enumerate(self._shown):
            it = self.tree.topLevelItem(k)
            if line.key == r.key:
                return it
            if it.isExpanded():
                for j, x in enumerate(line.rows):
                    if x.key == r.key:
                        return it.child(j)
        return None

    def _row_of(self, it: QtWidgets.QTreeWidgetItem) -> Row:
        line = self._shown[self._line_of(it)]
        return line.rows[it.parent().indexOfChild(it)] if it.parent() else line

    @staticmethod
    def _item(r: Row) -> QtWidgets.QTreeWidgetItem:
        from ..notify import level_icon

        it = QtWidgets.QTreeWidgetItem([level_text(r.level), r.page, r.object, r.field, r.message])
        it.setIcon(0, level_icon(r.level if r.level in ("error", "warning") else "info"))
        it.setToolTip(1, r.tip)
        it.setToolTip(4, r.dim or r.message)
        if r.rows:
            it.setChildIndicatorPolicy(QtWidgets.QTreeWidgetItem.ShowIndicator)
        for c in range(it.columnCount()):
            if r.dim:
                it.setForeground(c, theme.color("text_dim"))
            if r.strong:
                it.setFont(c, theme.font("body_strong"))
        return it

    def row(self, k: int) -> Optional[Row]:
        self._catch_up()
        it = self.tree.topLevelItem(k)
        return self._row_of(it) if it is not None else None

    def current(self) -> Optional[Row]:
        self._catch_up()
        it = self.tree.currentItem()
        return self._row_of(it) if it is not None else None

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
        self.edit_act.setEnabled(r is not None and bool(r.genie))

    # -- going to a finding ----------------------------------------------------------------
    def go_to(self) -> bool:
        """Go to the current row. False when there is none to go to."""
        r = self.current()
        if r is None or not r.go:
            return False
        self._gone_to = r.key
        self._source.go_to(r.rows[0] if r.rows else r)
        return True

    def _properties(self) -> None:
        r = self.current()
        if r is not None and r.props:
            self._source.properties(r.rows[0] if r.rows else r)

    def _edit_definition(self) -> None:
        r = self.current()
        if r is not None and r.genie:
            self._source.edit_definition(r.rows[0] if r.rows else r)

    def step(self, by: int) -> Optional[Tuple[int, int]]:
        """Next (1) or Previous (-1) Finding: (its place from 1, how many), None when there is
        none. A row not gone to yet (picked, or now at a fixed one's place) comes first. A fault
        of several findings is one, opened it is each of them."""
        cur = self.current()
        steps = []  # [(line, place in it, row)]
        for k, r in enumerate(self._shown):
            opened = r.rows if r.key in self._open else ()
            steps += [(k, j, x) for j, x in enumerate(opened)] or [(k, -1, r)]
        can = [s for s in steps if s[2].go and not s[2].dim]
        if not can:
            return None
        it, at = self.tree.currentItem(), (-1, -1)
        if it is not None:
            at = (self._line_of(it), it.parent().indexOfChild(it) if it.parent() else -1)
        if by > 0:
            fresh = cur is not None and cur.key != self._gone_to
            to = next((s for s in can if (s[:2] >= at if fresh else s[:2] > at)), can[0])
        else:
            to = next((s for s in reversed(can) if s[:2] < at), can[-1])
        it = self.tree.topLevelItem(to[0])
        self.tree.setCurrentItem(it if to[1] < 0 else it.child(to[1]))
        self.go_to()
        return can.index(to) + 1, len(can)
