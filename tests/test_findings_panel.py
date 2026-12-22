"""The Findings panel: the findings of Check Page, Check Project and Compile in one table, going
from one to the next, and what a save does to them."""

import os

import pytest
from PySide6 import QtCore, QtTest, QtWidgets
from qtkit import app as _app


def _pump(n=5):
    for _k in range(n):
        QtWidgets.QApplication.processEvents()


@pytest.fixture
def win(fx_install, monkeypatch):
    _app()
    from ctgedit.ui import expression_check as EC
    from ctgedit.ui.main_window import MainWindow

    monkeypatch.setattr(EC, "checker_for_document", lambda d: None)  # (no engine here)
    w = MainWindow()
    w.resize(1300, 900)
    w.open_document(fx_install.page("FxShapes"))
    w.show()
    _pump()
    yield w
    for e in w._docs:
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


def _buttons(win, n=3):
    """``n`` buttons without a command, saved; their ANs."""
    doc = win.doc
    ans = []
    for k in range(n):
        i = doc.create_object("button", rect=(600 + 90 * k, 420, 680 + 90 * k, 450), text="B%d" % k)
        ans.append(doc.page.objects[i].an)
    win._refresh()
    win.save()
    return ans


def _index(win, an):
    return next(i for i, o in enumerate(win.doc.page.objects) if o.an == an)


def _only(win, code):
    """The panel lists the kind ``code`` only."""
    from ctgedit.features import check_kinds as CK
    from ctgedit.ui.panels.check_filter import set_checks_off

    set_checks_off({k.code for k in CK.KINDS} - {code})


def _codes(win):
    return [r.code for r in win.findings.shown_rows()]


def test_enter_and_a_double_click_go_to_the_object_and_the_list_stays(win):
    ans = _buttons(win)
    _only(win, "no_command")
    win._check_page(show=True)
    _pump()
    panel = win.findings
    n = panel.tree.topLevelItemCount()
    assert n >= 3
    k = next(k for k in range(n) if panel.row(k).data.index == _index(win, ans[1]))
    panel.tree.setCurrentItem(panel.tree.topLevelItem(k))
    panel.tree.setFocus()
    QtTest.QTest.keyClick(panel.tree, QtCore.Qt.Key_Return)
    _pump()
    assert win._sel == [_index(win, ans[1])]
    assert not win.dock_findings.isHidden() and panel.tree.topLevelItemCount() == n
    # in the middle of the canvas
    g = win.doc.page.objects[win._sel[0]].geometry
    at = win.view.mapFromScene(QtCore.QPointF(g.x + g.extent_x / 2, g.y + g.extent_y / 2))
    mid = win.view.viewport().rect().center()
    assert abs(at.x() - mid.x()) < 60 and abs(at.y() - mid.y()) < 60


def test_go_to_a_button_without_a_command_puts_the_keyboard_in_its_up_command(win):
    (an,) = _buttons(win, 1)
    _only(win, "no_command")
    win._check_page(show=True)
    panel = win.findings
    row = next(r for r in panel.shown_rows() if r.data.index == _index(win, an))
    assert row.field == "Up command" and row.place == "Properties > Input > Up command"
    win._goto_page_finding(row.data)
    _pump()
    fw = QtWidgets.QApplication.focusWidget()
    assert fw is not None and fw.property("propKey") == "CMD"
    assert win.props.isAncestorOf(fw)


def test_a_save_drops_the_findings_that_are_fixed_and_next_finding_goes_on(win):
    ans = _buttons(win)
    _only(win, "no_command")
    win._check_page(show=False)
    panel = win.findings
    before = len(_codes(win))
    # the panel is closed: Next Finding works from the canvas
    assert win.dock_findings.isHidden()
    assert win.act_next_finding.isEnabled()
    win.act_next_finding.trigger()
    _pump()
    first = list(win._sel)
    assert win.statusBar().currentMessage().startswith("Finding 1 of %d" % before)
    win.doc.set_input_commands(first[0], touch={"CMD": "Beep(1)"})
    win._refresh()
    win.save()
    _pump()
    assert len(_codes(win)) == before - 1
    # the one now at its place comes next, not the one after it
    win.act_next_finding.trigger()
    _pump()
    assert win._sel != first and win.statusBar().currentMessage().startswith("Finding 1 of")
    win.act_next_finding.trigger()
    assert win.statusBar().currentMessage().startswith("Finding 2 of")
    win.act_prev_finding.trigger()
    assert win.statusBar().currentMessage().startswith("Finding 1 of")
    assert ans and panel.source().name == "page"


def _row_of(win, an, code="no_command"):
    from ctgedit.features import page_checks as PC
    from ctgedit.workers.check_worker import page_rows

    rep = PC.check_document(win.doc)
    i = _index(win, an)
    return page_rows(win.doc, [f for f in rep.findings if f.index == i and f.code == code])


