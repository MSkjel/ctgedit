"""The colours new objects are drawn in."""

from __future__ import annotations

from ...editing_base import add_label
from ..messages import inform, warn

from ..main_window_base import (
    PageScene,
    QtWidgets,
    contextlib,
    option,
    paste_linked,
)

from ...infra.logsetup import note_exception as _note_exc


from ..main_window_base import (
    QtCore,
    QtGui,
    os,
)

from ...infra import caches as _caches
from ...features import object_colours as OC
from ..names import name_list, plural, plural_word
from ..notify import hint, say
from .texts import OPEN_PAGE_FIRST

#: the values last placed with each genie ('lib.element' lower case -> ({parameter: value},
#: the parameters picked from a list)), this session: the next Paste Genie form starts from
#: them, the number of its tag and labels one higher (features/genie_steps)
_LAST_GENIE_VALUES: dict = {}
_caches.register("window.new_object_colours._LAST_GENIE_VALUES", _LAST_GENIE_VALUES, on=("tests",))


def next_genie_values(ref: str, decl: dict):
    """The values the next placement of genie ``ref`` starts from (None when it was not
    placed yet this session), and those whose number went one higher."""
    from ...features.genie_steps import stepped_values

    last, chosen = _LAST_GENIE_VALUES.get(ref.lower(), (None, ()))
    if last is None:
        return None, {}
    low = {str(k).lower(): str(v) for k, v in last.items()}
    out = {k: low.get(str(k).lower(), v) for k, v in decl.items()} if decl else dict(last)
    stepped = stepped_values(out, decl, chosen)
    out.update(stepped)
    return out, stepped


def note_genie_values(ref: str, values, chosen=None) -> None:
    """Remember the values genie ``ref`` was placed with; ``chosen``: the parameters picked
    from a list (None: placed without the form, as the last time)."""
    if values is None:
        return
    if chosen is None:
        chosen = _LAST_GENIE_VALUES.get(ref.lower(), (None, ()))[1]
    _LAST_GENIE_VALUES[ref.lower()] = (dict(values), tuple(chosen))


def shift_held() -> bool:
    """Shift is held now (asked of the system: a drop's modifiers may be stale)."""
    return bool(QtGui.QGuiApplication.queryKeyboardModifiers() & QtCore.Qt.ShiftModifier)


