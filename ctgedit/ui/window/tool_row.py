"""The menu bar with Search, Compile, Simulate and Run at its right, and under it the tool row:
the drawing tools and what the selection can do."""

from __future__ import annotations

from ..command_buttons import CommandButton, MenuButton, SplitButton, VariantButton
from ..main_window_base import QtCore, QtWidgets
from ..overflow_row import RowBar
from ..style.theme import density, icon, px
from ..tool_band import ToolBand
from .row_menus import AlignToButton, LockButton, SelectButton, StylesButton


def _metrics() -> tuple:
    return px(density("tool_h")), px(density("tool_icon")), px(5)


class _HeaderCommands(QtWidgets.QWidget):
    """The Search field and the command buttons at the right end of the menu bar."""

    def __init__(self, widgets, bar: QtWidgets.QMenuBar):
        super().__init__(bar)
        self.setObjectName("HeaderCommands")
        self._buttons = [w for w in widgets if isinstance(w, CommandButton)]
        lay = QtWidgets.QHBoxLayout(self)
        for w in widgets:
            lay.addWidget(w)
        for b in self._buttons:
            b.setFocusPolicy(QtCore.Qt.TabFocus)
        self._theme_changed()

    def _theme_changed(self) -> None:
        self.layout().setContentsMargins(0, 0, px(4), 0)
        self.layout().setSpacing(px(2))
        # (as high as the menus' names, so they stand on one line)
        h = self.parentWidget().fontMetrics().height() + 2 * density("menubar_pad")
        for b in self._buttons:
            b.set_metrics(h, px(16))


class _ToolBar(RowBar):
    """The tool row's bar."""

    def _theme_changed(self) -> None:
        self.row.set_big_icon(px(density("tool_icon_big")))
        super()._theme_changed()


