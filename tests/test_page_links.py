"""The pages an object opens (Open Page of the right-click menu) and what opens a page (the
Delete question)."""

import os
import threading

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from qtkit import app as _app
from test_selection_ui import _close, _open, _pump


@pytest.fixture()
def linked(fx_install):
    """A page with a button that shows FxSymbols, and two menu items that do."""
    from ctgedit.editing import EditableDocument
    from ctgedit.format import dbfschema

    main = fx_install.project("FxMain")
    path = fx_install.page("FxWork")
    doc = EditableDocument.open(path)
    button = doc.create_object("button", (300, 300, 380, 330), None, text="Go")
    doc.set_input_commands(button, touch={"CMD": 'IF bOk THEN PageDisplay("fxsymbols"); END'})
    menu = [
        {"PAGE": "Generic", "LEVEL1": "Plant", "LEVEL2": "Shapes", "TARGETPAGE": "FxSymbols"},
        {"PAGE": "Generic", "LEVEL1": "Old", "COMMAND": 'PageDisplay("FxSymbols")'},
        {"PAGE": "Generic", "LEVEL1": "FxSymbols", "COMMAND": 'PageDisplay("FxText")'},
    ]
    dbfschema.create_table(os.path.join(main, "pagemenu.DBF"), "pagemenu", menu)
    doc.save(path)
    return doc, button, main


def test_a_field_names_a_page_as_a_whole_or_in_a_string():
    from ctgedit.features.page_links import names_in

    assert names_in(" Overview ") == ["Overview"]
    assert names_in('PageDisplay("Overview"); Prompt("a ^"b^"")')[1:] == ["Overview", 'a ^"b^"']


def test_the_pages_an_object_and_its_members_open(linked, fx_install):
    from ctgedit.features.page_links import opened_pages

    doc, button, _main = linked
    want = [("FxSymbols", fx_install.page("FxSymbols"))]
    norm = lambda got: [(n, os.path.normcase(p)) for n, p in got]  # noqa: E731
    assert norm(opened_pages(doc, [button])) == norm(want)
    box = doc.create_object("rectangle", (400, 300, 440, 330), None)
    assert opened_pages(doc, [box]) == []
    group = doc.group_objects([button, box])
    assert norm(opened_pages(doc, [group])) == norm(want)
    # a genie parameter that is a page's name; the page itself and a page that is not there
    for value, found in (("FxSymbols", want), ("FxWork", []), ("NoSuchPage", [])):
        g = doc.place_library_element("fxgenie", "fx_value", "ctm", (400, 60), params={"Description": value})
        assert norm(opened_pages(doc, [g])) == norm(found), value


def test_the_right_click_menu_opens_the_page_an_object_opens(linked, fx_install, monkeypatch):
    from ctgedit.ui.window import context_menu as CM

    w = _open(fx_install.page("FxWork"))
    try:
        texts = lambda m: [a.text() for a in m.actions() if a.text()]  # noqa: E731
        button = next(i for i, o in enumerate(w.doc.page.objects) if o.kind.value == "button")
        w._set_selection([button])
        menu = CM.build_canvas_menu(w, QtCore.QPoint(-50, -50), [button])
        assert texts(menu)[:2] == ["Open Page FxSymbols", "Object Properties…"]
        opened = []
        monkeypatch.setattr(w, "open_document", lambda p, **k: opened.append(os.path.basename(p).lower()))
        menu.actions()[0].trigger()
        assert opened == ["fxsymbols.ctg"]
    finally:
        _close(w)


def test_what_opens_a_page(linked, fx_install):
    from ctgedit.features import find_replace as FR
    from ctgedit.features.page_links import openers

    page = fx_install.page("FxSymbols")
    work = fx_install.page("FxWork")

    def row(value, scope=FR.SCOPE_EXPR, kind=FR.K_KEY, key="CMD", at=work):
        return dict(page=at, name="FxWork", object="Button AN 9", label="Command", value=value, scope=scope,
                    kind=kind, key=key)  # fmt: skip

    none = [
        row('PageDisplay("FxSymbols")', at=page),  # (the page itself)
        row('PageDisplay("FxSymbolsOld")'),
        row('PageInfo(0) = "FxSymbols"', key="VISIBLE"),  # (no command)
        row("FxSymbols", FR.SCOPE_PAGE, FR.K_PAGEREC, "TITLE"),
    ]
    got = openers(page, [linked[2]], none)
    assert not got.pages and got.menu_items == 2
    assert got.places == ["Menu: Plant > Shapes", "Menu: Old"]
    some = [
        row('PageDisplay("FXSYMBOLS")'),
        row("FxSymbols", FR.SCOPE_PARAM, FR.K_PARAM, "Page"),
        row("FxSymbols", FR.SCOPE_PAGE, FR.K_PAGEREC, "NEXT_PAGE"),
    ]
    got = openers(page, [], none + some)
    assert len(got.pages) == 1 and got.menu_items == 0
    assert got.places == ["FxWork: Button AN 9, Command"]


def test_the_delete_question_shows_first_and_then_says_what_opens_the_page(linked, fx_install, monkeypatch):
    from ctgedit.ui import lifecycle
    from ctgedit.ui.jobs import helper_job
    from ctgedit.workers import find_worker as FW

    monkeypatch.delenv("CTG_NO_MODAL_QUESTIONS", raising=False)  # (it answers the real box)
    _app()
    jobs = []

    class Job(QtCore.QObject):
        """The helper's run: on a thread of the test, when the test says so."""

        finished = QtCore.Signal(dict)

        def __init__(self, parent, _command, req, *_a, **_k):
            super().__init__(parent)
            self.req, self.stopped = req, False
            jobs.append(self)

        def start(self):
            return True

        def stop(self):
            self.stopped = True

        def answer(self):
            got = []
            t = threading.Thread(target=lambda: got.append(FW.find(self.req)))
            t.start()
            t.join()
            self.finished.emit(got[0])

    monkeypatch.setattr(helper_job, "HelperJob", Job)
    seen = []

    def look():
        box = QtWidgets.QApplication.activeModalWidget()
        seen.append((box.informativeText(), box.detailedText()))
        jobs[0].answer()
        seen.append((box.informativeText(), box.detailedText()))
        box.reject()

    QtCore.QTimer.singleShot(0, look)
    assert lifecycle.ask_delete_page(None, fx_install.page("FxSymbols")) is None
    (first, none), (then, places) = seen
    assert first.startswith("Looking for what opens it") and not none
    assert then.startswith("1 page and 2 menu items open it.\n")
    assert places.splitlines()[1:] == ["Menu: Plant > Shapes", "Menu: Old"]
    assert places.startswith("FxWork: Touch") or places.startswith("FxWork: Button")
    assert jobs[0].stopped  # (the question is gone: nothing left to look for)
    _pump()
