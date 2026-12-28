"""The one segmented control: a row of joined buttons, one of them chosen."""

from __future__ import annotations

from typing import Dict, List, Optional

from PySide6 import QtCore, QtGui, QtWidgets

from .style import theme


class SegmentedControl(QtWidgets.QWidget):
    """Exclusive choices as joined buttons (Tree / Flat, Grid / List, Symbols / Genies):
    each segment has a key, a text and / or an icon. One is always chosen. ``changed(key)``
    when the user (or :meth:`set_current`) picks another. Left and Right move between the
    segments when one has the keyboard focus. Looks: theme.segmented_qss.

    Use it for two to five views of the same content. Not for commands (buttons), on / off
    settings (a check box or a toggle) or pages of a form (tabs)."""

    changed = QtCore.Signal(str)

    NAME = "Segmented"

    def __init__(self, parent: Optional[QtWidgets.QWidget] = None, accessible_name: str = ""):
        super().__init__(parent)
        self.setObjectName(self.NAME)
        if accessible_name:
            self.setAccessibleName(accessible_name)
        self._lay = QtWidgets.QHBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(0)
        self._group = QtWidgets.QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: Dict[str, QtWidgets.QToolButton] = {}
        self._keys: List[str] = []
        # (never wider than its buttons: stretched, they would come apart)
        self.setSizePolicy(QtWidgets.QSizePolicy.Maximum, QtWidgets.QSizePolicy.Fixed)
        self._group.buttonToggled.connect(self._toggled)
        self.setStyleSheet(theme.segmented_qss(self.NAME))

    # -- building -------------------------------------------------------------------------
    def add_segment(
        self, key: str, text: str = "", icon: Optional[QtGui.QIcon] = None, tip: str = ""
    ) -> QtWidgets.QToolButton:
        """A segment ``key`` showing ``text`` and / or ``icon`` (an icon-only one needs
        ``tip``: it is its accessible name too). The first segment added is chosen."""
        b = QtWidgets.QToolButton(self)
        b.setCheckable(True)
        b.setAutoRaise(False)
        b.setObjectName("segment_" + key)
        if icon is not None and not icon.isNull():
            b.setIcon(icon)
        if text:
            b.setText(text)
        b.setToolButtonStyle(
            QtCore.Qt.ToolButtonTextBesideIcon
            if text and icon is not None
            else (QtCore.Qt.ToolButtonIconOnly if not text else QtCore.Qt.ToolButtonTextOnly)
        )
        if tip:
            b.setToolTip(tip)
        b.setAccessibleName(text or tip or key)
        b.installEventFilter(self)
        self._buttons[key] = b
        self._keys.append(key)
        self._group.addButton(b)
        self._lay.addWidget(b)
        self._positions()
        if len(self._keys) == 1:
            self._group.blockSignals(True)  # (the first is chosen from the start: no change)
            b.setChecked(True)
            self._group.blockSignals(False)
        return b

    def _positions(self) -> None:
        n = len(self._keys)
        for i, k in enumerate(self._keys):
            pos = "only" if n == 1 else "first" if i == 0 else "last" if i == n - 1 else "middle"
            b = self._buttons[k]
            if b.property("segPos") != pos:
                b.setProperty("segPos", pos)
                b.style().unpolish(b)
                b.style().polish(b)

    # -- state ----------------------------------------------------------------------------
    def keys(self) -> List[str]:
        return list(self._keys)

    def button(self, key: str) -> Optional[QtWidgets.QToolButton]:
        return self._buttons.get(key)

    def current(self) -> str:
        for k in self._keys:
            if self._buttons[k].isChecked():
                return k
        return ""

    def set_current(self, key: str, emit: bool = True) -> None:
        """Choose ``key`` (an unknown key changes nothing); ``emit`` = False: no ``changed``."""
        b = self._buttons.get(key)
        if b is None or b.isChecked():
            return
        if not emit:
            self._group.blockSignals(True)
        try:
            b.setChecked(True)
        finally:
            if not emit:
                self._group.blockSignals(False)

    def set_segment_enabled(self, key: str, on: bool) -> None:
        b = self._buttons.get(key)
        if b is not None:
            b.setEnabled(bool(on))

    def _toggled(self, button, on: bool) -> None:
        if on:
            for k, b in self._buttons.items():
                if b is button:
                    self.changed.emit(k)
                    return

    # -- keys -----------------------------------------------------------------------------
    def eventFilter(self, obj, ev) -> bool:  # noqa: N802 (Qt API)
        if ev.type() == QtCore.QEvent.KeyPress and ev.key() in (QtCore.Qt.Key_Left, QtCore.Qt.Key_Right):
            keys = [k for k in self._keys if self._buttons[k].isEnabled()]
            cur = self.current()
            if cur in keys and keys:
                i = keys.index(cur) + (1 if ev.key() == QtCore.Qt.Key_Right else -1)
                k = keys[max(0, min(len(keys) - 1, i))]
                self.set_current(k)
                self._buttons[k].setFocus(QtCore.Qt.TabFocusReason)
                return True
        return False
