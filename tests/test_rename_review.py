"""Rename Pages / Rename Objects: the review's findings (an undo bound to its own run, the
scope by folder, the ticks, bad replacements, the renamed list)."""

import os

import pytest

from qtkit import app as _app

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _dialog(pdir, pages, **kw):
    _app()
    from ctgedit.ui.dialog.rename_pages import RenamePagesDialog

    return RenamePagesDialog(None, pdir, pages, **kw)


def _replace(dlg, find, repl, regex=False):
    dlg._mode.setCurrentIndex(1)
    dlg.naming.find_regex.set_on(regex)
    dlg._find.setText(find)
    dlg._repl.setText(repl)
    dlg.flush()


def _run(dlg, undo=False):
    assert (dlg.undo_rename() if undo else dlg.rename()) and dlg.renaming()
    dlg.finish()


def _link(pdir, page, col="NEXT_PAGE"):
    from ctgedit.io.project import Project

    return Project(pdir).page_record(page)[col].strip()


def test_undo_keeps_the_projects_and_choices_of_its_rename(fx_install):
    """Undo Rename (and Check References) follow the run they undo: its link folders and its
    link / table choices, not the project or the boxes shown now."""
    from ctgedit.io.project import Project

    main, other = fx_install.project("FxMain"), fx_install.project("FxOther")
    refs = []
    dlg = _dialog(main, ["FxShapes"], check_references=lambda *a: refs.append(a))
    try:
        assert Project(main).update_page_record("FxAnim", {"NEXT_PAGE": "FxShapes"})
        _replace(dlg, "Shapes", "Forms")
        dlg._links.setChecked(True)
        _run(dlg)
        assert _link(main, "FxAnim") == "FxForms"
        # another project shown, link updates turned off
        assert Project(other).update_page_record("FxShapes", {"NEXT_PAGE": "FxForms"})
        assert dlg._scope.set_project("FxOther")
        dlg._links.setChecked(False)
        dlg.check_references()
        assert refs == [(main, False, {"fxshapes": "FxForms"})]
        _run(dlg, undo=True)
        assert os.path.isfile(os.path.join(main, "FxShapes.ctg"))
        assert _link(main, "FxAnim") == "FxShapes"
        assert _link(other, "FxShapes") == "FxForms"
    finally:
        dlg.close()


def test_a_failed_undo_can_be_tried_again(fx_install):
    main = fx_install.project("FxMain")
    dlg = _dialog(main, ["FxShapes"])
    try:
        _replace(dlg, "Shapes", "Forms")
        _run(dlg)
        block = os.path.join(main, "FxShapes.ctg")
        with open(block, "wb") as fh:  # (the old name taken: the undo fails)
            fh.write(b"x")
        _run(dlg, undo=True)
        assert os.path.isfile(os.path.join(main, "FxForms.ctg"))
        assert not dlg._b_undo.isHidden() and "Not renamed" in dlg._status.text()
        os.remove(block)
        _run(dlg, undo=True)
        assert os.path.getsize(os.path.join(main, "FxShapes.ctg")) > 1
        assert dlg._b_undo.isHidden() and not dlg.undo_rename()
    finally:
        dlg.close()


def test_reopening_ticks_only_the_page_of_its_project(fx_install):
    """Rename Pages again for one project's FxShapes: the included project's FxShapes is not
    ticked."""
    _app()
    from ctgedit.ui.main_window import MainWindow

    other, main = fx_install.project("FxOther"), fx_install.project("FxMain")
    w = MainWindow()
    try:
        w._rename_pages_dialog(os.path.join(other, "FxShapes.ctg"))
        dlg = w._rename_pages_dlg
        dlg._scope.includes.setChecked(True)
        dlg._tick_all(False)
        w._rename_pages_dialog(os.path.join(other, "FxShapes.ctg"))
        assert w._rename_pages_dlg is dlg
        assert [(os.path.normcase(dlg._pages[r][0]), dlg._pages[r][1]) for r in dlg._ticked_rows()] == [
            (os.path.normcase(other), "FxShapes")
        ]
        assert any(os.path.normcase(d) == os.path.normcase(main) for d, _n, _t in dlg._pages)
    finally:
        if getattr(w, "_rename_pages_dlg", None) is not None:
            w._rename_pages_dlg.close()
        if w in MainWindow.instances:
            MainWindow.instances.remove(w)
        w.close()


@pytest.mark.parametrize("enter", [False, True])
def test_a_bad_group_reference_never_renames_pages(fx_install, enter):
    main = fx_install.project("FxMain")
    dlg = _dialog(main, ["FxShapes"])
    try:
        _replace(dlg, "(Shapes)", r"\1X", regex=True)
        assert dlg._pairs and dlg._ok.isEnabled()
        dlg._repl.setText(r"\g<missing>")
        if not enter:
            dlg._typing.timeout.emit()  # (the pause after typing)
        assert not dlg.rename()
        assert not dlg._ok.isEnabled() and not dlg._pairs and "missing" in dlg._status.text()
        assert os.path.isfile(os.path.join(main, "FxShapes.ctg"))
    finally:
        dlg.close()


