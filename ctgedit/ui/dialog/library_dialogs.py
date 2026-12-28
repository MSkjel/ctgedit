"""Library dialogs: Copy To / Save As, Hot Spot Location and Used By."""

from __future__ import annotations


from .. import pixmaps
from ..dialog_buttons import dialog_buttons

from ...infra.logsetup import note_exception as _note_exc

from ..names import name_list, plural


import os
from typing import Callable, Optional

from PySide6 import QtCore, QtGui, QtWidgets

from ..browser.thumbs import PREVIEW_SIZE, ROW_SIZE
from ..prefs.settings import app_settings
from ..style.theme import COLORS, DARK, note_label, px, set_primary

_PREVIEW = PREVIEW_SIZE
_ICON = ROW_SIZE
#: elements listed with a thumbnail (a bigger library lists names only)
_THUMB_LIMIT = 400


def _pixmap_from_summary(s, size: QtCore.QSize):
    rgba = s.thumbnail_rgba() if s is not None else None
    if not rgba:
        return None
    w, h, data = rgba
    img = QtGui.QImage(data, w, h, 4 * w, QtGui.QImage.Format_RGBA8888).copy()
    return QtGui.QPixmap.fromImage(pixmaps.fit(img, size, pixmaps.ratio(), 1.0))


def shipped_library(path: str) -> Optional[str]:
    """The Plant SCADA project a library file belongs to when it is one of
    the supplied ones (Include, System, SA_Include, ...), else None."""
    try:
        from ...format.template_place import shipped_project

        return shipped_project(path)
    except Exception:  # noqa: BLE001
        _note_exc("library_dialogs.shipped_library", path=path)
        return None


