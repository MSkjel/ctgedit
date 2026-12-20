"""The title bar every dock panel uses."""

from __future__ import annotations

from typing import Optional

from PySide6 import QtCore, QtWidgets

from ..style.theme import icon

#: the drop area is shown while dragging, panels can sit side by side or as tabs
DOCK_OPTIONS = (
    QtWidgets.QMainWindow.AnimatedDocks
    | QtWidgets.QMainWindow.AllowNestedDocks
    | QtWidgets.QMainWindow.AllowTabbedDocks
)
#: Settings > Appearance > Panels > Panel tabs
TAB_POSITIONS = (("top", "Above the panels"), ("bottom", "Below the panels"))
#: the title bar's margins (left, top, right, bottom) and its buttons' icon size (px at 100 %,
#: scaled with the text size) when compact (the default) and when not
TITLE_COMPACT = ((8, 2, 2, 2), 16)
TITLE_ROOMY = ((10, 6, 6, 6), 20)
#: the theme icons of the title bar's buttons (ui/style/glyphs_cmd)
ICONS = {
    "dock": "panel_dock",
    "float": "panel_float",
    "max": "panel_maximize",
    "restore": "panel_restore",
    "close": "close",
}


def _scaled(spec):
    from ..style.theme import px

    (l, t, r, b), icon = spec
    return (px(l), px(t), px(r), px(b)), px(icon)


