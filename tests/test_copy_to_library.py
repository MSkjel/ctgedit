"""Copy to Library from the page: a genie or a symbol, and the new genie in place of what was
drawn."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from qtkit import app as _app  # noqa: E402

ACCEPTED = QtWidgets.QDialog.Accepted


@pytest.fixture
def win(fx_page):
    """FxShapes with a group of a rectangle and a circle; the group is selected."""
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_page("FxShapes"))
    doc = w.doc
    a = doc.create_object("rectangle", (100, 50, 220, 130))
    b = doc.create_object("ellipse", (240, 50, 320, 130))
    w._sel = [doc.group_objects([a, b])]
    doc.create_object("rectangle", (110, 60, 130, 80))  # (one above it)
    w._refresh()
    yield w
    for e in w._docs:
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()
    w.deleteLater()
    _app().processEvents()


def _member(w):
    return w._sel[0] + 1


def _copy(w, monkeypatch, library, element, form=None):
    """Copy to Library answered with a new library and a name; ``form``: the inputs typed, or
    None to cancel the form."""
    from ctgedit.ui.dialog import genie_dialogs, library_dialogs

    seen = {}

    def pick(dlg):
        seen["kind"] = dlg.kind.current()
        dlg.library.set_text(library)
        dlg._ed_elem.setText(element)
        dlg.accept()
        return ACCEPTED

    def inputs(dlg):
        seen["inputs"] = dict(dlg.values())
        if form is None:
            return QtWidgets.QDialog.Rejected
        monkeypatch.setattr(dlg, "values", lambda: form)
        return ACCEPTED

    monkeypatch.setattr(library_dialogs.CopyToLibraryDialog, "exec", pick)
    monkeypatch.setattr(genie_dialogs.GenieSubstitutionDialog, "exec", inputs)
    w._copy_to_library()
    return seen


def test_the_kind_chosen_is_the_kind_of_a_new_library(fx_install):
    from ctgedit.ui.dialog.library_dialogs import CopyToLibraryDialog

    _app()
    proj = fx_install.project("FxMain")
    dlg = CopyToLibraryDialog(proj, None, exts=("ctm", "ctl"))
    dlg.library.set_text("pumps")
    assert dlg.kind.current() == "ctm" and dlg._library_path() == os.path.join(proj, "pumps.ctm")
    dlg.kind.set_current("ctl")
    assert dlg._library_path() == os.path.join(proj, "pumps.ctl")
    listed = [dlg.library.combo.itemText(k).lower() for k in range(dlg.library.combo.count())]
    assert listed and all(n.endswith(".ctl") for n in listed)
    dlg.library.set_text("pumps.ctm")  # (typed with its extension: the kind follows)
    assert dlg.kind.current() == "ctm" and dlg._library_path() == os.path.join(proj, "pumps.ctm")
    dlg.kind.set_current("ctl")
    assert dlg.library.text() == "pumps"
    dlg.deleteLater()
    assert CopyToLibraryDialog(proj, None, exts=("ctm",)).kind is None  # (Save As: one kind)


def test_a_drawing_is_a_symbol_and_stays_as_drawn(win, monkeypatch):
    doc, group = win.doc, win._sel[0]
    steps, n = len(doc._undo), len(doc.page.objects)
    assert _copy(win, monkeypatch, "fxnew", "unit") == {"kind": "ctl"}
    assert os.path.isfile(os.path.join(os.path.dirname(doc.path), "fxnew.ctl"))
    assert (len(doc._undo), len(doc.page.objects), win._sel) == (steps, n, [group])


@pytest.mark.parametrize("key, text", [("VISIBLE", "FxTag_1"), ("DESC", "Pump %Name%")])
def test_a_tag_or_an_input_makes_it_a_genie(win, key, text):
    from ctgedit.features.page_checks import makes_genie

    assert not makes_genie(win.doc, win._sel)
    assert win.doc.ensure_property(_member(win), key, text)
    assert makes_genie(win.doc, win._sel)


def test_the_new_genie_takes_the_place_of_the_group_in_one_step(win, monkeypatch):
    doc, group = win.doc, win._sel[0]
    doc.ensure_property(_member(win), "VISIBLE", "%Name%_Run")
    g = doc.page.objects[group].geometry
    before, records, steps = (g.x, g.y, g.extent_x, g.extent_y), list(doc.parsed.page.objects), len(doc._undo)
    above = records[-1]
    seen = _copy(win, monkeypatch, "fxnew", "unit", {"Name": "P7"})
    assert seen == {"kind": "ctm", "inputs": {"Name": ""}}
    (i,) = win._sel
    g = doc.page.objects[i].geometry
    assert doc.genie_link(i)[:2] == ("fxnew", "unit") and doc.genie_bindings(i) == {"Name": "P7"}
    assert (i, (g.x, g.y, g.extent_x, g.extent_y)) == (group, before)
    assert doc.parsed.page.objects[-1] is above and len(doc._undo) == steps + 1
    doc.undo()
    assert doc.parsed.page.objects == records


def test_cancel_in_the_genies_inputs_keeps_the_group(win, monkeypatch):
    doc = win.doc
    doc.ensure_property(_member(win), "VISIBLE", "%Name%_Run")
    records = list(doc.parsed.page.objects)
    _copy(win, monkeypatch, "fxnew", "unit", None)
    assert doc.parsed.page.objects == records
    assert os.path.isfile(os.path.join(os.path.dirname(doc.path), "fxnew.ctm"))


def test_a_groups_own_menu_has_copy_to_library(win):
    from ctgedit.ui.window import context_menu as CM

    menu = CM.build_canvas_menu(win, QtCore.QPoint(-50, -50), win._sel)
    assert win.act_copy_to_lib in menu.actions()
    win._sel = [_member(win)]
    one = [len(win.doc.page.objects) - 1]
    menu = CM.build_canvas_menu(win, QtCore.QPoint(-50, -50), one)
    assert win.act_copy_to_lib not in menu.actions()
