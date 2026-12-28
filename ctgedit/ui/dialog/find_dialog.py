"""The Find and Replace window."""

from __future__ import annotations

from ...infra.paths import folder_key, path_key

from ...infra.logsetup import note_exception as _note_exc

from ..names import name_list, plural
from ..style.theme import dim_colour, set_primary, sp as _sp

import json
import os

from .section import section
from PySide6 import QtCore, QtGui, QtWidgets
from ..elide import NameDelegate, elided

from ...features import field_template as FT
from ...features import find_replace as FR
from .find_filters import template_problem
from .find_index_read import IndexRead
from ..jobs.run_stats import RunStats
from ..prefs.settings import app_settings

#: how many rows of the list follow a typed replacement at a time
MARK_SLICE = 500

#: the result list's columns
PROJECT = 1
OBJECT = 2
FIELD = 3
TEXT = 4
BECOMES = 5
MATCHED_INPUTS = 6

_SCOPE_LABELS = [
    (FR.SCOPE_TEXT, "Text", "Captions of texts and buttons, and display value texts"),
    (
        FR.SCOPE_EXPR,
        "Expressions and commands",
        "Animation expressions, touch and keyboard commands, tag associations and other object properties",
    ),
    (FR.SCOPE_PARAM, "Genie parameters", "The parameter values of placed genies"),
    (
        FR.SCOPE_NAME,
        "Names, descriptions and metadata",
        "Object names, descriptions, tool tips and metadata values",
    ),
    (
        FR.SCOPE_PAGE,
        "Page properties",
        "The page's title, description, events, keyboard commands and associations",
    ),
]
_MATCH_LABELS = [
    (FR.MATCH_PART, "Anywhere in a field"),
    (FR.MATCH_WORD, "Whole tag names and words only"),
    (FR.MATCH_WHOLE, "Match whole field only"),
]
_MATCH_TIPS = {
    FR.MATCH_WORD: "LOOP_1 does not match LOOP_10 or LOOP_1_SP",
    FR.MATCH_WHOLE: "The field must hold exactly this text",
}


def _group(title: str):
    """(a titled box, its column layout): one group of the Options."""
    box, lay = section(title, QtWidgets.QVBoxLayout)
    lay.setSpacing(_sp(1))
    return box, lay


def _radio_row(buttons) -> QtWidgets.QWidget:
    """``buttons`` in a row, with a button group of their own."""
    row = QtWidgets.QWidget()
    lay = QtWidgets.QHBoxLayout(row)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(_sp(4))
    group = QtWidgets.QButtonGroup(row)
    for b in buttons:
        group.addButton(b)
        lay.addWidget(b)
    lay.addStretch(1)
    row.group = group
    return row


def page_name(doc) -> str:
    """The name a document's rows show in the Page column."""
    name = getattr(doc, "display_name", "") or ""
    if name:
        return name
    page = getattr(doc, "page", None)
    return getattr(page, "name", "") or os.path.splitext(os.path.basename(getattr(doc, "path", "") or ""))[0]


def page_project(doc, names: dict | None = None) -> str:
    """The project a document's page is in, '' for a page never saved (:func:`project_label`)."""
    path = getattr(doc, "path", "") or ""
    return project_label(os.path.dirname(os.path.abspath(path)), names) if path else ""


def project_label(folder: str, names: dict | None = None) -> str:
    """The name the project list registers ``folder`` by, else the folder's name. ``names``:
    the answers so far, by folder (one search's rows)."""
    k = path_key(folder)
    if names is not None and k in names:
        return names[k]
    name = os.path.basename(folder)
    try:
        from ...io.catalog import catalog_for

        p = catalog_for().project_for_dir(folder)
        if p is not None:
            name = p.name
    except Exception:  # noqa: BLE001
        _note_exc("find_dialog.project_label", folder=folder)
    if names is not None:
        names[k] = name
    return name


def object_label(doc, i: int) -> str:
    """'<class> AN<n> "<name>"', the way Go to Object labels the object."""
    from ...features.object_labels import object_label as _label

    return _label(doc, i)


class ClosedHit:
    """A match in a page that is not open (find_worker's row). Go To, Properties and
    Replace open its page first, and the row becomes that page's own hit."""

    po = None
    doc = None
    genie = None
    genie_po = None

    def __init__(self, row: dict, rank: int, context: FT.Context = FT.Context()):
        self.path = row["page"]
        self.context = context
        self.page = row["name"]
        self.project = row.get("project", "")
        self.index = int(row["index"])
        self.object = row.get("object") or ""
        self.scope, self.kind, self.key = row["scope"], row["kind"], row["key"]
        self.value, self.label = row["value"], row["label"]
        self.reason = row.get("reason") or ""
        self.params = tuple(row.get("params") or ())
        self.matched_inputs = row.get("matched_inputs", "")
        self.sub = int(row.get("sub") or 0)
        self.rank = rank

    @property
    def replaceable(self) -> bool:
        return not self.reason

    @property
    def via_genie(self) -> bool:
        return self.kind == FR.K_PARAM or bool(self.params)

    def same_field(self, h) -> bool:
        return (h.index, h.kind, h.key.upper(), h.sub) == (self.index, self.kind, self.key.upper(), self.sub)

    def on(self, doc) -> FR.Hit:
        """This row on its page opened as ``doc``: the same place."""
        objs = doc.parsed.page.objects
        po = objs[self.index] if 0 <= self.index < len(objs) else None
        return FR.Hit(
            doc,
            po,
            self.index if po is not None else -1,
            self.scope,
            self.kind,
            self.key,
            self.value,
            self.label,
            self.reason,
            params=self.params,
            sub=self.sub,
            context=self.context,
        )


def closed_hits(rows) -> list:
    """The closed pages' rows (find_worker) as hits."""
    from ...features.find_index import row_contexts

    return [ClosedHit(r, k, c) for k, (r, c) in enumerate(zip(rows, row_contexts(rows)))]


class TableHit(ClosedHit):
    """A match in a table or a Cicode file of a project (features/table_uses' row): listed,
    changed in Plant SCADA Studio."""


# (the project choice is pick_fields.ProjectScopeField's, shared with Replace Genie)
from ..pick_fields import project_choices, project_dirs  # noqa: E402,F401
from ..busy import wait_cursor  # noqa: E402


def page_for_key(key: str) -> str:
    """The object sheet page that edits property ``key`` ('' = its first)."""
    up = (key or "").upper()
    if up.startswith("METADATA_"):
        return "metadata"
    if up.startswith("AI_"):
        return "alarm_indicator"
    if up.startswith("VERTEX_"):
        return "vertices"
    if up.startswith("ACTIVEX_"):
        return "tag_association"
    if up.startswith("COL_"):
        return "fill_color"
    if up.startswith("FIL"):
        return "fill_level"
    if up.startswith(("SET_ARR", "SYMBOL")):
        return "set_object"
    if up.startswith(("TXT_", "STATE_", "ARRAY_")) or up == "TXTMODE":
        return "display_value"
    if up in ("__AN_NAME__", "NAME", "DESC", "COMMENT", "AREA", "PRIV", "DEVICE"):
        return "access"
    if up in ("DISABLED", "DISMODE", "GREY_STYLE"):
        return "disable"
    if up == "VISIBLE":
        return "visibility"
    for prefix, page in (
        ("MVXSL", "slider_h"),
        ("MVYSL", "slider_v"),
        ("ROTSL", "slider_rot"),
        ("MVX", "move_h"),
        ("MVY", "move_v"),
        ("ROT", "move_rot"),
        ("SZX", "scale_h"),
        ("SZY", "scale_v"),
    ):
        if up.startswith(prefix):
            return page
    return ""


