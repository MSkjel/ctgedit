"""A closed tab's document and scene go with it, whichever tab is shown next."""

import gc
import shutil
import weakref

import pytest
from qtkit import app as _app, collect


def _pump(n=6, free=collect):
    from PySide6 import QtCore, QtWidgets

    for _ in range(n):
        QtWidgets.QApplication.processEvents()
    QtCore.QCoreApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
    free()


@pytest.fixture()
def win(fx_install, tmp_path, monkeypatch):
    _app()
    monkeypatch.setenv("CTG_LIB_PATH", fx_install.project("FxMain"))
    from ctgedit.ui.main_window import MainWindow

    d = tmp_path / "FxMain"
    d.mkdir()
    w = MainWindow()
    w.resize(1280, 720)
    w.show()
    paths = []
    for name in "ABCDE":
        paths.append(str(d / (name + ".ctg")))
        shutil.copyfile(fx_install.page("FxShapes"), paths[-1])
    yield w, paths
    for e in w._docs:
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


def _open(w, paths):
    """The pages opened; {name: (document, scene)} as weak references."""
    refs = {}
    for p in paths:
        assert w.open_page(p)
        _pump(2)
        e = next(e for e in w._docs if e["doc"] is w.doc)
        refs[p[-5]] = (weakref.ref(e["doc"]), weakref.ref(e["scene"]))
    return refs


def _scenes(w):
    """The page scenes the window still owns."""
    from ctgedit.render.scene import PageScene

    return [s for s in w.children() if isinstance(s, PageScene)]


def _alive(refs):
    return "".join(n for n, (doc, scene) in sorted(refs.items()) if doc() is not None)


def _show(w, k):
    w.doc_tabs.setCurrentIndex(k)
    _pump(2)


@pytest.mark.parametrize(
    "shown, close, left",
    [
        ((), (2, 1, 0), "x"),  # (the last tab first: the next one's scene is kept)
        ((0,), (0, 0, 0), "x"),
        ((0, 1), (1, 1, 0), "x"),
        ((), (0, 0), "C"),  # (tabs in the background)
        ((), (2,), "AB"),
    ],
)
def test_a_closed_tab_frees_its_document_and_scene(win, shown, close, left):
    w, paths = win
    refs = _open(w, paths[:3])
    for k in shown:
        _show(w, k)
    for k in close:
        assert w._close_doc_tab(k)
        _pump()
    assert _alive(refs) == left.replace("x", "")
    assert len(_scenes(w)) == max(1, len(w._docs))


def test_a_page_set_aside_while_it_was_open_goes_after_its_tab(win, monkeypatch):
    """The collector sets the open pages aside (gcguard): a closed one is looked at again."""
    from ctgedit.infra import gcguard

    monkeypatch.setattr(gcguard, "_idle_ms", lambda: gcguard.IDLE_MS)
    gcguard.install()
    w, paths = win
    refs = _open(w, paths[:3])
    gcguard._full()
    whole = gcguard.stats()["whole"]
    assert w._close_doc_tab(1)
    _pump(free=gc.collect)
    for _ in range(gcguard.QUIET_TICKS + 1):
        gcguard.tick()
    assert gcguard.stats()["whole"] == whole + 1
    assert _alive(refs) == "AC"


def test_a_tab_whose_scene_was_dropped_still_frees_the_one_left(win, monkeypatch):
    # (more tabs than keep their scene: the next tab builds its own)
    w, paths = win
    monkeypatch.setattr(type(w), "TAB_SCENES", 3)
    refs = _open(w, paths)
    while w._docs:
        assert w._close_doc_tab(len(w._docs) - 1)
        _pump()
        assert len(_alive(refs)) == len(w._docs)
        assert len(_scenes(w)) <= max(1, w.TAB_SCENES)


def test_the_tabs_shown_last_keep_their_drawing_up_to_a_number_of_records(win, monkeypatch):
    """Going round the open tabs builds no page again; very large pages keep fewer."""
    w, paths = win
    _open(w, paths)
    assert len(_scenes(w)) == 5
    built = []
    for e in w._docs:
        real = e["scene"].set_page
        monkeypatch.setattr(e["scene"], "set_page", lambda *a, _f=real, **k: (built.append(1), _f(*a, **k)))
    rows = [dict(e["rows"][1]) for e in w._docs[:-1]]
    for k in (0, 1, 2, 3, 4):
        _show(w, k)
        if k < 4:
            assert all(w.objects_dock._items[i] is it for i, it in rows[k].items())
    assert built == []
    one = len(w.doc.page.objects)
    monkeypatch.setattr(type(w), "TAB_SCENE_RECORDS", 3 * one)
    _show(w, 0)
    assert [("scene" in e, "rows" in e) for e in w._docs] == [
        (True, False),  # (the page shown: its rows are in the panel)
        (False, False),
        (False, False),
        (True, True),
        (True, True),
    ]
    assert len(_scenes(w)) == 3
    # (the page shown keeps its own, whatever its size)
    monkeypatch.setattr(type(w), "TAB_SCENE_RECORDS", one - 1)
    _show(w, 1)
    assert ["scene" in e for e in w._docs] == [False, True, False, False, False]


def test_a_tab_moved_to_another_window_leaves_no_scene_behind(win):
    from ctgedit.ui.main_window import MainWindow

    w, paths = win
    _open(w, paths[:2])
    w.move_tab_to_new_window()
    _pump()
    other = next(x for x in MainWindow.instances if x is not w)
    try:
        assert len(w._docs) == len(_scenes(w)) == 1
    finally:
        MainWindow.instances.remove(other)
        other.hide()


def test_a_page_edited_and_told_about_goes_too(win):
    """The messages keep the last edit's Undo button, not the page."""
    w, paths = win
    refs = _open(w, paths[:2])
    root = next(i for i in w.doc.page.roots() if not w._unit_locked(i))
    w._set_selection([root])
    w.act_del.trigger()
    assert w.doc.dirty
    w.doc.dirty = False
    for _ in range(2):
        assert w._close_doc_tab(len(w._docs) - 1)
        _pump()
    assert _alive(refs) == ""
