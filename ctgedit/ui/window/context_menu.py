"""The canvas right-click menu, built from sections other modules can add to."""

from __future__ import annotations
from ..style.theme import icon as theme_icon

from typing import Callable, Dict, NamedTuple

from PySide6 import QtCore, QtWidgets

from ...model.document import ObjectKind


class Section(NamedTuple):
    name: str
    order: int
    builder: Callable


#: the registered sections by name
_SECTIONS: Dict[str, Section] = {}


def register_section(name: str, order: int, builder: Callable) -> None:
    """Add (or replace) the section ``name``: ``builder(win, menu, ctx)`` adds its entries."""
    _SECTIONS[name] = Section(name, int(order), builder)


def unregister_section(name: str) -> None:
    _SECTIONS.pop(name, None)


def sections() -> list:
    """The sections in menu order."""
    return sorted(_SECTIONS.values(), key=lambda s: (s.order, s.name))


def _hits_under(view, viewpos) -> list:
    """The page indices of the items under ``viewpos``, topmost first, each once."""
    from ...render.scene import PAGE_INDEX_ROLE

    out, seen = [], set()
    try:
        items = view.items(viewpos)
    except RuntimeError:
        return out
    for item in items:
        d = item.data(PAGE_INDEX_ROLE)
        if isinstance(d, int) and d not in seen:
            seen.add(d)
            out.append(d)
    return out


def make_context(win, global_pos: QtCore.QPoint, indices: list) -> dict:
    """The ``ctx`` the section builders get."""
    view = getattr(win, "view", None)
    scene_pos, hits, guide = None, [], None
    if view is not None:
        try:
            vp = view.viewport().mapFromGlobal(global_pos)
            scene_pos = view.mapToScene(vp)
            hits = _hits_under(view, vp)
            guide = view._guide_at(vp)
        except RuntimeError:  # swallow-ok: a view being destroyed, no point then
            scene_pos, hits, guide = None, [], None
    doc = getattr(win, "doc", None)
    units = set()
    if doc is not None:
        n = len(doc.page.objects)
        units = {doc.root_of(i) for i in indices if 0 <= i < n}
    return {
        "indices": list(indices),
        "units": units,
        "scene_pos": scene_pos,
        "hits_under": hits,
        "guide": guide,
    }


def build_canvas_menu(win, global_pos: QtCore.QPoint, indices: list) -> QtWidgets.QMenu:
    """The canvas's right-click menu for the selected roots ``indices`` (not shown)."""
    menu = QtWidgets.QMenu(win)
    ctx = make_context(win, global_pos, indices)
    for sec in sections():
        before = len(menu.actions())
        if before and not menu.actions()[-1].isSeparator():
            sep = menu.addSeparator()
        else:
            sep = None
        try:
            sec.builder(win, menu, ctx)
        except Exception as e:  # noqa: BLE001 -- one section must not cost the menu
            from ...infra import logsetup

            logsetup.note_exception("context_menu.%s" % sec.name, e)
        if sep is not None and len(menu.actions()) == before + 1:
            menu.removeAction(sep)  # the section added nothing
    while menu.actions() and menu.actions()[-1].isSeparator():
        menu.removeAction(menu.actions()[-1])
    return menu


def show_canvas_menu(win, global_pos: QtCore.QPoint, indices: list) -> None:
    menu = build_canvas_menu(win, global_pos, indices)
    menu.exec(global_pos)


# ------------------------------------------------------------------ the built-in sections
def _guide(win, menu, ctx) -> None:
    """A right-click on a guideline offers it: Guideline Position (Guidelines
    Setup on it) and Delete Guideline, where the page's Objects menu knows nothing of it."""
    g = ctx.get("guide")
    if not g:
        return
    axis, pos = g[0], int(round(g[1]))
    a = menu.addAction("Guideline Position…")
    a.setStatusTip(
        "Open Guidelines Setup on the %s guideline at %d px."
        % ("vertical" if axis == "v" else "horizontal", pos)
    )
    a.triggered.connect(lambda _=False: win.guideline_setup_at(axis, pos))
    d = menu.addAction("Delete Guideline")
    d.setStatusTip("Remove the %s guideline at %d px." % ("vertical" if axis == "v" else "horizontal", pos))
    d.triggered.connect(lambda _=False: win.delete_guideline(axis, pos))


def _object(win, menu, ctx) -> None:
    """The pages the selection opens, its properties, and what else it is: a genie's
    parameters and definition, a text, a picture."""
    if not ctx["indices"]:
        return
    _pages(win, menu, ctx)
    menu.addAction(win.act_obj_props)
    composite = win.act_update_composite.isEnabled()  # (its Edit Definition shows its parameters)
    for a in (win.act_genie_params, win.act_edit_definition, win.act_edit_text, win.act_bitmap_editor):
        if a.isEnabled() and not (composite and a is win.act_genie_params):
            menu.addAction(a)


