"""The buttons of the window's commands: one command, one with more under its arrow, the last
used of a few, a menu."""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from .prefs.settings import app_settings
from .style import tips
from .style.accessibility import spoken


def announce(button: QtWidgets.QAbstractButton, action: QtGui.QAction, suffix: str = "") -> None:
    """Name ``button`` after ``action`` for screen readers, now and whenever
    the action changes (its text, tip, key or checked state), and give it the rich tool
    tip (ui/style/tips.py)."""

    def sync(b=button, a=action):
        try:
            face = b.defaultAction() if isinstance(b, QtWidgets.QToolButton) else None
            if face is not None and face is not a:
                return  # a split button showing another variant
            # set only what changed: every set is a NameChanged event for a
            # screen reader, and 'changed' also fires on each check / enable
            name = spoken(a.text() or a.iconText()) + suffix
            if b.accessibleName() != name:
                b.setAccessibleName(name)
            tip = spoken(a.toolTip()) if a.toolTip() else ""
            desc = (a.toolTip() if tip and tip != spoken(a.text()) else a.statusTip()) or ""
            key = tips.accessible_shortcut(a)
            if key:
                desc = ("%s. %s" % (desc.rstrip(". "), key)) if desc else key
            if b.accessibleDescription() != desc:
                b.setAccessibleDescription(desc)
        except RuntimeError:  # the button is gone
            pass

    sync()
    tips.install(button)
    done = getattr(button, "_ctg_announced", None)
    if done is None:
        done = button._ctg_announced = set()
    if id(action) not in done:
        done.add(id(action))
        action.changed.connect(sync)


def fill_menu(menu: QtWidgets.QMenu, entries) -> None:
    """``entries`` into ``menu``: commands, None (a separator) and menus."""
    for e in entries:
        if e is None:
            menu.addSeparator()
        elif isinstance(e, QtWidgets.QMenu):
            menu.addMenu(e)
        else:
            menu.addAction(e)


class RowButton(QtWidgets.QToolButton):
    """A button of a row that shows its icon alone, or its icon and a short name.

    The name is the button's own ('Compile' for Compile Project): the tool tip and the
    accessible name say the command's full one."""

    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self._label = label
        self._named = False
        self._under = False
        self.setProperty("rowButton", True)
        self.setAutoRaise(True)
        self.setFocusPolicy(QtCore.Qt.NoFocus)  # (the row gives one of its buttons the Tab stop)
        self.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)

    def label(self) -> str:
        return self._label

    def named(self) -> bool:
        return self._named

    def set_named(self, on: bool) -> None:
        """Show the name beside the icon."""
        self._named = bool(on)
        beside = QtCore.Qt.ToolButtonTextUnderIcon if self._under else QtCore.Qt.ToolButtonTextBesideIcon
        self.setToolButtonStyle(beside if self._named else QtCore.Qt.ToolButtonIconOnly)

    def set_under(self, on: bool) -> None:
        """A big button: its name always shows, under the icon."""
        self._under = bool(on)
        self.setProperty("bigButton", self._under)
        self.set_named(True)

    def set_metrics(self, height: int, icon: int) -> None:
        """Its height and its icon (px). An icon alone is at least as wide as the button is
        high."""
        self.setIconSize(QtCore.QSize(icon, icon))
        self.setFixedHeight(height)
        self.setMinimumWidth(height if not self._under else round(height * 0.8))

    def actionEvent(self, e) -> None:  # noqa: N802 -- Qt naming
        # (Qt copies the action's texts onto the button each time the action changes)
        super().actionEvent(e)
        self._own_texts()

    def _own_texts(self) -> None:
        """The button's name, and no status tip: the tool tip says the same, and the status
        bar keeps its message while the pointer crosses the row."""
        if self.text() != self._label:
            self.setText(self._label)
        self.setStatusTip("")

    def commands(self) -> list:
        """What an overflow menu lists for the button: its commands (None = a separator)."""
        a = self.defaultAction()
        return [a] if a is not None else []


