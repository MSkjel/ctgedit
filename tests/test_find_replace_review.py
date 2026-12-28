"""Find and Replace: the fixes of the December 13 UI review (the item numbers are its own)."""

import os
import shutil

import pytest
from qtkit import app as _app

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")


def _doc(fx_install, name):
    from ctgedit.editing import EditableDocument

    doc = EditableDocument.open(fx_install.page(name))
    doc.derive_check = True
    return doc


def _with_comment(doc, text):
    i = doc.create_object("rectangle", (20, 20, 60, 50), None)
    assert doc.ensure_property(i, "COMMENT", text) is not False
    return i


def _comment(doc, i):
    from ctgedit.features import find_replace as FR

    return dict(FR.own_values(doc, i)).get("COMMENT")


# --------------------------------------------------------------------------- matching
def test_16_whole_word_regex_finds_a_match_after_a_rejected_start():
    from ctgedit.features import find_replace as FR

    assert FR.match_spans("xa a a", "a a", FR.MATCH_WORD) == [(3, 6)]
    assert FR.match_spans("xa a a", "a a", FR.MATCH_WORD, regex=True) == [(3, 6)]
    # accepted matches do not overlap; an empty match is never one
    assert FR.match_spans("aaaa", "aa", FR.MATCH_PART, regex=True) == [(0, 2), (2, 4)]
    assert FR.match_spans("ab", "x*", FR.MATCH_PART, regex=True) == []


def test_30_a_bad_expression_is_said_and_stops_the_search(fx_install):
    _app()
    from ctgedit.features import find_replace as FR
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog

    assert FR.regex_problem("[") and not FR.regex_problem("a+")
    dlg = FindReplaceDialog(_doc(fx_install, "FxParts"), replace_mode=True)
    dlg._find_regex.action.setChecked(True)
    dlg._ed_find.setText("[")
    assert "not a valid regular expression" in dlg._filter_problem()
    assert not dlg._b_all.isEnabled() and not dlg._b_repall.isEnabled()
    assert "not a valid regular expression" in dlg._status.text()
    dlg.close()


# --------------------------------------------------------------------------- replacing
def test_18_an_unchanged_field_is_no_step_and_undo_takes_only_the_replace(fx_install):
    from ctgedit.features import find_replace as FR

    doc = _doc(fx_install, "FxParts")
    a = _with_comment(doc, "XDemo")
    b = _with_comment(doc, "XDEMO")
    before = list(doc._undo)
    rep = FR.replace_all([doc], FR.FindOptions("XDemo"), "XDemo")
    # only the second needs the change
    assert rep.replaced == 1 and len(rep.steps) == 1 and rep.steps[0][0] is doc
    assert rep.steps[0][1] is doc._undo[-1] and doc._undo[:-1] == before
    doc.undo()
    assert _comment(doc, a) == "XDemo" and _comment(doc, b) == "XDEMO"
    # the same text everywhere: no step at all
    assert doc.ensure_property(b, "COMMENT", "XDemo")
    before = list(doc._undo)
    rep = FR.replace_all([doc], FR.FindOptions("XDemo", match=FR.MATCH_WHOLE), "XDemo")
    assert rep.replaced == 0 and not rep.steps and not rep.docs and doc._undo == before


def test_12_a_user_marker_is_kept_on_a_field_it_is_text_of(fx_install):
    from ctgedit.features import find_replace as FR

    doc = _doc(fx_install, "FxParts")
    i = doc.create_object("rectangle", (20, 20, 60, 50), None)
    assert doc.ensure_property(i, "MSG_LOG", "Running<User>")
    po = doc.parsed.page.objects[i]

    def hits(text):
        return [h for h in doc.find_text(text) if h.po is po and h.key.upper() == "MSG_LOG"]

    assert hits("<User>") and hits("Running")[0].value == "Running<User>"
    rep = doc.replace_text("Running", "Ready", hits=hits("Running"))
    assert rep.replaced == 1
    assert dict(FR.own_values(doc, i))["MSG_LOG"] == "Ready<User>"
    # an Access > General field's marker is still no text of it
    assert doc.ensure_property(i, "COMMENT", "Tip")
    assert all(not h.value.endswith("<User>") for h in doc.find_text("Tip") if h.po is po)


