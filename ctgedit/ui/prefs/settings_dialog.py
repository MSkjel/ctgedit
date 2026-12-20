"""Tools > Settings: the rows of setting_rows.ROWS on their pages, applied as you edit.

One path for every row: its field shows the value the window reads (:meth:`SettingsDialog.
_row_stored`), a change marks the row and, after a short pause, :meth:`SettingsDialog._apply`
stores the rows that changed and runs what they need (their ``apply`` and the hooks of
settings_pages.register_apply). Close keeps the changes; Undo Last Change and Revert to
Opening Values put them back.
"""

from __future__ import annotations

import importlib
import os
from typing import Dict, List, Optional

from PySide6 import QtCore, QtGui, QtWidgets

from ...infra import logsetup
from ..style import theme
from .setting_rows import ROWS, PAGE_NOTES, SECTION_NOTES, SettingRow, resolve
from .settings import OPTION_DEFAULTS, SETTINGS_KEYS, VIEW_DEFAULTS, SettingsFileError, app_settings
from ..messages import warn

#: the pages with a help topic of their own
HELP_TOPICS = {"Ribbon": "settings#ribbon", "Simulate": "simulate#simulate-settings"}


def live_delay_ms() -> int:
    from .settings import SETTINGS_LIVE_DELAY_RANGE, whole

    return whole("ui/settings_live_delay_ms", SETTINGS_LIVE_DELAY_RANGE)


def _sim_names() -> Dict[str, str]:
    """Simulate option names by their setting key."""
    from ..simulate import options

    return {key: name for name, (key, _d) in options.OPTIONS.items()}


def declared_default(key: str):
    """The default ``key`` is declared with (None: none declared)."""
    if key.startswith("opt/") and key[4:] in OPTION_DEFAULTS:
        return OPTION_DEFAULTS[key[4:]]
    from ..style.theme import APPEARANCE_DEFAULTS
    from ..simulate import options

    for table in (VIEW_DEFAULTS, APPEARANCE_DEFAULTS, SETTINGS_KEYS):
        if key in table and table[key] is not None:
            return table[key]
    name = _sim_names().get(key)
    if name is not None:
        return options.OPTIONS[name][1]
    return None


def _stored(key: str, default):
    st = app_settings()
    try:
        if isinstance(default, bool):
            # (as option() reads it: only true / false / 1 / 0, else the default)
            from .settings import stored_bool

            return stored_bool(st.value(key, default), default)
        if isinstance(default, int):
            return int(str(st.value(key, default)).strip())
        if isinstance(default, float):
            return float(str(st.value(key, default)).strip())
        if isinstance(default, (list, tuple)):
            # (a list of one is read back as its text without type=list; an empty list is
            # a choice of its own)
            if not st.contains(key):
                return list(default)
            return [str(x) for x in (st.value(key, default, type=list) or [])]
        v = st.value(key, default)
        return default if v is None else v
    except TypeError, ValueError:  # swallow-ok: a garbled setting reads as its default
        return default


