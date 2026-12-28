"""What Replace All leaves in the window: the fields it changed, with their old and new text,
until the next search."""

import os

import pytest
from qtkit import app as _app


@pytest.fixture
def plant(fx_install, monkeypatch):
    """(the dialog on an open page, that page, [a closed page], the searches started): both
    pages have a comment 'OldName', the closed one a locked object with it too."""
    _app()
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.dialog import find_dialog as FD
    from ctgedit.workers import find_worker as FW

    def with_comment(doc, at):
        i = doc.create_object("rectangle", (at, 20, at + 40, 50), None)
        assert doc.ensure_property(i, "COMMENT", "OldName") is not False
        return i

    path = fx_install.page("FxShapes")
    closed = EditableDocument.open(path)
    with_comment(closed, 20)
    assert closed.set_locked([with_comment(closed, 80)], True)
    closed.save()
    doc = EditableDocument.open(fx_install.page("FxParts"))
    with_comment(doc, 20)
    docs = [doc]

    def opened(p):
        docs.append(EditableDocument.open(p))
        return docs[-1]

    dlg = FD.FindReplaceDialog(
        doc, replace_mode=True, documents=lambda: docs, current=lambda: doc, open_page=opened
    )
    dlg._rb_project.setChecked(True)
    dlg._ed_find.setText("OldName")
    dlg._ed_repl.setText("NewName")
    monkeypatch.setattr("ctgedit.ui.messages.confirm", lambda *a, **k: True)
    searches = []
    monkeypatch.setattr(dlg, "_start_closed", lambda: searches.append(1) or False)

    def run(job, finished, **_k):
        finished(dict(FW.replace(dict(job._request, pages=[path])), **stop))
        return True

    stop: dict = {}
    monkeypatch.setattr(dlg._helper, "run", run)
    yield dlg, doc, path, searches, stop
    dlg.done(0)


def _rows(dlg):
    from ctgedit.ui.dialog import find_dialog as FD

    lst = dlg._list
    return [
        tuple(lst.topLevelItem(n).text(c) for c in (0, FD.TEXT, FD.BECOMES))
        for n in range(lst.topLevelItemCount())
    ]


def test_the_fields_changed_stay_listed_and_nothing_searches(plant):
    from ctgedit.ui.dialog import find_dialog as FD
    from ctgedit.ui.style import theme

    dlg, doc, _path, searches, _stop = plant
    dlg.replace_all()
    changed = ("OldName", "NewName")
    assert _rows(dlg) == [("FxParts •", *changed), ("FxShapes", *changed), ("FxShapes", "OldName", "")]
    assert not searches
    said = dlg._status.text()
    assert "2 fields changed on 2 pages" in said and "not saved yet" in said and "Saved 1 closed page" in said
    head = dlg._list.headerItem()
    assert (head.text(FD.TEXT), head.text(FD.BECOMES)) == ("Old text", "New text")
    # the one it left is grey and says why
    left = dlg._list.topLevelItem(2)
    assert "locked" in left.toolTip(FD.TEXT)
    assert left.foreground(FD.TEXT).color() == theme.dim_colour() != theme.color("text")
    # what is typed next does not touch it
    dlg._ed_repl.setText("Other")
    dlg._ed_find.setText("Something")
    assert _rows(dlg)[0] == ("FxParts •", *changed) and dlg._status.text() == said
    dlg.set_replace_mode(False)
    assert not dlg._list.isColumnHidden(FD.BECOMES)
    # the next search takes its place
    dlg.find_all()
    assert searches == [1] and head.text(FD.TEXT) == "Text" and dlg._list.isColumnHidden(FD.BECOMES)


def test_a_saved_page_loses_its_mark(plant):
    dlg, doc, _path, _searches, _stop = plant
    dlg.replace_all()
    doc.save()
    dlg.pages_saved()
    assert _rows(dlg)[0][0] == "FxParts"


def test_stop_leaves_the_pages_done_in_the_list(plant):
    dlg, _doc, _path, searches, stop = plant
    stop["stopped"] = True
    dlg.replace_all()
    assert [r[0] for r in _rows(dlg)] == ["FxShapes", "FxShapes"]
    assert "Stopped before" in dlg._status.text() and not searches


def test_go_to_shows_a_changed_field_of_a_closed_page(plant):
    dlg, _doc, path, _searches, _stop = plant
    dlg.replace_all()
    shown = []
    dlg.found.connect(lambda d, i: shown.append((d.path, d.object_properties(i).get("COMMENT"))))
    row = next(n for n, r in enumerate(_rows(dlg)) if r == ("FxShapes", "OldName", "NewName"))
    dlg._list.setCurrentItem(dlg._list.topLevelItem(row))
    assert dlg.go_to()
    assert [(os.path.normcase(p), c) for p, c in shown] == [(os.path.normcase(path), "NewName")]
    assert len(_rows(dlg)) == 3 and dlg.current_hit().doc is not None


def test_undo_takes_the_rows_of_the_pages_put_back(plant):
    dlg, doc, _path, searches, _stop = plant
    dlg.replace_all()
    doc.create_object("rectangle", (200, 20, 240, 50), None)  # (a later edit: its page is kept)
    dlg.undo_replace_all()
    assert [r[0] for r in _rows(dlg)] == ["FxParts •"]
    assert "undone in 1 page" in dlg._status.text() and not searches


def test_a_page_that_was_not_saved_is_not_listed_as_changed(plant, monkeypatch):
    from ctgedit.editing import EditableDocument

    dlg, _doc, _path, _searches, _stop = plant

    def refused(self, *a, **k):
        raise OSError("in use")

    monkeypatch.setattr(EditableDocument, "save", refused)
    dlg.replace_all()
    assert _rows(dlg) == [("FxParts •", "OldName", "NewName"), ("FxShapes", "OldName", "")]
    assert "Could not change: FxShapes: in use" in dlg._status.text()


def test_a_value_that_does_not_fit_is_listed_with_its_reason(fx_install):
    from ctgedit.editing import EditableDocument
    from ctgedit.features import find_replace as FR

    doc = EditableDocument.open(fx_install.page("FxParts"))
    i = doc.create_object("rectangle", (20, 20, 60, 50), None)
    doc.ensure_property(i, "COMMENT", "OldName")
    rep = FR.replace_all([doc], FR.FindOptions("OldName"), "N" * 60)
    assert rep.replaced == 0 and [(r.value, "holds 48" in r.reason) for r in rep.rows] == [("OldName", True)]