class FindReplaceDialog(QtWidgets.QDialog):
    """Edit > Find / Replace."""

    #: a hit to show: (document, object index; -1 = the page itself)
    found = QtCore.Signal(object, int)
    #: replacements changed these documents (a list)
    replaced = QtCore.Signal(object)
    #: 'Properties…' on a row: (document, object index, the hit)
    propertiesRequested = QtCore.Signal(object, int, object)

    def __init__(
        self,
        doc,
        parent=None,
        replace_mode: bool = False,
        documents=None,
        current=None,
        template_editable=None,
        break_lock=None,
        open_page=None,
    ):
        super().__init__(parent)
        #: open a closed page in the editor: open_page(path) -> its document (raises, the
        #: reason in its text, when it cannot be shown)
        self._open_page = open_page
        #: the closed pages' search running now (ui/jobs/helper_job), its options key
        self._closed_key = None
        self._input_job = None
        self._input_key = None
        self._project_inputs = set()
        self._closed: list = []
        self._closed_note = ""
        self._after_search = None
        self._doc = doc
        self._current = current or (lambda: self._doc)
        self._documents = documents or (lambda: [d for d in (self._current(),) if d])
        self._template_editable = template_editable or (lambda: False)
        self._break_lock = break_lock or (lambda: False)
        self._hits: list = []
        self._preview_rows: list = []
        # (a long list follows the replacement in slices, so typing never waits for it)
        self._marks_from = 0
        self._marks_timer = QtCore.QTimer(self)
        self._marks_timer.timeout.connect(self._mark_slice)
        #: the list shows what a Replace All did, until the next search: (its options, its
        #: replacement). None: a search's matches
        self._changes = None
        self._key = None
        # (a list shown follows the options a moment after the last change: _refresh_now)
        self._refresh = QtCore.QTimer(self)
        self._refresh.setSingleShot(True)
        self._refresh.setInterval(self.REFRESH_MS)
        self._refresh.timeout.connect(self._refresh_now)
        self._pos = -1
        #: the object of the current hit (its index when found; -1 = none)
        self._cursor = -1
        #: (document, record, its index) of the last hit shown -- the index
        #: stands in when the record is gone (a genie re-composition makes
        #: new member records at the same places)
        self._last = None
        self._replace_mode = False
        self.setMinimumWidth(640)
        self.resize(960, 620)
        lay = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        self._ed_find = QtWidgets.QLineEdit()
        self._ed_find.setAccessibleName("Find what")
        # the '.*' toggle every search box has (theme.RegexToggle): a regular expression, and
        # the replacement may name its groups
        from ..style.theme import RegexToggle
        from .template_menu import TemplateMenu

        self._find_regex = RegexToggle(self._ed_find, "Find what", self._text_problem)
        page = ("Page Name", "{{ this.page }}")
        self._find_inputs = TemplateMenu(self._ed_find, self._template_names, [page])
        self._find_buttons()
        form.addRow("Find what:", self._with_buttons(self._ed_find, self._b_next, self._b_all))
        self._ed_repl = QtWidgets.QLineEdit()
        self._ed_repl.setPlaceholderText(self._repl_placeholder(self._find_regex.on))
        # (the group syntax stays readable once something is typed)
        self._ed_repl.setToolTip(
            "With .* on, \\1 or \\g<name> in the replacement inserts a group of the match"
        )
        self._find_regex.TIP_ON = (
            RegexToggle.TIP_ON + ". In Replace with, \\1 or \\g<name> inserts a group of the match"
        )
        self._find_regex._show()
        self._repl_inputs = TemplateMenu(
            self._ed_repl, self._template_names, [("Found Text", "{{ match }}"), page]
        )
        self._repl_row = self._with_buttons(self._ed_repl, self._b_rep, self._b_repall)
        form.addRow("Replace with:", self._repl_row)
        self._lbl_repl = form.labelForField(self._repl_row)
        lay.addLayout(form)

        # Look in; the Project row shows with 'All pages of a project'
        self._rb_page = QtWidgets.QRadioButton("This page")
        self._rb_all = QtWidgets.QRadioButton("All open pages")
        self._rb_project = QtWidgets.QRadioButton("All pages of a project")
        self._rb_project.setToolTip(
            "Every page of the project, open or not. Replace All saves closed pages, with a backup first"
        )
        self._look_in = _radio_row((self._rb_page, self._rb_all, self._rb_project))
        self._rb_page.setChecked(True)
        form.addRow("Look in:", self._look_in)
        from ..pick_fields import ProjectScopeField

        self._scope = ProjectScopeField(getattr(doc, "path", "") or "", horizontal=True, remember="find")
        self._cb_project, self._cb_includes = self._scope.combo, self._scope.includes
        self._project_here = self._scope.here
        form.addRow("Project:", self._scope)
        self._lbl_project = form.labelForField(self._scope)
        self._rb_project.toggled.connect(self._sync_project_row)
        self._sync_project_row(self._rb_project.isChecked())
        self._build_options(lay)
        self._build_buttons(lay, doc, replace_mode)

    def _sync_project_row(self, on: bool) -> None:
        self._scope.setVisible(bool(on))
        self._lbl_project.setVisible(bool(on))

    def _build_options(self, lay):
        # Options: folded by default; folded, the toggle names what is not the default
        self._opt_toggle = QtWidgets.QToolButton()
        self._opt_toggle.setObjectName("FindOptionsToggle")
        self._opt_toggle.setCheckable(True)
        self._opt_toggle.setAutoRaise(True)
        self._opt_toggle.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self._opt_toggle.setArrowType(QtCore.Qt.RightArrow)
        self._opt_box = QtWidgets.QWidget()
        self._opt_box.setObjectName("FindOptions")
        self._opt_toggle.toggled.connect(self._show_options)
        lay.addWidget(self._opt_toggle)
        # (a short screen scrolls the options: they never squeeze the results or the buttons)
        from ..fit_scroll import FitScroll

        self._opt_scroll = FitScroll(self._opt_box)
        lay.addWidget(self._opt_scroll)
        # Search in and Find Next left, Match and Include right, Filters below
        outer = QtWidgets.QVBoxLayout(self._opt_box)
        outer.setContentsMargins(_sp(3), _sp(2), _sp(3), _sp(3))
        cols = QtWidgets.QHBoxLayout()
        left, right = QtWidgets.QVBoxLayout(), QtWidgets.QVBoxLayout()
        self._cb_scope = {}
        box, bl = _group("Search in")
        for scope, label, tip in _SCOPE_LABELS:
            cb = QtWidgets.QCheckBox(label)
            cb.setToolTip(tip)
            cb.setChecked(True)
            self._cb_scope[scope] = cb
            bl.addWidget(cb)
        left.addWidget(box)
        box, bl = _group("Find Next goes")
        self._rb_fwd = QtWidgets.QRadioButton("Forward")
        self._rb_back = QtWidgets.QRadioButton("Backward")
        self._dir_group = _radio_row((self._rb_fwd, self._rb_back))
        self._rb_fwd.setChecked(True)
        bl.addWidget(self._dir_group)
        left.addWidget(box)
        left.addStretch(1)
        box, bl = _group("Match")
        self._rb_match = {}
        for mode, label in _MATCH_LABELS:
            rb = QtWidgets.QRadioButton(label)
            rb.setToolTip(_MATCH_TIPS.get(mode, ""))
            self._rb_match[mode] = rb
            bl.addWidget(rb)
        self._rb_match[FR.MATCH_PART].setChecked(True)
        right.addWidget(box)
        box, bl = _group("Include")
        self._cb_genies = QtWidgets.QCheckBox("Inside genies and symbols")
        self._cb_genies.setToolTip("The objects a placed genie or symbol consists of")
        self._cb_genies.setChecked(True)
        self._cb_template = QtWidgets.QCheckBox("Inside the page template")
        self._cb_template.setToolTip("The objects the page takes from its template")
        bl.addWidget(self._cb_genies)
        bl.addWidget(self._cb_template)
        right.addWidget(box)
        right.addStretch(1)
        cols.addLayout(left, 1)
        cols.addLayout(right, 1)
        outer.addLayout(cols)
        from .find_filters import FilterList

        box, bl = _group("Filters")
        self._filter_list = FilterList()
        self._filter_list.inputsRequested.connect(self._suggest_inputs)
        self._filter_list.add_condition_button.clicked.connect(self._reveal_conditions)
        self._filter_list.changed.connect(self._sync_options_text)
        self._filter_list.changed.connect(self._filters_resized)
        bl.addWidget(self._filter_list)
        outer.addWidget(box)
        for b in (
            [self._cb_genies, self._cb_template, self._rb_back, self._rb_fwd]
            + list(self._cb_scope.values())
            + list(self._rb_match.values())
        ):
            b.toggled.connect(lambda *_a: self._sync_options_text())
        shown = app_settings().value("find/options_shown", False, type=bool)
        self._opt_toggle.setChecked(bool(shown))
        self._show_options(bool(shown))

        self._list = QtWidgets.QTreeWidget()
        self._list.setColumnCount(7)
        # Becomes: the field after the replacement, as Replace with is typed (Replace only)
        self._list.setHeaderLabels(
            ["Page", "Project", "Object", "Field", "Text", "Becomes", "Matched inputs"]
        )
        self._list.setColumnHidden(MATCHED_INPUTS, True)
        self._ed_repl.textChanged.connect(self._replacement_typed)
        from .find_marks import MarkedTextDelegate

        self._marks = MarkedTextDelegate(self._list)
        self._list.setItemDelegateForColumn(TEXT, self._marks)
        self._list.setItemDelegateForColumn(BECOMES, self._marks)
        self._names = NameDelegate(self._list)
        self._list.setItemDelegateForColumn(0, self._names)
        self._list.setItemDelegateForColumn(OBJECT, self._names)
        self._list.setRootIsDecorated(False)
        self._list.setUniformRowHeights(True)
        self._list.setAlternatingRowColors(True)
        # ten rows at least: the options never squeeze the results
        self._list.setMinimumHeight(self._list.fontMetrics().height() * 10)
        from ..tables import enable_row_copy, make_resizable

        make_resizable(
            self._list,
            "FindReplaceDialog/results",
            stretch=TEXT,
            fit_view=True,
            caps={0: 0.17, PROJECT: 0.12, OBJECT: 0.2, FIELD: 0.18},
        )
        enable_row_copy(self._list)
        self._list.itemDoubleClicked.connect(lambda *_a: self.go_to())
        self._list.currentItemChanged.connect(self._on_row)
        from ..style.theme import empty_overlay

        self._list_note = empty_overlay(self._list, self.LIST_HINT, "find")
        lay.addWidget(self._list, 1)
        from ..style.theme import note_label

        self._status = note_label("")
        from ..jobs.helper_job import DialogJob

        self._helper = DialogJob(self._status, self.STOP_SEARCH_TIP)
        self._helper.stop_button.clicked.connect(self._stop_asked)

    def _filter_values(self) -> dict:
        """{FindOptions field: NameFilter} of the Filters rows."""
        return self._filter_list.values()

    def _filters_resized(self) -> None:
        if self.isVisible() and self._opt_toggle.isChecked():
            self._fit_height()

    LIST_HINT = "Type the text and click Find All to list every match here."

    def _sync_list_note(self) -> None:
        """The words over the empty list: what fills it, or that nothing matched."""
        searched = self._key is not None and self._following and not self._helper.running()
        self._list_note.set_text("No matches." if searched else self.LIST_HINT)

    def _find_buttons(self) -> None:
        """The buttons beside the two fields: Find Next and Find All, Replace and Replace All
        under them, one width for each pair."""

        def button(text: str, tip: str, slot) -> QtWidgets.QPushButton:
            b = QtWidgets.QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            return b

        self._b_next = button(
            "Find Next", "Go to the next match in the chosen direction (F3 in this window)", self.find_next
        )
        self._b_all = button("Find All", "List every field that contains the text", self.find_all)
        self._b_rep = button(
            "Replace", "Replace the text in the selected row, then go to the next match", self.replace_one
        )
        self._b_repall = button(
            "Replace All", "Replace every match (one undo step per page)", self.replace_all
        )
        for pair in ((self._b_next, self._b_rep), (self._b_all, self._b_repall)):
            w = max(b.sizeHint().width() for b in pair)
            for b in pair:
                b.setMinimumWidth(w)

    @staticmethod
    def _with_buttons(field, *buttons) -> QtWidgets.QWidget:
        row = QtWidgets.QWidget()
        lay = QtWidgets.QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(_sp(2))
        lay.addWidget(field, 1)
        for b in buttons:
            lay.addWidget(b)
        return row

    def _build_buttons(self, lay, doc, replace_mode):
        self._status.setWordWrap(True)
        self._status.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        srow = QtWidgets.QHBoxLayout()
        srow.addWidget(self._status, 1)
        # (a failure's status line has Open Log beside it, never 'see the log';
        # a Replace All that saved closed pages has Open Backup Folder)

        srow.addWidget(self._helper.log_button)
        self._b_backup = QtWidgets.QToolButton()
        self._b_backup.setText("Open Backup Folder")
        self._b_backup.setAutoRaise(True)
        self._b_backup.setVisible(False)
        self._backup_folder = ""
        self._b_backup.clicked.connect(self._open_backup_folder)
        srow.addWidget(self._b_backup)
        # one way back from a Replace All, open and closed pages alike (the open tabs' replace
        # step undone, the closed pages put back from this run's backup)
        self._b_undo_all = QtWidgets.QToolButton()
        self._b_undo_all.setText("Undo Replace All")
        self._b_undo_all.setAutoRaise(True)
        self._b_undo_all.setToolTip("Undo the last Replace All, on open and closed pages")
        self._b_undo_all.setVisible(False)
        self._undo_set = None
        self._b_undo_all.clicked.connect(self.undo_replace_all)
        srow.addWidget(self._b_undo_all)
        srow.addWidget(self._helper.stop_button)
        lay.addLayout(srow)

        self._b_goto = QtWidgets.QPushButton("Go To")
        self._b_goto.setToolTip("Select the object of the selected row on its page")
        self._b_goto.clicked.connect(self.go_to)
        self._b_props = QtWidgets.QPushButton("Properties…")
        self._b_props.setToolTip("Open the properties of the selected row")
        self._b_props.clicked.connect(self.open_properties)
        from ..dialog_buttons import close_buttons

        # (the selected row's buttons left, Close right; the help system adds its Help button
        # to the box)
        box = close_buttons(self, extra=(self._b_goto, self._b_props))
        # (Enter finds the next match)
        set_primary(self._b_next).setDefault(True)
        lay.addWidget(box)
        sc = QtGui.QShortcut(QtGui.QKeySequence("F3"), self)
        sc.activated.connect(self.find_next)
        sc = QtGui.QShortcut(QtGui.QKeySequence("Shift+F3"), self)
        sc.activated.connect(lambda: self.find_next(backward=True))

        self._restore_options()
        if doc is None:
            # no page open: the closed pages of a project
            self._rb_project.setChecked(True)
        self._sync_page_choices()
        for w in [
            self._rb_page,
            self._rb_all,
            self._rb_project,
            self._cb_includes,
            self._cb_genies,
            self._cb_template,
            *self._cb_scope.values(),
            *self._rb_match.values(),
        ]:
            w.toggled.connect(self._options_changed)
        self._filter_list.changed.connect(self._options_changed)
        self._cb_project.currentTextChanged.connect(self._project_changed)
        self._sync_project_widgets()
        self._ed_find.textChanged.connect(self._options_changed)
        self._find_regex.toggled.connect(self._regex_toggled)
        self._rb_back.toggled.connect(self._save_options)
        self.set_replace_mode(replace_mode)
        self._update_buttons()
        self._ed_find.setFocus()

    # -- options ------------------------------------------------------------------
    def set_replace_mode(self, on: bool) -> None:
        """Show (Replace, Ctrl+H) or hide (Find, Ctrl+F) the replace fields."""
        self._replace_mode = bool(on)
        self.setWindowTitle("Replace" if on else "Find")
        for w in (self._repl_row, self._lbl_repl):
            if w is not None:
                w.setVisible(self._replace_mode)
        self._show_columns()
        self._update_marks()
        self._ed_find.setFocus()
        self._ed_find.selectAll()

    def _show_columns(self) -> None:
        """Text and Becomes, or the texts before and after a Replace All."""
        done = self._changes is not None
        self._list.headerItem().setText(TEXT, "Old text" if done else "Text")
        self._list.headerItem().setText(BECOMES, "New text" if done else "Becomes")
        self._list.setColumnHidden(BECOMES, not (done or self._replace_mode))

    def find_tag(self, tag: str) -> None:
        """Find the whole name ``tag`` in every field of the project's pages."""
        self._find_regex.action.setChecked(False)
        self._ed_find.setText(tag)
        self._rb_match[FR.MATCH_WORD].setChecked(True)
        self._rb_project.setChecked(True)
        for cb in self._cb_scope.values():
            cb.setChecked(True)
        self.find_all()

    def _tag_index(self):
        """The tags of the pages searched (io.project.TagIndex), None when there are none."""
        from ...io import project as PR

        if self._rb_project.isChecked():
            folder = next(iter(self.project_folders()), "")
        else:
            doc = self._current()
            folder = os.path.dirname(getattr(doc, "path", "") or "")
        if not folder:
            return None
        try:
            return PR.cached_tag_index(folder) or PR.tag_index(folder)
        except Exception:  # noqa: BLE001 -- the text alone is searched then
            _note_exc("find_dialog._tag_index", project=folder)
            return None

    def _other_names(self, text: str, repl: str) -> tuple:
        """(the other name of the tag ``text`` is, what takes its place when ``repl`` replaces
        the tag): FindOptions.also, also_to."""
        plain = text and not self._find_regex.on and not FT.is_template(text)
        tags = self._tag_index() if plain else None
        also = tags.other_name(text) if tags is not None else ""
        if not also:
            return "", None
        if FT.is_template(repl):
            return also, repl
        tag, item = tags.both_names(repl)
        if not (tag or item):
            return also, None
        return also, (item if also == tags.both_names(text)[1] else tag) or repl

    def options(self, replace: bool = False) -> FR.FindOptions:
        """What is asked for (``replace``: to replace it with the text of Replace with)."""
        text = self._ed_find.text()
        repl = self._ed_repl.text() if replace else ""
        also, also_to = self._other_names(text, repl)
        conditions = tuple(row.condition() for row in self._filter_list.conditions)
        match = next((m for m, rb in self._rb_match.items() if rb.isChecked()), FR.MATCH_PART)
        try:
            tpl_edit = bool(self._template_editable())
        except Exception:  # noqa: BLE001
            _note_exc("find_dialog.options/template_editable")
            tpl_edit = False
        try:
            unlocked = bool(self._break_lock())
        except Exception:  # noqa: BLE001
            _note_exc("find_dialog.options/break_lock")
            unlocked = False
        return FR.FindOptions(
            text,
            also=also,
            also_to=also_to,
            scopes=frozenset(s for s, cb in self._cb_scope.items() if cb.isChecked()),
            match=match,
            inside_genies=self._cb_genies.isChecked(),
            inside_templates=self._cb_template.isChecked(),
            template_editable=tpl_edit,
            break_lock=unlocked,
            regex=self._find_regex.on,
            conditions=conditions,
            template=any(map(FT.is_template, [text, repl] + [c.value for c in conditions])),
            match_any=self._filter_list.combine.currentIndex() == 1,
            **self._filter_values(),
        )

    def _input_scope(self):
        if not self._filter_list.conditions or not self._rb_project.isChecked():
            return None
        opts = self.options()
        return (
            tuple(self.project_folders()),
            tuple(self._open_paths()),
            opts.pages,
            opts.genies,
            opts.inside_genies,
            opts.inside_templates,
        )

    def _stop_inputs(self) -> None:
        if self._input_job is not None:
            self._input_job.stop()
            self._input_job = None
        self._input_key = None
        self._project_inputs.clear()
        self._filter_list.input_note.clear()

    def _suggest_inputs(self) -> None:
        from ...workers import find_worker as FW
        from ...infra.paths import data_dir
        from ..jobs.helper_job import HelperJob

        key = self._input_scope()
        if key != self._input_key:
            self._stop_inputs()
        self._fill_inputs()
        if key is None or key == self._input_key:
            return
        if self._helper.running():
            # (one helper at a time: the closed pages' search first, the inputs after it)
            self._filter_list.input_note.setText("Project inputs load when the search ends")
            self._inputs_after_search = True
            return
        self._input_key = key
        projects, paths = key[:2]
        req = {
            "format": FW.FORMAT,
            "mode": "input_names",
            "projects": projects,
            "skip": paths,
            "options": FW.options_to_json(self.options()),
        }
        job = HelperJob(
            self,
            FW.command,
            req,
            data_dir("find"),
            skip_paths=self._open_paths,
            label="Find Genie inputs",
            task=False,
            reads=True,
        )
        self._input_job = job
        self._filter_list.input_note.setText("Loading project inputs…")

        def finished(answer):
            job.deleteLater()
            if self._input_job is not job:
                return
            self._input_job = None
            if key != self._input_scope():
                self._stop_inputs()
                return
            self._project_inputs = set(answer.get("names", ()))
            self._fill_inputs()
            self._filter_list.input_note.setText(
                "Some inputs unavailable" if answer.get("error") or answer.get("failed_pages") else ""
            )

        job.finished.connect(finished)
        if not job.start():
            finished({"error": True})

    def _fill_inputs(self) -> None:
        opts = self.options()
        names = self._project_inputs.copy()
        for doc in self._targets():
            if getattr(doc, "page", None) is None:
                continue
            if opts.pages.on and not opts.pages.allows(
                [FR.page_name_of(doc.path) if doc.path else doc.page.name]
            ):
                continue
            names.update(FR.input_names(FR.page_fields(doc), opts))
        ordered = sorted(names, key=str.casefold)
        for row in self._filter_list.conditions:
            row.suggest(ordered)

    def _targets(self) -> list:
        """The documents to search, the current page first. (Documents
        compare by identity: EditableDocument is a dataclass, whose == would
        compare every field.)"""
        cur = self._current()
        if not (self._rb_all.isChecked() or self._rb_project.isChecked()):
            return [cur] if cur is not None else []
        try:
            docs = list(self._documents() or [])
        except Exception:  # noqa: BLE001
            _note_exc("find_dialog._targets")
            docs = []
        out = sorted(docs, key=lambda d: d is not cur)  # (the page shown first)
        if self._rb_project.isChecked():
            dirs = {path_key(d) for d in self.project_folders()}
            out = [d for d in out if getattr(d, "path", "") and folder_key(d.path) in dirs]
        return out

    # -- the closed pages of a project ---------------------------------------------
    def project_folders(self) -> list:
        return self._scope.project_dirs()

    def _project_changed(self, _t) -> None:
        self._options_changed()

    def _sync_page_choices(self) -> None:
        """This page / All open pages need an open page."""
        try:
            has = self._current() is not None
        except Exception:  # noqa: BLE001 -- swallow-ok: no page then
            has = False
        from ..style.theme import enable

        enable(self._rb_page, has, "Open a page first.")
        enable(self._rb_all, has, "Open a page first.")
        if not has and not self._rb_project.isChecked():
            self._rb_project.setChecked(True)

    def page_changed(self) -> None:
        """The window shows another page (or none): the choices follow."""
        self._sync_page_choices()

    def _sync_project_widgets(self) -> None:
        on = self._rb_project.isChecked()
        self._cb_project.setEnabled(on)
        self._cb_includes.setEnabled(on)

    def _open_paths(self) -> list:
        try:
            docs = list(self._documents() or [])
        except Exception:  # noqa: BLE001 -- swallow-ok: no open pages known
            docs = []
        return [d.path for d in docs if getattr(d, "path", "")]

    def _closed_search_key(self):
        if not self._rb_project.isChecked():
            return None
        return (
            self.options(),
            tuple(self.project_folders()),
            tuple(sorted(os.path.normcase(p) for p in self._open_paths())),
        )

    def _start_closed(self) -> bool:
        """Search the project's closed pages: the ones Find's index holds as they are now
        here (find_index_read), the others in the background (find_worker, which adds them to
        the index). True when that was done at once: the rows are listed now (_closed_done)."""
        key = self._closed_search_key()
        if key is None or key == self._closed_key or self._replacing:
            return False
        self._helper.close()
        self._closed_key = key
        self._closed = []
        self._set_closed_note("")
        read, self._index_read = self._index_read, None
        if read is None or read.key != key or not read.done:
            read = IndexRead(self, key)
            if not read.read():
                self._index_rows = read.answer
                self._run_index_read(read, lambda res: self._search_unread(key, res))
                return False
        self._index_rows = read.answer
        return self._search_unread(key, {})

    def _run_index_read(self, read, finished) -> None:
        self._helper.run(
            read,
            finished=finished,
            failed="The closed pages could not be searched.",
            progress=lambda i, n, name: "Searching the closed pages: %d of %d (%s)…" % (i + 1, n, name),
        )

    def _search_unread(self, key, res: dict) -> bool:
        """Find's index was read (``res``: 'stopped' before its end): the pages it does not hold
        in the background. True when there are none: the rows are listed now (_closed_done)."""
        from ...workers import find_worker as FW
        from ...infra.paths import data_dir
        from ..jobs.helper_job import HelperJobs

        ans = self._index_rows
        if res.get("stopped") or not ans["stale"]:
            self._closed_done(res)
            return True
        req = {
            "format": FW.FORMAT,
            "mode": "find",
            "projects": list(key[1]),
            "pages": list(ans["stale"]),
            "skip": self._open_paths(),
            "options": FW.options_to_json(key[0]),
        }
        # (several helper processes, each on every n-th page, when there are enough pages
        # for each to be worth its start and the budget of every job's helpers has room:
        # Settings > General > Helper processes)
        from ..jobs import helper_budget

        total = len(ans["stale"])
        parts = helper_budget.parts_for(total, "find")
        job = HelperJobs(
            self,
            FW.command,
            req,
            data_dir("find"),
            parts,
            total,
            FW.merge,
            skip_paths=self._open_paths,
            label="Find in closed pages",
            stream=True,
            reads=True,
        )
        # (the figures of the search: the time so far, the estimate and the rate over every
        # helper, ui/jobs/run_stats)
        self._job_stats = RunStats(workers=parts)
        self._job_stats.begin_phase("search", total)
        if not self._helper.run(
            job,
            finished=self._closed_done,
            failed="The closed pages could not be searched.",
            progress=lambda i, n, name: self._job_line(
                "Searching the closed pages: %d of %d (%s)…" % (i + 1, n, name), i, n
            ),
        ):
            self._set_closed_note("The closed pages could not be searched.", log=True)
        return False

    def searching(self) -> bool:
        """The closed pages are being searched now."""
        return self._helper.running()

    def _job_line(self, text: str, i: int, n: int) -> str:
        """``text`` with the job's figures after it ('1 min 5 s so far, about 2 min left,
        40 pages a minute'; none when Settings turns the figures off)."""
        stats = getattr(self, "_job_stats", None)
        if stats is None:
            return text
        stats.update(int(i), int(n))
        figures = stats.time_text()
        return "%s %s." % (text, figures[:1].upper() + figures[1:]) if figures else text

    def _closed_rows(self, res: dict) -> tuple:
        """(the closed pages' rows in page order, the list is full): those of the pages Find's
        index held (_index_rows) with those of the helper's answer ``res``."""
        from ...workers import find_worker as FW

        ans = self.__dict__.get("_index_rows") or {"pages": [], "rows": {}, "more": False}
        read: dict = {}
        for r in res.get("rows") or ():
            read.setdefault(path_key(r["page"]), []).append(r)
        out: list = []
        more = bool(ans["more"] or res.get("more"))
        for p in ans["pages"]:
            k = path_key(p)
            got = ans["rows"].get(k)
            out.extend(got if got is not None else read.get(k, ()))
            if len(out) > FW.MAX_ROWS:
                del out[FW.MAX_ROWS :]
                more = True
                break
        return out, more

    def _closed_done(self, res: dict) -> None:
        if self.__dict__.pop("_inputs_after_search", False):
            QtCore.QTimer.singleShot(0, self, self._suggest_inputs)
        if res.get("error"):
            self._set_closed_note("The closed pages could not be searched: %s" % res["error"], log=True)
            self._closed = []
        else:
            rows, more = self._closed_rows(res)
            self._closed = closed_hits(rows)
            notes = []
            tables = (self.__dict__.get("_index_rows") or {}).get("tables") or ()
            if res.get("stopped"):
                notes.append("Stopped before every closed page was searched.")
            if more:
                notes.append("Only the first %d matches of the closed pages are listed." % len(self._closed))
            if res.get("failed"):
                notes.append(
                    "%d page%s could not be read."
                    % (len(res["failed"]), "" if len(res["failed"]) == 1 else "s")
                )
            unread = (self.__dict__.get("_index_rows") or {}).get("unread") or []
            if unread:
                notes.append("Not searched: %s." % "; ".join(unread[:3]))
            self._set_closed_note(" ".join(notes), log=bool(res.get("failed") or unread))
            self._closed += [TableHit(r, len(rows) + k) for k, r in enumerate(tables)]
            if res.get("out") and not res.get("stopped"):
                # (the pages this search needed not read: the next one finds them in the index)
                from ..jobs.index_fill import fill

                fill(self.parentWidget(), [self._index_rows["stale"][i] for i in res["out"]])
        open_hits = [h for h in self._hits if not isinstance(h, ClosedHit)]
        self._hits = open_hits + self._closed
        self._fill()
        then, self._after_search = self._after_search, None
        if then is not None:
            then()

    def _live_hit(self, h):
        """The open page's hit for the closed-page row ``h``: its page is opened in the
        editor and searched (None: it could not be opened, or the field no longer
        holds the text)."""
        if not isinstance(h, ClosedHit):
            return h
        if isinstance(h, TableHit):
            self._live_why = h.reason
            return None
        name = os.path.splitext(os.path.basename(h.path))[0]
        # (why there is none, for the status line: the two cases have different remedies)
        if self._open_page is None:
            return None
        try:
            doc = self._open_page(h.path)
        except Exception as e:  # noqa: BLE001 -- swallow-ok: said in the status line
            self._live_why = "%s could not be opened: %s" % (name, e)
            return None
        if self._changes is not None:
            return self._live_change(h, doc)
        self._live_why = "That field on %s no longer holds the text. Its matches are listed again." % name
        try:
            live = FR.find_hits(doc, self.options())
        except Exception:  # noqa: BLE001 -- swallow-ok: said in the status line
            live = []
        hit = next((x for x in live if h.same_field(x)), None)
        # the page is open now: its rows are the page's own
        rest = [x for x in self._hits if not (isinstance(x, ClosedHit) and x.path == h.path)]
        self._hits = sorted(rest + live, key=lambda x: isinstance(x, TableHit))
        self._closed = [x for x in self._closed if x.path != h.path]
        self._closed_key = self._closed_search_key()
        self._key = self._search_key(self._targets())
        self._fill()
        if hit is not None:
            n = next(k for k, x in enumerate(self._hits) if x is hit)
            item = self._list.topLevelItem(n)
            self._list.blockSignals(True)
            self._list.setCurrentItem(item)
            self._list.blockSignals(False)
            self._pos = n
        return hit

    def _live_change(self, h, doc):
        """:meth:`_live_hit` of a row of the changes: the same place on the page opened now."""
        at = self._hits.index(h)
        self._hits = [x.on(doc) if isinstance(x, ClosedHit) and x.path == h.path else x for x in self._hits]
        self._fill_rows()
        self._list.setCurrentItem(self._list.topLevelItem(at))
        return self._hits[at]

    def _rank(self, doc, docs=None) -> int:
        docs = self._targets() if docs is None else docs
        return next((k for k, d in enumerate(docs) if d is doc), len(docs))

    def _search_key(self, docs):
        o = self.options()
        return (
            o,
            tuple(
                (
                    id(d),
                    getattr(d, "derive_serial", 0),
                    len(getattr(d, "_undo", ())),
                    len(getattr(d, "_redo", ())),
                )
                for d in docs
            ),
        )

    @staticmethod
    def _repl_placeholder(on: bool) -> str:
        return "Replacement text (\\1 or \\g<name>: a group of the match)" if on else "Replacement text"

    def _regex_toggled(self, on: bool) -> None:
        self._ed_repl.setPlaceholderText(self._repl_placeholder(on))
        self._options_changed()

    def _set_closed_note(self, text: str, log: bool = False) -> None:
        """The note after the status line about the closed pages; ``log``: it reports a
        failure, so the Open Log button shows beside it."""
        self._closed_note = text
        self._helper.show_log(bool(log))

    def _open_backup_folder(self) -> None:
        from ..messages import open_folder

        if self._backup_folder:
            open_folder(self._backup_folder)

    def _options_changed(self, *_a) -> None:
        self._key = None  # the list is out of date
        if self._input_key is not None and self._input_key != self._input_scope():
            self._stop_inputs()
        self._sync_project_widgets()
        self._save_options()
        bad = self._filter_problem()
        if bad:
            self._clear_stale()
            if any(not row.condition().field.strip() for row in self._filter_list.conditions):
                # (a condition just added: a prompt, not an error)
                self._helper.say("Choose a Genie input to search.", log=False)
            else:
                self._helper.say("%s. Correct it to search." % bad, failed=True, log=False)
        elif self._following:
            self._refresh.start()
        else:
            self._clear_stale()
        self._update_buttons()

    def _refresh_now(self) -> None:
        """The options changed after a search: search again when that reads no page (the open
        pages' fields are kept, and Find's index holds the closed ones as they are now);
        else the list goes until Find All, Find Next or Replace searches again."""
        if not self._following:
            return
        ready = (
            (self._ed_find.text() or self._conditions_only())
            and any(cb.isChecked() for cb in self._cb_scope.values())
            and not self._filter_problem()
        )
        if not ready:
            self._clear_stale()
            return
        key = self._closed_search_key()
        if key is None or key == self._closed_key:
            self._run()
            return
        if self._replacing:
            self._clear_stale()  # (its helper runs)
            return
        if self._helper.running():
            self._helper.close()
            self._closed_key, self._closed, self._after_search = None, [], None  # (its rows are not complete)
        read = self._index_read = IndexRead(self, key, kept_only=True)
        if read.read():
            self._index_read_again({})
        else:
            self._run_index_read(read, self._index_read_again)

    def _index_read_again(self, res: dict) -> None:
        """Find's index was read for changed options (_refresh_now)."""
        if res.get("stopped") or self._index_read.answer["stale"]:
            self._clear_stale()
        else:
            self._run()
            self._index_read = None

    def _filter_problem(self) -> str:
        """The first problem with the query or its filters."""
        rx = getattr(self, "_find_regex", None)
        bad = self._text_problem(self._ed_find.text(), rx is not None and rx.on)
        if bad:
            return "Find what: %s" % (bad[:1].lower() + bad[1:])
        return self._filter_list.problem()

    @staticmethod
    def _text_problem(text: str, regex: bool) -> str:
        """Why Find what cannot be searched for ('' = it can)."""
        bad = template_problem(text)
        if not bad and regex and (why := FR.regex_problem(text)):
            bad = "Not a valid regular expression (%s)" % why
        return bad

    def _template_names(self) -> set:
        """The genie inputs the '{ }' menus offer: of the genies in the list, else of the
        pages searched."""
        names = {n for h in self._hits for n in h.context.inputs}
        if not names:
            names = self._project_inputs.copy()
            opts = self.options()
            for doc in self._targets():
                if getattr(doc, "page", None) is not None:
                    names |= FR.input_names(FR.page_fields(doc), opts)
        return names

    def _clear_stale(self) -> None:
        """A changed query or scope: the matches of the last search go (their count, Go To
        and Properties no longer stand for what the box says) until Find All, Find Next or
        Replace searches again. A search of the closed pages still running stops."""
        self._following = False
        self._refresh.stop()
        self._index_read = None
        lst = getattr(self, "_list", None)
        if lst is None or self._changes is not None:
            return  # (what a Replace All did stays true, whatever is typed)
        busy = self._helper.running() and not self._replacing
        if not (self._hits or lst.topLevelItemCount() or busy):
            return
        if busy:
            self._helper.close()
            self._closed_key, self._closed, self._after_search = None, [], None  # (its rows are not complete)
        self._hits = []
        self._pos = -1
        self._forget_rows()
        lst.clear()
        self._sync_list_note()
        self._set_closed_note("")
        if self._replacing:
            return  # (its progress stays on the status line)
        self._helper.say("Search again to update the results.")

    STOP_SEARCH_TIP = "Stop searching the closed pages"
    _SETTINGS = "find/"
    #: the list follows changed options this long after the last change (ms)
    REFRESH_MS = 250
    #: a search ran and its list is shown: changed options search again (_refresh_now)
    _following = False
    #: Find's index as it is read for changed options, until the search that lists its rows
    _index_read = None

    def _save_options(self, *_a) -> None:
        try:
            st = app_settings()
            st.setValue(
                self._SETTINGS + "scopes", ",".join(s for s, cb in self._cb_scope.items() if cb.isChecked())
            )
            st.setValue(self._SETTINGS + "match", self.options().match)
            st.setValue(self._SETTINGS + "genies", self._cb_genies.isChecked())
            st.setValue(self._SETTINGS + "template", self._cb_template.isChecked())
            st.setValue(self._SETTINGS + "all_pages", self._rb_all.isChecked())
            st.setValue(self._SETTINGS + "project_pages", self._rb_project.isChecked())
            st.setValue(self._SETTINGS + "backward", self._rb_back.isChecked())
            st.setValue(self._SETTINGS + "filters", json.dumps(self._filter_list.state()))
        except Exception:  # noqa: BLE001  # swallow-ok: a convenience only
            pass

    def _restore_options(self) -> None:
        try:
            st = app_settings()
            scopes = st.value(self._SETTINGS + "scopes", None)
            if scopes is not None:
                on = set(str(scopes).split(",")) if scopes else set()
                for s, cb in self._cb_scope.items():
                    cb.setChecked(s in on)
            m = st.value(self._SETTINGS + "match", FR.MATCH_PART)
            if m in self._rb_match:
                self._rb_match[m].setChecked(True)
            self._cb_genies.setChecked(st.value(self._SETTINGS + "genies", True, type=bool))
            self._cb_template.setChecked(st.value(self._SETTINGS + "template", False, type=bool))
            (
                self._rb_project
                if st.value(self._SETTINGS + "project_pages", False, type=bool)
                else self._rb_all
                if st.value(self._SETTINGS + "all_pages", False, type=bool)
                else self._rb_page
            ).setChecked(True)
            (
                self._rb_back if st.value(self._SETTINGS + "backward", False, type=bool) else self._rb_fwd
            ).setChecked(True)
            try:
                rows = json.loads(str(st.value(self._SETTINGS + "filters", "") or "[]"))
            except ValueError:  # swallow-ok: a garbled setting starts with no filters
                rows = []
            self._filter_list.set_state(rows if isinstance(rows, list) else [])
            # what was searched for last (selected: typing replaces it)
            self._ed_find.setText(str(st.value(self._SETTINGS + "text", "") or ""))
            self._ed_repl.setText(str(st.value(self._SETTINGS + "replace", "") or ""))
            self._ed_find.selectAll()
        except Exception:  # noqa: BLE001
            _note_exc("find_dialog._restore_options")

    def _save_texts(self) -> None:
        try:
            st = app_settings()
            st.setValue(self._SETTINGS + "text", self._ed_find.text())
            st.setValue(self._SETTINGS + "replace", self._ed_repl.text())
        except Exception:  # noqa: BLE001  # swallow-ok: a convenience only
            pass

    def _conditions_only(self) -> bool:
        return (
            not self._ed_find.text()
            and bool(self._filter_list.conditions)
            and self._cb_scope[FR.SCOPE_PARAM].isChecked()
        )

    def _update_buttons(self) -> None:
        self._ed_find.setPlaceholderText(
            "Leave blank to list matching Genies"
            if self._filter_list.conditions and self._cb_scope[FR.SCOPE_PARAM].isChecked()
            else "Text to find (not case-sensitive)"
        )
        has_text = bool(self._ed_find.text())
        has_scope = any(cb.isChecked() for cb in self._cb_scope.values())
        from ..style.theme import enable, mark_invalid

        problem = self._filter_problem()
        ok = has_text and has_scope and not problem
        why = (
            "Type the text to find."
            if not has_text
            else "Tick something under Options > Search in."
            if not has_scope
            else "%s. Correct it first." % problem
        )
        bad = template_problem(self._ed_repl.text())
        mark_invalid(self._ed_repl, bad)
        for b in (self._b_all, self._b_next):
            enable(b, ok or (self._conditions_only() and not problem), problem or why)
        for b in (self._b_rep, self._b_repall):
            enable(b, ok and not bad, why if not ok else "Replace with: %s. Correct it first." % bad)
        hit = self.current_hit()
        shown = hit is not None and not isinstance(hit, TableHit)
        self._b_goto.setEnabled(shown)
        self._b_props.setEnabled(shown)

    # -- searching ----------------------------------------------------------------
    def _run(self) -> bool:
        """Search again when the list is out of date. True when it did."""
        self._refresh.stop()  # (this search is the one it waited for)
        bad = self._filter_problem()
        if bad:
            self._helper.say("%s. Correct it to search." % bad, failed=True, log=False)
            return False
        docs = self._targets()
        key = self._search_key(docs)
        if key == self._key:
            return False
        opts = key[0]
        hits = []
        with wait_cursor():
            for d in docs:
                try:
                    hits.extend(FR.find_hits(d, opts))
                except Exception as exc:  # noqa: BLE001 -- one page must not stop the others
                    _note_exc("find_dialog._run", page=page_name(d))
                    self._helper.say("%s could not be searched: %s" % (page_name(d), exc), failed=True)
        self._hits = hits
        self._changes = None
        self._show_columns()
        self._key = key
        self._following = True
        if self._rb_project.isChecked():
            if self._closed_search_key() == self._closed_key and not self._helper.running():
                self._hits = hits + self._closed  # (the closed pages' rows still hold)
            elif self._start_closed():
                return True  # (listed with the closed pages' rows from the index)
        self._fill()
        return True

    def _fill(self) -> None:
        self._fill_rows()
        self._say_found()

    def _fill_rows(self) -> None:
        self._sync_list_note()
        self._list.blockSignals(True)
        try:
            self._forget_rows()
            self._list.clear()
            grey = dim_colour()
            labels = {}
            projects: dict = {}
            folders = {}
            # (the rows go in at once: one by one, each would make the column fit read its
            # setting and queue a fit)
            items = []
            for n, h in enumerate(self._hits):
                if isinstance(h, ClosedHit):
                    obj = h.object
                elif h.po is None:
                    obj = "Page"
                else:
                    k = (id(h.doc), h.index)
                    if k not in labels:
                        labels[k] = object_label(h.doc, h.index)
                    obj = labels[k]
                fld = h.label
                if h.params and h.kind != FR.K_PARAM:
                    fld += " (genie parameter %s)" % ", ".join(h.params)
                closed = isinstance(h, ClosedHit)
                pname = self._page_text(h)
                path = h.path if closed else (getattr(h.doc, "path", "") or "")
                if path not in folders:
                    folder = os.path.dirname(os.path.abspath(path)) if path else ""
                    folders[path] = (folder, project_label(folder, projects) if folder else "")
                folder, proj = folders[path]
                # (the text and its marks: _update_marks)
                item = QtWidgets.QTreeWidgetItem([pname, proj, obj, fld, "", ""])
                if h.matched_inputs:
                    item.setText(MATCHED_INPUTS, h.matched_inputs)
                    item.setToolTip(MATCHED_INPUTS, h.matched_inputs)
                if closed:
                    item.setToolTip(0, h.path)
                if path:
                    item.setToolTip(PROJECT, folder)
                item.setData(0, QtCore.Qt.UserRole, n)
                tip = str(h.value)
                if h.reason:
                    for c in range(TEXT + 1):
                        item.setForeground(c, grey)
                    tip = "Cannot be replaced: " + h.reason
                elif h.params and h.kind != FR.K_PARAM:
                    tip = "Replacing it changes genie parameter %s." % ", ".join(h.params)
                for c in range(TEXT + 1):
                    if c == PROJECT or (c == 0 and closed):
                        continue  # (their own tips: the folder, the page's file)
                    item.setToolTip(c, tip)
                items.append(item)
                if not h.reason:
                    self._preview_rows.append((item, h))
            self._mark_rows(zip(items, self._hits))
            self._list.setColumnHidden(
                MATCHED_INPUTS, not self._filter_list.conditions or self._conditions_only()
            )
            self._list.addTopLevelItems(items)
            # one page: its name and project go in the status line, Text and Becomes get the
            # width; one project: it stands above the list
            self._names.set_names(0, {i.text(0) for i in items})
            tables = any(isinstance(h, TableHit) for h in self._hits)
            one = self._changes is None and self._pages_listed() == 1 and not tables
            self._list.setColumnHidden(0, one)
            several = len({folder for folder, _name in folders.values()}) > 1
            with_includes = self._rb_project.isChecked() and self._cb_includes.isChecked()
            self._list.setColumnHidden(PROJECT, one or not (several or with_includes))
            from ..tables import refit

            refit(self._list)
        finally:
            self._list.blockSignals(False)
        self._pos = -1
        self._update_buttons()

    def _pages_listed(self) -> int:
        found = (h for h in self._hits if not isinstance(h, TableHit))
        return len({h.path if isinstance(h, ClosedHit) else id(h.doc) for h in found})

    def _page_text(self, h) -> str:
        """The Page column of row ``h``: a closed page says so; of what a Replace All did, the
        page not saved yet has its tab's mark."""
        if self._changes is None:
            if not isinstance(h, ClosedHit):
                return page_name(h.doc)
            return h.page if isinstance(h, TableHit) else "%s (closed)" % h.page
        if isinstance(h, ClosedHit):
            return h.page
        return page_name(h.doc) + (" •" if h.doc.dirty else "")

    def _say_found(self) -> None:
        """The status line of a search's list."""
        found = [h for h in self._hits if not isinstance(h, TableHit)]
        n = len(found)
        ro = sum(1 for h in found if h.reason)
        beside = self._beside(self._hits)
        if self._helper.running():
            msg = "%d match%s on the open pages; searching the closed pages…" % (n, "" if n == 1 else "es")
            self._helper.say(msg)
        elif self._conditions_only():
            self._helper.say(
                ("%d matching Genie%s. %s" % (n, "" if n == 1 else "s", self._closed_note)).strip()
            )
        elif not self._ed_find.text():
            self._helper.say("")
        elif not n:
            where = " on the pages" if beside else ""
            said = "'%s' was not found%s. %s%s" % (self._ed_find.text(), where, beside, self._closed_note)
            self._helper.say(said.strip())
        else:
            pages = self._pages_listed()
            msg = "%d match%s" % (n, "" if n == 1 else "es")
            if pages > 1:
                msg += " on %d pages" % pages
            else:
                msg += " on %s" % self._list.topLevelItem(0).text(0)
                if self._list.topLevelItem(0).text(PROJECT):
                    msg += " (project %s)" % self._list.topLevelItem(0).text(PROJECT)
            closed = len({h.path for h in found if isinstance(h, ClosedHit)})
            if closed and pages > 1:
                msg += " (%d closed)" % closed
            if ro:
                msg += "; %d cannot be replaced (grey rows)" % ro
            self._helper.say(("%s. %s%s" % (msg, beside, self._closed_note)).strip())

    @staticmethod
    def _beside(hits, lead: str = "Also") -> str:
        """The uses among ``hits`` that are not on a page, as a sentence and a space."""
        from ...features import table_uses as TU

        text = TU.counted([h for h in hits if isinstance(h, TableHit)])
        return "%s %s. " % (lead, text) if text else ""

    def becomes_parts(self, h, opts=None):
        """:meth:`_becomes` without its reason."""
        return self._becomes(h, opts)[0]

    def _becomes(self, h, opts=None) -> tuple:
        """(parts, why there are none when its template cannot be filled in): what hit ``h``'s field turns into with the Replace with text, with what it takes
        out and puts in (:func:`FR.replaced_parts`); None for a row that cannot be replaced,
        or when nothing is typed. ``opts`` = :meth:`options` when the caller has them (a row
        each)."""
        if h.reason or not (self._replace_mode or self._changes):
            return None, ""
        repl = self._ed_repl.text()
        if self._changes is not None:
            opts, repl = self._changes
        elif not repl and not self._ed_find.text():
            return None, ""
        try:
            opts = opts if opts is not None else self.options(True)
            return FR.replaced_field(str(h.value), opts, repl, h.context, points=True), ""
        except FT.TemplateError as e:
            # (one still being typed: the box says what is wrong with it)
            why = str(e)
            return None, "" if FT.problem(repl) else "Not changed: %s" % (why[:1].lower() + why[1:])
        except Exception:  # noqa: BLE001  # swallow-ok: a preview only; Replace reports its own error
            return None, ""

    def becomes(self, h, opts=None) -> str:
        """What hit ``h``'s field turns into ('' when :meth:`becomes_parts` has nothing)."""
        parts = self.becomes_parts(h, opts)
        return parts[0] if parts is not None else ""

    def _replacement_typed(self, _text: str) -> None:
        self._update_marks()
        self._update_buttons()

    def _update_marks(self) -> None:
        """The listed rows follow the options and the replacement; of a long list those in
        view first."""
        self._marks_from = 0
        if len(self._preview_rows) > MARK_SLICE:
            self._mark_rows(self._rows_in_view())
            self._marks_timer.start(0)
        elif self._preview_rows:
            self._mark_rows(self._preview_rows)

    def _mark_slice(self) -> None:
        rows = self._preview_rows[self._marks_from : self._marks_from + MARK_SLICE]
        self._marks_from += len(rows)
        if self._marks_from >= len(self._preview_rows):
            self._marks_timer.stop()
        self._mark_rows(rows)

    def _forget_rows(self) -> None:
        self._marks_timer.stop()
        self._preview_rows.clear()

    def _rows_in_view(self) -> list:
        rows, bottom = [], self._list.viewport().height()
        item = self._list.itemAt(QtCore.QPoint(1, 1))
        while item is not None and self._list.visualItemRect(item).top() < bottom:
            rows.append((item, self._hits[item.data(0, QtCore.Qt.UserRole)]))
            item = self._list.itemBelow(item)
        return rows

    def _mark_rows(self, rows) -> None:
        from . import find_marks as FM

        replace = not self._list.isColumnHidden(BECOMES)
        opts, repl = self._changes or (self.options(replace), self._ed_repl.text())
        grey = QtGui.QBrush(dim_colour())
        for item, h in rows:
            value = str(h.value)
            parts, why = self._becomes(h, opts) if replace else (None, "")
            if parts is not None:
                full, gone, put = parts
                text, spans = FM.shown(value, gone)
                marks = (FM.GONE, spans)
                after, after_spans = FM.shown(full, put)
                item.setText(BECOMES, after)
                item.setData(BECOMES, FM.MARKS_ROLE, (FM.PUT, after_spans))
                item.setToolTip(BECOMES, full)
            else:
                try:
                    here = FR.filled(opts, h.context)
                    found = FR.found_spans(value, here) if here is not None else []
                except Exception:  # noqa: BLE001  # swallow-ok: marks only; the row stands without them
                    found = []
                text, spans = FM.shown(value, found)
                marks = (FM.MATCH, spans)
                if replace:
                    item.setText(BECOMES, why)
                    item.setForeground(BECOMES, grey if why else QtGui.QBrush())
                    item.setData(BECOMES, FM.MARKS_ROLE, None)
                    item.setToolTip(BECOMES, h.reason or why or (FR.NO_TAG % repl if repl else ""))
            if item.text(TEXT) != text:
                item.setText(TEXT, text)
            item.setData(TEXT, FM.MARKS_ROLE, marks)

    def find_all(self) -> list:
        """List every match (the Find All button); returns the hits. The closed pages are read
        again as far as Find's index does not hold them as they are now (one changed, or not
        read in full last time)."""
        self._key = None
        if not self._replacing:
            self._closed_key = None
        self._run()
        return list(self._hits)

    def hits(self) -> list:
        """The listed hits (tests / scripting)."""
        return list(self._hits)

    def current_hit(self):
        """The selected row's hit; None while the list waits to follow changed options (its
        rows stand for the old ones)."""
        if self._refresh.isActive() or self._index_read is not None:
            return None
        item = self._list.currentItem()
        if item is None:
            return None
        n = item.data(0, QtCore.Qt.UserRole)
        return self._hits[n] if isinstance(n, int) and 0 <= n < len(self._hits) else None

    def _order(self, h, docs=None) -> tuple:
        if isinstance(h, ClosedHit):
            docs = self._targets() if docs is None else docs
            return len(docs) + h.rank, h.index
        idx = FR.resolve_hit(h.doc, h) if h.po is not None else -1
        return self._rank(h.doc, docs), -1 if idx is None else idx

    def _ref_order(self, docs) -> tuple:
        """Where the object of the last hit shown sits (page rank, index; its
        stored index when the record is gone)."""
        doc, po, idx = self._last
        if po is None:
            return self._rank(doc, docs), -1
        i = FR.resolve_hit(doc, FR.Hit(doc, po, idx, "", "", "", "", ""))
        return self._rank(doc, docs), idx if i is None else i

    def find_next(self, backward: bool | None = None) -> None:
        """Go to the next match (Find Next): from the current row, or -- when
        the page changed since the list was made -- from the last object
        shown, in the chosen direction; wraps at the end."""
        if not self._ed_find.text() and not self._conditions_only():
            self._helper.say("Type the text to find.")
            return
        if backward is None:
            backward = self._rb_back.isChecked()
        fresh = self._run()
        if not self._hits:
            self._cursor = -1
            if self._helper.running():
                # (the closed pages' rows come later: go to the first then)
                self._after_search = lambda b=backward: self.find_next(b)
            return
        n = len(self._hits)
        if fresh or self._pos < 0:
            pos = self._start_pos(backward)
        else:
            pos = self._pos + (-1 if backward else 1)
        if not all(isinstance(h, TableHit) for h in self._hits):
            while isinstance(self._hits[pos % n], TableHit):
                pos += -1 if backward else 1
        wrapped = pos < 0 or pos >= n
        if not self._go(pos % n):
            return
        if wrapped and n > 1:
            self._helper.say(
                "Search wrapped to the %s. %s" % ("end" if backward else "start", self._row_status())
            )

    def _start_pos(self, backward: bool) -> int:
        """Where Find Next starts in a new list: after (before) the object
        of the last hit shown."""
        if self._last is None:
            return len(self._hits) - 1 if backward else 0
        docs = self._targets()
        ref_order = self._ref_order(docs)
        orders = [self._order(h, docs) for h in self._hits]
        if backward:
            cands = [k for k, o in enumerate(orders) if o < ref_order]
            return cands[-1] if cands else -1
        cands = [k for k, o in enumerate(orders) if o > ref_order]
        return cands[0] if cands else len(self._hits)

    def _start_at_or_after(self, skip=None, genie=None) -> int:
        """The first row at or after the last hit shown."""
        if self._last is None:
            return 0
        docs = self._targets()
        ref_order = self._ref_order(docs)
        for k, h in enumerate(self._hits):
            o = self._order(h, docs)
            if o < ref_order:
                continue
            if o == ref_order and skip is not None and (h.kind, h.key.upper()) == skip:
                continue
            if genie is not None and h.doc is self._last[0] and h.via_genie:
                if h.kind == FR.K_PARAM:
                    names = {h.key.lower()}
                else:
                    names = {n.lower() for n in h.params}
                g = FR.resolve_hit(h.doc, FR.Hit(h.doc, h.genie_po, h.genie, "", "", "", "", ""))
                if g == genie[0] and names <= genie[1]:
                    continue
            return k
        return len(self._hits)

    def _row_status(self) -> str:
        h = self.current_hit()
        if h is None:
            return ""
        s = "Match %d of %d." % (self._pos + 1, len(self._hits))
        if h.reason:
            s += " This one cannot be replaced: " + h.reason
        return s

    def _go(self, pos: int) -> bool:
        """Select row ``pos`` and show its object; False when it could not be shown (the
        status line says why)."""
        item = self._list.topLevelItem(pos)
        if item is None:
            return False
        self._list.setCurrentItem(item)  # -> _on_row
        self._list.scrollToItem(item)
        if not self.go_to():
            return False
        self._helper.say(self._row_status())
        return True

    def _on_row(self, item, _prev) -> None:
        if item is not None:
            n = item.data(0, QtCore.Qt.UserRole)
            if isinstance(n, int):
                self._pos = self._list.indexOfTopLevelItem(item)
        self._update_buttons()

    def go_to(self) -> bool:
        """Show the selected row's object on its page (Go To); False when it could not be
        shown (the status line says why)."""
        h = self.current_hit()
        if h is None:
            return False
        if isinstance(h, ClosedHit):
            h = self._live_hit(h)
            if h is None:
                self._helper.say(getattr(self, "_live_why", ""), failed=True, log=False)
                return False
        if h.po is None:
            self._last = (h.doc, None, -1)
            self._cursor = -1
            self.found.emit(h.doc, -1)
            return True
        i = FR.resolve_hit(h.doc, h)
        if i is None:
            self._helper.say("That object is no longer on the page. Click Find All to search again.")
            return False
        self._last = (h.doc, h.po, i)
        self._cursor = i
        self.found.emit(h.doc, i)
        return True

    def open_properties(self) -> None:
        h = self.current_hit()
        if h is None:
            return
        if isinstance(h, ClosedHit):
            h = self._live_hit(h)
            if h is None:
                self._helper.say(getattr(self, "_live_why", ""))
                return
        i = FR.resolve_hit(h.doc, h) if h.po is not None else -1
        if h.po is not None and i is None:
            self._helper.say("That object is no longer on the page. Click Find All to search again.")
            return
        self.propertiesRequested.emit(h.doc, -1 if i is None else i, h)

    # -- replacing ----------------------------------------------------------------
    def _report(self, rep: FR.ReplaceReport, what: str, closed: int = 0) -> str:
        """What ``rep`` did (``closed``: the closed pages changed)."""
        parts = []
        if rep.replaced:
            pages = len(rep.docs) + closed
            parts.append(
                "%s: %d field%s changed%s."
                % (
                    what,
                    rep.replaced,
                    "" if rep.replaced == 1 else "s",
                    " on %d pages" % pages if pages > 1 else "",
                )
            )
            if rep.parameters:
                # (a genie member's match changes its genie's parameter: every
                # object of the genie that uses it follows)
                n = rep.parameters
                if n == rep.replaced:
                    parts.append("It is a genie parameter." if n == 1 else "All are genie parameters.")
                else:
                    parts.append("%d of them %s genie parameters." % (n, "is" if n == 1 else "are"))
        else:
            parts.append("%s: nothing was changed." % what)
        if rep.read_only:
            parts.append(
                "%d field%s cannot be replaced (grey rows)."
                % (rep.read_only, "" if rep.read_only == 1 else "s")
            )
        if rep.gone:
            parts.append("%s no longer held the text." % (plural(rep.gone, "field")))
        parts.extend(rep.problems[:3])
        if len(rep.problems) > 3:
            parts.append("And %s." % plural(len(rep.problems) - 3, "more problem"))
        parts.extend(rep.notes[:3])
        return " ".join(parts)

    def replace_one(self) -> None:
        """Replace the text in the selected row's field (Replace), then go to
        the next match. With no row selected it finds the next one first."""
        if not self._ed_find.text():
            self._helper.say("Type the text to find.")
            return
        self._run()
        h = self.current_hit()
        if h is None:
            self.find_next()
            return
        if isinstance(h, ClosedHit):
            if h.reason:
                self._helper.say("This field cannot be replaced: " + h.reason)
                return
            h = self._live_hit(h)
            if h is None:
                self._helper.say(getattr(self, "_live_why", ""))
                return
        if h.reason:
            self._helper.say("This field cannot be replaced: " + h.reason)
            if len(self._hits) > 1:
                self._go((self._pos + 1) % len(self._hits))
            return
        with wait_cursor():
            rep = FR.replace_hits(h.doc, [h], self.options(True), self._ed_repl.text(), label="replace")
        if rep.docs:
            self.replaced.emit(list(rep.docs))
        msg = self._report(rep, "Replace")
        i = FR.resolve_hit(h.doc, h)
        self._last = (h.doc, h.po, h.index if i is None else i)
        genie = None
        if h.via_genie and h.genie is not None:
            # (a re-composition makes new records at the same places)
            g = FR.resolve_hit(h.doc, FR.Hit(h.doc, h.genie_po, h.genie, "", "", "", "", ""))
            names = [h.key] if h.kind == FR.K_PARAM else list(h.params)
            genie = (h.genie if g is None else g, {n.lower() for n in names})
        self._key = None
        self._run()
        if self._hits:
            pos = self._start_at_or_after(skip=(h.kind, h.key.upper()), genie=genie)
            self._go(pos % len(self._hits))
        self._helper.say(msg + (" " + self._row_status() if self._hits else ""))

    def replace_all(self) -> None:
        """Replace the text in every field it is found in (Replace All): one
        undo step per page."""
        if not self._ed_find.text():
            self._helper.say("Type the text to find.")
            return
        if bad := self._filter_problem():
            self._helper.say("%s. Correct it to replace." % bad, failed=True, log=False)
            return
        docs = self._targets()
        opts = self.options(True)
        repl = self._ed_repl.text()
        if self._rb_project.isChecked() and not self._replace_closed_first(opts, repl, docs):
            return
        with wait_cursor():
            rep = FR.replace_all(docs, opts, repl, label="replace all")
        if rep.docs:
            self.replaced.emit(list(rep.docs))
        self._remember_replace(rep.steps, "", [])
        self._list_changes(rep.rows, opts, repl)
        self._helper.say(" ".join([self._report(rep, "Replace All")] + self._unsaved_note(rep)))
        self._last_report = rep
        if rep.docs:
            # (told over the page too, with Undo of the page shown)
            from ..notify import editor_window, notify, undo_action

            win = editor_window(self)
            if win is not None:
                acts = [undo_action(win)] if getattr(win, "doc", None) in list(rep.docs) else []
                notify(
                    win,
                    self._report(rep, "Replace All"),
                    "success",
                    actions=acts,
                    toast=True,
                    key="edit:replace",
                )

    def _list_changes(self, rows: list, opts, repl: str) -> None:
        """List what a Replace All (``opts``, ``repl``) did: ``rows``, the fields it changed and
        the ones it left, each with its text before."""
        self._changes = (opts, repl)
        self._following = False
        self._key = self._closed_key = None
        self._closed = []
        self._set_closed_note("")
        self._hits = list(rows)
        self._show_columns()
        self._fill_rows()

    @staticmethod
    def _unsaved_note(rep: FR.ReplaceReport) -> list:
        n = sum(1 for d in rep.docs if d.dirty)
        if not n:
            return []
        return [
            "%s." % ("The open page is not saved yet" if n == 1 else "%d open pages are not saved yet" % n)
        ]

    def pages_saved(self) -> None:
        """A page was saved: the changes listed no longer mark it as not saved."""
        if self._changes is None:
            return
        for n, h in enumerate(self._hits):
            self._list.topLevelItem(n).setText(0, self._page_text(h))
        self._names.set_names(0, {self._list.topLevelItem(n).text(0) for n in range(len(self._hits))})

    def _replace_closed_first(self, opts, repl: str, docs: list) -> bool:
        """Replace All with 'All pages of the project': the closed pages first, in the
        background (asked first; each changed page backed up and saved); the open pages
        ``docs`` follow when it is done, with the same ``opts`` and ``repl``. False = not now
        (cancelled, or it runs)."""
        if self._helper.running():
            self._helper.say(
                "Wait until Replace All is done."
                if self._replacing
                else "Wait until the closed pages have been searched."
            )
            return False
        if self._another_run("Replace in the closed pages"):
            return False
        folders = self.project_folders()
        closed = {h.path for h in self._closed if not isinstance(h, TableHit)}
        if self._closed_search_key() == self._closed_key:
            self._run()
            if all(h.reason for h in self._hits if not isinstance(h, TableHit)):
                self._say_found()  # (nothing to replace: nothing to ask)
                return False
        from ..messages import confirm

        if not confirm(
            self,
            "Replace All",
            (
                "Replace in every page of %s%s? The closed pages%s are saved, each backed up first. Undo "
                "Replace All puts them back."
            )
            % (
                self._cb_project.currentText(),
                " and the projects it includes" if self._cb_includes.isChecked() else "",
                " (%d with matches)" % len(closed) if closed else "",
            ),
            "Replace All",
            safe_default=False,
        ):
            return False
        from ...workers import find_worker as FW
        from ...infra import backups
        from ...infra.paths import data_dir
        from ..jobs.helper_job import HelperJob
        from ..jobs.helper_job import builder_open_pages

        self._stop_inputs()
        in_builder = builder_open_pages()
        self._backup_folder = backups.new_folder("replace")
        self._b_backup.setVisible(False)
        self._helper.show_log(False)
        req = {
            "format": FW.FORMAT,
            "mode": "replace",
            "projects": folders,
            "skip": self._open_paths(),
            "options": FW.options_to_json(opts),
            "replacement": repl,
            "builder_open": in_builder,
            "backup": self._backup_folder,
        }
        job = HelperJob(
            self,
            FW.command,
            req,
            data_dir("find"),
            skip_paths=self._open_paths,
            label="Replace All in closed pages",
            writes="Replace All",
        )
        self._job_stats = RunStats()
        self._job_stats.begin_phase("replace", len(closed))
        # (what was confirmed: the open pages of the project now, the text typed now)
        plan = {
            "opts": opts,
            "repl": repl,
            "docs": list(docs),
            "backup": self._backup_folder,
        }
        self._helper.stop_button.setToolTip(
            "Stop replacing in the closed pages. Undo Replace All puts back the pages saved so far."
        )
        self._replacing = True
        self._replace_stopped = False
        if not self._helper.run(
            job,
            finished=lambda res: self._replaced_closed(res, plan),
            failed="The closed pages could not be changed.",
            progress=lambda i, n, name: self._job_line(
                "Replacing in the closed pages: %d of %d (%s)…" % (i + 1, n, name), i, n
            ),
        ):
            self._replace_ended()
            self._helper.show_log(True)
        return False

    def _another_run(self, what: str) -> bool:
        """A run that reads or writes the project's pages goes on: said, and ``what`` waits."""
        from ..jobs.update_run import UpdatePagesRun

        why = UpdatePagesRun.busy_text(what)
        if why:
            self._helper.say(why, failed=True, log=False)
        return bool(why)

    #: a Replace All of the closed pages runs (its job is never dropped for a new search)
    _replacing = False
    #: Stop was asked during it (or the window closed): the open pages are left as they are
    _replace_stopped = False

    def _stop_asked(self) -> None:
        if self._replacing:
            self._replace_stopped = True

    def _replace_ended(self) -> None:
        self._replacing = False
        self._helper.stop_button.setToolTip(self.STOP_SEARCH_TIP)

    def _replaced_closed(self, res: dict, plan: dict) -> None:
        self._replace_ended()
        upd = list(res.get("updated") or [])
        saved = list(res.get("saved") or [])
        backup = plan["backup"] if upd else ""
        if res.get("error"):
            # (the pages saved before it failed can still be put back)
            self._remember_replace([], backup, saved)
            said = "Replace All in the closed pages failed: %s." % str(res["error"]).rstrip(".")
            if upd:
                self._key = self._closed_key = None  # (the list is of the pages before it)
                self._b_backup.setVisible(os.path.isdir(self._backup_folder))
                said += " Before that it saved %s, each backed up first. The open pages were not changed." % (
                    plural(len(upd), "closed page")
                )
            self._helper.say(said, failed=True)
            return
        stopped = bool(res.get("stopped") or self._replace_stopped)
        left, left_rows = [], []
        if stopped:
            rep = FR.ReplaceReport()
        else:
            docs, closed_since = self._open_and_closed_since(res, plan)
            with wait_cursor():
                rep = FR.replace_all(docs, plan["opts"], plan["repl"], label="replace all")
                left, left_rows = self._left_pages(closed_since, plan["opts"])
            if rep.docs:
                self.replaced.emit(list(rep.docs))
        self._remember_replace(rep.steps, backup, saved)
        closed = FR.ReplaceReport(
            replaced=int(res.get("replaced") or 0),
            parameters=int(res.get("parameters") or 0),
            read_only=int(res.get("read_only") or 0),
            problems=list(res.get("problems") or ()),
        )
        rep.add(closed)
        notes = []
        if upd:
            notes.append("Saved %s, each backed up first." % plural(len(upd), "closed page"))
            self._b_backup.setVisible(bool(self._backup_folder) and os.path.isdir(self._backup_folder))
        if res.get("failed"):
            notes.append("Could not change: %s." % "; ".join(res["failed"][:3]))
            self._helper.show_log(True)
        if res.get("open_in_builder"):
            notes.append("Left (open in the Graphics Builder): %s." % ", ".join(res["open_in_builder"]))
        if left:
            notes.append("Left (closed during the run): %s." % name_list(left, 8))
        if stopped:
            notes.append("Stopped before every closed page was done. The open pages were not changed.")
        self._last_report = rep
        rows = rep.rows + closed_hits(list(res.get("changes") or ()) + left_rows)
        beside = [TableHit(r, len(rows) + k) for k, r in enumerate(res.get("tables") or ())]
        rows += beside
        if beside:
            notes.append(self._beside(beside, "Not changed:").strip())
        if res.get("unread"):
            notes.append("Not searched: %s." % "; ".join(res["unread"][:3]))
        self._list_changes(rows, plan["opts"], plan["repl"])
        said = [self._report(rep, "Replace All", len(upd))] + self._unsaved_note(rep) + notes
        self._helper.say(" ".join(said))

    def _open_and_closed_since(self, res: dict, plan: dict) -> tuple:
        """The pages the run left to the editor: (the documents of those open now, the paths of
        those no longer open). They are the ones open when it started and any opened since."""
        try:
            live = list(self._documents() or [])
        except Exception:  # noqa: BLE001
            _note_exc("find_dialog._open_and_closed_since")
            live = []
        paths = [d.path for d in plan["docs"] if getattr(d, "path", "")]
        paths = {path_key(p): p for p in paths + list(res.get("skipped_open_paths") or ())}
        open_now = {path_key(d.path) for d in live if getattr(d, "path", "")}
        docs = [
            d
            for d in live
            if any(d is x for x in plan["docs"]) or (getattr(d, "path", "") and path_key(d.path) in paths)
        ]
        return docs, [p for k, p in paths.items() if k not in open_now]

    @staticmethod
    def _left_pages(paths: list, opts) -> tuple:
        """The pages of ``paths`` (closed during the run) that hold a text to replace: (their
        names, find_worker's rows of it)."""
        from ...workers import find_worker as FW

        names, rows = [], []
        may_hold = FR.PagePrefilter(opts)
        for p in paths:
            if not FR.page_allowed(opts, p):
                continue
            try:
                found = FW.search_page(p, opts, may_hold) or []
            except Exception:  # noqa: BLE001 -- not read: named all the same
                _note_exc("find_dialog._left_pages", page=p)
                names.append(FR.page_name_of(p))
                continue
            if any(not r["reason"] for r in found):
                names.append(FR.page_name_of(p))
                rows += [dict(r, reason=r["reason"] or "the page was closed during the run.") for r in found]
        return names, rows

    # -- one way back from a Replace All ------------------------------------------------
    def _remember_replace(self, steps, backup: str, saved: list) -> None:
        """What Undo Replace All reverses: each open page's replace step (``steps``: (document,
        the command the replace made), so a later edit there is never undone instead) and the
        closed pages saved after their backup in ``backup`` (``saved``: the worker's
        {"project", "page", "tag"} of each)."""
        steps = list(steps or ())
        saved = list(saved or ()) if backup else []
        self._undo_set = {"steps": steps, "backup": backup, "saved": saved} if steps or saved else None
        self._b_undo_all.setVisible(self._undo_set is not None)

    def undo_replace_all(self) -> None:
        """Undo Replace All: the open pages' replace step and the closed pages from the
        backup. A tab with a later change keeps it (its replace step is no longer the last:
        it is left, and said)."""
        u = self._undo_set
        if not u or (u["saved"] and self._another_run("Undo Replace All")):
            return
        undone, kept = [], []
        try:
            live = list(self._documents() or [])
        except Exception:  # noqa: BLE001
            _note_exc("find_dialog.undo_replace_all")
            live = []
        from .history_versions import is_version

        if is_version(self._current()):
            live.append(self._current())  # (Replace All on this page: a version shown)
        for doc, cmd in u["steps"]:
            if not any(doc is d for d in live):
                # (its tab was closed, or holds the page opened again: another document)
                kept.append(page_name(doc))
            elif doc._undo and doc._undo[-1] is cmd:
                doc.undo()
                undone.append(doc)
            else:
                kept.append(os.path.splitext(os.path.basename(getattr(doc, "path", "") or "page"))[0])
        restored, failed, back = [], [], set()
        if u["backup"] and u["saved"]:
            from ...io import updatepages
            from ..jobs.helper_job import builder_open_pages

            # (a page opened since is left: its tab could hold other changes; one saved since
            # is left by restore_backup)
            open_now = {path_key(p) for p in self._open_paths()}

            def is_open(s) -> bool:
                return path_key(os.path.join(s["project"], s["page"] + ".ctg")) in open_now

            todo = [s for s in u["saved"] if not is_open(s)]
            kept += [s["page"] for s in u["saved"] if is_open(s)]
            with wait_cursor():
                rr = updatepages.restore_backup(
                    u["backup"], builder_open=builder_open_pages(), libraries=False, saved=todo
                )
            restored, failed = rr.restored, rr.failed
            kept += rr.changed
            back = {
                path_key(os.path.join(s["project"], s["page"] + ".ctg"))
                for s in todo
                if s["page"] in restored
            }
        if undone:
            self.replaced.emit(undone)
        self._undo_set = None
        self._b_undo_all.setVisible(False)
        if self._changes is not None:
            # (the pages left as they are keep their rows)
            rows = [
                h
                for h in self._hits
                if not (
                    isinstance(h, TableHit) or path_key(h.path) in back
                    if isinstance(h, ClosedHit)
                    else any(h.doc is d for d in undone)
                )
            ]
            self._list_changes(rows, *self._changes)
        parts = [
            "Replace All undone in %d page%s."
            % (len(undone) + len(restored), "" if len(undone) + len(restored) == 1 else "s")
        ]
        if kept:
            parts.append("Not undone (changed or closed since, or open now): %s." % ", ".join(kept[:5]))
        if failed:
            parts.append("Could not put back: %s." % "; ".join(failed[:3]))
            self._helper.show_log(True)
        self._helper.say(" ".join(parts))

    # -- the Options section -------------------------------------------------------------
    def _show_options(self, on: bool) -> None:
        self._opt_box.setVisible(bool(on))
        self._opt_scroll.setVisible(bool(on))
        self._opt_toggle.setArrowType(QtCore.Qt.DownArrow if on else QtCore.Qt.RightArrow)
        app_settings().setValue("find/options_shown", bool(on))
        self._sync_options_text()
        if on and self.isVisible():
            self._fit_height()
            self._reveal_conditions()

    def showEvent(self, ev) -> None:  # noqa: N802 (Qt API)
        super().showEvent(ev)
        if self._opt_toggle.isChecked():
            self._fit_height()
            self._reveal_conditions()

    def _reveal_conditions(self) -> None:
        if self._filter_list.conditions:
            QtCore.QTimer.singleShot(0, self, self._scroll_to_conditions)

    def _scroll_to_conditions(self) -> None:
        if self._filter_list.conditions:
            self._opt_scroll.updateGeometry()
            self._fit_height()
            self._opt_scroll.ensureWidgetVisible(self._filter_list.add_condition_button, 0, _sp(2))

    def _fit_height(self) -> None:
        """Grow the window, within its screen, so the options don't squeeze the results."""
        self.layout().activate()
        want = self.layout().minimumSize().height()
        if self._opt_scroll.isVisible():
            want += self._opt_scroll.sizeHint().height() - self._opt_scroll.minimumSizeHint().height()
        screen = self.screen()
        if screen is not None:
            want = min(want, screen.availableGeometry().height() - _sp(5))
        if self.height() < want:
            self.resize(self.width(), want)

    def _sync_options_text(self) -> None:
        """'Options' and, closed, what differs from the defaults (so a match missing because
        of an option shows without opening them)."""
        if not hasattr(self, "_rb_match"):
            return
        off = [cb.text() for cb in self._cb_scope.values() if not cb.isChecked()]
        notes = []
        if off:
            notes.append("not in: %s" % ", ".join(t.replace("&", "") for t in off))
        if not self._cb_genies.isChecked():
            notes.append("not inside genies")
        if self._cb_template.isChecked():
            notes.append("inside the template")
        mode = next((m for m, rb in self._rb_match.items() if rb.isChecked()), FR.MATCH_PART)
        if mode != FR.MATCH_PART:
            notes.append(dict(_MATCH_LABELS).get(mode, "").replace("&", "").lower())
        if self._rb_back.isChecked():
            notes.append("backward")
        notes.extend(self._filter_list.summary())
        text = "Options"
        if notes and not self._opt_toggle.isChecked():
            text += ": " + "; ".join(notes)
        if self._filter_list.conditions and notes and not self._opt_toggle.isChecked():
            self._opt_toggle.setText(
                elided(
                    self._opt_toggle.fontMetrics(), text, QtCore.Qt.ElideRight, self.minimumWidth() - _sp(5)
                )
            )
            self._opt_toggle.setToolTip(text)
            return
        self._opt_toggle.setText(text)
        self._opt_toggle.setToolTip("Options that are not at their defaults")

    def done(self, r) -> None:
        self._stop_inputs()
        self._save_texts()  # (the next Find / Replace starts from them)
        # (a closed-pages search stops with the window; a Replace All stops, and what it saved
        # stays for Undo Replace All)
        if self._replacing:
            self._replace_stopped = True
        self._helper.close(wait=self._replacing)
        super().done(r)