@pytest.mark.parametrize(
    "key,limit", [("COMMENT", 48), ("DESC", 128), ("AREA", 16), ("PRIV", 16), ("DEVICE", 16)]
)
def test_15_replace_keeps_the_properties_limits(fx_install, key, limit):
    from ctgedit.features import find_replace as FR

    doc = _doc(fx_install, "FxParts")
    i = doc.create_object("rectangle", (20, 20, 60, 50), None)
    assert doc.ensure_property(i, key, "q") is not False
    rep = doc.replace_text(
        "q", "x" * (limit + 1), hits=[h for h in doc.find_text("q") if h.key.upper() == key]
    )
    assert rep.replaced == 0 and rep.problems
    assert dict(FR.own_values(doc, i))[key] == "q"
    rep = doc.replace_text("q", "x" * limit, hits=[h for h in doc.find_text("q") if h.key.upper() == key])
    assert rep.replaced == 1 and dict(FR.own_values(doc, i))[key] == "x" * limit


def test_15_the_limits_are_the_properties_own():
    from ctgedit.features import find_replace as FR
    from ctgedit.ui.objprops import fields as F

    assert FR.FIELD_LIMITS == {
        "__AN_NAME__": F.L_NAME,
        "DESC": F.L_DESC,
        "COMMENT": F.L_TOOLTIP,
        "AREA": F.L_SHORT,
        "PRIV": F.L_SHORT,
        "DEVICE": F.L_SHORT,
        "MSG_LOG": F.L_LOG,
    }


def test_14_hits_found_before_a_lock_are_not_written(fx_install):
    from ctgedit.features import find_replace as FR

    doc = _doc(fx_install, "FxParts")
    i = _with_comment(doc, "SpecialReplace")
    hits = [h for h in doc.find_text("SpecialReplace") if h.index == i]
    assert hits and not any(h.reason for h in hits)
    assert doc.set_locked([i], True) == 1
    rep = doc.replace_text("SpecialReplace", "Bypass", hits=hits)
    assert rep.replaced == 0 and rep.read_only == len(hits)
    assert _comment(doc, i) == "SpecialReplace"
    assert all(h.reason == FR.LOCK_REASON for h in doc.find_text("SpecialReplace") if h.index == i)


def test_6_a_pure_insertion_keeps_its_place_in_view():
    from ctgedit.features import find_replace as FR
    from ctgedit.ui.dialog import find_marks as FM

    text = "X" * 180 + " here Valve tail"
    for find, repl in (("Valve", "Valve_1"), ("Valve_1", "Valve")):
        src = text if find == "Valve" else text.replace("Valve", "Valve_1")
        out, gone, put = FR.replaced_parts(src, FR.FindOptions(find), repl, points=True)
        before, _s = FM.shown(src, gone)
        after, _s = FM.shown(out, put)
        assert "Valve" in before and "Valve" in after
    # without points the spans are the changed characters only
    assert FR.replaced_parts("A + PUMP", FR.FindOptions(" + PUMP"), "") == ("A", [(1, 8)], [])


# --------------------------------------------------------------------------- backups
def _two_projects(tmp_path, fx_install):
    pages = []
    for side in ("North", "South"):
        proj = tmp_path / side / "Plant"
        proj.mkdir(parents=True)
        src = fx_install.page("FxShapes")
        for ext in (".ctg",):
            shutil.copy2(src, proj / ("FxShapes" + ext))
        pages.append(str(proj / "FxShapes.ctg"))
    return pages


