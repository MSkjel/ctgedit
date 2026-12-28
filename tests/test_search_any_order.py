"""A search box finds the rows that hold every word typed, in any order; the best match comes
first in a list of tags."""

import os
from array import array

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtTest  # noqa: E402
from qtkit import app as _app  # noqa: E402
from test_tag_scope import make_install, tag  # noqa: E402

from ctgedit.infra.textmatch import FieldQuery, TextMatch  # noqa: E402
from ctgedit.io import project as PR  # noqa: E402


# ------------------------------------------------------------------ the rule
def test_every_word_is_found_in_any_order_and_any_text():
    m = TextMatch("run  PUMP")
    assert m("pump_1_run") and m("Pump_1", "a run signal") and not m("pump_1_stop")
    assert TextMatch('"main pump"')("the Main Pump") and not TextMatch('"main pump"')("pump, main")
    assert not TextMatch("run pump", regex=True)("pump_run")
    assert FieldQuery("kind:genie run pump")({"kind": "genie"}, "pump", "run")


def test_the_marks_of_the_words_are_in_order_and_apart():
    assert TextMatch("run pump").spans("Pump run, pump") == [(0, 4), (5, 8), (10, 14)]
    assert TextMatch("pum ump").spans("pump") == [(0, 4)]
    assert TextMatch("aa").spans("aaaa") == [(0, 2), (2, 4)]


def test_one_expression_finds_what_the_words_find():
    import re

    for text, name in (("run pump", "pump_run"), ("a.b", "xa.by"), ("(1) *", "* (1)")):
        assert re.search(TextMatch(text).expression, name) and not re.search(TextMatch(text).expression, "x")


# ------------------------------------------------------------------ tags
TAGS = [
    tag("AA_ALARM", comment="level of TNK20_PV"),
    tag("TNK20_PV_HIGH", equip="Site.TNK20", item="High"),
    tag("NORTH_TNK20_PV", equip="Site.TNK20", item="PV"),
    tag("TNK20_SP", equip="Site.TNK20", item="SP"),
    tag("TNK30_PV", equip="Site.TNK30", item="PV"),
]


@pytest.fixture
def scope(tmp_path, monkeypatch):
    monkeypatch.delenv("CTG_LIB_PATH", raising=False)
    PR.clear_scope_caches()
    yield os.path.join(make_install(tmp_path, {"Site": {"tags": TAGS}}), "Site")
    PR.clear_scope_caches()


def test_a_tag_search_reads_each_word_in_every_column(scope, monkeypatch):
    idx = PR.tag_index(scope)
    found = lambda t: {idx.name_of(c) for c in idx.filter(idx.order(("variable",)), t)}  # noqa: E731
    want = {"AA_ALARM", "TNK20_PV_HIGH", "NORTH_TNK20_PV"}
    assert found("tnk20 pv") == found("pv tnk20") == want
    assert found("level tnk20") == {"AA_ALARM"}  # (a word of the comment)
    assert found("site.tnk20 sp") == {"TNK20_SP"}  # (one of the equipment)
    assert found("tnk20 nothing") == set()
    # the project's name (Site) finds nothing by itself: the Project box is for that
    assert "AA_ALARM" not in found("site")
    few = array("q", idx.order(("variable",))[:3])
    monkeypatch.setattr(PR, "_PER_CODE_MIN", 0)
    whole = idx.filter(few, "site")
    monkeypatch.setattr(PR, "_PER_CODE_MIN", 10**9)
    assert idx.filter(few, "site") == whole and len(whole) == 2


@pytest.mark.parametrize("text", ["tnk20_pv", "tnk20 pv", "pv tnk20"])
def test_enter_in_insert_tag_takes_the_name_that_ends_with_the_text(scope, text):
    from ctgedit.ui.objprops.expression import ExpressionContext, TagPickerDialog

    _app()
    dlg = TagPickerDialog(None, ExpressionContext(scope))
    dlg.search.setText(text)
    dlg.search.flush()
    names = [dlg.model.name(k) for k in range(dlg.model.rowCount())]
    assert names[0] == "NORTH_TNK20_PV"
    # (the ones that hold it, then the one that has it in its comment)
    assert names.index("TNK20_PV_HIGH") < names.index("AA_ALARM")
    QtTest.QTest.keyClick(dlg.search, QtCore.Qt.Key_Return)
    assert dlg._result == "NORTH_TNK20_PV"
    dlg.deleteLater()


def test_a_name_typed_in_full_is_first_and_a_column_sort_stays(scope):
    from ctgedit.ui.panels.tags_dock import DOCK_COLUMNS, TagTableModel

    _app()
    idx = PR.tag_index(scope)
    m = TagTableModel(DOCK_COLUMNS)
    m.set_source(idx, idx.order(("variable",)))
    names = lambda: [m.name(k) for k in range(m.rowCount())]  # noqa: E731
    m.set_filter("tnk20_pv_high")
    assert names() == ["TNK20_PV_HIGH"]
    m.set_filter("pv")
    assert names()[0] == "NORTH_TNK20_PV" and names()[-1] == "AA_ALARM"
    m.sort(0, QtCore.Qt.DescendingOrder)
    assert names() == sorted(names(), reverse=True)


def test_quick_open_finds_a_tag_by_its_words(scope):
    from ctgedit.ui.dialog.quick_open import tag_hits
    from ctgedit.ui.search_rows import match

    assert [h.name for h in tag_hits(scope, "pv north")] == ["NORTH_TNK20_PV"]
    assert match("run pump", "Pump Run") == (90, [0, 1, 2, 3, 5, 6, 7])
    assert match("pump run", "Pump Run")[0] < 90


# ------------------------------------------------------------------ the boxes with a filter of their own
def test_menu_items_and_open_pages_are_found_by_their_words():
    from types import SimpleNamespace as NS

    from ctgedit.ui.panels.doc_tabs import OpenPagesMenu
    from ctgedit.ui.panels.sa_pickers import MenuItemPickerDialog

    _app()
    mk = lambda *levels: NS(  # noqa: E731
        page="Main", levels=levels, target_page="", command="", project="FxP", comment=""
    )
    dlg = MenuItemPickerDialog("", menu="Main", items=[mk("North", "Pump Hall"), mk("South", "Pump Hall")])
    dlg.search.setText("pump north")
    dlg.search.flush()
    assert dlg.proxy.rowCount() == 1 and dlg.proxy.index(0, 0).data() == "North"
    dlg.deleteLater()

    menu = OpenPagesMenu(
        lambda: [("North_Pumps", "FxP", "page", False, False), ("Tanks", "FxP", "page", False, True)],
        lambda k: None,
    )
    menu.fill()
    menu.search.setText("pump north")
    assert [a.text().split("\t")[0] for a in menu.visible_rows()] == ["North_Pumps"]
    menu.deleteLater()


def test_the_settings_search_marks_each_word():
    from ctgedit.ui.prefs.settings_pages import highlight_html

    _app()
    out = highlight_html("Grid & snap size", TextMatch("snap grid"))
    assert out.count("<span") == 2 and ">Grid</span> &amp; <span" in out