def _pages(win, menu, ctx) -> None:
    """Open Page: the pages the selection's commands and genie parameters name."""
    from ...features.page_links import opened_pages

    pages = opened_pages(win.doc, sorted(ctx["units"]))
    if len(pages) > 1:
        menu = menu.addMenu("Open Page")
        menu.setIcon(win.act_open.icon())
    for name, path in pages:
        a = menu.addAction(name if len(pages) > 1 else "Open Page %s" % name)
        a.setIcon(win.act_open.icon())
        a.triggered.connect(lambda _=False, p=path: win.open_document(p))


def _clipboard(win, menu, ctx) -> None:
    on_objects = (win.act_cut, win.act_copy, win.act_paste, win.act_dup, win.act_del)
    for a in on_objects if ctx["indices"] else (win.act_paste,):
        menu.addAction(a)


def _submenu(menu, title: str, actions) -> None:
    sub = menu.addMenu(title)
    sub.setIcon(actions[0].icon())
    for a in actions:
        sub.addAction(a)


def _arrange(win, menu, ctx) -> None:
    """The stacking order, Group, Ungroup and Copy to Library where they can run,
    and the lock."""
    if not ctx["indices"]:
        return
    _submenu(menu, "Order", (win.act_front, win.act_fwd, win.act_bwd, win.act_back))
    for a in (win.act_group, win.act_ungroup):
        if a.isEnabled():
            menu.addAction(a)
    if any(win.doc.page.objects[u].kind is ObjectKind.GROUP for u in ctx["units"]):
        menu.addAction(win.act_copy_to_lib)
    menu.addAction(win.act_lock_toggle)


def _select(win, menu, ctx) -> None:
    """What lies under the pointer, Select Same, and Rotate and Flip."""
    _stack(win, menu, ctx)
    if ctx["indices"]:
        _submenu(menu, "Select Same", win.select_same_actions)
        _submenu(menu, "Rotate and Flip", (win.act_rot_cw, win.act_rot_ccw, win.act_flip_h, win.act_flip_v))


def _page(win, menu, ctx) -> None:
    """The page, where no object is: fit, its properties, its template, Simulate."""
    if ctx["indices"]:
        return
    menu.addAction(win.act_zoom_fit)
    menu.addAction(win.act_zoom_all)
    menu.addSeparator()
    menu.addAction(win.act_page_props)
    if win._page_has_template():
        menu.addAction(win.act_edit_template)
    if win.act_simulate.isEnabled():
        menu.addAction(win.act_simulate)


#: the icon of each kind of object in the Select list (the Objects panel's)
_KIND_ICONS = {
    "line": "line",
    "rectangle": "rectangle",
    "ellipse": "ellipse",
    "polygon": "polygon",
    "pipe": "pipe",
    "text": "text",
    "number": "number",
    "button": "button",
    "symbol": "symbol",
    "symbol_set": "symbol",
    "group": "group",
    "genie": "group",
    "composite_genie": "group",
}


def _locked(win, menu, ctx) -> None:
    """A right-click on a locked object: 'Unlock Genie AN 80' first."""
    if ctx["indices"] or getattr(win, "doc", None) is None:
        return
    for h in ctx["hits_under"]:
        root = win._locked_root_of(h)
        if root is not None:
            a = menu.addAction("Unlock %s" % win._unit_label(root))
            a.setIcon(theme_icon("unlock"))
            a.setStatusTip("Let this locked object be selected and moved again")
            a.triggered.connect(lambda _=False, r=root: win._unlock_root(r))
            return


def _stack(win, menu, ctx) -> None:
    """Two or more objects under the pointer: a Select list of them, the topmost first;
    the row under the mouse is outlined on the page, a click selects that object."""
    view = getattr(win, "view", None)
    sp = ctx.get("scene_pos")
    if view is None or sp is None or getattr(win, "doc", None) is None:
        return
    units = view.units_under(view.mapFromScene(sp))
    if len(units) < 2:
        return
    from ..names import row_info
    from ..style import theme

    sub = menu.addMenu("Select")
    sub.setIcon(win.act_sel_all.icon())
    objs = win.doc.page.objects
    for unit in units:
        root = min(unit)
        if not 0 <= root < len(objs):
            continue
        name = row_info(win.doc.page, root, objs[root], win.doc.genie_values).primary.replace("&", "&&")
        a = sub.addAction("%s\tAN %d" % (name, objs[root].an) if objs[root].an > 0 else name)
        a.setIcon(theme.icon(_KIND_ICONS.get(objs[root].kind.value, "unknown")))
        if root in ctx["units"]:
            # (selected now: checked, and in bold, since a menu row with an icon may not
            # show its check mark)
            a.setCheckable(True)
            a.setChecked(True)
            a.setFont(theme.font("body_strong"))
        a.hovered.connect(lambda u=list(unit): view.set_highlight(u))
        a.triggered.connect(lambda _=False, u=list(unit): view.select_units([u], reveal=False))
    sub.aboutToHide.connect(lambda: view.set_highlight([]))
    menu.aboutToHide.connect(lambda: view.set_highlight([]))


register_section("guide", 3, _guide)
register_section("locked", 5, _locked)
register_section("object", 20, _object)
register_section("clipboard", 30, _clipboard)
register_section("arrange", 40, _arrange)
register_section("select", 50, _select)
register_section("page", 90, _page)