def test_19_two_projects_of_one_name_each_have_their_backup(tmp_path, fx_install):
    from ctgedit.infra import backups
    from ctgedit.io import updatepages as UP

    root = str(tmp_path / "bk")
    north, south = _two_projects(tmp_path, fx_install)
    UP._backup_page(north, root, "replace")
    UP._backup_page(south, root, "replace")
    UP._backup_page(south, root, "replace")  # (already backed up: once)
    entries = backups.read_manifest(root)["entries"]
    assert len(entries) == 2
    assert {e["folder"] for e in entries} == {"Plant", "Plant-2"}
    assert {os.path.normcase(e["project"]) for e in entries} == {
        os.path.normcase(os.path.dirname(north)),
        os.path.normcase(os.path.dirname(south)),
    }


def test_20_21_undo_restores_only_pages_as_the_run_saved_them(tmp_path, fx_install):
    from ctgedit.format.fileio import content_tag
    from ctgedit.io import updatepages as UP

    root = str(tmp_path / "bk")
    north, south = _two_projects(tmp_path, fx_install)
    original = open(north, "rb").read()
    for p in (north, south):
        UP._backup_page(p, root, "replace")
    # the run's saves
    for p in (north, south):
        with open(p, "ab") as fh:
            fh.write(b"\0")
    saved = [
        {"project": os.path.dirname(p), "page": "FxShapes", "tag": content_tag(p)} for p in (north, south)
    ]
    # south is saved again later: it is left
    with open(south, "ab") as fh:
        fh.write(b"\0")
    later = open(south, "rb").read()
    rr = UP.restore_backup(root, libraries=False, saved=saved)
    assert rr.restored == ["FxShapes"] and rr.changed == ["FxShapes"] and not rr.failed
    assert open(north, "rb").read() == original
    assert open(south, "rb").read() == later


def test_21_a_page_of_the_same_name_open_in_another_project_does_not_block(tmp_path, fx_install, monkeypatch):
    _app()
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog
    from ctgedit.io import updatepages as UP

    north, south = _two_projects(tmp_path, fx_install)
    dlg = FindReplaceDialog(_doc(fx_install, "FxParts"))
    asked = {}

    def restore(folder, pages=None, builder_open=(), libraries=True, saved=None):
        asked["saved"] = list(saved)
        return UP.RestoreReport(restored=[s["page"] for s in saved])

    monkeypatch.setattr(UP, "restore_backup", restore)
    monkeypatch.setattr(dlg, "_open_paths", lambda: [south])
    dlg._remember_replace(
        [],
        str(tmp_path / "bk"),
        [
            {"project": os.path.dirname(north), "page": "FxShapes", "tag": "t"},
            {"project": os.path.dirname(south), "page": "FxShapes", "tag": "t"},
        ],
    )
    dlg.undo_replace_all()
    assert [s["project"] for s in asked["saved"]] == [os.path.dirname(north)]
    assert "undone in 1 page" in dlg._status.text() and "FxShapes" in dlg._status.text()
    dlg.close()


# --------------------------------------------------------------------------- Replace All's run
class _Job:
    stopping = False

    def stop(self):
        self.stopping = True

    def finish_now(self, seconds=60):
        pass


def _replace_dialog(fx_install, monkeypatch, docs):
    _app()
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog

    dlg = FindReplaceDialog(docs[0], documents=lambda: list(docs), replace_mode=True)
    monkeypatch.setattr(dlg, "_open_paths", lambda: [d.path for d in docs])
    return dlg


def _plan(dlg, docs, find, repl):
    from ctgedit.features import find_replace as FR

    return {"opts": FR.FindOptions(find), "repl": repl, "docs": list(docs), "backup": ""}


