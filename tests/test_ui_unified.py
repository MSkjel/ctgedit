"""The UI uses its shared pieces (docs/UI_GUIDE.md; the foundations listed there).

Each contract scans ctgedit/ui for a way around a shared piece. A file that still goes
around one is on the contract's allow list (a module-level set below): the list may only
shrink. A file taken off the list must keep to the rule; a name on a list for a file that
keeps to it already fails too (take it off)."""

import ast
import os
import re

import pytest

UI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ctgedit", "ui")


def _files():
    for dp, _dn, fns in os.walk(UI):
        if "__pycache__" in dp:
            continue
        for fn in fns:
            if fn.endswith(".py"):
                path = os.path.join(dp, fn)
                yield os.path.relpath(path, UI).replace(os.sep, "/"), path


_SOURCES = {}


def _source(path):
    s = _SOURCES.get(path)
    if s is None:
        s = _SOURCES[path] = open(path, encoding="utf-8").read()
    return s


def _code_lines(text):
    """(line number, line) of the lines that are not comments."""
    for n, line in enumerate(text.splitlines(), 1):
        if not line.lstrip().startswith("#"):
            yield n, line


def _dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return list(reversed(parts))


def _strings(tree):
    """(line, text) of every string constant that is not a docstring."""
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                docs.add(id(body[0].value))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            yield node.lineno, node.value


# --------------------------------------------------------------------------- the scanners
def raw_message_boxes(rel, text):
    """QMessageBox made or shown outside ui/messages."""
    if rel == "messages.py":
        return []
    out = []
    shows = {"QMessageBox", "question", "warning", "information", "critical", "about"}
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Call):
            d = _dotted(node.func)
            if "QMessageBox" in d and d[-1] in shows:
                out.append(node.lineno)
        elif isinstance(node, ast.ClassDef):
            if any("QMessageBox" in _dotted(b) for b in node.bases):
                out.append(node.lineno)
    return out


def button_boxes(rel, text):
    """A QDialogButtonBox built outside ui/dialog_buttons."""
    if rel == "dialog_buttons.py":
        return []
    tree = ast.parse(text)
    aliases = {"QDialogButtonBox"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and _dotted(node.value)[-1:] == ["QDialogButtonBox"]:
            for t in node.targets:
                if isinstance(t, ast.Name):
                    aliases.add(t.id)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            d = _dotted(node.func)
            if d and d[-1] in aliases:
                out.append(node.lineno)
    return out


_HEX = re.compile(r"(?<![\w&])#[0-9a-fA-F]{6}\b")


def colour_literals(rel, text):
    """A hex colour in a string, or QColor(r, g, b[, a]) / QColor('#rrggbb'), outside the
    theme and the glyphs (a design colour goes through theme.color / theme.DARK; a colour
    of page art through theme.fixed)."""
    if rel.startswith("style/"):
        return []
    tree = ast.parse(text)
    out = [n for n, s in _strings(tree) if _HEX.search(s)]
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _dotted(node.func)[-1:] == ["QColor"] and node.args:
            a = node.args
            if all(isinstance(x, ast.Constant) and isinstance(x.value, int) for x in a) and len(a) >= 3:
                out.append(node.lineno)
    return sorted(set(out))


_HEADING = re.compile(r"\.setBold\(|font-weight|<b>")


def hand_made_headings(rel, text):
    """A bold heading made by hand (setBold, 'font-weight', '<b>'): a section heading is
    theme.section_heading, a font is theme.font(role)."""
    if rel.startswith("style/"):
        return []
    return [n for n, line in _code_lines(text) if _HEADING.search(line)]


_SEARCH_PLACEHOLDER = re.compile(r"setPlaceholderText\(\s*[\"'](?:Search|Filter|Find|Type to)", re.I)


def plain_search_boxes(rel, text):
    """A QLineEdit used as a search or filter box (its placeholder says so): the box is
    theme.SearchField (the '.*' toggle, TextMatch, Esc clears, arrows move in the list)."""
    if rel == "style/theme.py":
        return []
    return [n for n, line in _code_lines(text) if _SEARCH_PLACEHOLDER.search(line)]


_SHOW_MESSAGE = re.compile(r"\.showMessage\(")


def status_messages(rel, text):
    """statusBar().showMessage outside the feedback module: a result is notify.say, a
    transient hint notify.hint."""
    if rel in ("notify.py", "panels/status_items.py"):
        return []
    return [n for n, line in _code_lines(text) if _SHOW_MESSAGE.search(line)]


_RADIUS = re.compile(r"radius\s*:\s*\d")


def hard_radii(rel, text):
    """A border radius written as a number in a stylesheet: theme.radius_qss / the QSS
    builders of the theme (one radius scale)."""
    if rel == "style/theme.py":
        return []
    return [n for n, line in _code_lines(text) if _RADIUS.search(line)]


_SPIN = {"QSpinBox", "QDoubleSpinBox"}


def plain_spin_boxes(rel, text):
    """A QSpinBox / QDoubleSpinBox made outside ui/number_field (NumberField: '+8', units,
    the field rules)."""
    if rel == "number_field.py":
        return []
    out = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Call) and _dotted(node.func)[-1:] and _dotted(node.func)[-1] in _SPIN:
            out.append(node.lineno)
        elif isinstance(node, ast.ClassDef) and any(
            _dotted(b)[-1:] and _dotted(b)[-1] in _SPIN for b in node.bases
        ):
            out.append(node.lineno)
    return out