class CommandButton(RowButton):
    """One command."""

    def __init__(self, action: QtGui.QAction, label: str = "", parent=None):
        super().__init__(label or tips.command_name(action), parent)
        self.setDefaultAction(action)
        self._own_texts()
        announce(self, action)


class SplitButton(CommandButton):
    """One command, and others that go with it under its arrow."""

    def __init__(self, action: QtGui.QAction, label: str, more, parent=None):
        super().__init__(action, label, parent)
        self._more = list(more)
        self.setPopupMode(QtWidgets.QToolButton.MenuButtonPopup)
        menu = QtWidgets.QMenu(self)
        self.build_menu(menu)
        self.setMenu(menu)

    def build_menu(self, menu: QtWidgets.QMenu) -> None:
        fill_menu(menu, self._more)

    def commands(self) -> list:
        return [self.defaultAction()] + self._more


class VariantButton(RowButton):
    """A few commands of one kind (Rectangle, Ellipse ...): the face is the one used last
    (kept), the arrow lists them all. A tool picked elsewhere (its key, the menu) becomes
    the face too, so the button shows the tool that is active."""

    def __init__(self, label: str, actions, settings_key: str, more=(), parent=None):
        super().__init__(label, parent)
        self._actions = list(actions)
        #: commands of the arrow's menu that never become the face
        self._more = list(more)
        self._key = "ui/variant/" + settings_key
        self.setPopupMode(QtWidgets.QToolButton.MenuButtonPopup)
        menu = QtWidgets.QMenu(self)
        fill_menu(menu, self.commands())
        self.setMenu(menu)
        last = app_settings().value(self._key, "", type=str)
        self._face(next((a for a in self._actions if a.text() == last), self._actions[0]))
        for a in self._actions:
            a.toggled.connect(lambda on, a=a: self._remember(a) if on else None)
            if not a.isCheckable():
                a.triggered.connect(lambda _=False, a=a: self._remember(a))

    def _face(self, action: QtGui.QAction) -> None:
        self.setDefaultAction(action)
        self._own_texts()
        announce(self, action, ", more choices")

    def _remember(self, action: QtGui.QAction) -> None:
        if self.defaultAction() is not action:
            self._face(action)
        app_settings().setValue(self._key, action.text())

    def commands(self) -> list:
        return self._actions + ([None] + self._more if self._more else [])


class MenuButton(RowButton):
    """A button that opens a menu of commands. ``entries_fn`` gives them each time it
    opens."""

    def __init__(self, label: str, icon: QtGui.QIcon, tip: str, entries_fn, parent=None):
        super().__init__(label, parent)
        self._entries_fn = entries_fn
        self._own_texts()
        self.setIcon(icon)
        self.setProperty("ctgMenu", True)  # (room for its arrow)
        self.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        menu = QtWidgets.QMenu(self)
        menu.aboutToShow.connect(self.fill)
        self.setMenu(menu)
        self.describe(label, tip)
        tips.install(self)

    def describe(self, name: str, text: str = "") -> None:
        """Its name and sentence, for its tool tip and a screen reader."""
        self.setAccessibleName(name)
        self.setAccessibleDescription(text)
        self.setProperty(tips.TIP_NAME_PROP, name)
        self.setProperty(tips.TIP_TEXT_PROP, text)

    def fill(self) -> None:
        self.menu().clear()
        fill_menu(self.menu(), self.commands())

    def commands(self) -> list:
        return list(self._entries_fn())


def overflow_button(tip: str, entries_fn, parent=None) -> MenuButton:
    """The '…' button at the end of a row: what does not fit there."""
    from .style.glyphs_nav import icon as nav_icon

    b = MenuButton("More", nav_icon("overflow"), "", entries_fn, parent)
    b.describe(tip)
    b.setProperty("ctgMenu", False)
    b.setProperty("bareMenu", True)  # (the dots say 'menu' by themselves)
    return b