def test_22_23_the_open_pages_take_the_confirmed_text_and_pages(fx_install, monkeypatch):
    inside = _doc(fx_install, "FxParts")
    outside = _doc(fx_install, "FxShapes")
    a = _with_comment(inside, "Original")
    b = _with_comment(outside, "Original")
    dlg = _replace_dialog(fx_install, monkeypatch, [inside, outside])
    plan = _plan(dlg, [inside], "Original", "First")
    # typed and scoped otherwise while the closed pages ran
    dlg._ed_repl.setText("Second")
    dlg._rb_all.setChecked(True)
    dlg._replacing = True
    dlg._replaced_closed({"updated": [], "replaced": 0}, plan)
    assert _comment(inside, a) == "First" and _comment(outside, b) == "Original"
    assert dlg._undo_set and [d for d, _c in dlg._undo_set["steps"]] == [inside]
    dlg.close()


def test_24_stop_leaves_the_open_pages(fx_install, monkeypatch):
    doc = _doc(fx_install, "FxParts")
    i = _with_comment(doc, "Original")
    dlg = _replace_dialog(fx_install, monkeypatch, [doc])
    dlg._replacing = True
    dlg._helper.job = _Job()
    dlg._stop_asked()
    dlg._helper.job = None
    dlg._replaced_closed({"updated": [], "replaced": 0}, _plan(dlg, [doc], "Original", "First"))
    assert _comment(doc, i) == "Original"
    assert "open pages were not changed" in dlg._status.text()
    # a worker answer saying it stopped
    dlg._replaced_closed(
        {"updated": [], "replaced": 0, "stopped": True}, _plan(dlg, [doc], "Original", "First")
    )
    assert _comment(doc, i) == "Original"
    dlg.close()


def test_24_the_stop_button_says_what_it_stops(fx_install, monkeypatch):
    doc = _doc(fx_install, "FxParts")
    dlg = _replace_dialog(fx_install, monkeypatch, [doc])
    assert dlg._helper.stop_button.toolTip() == dlg.STOP_SEARCH_TIP
    dlg._replacing = True
    dlg._helper.stop_button.setToolTip("x")
    dlg._replace_ended()
    assert dlg._helper.stop_button.toolTip() == dlg.STOP_SEARCH_TIP
    dlg.close()


def test_25_a_changed_query_keeps_the_running_replace(fx_install, monkeypatch, tmp_path):
    doc = _doc(fx_install, "FxParts")
    dlg = _replace_dialog(fx_install, monkeypatch, [doc])
    job = _Job()
    dlg._helper.job = job
    dlg._replacing = True
    dlg._hits = [object()]
    dlg._ed_find.setText("Something else")
    assert dlg._helper.job is job and not job.stopping
    saved = [{"project": os.path.dirname(doc.path), "page": "FxShapes", "tag": "t"}]
    os.makedirs(str(tmp_path / "bk"))
    plan = {"opts": dlg.options(), "repl": "x", "docs": [], "backup": str(tmp_path / "bk")}
    dlg._helper.job = None
    dlg._replaced_closed({"updated": ["FxShapes"], "saved": saved, "replaced": 1}, plan)
    assert dlg._undo_set and dlg._undo_set["saved"] == saved
    assert dlg._b_undo_all.isVisibleTo(dlg)
    dlg.close()


def test_26_the_report_names_no_page_by_page_undo():
    _app()
    from ctgedit.features import find_replace as FR
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog

    rep = FR.ReplaceReport(replaced=2, docs=[object(), object()])
    text = FindReplaceDialog._report(FindReplaceDialog.__new__(FindReplaceDialog), rep, "Replace All")
    assert "separately" not in text and "on 2 pages" in text


# --------------------------------------------------------------------------- searching again
def test_27_28_find_all_asks_the_closed_pages_again(fx_install, monkeypatch):
    doc = _doc(fx_install, "FxParts")
    dlg = _replace_dialog(fx_install, monkeypatch, [doc])
    starts = []
    monkeypatch.setattr(dlg, "_start_closed", lambda: starts.append(dlg._closed_key) or False)
    dlg._rb_project.setChecked(True)
    dlg._ed_find.setText("FX_T201_SP")
    dlg._closed_key = dlg._closed_search_key()  # (as the last search left it)
    dlg.find_all()
    dlg.find_all()
    assert starts == [None, None]
    dlg.close()


