"""The menu bar: the Graphics Builder's Objects menu, a Project menu for the project jobs,
checking and testing in Tools, and View and Edit kept short."""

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


def test_project_holds_the_project_jobs_and_tools_the_checks(win):
    project = _entries(_menu(win, "Project"))
    assert project == [
        win.act_check_project,
        win.act_retarget_page,
        win.act_update_pages,
        win.act_rename_pages,
        win.act_pack_libs,
        win.act_pack_db,
        win.act_restore_backup,
    ]
    tools = _menu(win, "Tools").actions()
    for a in (
        win.act_check_page,
        win.act_check_workspace,
        win.act_check_display,
        win.act_preview_states,
        win.act_click_map,
        win.act_simulate,
    ):
        assert a in tools, a.text()
    view = _menu(win, "View").actions()
    assert win.act_preview_states not in view and win.act_click_map not in view


def test_view_and_edit_are_short(win):
    """Zoom, Changes and Lock are submenus; each menu has at most 30 entries."""
    view, edit = _menu(win, "View"), _menu(win, "Edit")
    assert len(_entries(view)) <= 30 and len(_entries(edit)) <= 30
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
    assert crumbs["act_preview_states"] == "Tools"
    assert crumbs["tool.line"] == "Objects"
    assert crumbs["act_zoom_100"] == "View > Zoom"
    assert crumbs["act_lock_toggle"] == "Edit > Lock"
    assert crumbs["sel.filter.shapes"] == "Edit > Select > Select Only"
    assert crumbs["act_close_builder"] == "Tools"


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
