"""What a placed genie, symbol or template object is made from, and why it is read-only."""

from __future__ import annotations

from ...infra.logsetup import note_exception as _note_exc
from ..main_window_base import ElementDocument, contextlib, os
from ..notify import say


class Definitions:
    """The library element behind a placed object: found, named and opened."""

    def _composite_root(self, index: int):
        """The placed composite genie ``index`` is (or lies in, or whose unit
        holds it as its root), or None."""
        if self.doc is None or not 0 <= index < len(self.doc.page.objects):
            return None
        pg = self.doc.page
        for k in [self.doc.root_of(index), index] + list(pg.ancestors(index)):
            if 0 <= k < len(pg.objects) and pg.objects[k].kind.value == "composite_genie":
                return k
        return None

    def edit_definition(self) -> None:
        """Edit > Edit Definition: the library element of the selected genie or symbol in its
        own tab; a composite genie's options (CtDraw's Edit Composite Genie)."""
        if self.doc is None or not self._sel:
            return
        i = self._sel[0]
        comp = self._composite_root(i)
        if comp is not None:
            self._edit_genie(comp, self.doc.page.objects[comp])
            return
        defn = self._definition_of(i)
        if defn is not None:
            self._open_element(*defn)

    def update_composite(self) -> None:
        """Tools > Genies and Symbols > Update Composite Genie."""
        root = self._composite_root(self._sel[0]) if self.doc is not None and self._sel else None
        if root is not None:
            self._update_composite(root)

    def _definition_of(self, index: int):
        """(library path, element) of the library genie / symbol a placed
        object (or its unit root) instantiates -- for the page's template
        objects, the template (.ctt) -- or None. Never a composite genie's
        composition cache (only Plant SCADA writes it)."""
        if self.doc is None:
            return None
        from ...format.symbols import reference_from_object

        objs = self.doc.parsed.page.objects
        root = self.doc.root_of(index)
        for i in (root, index):
            if not (0 <= i < len(objs)):
                continue
            try:
                ref = reference_from_object(objs[i])
            except Exception:  # noqa: BLE001
                _note_exc("shell._definition_of")
                ref = None
            if (
                ref is None
                or ref.ext not in ("ctl", "ctm", "ctt")
                or "_compositioncaches" in (ref.library or "").lower()
            ):
                continue
            try:
                path = self.doc.library_path(ref.library, ref.element, ref.ext)
            except Exception:  # noqa: BLE001
                _note_exc("shell._definition_of")
                path = None
            if path:
                return path, ref.element
        if self._is_template_obj(root) and not isinstance(self.doc, ElementDocument):
            with contextlib.suppress(Exception):
                return self.doc.template_element()
        return None

    def _owner_definition(self, index: int):
        """(library path, element) whose edit changes a read-only object."""
        if self.doc is None:
            return None
        from ...format.symbols import reference_from_object
        from ..objprops.registry import placed_genies_of

        objs = self.doc.parsed.page.objects
        for g in placed_genies_of(self.doc, index):
            try:
                ref = reference_from_object(objs[g])
                path = (
                    self.doc.library_path(ref.library, ref.element, ref.ext)
                    if ref is not None and ref.ext in ("ctl", "ctm")
                    else None
                )
            except Exception:  # noqa: BLE001
                _note_exc("shell._owner_definition")
                path = None
            if path and "_compositioncaches" in (ref.library or "").lower():
                # a composite genie: its composition cache is Plant SCADA's
                return None
            if path:
                return path, ref.element
        return self._definition_of(index)

    def _owner_definition_label(self, index: int) -> str:
        """'library.element' of :meth:`_owner_definition`, or ''."""
        d = self._owner_definition(index)
        return "%s.%s" % (os.path.splitext(os.path.basename(d[0]))[0], d[1]) if d else ""

    def _edit_owner_definition(self, index: int) -> None:
        d = self._owner_definition(index)
        if d is None:
            say(
                self,
                "The definition of this object is not in this project's include path.",
                "warning",
            )
            return
        self._open_element(*d)

    def _read_only_reason(self, index: int) -> str:
        """Why object ``index``'s settings are shown read-only ('' = editable):
        a placed genie's member, or a template record while templates are
        locked (the Settings option, Break Lock Mode)."""
        if self.doc is None:
            return ""
        from ..objprops.registry import read_only_reason

        return read_only_reason(
            self.doc, index, template_locked=self._template_locked() and not self._break_lock
        )
