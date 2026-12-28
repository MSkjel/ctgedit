"""What a double-click on an object opens: its parameters, its text or its properties."""

from __future__ import annotations


class ObjectActivation:
    """A double-click on the canvas and in the Objects panel, and the sheet it opens."""

    def _on_object_activated(self, index: int) -> None:
        """Double-click acts on the top-level unit."""
        if self.doc is None or index >= len(self.doc.page.objects):
            return
        top = self.doc.root_of(index)
        copies = self._selected_copies()
        if top in copies:
            self._inputs_table(copies)
            return
        obj = self.doc.page.objects[top]
        self._on_dock_selection([top])
        if obj.is_genie:
            self._edit_genie(top, obj)
        else:
            # a symbol set opens its Symbol Set sheet (object_properties picks
            # it unless read-only); an object's own Touch / Keyboard records
            # are its commands, not members
            sheet = self.object_properties(top)
            if sheet is not None and self._value_shown(top):
                sheet.show_page("display_value")

    def _on_row_activated(self, index: int) -> None:
        """A double-click on an Objects panel row: the genie that row is or belongs to (one
        inside a group too), else the top-level unit, as on the canvas."""
        if self.doc is None or not 0 <= index < len(self.doc.page.objects):
            return
        g = self.doc.page.outermost_genie(index)
        if g is not None and g != self.doc.root_of(index):
            self._on_dock_selection([g])
            self._edit_genie(g, self.doc.page.objects[g])
            return
        self._on_object_activated(index)

    def _edit_genie_at(self, index: int) -> None:
        """The Properties panel's 'Edit genie parameters…': THAT genie's
        parameters -- not its top-level unit's, as a canvas double-click
        acts on (a genie inside a plain group would open the group's
        sheet)."""
        if self.doc is None or not 0 <= index < len(self.doc.page.objects):
            return
        obj = self.doc.page.objects[index]
        if obj.is_genie:
            self._edit_genie(index, obj)
        else:
            self._on_object_activated(index)

    def _member_reachable(self, index: int) -> bool:
        """May a Ctrl+double-click open this object's own sheet?"""
        if self.doc is None or not 0 <= index < len(self.doc.page.objects):
            return False
        root = self.doc.root_of(index)
        if self._is_template_obj(root):
            return index != root
        return not self._unit_locked(root)

    def _on_member_activated(self, index: int) -> None:
        """Ctrl+double-click (CtDraw): the properties of the EXACT object --
        a member of a group, symbol or genie, or a template record -- instead
        of its top-level unit's. A genie member's (and a locked template
        record's) sheet is read-only with 'Edit Definition'."""
        if self.doc is None or not 0 <= index < len(self.doc.page.objects):
            return
        obj = self.doc.page.objects[index]
        if obj.is_genie and self.doc.page.outermost_genie(index) == index:
            # a genie in a plain group: its parameters, as a double-click on it alone opens
            self._on_dock_selection([index])
            self.objects_dock.set_selection(self._sel)
            self._edit_genie(index, obj)
            return
        self._on_dock_selection([index])
        self.objects_dock.set_selection(self._sel)  # the tree shows the member
        self._open_sheet_of(index)

    def _open_sheet_of(self, index: int) -> None:
        """The sheet that shows object ``index`` (Ctrl+double-click, Goto
        Object's OK): a touch / keyboard record is its owner's command, shown
        on the owner's Input tab; a page-wide keyboard command is a Page
        Properties setting; anything else opens its own sheet."""
        from ...format import inputs

        obj = self.doc.page.objects[index]
        if obj.raw.get("_type_code") in inputs.INPUT_TCS:
            if obj.parent is not None:
                self.edit_input(obj.parent)
            else:
                self.page_properties()
            return
        self.object_properties(index)

    def _on_canvas_activated(self, index: int) -> None:
        """A double-click on the canvas: the in-place editor for a plain text or button
        caption (Settings > 'Double-click a text to edit it in place', on by default), else
        the object's properties (CtDraw)."""
        from ..prefs.settings import option

        if self.doc is not None and 0 <= index < len(self.doc.page.objects) and option("dblclick_edits_text"):
            top = self.doc.root_of(index)
            if self._inplace_refusal(top) is None:
                self._on_dock_selection([top])
                self.edit_text_in_place(top)
                return
        self._on_object_activated(index)