def _same(a, b) -> bool:
    if isinstance(a, dict) or isinstance(b, dict):
        a, b = a or {}, b or {}
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, bool) or isinstance(b, bool):

        def tb(x):
            return str(x).lower() in ("true", "1") if isinstance(x, str) else bool(x)

        return tb(a) == tb(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return str(a) == str(b)


def _each(wins, name: str, *args, **kw) -> None:
    """Call each window's method ``name`` (a window without it, or one being closed, is
    left out)."""
    for win in wins:
        fn = getattr(win, name, None)
        if callable(fn):
            try:
                fn(*args, **kw)
            except RuntimeError:  # swallow-ok: a window being closed
                continue


def _redraw_pages(win, current_done: bool) -> None:
    """``win``'s open pages drawn again after a drawing choice changed (its current page
    unless ``current_done``: the label mode just drew it)."""
    doc = getattr(win, "doc", None)
    if not current_done and doc is not None:
        try:
            doc._rerender_page()
        except Exception:  # noqa: BLE001 -- swallow-ok: as _set_label_mode, the page keeps its drawing
            pass
        win._refresh()
    for e in list(getattr(win, "_docs", ())):
        d = e.get("doc")
        if d is not None and d is not doc and hasattr(d, "_rerender_page"):
            try:
                d._rerender_page()
            except Exception:  # noqa: BLE001 -- swallow-ok: the page derives again when shown
                pass


def editor_windows(also=None) -> list:
    """The open editor windows, and ``also`` when it is one not listed yet."""
    from ..editor.canvas_options import editor_windows as wins

    return wins(also)


# --------------------------------------------------------------------------- the preview
class AppearancePreview(QtWidgets.QWidget):
    """The look the Appearance choices give: a ribbon row, a selected tree row, a field, a
    check box and a page corner with a selected rectangle. Drawn at 360 x 90 and scaled with
    the text size."""

    BASE = QtCore.QSize(360, 90)

    def __init__(self, dialog, parent=None):
        super().__init__(parent)
        self._dlg = dialog
        self.setAccessibleName("Preview of the appearance")
        self.setToolTip("How the window and the canvas look with the choices below")
        self._fit()

    def _scale(self) -> float:
        return max(1.0, QtGui.QFontMetrics(theme.font()).height() / 16.0)

    def _fit(self) -> None:
        s = self._scale()
        self.setFixedSize(round(self.BASE.width() * s), round(self.BASE.height() * s))

    def changeEvent(self, e):  # noqa: N802 -- Qt naming
        super().changeEvent(e)
        if e.type() in (QtCore.QEvent.FontChange, QtCore.QEvent.StyleChange):
            self._fit()

    def tokens(self) -> Dict[str, str]:
        """The colours the preview paints with now."""
        v = self._dlg.row_value
        scheme = v("ui/style/theme") or "dark"
        if scheme == "system":
            scheme = "light" if theme.windows_light_apps() else "dark"
        c = dict(theme.LIGHT if scheme == "light" else theme.DARK)
        acc = theme.accent_for(v("ui/accent") or "blue", scheme)
        c["accent"] = acc
        a, b = QtGui.QColor(acc), QtGui.QColor(c["bg"])

        def mix(t):
            return QtGui.QColor(
                round(b.red() + (a.red() - b.red()) * t),
                round(b.green() + (a.green() - b.green()) * t),
                round(b.blue() + (a.blue() - b.blue()) * t),
            ).name()

        c["selection"] = mix(0.45)
        c["checked"] = mix(0.18)
        sel = v("view/selection_colour")
        c["canvas_sel"] = acc if sel in (None, "accent") else str(sel)
        c["scheme"] = scheme
        return c

    def paintEvent(self, _e):  # noqa: N802 -- Qt naming
        c = self.tokens()
        v = self._dlg.row_value
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        s = self.width() / float(self.BASE.width())
        p.scale(s, s)
        W, H = self.BASE.width(), self.BASE.height()
        rs, rc = theme.radius("surface"), theme.radius("control")
        p.setPen(QtGui.QPen(QtGui.QColor(c["border"]), 1))
        p.setBrush(QtGui.QColor(c["bg"]))
        p.drawRoundedRect(QtCore.QRectF(0.5, 0.5, W - 1, H - 1), rs, rs)
        # the ribbon row
        p.fillRect(QtCore.QRectF(1, 1, 190, 26), QtGui.QColor(c["panel"]))
        for k in range(4):
            r = QtCore.QRectF(8 + k * 30, 5, 24, 18)
            if k == 1:
                p.setPen(QtGui.QPen(QtGui.QColor(c["accent"]), 1))
                p.setBrush(QtGui.QColor(c["checked"]))
                p.drawRoundedRect(r, rc, rc)
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(QtGui.QColor(c["text_dim"] if k != 1 else c["accent"]))
            p.drawRoundedRect(r.adjusted(7, 5, -7, -5), 1.5, 1.5)
        # a selected tree row and a plain one
        f = QtGui.QFont(self.font())
        f.setPixelSize(theme.TYPE["caption"][0])  # (the preview is drawn at 100 %)
        p.setFont(f)
        p.fillRect(QtCore.QRectF(6, 32, 180, 16), QtGui.QColor(c["selection"]))
        p.setPen(QtGui.QColor(c["on_selection"]))
        p.drawText(QtCore.QRectF(12, 32, 170, 16), QtCore.Qt.AlignVCenter, "Tank 1")
        p.setPen(QtGui.QColor(c["text"]))
        p.drawText(QtCore.QRectF(12, 48, 170, 14), QtCore.Qt.AlignVCenter, "Pump 2")
        # a field and a check box
        p.setPen(QtGui.QPen(QtGui.QColor(c["border"]), 1))
        p.setBrush(QtGui.QColor(c["bg"] if c["scheme"] != "light" else c["card"]))
        p.drawRoundedRect(QtCore.QRectF(8, 66, 100, 18), rc, rc)
        p.setPen(QtGui.QColor(c["text"]))
        p.drawText(QtCore.QRectF(14, 66, 90, 18), QtCore.Qt.AlignVCenter, "Mixer")
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(QtGui.QColor(c["accent"]))
        p.drawRoundedRect(QtCore.QRectF(120, 69, 12, 12), 2, 2)
        p.setPen(QtGui.QPen(QtGui.QColor(c["on_selection"]), 1.6))
        p.drawPolyline(
            QtGui.QPolygonF([QtCore.QPointF(122.5, 75), QtCore.QPointF(125.5, 78), QtCore.QPointF(130, 72)])
        )
        p.setPen(QtGui.QColor(c["text"]))
        p.drawText(QtCore.QRectF(138, 66, 50, 18), QtCore.Qt.AlignVCenter, "Snap")
        # the page corner on the desk
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(QtGui.QColor(c["desk"]))
        p.drawRoundedRect(QtCore.QRectF(198, 1, W - 199, H - 2), rs, rs)
        page = QtCore.QRectF(214, 14, W - 214, H - 14)
        ink = theme.fixed("mark_edge")
        if v("opt/page_shadow") is not False:
            for k, alpha in enumerate((40, 25, 12, 6)):
                ink.setAlpha(alpha)
                p.fillRect(page.translated(2 + k * 0.6, 2 + k * 0.6), ink)
        p.fillRect(page, theme.fixed("element_well"))
        edge = v("view/page_edge") or "dotted"
        if edge != "none":
            ink.setAlpha(140)
            p.setPen(QtGui.QPen(ink, 1, QtCore.Qt.DotLine if edge == "dotted" else QtCore.Qt.SolidLine))
            p.drawLine(page.topLeft(), page.topRight())
            p.drawLine(page.topLeft(), page.bottomLeft())
        step = 8
        if (v("view/grid_style") or "lines") == "dots":
            ink.setAlpha(90)
            p.setPen(QtGui.QPen(ink, 1))
            for x in range(int(page.left()) + step, W, step):
                for y in range(int(page.top()) + step, H, step):
                    p.drawPoint(x, y)
        else:
            ink.setAlpha(28)
            p.setPen(QtGui.QPen(ink, 1))
            for x in range(int(page.left()) + step, W, step):
                p.drawLine(x, int(page.top()), x, H)
            for y in range(int(page.top()) + step, H, step):
                p.drawLine(int(page.left()), y, W, y)
        rect = QtCore.QRectF(250, 34, 64, 34)
        p.setPen(QtGui.QPen(theme.fixed("underlay_blue_dark"), 1))
        p.setBrush(theme.fixed("underlay_blue_light"))
        p.drawRect(rect)
        sel = QtGui.QColor(c["canvas_sel"])
        ow = {"medium": 2, "thick": 3}.get(v("view/outline_width") or "thin", 1)
        p.setPen(QtGui.QPen(sel, ow, QtCore.Qt.DashLine))
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawRect(rect.adjusted(-2, -2, 2, 2))
        hs = {"small": 6, "medium": 8, "large": 11}.get(v("view/handle_size") or "medium", 8)
        p.setPen(QtGui.QPen(sel, 1))
        p.setBrush(theme.fixed("handle_fill"))
        for pt in (rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight()):
            p.drawRect(QtCore.QRectF(pt.x() - hs / 2.0, pt.y() - hs / 2.0, hs, hs))
        p.end()


# --------------------------------------------------------------------------- the window
class SettingsDialog(QtWidgets.QDialog):
    """Editor settings (see the module). ``window``: the window it opens from (an editor
    window or the Simulate window); ``page``: the page to show first."""

    #: the page list and the pages grow with the window
    RESIZE = "both"
    #: the rows, declared once (setting_rows)
    ROWS: List[SettingRow] = ROWS

    def __init__(self, window, page: str = ""):
        super().__init__(window)
        self.host = window
        wins = self._windows()
        #: the editor window the rows read (its View menu toggles, its ribbon, its page's
        #: languages): the host when it is one, else the first open one (None: none open)
        self.editor = window if any(w is window for w in wins) else (wins[0] if wins else None)
        self._building = True
        self.setWindowTitle("Settings - ctgedit")
        from .settings_pages import SettingsPages

        #: the page list and the pages (it answers as a tab widget: F1, the tests)
        self._tabs = SettingsPages(self)
        self._row_widgets: Dict[str, QtWidgets.QWidget] = {}
        self._row_specs: Dict[str, SettingRow] = {}
        self._make_rows()
        self._defaults = {k: self._default(s) for k, s in self._row_specs.items()}

        lay = QtWidgets.QVBoxLayout(self)
        lay.addWidget(self._tabs, 1)
        # (when a change takes effect: said, not left to the buttons to tell)
        self._when_note = theme.note_label(
            "Changes apply as you edit. Close keeps them. Undo Last Change puts back one, "
            "Revert to Opening Values all of them."
        )
        self._when_note.setWordWrap(True)
        lay.addWidget(self._when_note)
        # Export, Import and Reset All Settings: one menu, away from the everyday buttons
        self._btn_manage = QtWidgets.QPushButton("Manage Settings")
        self._btn_manage.setAutoDefault(False)
        self._btn_manage.setToolTip("Export, import or reset the settings")
        menu = QtWidgets.QMenu(self._btn_manage)
        self._act_export = menu.addAction("Export…", self._export)
        self._act_export.setToolTip("Save settings to a file: choose which")
        self._act_import = menu.addAction("Import…", self._import)
        self._act_import.setToolTip("Load settings saved with Export: choose which")
        menu.addSeparator()
        # (every page's settings, not the page or the search shown: named so, and asked)
        self._act_defaults = menu.addAction("Reset All Settings…", self._ask_reset_all)
        self._act_defaults.setToolTip(
            "Put every setting on every page back to its default. Fast display files are left as they are"
        )
        menu.setToolTipsVisible(True)
        self._btn_manage.setMenu(menu)
        self._btn_undo_reset = QtWidgets.QPushButton("Undo Reset")
        self._btn_undo_reset.setToolTip("Put back the settings from just before Reset All Settings")
        self._btn_undo_last = QtWidgets.QPushButton("Undo Last Change")
        self._btn_undo_last.setToolTip("Put back the setting changed last, as it was before")
        self._btn_undo = QtWidgets.QPushButton("Revert to Opening Values")
        self._btn_undo.setToolTip("Put back the settings this window opened with")
        for b, slot in (
            (self._btn_undo_reset, self.undo_reset),
            (self._btn_undo_last, self.undo_last_change),
            (self._btn_undo, self.undo_changes),
        ):
            b.setAutoDefault(False)
            b.clicked.connect(slot)
        self._btn_undo_reset.setVisible(False)
        self._btn_undo_last.setEnabled(False)
        self._btn_undo.setEnabled(False)
        self._before_reset = None
        self._after_reset = None
        from ..dialog_buttons import close_buttons

        self._buttons = close_buttons(
            self,
            close=self.close_live,
            extra=(self._btn_manage, self._btn_undo_reset, self._btn_undo_last, self._btn_undo),
        )
        lay.addWidget(self._buttons)
        self.resize(theme.px(900), theme.px(640))
        self._first_page = page or ""
        if page:
            self._tabs.show_page(page)
        sc = QtGui.QShortcut(QtGui.QKeySequence.Find, self)
        sc.activated.connect(lambda: (self._tabs.search.setFocus(), self._tabs.search.selectAll()))
        # live apply: one pause after the last change (Advanced > Apply after a pause of)
        self._live_timer = QtCore.QTimer(self)
        self._live_timer.setSingleShot(True)
        self._live_timer.setInterval(live_delay_ms())
        self._live_timer.timeout.connect(self._live_apply)
        self._armed = False
        self._bind_rows()
        self._opening = self._values()
        #: the states applied in this window, the opening one first (Undo Last Change)
        self._applied = [self._opening]
        self._building = False
        self._update_marks()

    # -- building the rows ------------------------------------------------------------------
    def _make_rows(self) -> None:
        """A field per row, on its page and in its section, in the order of ROWS."""
        pages, sections = {}, {}
        for spec in self.ROWS:
            w = self._field(spec)
            if spec.tip and not (spec.kind == "widget" and w.toolTip()):
                w.setToolTip(spec.tip)  # (a field with a tip of its own keeps it: citect.ini's path)
            if spec.kind != "action":
                self._row_widgets[spec.key] = w
                self._row_specs[spec.key] = spec
            page = pages.get(spec.page)
            if page is None:
                page = pages[spec.page] = self._tabs.add_page(
                    spec.page, help_topic=HELP_TOPICS.get(spec.page, "")
                )
                if spec.page == "Appearance":
                    self._preview = AppearancePreview(self)
                    page.insert_widget(self._preview)
                if spec.page in PAGE_NOTES:
                    page.note(PAGE_NOTES[spec.page])
            sec = sections.get((spec.page, spec.section))
            if sec is None:
                sec = sections[(spec.page, spec.section)] = page.section(spec.section)
            label = str(resolve(spec.label, self.editor) or "")
            if isinstance(w, QtWidgets.QCheckBox) and spec.kind in ("bool", "widget"):
                if label:
                    w.setText(label)
                (sec.sub if spec.sub else sec.check)(w, spec.extra, key=spec.key)
            elif not label:
                sec.check(w, spec.extra, key=spec.key)
            elif spec.sub:
                sec.sub(w, spec.extra, key=spec.key, label=label)
            else:
                sec.row(label, w, spec.extra, key=spec.key if spec.kind != "action" else "")
        for (pname, sname), text in SECTION_NOTES.items():
            sec = sections.get((pname, sname))
            if sec is not None:
                sec.note(text)
        for key, spec in self._row_specs.items():
            self._set_row_value(key, self._row_stored(spec))
        for spec in self._row_specs.values():
            if spec.enable_with:
                self._enable_with(spec.key, self._row_widgets.get(spec.enable_with))

    def _field(self, spec: SettingRow) -> QtWidgets.QWidget:
        kind = spec.kind
        if kind in ("widget", "action"):
            return spec.widget(self, spec)
        if kind == "list":
            from .command_list import CommandListField

            return CommandListField(self.editor)
        if kind == "text":
            from .setting_fields import field_width

            w = QtWidgets.QLineEdit()
            w.setMinimumWidth(field_width())
            if spec.special:
                w.setPlaceholderText(spec.special)
            return w
        if kind == "bool":
            return QtWidgets.QCheckBox(str(resolve(spec.label, self.editor)))
        if kind == "colour":
            from .setting_fields import ColourChoice

            return ColourChoice(
                resolve(spec.choices, self.editor), title=str(spec.label).rstrip(":"), bare=spec.bare
            )
        if kind == "choice":
            w = QtWidgets.QComboBox()
            for value, label in resolve(spec.choices, self.editor):
                w.addItem(label, value)
            # (as wide as its longest value at the text size now, also after a change of it)
            w.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToContents)
            return w
        if kind in ("int", "float"):
            from ..number_field import DecimalField, NumberField

            lo, hi = resolve(spec.span, self.editor)
            if kind == "int":
                w = NumberField(lo=int(lo), hi=int(hi), suffix=spec.suffix, step=int(spec.step))
            else:
                w = DecimalField(
                    lo=float(lo), hi=float(hi), decimals=1, suffix=spec.suffix, step=float(spec.step)
                )
            if spec.special:
                w.setSpecialValueText(spec.special)
            return w
        raise ValueError("unknown setting row kind %r" % kind)

    def _enable_with(self, key: str, box) -> None:
        """The row of ``key`` is enabled while the check box ``box`` is ticked."""
        w = self._row_widgets.get(key)
        if w is None or not isinstance(box, QtWidgets.QAbstractButton):
            return
        w.setEnabled(box.isChecked())
        box.toggled.connect(w.setEnabled)

    # -- values -------------------------------------------------------------------------------
    def _action(self, spec: SettingRow) -> Optional[QtGui.QAction]:
        """The View menu toggle of an 'action:' row in the editor window (None: none)."""
        for a in spec.applies():
            if a.startswith("action:"):
                act = getattr(self.editor, a[7:], None)
                return act if isinstance(act, QtGui.QAction) else None
        return None

    def _stored_one(self, key: str, fallback=None):
        """``key`` as the window reads it (a garbled value reads as its default)."""
        name = _sim_names().get(key)
        if name is not None:
            from ..simulate import options

            v = options.get(name)
            if key == "sim/open_zoom":
                return options.open_zoom(v)
            if key == "sim/start_speed":
                return options.start_speed(v)
            if key == "sim/step":
                return options.step(v)
            return v
        from .settings import WHOLE_SPANS, whole
        from . import window_options as WO

        if key in WHOLE_SPANS:
            return whole(key, WHOLE_SPANS[key])
        if key in WO.FLAG_KEYS:
            return WO.flag(key)
        if key in WO.LIST_KEYS and self.editor is not None:
            return WO.command_ids(self.editor, key)
        d = declared_default(key)
        return _stored(key, fallback if d is None else d)

    def _row_stored(self, spec: SettingRow):
        """The value the row shows when nothing is changed: as stored and read."""
        w = self._row_widgets.get(spec.key)
        if w is not None and hasattr(w, "stored_value"):
            return w.stored_value()
        act = self._action(spec)
        if act is not None:
            return act.isChecked()
        if spec.keys:
            return {k: self._stored_one(k) for k in spec.keys}
        return self._stored_one(spec.key, spec.default)

    def _default(self, spec: SettingRow):
        w = self._row_widgets.get(spec.key)
        if w is not None and hasattr(w, "default_value"):
            return w.default_value()
        if spec.keys:
            return {k: declared_default(k) for k in spec.keys}
        d = declared_default(spec.key)
        if d is None:
            d = spec.default
        if d is None and spec.kind in ("text", "widget", "colour"):
            return ""
        return d

    def row_value(self, key: str):
        """The value the row of ``key`` shows (None: no such row)."""
        w = self._row_widgets.get(key)
        if w is None:
            return None
        kind = self._row_specs[key].kind
        if kind == "bool" or (
            kind == "widget" and isinstance(w, QtWidgets.QCheckBox) and not hasattr(w, "value")
        ):
            return w.isChecked()
        if kind == "choice":
            return w.currentData()
        if kind in ("int", "float"):
            return w.value()
        if kind == "text":
            return w.text().strip()
        return w.value()

    _row_value = row_value

    def _set_row_value(self, key: str, value) -> None:
        w = self._row_widgets.get(key)
        if w is None:
            return
        kind = self._row_specs[key].kind
        if kind == "bool":
            w.setChecked(bool(value) if not isinstance(value, str) else value.lower() in ("true", "1"))
        elif kind == "choice":
            k = w.findData(value)
            if k < 0 and value is not None:
                # (a stored text of a number or a flag: '200', 'true')
                k = next((i for i in range(w.count()) if _same(w.itemData(i), value)), -1)
            w.setCurrentIndex(k if k >= 0 else max(0, w.findData(declared_default(key))))
        elif kind in ("int", "float"):
            try:
                w.setValue(int(float(value)) if kind == "int" else float(value))
            except TypeError, ValueError:  # swallow-ok: a garbled value shows its default
                w.setValue(
                    int(declared_default(key) or 0) if kind == "int" else float(declared_default(key) or 0)
                )
        elif kind == "text":
            w.setText("" if value is None else str(value))
        else:
            w.set_value(value)

    def _values(self) -> dict:
        """Every row's value by its key."""
        return {k: self.row_value(k) for k in self._row_specs}

    def _set_values(self, values: dict, keys=None) -> None:
        for k, v in values.items():
            if keys is None or k in keys:
                self._set_row_value(k, v)

    def _choices(self) -> dict:
        """The rows as settings keys and values (the ones kept in the settings file)."""
        out = {}
        for key, spec in self._row_specs.items():
            if hasattr(self._row_widgets[key], "stored_value"):
                continue
            v = self.row_value(key)
            if spec.keys:
                out.update({k: x for k, x in (v or {}).items() if x is not None})
            else:
                out[key] = v
        return out

    def value_text(self, key: str, value) -> str:
        """``value`` as the row of ``key`` shows it (its 'Default:')."""
        w, spec = self._row_widgets[key], self._row_specs[key]
        if hasattr(w, "value_text"):
            return w.value_text(value)
        if spec.kind == "bool":
            return "On" if value else "Off"
        if spec.kind == "choice":
            k = next((i for i in range(w.count()) if _same(w.itemData(i), value)), -1)
            return w.itemText(k) if k >= 0 else ""
        if spec.kind in ("int", "float"):
            if value is None:
                return ""
            if spec.special and float(value) == float(w.minimum()):
                return spec.special
            return "%g%s" % (float(value), spec.suffix)
        if spec.kind == "list":
            return "None" if not value else ", ".join(str(x) for x in value)
        return str(value or "") or "None"

    # -- rows: marks, reset, live apply -----------------------------------------------------
    def _bind_rows(self) -> None:
        for r in self._tabs.rows():
            if not r.key or r.key not in self._row_specs:
                continue
            r.bind(r.key, self.value_text(r.key, self._defaults[r.key]))
            r.changed.connect(self._row_changed)
            r.edited.connect(self._row_edited)
            r.resetRequested.connect(self.reset_row)
            w = self._row_widgets[r.key]
            if w.property("ctgNoState"):
                w.changed.connect(r.changed.emit)
            if hasattr(w, "presetChanged"):
                w.presetChanged.connect(self._keymap_preset_changed)

    def default_now(self, key: str):
        """The default of the row of ``key`` now (a field's own default can follow what it
        shows: the allowed DLLs stay the user's)."""
        w = self._row_widgets[key]
        return w.default_value() if hasattr(w, "default_value") else self._defaults[key]

    def row_modified(self, row) -> bool:
        return (
            bool(row.key)
            and row.key in self._row_specs
            and not _same(self.row_value(row.key), self.default_now(row.key))
        )

    def _update_marks(self) -> None:
        for r in self._tabs.rows():
            r.set_modified(self.row_modified(r))
        self._tabs.refilter()
        self._btn_undo.setEnabled(not self._same_values(self._values(), self._opening))
        # (Undo Reset stands only while nothing changed after the reset)
        if self._after_reset is not None and not self._same_values(self._values(), self._after_reset):
            self._before_reset = self._after_reset = None
        self._btn_undo_reset.setVisible(self._before_reset is not None)

    @staticmethod
    def _same_values(a: dict, b: dict) -> bool:
        return all(_same(a.get(k), v) for k, v in b.items())

    def _row_changed(self) -> None:
        if self._building:
            return
        self._row_edited()
        if self._armed:
            self._live_timer.start()

    def _row_edited(self) -> None:
        """Text being typed: the marks and the preview follow; it applies when the typing
        is finished (Enter, the box left, the window closed)."""
        if self._building:
            return
        self._update_marks()
        if hasattr(self, "_preview"):
            self._preview.update()

    def _finish_typing(self) -> None:
        """What is typed and not finished yet (a path, a number) counts as changed."""
        fw = QtWidgets.QApplication.focusWidget()
        if isinstance(fw, QtWidgets.QAbstractSpinBox) and self.isAncestorOf(fw):
            fw.interpretText()
        for r in self._tabs.rows():
            r.finish_typing()

    def reset_row(self, row) -> None:
        """Reset to Default of one row (applied like any change)."""
        if row.key in self._defaults:
            self._set_row_value(row.key, self.default_now(row.key))
        self._row_changed()

    def showEvent(self, e):  # noqa: N802 -- Qt naming
        super().showEvent(e)
        self._armed = True
        # the page asked for, once the window has its size (before it, the scroll range is
        # empty and the jump lands at the top)
        page, self._first_page = getattr(self, "_first_page", ""), ""
        if page:
            QtCore.QTimer.singleShot(0, self, lambda: self._tabs.show_page(page))

    def _live_apply(self) -> None:
        if self.isVisible():
            self._apply(accept=False)
            self._update_marks()

    def _note_applied(self) -> None:
        """An apply: its state is the one Undo Last Change goes back from."""
        now = self._values()
        if not self._same_values(now, self._applied[-1]):
            self._applied.append(now)
        self._btn_undo_last.setEnabled(len(self._applied) > 1)

    def _changed_rows(self, a: dict, b: dict) -> list:
        """The labels of the rows whose values differ between ``a`` and ``b``."""
        out = []
        for k, v in a.items():
            if not _same(b.get(k), v):
                spec = self._row_specs[k]
                text = str(resolve(spec.label, self.editor) or "").rstrip(":") or spec.section
                out.append(text.replace("&", ""))
        return out

    def _restore(self, values: dict) -> None:
        self._live_timer.stop()
        self._building = True
        try:
            self._set_values(values)
        finally:
            self._building = False

    def undo_last_change(self) -> None:
        """Undo Last Change: the state applied before the last one, applied again."""
        self._finish_typing()
        if self._live_timer.isActive():
            self._live_timer.stop()
            self._apply(accept=False)
        if len(self._applied) < 2:
            return
        last = self._applied.pop()
        before = self._applied[-1]
        names = self._changed_rows(last, before)
        self._restore(before)
        self._apply(accept=False, note=False)
        self._btn_undo_last.setEnabled(len(self._applied) > 1)
        self._update_marks()
        self._status("Put back: %s" % ", ".join(names[:3]) if names else "The last change is undone")

    def close_live(self) -> None:
        """Close: what is pending is applied first."""
        self._finish_typing()
        if self._live_timer.isActive():
            self._live_timer.stop()
            self._apply(accept=False)
        self.accept()

    def reject(self) -> None:
        if self._armed:
            self._finish_typing()
            if self._live_timer.isActive():
                self._live_timer.stop()
                self._apply(accept=False)
        super().reject()

    def undo_changes(self) -> None:
        """Put back what the window opened with, and apply it."""
        self._restore(self._opening)
        self._apply(accept=False, note=False)
        self._applied = [self._opening]
        self._btn_undo_last.setEnabled(False)
        self._update_marks()
        self._status("The settings are as they were when this window opened")

    # -- Reset All Settings / Export / Import ------------------------------------------
    def _ask_reset_all(self) -> None:
        from ..messages import confirm

        if confirm(
            self,
            "Reset All Settings",
            "Put every setting on every page back to its default, also the pages and rows "
            "the search hides? Undo Reset puts them back.",
            "Reset All",
        ):
            self.reset_all()

    def reset_all(self) -> None:
        """Reset All Settings, with the values from just before it kept for Undo Reset."""
        before = self._values()
        self.restore_defaults()
        self._live_timer.stop()
        self._apply(accept=False)
        self._before_reset, self._after_reset = before, self._values()
        self._update_marks()

    def undo_reset(self) -> None:
        """Put back the settings from just before Reset All Settings, and apply them."""
        before = self._before_reset
        if before is None:
            return
        self._restore(before)
        self._before_reset = self._after_reset = None
        self._apply(accept=False)
        self._update_marks()
        self._status("The settings are as they were before the reset")

    def restore_defaults(self) -> None:
        """Every row back to its default (applied like any change). The fast display files
        stay as they are (a Plant SCADA setting)."""
        self._set_values({k: self.default_now(k) for k in self._defaults})

    def _export(self) -> None:
        from .settings_transfer import SettingsTransferDialog

        dlg = SettingsTransferDialog(self, "export")
        if dlg.exec() != QtWidgets.QDialog.Accepted:
            return
        from ..remember import file_path

        path = file_path(
            self,
            "Export Settings",
            "settings",
            "Settings files (*.ini);;All files (*.*)",
            save=True,
            file_name="ctgedit-settings.ini",
        )
        if path:
            self.export_to(path, dlg.groups())

    def _overrides(self) -> dict:
        """The window's values as settings (with the pending keyboard map)."""
        from . import keymap

        out = self._choices()
        preset, user = self.row_value("ui/prefs/keymap") or (keymap.preset_name(), keymap.user_keys())
        out[keymap.KEYMAP_SETTING] = preset
        for cid, ks in user.items():
            out[keymap.KEYS_PREFIX + cid] = keymap.stored_form(cid, ks)
        return out

    def export_to(self, path: str, groups=None) -> bool:
        """Save the settings of ``groups`` (None: all), with the window's values, to
        ``path``."""
        from .settings_transfer import export_groups, summary

        try:
            n, gs = export_groups(path, groups, overrides=self._overrides())
        except (SettingsFileError, OSError) as e:
            warn(self, "Export Settings", str(e))
            return False
        self._message = "%s To %s." % (summary(n, gs, "Exported"), path)
        self._status(self._message)
        return True

    def _import(self) -> None:
        from .settings_transfer import SettingsTransferDialog, file_groups
        from ..remember import file_path

        path = file_path(
            self, "Import Settings", "settings", "Settings files (*.ini);;All files (*.*)", save=False
        )
        if not path:
            return
        try:
            available = file_groups(path)
        except (SettingsFileError, OSError) as e:
            warn(self, "Import Settings", str(e))
            return
        dlg = SettingsTransferDialog(self, "import", available=available)
        if dlg.exec() != QtWidgets.QDialog.Accepted:
            return
        self.import_from(path, dlg.groups(), dlg.import_mode())

    def import_from(self, path: str, groups=None, mode: str = "replace") -> bool:
        """Take ``groups`` (None: all) of ``path``'s settings (``mode`` 'merge' or 'replace')
        and apply them (the window stays open, showing them)."""
        from .settings_transfer import import_groups, summary
        from . import keymap

        # (the rows as stored before the import: the rows it changes run their apply, as a
        # change made here does)
        rows_before = {k: self._row_stored(s) for k, s in self._row_specs.items()}
        toggles = {k: _stored(k, declared_default(k)) for k, s in self._row_specs.items() if self._action(s)}
        try:
            n, gs = import_groups(path, groups, mode)
        except (SettingsFileError, OSError) as e:
            warn(self, "Import Settings", str(e))
            return False
        self._building = True
        try:
            for k, s in self._row_specs.items():
                v = self._row_stored(s)
                if k in toggles:
                    # (a View menu toggle shows the imported value, not this window's own:
                    # the apply gives it to every window)
                    stored = _stored(k, declared_default(k))
                    v = stored if not _same(stored, toggles[k]) else v
                self._set_row_value(k, v)
        finally:
            self._building = False
        self._apply(accept=False, rows_before=rows_before)
        # (a View menu toggle the import left as it was keeps this window's state: the
        # session restore below reads it)
        st = app_settings()
        for k in toggles:
            if _same(_stored(k, declared_default(k)), toggles[k]):
                st.setValue(k, self.row_value(k))
        keymap.apply_everywhere()  # the imported keys, now
        # the window layout, grid, snap and view toggles too: the window writes its own
        # state back when it closes, which would otherwise overwrite the imported one
        restore = getattr(self.editor, "restore_session", None)
        if restore is not None:
            try:
                restore(reopen=False)
            except Exception:  # noqa: BLE001 -- the settings are stored either way
                logsetup.note_exception("settings_dialog.import_from/restore")
        self._update_marks()
        self._message = "%s From %s." % (summary(n, gs), os.path.basename(path))
        self._status(self._message)
        return True

    def _status(self, text: str, level: str = "info") -> None:
        from .. import notify

        try:
            notify.say(self.host if self.host is not None else self, text, level)
        except RuntimeError:  # swallow-ok: the window is being closed
            pass

    # -- apply ----------------------------------------------------------------------------
    def _apply(self, accept: bool = True, rows_before: Optional[dict] = None, note: bool = True) -> None:
        """Store the rows that changed and run what they need (``rows_before``: the rows as
        stored before an import wrote them; None = as stored now). ``accept``: close."""
        if rows_before is None:
            rows_before = {k: self._row_stored(s) for k, s in self._row_specs.items()}
        now = self._values()
        changed = [k for k in now if not _same(rows_before.get(k), now[k])]
        st = app_settings()
        done, refused = [], False
        for k in changed:
            w, spec = self._row_widgets[k], self._row_specs[k]
            if hasattr(w, "store_value"):
                if w.store_value(now[k]) is False:
                    # (refused or cancelled: the row shows the setting as it is, and the
                    # window stays open)
                    refused = True
                    self._building = True
                    try:
                        self._set_row_value(k, rows_before[k])
                    finally:
                        self._building = False
                    continue
            elif spec.keys:
                for key, v in (now[k] or {}).items():
                    if v is not None:
                        st.setValue(key, v)
            else:
                st.setValue(k, now[k])
            done.append(k)
        self._run_applies(done, now)
        if note:
            self._note_applied()
        if accept and not refused:
            self.accept()

    def _run_applies(self, changed: list, now: dict) -> None:
        """What the changed rows need, each once, in the order of the rows."""
        names: List[str] = []
        for k in changed:
            for a in self._row_specs[k].applies():
                if a.startswith("action:"):
                    # (a View menu toggle: every editor window's; one that has it already is
                    # left as it is)
                    for win in editor_windows(self.editor):
                        act = getattr(win, a[7:], None)
                        try:
                            if act is not None and act.isChecked() != bool(now[k]):
                                act.trigger()
                        except RuntimeError:  # swallow-ok: a window being closed
                            continue
                elif a not in names:
                    names.append(a)
        for a in names:
            kind, _c, rest = a.partition(":")
            if kind == "window":
                _each(editor_windows(self.editor), rest)
            elif kind == "dialog":
                getattr(self, rest)()
            elif kind == "call":
                module, _c, fn = rest.partition(":")
                getattr(importlib.import_module("ctgedit.ui." + module), fn)()
        from .settings_pages import run_apply_hooks

        keys = [x for k in changed for x in self._row_specs[k].all_keys()]
        run_apply_hooks(keys)
        if "ui/settings_live_delay_ms" in changed:
            self._live_timer.setInterval(live_delay_ms())  # (this window's own pause)

    # the 'dialog:' applies ------------------------------------------------------------
    def apply_appearance(self) -> None:
        """Re-theme the application."""
        app = QtWidgets.QApplication.instance()
        if app is None:
            return
        scheme, _scale = theme.apply_theme(app)
        for win in editor_windows(self.editor):
            ribbon = getattr(win, "ribbon", None)
            if ribbon is not None and hasattr(ribbon, "_apply_height"):
                try:
                    ribbon._apply_height()
                except RuntimeError:  # swallow-ok: a window being closed
                    continue
        self._redraw_canvases()
        names = {"dark": "dark", "light": "light", "contrast": "Windows high-contrast"}
        self._status("Now using the %s colours" % names.get(scheme, scheme))

    def _redraw_canvases(self) -> None:
        for w in editor_windows(self.editor):
            try:
                w.scene.invalidate(QtCore.QRectF(), QtWidgets.QGraphicsScene.AllLayers)
                w.view.viewport().update()
            except AttributeError, RuntimeError:  # swallow-ok: a window being closed
                continue

    def apply_canvas_nav(self) -> None:
        from ..editor.canvas_options import apply_canvas_nav_everywhere

        apply_canvas_nav_everywhere(self.editor)

    def apply_canvas_look(self) -> None:
        """The grid, the page edge and shadow, the selection colour: every canvas."""
        theme.reload_canvas_colours()
        wins = editor_windows(self.editor)
        _each(wins, "apply_canvas_look")
        _each(wins, "_sync_grid_dialog")  # an open Grid Setup shows the new look
        self._redraw_canvases()
        sw = self._simulate_window()
        if sw is not None:
            sw.apply_settings(None)

    def apply_surround(self) -> None:
        mode = self.row_value("view/surround")
        for win in editor_windows(self.editor):
            # (stored once, by the window Settings opened from)
            if hasattr(win, "set_surround_mode"):
                try:
                    win.set_surround_mode(mode, store=win is self.editor)
                except RuntimeError:  # swallow-ok: a window being closed
                    continue

    def apply_labels(self) -> None:
        labels = self.row_value("view/label_mode")
        for win in editor_windows(self.editor):
            try:
                if labels != getattr(win, "_label_mode", None):
                    win._set_label_mode(labels)  # re-renders the page
            except RuntimeError:  # swallow-ok: a window being closed
                continue

    def apply_page_options(self) -> None:
        """The drawing choices and the library search: the open pages derive again when what
        they show changed."""
        from ...io import reader as _reader
        from ...doc.library import composition_environment
        from .settings import apply_drawing_options, apply_library_folders

        drawn_before = (_reader.get_render_option("stacked_labels"), _reader.get_composite_members())
        composed_before = composition_environment()
        apply_drawing_options()
        libs = apply_library_folders()
        if libs:
            # (the libraries are looked for again: the pages derive with the new folders)
            from ...infra import caches

            caches.clear("libraries")
        if composition_environment() != composed_before:
            # (the open pages' genies composed as the new settings say)
            _each([self.editor], "_look_at_open_genies_again")
        drawn = (_reader.get_render_option("stacked_labels"), _reader.get_composite_members())
        if libs or drawn != drawn_before:
            for win in editor_windows(self.editor):
                try:
                    _redraw_pages(win, False)
                except RuntimeError:  # swallow-ok: a window being closed
                    continue
            self._status("Open pages are drawn again with the new drawing choices")

    def apply_shared_styles(self) -> None:
        from ..panels.styles_gallery import store

        store().reload()

    def apply_dyn_badges(self) -> None:
        from .settings import option

        if option("developer_tools") and option("dyn_badges"):
            os.environ["CTG_DYN_BADGES"] = "1"
        else:
            os.environ.pop("CTG_DYN_BADGES", None)

    @staticmethod
    def _simulate_window():
        try:
            from ..simulate.window import simulate_window

            return simulate_window(create=False)
        except Exception:  # noqa: BLE001 -- swallow-ok: no Simulate window then
            return None

    def apply_simulate(self) -> None:
        """The Simulate options to the Simulate window when one is open (a changed ctsim.exe
        reconnects its tabs: setting_fields.EngineField)."""
        sw = self._simulate_window()
        if sw is None:
            return
        sw.apply_settings(None)

    def _keymap_preset_changed(self, name: str) -> None:
        """A keymap's own choices with it (Design tools: Shift+arrow moves one large step),
        and the default again for a choice only the keymap before made."""
        from . import keymap

        old = getattr(self, "_keymap_shown", keymap.preset_name())
        self._keymap_shown = name
        sa = keymap.preset_switch_settings(old, name).get("opt/shift_arrow")
        if sa:
            self._set_row_value("opt/shift_arrow", sa)

    @staticmethod
    def _windows() -> list:
        try:
            from ..main_window import MainWindow

            return list(MainWindow.editor_windows())
        except ImportError:  # swallow-ok: no editor windows
            return []