class DockTitleBar(QtWidgets.QWidget):
    """A panel's title: its name, Dock / Float and Close. Mouse presses, drags and
    double-clicks on the title go on to the QDockWidget, which moves, docks and floats it."""

    def __init__(self, dock: QtWidgets.QDockWidget):
        super().__init__(dock)
        self.setObjectName("DockTitleBar")
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self._dock = dock
        self.compact = True
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(*_scaled(TITLE_COMPACT)[0])
        lay.setSpacing(0)
        self.label = QtWidgets.QLabel(dock.windowTitle())
        self.label.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
        self.label.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(self.label, 1)
        self.float_btn = self._button("Float")
        self.float_btn.clicked.connect(self._toggle)
        lay.addWidget(self.float_btn)
        # a floating panel's Maximize / Restore: the geometry it had before, and the
        # geometry maximizing gave it (still that = maximized)
        self._normal_rect = None
        self._max_rect = None
        self.max_btn = self._button("Maximize")
        self.max_btn.clicked.connect(self.toggle_maximized)
        lay.addWidget(self.max_btn)
        self.close_btn = self._button("Close")
        self.close_btn.clicked.connect(dock.close)
        lay.addWidget(self.close_btn)
        dock.windowTitleChanged.connect(lambda _t: self._sync_label())
        dock.topLevelChanged.connect(self._top_level_changed)
        # (a panel tabbed with others shows its name on its tab: its title bar keeps only
        # the buttons, so the name is not shown twice)
        dock.dockLocationChanged.connect(lambda _a: self._sync_label())
        dock.visibilityChanged.connect(lambda _v: self._sync_label())
        dock.featuresChanged.connect(lambda _f: self.sync())
        dock.installEventFilter(self)
        #: the row is folded away: the panel sits in a tab group whose tab row carries its
        #: Float and Close (TabCorner)
        self.folded = False
        self.sync()

    def _button(self, name: str) -> QtWidgets.QToolButton:
        b = QtWidgets.QToolButton(self)
        b.setAutoRaise(True)
        b.setAccessibleName(name)
        b.setFocusPolicy(QtCore.Qt.NoFocus)
        n = _scaled(TITLE_COMPACT if self.compact else TITLE_ROOMY)[1]
        b.setIconSize(QtCore.QSize(n, n))
        return b

    def set_compact(self, compact: bool) -> None:
        """Settings > Appearance > Panels > Compact panel titles: the margins and the
        buttons' size."""
        compact = bool(compact)
        if compact == self.compact:
            return
        self.compact = compact
        margins, icon = _scaled(TITLE_COMPACT if compact else TITLE_ROOMY)
        self.layout().setContentsMargins(*margins)
        for b in (self.float_btn, self.max_btn, self.close_btn):
            b.setIconSize(QtCore.QSize(icon, icon))
        self.updateGeometry()

    def _toggle(self) -> None:
        self._dock.setFloating(not self._dock.isFloating())

    def tabbed(self) -> bool:
        """The panel is docked in a tab group: its tab shows its name."""
        d = self._dock
        win = d.parentWidget()
        if d.isFloating() or not isinstance(win, QtWidgets.QMainWindow):
            return False
        try:
            return bool(win.tabifiedDockWidgets(d))
        except RuntimeError:  # swallow-ok: the window is being closed
            return False

    def _sync_label(self) -> None:
        self.label.setText("" if self.tabbed() else self._dock.windowTitle())
        win = self._dock.parentWidget()
        if isinstance(win, QtWidgets.QMainWindow):
            _refresh_later(win)

    def set_folded(self, on: bool) -> None:
        """Fold the row away (no height) while a :class:`TabCorner` carries its buttons."""
        on = bool(on)
        if on == self.folded:
            return
        self.folded = on
        for w in (self.label, self.float_btn, self.close_btn):
            w.setVisible(not on)
        if on:
            self.max_btn.setVisible(False)
            self.setFixedHeight(0)
        else:
            self.setMinimumHeight(0)
            self.setMaximumHeight(16777215)
            self.sync()
        self.updateGeometry()

    def _top_level_changed(self, floating: bool) -> None:
        if not floating:
            self._normal_rect = self._max_rect = None
        self.sync()

    def is_maximized(self) -> bool:
        """The floating panel fills the work area Maximize gave it (not moved or resized
        since)."""
        d = self._dock
        return bool(d.isFloating() and self._max_rect is not None and d.geometry() == self._max_rect)

    def toggle_maximized(self) -> None:
        """Maximize a floating panel to its screen's work area, or give it back the size and
        place it had."""
        d = self._dock
        if not d.isFloating():
            return
        if self.is_maximized():
            rect, self._normal_rect, self._max_rect = self._normal_rect, None, None
            if rect is not None:
                d.setGeometry(rect)
        else:
            scr = d.screen() or QtWidgets.QApplication.primaryScreen()
            if scr is None:
                return
            self._normal_rect = QtCore.QRect(d.geometry())
            d.setGeometry(scr.availableGeometry())
            self._max_rect = QtCore.QRect(d.geometry())
        self.sync()

    def eventFilter(self, obj, ev):  # noqa: N802 -- Qt naming
        if obj is self._dock and ev.type() in (QtCore.QEvent.Resize, QtCore.QEvent.Move):
            self._sync_max()
        return super().eventFilter(obj, ev)

    def _sync_max(self) -> None:
        d = self._dock
        self.max_btn.setVisible(d.isFloating())
        on = self.is_maximized()
        self.max_btn.setIcon(icon(ICONS["restore" if on else "max"]))
        self.max_btn.setToolTip("Give the panel its size again" if on else "Make the panel fill the screen")
        self.max_btn.setAccessibleName("Restore" if on else "Maximize")

    def sync(self) -> None:
        """The buttons for the panel's state and features."""
        if self.folded:
            return
        d = self._dock
        f = d.features()
        floating = d.isFloating()
        self.float_btn.setVisible(bool(f & QtWidgets.QDockWidget.DockWidgetFloatable))
        self.float_btn.setIcon(icon(ICONS["dock" if floating else "float"]))
        self.float_btn.setToolTip(
            "Dock the panel again (or double-click its title)"
            if floating
            else "Make the panel a window of its own (or drag its title)"
        )
        self.float_btn.setAccessibleName("Dock" if floating else "Float")
        self.close_btn.setVisible(bool(f & QtWidgets.QDockWidget.DockWidgetClosable))
        self.close_btn.setIcon(icon(ICONS["close"]))
        self.close_btn.setToolTip("Close the panel")
        self._sync_max()
        self._sync_label()

    def changeEvent(self, ev):  # noqa: N802 -- Qt naming
        if ev.type() in (QtCore.QEvent.PaletteChange, QtCore.QEvent.StyleChange):
            self.sync()  # (a theme switch: the glyphs in the new colour)
        super().changeEvent(ev)

    # (no mouse handlers: an ignored press / move / double-click goes to the dock)