class CopyToLibraryDialog(QtWidgets.QDialog):
    """Pick a project, library and element name. ``exts``: the library kinds; with both genies
    and symbols the dialog asks which (the first is chosen)."""

    def __init__(
        self,
        start_dir: str,
        parent=None,
        exts=("ctl", "ctm"),
        library: str = "",
        element: str = "",
        title: str = "Copy to Library",
        name_advice=None,
        on_edit: Optional[Callable] = None,
        on_delete: Optional[Callable] = None,
        projects=(),
        super_genie: bool = False,
    ):
        super().__init__(parent)
        self.setWindowTitle(title)
        self._super_genie = super_genie  # the name is stored with '@SUPER', typed or not
        # ``name_advice(name) -> str``: a naming hint shown under the name
        # (a super genie: start it with '!')
        self._name_advice = name_advice
        self._on_edit = on_edit
        self._on_delete = on_delete
        self.edit_requested = None  # (lib_path, element) when Edit closed it
        # (UI guide section 9: a QVBoxLayout with the buttons last, under
        # the two columns)
        page = QtWidgets.QVBoxLayout(self)
        outer = QtWidgets.QHBoxLayout()
        page.addLayout(outer, 1)
        left = QtWidgets.QVBoxLayout()
        form = QtWidgets.QFormLayout()
        from ..segmented import SegmentedControl
        from .library_field import LibraryField

        self.kind = None
        if set(exts) == {"ctl", "ctm"}:
            self.kind = SegmentedControl(accessible_name="Kind")
            self.kind.add_segment("ctm", "Genie", tip="Keeps tags, commands and inputs")
            self.kind.add_segment("ctl", "Symbol", tip="A drawing")
            self.kind.set_current(exts[0], emit=False)
            self.kind.changed.connect(self._kind_picked)
            form.addRow("Kind:", self.kind)
            exts = exts[:1]
        #: the project and the library
        self.library = LibraryField(start_dir, exts, self, more_projects=projects)
        for label, w in self.library.rows():
            form.addRow(label, w)
        left.addLayout(form)
        from ..style.theme import empty_overlay, section_heading

        left.addWidget(section_heading("In this library"))
        self._list = QtWidgets.QListWidget()
        self._list.setIconSize(_ICON)
        self._list.setMinimumHeight(px(170))
        self._list.setToolTip("Click an element to replace it, double-click to edit it")
        self._list.setAccessibleName("Elements in this library")
        self._list.currentItemChanged.connect(self._picked)
        self._list.itemDoubleClicked.connect(lambda _it: self._edit())
        self._empty = empty_overlay(self._list, "")
        left.addWidget(self._list, 1)
        btns = QtWidgets.QHBoxLayout()
        self._btn_edit = QtWidgets.QPushButton("Edit")
        self._btn_edit.setToolTip("Open the selected element instead")
        self._btn_edit.clicked.connect(self._edit)
        self._btn_new = QtWidgets.QPushButton("New")
        self._btn_new.setToolTip("Type a name for a new element")
        self._btn_new.clicked.connect(self._new_name)
        self._btn_del = QtWidgets.QPushButton("Delete…")
        self._btn_del.setToolTip("Delete the selected element from its library")
        self._btn_del.clicked.connect(self._delete)
        for b in (self._btn_edit, self._btn_new, self._btn_del):
            b.setAutoDefault(False)
            btns.addWidget(b)
        btns.addStretch(1)
        left.addLayout(btns)
        name_form = QtWidgets.QFormLayout()
        self._ed_elem = QtWidgets.QLineEdit(element)
        self._ed_elem.setMaxLength(31)  # CtDraw's element names
        self._ed_elem.setPlaceholderText("Element name (at most 31 characters)")
        name_form.addRow("Name:", self._ed_elem)
        left.addLayout(name_form)
        self._hint = note_label("")
        self._hint.setTextFormat(QtCore.Qt.RichText)
        left.addWidget(self._hint)
        buttons = dialog_buttons(self)
        self._buttons = buttons
        outer.addLayout(left, 1)
        right = QtWidgets.QVBoxLayout()
        self._preview = QtWidgets.QLabel()
        self._preview.setFixedSize(_PREVIEW + QtCore.QSize(8, 8))
        self._preview.setAlignment(QtCore.Qt.AlignCenter)
        self._preview.setFrameShape(QtWidgets.QFrame.StyledPanel)
        right.addWidget(self._preview)
        self._chk_preview = QtWidgets.QCheckBox("Show preview")
        self._chk_preview.setChecked(app_settings().value("library/copy_preview", True, type=bool))
        self._chk_preview.toggled.connect(self._preview_toggled)
        right.addWidget(self._chk_preview)
        right.addStretch(1)
        outer.addLayout(right)
        page.addWidget(buttons)
        self.library.changed.connect(self._library_changed)
        self._ed_elem.textChanged.connect(self._update_hint)
        if library:
            self.library.set_library(library)
        self._preview_toggled(self._chk_preview.isChecked())
        self._library_changed()
        self._ed_elem.setFocus()

    def project_dir(self) -> str:
        return self.library.project_dir()

    def _library_path(self) -> str:
        return self.library.library_path()

    # -- the kind ------------------------------------------------------------------------
    def _kind_picked(self, ext: str) -> None:
        """The libraries listed are of the kind chosen; the name typed stays."""
        name, old = os.path.splitext(self.library.text())
        self._list_kind(ext, name if old.lower() in (".ctl", ".ctm") else self.library.text())

    def _list_kind(self, ext: str, text: str) -> None:
        self.library.set_exts((ext,))
        self.library.set_text(text)
        self._library_changed()

    # -- the element list --------------------------------------------------------------
    def _library_changed(self, _t=None) -> None:
        text = self.library.text()
        ext = os.path.splitext(text)[1].lower().lstrip(".")
        if self.kind is not None and ext in ("ctl", "ctm") and ext != self.kind.current():
            self.kind.set_current(ext, emit=False)  # (a library of the other kind typed)
            self._list_kind(ext, text)
            return
        self._fill_elements()
        self._update_hint()

    def _fill_elements(self) -> None:
        self._list.blockSignals(True)
        self._list.clear()
        lib = self._library_path()
        self._read_error = _library_read_problem(lib) if lib and os.path.exists(lib) else ""
        if lib and os.path.exists(lib) and not self._read_error:
            try:
                from ...format.pagesummary import read_element_summaries

                sums = read_element_summaries(lib)
            except Exception:  # noqa: BLE001
                _note_exc("library_dialogs._fill_elements", library=lib)
                sums = []
            for k, s in enumerate(sums):
                it = QtWidgets.QListWidgetItem(s.name)
                it.setData(QtCore.Qt.UserRole, s.name)
                if k < _THUMB_LIMIT:
                    pm = _pixmap_from_summary(s, _ICON)
                    if pm is not None:
                        it.setIcon(QtGui.QIcon(pm))
                    it.setData(QtCore.Qt.UserRole + 1, s)
                self._list.addItem(it)
        # (an empty library says so, rather than an empty list beside an empty preview)
        self._empty.set_text(
            "This library cannot be read."
            if self._read_error
            else "This library has no elements yet."
            if lib and os.path.exists(lib)
            else "Choose or type a library."
            if not lib
            else "A new library."
        )
        self._empty.refresh()
        self._list.blockSignals(False)
        self._sync_buttons()
        self._show_preview(None)

    def element_names(self) -> list:
        return [self._list.item(k).data(QtCore.Qt.UserRole) for k in range(self._list.count())]

    def select_element(self, name: str) -> bool:
        for k in range(self._list.count()):
            if str(self._list.item(k).data(QtCore.Qt.UserRole)).lower() == name.lower():
                self._list.setCurrentRow(k)
                return True
        return False

    def _current(self) -> Optional[str]:
        it = self._list.currentItem()
        if it is None:
            return None
        return str(it.data(QtCore.Qt.UserRole))

    def _picked(self, cur, _prev=None) -> None:
        if cur is None:
            self._show_preview(None)
        else:
            self._ed_elem.setText(str(cur.data(QtCore.Qt.UserRole)))
            self._show_preview(cur.data(QtCore.Qt.UserRole + 1))
        self._sync_buttons()

    def _sync_buttons(self) -> None:
        has = self._current() is not None
        self._btn_edit.setEnabled(has and self._on_edit is not None)
        self._btn_del.setEnabled(has and self._on_delete is not None)

    def _show_preview(self, summary) -> None:
        """An element's picture on the light well of the library cards (it is drawn for a
        light page); nothing to show: the panel's own surface with a note, never a bright
        empty rectangle."""
        from ..style.theme import fixed

        pm = _pixmap_from_summary(summary, _PREVIEW) if summary is not None else None
        if pm is not None:
            self._preview.setStyleSheet(
                "background:%s; color:%s;" % (fixed("well").name(), fixed("well_text").name())
            )
            self._preview.setPixmap(pm)
            return
        self._preview.setStyleSheet(
            "background:%s; color:%s; border:1px solid %s;"
            % (DARK["panel"], DARK["text_dim"], DARK["border"])
        )
        self._preview.setPixmap(QtGui.QPixmap())
        self._preview.setText("No preview" if summary is not None else "No element chosen")
        self._preview.setWordWrap(True)

    def _preview_toggled(self, on: bool) -> None:
        self._preview.setVisible(bool(on))
        app_settings().setValue("library/copy_preview", bool(on))

    def _edit(self) -> None:
        name = self._current()
        if name is None or self._on_edit is None:
            return
        self.edit_requested = (self._library_path(), name)
        self.reject()
        self._on_edit(*self.edit_requested)

    def _new_name(self) -> None:
        self._list.blockSignals(True)
        self._list.setCurrentRow(-1)
        self._list.clearSelection()
        self._list.blockSignals(False)
        self._sync_buttons()
        self._show_preview(None)
        self._ed_elem.clear()
        self._ed_elem.setFocus()

    def _delete(self) -> None:
        name = self._current()
        if name is None or self._on_delete is None:
            return
        if self._on_delete(self._library_path(), name):
            self._fill_elements()
            self._update_hint()

    # -- checks --------------------------------------------------------------------------
    def stored_name(self) -> str:
        """The name the element is stored under ('' = none typed)."""
        name = self._ed_elem.text().strip()
        if self._super_genie and name:
            from ...format.supergenie import element_name

            return element_name(name)
        return name

    def problem(self) -> str:
        """Why OK cannot close ('' = it can): no library / name, a name the
        library cannot store, a new library name CtDraw would refuse."""
        from ...format.element import check_element_name, check_library_name

        lib = self._library_path()
        name = self.stored_name()
        if not lib:
            return "Choose or type a library."
        if getattr(self, "_read_error", ""):
            return self._read_error
        if not os.path.exists(lib):
            err = check_library_name(os.path.splitext(os.path.basename(lib))[0])
            if err:
                return err
        return check_element_name(name)

    def _update_hint(self, _t=None) -> None:
        """The line above the buttons: what cannot be saved (OK disabled),
        what the save will do, warnings."""
        import html

        lib = self._library_path()
        name = self.stored_name()
        lines = []  # (text, colour role)
        why = self.problem()
        if why:
            # an empty field is a prompt, a wrong value (a bad library name
            # while the element name is still empty too) an error
            from ...format.element import check_element_name

            empty = not lib or (not name and why == check_element_name(""))
            lines.append((why if why.endswith(".") else why + ".", "text_dim" if empty else "danger"))
        if lib and not os.path.exists(lib) and not why:
            lines.append(("A new library will be created: %s" % lib, "text_dim"))
        replacing = False
        if lib and name and not why and os.path.exists(lib):
            if any(n.lower() == name.lower() for n in self.element_names()):
                replacing = True
                lines.append(
                    ("%s already exists in %s and will be replaced." % (name, os.path.basename(lib)), "warn")
                )
        proj = shipped_library(lib) if lib else None
        if proj:
            lines.append(
                (
                    "%s is supplied with Plant SCADA (project %s). A change there "
                    "reaches every project that includes it and is lost on a "
                    "reinstall." % (os.path.basename(lib), proj),
                    "warn",
                )
            )
        advice = self._name_advice(name) if self._name_advice is not None else ""
        if advice:
            lines.append((advice, "text_dim"))
        self._hint.setText(
            "<br>".join(
                "<span style='color:%s'>%s</span>"
                % (COLORS.get(role, COLORS["text_dim"]), html.escape(text, quote=False))
                for text, role in lines
            )
        )
        self._hint.setVisible(bool(lines))
        ok = self._buttons.button(QtWidgets.QDialogButtonBox.Ok)
        if ok is not None:
            ok.setEnabled(not why)
            # (a click on a listed element fills its name: the button then says it replaces,
            # not a plain OK after a browsing click)
            if ok.property("ctg_ok_text") is None:
                ok.setProperty("ctg_ok_text", ok.text())
            ok.setText("Replace" if replacing else str(ok.property("ctg_ok_text")))

    def accept(self) -> None:
        if self.problem():
            self._update_hint()
            return
        super().accept()

    def values(self):
        return self._library_path(), self.stored_name()


