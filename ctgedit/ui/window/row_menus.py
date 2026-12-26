"""The buttons of the tool row with a look or a menu of their own: Select, Lock, Align To,
Styles."""

from __future__ import annotations

from ..command_buttons import MenuButton, SplitButton
from ..main_window_base import QtCore, QtGui, QtWidgets
from ..menu_heading import add_heading
from ..style import tips
from ..style.theme import color, px


def _marked(button, path_of, colour: str) -> QtGui.QIcon:
    """The icon of ``button`` with a mark at its lower right: ``path_of(x, y, s)`` its shape
    in a square of ``s`` px."""
    on = QtGui.QIcon.On if button.isChecked() else QtGui.QIcon.Off
    pm = button.icon().pixmap(button.iconSize(), button.devicePixelRatioF(), QtGui.QIcon.Normal, on)
    w, h = button.iconSize().width(), button.iconSize().height()
    s = w * 0.55
    path = path_of(w - s, h - s, s)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    # (cut out of the icon, so the two do not run together)
    p.setCompositionMode(QtGui.QPainter.CompositionMode_Clear)
    p.setPen(QtGui.QPen(QtCore.Qt.black, max(2.0, w * 0.16)))
    p.drawPath(path)
    p.setCompositionMode(QtGui.QPainter.CompositionMode_SourceOver)
    p.fillPath(path, color(colour))
    p.end()
    return QtGui.QIcon(pm)


def _funnel(x: float, y: float, s: float) -> QtGui.QPainterPath:
    points = ((0, 0), (1, 0), (0.62, 0.48), (0.62, 1), (0.38, 0.82), (0.38, 0.48))
    path = QtGui.QPainterPath()
    path.addPolygon(QtGui.QPolygonF([QtCore.QPointF(x + s * fx, y + s * fy) for fx, fy in points]))
    path.closeSubpath()
    return path


def _dot(x: float, y: float, s: float) -> QtGui.QPainterPath:
    path = QtGui.QPainterPath()
    path.addEllipse(QtCore.QRectF(x + s * 0.2, y + s * 0.2, s * 0.8, s * 0.8))
    return path


class SelectButton(SplitButton):
    """The Select tool; its arrow has what a click or a box can select. A funnel on the
    icon says that Select Only leaves something out."""

    def __init__(self, select: QtGui.QAction, only, box, parent=None):
        """``only``, ``box``: the choices of Select Only and Selection Box."""
        self._only = only
        self._sections = (("Select only", only), ("Selection box", box))
        super().__init__(select, "Select", only.actions + [None] + box.actions, parent)
        only.currentIndexChanged.connect(self._mark)
        self._mark()

    def build_menu(self, menu: QtWidgets.QMenu) -> None:
        for title, choice in self._sections:
            add_heading(menu, title)
            for a in choice.actions:
                menu.addAction(a)

    def limited(self) -> bool:
        """Select Only is not Everything."""
        return self._only.currentIndex() > 0

    def _mark(self, _k: int = 0) -> None:
        what = self._only.currentText().lower()
        self.setProperty(tips.TIP_TEXT_PROP, "Only %s can be selected." % what if self.limited() else "")
        self.setAccessibleName("Select, only %s" % what if self.limited() else "Select")
        self.update()

    def initStyleOption(self, opt) -> None:  # noqa: N802 -- Qt naming
        super().initStyleOption(opt)
        if self.limited():
            opt.icon = _marked(self, _funnel, "warn")


class LockButton(SplitButton):
    """Lock or Unlock, as the selection needs; with nothing selected a click opens the menu."""

    def __init__(self, action: QtGui.QAction, more, selected, parent=None):
        """``selected()``: something is selected."""
        self._selected = selected
        super().__init__(action, "Lock", more, parent)

    def mousePressEvent(self, e) -> None:  # noqa: N802 -- Qt naming
        if e.button() == QtCore.Qt.LeftButton and not self._selected():
            self.showMenu()
            return
        super().mousePressEvent(e)

    def keyPressEvent(self, e) -> None:  # noqa: N802 -- Qt naming
        keys = (QtCore.Qt.Key_Space, QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter)
        if e.key() in keys and not self._selected():
            self.showMenu()
            return
        super().keyPressEvent(e)


class AlignToButton(MenuButton):
    """What the Align commands align to. A dot on the icon says that it is not the
    selection."""

    def __init__(self, icon: QtGui.QIcon, align_to, parent=None):
        """``align_to``: the choices of Align To."""
        self._to = align_to
        super().__init__("Align To", icon, "", lambda: align_to.actions, parent)
        self.setProperty("alwaysOn", True)
        align_to.currentIndexChanged.connect(self._mark)
        self._mark()

    def _mark(self, _k: int = 0) -> None:
        to = self._to.currentText().lower().removeprefix("align to ")
        self.describe("Align To", "The Align commands line objects up with %s." % to)
        self.update()

    def initStyleOption(self, opt) -> None:  # noqa: N802 -- Qt naming
        super().initStyleOption(opt)
        if self._to.currentIndex() > 0:
            opt.icon = _marked(self, _dot, "accent")


class StylesButton(MenuButton):
    """The named styles as tiles, then Copy / Paste Appearance and the styles' commands.
    ``win``: the editor window (its StyleCommands)."""

    #: tiles in one line of the menu
    COLUMNS = 5

    def __init__(self, win, icon: QtGui.QIcon, parent=None):
        self._win = win
        super().__init__(
            "Styles", icon, "Give the selection a style, or copy its look.", self._commands, parent
        )
        self.setProperty("alwaysOn", True)  # (Manage Styles needs no selection)
        self.menu().aboutToHide.connect(win._styles_menu_hidden)

    def _commands(self) -> list:
        w = self._win
        looks = [w.act_copy_appearance, w.act_paste_appearance, w.act_copy_animation, w.act_paste_animation]
        styles = list(w.style_actions().values())
        return styles + ([None] if styles else []) + looks + [None, w.act_save_style, w.act_manage_styles]

    def fill(self) -> None:
        self._win._rebuild_styles_menu()  # (the styles as they are now, and which can run)
        menu = self.menu()
        menu.clear()
        styles = self._win.style_actions()
        if styles:
            menu.addAction(self._tiles(menu))
            menu.addSeparator()
        for a in self._commands()[len(styles) :]:
            if a is not None:
                menu.addAction(a)
            elif not menu.isEmpty():
                menu.addSeparator()

    def _tiles(self, menu: QtWidgets.QMenu) -> QtWidgets.QWidgetAction:
        from ..panels.styles_gallery import StylesGallery

        w = self._win
        tiles = StylesGallery(
            menu,
            actions_fn=w.style_actions,
            preview_fn=w.preview_style,
            menu_fn=w.style_menu_for,
            page_colour_fn=w._page_colour,
        )
        for t in tiles.tiles:
            t.clicked.connect(menu.close)
        lay, pad = tiles.layout(), px(6)
        lay.setContentsMargins(pad, pad // 2, pad, pad // 2)
        n = min(self.COLUMNS, len(tiles.tiles))
        width = n * tiles.tiles[0].width() + (n - 1) * lay.spacing() + 2 * pad
        tiles.setFixedSize(width, lay.heightForWidth(width))
        out = QtWidgets.QWidgetAction(menu)
        out.setDefaultWidget(tiles)
        return out
