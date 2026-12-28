"""Find in a project lists the uses beside its pages: the rows of its tables (alarms, trends,
menus ...) and the lines of its Cicode files. Replace All counts them and changes none."""

import os

import pytest
from qtkit import app as _app

TAG = "FX_ONLY_BESIDE"


def _add(folder, table, **row):
    from ctgedit.format.dbf import Dbf
    from ctgedit.format.fileio import find_ci

    with Dbf(find_ci(folder, table)) as t:
        t.append([t.encode(row)])


@pytest.fixture
def folder(fx_project):
    folder = fx_project("FxMain")
    _add(folder, "digalm.dbf", TAG="FX_ALARM", VAR_A=TAG, COMMENT=TAG)
    _add(folder, "trend.dbf", NAME="FX_TREND", EXPR="FxPlant.Pump1.Speed + 1")
    _add(folder, "pagemenu.dbf", PAGE="FxShapes", LEVEL1="Areas", LEVEL2="Pumps", COMMAND="Go(%s)" % TAG)
    with open(os.path.join(folder, "Fx.ci"), "w") as fh:
        fh.write("FUNCTION Fx()\n    %s = 1;\nEND\n" % TAG)
    return folder


def _rows(folder, *args, **kw):
    from ctgedit.features import find_replace as FR
    from ctgedit.workers import find_worker as FW

    rows, unread = [], []
    list(FW.table_rows([folder], FR.FindOptions(*args, **kw), rows, unread))
    assert not unread
    return [(r["name"], r["object"], r["label"], r["value"]) for r in rows]


ALARM = ("Alarm", "FX_ALARM", "Var Tag A", TAG)
MENU = ("Menu", "FxShapes > Areas > Pumps", "Command", "Go(%s)" % TAG)
LINE = ("Fx.ci", "Line 2", "Cicode", "%s = 1;" % TAG)


def test_the_tables_and_cicode_that_hold_the_text(folder):
    assert _rows(folder, TAG.lower()) == [ALARM, MENU, LINE]
    assert _rows(folder, "FX_ONLY", match="word") == []
    assert _rows(folder, "^FX_ONLY", regex=True) == [ALARM, LINE]


def test_a_tag_is_found_by_its_equipment_there_too(folder):
    found = _rows(folder, "FX_SPEED", match="word", also="FxPlant.Pump1.Speed")
    assert ("Trend", "FX_TREND", "Expression", "FxPlant.Pump1.Speed + 1") in found


def test_a_page_that_a_menu_opens_is_found(folder):
    assert ("Menu", "FxShapes > Areas > Pumps", "Page", "FxShapes") in _rows(folder, "FxShapes")


def test_the_options_hold_for_the_tables(folder):
    from ctgedit.features import find_replace as FR

    assert _rows(folder, TAG, scopes=frozenset({FR.SCOPE_TEXT})) == []
    assert _rows(folder, TAG, fields=FR.NameFilter("Var Tag")) == [ALARM]
    assert _rows(folder, TAG, objects=FR.NameFilter("AN12")) == []  # (objects of a page)


def test_a_deleted_row_is_not_listed(folder):
    from ctgedit.format.dbf import Dbf
    from ctgedit.format.fileio import find_ci

    with Dbf(find_ci(folder, "digalm.dbf")) as t:
        t.delete(t.nrec - 1)
    assert _rows(folder, TAG) == [MENU, LINE]


def test_a_long_list_is_cut(folder, monkeypatch):
    from ctgedit.features import table_uses as TU

    monkeypatch.setattr(TU, "MAX_ROWS", 2)
    assert _rows(folder, TAG) == [ALARM, MENU]


def test_a_table_that_cannot_be_read_is_named(folder):
    from ctgedit.features import find_replace as FR
    from ctgedit.format.fileio import find_ci
    from ctgedit.workers import find_worker as FW

    with open(find_ci(folder, "digalm.dbf"), "wb") as fh:
        fh.write(b"\x03\x00")
    rows, unread = [], []
    list(FW.table_rows([folder], FR.FindOptions(TAG), rows, unread))
    assert len(rows) == 2 and [u.lower() for u in unread] == ["fxmain\\digalm.dbf: not a dbf"]


# --------------------------------------------------------------------------- the window
@pytest.fixture
def dlg(folder, fx_install, monkeypatch):
    _app()
    from ctgedit.editing import EditableDocument
    from ctgedit.features import find_replace as FR
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog
    from ctgedit.workers import find_worker as FW

    # (every page in the index: no helper process)
    with monkeypatch.context() as m:
        m.setattr(FR.PagePrefilter, "may_match", lambda self, path, data: True)
        FW.find(
            {"format": FW.FORMAT, "projects": [folder], "options": FW.options_to_json(FR.FindOptions("x"))}
        )
    doc = EditableDocument.open(fx_install.page("FxParts"))
    dlg = FindReplaceDialog(doc, replace_mode=True, documents=lambda: [doc], current=lambda: doc)
    dlg._rb_project.setChecked(True)
    dlg._ed_find.setText(TAG)
    yield dlg
    dlg.done(0)


def _search(dlg):
    from PySide6.QtTest import QTest

    dlg.find_all()
    for _ in range(2000):
        if not dlg.searching():
            return
        QTest.qWait(1)
    raise AssertionError("the search did not end")


def _shown(dlg):
    return [
        tuple(dlg._list.topLevelItem(n).text(c) for c in (0, 2, 3))
        for n in range(dlg._list.topLevelItemCount())
    ]


def test_the_list_has_them_after_the_pages(dlg):
    from ctgedit.ui.dialog.find_dialog import TableHit

    i = dlg._doc.create_object("rectangle", (20, 20, 60, 50), None)
    dlg._doc.ensure_property(i, "VISIBLE", TAG)
    _search(dlg)
    assert _shown(dlg)[1:] == [r[:3] for r in (ALARM, MENU, LINE)]
    assert dlg._status.text() == (
        "1 match on FxParts (project FxMain). Also 2 uses in the project's tables and 1 use in the project's Cicode files."
    )
    # Find Next goes to the one on the page, and to it again
    for _ in range(2):
        dlg.find_next()
        assert dlg.current_hit().doc is dlg._doc
    dlg._list.setCurrentItem(dlg._list.topLevelItem(1))
    assert isinstance(dlg.current_hit(), TableHit) and not dlg._b_goto.isEnabled()
    assert not dlg.go_to() and "Plant SCADA Studio" in dlg._status.text()


def test_a_text_that_is_only_beside_the_pages_is_not_called_not_found(dlg):
    _search(dlg)
    assert len(_shown(dlg)) == 3
    assert dlg._status.text().startswith("'%s' was not found on the pages. Also 2 uses" % TAG)


def test_replace_all_counts_them_and_changes_none(dlg, folder, monkeypatch):
    from ctgedit.workers import find_worker as FW

    monkeypatch.setattr("ctgedit.ui.messages.confirm", lambda *a, **k: True)
    monkeypatch.setattr(
        dlg._helper,
        "run",
        lambda job, finished, **_k: finished(FW.replace(dict(job._request, pages=[]))) or True,
    )
    dlg._ed_repl.setText("FX_NEW")
    dlg.replace_all()
    assert "Not changed: 2 uses in the project's tables and 1 use in" in dlg._status.text()
    assert _shown(dlg) == [r[:3] for r in (ALARM, MENU, LINE)]
    assert _rows(folder, TAG) == [ALARM, MENU, LINE]