@pytest.mark.parametrize("enter", [False, True])
def test_a_bad_group_reference_never_renames_objects(fx_install, enter):
    _app()
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.dialog.rename_dialog import RenameObjectsDialog
    from ctgedit.ui.names import object_name_of

    doc = EditableDocument.open(fx_install.page("FxShapes"))
    i = next(j for j in doc.page.roots() if object_name_of(doc.page.objects[j]))
    old = object_name_of(doc.page.objects[i])
    dlg = RenameObjectsDialog(None, doc, [i])
    try:
        dlg.naming.mode.setCurrentIndex(1)
        dlg.naming.find_regex.set_on(True)
        dlg._find.setText("^(.*)$")
        dlg._repl.setText(r"FxRenamed")
        dlg.flush()
        assert dlg._ok.isEnabled()
        dlg._repl.setText(r"\g<missing>")
        if not enter:
            dlg._typing.timeout.emit()
        dlg._apply()
        assert not dlg._ok.isEnabled() and not dlg._pairs and "missing" in dlg._status.text()
        assert object_name_of(doc.page.objects[i]) == old and dlg.renamed == 0
    finally:
        dlg.close()


def test_renamed_follows_swaps_cycles_and_later_runs(fx_install):
    main = fx_install.project("FxMain")
    dlg = _dialog(main, ["FxShapes", "FxParts"])
    try:
        # a swap (as '(Shapes|Parts)' to a swapped pair would give)
        assert dlg._run([(main, "FxShapes", "FxParts"), (main, "FxParts", "FxShapes")])
        dlg.finish()
        assert sorted(dlg.renamed) == [(main, "FxParts", "FxShapes"), (main, "FxShapes", "FxParts")]
        # a later run: FxParts (once FxShapes) becomes FxForms
        assert dlg._run([(main, "FxParts", "FxForms")])
        dlg.finish()
        assert sorted(dlg.renamed) == [(main, "FxParts", "FxShapes"), (main, "FxShapes", "FxForms")]
        # three pages round, from the names before the run
        assert dlg._run(
            [(main, "FxForms", "FxAnim"), (main, "FxAnim", "FxShapes"), (main, "FxShapes", "FxForms")]
        )
        dlg.finish()
        assert sorted(dlg.renamed) == [
            (main, "FxAnim", "FxShapes"),
            (main, "FxParts", "FxForms"),
            (main, "FxShapes", "FxAnim"),
        ]
    finally:
        dlg.close()


def test_the_count_and_only_ticked(fx_install):
    from PySide6 import QtCore

    main = fx_install.project("FxMain")
    dlg = _dialog(main, ["FxShapes"])
    try:
        dlg._mode.setCurrentIndex(0)
        dlg._pattern.setText("{badName}")
        dlg.flush()
        assert dlg._count.text().startswith("1 of ") and "unknown field" in dlg._status.text()
        dlg._only_ticked.setChecked(True)
        shown = [r for r in range(dlg._table.rowCount()) if not dlg._table.isRowHidden(r)]
        assert [dlg._pages[r][1] for r in shown] == ["FxShapes"]
        # unticked here: the row stays (a slip is ticked again in place), the count says 0
        dlg._table.item(shown[0], 0).setCheckState(QtCore.Qt.Unchecked)
        assert not dlg._table.isRowHidden(shown[0]) and dlg._count.text().startswith("0 of ")
        dlg._table.item(shown[0], 0).setCheckState(QtCore.Qt.Checked)
        # Untick All with Only ticked: the list is empty
        dlg._tick_all(False)
        assert all(dlg._table.isRowHidden(r) for r in range(dlg._table.rowCount()))
    finally:
        dlg.close()


def test_a_local_folder_named_as_a_registered_project(fx_install, tmp_path):
    """A loose folder North beside a registered project North (in another folder): the
    picker tells them apart and the scope is the chosen folder's."""
    import shutil

    from ctgedit.format.dbf import Dbf
    from ctgedit.infra import caches

    folder_a = fx_install.new_project("FolderA")
    shutil.copy(fx_install.page("FxParts"), os.path.join(folder_a, "Main.ctg"))
    with Dbf(os.path.join(fx_install.user, "MASTER.DBF")) as d:
        d.append([d.encode({"NAME": "North", "PATH": folder_a})])
    caches.clear("tests")
    north = tmp_path / "North"
    north.mkdir()
    shutil.copy(fx_install.page("FxShapes"), str(north / "Main.ctg"))
    dlg = _dialog(str(north), ["Main"])
    try:
        combo = dlg._scope.combo
        labels = [combo.itemText(i) for i in range(combo.count())]
        assert len(set(labels)) == len(labels) and combo.currentData() == str(north)
        assert [os.path.normcase(d) for d in dlg.project_dirs()] == [os.path.normcase(str(north))]
        assert [(dlg._pages[r][0], dlg._pages[r][1]) for r in dlg._ticked_rows()] == [(str(north), "Main")]
        # the registered one still resolves (with its includes)
        combo.setCurrentIndex(combo.findText("North"))
        assert os.path.normcase(dlg.project_dirs()[0]) == os.path.normcase(folder_a)
    finally:
        dlg.close()