class ToolRow:
    """MainWindow's tool row and the commands beside its menus."""

    # -- the commands at the right of the menu bar ------------------------------------------
    def _build_header(self) -> None:
        """Search (Ctrl+K), Compile, Simulate and Run at the right end of the menu bar."""
        from ..dialog.palette import HeaderSearch

        bar = self.menuBar()
        self.header_search = HeaderSearch(self)
        self.header_buttons = [
            CommandButton(self.act_compile, "Compile"),
            CommandButton(self.act_simulate, "Simulate"),
            CommandButton(self.act_run, "Run"),
        ]
        bar.setCornerWidget(
            _HeaderCommands([self.header_search] + self.header_buttons, bar), QtCore.Qt.TopRightCorner
        )
        self.header_search.set_companions(bar, self.header_buttons)
        # (Qt's button for the menus a very narrow window has no room for)
        rest = bar.findChild(QtWidgets.QToolButton, "qt_menubar_ext_button")
        if rest is not None:
            rest.setIcon(icon("more"))
            rest.setAccessibleName("More menus")
            rest.setIconSize(QtCore.QSize(12, 12))  # (the width Qt gives it)
            rest.setStyleSheet("padding: 0px; border: none;")

    # -- the tool row -------------------------------------------------------------------------
    def _build_tool_row(self) -> None:
        """The tools, then what the selection can do. In a narrow window the numbers say what
        gives way first, names (``unname``) and whole groups (``fold``) on one scale: the names
        of what the icon says well, then the text's details, last the drawing tools."""
        row = self.tool_row = ToolBand("Tools", self)
        row.left.connect(self.focus_page)
        self._add_select_tools(row)
        self._add_drawing_tools(row)
        self._add_colours(row)
        self._add_object_commands(row)
        self._add_arrange_commands(row)
        self._add_text_commands(row)
        self._tool_bar = _ToolBar("Tools", "tb_tools", row, _metrics, self)
        self.addToolBar(self._tool_bar)
        from .. import help as _help

        _help.set_help(row, "the-window#the-tool-row")

    def _add_select_tools(self, row: ToolBand) -> None:
        """Undo, Redo, Select, Find and Lock: these always stay."""
        row.add_group()
        row.add_stack(CommandButton(self.act_undo, "Undo"), CommandButton(self.act_redo, "Redo"))
        row.add_group()
        row.add_big(SelectButton(self.tool_actions["select"], self.sel_filter, self.sel_marquee))
        locks = [self.act_lock_background, None, self.act_unlock_all, None, self.act_break_lock]
        row.add_stack(
            SplitButton(self.act_find, "Find", [self.act_replace, self.act_goto]),
            LockButton(self.act_lock_toggle, locks, lambda: bool(self._sel)),
            unname=5,
        )

    def _add_drawing_tools(self, row: ToolBand) -> None:
        t = self.tool_actions
        row.add_group("Draw", t["rectangle"].icon(), fold=1, leave=2, tip="The drawing tools.")
        row.add_big(
            CommandButton(t["text"]),
            VariantButton("Line", [t["line"], t["freehand"]], "line"),
            VariantButton("Rectangle", [t["rectangle"], t["rectangle_outline"]], "rectangle"),
            VariantButton("Ellipse", [t["ellipse"], t["ellipse_outline"]], "ellipse"),
        )
        row.add_stack(CommandButton(t["polygon"]), CommandButton(t["pipe"]), unname=6)
        row.add_stack(CommandButton(t["button"]), CommandButton(t["number"]), unname=6)
        row.add_group(
            "Place", self.act_paste_genie.icon(), fold=2, leave=1, tip="Genies, symbols and other objects."
        )
        genies = [self.act_paste_super, self.act_paste_composite]
        symbols = [t["symbol_set"], self.act_paste_flash, None, self.act_paste_linked, None, self.act_import]

        def others() -> list:
            return self.modern_v34_actions + [None] + self.insert_actions + [None] + self.legacy_actions

        row.add_big(
            SplitButton(self.act_paste_genie, "Genie", genies),
            SplitButton(t["symbol"], "Symbol", symbols),
            MenuButton("Insert", t["trend"].icon(), "Trends, Cicode objects, controls and more.", others),
        )

    def _add_colours(self, row: ToolBand) -> None:
        from .. import help as _help
        from ..colour_swatches import ColourSwatches

        self.new_colours = ColourSwatches(self.shown_colours, self)
        self.new_colours.partClicked.connect(self._on_swatch_part)
        _help.set_help(self.new_colours, "drawing#the-look-of-new-objects")
        colours = [
            self.act_new_fill_colour,
            self.act_new_line_colour,
            self.act_new_text_colour,
            self.act_new_colours_swap,
            None,
            self.act_new_no_fill,
            self.act_new_colours_auto,
        ]
        row.add_group("Colours of New Objects", leave=5)
        row.add_widget(self.new_colours, lambda: colours)

    def _add_object_commands(self, row: ToolBand) -> None:
        """What every object has, then a genie's own."""
        row.add_group("Object", self.act_obj_props.icon(), fold=3, leave=3, tip="Commands for the selection.")
        row.add_stack(
            CommandButton(self.act_obj_props, "Properties"),
            StylesButton(self, self.act_manage_styles.icon()),
            unname=8,
        )
        row.add_stack(
            CommandButton(self.act_dup, "Duplicate"), CommandButton(self.act_del, "Delete"), unname=10
        )
        row.add_stack(
            CommandButton(self.act_genie_params, "Parameters"),
            CommandButton(self.act_edit_definition, "Edit Definition"),
            unname=9,
        )

    def _add_arrange_commands(self, row: ToolBand) -> None:
        row.add_group("Align", self.align_actions[0].icon(), fold=4, leave=4, tip="Align, space and group.")
        lefts, tops = self.align_actions[:3], self.align_actions[3:]
        for one, two in zip(lefts, tops):
            row.add_stack(CommandButton(one), CommandButton(two))
        row.add_stack(CommandButton(self.act_dist_h), CommandButton(self.act_dist_v))
        more = [self.act_align_dialog, self.act_same_size, self.act_space_equally, self.act_arrange_grid]
        more += [None, self.act_adjust]
        row.add_stack(
            AlignToButton(self.act_align_dialog.icon(), self.align_to),
            MenuButton(
                "Spacing", self.act_space_equally.icon(), "Space, size and place objects.", lambda: more
            ),
            unname=12,
        )
        row.add_stack(
            CommandButton(self.act_group, "Group"), CommandButton(self.act_ungroup, "Ungroup"), unname=11
        )
        row.add_group("Order", self.act_front.icon(), fold=4, leave=6, tip="In front of others, or behind.")
        row.add_stack(
            CommandButton(self.act_front, "To Front"), CommandButton(self.act_back, "To Back"), unname=13
        )
        row.add_stack(
            CommandButton(self.act_fwd, "Forward"), CommandButton(self.act_bwd, "Backward"), unname=13
        )
        row.add_group("Rotate", self.act_rot_cw.icon(), fold=4, leave=7, tip="Turn or flip the selection.")
        row.add_stack(CommandButton(self.act_rot_ccw), CommandButton(self.act_rot_cw))
        row.add_stack(CommandButton(self.act_flip_h), CommandButton(self.act_flip_v))

    def _add_text_commands(self, row: ToolBand) -> None:
        bold, italic, underline, strikeout = self.text_flag_actions
        left, centre, right = self.justify_actions
        row.add_group("Text Style", self.act_font_dialog.icon(), fold=7, leave=8, tip="How the text looks.")
        row.add_stack(
            CommandButton(self.act_edit_text, "Edit Text"),
            CommandButton(self.act_font_dialog, "Font"),
            unname=8,
        )
        row.add_stack(CommandButton(bold), CommandButton(left))
        row.add_stack(CommandButton(italic), CommandButton(centre))
        row.add_stack(CommandButton(underline), CommandButton(right))
        effect = MenuButton(
            "Effect", self.effect_actions[1].icon(), "The text's effect.", lambda: self.effect_actions
        )
        row.add_stack(CommandButton(strikeout), effect)

    def _sync_tool_row(self) -> None:
        """The row says what can run now; without a page there is no row."""
        self._tool_bar.setVisible(not self.nothing_open())
        self.new_colours.refresh()
        self.tool_row.refresh()
