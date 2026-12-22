"""The window's two rows: the menu bar with Search, Compile, Simulate and Run at its right,
and under it the tool row, with the drawing tools and what the selection can do."""

from __future__ import annotations

from ..command_buttons import CommandButton, MenuButton, VariantButton
from ..main_window_base import QtCore, QtWidgets
from ..overflow_row import OverflowRow, RowBar, any_enabled
from ..style.theme import density, px


def _metrics() -> tuple:
    pad = px(5)
    return px(density("tool_row_h")) - 2 * pad, px(density("tool_icon")), pad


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

    # -- the tool row -------------------------------------------------------------------------
    def _build_tool_row(self) -> None:
        """The drawing tools from the left; at the right what the selection can do."""
        row = self.tool_row = OverflowRow("Tools", self, reserve=3)
        row.keep_menu(
            "left",
            "More tools",
            lambda: self.modern_v34_actions + [None] + self.insert_actions + [None] + self.legacy_actions,
        )
        row.left.connect(self.focus_page)
        self._add_drawing_tools(row)
        self._add_selection_commands(row)
        self._tool_bar = RowBar("Tools", "tb_tools", row, _metrics, self)
        self.addToolBar(self._tool_bar)
        from .. import help as _help

        _help.set_help(row, "the-window#the-tool-row")

    def _add_drawing_tools(self, row: OverflowRow) -> None:
        """Undo and Redo, the drawing tools, Genie, Library and the colours. What goes into
        the menu first: the colours, then the tools a page needs least; Undo and Select
        always stay."""
        t = self.tool_actions
        row.add(CommandButton(self.act_undo, "Undo"))
        row.add(CommandButton(self.act_redo, "Redo"), leave=7)
        row.add_group()
        row.add(CommandButton(t["select"]), unname=1)
        row.add(CommandButton(t["text"]), unname=1, leave=2)
        row.add(VariantButton("Line", [t["line"], t["freehand"]], "line"), unname=1, leave=3)
        shapes = [t[k] for k in ("rectangle", "ellipse", "rectangle_outline", "ellipse_outline")]
        row.add(VariantButton("Shape", shapes, "shape"), unname=1, leave=4)
        for k, leave in (("polygon", 11), ("pipe", 8), ("button", 10), ("number", 9)):
            row.add(CommandButton(t[k]), unname=1, leave=leave)
        row.add_group()
        row.add(CommandButton(self.act_paste_genie, "Genie"), unname=1, leave=6)
        library = [
            self.act_paste_symbol,
            self.act_paste_super,
            self.act_paste_composite,
            self.act_paste_flash,
            None,
            self.act_paste_linked,
            None,
            self.act_import,
        ]
        row.add(
            VariantButton("Library", [t["symbol"], t["symbol_set"]], "library", more=library),
            unname=1,
            leave=5,
        )
        row.add_group()
        from .. import help as _help
        from ..swatch_pair import SwatchPair

        self.new_colours = SwatchPair(self.new_object_colours, self)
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
        row.add(self.new_colours, leave=12, title="Colours of New Objects", entries=lambda: colours)
        self._update_colour_button()

    def _add_selection_commands(self, row: OverflowRow) -> None:
        """What the selection can do now: a button shows while one of its commands can run.
        What goes into the menu first: the text's details, then what has a key everyone
        knows; Delete always stays."""

        def add(button, leave=0, unname=0):
            row.add(
                button,
                side="right",
                leave=leave,
                unname=unname,
                wanted=lambda: any_enabled(button.commands()),
            )

        def menu(label, face, tip, actions):
            return MenuButton(label, face.icon(), tip, lambda: actions)

        bold, italic, underline, strikeout = self.text_flag_actions
        row.add_group("right")
        add(CommandButton(self.act_genie_params, "Parameters"), leave=1, unname=1)
        add(CommandButton(self.act_edit_text, "Edit Text"), leave=6, unname=6)
        add(CommandButton(self.act_font_dialog, "Font"), leave=5, unname=5)
        add(CommandButton(bold), leave=10)
        add(CommandButton(italic), leave=11)
        add(CommandButton(underline), leave=12)
        text_look = self.justify_actions + [None, strikeout, None] + self.effect_actions
        add(menu("Justify", self.justify_actions[0], "Justify the text, and its effect", text_look), leave=13)
        row.add_group("right")
        align = self.align_actions + [None, self.act_align_dialog, self.act_same_size]
        add(menu("Align", self.align_actions[0], "Line the selected objects up", align), leave=2, unname=2)
        spread = [self.act_dist_h, self.act_dist_v, None, self.act_space_equally, self.act_arrange_grid]
        add(menu("Distribute", self.act_dist_h, "Space the selected objects out", spread), leave=9, unname=4)
        order = [self.act_front, self.act_fwd, self.act_bwd, self.act_back]
        add(
            menu("Order", self.act_front, "In front of other objects, or behind them", order),
            leave=3,
            unname=3,
        )
        turn = [self.act_rot_cw, self.act_rot_ccw, None, self.act_flip_h, self.act_flip_v]
        add(menu("Rotate", self.act_rot_cw, "Turn or flip the selection", turn), leave=7, unname=7)
        row.add_group("right")
        add(CommandButton(self.act_group, "Group"), leave=8, unname=8)
        add(CommandButton(self.act_ungroup, "Ungroup"), leave=8, unname=8)
        add(CommandButton(self.act_dup, "Duplicate"), leave=4)
        add(CommandButton(self.act_del, "Delete"))

    def _sync_tool_row(self) -> None:
        """The row follows the selection; without a page there is no row."""
        self._tool_bar.setVisible(not self.nothing_open())
        self.tool_row.refresh()
