"""The Settings window's own fields: the widgets of the rows whose value is more than a check
box, a choice, a number or a text (setting_rows.SettingRow kinds 'widget' and 'colour').

Each field answers as one value: ``value()`` / ``set_value(v)`` and a ``changed`` signal (a
field of several settings: a dict of them). A field whose value is kept outside the settings
file (the keymap, citect.ini) has ``stored_value()`` and ``store_value(v)`` too; one whose
default is its own has ``default_value()``; ``value_text(v)`` words a value for the row's
'Default:' tip.
"""

from __future__ import annotations

import json
import os
from typing import Dict, List, Optional

from PySide6 import QtCore, QtGui, QtWidgets

from ...infra import logsetup
from ..style import theme
from ..style.theme import sp as _sp


def _row_layout(w: QtWidgets.QWidget, vertical: bool = False) -> QtWidgets.QBoxLayout:
    lay = QtWidgets.QVBoxLayout(w) if vertical else QtWidgets.QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(_sp(1))
    return lay


def _button(text: str, tip: str, slot) -> QtWidgets.QPushButton:
    b = QtWidgets.QPushButton(text)
    b.setAutoDefault(False)
    b.setToolTip(tip)
    b.clicked.connect(slot)
    return b


def field_width() -> int:
    """The width a path field starts at: room for a short path at the text size."""
    return QtGui.QFontMetrics(theme.font()).horizontalAdvance("x" * 24)