def test_replace_all_asks_nothing_when_no_match_can_be_replaced(fx_install, monkeypatch):
    from ctgedit.ui import messages
    from ctgedit.ui.dialog.find_dialog import ClosedHit

    doc = _doc(fx_install, "FxParts")
    dlg = _replace_dialog(fx_install, monkeypatch, [doc])
    asked = []
    monkeypatch.setattr(messages, "confirm", lambda *a, **_k: asked.append(a[2]) or False)
    monkeypatch.setattr(dlg, "_start_closed", lambda: False)
    dlg._rb_project.setChecked(True)
    dlg._ed_find.setText("NoSuchText")
    row = {"page": "Gone.ctg", "name": "Gone", "index": 0, "scope": "expr", "kind": "x", "key": "X"}
    row.update(value="NoSuchText", label="X", reason="It is locked")
    dlg._closed, dlg._closed_key = [ClosedHit(row, 0)], dlg._closed_search_key()
    dlg.replace_all()
    assert not asked and "1 cannot be replaced" in dlg._status.text()
    dlg._closed = [ClosedHit(row, 0), ClosedHit(dict(row, reason=""), 1)]
    dlg._key = None
    dlg.replace_all()
    assert len(asked) == 1
    dlg.close()


def test_29_find_next_says_why_a_page_did_not_open(fx_install, monkeypatch):
    _app()
    from ctgedit.ui.dialog.find_dialog import ClosedHit, FindReplaceDialog

    doc = _doc(fx_install, "FxParts")

    def opener(path):
        raise OSError("the file is not there")

    dlg = FindReplaceDialog(doc, open_page=opener)
    dlg._ed_find.setText("FX_T201_SP")
    rows = dlg.find_all()
    row = {
        "page": os.path.join(os.path.dirname(doc.path), "Gone.ctg"),
        "name": "Gone",
        "index": 0,
        "scope": rows[0].scope,
        "kind": rows[0].kind,
        "key": rows[0].key,
        "value": "FX_T201_SP",
        "label": rows[0].label,
    }
    dlg._hits = [ClosedHit(row, 0), ClosedHit(dict(row, page=row["page"].replace("Gone", "Gone2")), 1)]
    dlg._fill()
    monkeypatch.setattr(dlg, "_run", lambda: False)
    dlg.find_next()
    assert "could not be opened" in dlg._status.text() and "Match" not in dlg._status.text()
    dlg.close()


def test_31_the_project_column_is_the_registered_name(fx_install, monkeypatch):
    _app()
    from ctgedit.ui.dialog import find_dialog as FDm

    class P:
        name = "North"

    class C:
        def project_for_dir(self, folder):
            return P() if os.path.basename(folder) == "FolderA" else None

    import ctgedit.io.catalog as cat

    monkeypatch.setattr(cat, "catalog_for", lambda *a, **k: C())
    assert FDm.project_label(r"C:\x\FolderA") == "North"
    assert FDm.project_label(r"C:\x\FolderB") == "FolderB"
    names = {}
    FDm.project_label(r"C:\x\FolderA", names)
    assert list(names.values()) == ["North"]


def test_56_undo_leaves_a_page_whose_tab_was_closed(fx_install, monkeypatch):
    from ctgedit.features import find_replace as FR

    doc = _doc(fx_install, "FxParts")
    i = _with_comment(doc, "FxLine")
    docs = [doc]
    dlg = _replace_dialog(fx_install, monkeypatch, docs)
    rep = FR.replace_all([doc], FR.FindOptions("FxLine"), "FxRenamed")
    dlg._remember_replace(rep.steps, "", [])
    # the tab is closed and the page opened again: another document
    docs[:] = [_doc(fx_install, "FxParts")]
    dlg.undo_replace_all()
    assert _comment(doc, i) == "FxRenamed"
    assert "undone in 0 pages" in dlg._status.text() and "FxParts" in dlg._status.text()
    dlg.close()