_ROW_SIZE = re.compile(r"setDefaultSectionSize\((?![^)]*row_height)")


def fixed_row_heights(rel, text):
    """A view's row height set to a number (setDefaultSectionSize(20)): theme.row_height()
    follows the text size and the Density setting."""
    return [n for n, line in _code_lines(text) if _ROW_SIZE.search(line)]


# --------------------------------------------------------------------------- allow lists
# The files that still go around a shared piece, by contract. The area work empties them:
# a file comes off its list when it keeps to the rule.

#: raw QMessageBox (ui/messages: confirm, confirm_destructive, choose, ask_save, warn, inform,
#: error_box)
MESSAGE_BOX_ALLOW = {
    "browser/dialog.py",
    "builder_close.py",
    "dialog/genie_form_editor.py",
    "dialog/replace_genie.py",
    "dialog/supergenie_dialogs.py",
    "lifecycle.py",
    "panels/diag_ui.py",
    "prefs/settings_dialog.py",
    "simulate/sim_dialogs.py",
    "simulate/window.py",
    "window/auto_changes.py",
    "window/commands.py",
    "window/files.py",
    "window/new_object_colours.py",
    "window/open_genie_updates.py",
    "window/picture_tools.py",
    "window/tabs.py",
    "window/workspace.py",
}
#: QDialogButtonBox built by hand (ui/dialog_buttons: dialog_buttons, close_buttons)
BUTTON_BOX_ALLOW = {
    "dialog/about.py",
    "dialog/activex_insert.py",
    "dialog/bitmap_editor.py",
    "dialog/check_project.py",
    "dialog/composite_dialogs.py",
    "dialog/dialogs.py",
    "dialog/duplicate_pictures.py",
    "dialog/find_dialog.py",
    "dialog/genie_form_editor.py",
    "dialog/history_versions.py",
    "dialog/library_dialogs.py",
    "dialog/pack_dialog.py",
    "dialog/page_props.py",
    "dialog/picture_import.py",
    "dialog/rename_dialog.py",
    "dialog/rename_pages.py",
    "dialog/replace_genie.py",
    "dialog/save_changes.py",
    "dialog/select_dialogs.py",
    "dialog/shortcuts_window.py",
    "dialog/symbol_set_dialog.py",
    "dialog/updates.py",
    "editor/navbar.py",
    "editor/saved_views.py",
    "editor/underlay_panel.py",
    "jobs/run_results.py",
    "objprops/expression.py",
    "objprops/sheet.py",
    "panels/diag_ui.py",
    "panels/sa_pickers.py",
    "panels/styles_gallery.py",
    "prefs/keymap_page.py",
    "prefs/settings_dialog.py",
    "recovery.py",
    "simulate/outside_access.py",
    "simulate/sim_dialogs.py",
}
#: hex / rgb colour literals (theme.color, theme.DARK in a stylesheet, theme.fixed)
COLOUR_LITERAL_ALLOW = {
    "browser/dialog.py",
    "browser/preview.py",
    "colour_picker.py",
    "dialog/bitmap_editor.py",
    "dialog/colour_dialogs.py",
    "dialog/composite_dialogs.py",
    "dialog/help_window.py",
    "dialog/library_dialogs.py",
    "dialog/picture_import.py",
    "dialog/shortcuts_window.py",
    "editor/toolbox.py",
    "objprops/cicode_assist.py",
    "objprops/expression.py",
    "objprops/fill.py",
    "panels/library_panel.py",
    "panels/objects_dock.py",
    "panels/properties.py",
    "panels/properties_parts.py",
    "panels/styles_gallery.py",
    "prefs/keymap_page.py",
    "prefs/settings_dialog.py",
    "prefs/settings_pages.py",
    "search_rows.py",
    "simulate/alarm_panels.py",
    "simulate/canvas.py",
    "simulate/controls.py",
    "simulate/perf_view.py",
    "window/view.py",
}
#: hand-made bold headings (theme.section_heading, theme.font)
HEADING_ALLOW = {
    "browser/dialog.py",
    "browser/project_tree.py",
    "dialog/composite_dialogs.py",
    "dialog/dialogs.py",
    "dialog/genie_dialogs.py",
    "dialog/help_window.py",
    "dialog/library_dialogs.py",
    "dialog/palette.py",
    "dialog/shortcuts_window.py",
    "objprops/cicode_assist.py",
    "panels/doc_tabs.py",
    "panels/history_dock.py",
    "panels/library_panel.py",
    "panels/objects_dock.py",
    "panels/preview_states.py",
    "panels/properties.py",
    "panels/properties_parts.py",
    "panels/styles_gallery.py",
    "panels/tags_dock.py",
    "pick_fields.py",
    "prefs/keymap_page.py",
    "prefs/settings_pages.py",
    "simulate/canvas.py",
    "simulate/outside_access.py",
    "simulate/panels.py",
    "simulate/perf_view.py",
    "simulate/sim_dialogs.py",
    "simulate/window.py",
    "swatch_pair.py",
    "window/context_menu.py",
}
#: QLineEdit as a search box (theme.SearchField, theme.search_placeholder)
SEARCH_BOX_ALLOW = {
    "dialog/help_window.py",
    "dialog/palette.py",
    "panels/preview_states.py",
    "prefs/keymap_page.py",
    "simulate/inspector.py",
}
#: statusBar().showMessage (notify.say, notify.hint)
STATUS_MESSAGE_ALLOW = {
    "builder_close.py",
    "colour_picker.py",
    "dialog/help_window.py",
    "dialog/history_versions.py",
    "dialog/quick_open.py",
    "dialog/replace_genie.py",
    "dialog/shortcuts_window.py",
    "dialog/updates.py",
    "editor/underlay.py",
    "help.py",
    "jobs/job_progress.py",
    "main_window.py",
    "modeless.py",
    "panels/changes_dock.py",
    "panels/diag_ui.py",
    "panels/history_dock.py",
    "panels/styles_gallery.py",
    "prefs/keymap.py",
    "prefs/settings_dialog.py",
    "simulate/sim_dialogs.py",
    "simulate/window.py",
    "window/arrange_commands.py",
    "window/auto_changes.py",
    "window/canvas_edits.py",
    "window/canvas_selection.py",
    "window/commands.py",
    "window/drawing_room.py",
    "window/element_users.py",
    "window/files.py",
    "window/format_painter.py",
    "window/help_commands.py",
    "window/hidden_objects.py",
    "window/import_commands.py",
    "window/library.py",
    "window/libwatch.py",
    "window/navigation.py",
    "window/new_object_colours.py",
    "window/node_editing.py",
    "window/objects_panel_sync.py",
    "window/open_commands.py",
    "window/open_genie_updates.py",
    "window/page_debug.py",
    "window/page_drops.py",
    "window/page_templates.py",
    "window/picture_tools.py",
    "window/project_tools.py",
    "window/ribbon_settings.py",
    "window/shell.py",
    "window/special_objects.py",
    "window/tab_menu.py",
    "window/tab_moves.py",
    "window/tabs.py",
    "window/text_edit.py",
    "window/view.py",
    "window/window_prefs.py",
    "window/workspace.py",
}
#: border radius numbers (theme.radius_qss, theme.surface_qss / banner_qss / chip_qss ...)
RADIUS_ALLOW = {
    "browser/preview.py",
    "colour_picker.py",
    "dialog/colour_dialogs.py",
    "dialog/palette.py",
    "dialog/quick_open.py",
    "editor/navbar.py",
    "panels/doc_tabs.py",
    "panels/library_panel.py",
    "panels/objects_dock.py",
    "panels/properties.py",
    "panels/properties_parts.py",
    "panels/start_page.py",
    "panels/status_items.py",
    "panels/styles_gallery.py",
    "ribbon.py",
    "simulate/window.py",
    "toast.py",
}
#: plain spin boxes (number_field.NumberField)
SPIN_BOX_ALLOW = {
    "dialog/arrange_dialogs.py",
    "dialog/bitmap_editor.py",
    "dialog/colour_dialogs.py",
    "dialog/composite_dialogs.py",
    "dialog/dialogs.py",
    "dialog/genie_form_editor.py",
    "dialog/library_dialogs.py",
    "dialog/page_props.py",
    "dialog/picture_import.py",
    "dialog/rename_dialog.py",
    "editor/canvas_options.py",
    "editor/underlay_panel.py",
    "main_window.py",
    "objprops/alarm_indicator.py",
    "objprops/appearance.py",
    "objprops/fill.py",
    "objprops/input.py",
    "objprops/trend.py",
    "objprops/vertices.py",
    "prefs/job_options.py",
    "prefs/settings_dialog.py",
    "simulate/outside_access.py",
    "simulate/panels.py",
    "simulate/settings_dialog.py",
}
#: fixed row heights (theme.row_height)
ROW_HEIGHT_ALLOW = {
    "dialog/rename_pages.py",
    "dialog/shortcuts_window.py",
    "dialog/symbol_set_dialog.py",
    "objprops/conditions.py",
    "objprops/expression.py",
    "objprops/trend.py",
    "panels/tags_dock.py",
    "prefs/keymap_page.py",
    "simulate/inspector.py",
}

