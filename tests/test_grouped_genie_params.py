"""Genie Parameters for a genie inside a plain group: the genie's, not the group's sheet."""

import os
import shutil

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from qtkit import app as _app  # noqa: E402


@pytest.fixture
def win(fx_page, tmp_path):
    _app()
    from ctgedit.ui.main_window import MainWindow

    dst = tmp_path / "FxGenies.ctg"
    shutil.copy2(fx_page("FxGenies"), dst)
    w = MainWindow()
    w.open_document(str(dst))
    yield w
    for e in list(w._docs):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.close()


def _grouped(w):
    """A top-level genie grouped with the next top-level object: (group, genie)."""
    page = w.doc.page
    tops = [i for i, o in enumerate(page.objects) if o.parent is None]
    genie = next(i for i in tops if page.objects[i].is_genie)
    other = next(i for i in tops if i != genie)
    g = w.doc.group_objects([genie, other])
    assert g is not None
    page = w.doc.page
    inner = next(
        i for i in page.subtree(g) if i != g and page.objects[i].is_genie and page.objects[i].parent == g
    )
    return g, inner


def test_genie_parameters_opens_the_grouped_genie(win, monkeypatch):
    w = win
    group, genie = _grouped(w)
    page = w.doc.page
    assert page.outermost_genie(genie) == genie and page.outermost_genie(group) is None
    member = next(i for i in page.subtree(genie) if i != genie)
    assert page.outermost_genie(member) == genie
    opened, sheets = [], []
    monkeypatch.setattr(type(w), "_edit_genie", lambda self, i, obj: opened.append(i))
    monkeypatch.setattr(type(w), "object_properties", lambda self, i, *a, **k: sheets.append(i))
    # the command with the genie (or one of its members) selected
    for sel in (genie, member):
        w._sel = [sel]
        w._genie_params_selected()
    # the Objects panel's row and Ctrl+double-click on the canvas
    w._on_row_activated(genie)
    w._on_row_activated(member)
    w._on_member_activated(genie)
    assert opened == [genie] * 5 and not sheets
    # the group itself: its sheet, as before
    w._on_row_activated(group)
    assert sheets == [group]