def test_a_save_updates_the_project_findings_of_the_page(win):
    a, b = _buttons(win, 2)
    other = {
        **_row_of(win, a)[0],
        "page": os.path.join(os.path.dirname(win.doc.path), "FxOther.ctg"),
        "name": "FxOther",
    }
    project = win.findings.sources["project"]
    win._show_findings("project")
    project.take({"rows": _row_of(win, a) + _row_of(win, b) + [other], "checked": 2})
    _only(win, "no_command")
    assert len(win.findings.shown_rows()) == 3
    win.doc.set_input_commands(_index(win, a), touch={"CMD": "Beep(1)"})
    win._refresh()
    win._check_page(show=False)  # (not saved: the project's pages are as they were)
    assert len(win.findings.shown_rows()) == 3
    win.save()
    _pump()
    left = [r.data for r in win.findings.shown_rows()]
    assert a not in [r["an"] for r in left if r["name"] != "FxOther"]
    assert b in [r["an"] for r in left] and "FxOther" in [r["name"] for r in left]
    # Go To: the page's tab, the object and its field
    k = next(k for k, r in enumerate(left) if r["an"] == b and r["name"] != "FxOther")
    win.findings.tree.setCurrentItem(win.findings.tree.topLevelItem(k))
    win.findings.go_to()
    assert win._sel == [_index(win, b)]


def test_the_engines_findings_stay_until_it_has_looked_again(win):
    from ctgedit.features import page_checks as PC

    win._check_page(show=False)
    rep = win.doc.ui.page_report
    tag = PC.Finding("warning", "the project does not define the tag Nope", 0, "VISIBLE", "tag", "x")
    rep.findings.append(tag)
    win._check_page(show=False)
    now = win.doc.ui.page_report
    assert now is not rep and tag in now.shown()  # (no engine: not looked for again)
    now.carried = []
    assert tag not in now.shown()


def _compiled(win, *messages):
    from ctgedit.backend.compiler import CompileMessage, CompileResult

    r = CompileResult(
        "FxMain", "completed", 0, 2.0, [CompileMessage("FxMain", *m) for m in messages], note=""
    )
    r.project_dir = os.path.dirname(win.doc.path)
    return r


def test_compile_messages_are_listed_errors_first_and_a_saved_page_is_dimmed(win):
    r = _compiled(
        win,
        ("Aaa.ctg", 3, "odd", "W1", "warning"),
        ("Bbb.ctg", None, "bad", "E1", "error"),
        ("FxShapes.ctg", None, "worse", "E2", "error", "AN 1"),
    )
    win._show_compile_results(r, "FxShapes")
    panel = win.findings
    assert not win.dock_findings.isHidden() and panel.source().name == "compile"
    assert [x.message for x in panel.shown_rows()] == ["E2: worse", "E1: bad", "W1: odd"]
    assert "2 errors, 1 warning" in panel.summary.text()
    assert panel.row(2).page == "Aaa.ctg, line 3"
    # the results stay while another list is looked at
    panel.show_source("page")
    panel.show_source("compile")
    assert panel.tree.topLevelItemCount() == 3
    win.doc.move_objects([win.doc.page.roots()[0]], 1, 0)
    win.save()
    _pump()
    dim = [x for x in panel.shown_rows() if x.dim]
    assert [x.message for x in dim] == ["E2: worse"]
    assert panel.detail.text() == "E2: worse. Saved since this compile. Compile again to check it."


def test_no_findings_says_so(win):
    win.act_next_finding.trigger()
    assert "No findings" in win.statusBar().currentMessage()


def test_the_panels_columns_and_filter_follow_the_list_shown(win):
    panel = win.findings
    for name, hidden, filters in (
        ("page", [1], True),
        ("project", [], True),
        ("compile", [3], False),
        ("workspace", [1, 3], False),
    ):
        panel.show_source(name)
        assert [c for c in range(5) if panel.tree.isColumnHidden(c)] == hidden, name
        assert (len(panel.filter.sections()) > 1) == filters
        assert panel.sources["workspace"].on_save.isHidden() == (name != "workspace")


def test_check_project_starts_only_when_asked(win, monkeypatch):
    project = win.findings.sources["project"]
    ran = []
    monkeypatch.setattr(project, "check", lambda: ran.append(1))
    win.act_check_project.trigger()
    assert not win.dock_findings.isHidden() and not ran
    assert win.findings.empty.state.label.text().startswith("Not checked yet")
    win.findings.run_btn.click()
    assert ran == [1]
    # Rename Pages checks at once, for the references; Project > Check Project ends that
    pdir = os.path.dirname(win.doc.path)
    win._check_project_command(pdir, False, {"FxOld": "FxNew"})
    assert ran == [1, 1] and project.renames == {"fxold": "FxNew"}
    assert not project._b_replace.isHidden()
    win.act_check_project.trigger()
    assert not project.renames and project._b_replace.isHidden()


def test_a_buttons_command_rows_show_without_add_animation(win):
    (an,) = _buttons(win, 1)
    win._set_selection([_index(win, an)])
    _pump()
    keys = [w.property("propKey") for w in win.props.widget().findChildren(QtWidgets.QWidget)]
    assert "CMD" in keys and "DOWN_CMD" in keys
    i = _index(win, an)
    offered = [e[0] for e in win.props._addable(i, win.doc.object_properties(i))]
    assert "Touch command" not in offered