def test_the_buttons_are_beside_their_fields_and_the_empty_list_says_what_to_do(fx_install):
    from PySide6 import QtCore, QtWidgets

    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog

    _app()
    dlg = FindReplaceDialog(_doc(fx_install, "FxShapes"), replace_mode=True)
    dlg.show()
    QtWidgets.QApplication.processEvents()

    def box(w):
        return QtCore.QRect(w.mapTo(dlg, QtCore.QPoint(0, 0)), w.size())

    for field, buttons in (
        (dlg._ed_find, (dlg._b_next, dlg._b_all)),
        (dlg._ed_repl, (dlg._b_rep, dlg._b_repall)),
    ):
        for b in buttons:
            assert abs(box(b).center().y() - box(field).center().y()) <= 2, b.text()
            assert box(b).left() > box(field).right()
    assert box(dlg._b_next).left() == box(dlg._b_rep).left()
    assert dlg._list_note.is_shown() and "Find All" in dlg._list_note.state.label.text()
    dlg._ed_find.setText("no field holds this text")
    dlg.find_all()
    QtWidgets.QApplication.processEvents()
    assert dlg._list_note.is_shown() and dlg._list_note.state.label.text() == "No matches."
    dlg.close()


@pytest.mark.parametrize(
    "start, during, end",
    [(0, 1, 1), (1, 0, 0), (1, 1, 1), (0, 1, 0)],
    ids=["opened", "closed", "opened again", "opened and closed"],
)
def test_replace_all_names_or_changes_a_page_opened_or_closed_meanwhile(
    fx_install, monkeypatch, start, during, end
):
    """A page whose tab opens while the closed pages are changed is changed in its tab; one whose
    tab closes meanwhile is named, with its fields listed. (1: the page is open then, each time
    as another document.)"""
    _app()
    from ctgedit.editing import EditableDocument
    from ctgedit.features import find_replace as FR
    from ctgedit.infra.paths import path_key
    from ctgedit.ui import messages
    from ctgedit.ui.dialog.find_dialog import FindReplaceDialog
    from ctgedit.workers import find_worker as FW

    folder = fx_install.project("FxDemo")
    path = os.path.join(folder, "Overview.ctg")
    docs = []

    def tabs(n):
        docs[:] = [EditableDocument.open(path) for _ in range(n)]

    tabs(start)
    dlg = FindReplaceDialog(
        docs[0] if docs else None,
        replace_mode=True,
        documents=lambda: list(docs),
        current=lambda: docs[0] if docs else None,
    )
    monkeypatch.setattr(dlg, "project_folders", lambda: [folder])
    monkeypatch.setattr(dlg, "_start_closed", lambda: False)
    monkeypatch.setattr(messages, "confirm", lambda *a, **k: True)

    def run(job, finished, **_k):
        tabs(during)
        ans = FW.replace(job._request, skip_now=lambda p: path_key(p) in map(path_key, dlg._open_paths()))
        tabs(end)
        finished(ans)
        return True

    monkeypatch.setattr(dlg._helper, "run", run)
    dlg._rb_project.setChecked(True)
    dlg._ed_find.setText("P-101")
    dlg._ed_repl.setText("P-909")
    opts = FR.FindOptions("P-101")
    there = len(FR.find_hits(EditableDocument.open(path), opts))
    assert there
    dlg.replace_all()
    said = dlg._status.text()
    listed = [h for h in dlg._hits if path_key(h.doc.path if h.doc else h.path) == path_key(path)]
    assert listed
    assert len(FR.find_hits(EditableDocument.open(path), opts)) == there  # (the file: not saved)
    if end:
        assert docs[0].dirty and not FR.find_hits(docs[0], opts)
        assert "Left" not in said and not any(h.reason for h in listed)
        dlg.undo_replace_all()
        assert len(FR.find_hits(docs[0], opts)) == there
    else:
        assert "Left (closed during the run): Overview." in said
        assert all("closed during the run" in h.reason for h in listed)
    dlg.close()