class HotSpotDialog(QtWidgets.QDialog):
    """Hot Spot Location (as in CtDraw): the X / Y position of the
    element's hot spot (the point a paste of the element lands on) in the
    element window's coordinates."""

    #: two spin boxes and three buttons: a fixed size (UI guide section 9)
    RESIZE = "none"

    def __init__(self, x: int, y: int, parent=None, extent=None):
        super().__init__(parent)
        self.setWindowTitle("Hot Spot Location")
        lay = QtWidgets.QVBoxLayout(self)
        intro = QtWidgets.QLabel("The point of the symbol that goes where you click to place it")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        form = QtWidgets.QFormLayout()
        from ..number_field import NumberField

        self._x = NumberField(lo=-32768, hi=32767, suffix=" px", value=int(x))
        self._y = NumberField(lo=-32768, hi=32767, suffix=" px", value=int(y))
        form.addRow("X position:", self._x)
        form.addRow("Y position:", self._y)
        lay.addLayout(form)
        if extent is not None:
            l, t, r, b = extent
            row = QtWidgets.QHBoxLayout()
            row.addWidget(QtWidgets.QLabel("Move to:"))
            for label, pt in (
                ("Top Left", (l, t)),
                ("Centre", ((l + r) // 2, (t + b) // 2)),
                ("Bottom Left", (l, b)),
            ):
                btn = QtWidgets.QPushButton(label)
                btn.setToolTip(
                    "Put the hot spot on the %s of the element's objects (%d, %d)"
                    % (label.lower(), pt[0], pt[1])
                )
                btn.clicked.connect(lambda _c=False, p=pt: self._put(p))
                row.addWidget(btn)
            row.addStretch(1)
            lay.addLayout(row)
        buttons = dialog_buttons(self)
        lay.addWidget(buttons)

    def _put(self, pt) -> None:
        self._x.setValue(int(pt[0]))
        self._y.setValue(int(pt[1]))

    def values(self):
        return self._x.value(), self._y.value()


class UsedByDialog(QtWidgets.QDialog):
    """Used By: every page and library element that uses an element, directly or through
    genies, and which need an update (io/genieusage). The one Used By window: modeless from
    the editor (Open, Update Out of Date…, Refresh), and from File > Open, where Open picks
    the page (``close_on_open``) and only pages open (``open_kinds``)."""

    RESIZE = "both"

    def __init__(
        self,
        lib_path: str,
        element: str,
        usage,
        parent=None,
        on_open: Optional[Callable] = None,
        on_update: Optional[Callable] = None,
        on_refresh: Optional[Callable] = None,
        note: str = "",
        close_on_open: bool = False,
        open_kinds=("page", "element"),
    ):
        super().__init__(parent)
        stem = os.path.splitext(os.path.basename(lib_path))[0]
        self.setWindowTitle("Used By - %s.%s" % (stem, element))
        self.setMinimumSize(px(560), px(360))
        self.lib_path, self.element = lib_path, element
        self._label = "%s.%s" % (stem, element)
        self._on_open, self._on_update, self._on_refresh = on_open, on_update, on_refresh
        self._close_on_open = bool(close_on_open)
        self._open_kinds = tuple(open_kinds)
        self.usage = None
        #: a library or page was written since its users were read (the editor marks it:
        #: LibraryCommands._follow_used_by_windows); set_usage clears it
        self.stale = False
        lay = QtWidgets.QVBoxLayout(self)
        self._head = QtWidgets.QLabel()
        self._head.setWordWrap(True)
        lay.addWidget(self._head)
        self._only_stale = QtWidgets.QCheckBox("Show only what needs an update")
        self._only_stale.toggled.connect(lambda _on: self._fill())
        lay.addWidget(self._only_stale)
        self._tree = QtWidgets.QTreeWidget()
        self._tree.setHeaderLabels(["Name", "Type", "Project", "Status", "Through"])
        from .lists import result_view
        from ..style.theme import empty_overlay

        result_view(self._tree, "UsedByDialog/users", flat=False)
        self._empty = empty_overlay(self._tree, "", when=self._nothing_shown)
        self._tree.itemDoubleClicked.connect(lambda _it, _c: self._open())
        self._tree.currentItemChanged.connect(lambda *_a: self._sync())
        lay.addWidget(self._tree, 1)
        self._note = note_label(note)
        self._note.setVisible(bool(note))
        lay.addWidget(self._note)
        # the library files that could not be read (whole): set_usage
        self._problems = note_label("", "warn")
        self._problems.setVisible(False)
        lay.addWidget(self._problems)
        self._btn_open = QtWidgets.QPushButton("Open")
        self._btn_open.setToolTip("Open the chosen page or library element")
        self._btn_open.clicked.connect(self._open)
        self._btn_update = QtWidgets.QPushButton("Update Out of Date…")
        self._btn_update.setToolTip("Save the genies that use it, then update the pages")
        self._btn_update.clicked.connect(self._update)
        self._btn_refresh = QtWidgets.QPushButton("Refresh")
        self._btn_refresh.setToolTip("Read what uses it again")
        self._btn_refresh.clicked.connect(self.refresh)
        from ..dialog_buttons import close_buttons

        buttons = close_buttons(self, extra=(self._btn_open, self._btn_update, self._btn_refresh))
        # (after the box took them: it shows its buttons)
        self._btn_update.setVisible(on_update is not None)
        self._btn_refresh.setVisible(on_refresh is not None)
        # (Enter opens the row, as a double-click does; focus on the others never takes it)
        for b in (self._btn_update, self._btn_refresh):
            b.setAutoDefault(False)
        set_primary(self._btn_open).setDefault(True)
        lay.addWidget(buttons)
        self.set_usage(usage)
        self._tree.setFocus(QtCore.Qt.OtherFocusReason)

    # -- contents -------------------------------------------------------------------------
    def set_usage(self, usage) -> None:
        self.usage = usage
        self.stale = False
        if usage is None or not usage.users:
            self._head.setText("")
        else:
            c = usage.counts()

            def n(k, one, many):
                return plural(c.get(k, 0), one, many)

            direct = c["direct_pages"] + c["direct_elements"]
            indirect = len(usage.users) - direct
            parts = ["%d directly" % direct]
            if indirect:
                parts.append("%d through other genies" % indirect)
            text = "%s is used by %s and %s (%s)." % (
                self._label,
                n("pages", "page", "pages"),
                n("elements", "library element", "library elements"),
                ", ".join(parts),
            )
            if c["out_of_date"]:
                text += " %d of them need an update." % c["out_of_date"]
            else:
                text += " All of them are up to date."
            self._head.setText(text)
        self._head.setVisible(bool(self._head.text()))
        self._problems.setText(self.problems_text(usage))
        self._problems.setVisible(bool(self._problems.text()))
        self._fill()

    def _nothing_shown(self) -> bool:
        return not any(self._tree.topLevelItem(k).childCount() for k in range(self._tree.topLevelItemCount()))

    @staticmethod
    def problems_text(usage) -> str:
        """The line under the list naming the library files that could not be read (whole),
        '<project>\\<file>' (the log says why); '' when there is none."""
        bad = list(getattr(usage, "unreadable", None) or ()) if usage is not None else []
        if not bad:
            return ""
        names = []
        for f, el in bad:
            p = os.path.normpath(os.path.abspath(f))
            n = os.path.join(os.path.basename(os.path.dirname(p)), os.path.basename(p))
            n += " (%s)" % el if el else ""
            if n not in names:
                names.append(n)
        return "Some library files could not be read in full: %s. Update skips them." % name_list(names)

    def _status_text(self, u) -> str:
        from ...io import genieusage as GU

        if u.status == GU.OUT_OF_DATE:
            return "Out of date"
        if u.status == GU.WAITING:
            below = None
            for lk in u.links:
                b = self.usage.of(lk.target) if self.usage is not None else None
                if b is not None and b.needs_update:
                    below = b
                    break
            return ("Out of date once %s is updated" % below.ref.label) if below else "Out of date"
        return "Up to date"

    def _fill(self) -> None:
        cur = self._current_user()
        cur_key = cur.ref.key if cur is not None else None
        self._tree.clear()
        usage = self.usage
        self._empty.set_text(
            "No page or genie of its project, or of the projects that include it, uses %s." % self._label
            if usage is None or not usage.users
            else "Nothing needs an update."
        )
        if usage is None:
            self._empty.refresh()
            self._sync()
            return
        only = self._only_stale.isChecked()
        from ..style.theme import color, dim_colour, font

        dim = QtGui.QBrush(dim_colour())
        warn = QtGui.QBrush(color("warn"))
        for title, users in (
            ("Uses it directly", usage.direct()),
            ("Uses it through other genies", usage.indirect()),
        ):
            rows = [u for u in users if u.needs_update or not only]
            if not rows:
                continue
            g = QtWidgets.QTreeWidgetItem(["%s (%d)" % (title, len(rows))])
            g.setFont(0, font("body_strong"))
            g.setFlags(g.flags() & ~QtCore.Qt.ItemIsSelectable)
            self._tree.addTopLevelItem(g)
            g.setFirstColumnSpanned(True)
            for u in sorted(rows, key=lambda u: (u.ref.kind != "element", u.ref.label.lower())):
                what = u.ref.what
                if u.ref.kind == "page" and u.registered is False:
                    what += " (not registered)"
                it = QtWidgets.QTreeWidgetItem(
                    [
                        u.ref.label,
                        what,
                        u.ref.project,
                        self._status_text(u),
                        " > ".join(r.label for r in reversed(u.via)),
                    ]
                )
                it.setData(0, QtCore.Qt.UserRole, u)
                if u.needs_update:
                    it.setForeground(3, warn)
                if u.shipped or getattr(u, "damaged", ""):
                    it.setToolTip(
                        0,
                        "Its library file could not be read whole: Update leaves it alone"
                        if getattr(u, "damaged", "")
                        else "In a library supplied with Plant SCADA: Update leaves it alone",
                    )
                    for col in range(5):
                        it.setForeground(col, dim)
                g.addChild(it)
                if cur_key is not None and u.ref.key == cur_key:
                    self._tree.setCurrentItem(it)
            g.setExpanded(True)
        self._empty.refresh()
        self._sync()

    def users(self) -> list:
        """(name, status, through) of the rows shown (tests)."""
        out = []
        for k in range(self._tree.topLevelItemCount()):
            g = self._tree.topLevelItem(k)
            for j in range(g.childCount()):
                it = g.child(j)
                out.append((it.text(0), it.text(3), it.text(4)))
        return out

    def _current_user(self):
        it = self._tree.currentItem() if hasattr(self, "_tree") else None
        return it.data(0, QtCore.Qt.UserRole) if it is not None else None

    @staticmethod
    def updatable(u) -> bool:
        """``u`` (a user) needs an update that Update Out of Date can make: not a page left
        because it is not registered in its project, as Update Pages leaves it, nor an
        element of a library supplied with Plant SCADA or of a file not read whole."""
        if not u.needs_update:
            return False
        if u.ref.kind == "page":
            return u.registered is not False
        return not (u.shipped or getattr(u, "damaged", ""))

    def _can_open(self, u) -> bool:
        return self._on_open is not None and u is not None and u.ref.kind in self._open_kinds

    def _sync(self) -> None:
        self._btn_open.setEnabled(self._can_open(self._current_user()))
        need = self.usage is not None and any(self.updatable(u) for u in self.usage.users)
        self._btn_update.setEnabled(self._on_update is not None and need)

    # -- actions ----------------------------------------------------------------------------
    def _open(self) -> None:
        u = self._current_user()
        if not self._can_open(u):
            return
        if self._close_on_open:
            self.accept()
        self._on_open(u.ref)

    def _update(self) -> None:
        """Update Out of Date: the users are read again first (``on_refresh``), so the
        update acts on what is out of date now, not on what was when the list was read.
        A read that is cancelled or fails updates nothing."""
        if self._on_update is None:
            return
        if self._on_refresh is not None:
            usage = self._on_refresh()
            if usage is None:
                return
            self.set_usage(usage)
        if self.usage is not None:
            self._on_update(self.usage)

    def refresh(self) -> None:
        """Read the users again (``on_refresh``: the editor window shows its progress
        window with Cancel; None = cancelled or not readable, the list stays)."""
        if self._on_refresh is None:
            return
        usage = self._on_refresh()
        if usage is not None:
            self.set_usage(usage)


def _library_read_problem(path: str) -> str:
    """Why the library file ``path`` cannot be read ('' = it can)."""
    from ...format.element import LibraryFile

    try:
        LibraryFile.open(path).element_names()
    except Exception as e:  # noqa: BLE001 -- swallow-ok: said in the dialog
        return "%s cannot be read as a library (%s). Choose another library" % (os.path.basename(path), e)
    return ""
