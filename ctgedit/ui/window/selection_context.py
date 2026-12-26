"""What the selection is, the commands that go with it, and the toolbar beside it."""

from __future__ import annotations

from ..main_window_base import QtCore, QtWidgets

#: the selection toolbar comes back this long after the last scroll, zoom or edit
HUD_DELAY_MS = 250


class SelectionContext:
    """The selection's kinds, its context menu and commands, and the selection toolbar."""

    def _classify_selection(self) -> set:
        """What the selection holds: 'TEXT' (a text, number or button), 'GENIE'."""
        from ...model.document import ObjectKind

        traits = set()
        if self.doc is None:
            return traits
        page = self.doc.page
        for i in self._sel:
            if not 0 <= i < len(page.objects):
                continue
            kind = page.objects[i].kind
            if "TEXT" not in traits and kind in (ObjectKind.TEXT, ObjectKind.NUMBER, ObjectKind.BUTTON):
                traits.add("TEXT")
            if "GENIE" not in traits and page.nearest_genie(i) is not None:
                traits.add("GENIE")
            if len(traits) == 2:
                break
        return traits

    def selection_commands(self) -> list:
        """The commands of what is selected, the most used first: a text's, a genie's (the
        search lists them before anything is typed)."""
        traits = self._classify_selection()
        out = []
        if "TEXT" in traits:
            out += [self.act_font_dialog, self.act_edit_text]
            out += self.text_flag_actions + self.justify_actions + self.effect_actions
        if "GENIE" in traits:
            out += [self.act_genie_params, self.act_replace_genie, self.act_cut_link, self.act_copy_to_lib]
        return out

    def _schedule_hud(self, *_args) -> None:
        """(Re)show the selection HUD once the view settles -- after a
        selection change, an edit commit (drag / nudge / resize hid it), a
        zoom or a scroll (it would otherwise float at a stale spot)."""
        hud = getattr(self, "hud", None)
        if hud is None:
            return
        if not (self._sel and self.doc is not None) or not self.act_selection_hud.isChecked():
            hud.hide()
            return
        t = getattr(self, "_hud_timer", None)
        if t is None:
            t = self._hud_timer = QtCore.QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(self._show_hud)
        if hud.isVisible() and _args:
            hud.hide()  # moving view: hide until it settles
        t.start(HUD_DELAY_MS)

    def _show_hud(self) -> None:
        if (
            not self._sel
            or self.doc is None
            or getattr(self.view, "_resizing", None)
            or QtWidgets.QApplication.mouseButtons() != QtCore.Qt.NoButton
        ):
            return
        if not self.act_selection_hud.isChecked():
            return
        box = self.doc.selection_extent(self._sel)
        if box is None:
            return
        l, t, r, b = box
        roots = {self.doc.root_of(i) for i in self._sel}
        genie = len(roots) == 1 and self.doc.page.objects[next(iter(roots))].is_genie
        self.hud.set_primary(self.act_genie_params if genie else self.act_obj_props)
        skip = set()
        for root in roots:
            skip.update(self.doc.page.subtree(root))
        self.hud.show_for_rect(QtCore.QRectF(l, t, r - l, b - t), skip)

    def _toggle_selection_hud(self, on: bool) -> None:
        """View > Canvas > Show Selection Toolbar."""
        if on:
            self._schedule_hud()
        elif getattr(self, "hud", None) is not None:
            self.hud.hide()

    def _context_menu(self, global_pos: QtCore.QPoint, indices: list) -> None:
        """The canvas's right-click menu: its sections (window/context_menu.py)."""
        from . import context_menu

        context_menu.show_canvas_menu(self, global_pos, indices)