CONTRACTS = {
    "raw_message_boxes": (raw_message_boxes, "MESSAGE_BOX_ALLOW"),
    "button_boxes": (button_boxes, "BUTTON_BOX_ALLOW"),
    "colour_literals": (colour_literals, "COLOUR_LITERAL_ALLOW"),
    "hand_made_headings": (hand_made_headings, "HEADING_ALLOW"),
    "plain_search_boxes": (plain_search_boxes, "SEARCH_BOX_ALLOW"),
    "status_messages": (status_messages, "STATUS_MESSAGE_ALLOW"),
    "hard_radii": (hard_radii, "RADIUS_ALLOW"),
    "plain_spin_boxes": (plain_spin_boxes, "SPIN_BOX_ALLOW"),
    "fixed_row_heights": (fixed_row_heights, "ROW_HEIGHT_ALLOW"),
}


def offenders(scan):
    """{file: [lines]} of the files ``scan`` finds."""
    out = {}
    for rel, path in _files():
        hits = scan(rel, _source(path))
        if hits:
            out[rel] = hits
    return out


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_the_ui_keeps_to_the_contract(name):
    scan, allow_name = CONTRACTS[name]
    allow = globals()[allow_name]
    bad = {f: lines for f, lines in offenders(scan).items() if f not in allow}
    assert not bad, "%s (%s):\n%s\n%s" % (
        name,
        allow_name,
        scan.__doc__.strip(),
        "\n".join("ui/%s:%s" % (f, ",".join(map(str, ls[:8]))) for f, ls in sorted(bad.items())),
    )


