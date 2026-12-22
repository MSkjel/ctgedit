"""In-place text, edit intents and node editing."""

from __future__ import annotations

from ...infra.logsetup import note_exception as _note_exc

from ...format.geometry import successor_index
from ..names import plural

from ..main_window_base import (
    CLIPBOARD_MIME,
    PASTE_POINT_UNREAD,
    QtCore,
    QtGui,
    QtWidgets,
    contextlib,
    menu_just_closed,
    option,
    os,
)
from ..messages import inform, warn
from ..notify import hint, say

_Ev = QtCore.QEvent
_Key = QtCore.Qt.Key


class NudgeBurstFilter(QtCore.QObject):
    """Installed on the application while a run of arrow-key moves goes on
    (NodeEditing.nudge): the moves shown reach the page when the arrow key is let go, and
    the run ends before any other input is handled (a click, a wheel turn, a drop, another
    key or shortcut, an arrow key outside the canvas)."""

    #: the keys that move the selection on the canvas (MainWindow._MOVE_KEYS)
    MOVE_KEYS = frozenset(
        {
            _Key.Key_Left,
            _Key.Key_Right,
            _Key.Key_Up,
            _Key.Key_Down,
            _Key.Key_Home,
            _Key.Key_End,
            _Key.Key_PageUp,
            _Key.Key_PageDown,
        }
    )
    #: held with an arrow key, they do not end a run
    MODIFIERS = frozenset(
        {
            _Key.Key_Shift,
            _Key.Key_Control,
            _Key.Key_Alt,
            _Key.Key_Meta,
            _Key.Key_AltGr,
            _Key.Key_CapsLock,
            _Key.Key_NumLock,
        }
    )
    INPUT = frozenset(
        {
            _Ev.Type.MouseButtonPress,
            _Ev.Type.MouseButtonDblClick,
            _Ev.Type.Wheel,
            _Ev.Type.Drop,
            _Ev.Type.ContextMenu,
            _Ev.Type.TabletPress,
        }
    )
    KEYS = frozenset({_Ev.Type.KeyPress, _Ev.Type.ShortcutOverride})

    def __init__(self, win):
        super().__init__(win)
        self._win = win
        self.installed = False

    def eventFilter(self, obj, ev):  # noqa: N802 (Qt API)
        t = ev.type()
        if t in self.INPUT:
            self._win.commit_nudge()
        elif t in self.KEYS:
            k = ev.key()
            if k not in self.MODIFIERS and not (k in self.MOVE_KEYS and self._on_canvas()):
                self._win.commit_nudge()
        elif t == _Ev.Type.KeyRelease:
            if ev.key() in self.MOVE_KEYS and not ev.isAutoRepeat():
                self._win._land_nudge()
        return False

    def _on_canvas(self) -> bool:
        """The keyboard is on the canvas (where the arrow keys move the selection)."""
        view = getattr(self._win, "view", None)
        fw = QtWidgets.QApplication.focusWidget()
        return view is not None and fw is not None and (fw is view or view.isAncestorOf(fw))