# --------------------------------------------------------------------------- theme tiles
def theme_thumb(scheme: str, w: int = 76, h: int = 46) -> QtGui.QPixmap:
    """A small picture of the editor in ``scheme`` (dark / light / system), sharp at the
    screen's pixel ratio."""
    dpr = 2.0
    app = QtWidgets.QApplication.instance()
    if isinstance(app, QtGui.QGuiApplication) and app.primaryScreen() is not None:
        dpr = max(1.0, app.primaryScreen().devicePixelRatio())
    pm = QtGui.QPixmap(int(w * dpr), int(h * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing, True)
    r = theme.radius("control")

    def draw(c, clip=None):
        p.save()
        if clip is not None:
            p.setClipPath(clip)
        p.setPen(QtGui.QPen(QtGui.QColor(c["border"]), 1))
        p.setBrush(QtGui.QColor(c["bg"]))
        p.drawRoundedRect(QtCore.QRectF(0.5, 0.5, w - 1, h - 1), r, r)
        p.fillRect(QtCore.QRectF(1, 1, w - 2, 9), QtGui.QColor(c["panel"]))
        p.fillRect(QtCore.QRectF(4, 4, 14, 3), QtGui.QColor(c["accent"]))
        p.fillRect(QtCore.QRectF(4, 14, 16, h - 18), QtGui.QColor(c["panel"]))
        p.fillRect(QtCore.QRectF(5, 18, 14, 3), QtGui.QColor(c["selection"]))
        p.fillRect(QtCore.QRectF(24, 14, w - 28, h - 18), QtGui.QColor(c["desk"]))
        p.fillRect(QtCore.QRectF(30, 18, w - 40, h - 26), theme.fixed("element_well"))
        p.restore()

    if scheme == "system":
        left = QtGui.QPainterPath()
        left.addPolygon(
            QtGui.QPolygonF(
                [
                    QtCore.QPointF(0, 0),
                    QtCore.QPointF(w * 0.62, 0),
                    QtCore.QPointF(w * 0.38, h),
                    QtCore.QPointF(0, h),
                ]
            )
        )
        right = QtGui.QPainterPath()
        right.addRect(QtCore.QRectF(0, 0, w, h))
        draw(theme.LIGHT, left)
        draw(theme.DARK, right.subtracted(left))
    else:
        draw(theme.LIGHT if scheme == "light" else theme.DARK)
    p.end()
    return pm


class ThemeTiles(QtWidgets.QWidget):
    """Theme as three tiles (Dark, Light, Match Windows): one exclusive group of toggles."""

    changed = QtCore.Signal()

    CHOICES = (("dark", "Dark"), ("light", "Light"), ("system", "Match Windows"))

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = _row_layout(self)
        self.buttons: List[QtWidgets.QToolButton] = []
        self._group = QtWidgets.QButtonGroup(self)
        self._group.setExclusive(True)
        size = QtCore.QSize(theme.px(64), theme.px(39))
        for k, (value, label) in enumerate(self.CHOICES):
            b = QtWidgets.QToolButton()
            b.setObjectName("ThemeTile")
            b.setCheckable(True)
            b.setText(label)
            b.setIcon(QtGui.QIcon(theme_thumb(value)))
            b.setIconSize(size)
            b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
            b.setAccessibleName("Theme: %s" % label)
            b.setToolTip("Pages keep their own colours")
            b.setStyleSheet(theme.toggle_qss("QToolButton#ThemeTile"))
            self._group.addButton(b, k)
            self.buttons.append(b)
            lay.addWidget(b)
        lay.addStretch(1)
        self.buttons[0].setChecked(True)
        self._group.idToggled.connect(lambda _k, on: on and self.changed.emit())

    def value(self) -> str:
        return self.CHOICES[max(0, self._group.checkedId())][0]

    def set_value(self, v) -> None:
        k = next((k for k, (c, _l) in enumerate(self.CHOICES) if c == v), 0)
        self.buttons[k].setChecked(True)

    def value_text(self, v) -> str:
        return dict(self.CHOICES).get(v, "")


# --------------------------------------------------------------------------- colours
class ColourChoice(QtWidgets.QWidget):
    """A colour row (SettingRow kind 'colour'): a drop-down of named colours and 'Custom',
    with a colour button beside it while Custom is chosen. Its value is the chosen name, or
    the custom colour as '#rrggbb' (``bare``: 'rrggbb')."""

    changed = QtCore.Signal()

    def __init__(self, choices, title: str = "Colour", bare: bool = False, parent=None):
        super().__init__(parent)
        from ..colour_picker import ColourButton

        lay = _row_layout(self)
        self.bare = bare
        self.combo = QtWidgets.QComboBox(self)
        for value, label in choices:
            self.combo.addItem(label, value)
        self._default = choices[0][0]
        self.button = ColourButton(0xFFFFFF, self, title=title, flash=False, transparent=False)
        self.button.setToolTip("The custom colour")
        lay.addWidget(self.combo)
        lay.addWidget(self.button)
        lay.addStretch(1)
        self.button.setVisible(False)
        self.combo.currentIndexChanged.connect(self._shown)

    def _shown(self, _i=None) -> None:
        self.button.setVisible(self.combo.currentData() == "custom")

    def value(self) -> str:
        data = self.combo.currentData()
        if data == "custom":
            pair = self.button.pair()
            if pair is not None:
                return ("%06x" if self.bare else "#%06x") % (int(pair[0]) & 0xFFFFFF)
            return self._default
        return data

    def set_value(self, value) -> None:
        s = str(value or "").strip().lower()
        hexed = s[1:] if s.startswith("#") else s
        custom = self.combo.findData(s) < 0 and len(hexed) == 6
        if custom:
            try:
                n = int(hexed, 16)
                self.button.set_pair((n, n))
            except ValueError:  # swallow-ok: a garbled colour shows the default
                custom = False
        k = self.combo.findData("custom" if custom else s)
        self.combo.setCurrentIndex(k if k >= 0 else max(0, self.combo.findData(self._default)))
        self._shown()

    def value_text(self, v) -> str:
        k = self.combo.findData(v)
        return self.combo.itemText(k) if k >= 0 else str(v or "")

    def setToolTip(self, tip: str) -> None:  # noqa: N802 -- Qt naming
        super().setToolTip(tip)
        self.combo.setToolTip(tip)


class NewColoursRow(QtWidgets.QWidget):
    """'Colours of new objects:' (Contrast with the page / The colours I picked), the fill,
    line and text colours and No fill. Its value is the dict of their settings."""

    changed = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        from ..colour_picker import ColourButton
        from ..editor import draw_styles as DS

        self._ds = DS
        outer = _row_layout(self, vertical=True)
        self.mode = QtWidgets.QComboBox()
        for value, text in DS.COLOUR_MODES:
            self.mode.addItem(text, value)
        self.mode.setToolTip(
            "Contrast with the page: dark lines and text on a light page, light ones on a dark page"
        )
        top = QtWidgets.QHBoxLayout()
        top.addWidget(self.mode)
        top.addStretch(1)
        outer.addLayout(top)
        lay = QtWidgets.QHBoxLayout()
        lay.setSpacing(_sp(1))
        outer.addLayout(lay)
        self.buttons: Dict[str, ColourButton] = {}
        for key, text in (("fill", "Fill"), ("line", "Line"), ("text", "Text")):
            lab = QtWidgets.QLabel(text)
            b = ColourButton(0, title="%s colour" % text, flash=False, transparent=False)
            b.setToolTip("The %s colour of new objects" % text.lower())
            lab.setBuddy(b)
            lay.addWidget(lab)
            lay.addWidget(b)
            self.buttons[key] = b
            b.changed.connect(self._picked)
        self.no_fill = QtWidgets.QCheckBox("No fill")
        self.no_fill.setToolTip("New shapes are drawn hollow")
        lay.addWidget(self.no_fill)
        lay.addStretch(1)

    def _picked(self) -> None:
        # (a colour picked here is a colour of the user's own, as on the ribbon)
        k = self.mode.findData("fixed")
        if self.mode.currentIndex() != k:
            self.mode.setCurrentIndex(k)

    def value(self) -> dict:
        DS = self._ds
        out = {DS.COLOUR_MODE_KEY: self.mode.currentData(), DS.NO_FILL_KEY: self.no_fill.isChecked()}
        for key, b in self.buttons.items():
            pair = b.pair()
            out[DS.KEYS[key]] = None if pair is None else int(pair[0]) & 0xFFFFFF
        return out

    def set_value(self, v: dict) -> None:
        DS = self._ds
        v = v or {}
        self.mode.setCurrentIndex(max(0, self.mode.findData(v.get(DS.COLOUR_MODE_KEY) or "auto")))
        light = dict(zip(("fill", "line", "text"), DS.LIGHT_PAGE))
        for key, b in self.buttons.items():
            c = DS.packed(v.get(DS.KEYS[key]))
            c = light[key] if c is None else c
            if b.pair() != (c, c):
                b.blockSignals(True)
                b.set_pair((c, c))
                b.blockSignals(False)
        self.no_fill.setChecked(str(v.get(DS.NO_FILL_KEY, False)).lower() in ("true", "1"))

    def default_value(self) -> dict:
        DS = self._ds
        out = {DS.COLOUR_MODE_KEY: "auto", DS.NO_FILL_KEY: False}
        for key, c in zip(("fill", "line", "text"), DS.LIGHT_PAGE):
            out[DS.KEYS[key]] = c
        return out

    def value_text(self, v) -> str:
        k = self.mode.findData((v or {}).get(self._ds.COLOUR_MODE_KEY))
        return self.mode.itemText(k) if k >= 0 else ""


# --------------------------------------------------------------------------- paths
class PathField(QtWidgets.QWidget):
    """A path: the text and a button. ``mode`` 'folder' (Browse… picks one), 'folders' (a ';'
    list, Add… appends one), 'file' (Browse… picks a file of ``filter``) or 'edit' (read
    only; Edit… runs ``edit(field, text)`` and takes the text it returns). ``env``: a launch
    variable that overrides the setting (a note says so beside the field)."""

    changed = QtCore.Signal()

    def __init__(
        self,
        mode: str = "folder",
        title: str = "",
        placeholder: str = "None",
        filter: str = "",  # noqa: A002 -- the file dialog's word
        edit=None,
        env: str = "",
        env_none: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.mode = mode
        self._title = title
        self._filter = filter
        self._edit = edit
        lay = _row_layout(self)
        self.edit = QtWidgets.QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        self.edit.setMinimumWidth(field_width())
        self.edit.setReadOnly(mode == "edit")
        lay.addWidget(self.edit, 1)
        text = {"folders": "Add…", "edit": "Edit…"}.get(mode, "Browse…")
        tip = {
            "folders": "Add a folder to the list",
            "edit": "Change the list in its own window",
            "file": "Pick the file",
        }.get(mode, "Pick the folder")
        self.button = _button(text, tip, self._pick)
        lay.addWidget(self.button)
        self.env_value: Optional[str] = None
        if env:
            from .settings import install_env_override

            self.env_value = install_env_override(env)
            if self.env_value is not None:
                note = theme.note_label("Set by %s" % env)
                note.setToolTip(
                    "%s where ctgedit is started gives %s. It is used at a start, not this setting."
                    % (env, self.env_value or env_none)
                )
                lay.addWidget(note)

    def value(self) -> str:
        t = self.edit.text().strip()
        if self.mode == "folders":
            return ";".join(p.strip() for p in t.split(";") if p.strip())
        return os.path.normpath(t) if t and self.mode in ("folder", "file") else t

    def set_value(self, v) -> None:
        v = "" if v is None else str(v)
        if self.edit.text() != v:
            self.edit.setText(v)

    def value_text(self, v) -> str:
        return str(v or "") or "None"

    def setToolTip(self, tip: str) -> None:  # noqa: N802 -- Qt naming
        super().setToolTip(tip)
        self.edit.setToolTip(tip)

    def _pick(self) -> None:
        cur = self.edit.text().strip()
        if self.mode == "edit":
            text = self._edit(self, cur) if self._edit is not None else None
            if text is not None:
                self.edit.setText(text)
            return
        if self.mode == "file":
            path, _f = QtWidgets.QFileDialog.getOpenFileName(self, self._title, cur, self._filter)
        else:
            start = "" if self.mode == "folders" else cur
            path = QtWidgets.QFileDialog.getExistingDirectory(self, self._title, start)
        if not path:
            return
        path = os.path.normpath(path)
        if self.mode == "folders":
            parts = [p for p in cur.split(";") if p.strip()]
            if path not in (os.path.normpath(p) for p in parts):
                parts.append(path)
            path = ";".join(parts)
        self.edit.setText(path)


class EngineField(PathField):
    """Settings > Simulate > Simulator: the ctsim.exe to use ('' = the one installed with
    ctgedit). Stored through the Simulate window when one is open: its tabs reconnect."""

    def __init__(self, parent=None):
        super().__init__(
            "file",
            "Choose the Cicode Simulator",
            "The one installed with ctgedit",
            filter="ctsim.exe (ctsim.exe);;Programs (*.exe)",
            parent=parent,
        )

    @staticmethod
    def stored_value() -> str:
        from ..simulate.window import engine_setting

        return engine_setting()

    @staticmethod
    def default_value() -> str:
        return ""

    def value_text(self, v) -> str:
        return str(v or "") or "The one installed with ctgedit"

    def store_value(self, path: str) -> bool:
        from ..simulate.window import simulate_window

        sw = simulate_window(create=False)
        if sw is not None:
            sw.set_engine_path(path or "")
            return True
        from ...sim.client import SETTING
        from .settings import app_settings

        st = app_settings()
        if path:
            st.setValue(SETTING, path)
        else:
            st.remove(SETTING)
        return True


def edit_path_maps(field: PathField, text: str) -> Optional[str]:
    """The Path Mappings window of the path maps row (for the shared install the next start
    uses: the environment's wins over its row)."""
    from ..dialog.path_maps import edit_path_maps as dialog
    from ...infra import install
    from .settings import install_env_override, shared_install

    share = install_env_override(install.SHARE_ENV)
    if share is None:
        dlg = field.window()
        share = dlg.row_value("opt/shared_install") if hasattr(dlg, "row_value") else shared_install()
    return dialog(field, text, share or "", maps_env=install_env_override(install.MAP_ENV))


# --------------------------------------------------------------------------- citect.ini
class FastDisplayField(QtWidgets.QCheckBox):
    """Write fast display files (.ctF): a Plant SCADA setting in citect.ini, shared with the
    runtime and the Graphics Builder. Turning it on offers to remove the out-of-date .ctF
    files of the open page's project."""

    TIP = (
        "A Plant SCADA setting, shared with the runtime and the Graphics Builder. "
        "Off: saves delete them and the runtime draws each page from its .ctg"
    )

    changed = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__("Write fast display files (.ctF)", parent)
        from ...infra import install
        from ...io import citect_config

        ini = citect_config.active_ini_path()
        if ini and install.is_shared():
            self.setEnabled(False)
            self.setToolTip(
                "%s\n\nStored in %s. The install in use is a shared folder: change it there."
                % (self.TIP, ini)
            )
        elif ini:
            self.setToolTip("%s\n\nStored in %s." % (self.TIP, ini))
        else:
            self.setEnabled(False)
            self.setToolTip("No Plant SCADA configuration file was found")

    def value(self) -> bool:
        return self.isChecked()

    def set_value(self, v) -> None:
        self.setChecked(bool(v))

    def stored_value(self) -> bool:
        from ...io import citect_config

        try:
            return bool(citect_config.fast_display_enabled())
        except Exception:  # noqa: BLE001 -- an unreadable ini reads as the default
            logsetup.note_exception("setting_fields.fast_display")
            return True

    def default_value(self) -> bool:
        return self.stored_value()  # (a Plant SCADA setting: Reset All Settings leaves it)

    def value_text(self, v) -> str:
        return "On" if v else "Off"

    def ask_remove_stale(self, stale: list) -> str:
        """'remove', 'keep' or 'cancel': the out-of-date .ctF files ``stale`` (CtDraw asks
        to update its pages at this point)."""
        from ..messages import choose

        answer = choose(
            self.window(),
            "Fast Display Files",
            "%d page(s) of project %s have a fast display file (.ctF) older than the "
            "page. The runtime would show the old drawings."
            % (len(stale), os.path.basename(os.path.dirname(stale[0]))),
            ("Remove Them", "Keep Them"),
            default="Remove Them",
            detail="Remove the out-of-date .ctF files now? The runtime then draws those "
            "pages from their .ctg.",
        )
        return {"Remove Them": "remove", "Keep Them": "keep"}.get(answer, "cancel")

    def store_value(self, on: bool) -> bool:
        """Write it to citect.ini (False: cancelled or refused, nothing written)."""
        if not self.isEnabled():
            return False
        from .. import notify
        from ..messages import warn
        from ...io import citect_config

        removed, failed = [], []
        if on:
            stale = stale_fast_display(self.window())
            if stale:
                answer = self.ask_remove_stale(stale)
                if answer == "cancel":
                    return False
                if answer == "remove":
                    for p in stale:
                        try:
                            os.remove(p)
                            removed.append(p)
                        except OSError:
                            failed.append(p)
                    if removed:
                        logsetup.files_written(
                            "removed out-of-date fast display files", ["removed " + p for p in removed]
                        )
        try:
            citect_config.set_fast_display(on)
        except OSError as e:
            warn(self.window(), "Fast Display Files", "The fast display setting was not changed: %s" % e)
            return False
        msg = "Fast display files turned %s." % ("on" if on else "off")
        if removed:
            msg += " Removed %d out-of-date .ctF file(s)." % len(removed)
        if failed:
            msg += " Could not remove %d (%s)." % (
                len(failed),
                ", ".join(os.path.basename(p) for p in failed[:3]),
            )
        notify.say(
            getattr(self.window(), "host", None) or self.window(), msg, "warning" if failed else "info"
        )
        return True


def stale_fast_display(dialog) -> list:
    """The out-of-date .ctF files of the open page's project (format/ctf.stale_ctf_files;
    CtDraw updates the pages of its current project)."""
    from ...format.projects import is_project_dir

    doc = getattr(getattr(dialog, "host", None), "doc", None)
    path = getattr(doc, "path", None) if doc is not None else None
    if not path or not path.lower().endswith(".ctg"):
        return []
    pdir = os.path.dirname(os.path.abspath(path))
    if not is_project_dir(pdir):
        return []
    try:
        from ...format.ctf import stale_ctf_files

        return stale_ctf_files(pdir)
    except Exception:  # noqa: BLE001 -- the offer is an aid only
        logsetup.note_exception("setting_fields.stale_ctf_files")
        return []


# --------------------------------------------------------------------------- Ribbon
class RibbonGroupsField(QtWidgets.QWidget):
    """Settings > Ribbon > Groups shown: a check box per group of the window's ribbon. Its
    value is the list of the hidden groups ('Tab/Group')."""

    changed = QtCore.Signal()

    def __init__(self, window=None, parent=None):
        super().__init__(parent)
        lay = _row_layout(self, vertical=True)
        rb = getattr(window, "ribbon", None)
        names = rb.group_names() if rb is not None else []
        custom = getattr(window, "CUSTOM_GROUP", "My Commands")
        self.boxes: Dict[str, QtWidgets.QCheckBox] = {}
        self._other: List[str] = []
        for title, caption in names:
            if caption == custom:
                continue
            key = "%s/%s" % (title, caption)
            cb = QtWidgets.QCheckBox("%s: %s" % (title, caption))
            cb.setChecked(True)
            cb.setToolTip("Show the %s group of the %s tab" % (caption, title))
            self.boxes[key] = cb
            lay.addWidget(cb)
        if not names:
            lay.addWidget(theme.note_label("The groups are listed while an editor window is open."))

    def value(self) -> list:
        return sorted(self._other + [k for k, cb in self.boxes.items() if not cb.isChecked()])

    def set_value(self, v) -> None:
        hidden = {str(x) for x in (v or [])}
        self._other = sorted(h for h in hidden if h not in self.boxes)
        for key, cb in self.boxes.items():
            cb.setChecked(key not in hidden)

    def value_text(self, v) -> str:
        return "Every group" if not v else "%d hidden" % len(v)


# --------------------------------------------------------------------------- Simulate
class AccessField(QtWidgets.QWidget):
    """Simulate > DLLs and databases: Off / Ask / On, the allowed list, (DLLs) the call time
    limit, and the notice of the mode under them. Its value is the dict of its settings."""

    changed = QtCore.Signal()

    def __init__(self, kind: str, parent=None):
        super().__init__(parent)
        from ..number_field import NumberField
        from ..simulate import options
        from ..simulate.outside_access import MODES, NOTICES

        self.kind = kind
        self._notices = NOTICES[kind]
        dll = kind == "dll"
        names = (kind + "_access", kind + "_allowed") + (("dll_timeout",) if dll else ())
        self._keys = {name: options.OPTIONS[name][0] for name in names}
        lay = _row_layout(self, vertical=True)
        top = QtWidgets.QHBoxLayout()
        top.setSpacing(_sp(1))
        self.mode = QtWidgets.QComboBox()
        for label, value in MODES:
            self.mode.addItem(label, value)
        self.mode.setAccessibleName("DLLs" if dll else "SQL databases")
        top.addWidget(self.mode)
        self.allowed: List[str] = []
        self.allowed_button = _button(
            "",
            "The DLLs that Ask loads without a question"
            if dll
            else "The databases that Ask connects to and changes without a question",
            self._edit,
        )
        top.addWidget(self.allowed_button)
        self.timeout = None
        if dll:
            top.addSpacing(_sp(2))
            lab = QtWidgets.QLabel("Call time limit:")
            top.addWidget(lab)
            self.timeout = NumberField(lo=0, hi=options.DLL_TIMEOUT_MAX, suffix=" s")
            self.timeout.setSpecialValueText("No limit")
            self.timeout.setAccessibleName("DLL call time limit")
            self.timeout.setToolTip(
                "How long a DLL call may take. No limit: as long as the DLL takes, as in the "
                "runtime (a message box a DLL shows waits for its click). With a limit, a call "
                "that takes longer fails and the DLLs are loaded again at the next call"
            )
            lab.setBuddy(self.timeout)
            top.addWidget(self.timeout)
        top.addStretch(1)
        lay.addLayout(top)
        self.notice = theme.note_label("")
        self.notice.setWordWrap(True)
        self.notice.setObjectName("OutsideAccessNotice")
        lay.addWidget(self.notice)
        self.mode.currentIndexChanged.connect(self._sync)
        self._sync()

    def setToolTip(self, tip: str) -> None:  # noqa: N802 -- Qt naming
        super().setToolTip(tip)
        self.mode.setToolTip(tip)

    def _sync(self, *_a) -> None:
        from ..simulate.outside_access import NOTICE_ROLES

        mode = str(self.mode.currentData() or "off")
        self.notice.setText(self._notices[mode])
        theme.set_note_role(self.notice, NOTICE_ROLES[mode])
        n = len(self.allowed)
        what = "Allowed DLLs" if self.kind == "dll" else "Allowed Databases"
        self.allowed_button.setText("%s (%d)…" % (what, n) if n else what + "…")

    def _edit(self) -> None:
        from ..simulate import options
        from ..simulate.outside_access import AllowedListDialog

        dlg = AllowedListDialog(self.kind, self.allowed, self.window())
        if dlg.exec() == QtWidgets.QDialog.Accepted:
            self.allowed = options.parse_list(dlg.items())
            self._sync()
            self.changed.emit()

    def value(self) -> dict:
        k = self._keys
        out = {
            k[self.kind + "_access"]: str(self.mode.currentData() or "off"),
            k[self.kind + "_allowed"]: json.dumps(self.allowed),
        }
        if self.timeout is not None:
            out[k["dll_timeout"]] = self.timeout.value()
        return out

    def set_value(self, v: dict) -> None:
        from ..simulate import options

        k = self._keys
        v = v or {}
        mode = str(v.get(k[self.kind + "_access"]) or "off").strip().lower()
        self.mode.setCurrentIndex(max(0, self.mode.findData(mode if mode in options.ACCESS_MODES else "off")))
        allowed = options.parse_list(v.get(k[self.kind + "_allowed"]) or "[]")
        if allowed != self.allowed:
            self.allowed = allowed
            self.changed.emit()
        if self.timeout is not None:
            try:
                t = int(float(v.get(k["dll_timeout"]) or 0))
            except TypeError, ValueError:  # swallow-ok: a garbled value shows no limit
                t = 0
            self.timeout.setValue(max(0, min(options.DLL_TIMEOUT_MAX, t)))
        self._sync()

    def default_value(self) -> dict:
        """Off and no limit; the allowed list is the user's own data and stays."""
        from ..simulate import options

        out = self.value()
        out[self._keys[self.kind + "_access"]] = options.OPTIONS[self.kind + "_access"][1]
        if self.timeout is not None:
            out[self._keys["dll_timeout"]] = options.OPTIONS["dll_timeout"][1]
        return out

    def value_text(self, v) -> str:
        mode = str((v or {}).get(self._keys[self.kind + "_access"], "off"))
        return {"off": "Off", "ask": "Ask", "on": "On"}.get(mode, "Off")


# --------------------------------------------------------------------------- history
class HistoryUseRow(QtWidgets.QWidget):
    """Pages > Recovery and history: what the earlier versions take on disk, and Clear…
    (no setting of its own)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from ..dialog.history_versions import disk_use_text

        lay = _row_layout(self)
        self.use = QtWidgets.QLabel(disk_use_text())
        lay.addWidget(self.use, 1)
        self.clear = _button("Clear…", "Remove the earlier versions of every page", self._clear)
        lay.addWidget(self.clear)

    def _clear(self) -> None:
        from ..dialog.history_versions import clear_all_versions, disk_use_text

        if clear_all_versions(self.window()):
            self.use.setText(disk_use_text())