@pytest.mark.parametrize("name", sorted(CONTRACTS))
def test_the_allow_lists_only_shrink(name):
    scan, allow_name = CONTRACTS[name]
    found = set(offenders(scan))
    stale = sorted(globals()[allow_name] - found)
    assert not stale, "these keep to %s now: take them off %s: %s" % (name, allow_name, stale)


# --------------------------------------------------------------------------- the scanners work
def test_the_scanners_find_what_they_look_for():
    assert raw_message_boxes("x.py", "QtWidgets.QMessageBox.question(None, 't', 'q')\n")
    assert raw_message_boxes("x.py", "box = QtWidgets.QMessageBox()\n")
    assert not raw_message_boxes("x.py", "b = QtWidgets.QMessageBox.Ok\n")
    assert button_boxes("x.py", "B = QtWidgets.QDialogButtonBox\nbox = B(B.Ok)\n")
    assert not button_boxes("x.py", "x = QtWidgets.QDialogButtonBox.Ok\n")
    assert colour_literals("x.py", "s = 'color: #ff0000;'\n")
    assert colour_literals("x.py", "c = QtGui.QColor(1, 2, 3)\n")
    assert not colour_literals("x.py", "c = theme.color('text')\n")
    assert hand_made_headings("x.py", "f.setBold(True)\n")
    assert hand_made_headings("x.py", "lab.setText('<b>Title</b>')\n")
    assert plain_search_boxes("x.py", "e.setPlaceholderText('Search tags')\n")
    assert plain_search_boxes("x.py", 'e.setPlaceholderText("Filter")\n')
    assert status_messages("x.py", "self.statusBar().showMessage('Saved', 3000)\n")
    assert not status_messages("x.py", "# self.statusBar().showMessage('Saved')\n")
    assert hard_radii("x.py", "s = 'border-radius: 4px;'\n")
    assert hard_radii("x.py", "s = 'border-top-left-radius: 4px;'\n")
    assert plain_spin_boxes("x.py", "s = QtWidgets.QSpinBox()\n")
    assert plain_spin_boxes("x.py", "class S(QtWidgets.QDoubleSpinBox):\n    pass\n")
    assert fixed_row_heights("x.py", "v.verticalHeader().setDefaultSectionSize(20)\n")
    assert not fixed_row_heights("x.py", "v.verticalHeader().setDefaultSectionSize(theme.row_height())\n")
