"""The menu bar: what is put on a page in Objects; checking, trying, compiling and running in
Project; no menu too long."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtWidgets  # noqa: E402
from qtkit import app as _app


@pytest.fixture()
def win():
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    yield w
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.deleteLater()


def _menu(win, title):
    return next(m for m in win.menuBar().findChildren(QtWidgets.QMenu) if m.title().replace("&", "") == title)


def _entries(menu):
    return [a for a in menu.actions() if not a.isSeparator()]


def test_the_menu_bar_has_the_graphics_builders_menus_and_a_project_menu(win):
    titles = [a.text().replace("&", "") for a in win.menuBar().actions()]
    assert titles == [
        "File",
        "Edit",
        "View",
        "Objects",
        "Arrange",
        "Text",
        "Project",
        "Tools",
        "Window",
        "Help",
    ]


def test_objects_holds_the_drawing_tools_and_the_objects_to_insert(win):
    objects = _menu(win, "Objects")
    acts = objects.actions()
    for tool in ("line", "rectangle", "ellipse", "text", "button", "symbol", "symbol_set"):
        assert win.tool_actions[tool] in acts, tool
    for tool in ("zoom", "pan", "measure"):
        assert win.tool_actions[tool] not in acts, tool
    for a in win.modern_v34_actions:  # Trend, Cicode Object
        assert a in acts
    insert = next(m for m in objects.findChildren(QtWidgets.QMenu) if m.title() == "Insert")
    assert all(a in insert.actions() for a in win.insert_actions)
    assert win._legacy_menu.menuAction() in acts


def test_objects_holds_the_genies_symbols_and_pictures(win):
    objects = _menu(win, "Objects")
    for a in (win.act_paste_genie, win.act_paste_super, win.act_paste_composite, win.act_paste_linked):
        assert a in objects.actions(), a.text()
    picture = next(m for m in objects.findChildren(QtWidgets.QMenu) if m.title() == "Picture")
    assert {win.act_import, win.act_import_flash, win.act_paste_flash} <= set(picture.actions())


def test_project_checks_tries_compiles_and_runs(win):
    project = _entries(_menu(win, "Project"))
    assert project == [
        win.act_check_page,
        win.act_check_workspace,
        win.act_check_project,
        win.act_next_finding,
        win.act_prev_finding,
        win.act_simulate,
        win.act_compile,
        win.act_run,
        win.act_update_pages,
        win.act_rename_pages,
        win.act_pack_libs,
        win.act_pack_db,
        win.act_restore_backup,
    ]
    view = _menu(win, "View").actions()
    assert win.act_preview_states in view and win.act_click_map in view


def test_no_menu_is_long(win):
    for bar in win.menuBar().actions():
        menu = _menu(win, bar.text().replace("&", ""))
        assert len(_entries(menu)) <= 30, (menu.title(), len(_entries(menu)))


def test_a_command_is_in_the_menus_once(win):
    from ctgedit.ui.dialog.palette import harvest_actions

    seen, twice = set(), []
    for a, _crumb, label in harvest_actions(win.menuBar()):
        if a in seen:
            twice.append(label)
        seen.add(a)
    assert not twice


def test_edit_definition_follows_the_selection(win, fx_page):
    win.open_document(fx_page("FxTplLinked"))
    page = win.doc.page
    genie = next(i for i in page.roots() if page.objects[i].is_genie)
    assert win.act_edit_definition in _entries(_menu(win, "Edit"))
    win._set_selection([])
    assert not win.act_edit_definition.isEnabled()
    win._set_selection([genie])
    assert win.act_edit_definition.isEnabled()
    n = len(win._docs)
    win.act_edit_definition.trigger()
    assert len(win._docs) == n + 1 and win.doc.element_name


def test_view_and_edit_have_their_submenus(win):
    view, edit = _menu(win, "View"), _menu(win, "Edit")
    zoom = next(m for m in view.findChildren(QtWidgets.QMenu) if m.title() == "Zoom")
    assert win.act_zoom_fit in zoom.actions() and win.act_zoom_fit not in view.actions()
    changes = next(m for m in view.findChildren(QtWidgets.QMenu) if m.title() == "Changes")
    assert win.act_mark_changes in changes.actions()
    lock = next(m for m in edit.findChildren(QtWidgets.QMenu) if m.title() == "Lock")
    assert win.act_break_lock in lock.actions()
    select = next(m for m in edit.findChildren(QtWidgets.QMenu) if m.title() == "Select")
    subs = {m.title() for m in select.findChildren(QtWidgets.QMenu)}
    assert {"Select Only", "Selection Box"} <= subs


def test_every_command_moved_is_still_in_a_menu(win):
    from ctgedit.ui.dialog.palette import harvest_actions

    crumbs = {a.objectName(): crumb for a, crumb, _l in harvest_actions(win.menuBar())}
    assert crumbs["act_update_pages"] == "Project"
    assert crumbs["act_preview_states"] == "View"
    assert crumbs["tool.line"] == "Objects"
    assert crumbs["act_zoom_100"] == "View > Zoom"
    assert crumbs["act_lock_toggle"] == "Edit > Lock"
    assert crumbs["sel.filter.shapes"] == "Edit > Select > Select Only"
    assert crumbs["act_close_builder"] == "Tools > External Tools"


def test_no_text_sends_the_user_to_a_menu_the_command_is_not_in(win):
    """A 'Tools > X' in a text names a command of the Tools menu, 'Project > X' one of the
    Project menu."""
    import ast
    import pathlib
    import re

    import ctgedit

    names = {
        title: {a.text().replace("&", "").rstrip("…") for a in _menu(win, title).actions() if a.text()}
        for title in ("Tools", "Project")
    }
    wrong = []
    for path in sorted(pathlib.Path(ctgedit.__file__).parent.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Constant) and isinstance(n.value, str)):
                continue
            for title, other in (("Tools", "Project"), ("Project", "Tools")):
                for said in re.findall(r"\b%s > ([A-Z][\w ]+)" % title, n.value):
                    if any(said.startswith(x) for x in names[other] - names[title]):
                        wrong.append("%s:%d: %s > %s" % (path.name, n.lineno, title, said))
    assert not wrong