class NewObjectColours:
    """The fill and line colours new objects take, and their commands."""

    # ----------------------------------------------------------- the colours of new objects
    @property
    def _draw_colour(self) -> int:
        """The one colour the armed tool gives a new object (draw_styles.creation_colour:
        the text colour for Text and Number, the line colour for lines and outlines, the
        fill colour for shapes), on the page shown. Read only: the colours are the tool
        row's (draw_styles.set_colour)."""
        from ..editor import draw_styles as DS

        view = getattr(self, "view", None)
        tool = "rectangle"
        try:
            tool = view.tool() if view is not None else tool
        except RuntimeError:  # swallow-ok: the canvas is going (the window closes)
            pass
        if DS.kind_of_tool(tool) is None:
            tool = "rectangle"
        c = DS.creation_colour(tool, self._colour_page())
        return DS.colours(self._colour_page())["fill"] if c is None else c

    def _create_styled(self, tool: str, rect=None, nodes=None, *, colour=None, **kw) -> int:
        """``doc.create_object`` with the look of new objects (ui/editor/draw_styles): the tool's
        colour, then its style (style_for, through doc.apply_appearance: the record of
        drawing the object and pasting that appearance), as ONE undo step. ``colour`` None
        keeps the factory colour (a button, a symbol)."""
        from ..editor import draw_styles as DS

        doc = self.doc
        style_tool = "freehand" if tool == "polyline" else tool
        kind = DS.kind_of_tool(style_tool)
        if kind is None:
            return doc.create_object(tool, rect, nodes, colour=colour, **kw)
        page = doc.page
        if colour is not None:
            colour = DS.creation_colour(style_tool, page)
        style = DS.style_for(kind, style_tool, page)
        label = add_label(tool)
        with doc.batch(label):
            idx = doc.create_object(tool, rect, nodes, colour=colour, **kw)
            if style:
                doc.apply_appearance([idx], style, label=label)
        return idx

    def _install_new_colours(self) -> None:
        """The colours of new objects follow the page shown (its colour, a tab switch, an
        undo): the squares are painted again (MainWindow construction)."""
        self.props.changed.connect(self._update_colour_button)
        self.doc_tabs.currentChanged.connect(self._update_colour_button)
        for a in (self.act_undo, self.act_redo):
            a.triggered.connect(self._update_colour_button)

    def _colour_page(self):
        """The page the colours of new objects contrast with (None: no page open)."""
        doc = getattr(self, "doc", None)
        return getattr(doc, "page", None) if doc is not None else None

    def shown_colours(self) -> dict:
        """What the tool row's colours show: the selection's with the Select tool, else
        those of new objects."""
        view = getattr(self, "view", None)
        if not getattr(self, "_sel", None) or view is None or view.tool() != "select":
            return self.new_object_colours()
        objects = self.doc.page.objects
        got = OC.common(objects[i] for i in self._coloured_selection())
        hollow = got.get(OC.FILL) == OC.HOLLOW
        out: dict = {p: got.get(p, 0xC0C0C0) for p in (OC.FILL, OC.LINE, OC.TEXT)}
        if hollow:
            out[OC.FILL] = 0
        return dict(out, no_fill=hollow, auto=False, selection=True, can=tuple(got))

    def _coloured_selection(self) -> list:
        """The selected objects whose colours can be set, those in a selected group too (not
        a placed genie's: its library element has them)."""
        from ..objprops.registry import placed_genie_of

        objects = self.doc.page.objects
        out = {i: None for i in self._sel if 0 <= i < len(objects)}
        for i in [i for i in out if objects[i].members]:
            out.update((j, None) for j in self.doc.subtree(i) if placed_genie_of(self.doc, j) is None)
        return self._filter_template(list(out), "colour", quiet=True)

    def new_object_colours(self) -> dict:
        """The colours of new objects: fill, line and text on the page shown, No fill and
        whether they follow the page."""
        from ..editor import draw_styles as DS

        out = dict(DS.colours(self._colour_page()))
        out["no_fill"] = DS.no_fill()
        out["auto"] = DS.colour_mode() == "auto"
        return out

    def _update_colour_button(self, *_a) -> None:
        """The colour squares and the colour commands show the colours as they are now."""
        from ..editor import draw_styles as DS

        pair = getattr(self, "new_colours", None)
        if pair is not None:
            with contextlib.suppress(RuntimeError):
                pair.refresh()
        for name, on in (
            ("act_new_no_fill", DS.no_fill()),
            ("act_new_colours_auto", DS.colour_mode() == "auto"),
        ):
            a = getattr(self, name, None)
            if a is not None and a.isChecked() != on:
                blocked = a.blockSignals(True)
                a.setChecked(on)
                a.blockSignals(blocked)
        panel = getattr(self, "props", None)
        if (
            panel is not None
            and getattr(panel, "_tool", "select") not in ("", "select")
            and hasattr(panel, "refresh_tool_style")
        ):
            panel.refresh_tool_style()

    def _colour_popover(self, target: str = "fill") -> None:
        """The colour picker of a colour of new objects (Objects > Colours of New Objects):
        ``target`` 'fill' / 'line' / 'text'."""
        from ..colour_swatches import PartColourPicker
        from ..editor import draw_styles as DS

        pop = PartColourPicker(target, self.new_object_colours(), self)
        page = self._colour_page()

        def chosen(which, colour):
            DS.set_colour(which, colour, page)
            self._update_colour_button()
            say(
                self,
                {
                    "fill": "New shapes are filled with #%06X.",
                    "line": "New lines and shape edges are #%06X.",
                    "text": "New text is #%06X.",
                }[which]
                % (colour & 0xFFFFFF),
            )

        pop.chosen.connect(chosen)
        pop.noFillToggled.connect(self._set_new_no_fill)
        pop.swapped.connect(self._swap_new_colours)
        pop.autoToggled.connect(self._set_new_colours_auto)
        self._open_colour_popover(pop)

    def _open_colour_popover(self, pop) -> None:
        # a new picker per click (the palette may have changed): let each go
        # once it is closed -- picked, eye-dropped or dismissed
        pop.finished.connect(pop.deleteLater)
        anchor = getattr(self, "new_colours", None)
        if anchor is not None and not anchor.isVisible():
            anchor = None
        pop.open_under(anchor)

    def _on_swatch_part(self, part: str) -> None:
        """A click on one of the tool row's colours: the selection's, else of new objects."""
        st = self.shown_colours()
        if not st.get("selection"):
            self._colour_popover(part)
            return
        from ..colour_swatches import PartColourPicker

        pop = PartColourPicker(part, st, self)
        pop.chosen.connect(self._colour_selection)
        pop.noFillToggled.connect(lambda on: self._fill_selection(not on))
        pop.swapped.connect(self._swap_selection_colours)
        self._open_colour_popover(pop)

    def _colour_selection(self, part: str, colour: int) -> None:
        """``colour`` as the fill, line or text colour of what is selected."""
        self._put_colours("%s colour" % part, lambda _o: {part: colour})

    def _fill_selection(self, on: bool) -> None:
        """Fill the selected shapes in the colour they had, or empty them."""

        def want(o):
            return {OC.FILL: (o.style.fill_colour or 0) & 0xFFFFFF if on else OC.HOLLOW}

        self._put_colours("fill" if on else "no fill", want)

    def _swap_selection_colours(self) -> None:
        def want(o):
            fill = OC.colour(o, OC.FILL)
            if OC.FILL not in OC.parts(o) or fill == OC.HOLLOW:
                return {}
            return {OC.FILL: OC.colour(o, OC.LINE), OC.LINE: fill}

        self._put_colours("swap fill and line", want)

    def _put_colours(self, label: str, want) -> None:
        """``want(object)`` = {part: colour} for each selected object, as one undo step."""
        self.commit_nudge()
        doc, refused = self.doc, 0
        if doc is None:
            return
        with doc.batch(label):
            for i in self._coloured_selection():
                obj = doc.page.objects[i]
                for part, c in want(obj).items():
                    if part in OC.parts(obj) and not OC.put(doc, i, part, c):
                        refused += 1
        self._refresh()
        if refused:
            say(
                self,
                "%s takes its colours from the library." % plural(refused, "object").capitalize(),
                "warning",
            )

    def _swap_new_colours(self) -> None:
        """Objects > Colours of New Objects > Swap Fill and Line (Shift+X)."""
        from ..editor import draw_styles as DS

        DS.swap_fill_and_line(self._colour_page())
        self._update_colour_button()
        c = DS.colours(self._colour_page())
        say(self, "New shapes: fill #%06X, line #%06X." % (c["fill"], c["line"]))

    def _set_new_no_fill(self, on: bool) -> None:
        from ..editor import draw_styles as DS

        DS.set_no_fill(bool(on))
        self._update_colour_button()
        say(self, "New shapes are drawn hollow." if on else "New shapes are filled again.")

    def _set_new_colours_auto(self, on: bool) -> None:
        from ..editor import draw_styles as DS

        DS.set_colour_mode("auto" if on else "fixed", self._colour_page())
        self._update_colour_button()
        say(
            self,
            "The colours of new objects contrast with the page."
            if on
            else "New objects take the colours you picked.",
        )

    def _arm_symbol_placement(self, library: str, element: str, ext: str) -> None:
        if self.doc is None:
            say(self, OPEN_PAGE_FIRST, "warning")
            return
        self._pending_symbol = (library, element, ext)
        self._pending_composite = None
        self._set_tool("symbol")
        if ext == "ctm":
            text = "Click on the page to place the genie %s.%s. Shift+click reuses the last values." % (
                library,
                element,
            )
        else:
            text = "Click on the page to place the symbol %s.%s, or drag a box to size it." % (
                library,
                element,
            )
        hint(self, text, 0)
        self.view.show_place_ghost(library, element, ext)

    def _place_ghost_info(self, library: str, element: str, ext: str):
        """(w, h) of a library element (its outline while it is placed), or None."""
        if self.doc is None:
            return None
        try:
            size = self.doc.library_element_size(library, element, ext)
        except Exception:  # noqa: BLE001
            _note_exc("window.new_object_colours._place_ghost_info")
            return None
        if not size:
            return None
        return int(size[0]), int(size[1])

    def _paste_library_dialog(self, kind: str) -> None:
        """Objects > Symbol, Genie and Super Genie: choose the element, then click where it
        goes."""
        if self.doc is None:
            say(self, OPEN_PAGE_FIRST, "warning")
            return
        from ..browser import PageBrowserDialog

        titles = {"symbol": "Symbol", "genie": "Genie", "supergenie": "Super Genie"}
        # a symbol pick shows the Linked check box (genies are always linked)
        extra = {"linked_option": True} if kind == "symbol" else {}
        pick = PageBrowserDialog.get_library_element(
            self,
            os.path.dirname(os.path.abspath(self.doc.path)),
            "symbol" if kind == "symbol" else "genie",
            title=titles.get(kind),
            super_genies=None if kind == "symbol" else kind == "supergenie",
            **extra,
        )
        self._sync_paste_linked()
        if pick is None:
            if kind == "symbol":
                self._set_tool(self.view.tool())  # (the tool that was active keeps its mark)
            return
        library = os.path.splitext(os.path.basename(pick[0]))[0]
        self._arm_symbol_placement(library, pick[1], "ctl" if kind == "symbol" else "ctm")

    def _page_thumbnail_for(self, doc):
        """The TH thumbnail of another page document (a super genie page
        created by a placement), rendered in a scratch scene."""
        from ...format import thumbnail as _thumb

        pb = doc.parsed.page
        pw = (doc.page.appearance.width if doc.page is not None else 0) or pb.page_width
        ph = (doc.page.appearance.height if doc.page is not None else 0) or pb.page_height
        tw, th = _thumb.thumb_size(pw, ph)
        if not tw or doc.page is None:
            return None
        scene = PageScene()
        try:
            scene.set_page(doc.page)
            img = QtGui.QImage(tw, th, QtGui.QImage.Format_RGB32)
            img.fill(QtCore.Qt.white)
            painter = QtGui.QPainter(img)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)
            try:
                with scene.export_only(None):
                    scene.render(painter, QtCore.QRectF(0, 0, tw, th), QtCore.QRectF(0, 0, pw, ph))
            finally:
                painter.end()
            bits = bytes(memoryview(img.constBits()))[: tw * th * 4]
            return _thumb.encode(bits, tw, th)
        finally:
            scene.clear()
            scene.deleteLater()

    def _report_super_pages(self, reports) -> None:
        """After a genie placement / genie save: the super genie pages it
        created (CtDraw creates them then too) -- or why one could not be."""
        made = [r for r in reports if r.get("status") == "created"]
        # a page written with a save warning (its database rows refused ...)
        bad = [
            r
            for r in reports
            if r.get("status") in ("missing", "failed") or (r.get("status") == "created" and r.get("detail"))
        ]
        for r in made:
            with contextlib.suppress(Exception):
                self._saved_page_elsewhere(r["path"])
        if made:
            projects = sorted({os.path.basename(os.path.dirname(r["path"])) for r in made})
            say(
                self,
                "Created the super genie %s %s in project %s (compile to use %s)."
                % (
                    plural_word(len(made), "page"),
                    ", ".join(r["name"] for r in made),
                    ", ".join(projects),
                    "them" if len(made) > 1 else "it",
                ),
                "success",
            )
        if bad:
            # non-blocking: the placement itself succeeded
            from ..messages import notice_box

            box = notice_box(
                self,
                "Super Genie Page",
                "The genie was placed, but these super genie pages could not be created:"
                "\n\n%s\n\nIts popups do not open at runtime until they exist."
                % "\n".join("• %s (%s): %s" % (r["name"], r["element"], r["detail"]) for r in bad),
                warning=True,
            )
            box.show()
            self._super_page_box = box

    def _saved_page_elsewhere(self, path: str) -> None:
        """A page file written outside the open tabs: the browsers / catalog
        re-list its project."""
        from ...io.catalog import catalog_for

        with contextlib.suppress(Exception):
            cat = catalog_for()
            info = cat.project_for_dir(os.path.dirname(os.path.abspath(path)))
            if info is not None:
                cat.touch(info)

    def _on_library_drop(self, library: str, element: str, ext: str, pos: QtCore.QPointF) -> None:
        """A Library-panel card dropped on the page: paste it there."""
        self._place_library(library, element, ext, (int(pos.x()), int(pos.y())))

    def _unknown_equipment(self, values) -> list:
        """The equipment of the placed copies (``values``: each one's inputs) that the
        page's projects do not have."""
        from ..panels.sa_pickers import unknown_equipment

        path = self.doc.path
        return unknown_equipment(os.path.dirname(os.path.abspath(path)), values) if path else []

    def _place_library(self, library: str, element: str, ext: str, pos):
        """Paste a library genie or symbol at ``pos``. The Symbol tool stays after it, or after
        a cancelled form (Settings 'Keep the tool after drawing or placing an object')."""
        idx = None
        cancelled = False
        try:
            if self.doc is None:
                say(self, OPEN_PAGE_FIRST, "warning")
                return None
            x, y = int(pos[0]), int(pos[1])
            # (an underlaid page's object corner near it catches it, else the grid: the
            # same element placed where the reference has it; where the outline showed it)
            snap = getattr(self, "act_snap", None)
            x, y = self.view.placement_point(x, y, grid=bool(snap is not None and snap.isChecked()))
            params = chosen = size = None
            placed_with = ""
            copies: list = []  # Paste Genie's copies: (corner, values) of each
            if ext == "ctm":
                # (a genie placed into itself, or into a genie it holds a copy of: said
                # before its parameters are asked for)
                why = self.doc.placement_refusal(library, element, ext)
                if why:
                    inform(self, "Place", why)
                    return None
                try:
                    decl = self.doc.genie_parameters(library, element, ext)
                except Exception:  # noqa: BLE001
                    _note_exc("shell._place_library")
                    decl = {}
                # the genie's FORM (<library>.frm) when it has one -- CtDraw
                # shows the same form on Paste as on Edit
                form = self.doc.genie_form_for(library, element)
                ref = "%s.%s" % (library, element)
                last, stepped = next_genie_values(ref, decl or {})
                if last is not None and shift_held():
                    # Shift: the last values, their number one higher, without the form
                    params = last
                    if stepped:
                        placed_with = " with " + ", ".join("%s %s" % kv for kv in stepped.items())
                elif decl or form is not None:
                    from ..dialog.genie_dialogs import GeniePasteDialog

                    problems = [] if form is not None else self.doc.genie_form_problems(library, element)
                    size = self.doc.library_element_size(library, element, ext)
                    dlg = GeniePasteDialog(
                        ref,
                        decl if last is None else last,
                        self._tag_completion(),
                        self,
                        form=form,
                        list_values=self.doc.form_list_values,
                        an=self.doc.next_placement_an(),
                        problems=problems,
                        pickers=self._genie_pickers(),
                        uses=self.doc.genie_uses_for(library, element, decl),
                        decl=decl,
                        size=size,
                        stepped=stepped,
                    )
                    show = self.view.set_place_copies
                    dlg.copiesChanged.connect(lambda d=dlg: show(d.corners((x, y)), size))
                    try:
                        if dlg.exec() != QtWidgets.QDialog.Accepted:
                            cancelled = True
                            return None
                    finally:
                        show([], None)
                    params = dlg.values()
                    copies = dlg.copies((x, y))
                    chosen = dlg.params_form.chosen()
            # a symbol is pasted linked or as an unlinked copy (the Linked
            # setting: Library panel / Objects > Paste Symbols Linked)
            linked = ext != "ctl" or paste_linked()
            copies = copies or [((x, y), params)]
            placed: list = []
            try:
                with (
                    self.doc.batch("place %d genies" % len(copies))
                    if copies[1:]
                    else contextlib.nullcontext()
                ):
                    for at, params in copies:
                        idx = self.doc.place_library_element(
                            library,
                            element,
                            ext,
                            at,
                            params,
                            linked=linked,
                            page_thumbnail=self._page_thumbnail_for,
                            dialog=params is not None,
                        )
                        if idx is not None:
                            placed.append(idx)
            except Exception as e:  # noqa: BLE001
                idx = None
                warn(self, "Place", "%s.%s: %s" % (library, element, e))
                return None
            if idx is not None and ext == "ctm":
                note_genie_values("%s.%s" % (library, element), params, chosen)
            self._sel = placed
            self._refresh()
            with contextlib.suppress(Exception):
                self.library_dock.note_placed(library, element, ext)
            text = "Placed %s%s.%s%s%s." % (
                "%d of " % len(placed) if copies[1:] else "",
                library,
                element,
                "" if linked else " (an unlinked copy)",
                placed_with,
            )
            missing = self._unknown_equipment([v for _at, v in copies]) if ext == "ctm" else []
            if missing:
                text += " Not in the project: %s." % name_list(missing, 3)
            say(self, text, "warning" if missing else "success", undo=True)
            self._report_super_pages(getattr(self.doc, "super_pages", None) or [])
            if idx is not None and ext == "ctl" and option("props_on_new"):
                self._props_after_new(idx)
        finally:
            if not ((idx is not None or cancelled) and getattr(self, "_keep_tool", False)):
                self._set_tool("select")
        return idx