class TabCorner(QtWidgets.QWidget):
    """Float and Close of the panel shown in a tab group, at the right end of the group's tab
    row: the panels' own title rows then fold away (one row less, the panel's name is on its
    tab already). When the tabs leave no room for it, it hides and the rows come back."""

    def __init__(self, tabbar: QtWidgets.QTabBar, window: QtWidgets.QMainWindow):
        super().__init__(tabbar)
        self.setObjectName("DockTabCorner")
        self._bar = tabbar
        self._win = window
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.float_btn = self._button("Float", ICONS["float"], "Make the panel a window of its own")
        self.float_btn.clicked.connect(self._float)
        self.close_btn = self._button("Close", ICONS["close"], "Close the panel")
        self.close_btn.clicked.connect(self._close)
        lay.addWidget(self.float_btn)
        lay.addWidget(self.close_btn)
        tabbar.installEventFilter(self)

    def _button(self, name: str, glyph: str, tip: str) -> QtWidgets.QToolButton:
        b = QtWidgets.QToolButton(self)
        b.setAutoRaise(True)
        b.setAccessibleName(name)
        b.setToolTip(tip)
        b.setFocusPolicy(QtCore.Qt.NoFocus)
        b.setIcon(icon(glyph))
        n = _scaled(TITLE_COMPACT)[1]
        b.setIconSize(QtCore.QSize(n, n))
        return b

    def dock(self) -> Optional[QtWidgets.QDockWidget]:
        """The panel whose tab is current."""
        i = self._bar.currentIndex()
        return _dock_titled(self._win, self._bar.tabText(i)) if i >= 0 else None

    def _float(self) -> None:
        d = self.dock()
        if d is not None:
            d.setFloating(True)

    def _close(self) -> None:
        d = self.dock()
        if d is not None:
            d.close()

    def fits(self) -> bool:
        """The tabs leave room for the buttons at the row's right end."""
        n = self._bar.count()
        if n <= 0:
            return False
        used = max(self._bar.tabRect(i).right() for i in range(n)) + 1
        return used + self.sizeHint().width() + 4 <= self._bar.width()

    def place(self) -> None:
        sh = self.sizeHint()
        bar = self._bar
        self.setGeometry(
            bar.width() - sh.width() - 2, max(0, (bar.height() - sh.height()) // 2), sh.width(), sh.height()
        )
        self.raise_()

    def changeEvent(self, ev):  # noqa: N802 -- Qt naming
        if ev.type() in (QtCore.QEvent.PaletteChange, QtCore.QEvent.StyleChange):
            self.float_btn.setIcon(icon(ICONS["float"]))
            self.close_btn.setIcon(icon(ICONS["close"]))
        super().changeEvent(ev)

    def eventFilter(self, obj, ev):  # noqa: N802 -- Qt naming
        if obj is self._bar and ev.type() in (
            QtCore.QEvent.Resize,
            QtCore.QEvent.Show,
            QtCore.QEvent.Hide,
            QtCore.QEvent.LayoutRequest,
        ):
            _refresh_later(self._win)
        return False


def _plain(title: str) -> str:
    return title.replace("&", "")


def _dock_titled(window, title: str) -> Optional[QtWidgets.QDockWidget]:
    """The docked panel of ``window`` named ``title`` that sits in a tab group."""
    want = _plain(title)
    for d in window.findChildren(QtWidgets.QDockWidget, options=QtCore.Qt.FindDirectChildrenOnly):
        if _plain(d.windowTitle()) == want and not d.isFloating():
            return d
    return None


def _dock_tab_bars(window) -> list:
    """The tab rows of ``window``'s panel groups (the main window makes them as its own
    children; the ones it keeps unused are hidden)."""
    titles = {
        _plain(d.windowTitle())
        for d in window.findChildren(QtWidgets.QDockWidget, options=QtCore.Qt.FindDirectChildrenOnly)
    }
    out = []
    for tb in window.findChildren(QtWidgets.QTabBar, options=QtCore.Qt.FindDirectChildrenOnly):
        n = tb.count()
        if n and tb.isVisibleTo(window) and all(_plain(tb.tabText(i)) in titles for i in range(n)):
            out.append(tb)
    return out


def _refresh_later(window) -> None:
    """:func:`refresh_titles` once the main window has laid its panels out (many signals in a
    row ask for one refresh)."""
    if window.__dict__.get("_ctg_dock_titles_due"):
        return
    window.__dict__["_ctg_dock_titles_due"] = True

    def run():
        window.__dict__["_ctg_dock_titles_due"] = False
        try:
            refresh_titles(window)
        except RuntimeError:  # swallow-ok: the window is being closed
            pass

    QtCore.QTimer.singleShot(0, window, run)


def install(dock: QtWidgets.QDockWidget) -> DockTitleBar:
    """Give ``dock`` the shared title bar (once)."""
    bar = dock.titleBarWidget()
    if isinstance(bar, DockTitleBar):
        return bar
    bar = DockTitleBar(dock)
    dock.setTitleBarWidget(bar)
    return bar


def set_dock_options(window: QtWidgets.QMainWindow) -> None:
    window.setDockOptions(DOCK_OPTIONS)


def install_all(window: QtWidgets.QMainWindow) -> None:
    """The dock options of ``window``, the title bar on each of its own docks and the
    Settings > Appearance > Panels choices."""
    set_dock_options(window)
    for d in window.findChildren(QtWidgets.QDockWidget, options=QtCore.Qt.FindDirectChildrenOnly):
        install(d)
    apply_settings(window)
    # (the panels are tabbed together after their bars are made: their names once laid out)
    window.tabifiedDockWidgetActivated.connect(lambda _d: refresh_titles(window))
    QtCore.QTimer.singleShot(0, window, lambda: refresh_titles(window))


def refresh_titles(window: QtWidgets.QMainWindow) -> None:
    """Each panel's title bar shows its name only when no tab shows it; a tab group's row
    carries Float and Close (:class:`TabCorner`) and its panels' title rows fold away."""
    carried = set()
    for tb in _dock_tab_bars(window):
        corner = tb.findChild(TabCorner, options=QtCore.Qt.FindDirectChildrenOnly)
        if corner is None:
            corner = TabCorner(tb, window)
        ok = corner.fits()
        corner.setVisible(ok)
        if ok:
            corner.place()
            carried.update(_plain(tb.tabText(i)) for i in range(tb.count()))
    for d in window.findChildren(QtWidgets.QDockWidget, options=QtCore.Qt.FindDirectChildrenOnly):
        bar = d.titleBarWidget()
        if isinstance(bar, DockTitleBar):
            bar.label.setText("" if bar.tabbed() else d.windowTitle())
            bar.set_folded(bar.tabbed() and _plain(d.windowTitle()) in carried)


def tab_position() -> str:
    """'top' or 'bottom' (ui/dock_tab_position; anything else is top)."""
    from ..prefs.settings import choice

    return choice("ui/dock_tab_position", TAB_POSITIONS, "top")


def compact_titles() -> bool:
    """ui/compact_dock_titles (on when unset or garbled)."""
    from ..prefs.settings import app_settings, stored_bool

    try:
        return stored_bool(app_settings().value("ui/compact_dock_titles", True), True)
    except Exception:  # noqa: BLE001 -- swallow-ok: a garbled setting reads as its default
        return True


def apply_settings(window: QtWidgets.QMainWindow) -> None:
    """Settings > Appearance > Panels on ``window``: the tabs of panels that share a side
    above or below them, and compact or roomy title bars on its own docks."""
    south = tab_position() == "bottom"
    pos = QtWidgets.QTabWidget.South if south else QtWidgets.QTabWidget.North
    if window.tabPosition(QtCore.Qt.LeftDockWidgetArea) != pos:
        window.setTabPosition(QtCore.Qt.AllDockWidgetAreas, pos)
    compact = compact_titles()
    for d in window.findChildren(QtWidgets.QDockWidget, options=QtCore.Qt.FindDirectChildrenOnly):
        bar = d.titleBarWidget()
        if isinstance(bar, DockTitleBar):
            bar.set_compact(compact)


def _apply_everywhere(window) -> None:
    """The Settings window changed a Panels choice: ``window`` (an editor window) and the
    Simulate window, whose panels have the same title bars."""
    apply_settings(window)
    try:
        from ..simulate.window import simulate_window

        sw = simulate_window(create=False)
    except Exception:  # noqa: BLE001 -- swallow-ok: no Simulate window then
        sw = None
    if sw is not None:
        apply_settings(sw)


def _register_hooks() -> None:
    from ..prefs import settings_pages as SP

    for key in ("ui/dock_tab_position", "ui/compact_dock_titles"):
        if _apply_everywhere not in SP.APPLY_HOOKS.get(key, []):
            SP.register_apply(key, _apply_everywhere)


_register_hooks()