class CanvasEdits:
    """MainWindow's in-place text commits, edit intents and node editing (starting an
    in-place edit is window/text_edit.TextEditMixin)."""

    # (typed line breaks reach the page CRLF, as CtDraw stores them:
    # editing.crlf_text in set_text / create_object)
    def _on_text_edit_finished(self, target: dict, text: str) -> None:
        idx = self._apply_text_edit(target, text)
        if idx is None:
            return
        self._refresh()
        if target.get("kind") == "place" and option("props_on_new"):
            self._props_after_new(idx)

    def _apply_text_edit(self, target: dict, text: str):
        """Store an in-place edit WITHOUT refreshing: the edited / created
        index, or None when nothing changed."""
        from ...editing import UnencodableTextError

        doc = self.doc
        if doc is None or target.get("doc", doc) is not doc:
            return None
        try:
            if target.get("kind") == "place":
                if not text.strip():
                    say(self, "No text was typed, so nothing was placed.")
                    return None
                x, y = target.get("pos", (0, 0))
                from ..editor import draw_styles as DS

                dw, dh = DS.click_size("text")  # the Text tool's click size
                idx = self._create_styled(
                    "text", (x, y, x + dw, y + dh), None, colour=self._draw_colour, text=text
                )
                self._sel = [idx]
                return idx
            if text == target.get("orig"):
                return None
            po = target.get("po")
            objs = doc.parsed.page.objects
            i = target.get("index", -1)
            if not (0 <= i < len(objs) and objs[i] is po):
                i = next((k for k, o in enumerate(objs) if o is po), None)
            if i is None:
                say(
                    self,
                    "The text you were editing no longer exists; the typed text was not stored.",
                    "warning",
                )
                return None
            if not doc.set_text(i, text):
                say(self, "This object cannot take a caption; the text was not stored.", "warning")
                return None
            return i
        except UnencodableTextError as exc:
            warn(self, "Text Not Stored", "%s. Replace those characters and type the text again." % exc)
        except Exception as exc:  # noqa: BLE001
            warn(self, "Text Not Stored", str(exc))
        return None

    def _flush_text_edit(self) -> bool:
        """Store an open in-place edit before the page is rebuilt, saved or
        switched away from (without a refresh of its own). True when it
        changed the page. Arrow-key moves not on the page yet go first (with a
        refresh of their own: :meth:`commit_nudge`)."""
        self.commit_nudge()
        view = getattr(self, "view", None)
        if view is None or not view.text_editing():
            return False
        taken = view.take_text_edit()
        if taken is None:
            return False
        done = self._apply_text_edit(*taken) is not None
        # (a placed text keeps the Text tool with Settings 'Keep the tool after drawing or
        # placing an object')
        if (
            taken[0].get("kind") == "place"
            and view.tool() == "text"
            and not (done and getattr(self, "_keep_tool", False))
        ):
            self._set_tool("select")
        return done

    def _drawable_members(self, index: int) -> list:
        """The record's direct children minus its Touch / Keyboard records."""
        from ...format import inputs

        objs = self.doc.page.objects
        return [
            m
            for m in objs[index].members
            if m < len(objs) and objs[m].raw.get("_type_code") not in inputs.INPUT_TCS
        ]

    def _genie_object_forms(self, index: int) -> None:
        """Open the property sheets for the objects that make up this genie."""
        from ...model.document import ObjectKind

        doc = self.doc
        members = list(reversed(self._drawable_members(index)))
        if not members:
            self.object_properties(index)
            return
        shown = []
        while members:
            member = members.pop()
            if doc.page.objects[member].kind == ObjectKind.GROUP:
                children = self._drawable_members(member)
                if children:
                    members.extend(reversed(children))
                    continue
            shown.append(member)
        self._open_sheets(shown)

    def _open_sheets(self, indices, genie_forms: bool = False) -> None:
        """One sheet per object of ``indices``: all but the last are pinned, so they stay.
        ``genie_forms``: a genie shows its parameters."""
        doc = self.doc
        held = [(i, doc.parsed.page.objects[i]) for i in indices]
        for k, (i, po) in enumerate(held):
            i = self._index_now(po, i)
            if i is None:
                continue
            obj = doc.page.objects[i]
            if genie_forms and obj.is_genie:
                self._edit_genie(i, obj)
            else:
                last = k == len(held) - 1
                self.object_properties(i, activate=last, pin=not last)

    def edit_input(self, index: int) -> None:
        """The Properties dialog of the object, on its Input tab."""
        if self.doc is None or not 0 <= index < len(self.doc.page.objects):
            return
        dlg = self.object_properties(index)
        inp = getattr(dlg, "_input", None)
        if dlg is not None and inp is not None:
            dlg._tabs.setCurrentWidget(inp)

    def edit_object_page(self, index: int, page_id: str) -> None:
        """The Properties dialog of the object, on one of its pages (an
        objprops registry id: 'move_rot', 'scale_h', ...)."""
        if self.doc is None or not 0 <= index < len(self.doc.page.objects):
            return
        dlg = self.object_properties(index)
        show = getattr(dlg, "show_page", None)
        if show is not None:
            show(page_id)

    def _props_after_new(self, index: int) -> None:
        """Settings > Display properties on new: the sheet that follows the selection shows
        the new object (the canvas keeps the keyboard)."""
        self._sheet_later(index, activate=False)

    def _sheet_later(self, index: int, activate: bool = True) -> None:
        """Open the object's sheet once the event at hand is over."""
        doc = self.doc
        po = doc.parsed.page.objects[index]

        def show():
            i = self._index_now(po, index) if self.doc is doc else None
            if i is not None:
                self.object_properties(i, activate=activate)

        QtCore.QTimer.singleShot(0, self, show)

    def _index_now(self, po, index: int):
        """Where record ``po``, at ``index`` when it was read, is on the page now (None: it
        is gone)."""
        objs = self.doc.parsed.page.objects
        if 0 <= index < len(objs) and objs[index] is po:
            return index
        i = next((k for k, o in enumerate(objs) if o is po), None)
        return successor_index(objs, po, index) if i is None else i

    # -- the sheet that follows the selection ------------------------------------------------
    def _following_sheet(self):
        """The Object Properties sheet of the page shown that is not pinned (it follows the
        selection), or None."""
        doc = getattr(self, "doc", None)
        if doc is None:
            return None
        out = None
        for dlg in self._page_windows(doc):
            if getattr(dlg, "_ctg_kind", "") != "objprops" or getattr(dlg, "_ctg_dropped", False):
                continue
            fn = getattr(dlg, "is_pinned", None)
            if fn is not None and not fn():
                out = dlg
        return out

    def _apply_sheet(self, dlg) -> bool:
        """Apply what was typed in the following sheet ``dlg``, which leaves its object.
        False when it could not be (it is pinned then, and stays)."""
        from ..modeless import has_pending

        if has_pending(dlg):
            was, self._following_now = self.__dict__.get("_following_now", False), True
            try:  # (the refresh of the apply opens no sheet of its own)
                applied = self._apply_pending_windows([(dlg, "")])
            finally:
                self._following_now = was
            if not applied:
                dlg.set_pinned(True)
                say(
                    self,
                    "The values typed in %s could not be applied, so it stays." % dlg.windowTitle(),
                    "warning",
                )
                return False
            say(self, "Applied the values typed in %s." % dlg.windowTitle(), "success", undo=True)
        return True

    def _follow_selection_sheet(self) -> None:
        """The selection changed: the following sheet shows the one selected object. A
        sheet with typed values not applied stays on its object (marked on the canvas)
        until they are applied or the sheet is closed."""
        from ..modeless import has_pending

        if self.__dict__.get("_following_now"):
            return
        f = self._following_sheet()
        doc = getattr(self, "doc", None)
        if f is None or doc is None or not f.isVisible() or has_pending(f):
            return
        sel = sorted(set(getattr(self, "_sel", None) or []))
        n = len(doc.page.objects)
        roots = {doc.root_of(i) for i in sel if 0 <= i < n}
        if len(roots) != 1:
            return
        target = sel[0] if len(sel) == 1 else next(iter(roots))
        if target == getattr(f, "_ctg_index", None) or self._modeless_for("objprops", target) is not None:
            return
        from ...format import inputs

        reason = self._read_only_reason(target)
        if doc.page.objects[target].raw.get("_type_code") in inputs.INPUT_TCS or (
            not reason and (doc.is_symbol_set(target) or doc.is_animated_symbol(target))
        ):
            return  # (its sheet is another window)
        self._following_now = True
        try:
            self.object_properties(target, activate=False)
        finally:
            self._following_now = False

    def _pin_changed(self, dlg, on: bool) -> None:
        """A sheet's Pin: unpinned, it follows the selection (the other following sheet of
        the page goes); the canvas marks the pinned sheets' objects."""
        if not on:
            for other in self._page_windows(getattr(dlg, "_ctg_doc", None) or self.doc):
                if other is dlg or getattr(other, "_ctg_kind", "") != "objprops":
                    continue
                fn = getattr(other, "is_pinned", None)
                if fn is not None and not fn() and not getattr(other, "_ctg_dropped", False):
                    if self._apply_sheet(other):
                        self._drop_modeless(other)
        self._update_sheet_marks()

    def _update_sheet_marks(self) -> None:
        """The canvas marks the objects of the page's pinned sheets, and of the following
        sheet while its object is not the one selected; a sheet says when its object is one
        of several selected."""
        view = getattr(self, "view", None)
        doc = getattr(self, "doc", None)
        if view is None:
            return
        marks = []
        if doc is not None:
            sel = set(getattr(self, "_sel", None) or ())
            for dlg in self._page_windows(doc):
                fn = getattr(dlg, "is_pinned", None)
                i = getattr(dlg, "_ctg_index", None)
                if fn is None or i is None or getattr(dlg, "_ctg_dropped", False) or dlg.isHidden():
                    continue
                dlg.set_selected(len(sel) if i in sel else 0)
                if fn() or i not in sel:
                    marks.append(i)
        view.set_sheet_marks(marks)

    def object_properties(
        self, index: int | None = None, generic: bool = False, activate: bool = True, pin: bool = False
    ):
        """Open the property sheet for the selection. One sheet follows the selection: it
        shows this object instead of the one before (whose typed values are applied);
        ``pin``: a sheet that stays on this object. Returns the sheet (None: none opened)."""
        if self.doc is None:
            return None
        if index is None:
            if not self._sel:
                return None
            index = self._sel[0]
        from ..objprops import ObjectPropertiesDialog

        # CtDraw shows a genie member's / a template record's sheet READ-ONLY;
        # a template record is editable while templates are unlocked
        reason = self._read_only_reason(index)
        if (
            not generic
            and not reason
            and (self.doc.is_symbol_set(index) or self.doc.is_animated_symbol(index))
        ):
            self.symbol_set_properties(index)
            return None
        existing = self._modeless_for("objprops", index)
        if self._raise_modeless(existing):
            return existing  # one window per object
        follower = None if pin else self._following_sheet()
        if follower is not None:
            po = self.doc.parsed.page.objects[index]
            if not self._apply_sheet(follower):
                follower = None
            # (the values it applied can add or remove records)
            index = self._index_now(po, index)
            if index is None:
                return None
        defn = self._owner_definition(index) if reason else None
        if follower is not None:
            if follower.show_object(index, reason, defn):
                self._retarget_modeless(follower, index)
                self._update_sheet_marks()
                if activate:
                    self._raise_modeless(follower)
                elif not follower.isVisible():
                    follower.show()
                return follower
        page = follower.chosen_page() if follower is not None else ""
        dlg = ObjectPropertiesDialog(self.doc, index, self, read_only=reason, definition=defn, page=page)
        if follower is not None and follower.isVisible():
            dlg.setGeometry(follower.geometry())  # (where the sheet it replaces is)
        dlg.set_pinned(pin)
        dlg.pinToggled.connect(lambda on, d=dlg: d._ctg_host._pin_changed(d, on))

        def edit_definition(sheet=dlg):
            where = sheet.definition()
            sheet.reject()
            self._open_element(*where)

        dlg.editDefinitionRequested.connect(edit_definition)
        # every Apply / OK / Convert that changed the page refreshes the canvas
        # at once (the ``applied`` signal: _show_modeless); OK needs no second
        # refresh below

        def apply(d):
            if d.changed:
                say(self, "Updated object properties.", "success", undo=True)

        def cancelled():
            # Apply, or an OK that kept the sheet open because a field could
            # not be stored, has already changed the page: Cancel must still
            # show those changes (a sheet closed by the window, its object
            # gone, is already inside a refresh)
            if not getattr(dlg, "_ctg_dropped", False):
                apply(dlg)

        if self._show_modeless(dlg, ("objprops", index), apply, scope="object", activate=activate) is dlg:
            dlg.rejected.connect(cancelled)
        if follower is not None:
            if follower.isVisible():
                dlg.setGeometry(follower.geometry())  # (the first show gave it its own size)
            if dlg.current_page_id() == follower.current_page_id():
                at = follower.scroll_position()
                QtCore.QTimer.singleShot(0, dlg, lambda: dlg.scroll_to(at))
            self._drop_modeless(follower)  # (after its successor shows: no gap on the screen)
        self._update_sheet_marks()
        return dlg

    def _raise_modeless(self, dlg) -> bool:
        """Bring an open modeless window to the front (shown again when its
        page tab hid it). False when there is none."""
        if dlg is None:
            return False
        try:
            if dlg.isHidden():
                dlg._ctg_tab_hidden = False
                dlg.show()
            dlg.raise_()
            dlg.activateWindow()
        except RuntimeError:
            return False
        return True

    def symbol_set_properties(self, index: int):
        """The Symbol Set sheet (type, expressions, a symbol per state) of a
        symbol set or V3/V4 Animated Symbol (modeless). Returns the dialog."""
        if self.doc is None:
            return None
        existing = self._modeless_for("symset", index)
        if self._raise_modeless(existing):
            return existing
        from ..dialog.symbol_set_dialog import SymbolSetDialog

        dlg = SymbolSetDialog(self.doc, index, self)

        def applied():
            self._refresh()
            say(self, "Updated the symbol set.", "success", undo=True)

        return self._show_modeless(dlg, ("symset", index), scope="object", on_applied=applied)

    def _edit_genie(self, root: int, obj) -> None:
        if self._raise_modeless(self._modeless_for("genie", root)):
            return  # one window per genie
        with self._busy("Opening the genie's parameters…"):
            self._edit_genie_open(root, obj)

    def _selected_copies(self) -> list:
        """The genies selected when they are several copies of one genie, else []."""
        got = self.doc.same_genies(self._sel) if self.doc is not None else []
        return got if len(got) > 1 else []

    def _inputs_table(self, genies: list) -> None:
        """The inputs of several copies of one genie in one table."""
        from ..dialog.inputs_table import edit_inputs_table
        from ..names import plural
        from ..objprops.expression import ExpressionContext

        genies = [i for i in genies if not self._read_only_reason(i)]
        if not genies:
            say(self, "The selected genies are read only.", "warning")
            return
        self._tag_completion()  # (its tags are read in the background from now)
        n = edit_inputs_table(self.doc, genies, ExpressionContext.for_document(self.doc), self)
        if n:
            self._refresh()
            say(self, "Changed the inputs of %s." % plural(n, "genie"), "success", undo=True)

    def _edit_template_inputs(self, root: int, obj, tpl_ref) -> None:
        """The page template's inputs in the genie parameter form (one undo step on OK)."""
        display = self.doc.template_inputs()
        if not display:
            inform(
                self, "Template Inputs", "Template %s.%s has no inputs." % (tpl_ref.library, tpl_ref.element)
            )
            return
        from ..dialog.genie_dialogs import GenieSubstitutionDialog

        dlg = GenieSubstitutionDialog(
            obj,
            self._tag_completion(),
            self,
            bindings=display,
            ref="%s.%s" % (tpl_ref.library, tpl_ref.element),
        )
        dlg.setWindowTitle("Template Inputs - %s.%s" % (tpl_ref.library, tpl_ref.element))
        dlg._ctg_loaded = dict(display)

        def apply(d):
            values = d.changed_values(getattr(d, "_ctg_loaded", display))
            if not values:
                return
            with self._busy("Applying the template's inputs…"):
                ok = self.doc.set_template_inputs(values)
            if ok:
                self._refresh()
                say(self, "Updated the template's inputs.", "success", undo=True)

        self._show_modeless(
            dlg, ("tplinputs", root), apply, scope="object", reload=self._reload_template_inputs
        )

    def _reload_template_inputs(self, dlg, _index: int) -> bool:
        """Template Inputs re-reads the template's inputs (the fields the user has not
        changed; the template applied again from its library, an Undo); False when the
        window cannot (it closed on a Replace or an Undo, with what was typed)."""
        fn = getattr(dlg, "set_values", None)
        if fn is None or self.doc is None:
            return False
        display = self.doc.template_inputs()
        if not display:
            return False
        fn(display)
        dlg._ctg_loaded = dict(display)
        return True

    def _edit_genie_open(self, root: int, obj) -> None:
        bindings = self.doc.genie_bindings(root)
        tpl_i, tpl_ref = self.doc.template_reference()
        if tpl_i is not None and self.doc.root_of(root) == tpl_i:
            # A page TEMPLATE's inputs: edited like a genie's parameters, and applied the
            # way CtDraw's template dialog does -- the template's copy composed again with
            # the new values (EditableDocument.set_template_inputs; a bag-only edit is what
            # the Graphics Builder throws away on its next save)
            self._edit_template_inputs(root, obj, tpl_ref)
            return
        # a composite genie gets CtDraw's typed 'Presentation Options' form
        # (generated from the template XML) with the instance's CURRENT options
        if self._edit_composite(root, obj, bindings):
            return
        if option("disable_genie_forms"):
            self._genie_object_forms(root)
            return
        # show EVERY template-declared parameter (CtDraw does), the instance's
        # values overlaid; fall back to just the instance bindings when the
        # template library isn't on the search path
        display = self.doc.genie_all_params(root)
        # the genie's FORM from its library's .frm (CtDraw's genie dialog,
        # format/genieform.py); None = the default form (the parameters)
        form = self.doc.genie_form(root)
        if not display and form is None:
            # a genie that declares no parameters: CtDraw's double-click opens
            # its 'Genie Properties' object sheet (AN / name / tooltip /
            # security), not an empty parameter form (live-verified)
            self.object_properties(root)
            return
        link = self.doc.genie_link(root)
        problems = (
            self.doc.genie_form_problems(link[0], link[1]) if (form is None and link is not None) else []
        )
        from ..dialog.genie_dialogs import GenieSubstitutionDialog

        dlg = GenieSubstitutionDialog(
            obj,
            self._tag_completion(),
            self,
            bindings=display,
            form=form,
            list_values=self.doc.form_list_values,
            an=self.doc.genie_an(root),
            group_button=option("genie_group_button"),
            problems=problems,
            ref="%s.%s" % link[:2] if link is not None else "",
            pickers=self._genie_pickers(root),
            uses=self.doc.genie_param_uses(root),
        )
        dlg.groupRequested.connect(
            lambda d=dlg, r=root: self._genie_object_forms(getattr(d, "_ctg_index", r))
        )
        dlg._ctg_loaded = dict(display)

        def apply(d):
            # CtDraw's OK: every changed parameter in ONE re-composition of
            # the instance (one undo step), compared with what the window
            # loaded; on the genie where it is NOW (the window follows it)
            r = self._modeless_target_index(d, root)
            if r is None:
                say(
                    self,
                    "The page changed while the parameters were open, so nothing was applied.",
                    "warning",
                )
                return
            values = d.changed_values(getattr(d, "_ctg_loaded", display))
            if not values:
                return
            big = len(self.doc.subtree(r)) > 400
            if big and QtCore.QThread.currentThread().loopLevel() > 0 and not self.doc.is_composite_genie(r):
                # a big genie re-composes in the worker (seconds): the window stays usable
                link = self.doc.genie_link(r)
                name = "%s.%s" % link[:2] if link is not None else "the genie"
                self._genie_job_runner().submit_bindings(self.doc, r, values, name)
                hint(self, "Applying the parameters of %s (you can go on working)…" % name)
                return
            from ..busy import wait_cursor

            with wait_cursor():
                ok = self.doc.set_genie_bindings(r, values, dialog=True)
            if ok:
                self._refresh()
                say(self, "Updated the parameters of %s." % self._unit_label(r), "success", undo=True)

        self._show_modeless(dlg, ("genie", root), apply, scope="object", reload=self._reload_genie_dialog)

    def _modeless_target_index(self, dlg, fallback: int):
        """The record index an object window's OK / Apply acts on now: where
        its record is (the window follows it), None when it is gone."""
        if self.doc is None or getattr(dlg, "_ctg_doc", self.doc) is not self.doc:
            return None
        objs = self.doc.parsed.page.objects
        target = getattr(dlg, "_ctg_target", None)
        i = getattr(dlg, "_ctg_index", fallback)
        if target is None:
            return i if 0 <= i < len(objs) else None
        if 0 <= i < len(objs) and objs[i] is target:
            return i
        return next((k for k, po in enumerate(objs) if po is target), None)

    def _reload_genie_dialog(self, dlg, index: int) -> bool:
        """Genie Parameters re-reads the genie's parameters (the fields the
        user has not changed); False when the window cannot."""
        fn = getattr(dlg, "set_values", None)
        if fn is None or self.doc is None:
            return False
        params = self.doc.genie_all_params(index)
        fn(params)
        dlg._ctg_loaded = dict(params)
        return True

    def _composite_templates(self) -> dict:
        """The Visual Templates of the open page's project and the projects it
        includes (format/composites.load_templates; each file is re-read only
        when it changed)."""
        from ...format import composites

        return composites.load_templates(self.doc.path) if self.doc is not None else {}

    @staticmethod
    def _composite_ref(obj) -> str:
        """The composition-cache link of a placed composite genie ('' for any
        other object). The link as stored when the cache element did not
        resolve (the reader sets ``_resolved_ref`` only for a cache it could
        expand) -- its Instances\\<hash>.xml may still be there."""
        from ...format import composites

        for ref in (obj.raw.get("_resolved_ref"), obj.raw.get("_ref"), obj.genie_template):
            if ref and composites.instance_ref(str(ref)) is not None:
                return str(ref)
        return ""

    def _composite_info_for(self, obj):
        """The template, instance options and cache folder of a placed
        composite genie (composites.CompositeInfo), or None."""
        from ...format import composites

        ref = self._composite_ref(obj)
        if not ref:
            return None
        return composites.composite_info(self.doc.path, ref, self._composite_templates())

    def _composite_completions(self) -> dict:
        """Completion for the composite parameters with naming rules: the
        equipment names and the shared tag completion model of the page's tag
        scope (its project, the projects it includes and the projects compiled
        with it)."""
        out = {"Equipment": [], "Tag": []}
        if self.doc is None:
            return out
        pdir = os.path.dirname(os.path.abspath(self.doc.path))
        with contextlib.suppress(Exception):
            from ...io.project import equipment

            out["Equipment"] = [r.get("NAME", "") for r in equipment(pdir) if r.get("NAME")]
        with contextlib.suppress(Exception):
            out["Tag"] = self._tag_completion()
        return out

    def _tag_completion(self):
        """The tag completion model of the open page's scope (one per scope, shared
        by every field and dialog); its index is read in the background while the
        dialog is read (a large project scope takes seconds)."""
        from ..objprops.expression import warm_tags, completion_model_for

        pdir = self._doc_project_dir()
        if not pdir:
            return None
        warm_tags(pdir)
        return completion_model_for(pdir)

    def _doc_project_dir(self) -> str:
        return os.path.dirname(os.path.abspath(self.doc.path)) if self.doc is not None else ""

    @staticmethod
    def _composite_advice(equipment_names):
        """A non-blocking note for an equipment-named composite parameter whose
        value the scope's equipment list (``equipment_names``) does not have."""
        names = {n.lower() for n in equipment_names}

        def advice(p, value):
            if p.naming_rule != "Equipment" or not names or not isinstance(value, str):
                return ""
            v = value.strip()
            if not v or "?" in v or v.lower() in names:
                return ""
            return "No equipment named '%s' in this project or the projects compiled with it." % v

        return advice

    def _edit_composite(self, root: int, obj, bindings=None) -> bool:
        """Edit Composite Genie."""
        if not self._composite_ref(obj):
            return False
        info = self._composite_info_for(obj)
        if info is None or info.template is None:
            inform(
                self,
                "Presentation Options",
                "\n\n".join(
                    (info.notes if info is not None else [])
                    + ["The options cannot be shown without the template."]
                ),
            )
            return True
        current = (
            info.values()
            if info.instance is not None
            else (bindings if bindings is not None else self.doc.genie_bindings(root))
        )
        reason = self._composite_read_only_reason(root, info)
        notes = list(info.notes)
        if not reason:
            try:
                status = self.doc.composite_status(root)
            except Exception:  # noqa: BLE001 -- the status is advice only
                _note_exc("canvas_edits._edit_composite")
                status = "unknown"
            if status in ("stale", "missing"):
                notes.insert(
                    0,
                    "The template changed since this composite genie was made. OK makes it again.",
                )
        from ..dialog.composite_dialogs import PresentationOptionsDialog

        comps = self._composite_completions()
        dlg = PresentationOptionsDialog(
            info.template,
            current,
            self,
            read_only=bool(reason),
            note=reason,
            instance=info.hash,
            cache_dir=info.cache_dir,
            notes=notes,
            completions=comps,
            advice=self._composite_advice(comps["Equipment"]),
            project_dir=self._doc_project_dir(),
            index=root,
            options_now=lambda: self._composite_options_now(dlg, root),
        )
        self._show_modeless(
            dlg,
            ("genie", root),
            scope="object",
            title="Presentation Options",
            on_accept=lambda d, r=root: self._apply_composite_options(getattr(d, "_ctg_index", r), d),
        )
        return True

    def _composite_options_now(self, dlg, fallback: int):
        """The options the composite of an open Presentation Options has now
        (its reload): its instance options, else its bindings; None when the
        genie is gone or its options cannot be read."""
        i = self._modeless_target_index(dlg, getattr(dlg, "index", fallback))
        if i is None or self.doc is None or self.doc.page is None or not 0 <= i < len(self.doc.page.objects):
            return None
        info = self._composite_info_for(self.doc.page.objects[i])
        if info is None or info.template is None:
            return None
        return info.values() if info.instance is not None else self.doc.genie_bindings(i)

    def _composite_read_only_reason(self, root: int, info) -> str:
        """Why a placed composite's options cannot be changed here ('' when
        they can)."""
        if info.template_source != "project":
            return (
                "The template of this composite genie is not in this project's include "
                "path, so its options cannot be changed."
            )
        if getattr(info.template, "problems", None):
            return "The template file %s has the problems below. Fix it first." % info.template.path
        if not self.doc.composites_allowed:
            from ...editing import COMPOSITE_NOT_HERE

            return COMPOSITE_NOT_HERE
        if self._filter_template([root], quiet=True) != [root]:
            return (
                "This composite genie is part of the page template or locked, so its "
                "options cannot be changed here."
            )
        objs = self.doc.parsed.page.objects
        sem = self.doc.page.objects if self.doc.page is not None else []
        par = sem[root].parent if root < len(sem) else None
        while par is not None:
            if objs[par].subtype_size & 0x200:
                return "This composite genie is part of another genie. Change it in that genie's definition."
            par = sem[par].parent
        return ""

    def _apply_composite_options(self, root: int, dlg) -> None:
        """OK of an editable Presentation Options: compose + relink."""
        objs = self.doc.parsed.page.objects if self.doc is not None else []
        target = getattr(dlg, "_ctg_target", None)
        if self.doc is None or (target is not None and (root >= len(objs) or objs[root] is not target)):
            say(self, "The page changed while the options were open, so nothing was applied.", "warning")
            return
        # (the composition runs here: the busy note says so once it takes a moment)
        try:
            with self._busy("Composing the composite genie…"):
                changed = self.doc.set_composite_options(root, dlg.values())
        except Exception as e:  # noqa: BLE001 -- a refusal is explained, never raised
            warn(self, "Presentation Options", str(e))
            return
        self._after_composite_write()
        self._sel = [root]
        self._refresh()
        if changed:
            say(self, "Composed the composite genie with the new options.", "success", undo=True)
        else:
            say(self, "The composite genie already had these options.")

    def _after_composite_write(self) -> None:
        """A composition cache was written: other documents re-resolve it."""
        files = list(getattr(self.doc, "composite_files", []) or [])
        if files:
            self.doc.composite_files = []
            with contextlib.suppress(Exception):
                self._after_library_write(*files)

    def _update_composite(self, root: int) -> None:
        """Context menu > Update Composite Genie: re-compose one placed
        composite with the newest template and content genies (its options
        kept). Not for one the Presentation Options could not change either
        (inside another genie, locked, part of the template)."""
        if self.doc is None:
            return
        info = self.doc.composite_info(root)
        reason = self._composite_read_only_reason(root, info) if info is not None else ""
        if reason and info.template_source == "project":
            inform(self, "Update Composite Genie", reason)
            return
        # (the composition runs here: the busy note says so once it takes a moment)
        try:
            with self._busy("Composing the composite genie…"):
                changed = self.doc.update_composite(root)
        except Exception as e:  # noqa: BLE001
            warn(self, "Update Composite Genie", str(e))
            return
        self._after_composite_write()
        self._refresh()
        if changed:
            say(self, "Updated the composite genie with the newest template.", "success", undo=True)
        else:
            say(self, "The composite genie is up to date.")

    def _on_dock_selection(self, indices: list, reveal: bool = True) -> None:
        # the tree is the precise selector: select exactly the clicked node(s)
        # (a nested genie selects the genie, not its outer group), so the
        # property panel follows the tree and genie params become editable.
        # (in the order the rows were selected: Rename Objects' 'Selection order')
        seen = set()
        new = [i for i in indices if not (i in seen or seen.add(i))]
        # (a double-click on the canvas comes here too: what it selected is in view)
        from_canvas = sorted(self.view.selection_roots()) == sorted(new)
        self._sel = new
        self.view.set_selection(self._sel)
        self.props.set_target(self.doc, self._sel)
        self._update_sel_label()
        self._update_actions()
        self._queue_context_update("tree")
        self._note_selection_history(self._sel)
        # (``reveal`` False: the caller moves the view itself, Goto Object frames the
        # object, and Previous View goes back to the view before it)
        if reveal and not from_canvas:
            self._reveal_selection()

    def _reveal_selection(self) -> None:
        """Settings > Canvas 'Scroll to objects selected in a panel': a selection made in a
        panel (the Objects tree, Goto Object, Find, Select Same ...) is scrolled into view,
        the zoom kept."""
        if option("reveal_selection"):
            self.view.reveal_selection()

    # -- editing settings ---------------------------------------------------------------
    def apply_editing_options(self) -> None:
        """Settings > Editing, Mouse > Moving and copying, Pages: read here, when
        the window is made and after each change in Settings, and kept on the window (a key
        press, a paste or a drop never reads the settings)."""
        from ..prefs import settings as S

        self._keep_tool = S.option("keep_tool")
        self.view.KEEP_TOOL = self._keep_tool
        self._big_nudge = S.whole("opt/big_nudge", S.BIG_NUDGE_RANGE)
        self._pan_divisor = int(S.one_of("opt/arrows_pan_step", S.ARROWS_PAN_STEPS))
        self._paste_at = S.one_of("canvas/paste_at", S.PASTE_AT)
        self._copy_sheets_max = S.whole("opt/copy_sheets_max", S.COPY_SHEETS_RANGE)
        self._align_to = S.one_of("opt/align_to", S.ALIGN_TO)
        self._place_anchor = S.one_of("opt/place_anchor", S.PLACE_ANCHORS)
        S.apply_backup_limits()
        from .. import main_window as _main

        mru_before = _main.MainWindow.MRU_MAX
        _main.MainWindow.MRU_MAX = S.whole("opt/mru_max", S.MRU_RANGE)
        # (the start page shows as many cards as the list keeps)
        sp = getattr(self, "start_page", None)
        if sp is not None and mru_before != _main.MainWindow.MRU_MAX and sp.isVisible():
            with contextlib.suppress(RuntimeError):  # swallow-ok: a window being closed
                sp.refresh()
        dlg = getattr(self, "_dialogs", {}).get("align")
        if dlg is not None:
            with contextlib.suppress(RuntimeError):  # swallow-ok: a window being closed
                dlg.set_reference(self._align_to)
        # (Align to: The page aligns one object too: the greyed commands' tips say so)
        from ..main_window_base import NEEDS_ALIGN_PAGE, NEEDS_CUSTOM
        from ..style.tips import NEEDS_PROP, refresh_need_tip

        need = NEEDS_ALIGN_PAGE if self._align_to == "page" else NEEDS_CUSTOM["align"]
        for a in list(getattr(self, "align_actions", ())) + [getattr(self, "act_align_dialog", None)]:
            if a is not None:
                a.setProperty(NEEDS_PROP, need)
                refresh_need_tip(a)  # (the greyed item's status tip says it)
        if hasattr(self, "align_actions"):
            self._update_actions()

    def paste_point(self):
        """Where a paste lands with 'At the pointer'."""
        if getattr(self, "_paste_at", "offset") != "pointer" or self.doc is None:
            return None
        pt = getattr(self, "_menu_paste_point", None)
        if pt is None:
            if menu_just_closed():
                return None
            vp = self.view.viewport()
            gpos = QtGui.QCursor.pos()
            pos = vp.mapFromGlobal(gpos)
            if not vp.rect().contains(pos):
                return None
            on = self.view.childAt(self.view.mapFromGlobal(gpos))
            if on is not None and on is not vp:
                return None
            sp = self.view.mapToScene(pos)
            pt = (int(round(sp.x())), int(round(sp.y())))
        sc = self.view.scene()
        page = sc.page_rect() if sc is not None and hasattr(sc, "page_rect") else None
        if page is not None and not page.isNull() and not page.contains(QtCore.QPointF(pt[0], pt[1])):
            return None
        return pt

    def paste_clipboard(self, at=PASTE_POINT_UNREAD) -> None:
        """Paste the objects ctgedit copied: next to the originals (each further paste of the
        same copy one more paste offset on), or with their top left corner at ``at`` (page
        coordinates, grid-snapped when snapping is on; None = next to the originals; default:
        :meth:`paste_point`, read now)."""
        self.commit_nudge()
        if self.doc is None:
            return
        if at is PASTE_POINT_UNREAD:
            at = self.paste_point()
        mime = QtWidgets.QApplication.clipboard().mimeData()
        if mime is None or not mime.hasFormat(CLIPBOARD_MIME):
            return
        payload = bytes(mime.data(CLIPBOARD_MIME)).decode("utf-8", "replace")
        # repeated pastes of the same clipboard step down-right instead of
        # stacking exactly on the previous copy
        if (
            payload == getattr(self, "_last_paste", None)
            and getattr(self, "_last_paste_doc", None) is self.doc
        ):
            self._paste_n += 1
        else:
            self._last_paste, self._last_paste_doc, self._paste_n = payload, self.doc, 1
        if at is not None:
            snap = getattr(self, "act_snap", None)
            at = self.view.placement_point(
                int(at[0]), int(at[1]), grid=bool(snap is not None and snap.isChecked())
            )
        try:
            new = self.doc.paste_payload(
                payload, offset=getattr(self, "_paste_offset", 10) * self._paste_n, at=at
            )
        except ValueError as e:
            # e.g. a composite genie pasted into a genie / symbol window
            inform(self, "Paste", str(e))
            return
        if new:
            # the pasted top-level units are selected, as they show (not every record:
            # the Objects tree and the Properties panel would work on each of them)
            self._sel = self._unit_roots(new)
            self._refresh()
            more = self._props_after_copy(self._sel)
            say(self, "Pasted %s.%s" % (plural(len(self._sel), "object"), more), "success", undo=True)

    def _unit_roots(self, indices) -> list:
        """The records of ``indices`` whose container is not among them: the
        top-level units a paste or an ungroup leaves, as the canvas selects them."""
        objs = self.doc.page.objects
        got = set(indices)
        return [i for i in sorted(got) if 0 <= i < len(objs) and objs[i].parent not in got]

    def _reorder(self, indices: list, where: str) -> None:
        self.commit_nudge()
        if self.doc is None or not indices:
            return
        indices = self._filter_template(indices, "reorder")
        if not indices:
            return
        self._sel = self.doc.reorder(indices, where)
        self._refresh()

    def _align(self, mode: str) -> None:
        self.commit_nudge()
        sel = self._filter_template(self._sel, "align") if self.doc else []
        if self.doc is None or not sel:
            return
        ref = self.align_reference(sel)
        if ref is False:
            return
        self.doc.align(sel, mode, reference=ref)
        self._refresh()

    def align_reference(self, sel, *, genie_hotspots: bool = False):
        """The box Align lines the units of ``sel`` up with (Settings > Editing 'Align to'):
        None = the selection box (the default, as the Graphics Builder), the box of the
        object selected last (it stays where it is), or the page; False when there is
        nothing to align (one unit, unless to the page)."""
        doc = self.doc
        n = len(doc.page.objects)
        roots = sorted({doc.root_of(i) for i in sel if 0 <= i < n})
        mode = getattr(self, "_align_to", "selection")
        if mode == "page":
            if not roots:
                return False
            pb = doc.parsed.page
            w = doc.page.appearance.width or pb.page_width or 0
            h = doc.page.appearance.height or pb.page_height or 0
            return (0, 0, int(w), int(h)) if w > 0 and h > 0 else False
        if len(roots) < 2:
            return False
        if mode == "last":
            key = self.view.key_root()
            key = doc.root_of(key) if key is not None and 0 <= key < n else None
            if key in roots:
                return doc.unit_box(key, genie_hotspots=genie_hotspots)
        return None

    def _distribute(self, axis: str) -> None:
        self.commit_nudge()
        sel = self._filter_template(self._sel, "distribute") if self.doc else []
        if self.doc is None or len(sel) < 3:
            return
        self.doc.distribute(sel, axis)
        self._refresh()

    def _same_size(self) -> None:
        self.commit_nudge()
        sel = self._filter_template(self._sel, "resize") if self.doc else []
        if self.doc is None or len(sel) < 2:
            return
        self.doc.make_same_size(sel, sel[-1])
        self._refresh()

    def _group_selection(self) -> None:
        self.commit_nudge()
        sel = self._filter_template(self._sel, "group") if self.doc else []
        if self.doc is None or len(sel) < 2:
            return
        n = len(self.doc.group_members(sel)[0])
        idx = self.doc.group_objects(sel)
        if idx is not None:
            self._sel = [idx]
            self._refresh()
            say(self, "Grouped %s." % plural(n, "object"), "success", undo=True)

    def _ungroup_selection(self) -> None:
        self.commit_nudge()
        if self.doc is None or not self._sel:
            return
        from ...editing import SymbolSetError

        # every selected group / genie, one undo step
        sel = self._filter_template(self._sel, "ungroup")
        roots = {self.doc.root_of(i) for i in sel if 0 <= i < len(self.doc.parsed.page.objects)}
        commands = sum(len(self.doc.input_children(r)) for r in roots)
        try:
            members = self.doc.ungroup_objects(sel) if sel else []
        except SymbolSetError as e:
            say(self, str(e), "warning")
            return
        if members:
            # the group's former direct children are selected (the top-level units now),
            # not each of its records
            self._sel = self._unit_roots(members)
            self._refresh()
            text = "Ungrouped %s." % plural(len(roots), "group")
            if commands:
                # the group's own touch / keyboard commands go with the group
                text += " Its touch and keyboard commands (%d) went with it." % commands
            say(self, text, "success", undo=True)
