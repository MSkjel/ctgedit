"""A value being typed in the Properties panel and the changes ctgedit makes on its own: they wait
until the user has left the field, then they land."""

import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_canvas_select_ux import _close, _pump  # noqa: E402
from ctgedit.ui.panels.properties_widgets import PanelSwatch  # noqa: E402
from test_save_responsive import KEY, _genie_text, _quiet_chain, _spin_until  # noqa: E402,F401

#: FxShapes' text "Fx text"
TEXT = 8


@pytest.fixture()
def win(fx_install):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_install.page("FxShapes"))
    w.resize(1400, 1000)
    w.show()
    w.activateWindow()
    w.dock_props.show()
    w.dock_props.raise_()
    _pump()
    yield w
    jobs = w.__dict__.get("_genie_jobs")
    if jobs is not None:
        jobs.shutdown()
    _close(w)


def _caption(win):
    return next(
        w for w in win.props.widget().findChildren(QtWidgets.QWidget) if w.property("propKey") == "caption"
    )


def _type(win, text):
    """``text`` typed as the caption of the page's text, not stored yet."""
    win._set_selection([TEXT])
    _pump()
    f = _caption(win)
    f.setFocus()
    f.selectAll()
    QTest.keyClicks(f, text)


def test_a_genie_update_lands_once_the_typed_caption_is_stored(fx_install, win):
    pd = win.doc
    pd.place_library_element(*KEY, "ctm", (100, 500), {"Description": "D"})
    win._refresh()
    text = pd.parsed.page.objects[TEXT]
    d = _genie_text(fx_install.project("FxLib"), "EDITED")
    landed = []

    def start():
        win._propagate_element(d)
        _type(win, "A long new cap")

    jobs = win._genie_job_runner()
    jobs.finished.connect(lambda *_a: landed.append(1))
    from PySide6 import QtCore

    QtCore.QTimer.singleShot(0, start)
    assert _spin_until(lambda: landed or jobs._ready), "the worker answers"
    QTest.qWait(300)
    assert not landed and _caption(win).text() == "A long new cap"
    QTest.keyClicks(QtWidgets.QApplication.focusWidget(), "tion")
    win.view.setFocus()
    assert _spin_until(lambda: landed, 5.0), "the update lands when the field is left"
    assert pd.genie_changes() == {}
    i = next(k for k, o in enumerate(pd.parsed.page.objects) if o is text)
    assert pd.text_caption(i) == "A long new caption"


def test_a_value_typed_in_a_window_not_active_now_is_held_too(win):
    """The user goes to another program in the middle of a value: it is still not stored."""
    _type(win, "New")
    other = QtWidgets.QLineEdit()
    other.show()
    other.activateWindow()
    other.setFocus()
    _pump()
    try:
        assert not win.isActiveWindow() and not win._genie_may_land(win.doc)
        win.props.store_typing()
        assert win.doc.text_caption(TEXT) == "New" and win._genie_may_land(win.doc)
        assert QtWidgets.QApplication.focusWidget() is other
    finally:
        other.close()


def test_arrow_steps_not_stored_yet_hold_an_update(win):
    win._set_selection([TEXT])
    _pump()
    x = win.props._geom["x"]
    was = x.value()
    x.stepBy(1)
    assert not win._genie_may_land(win.doc)
    win.props.flush_pending_steps()
    assert win._genie_may_land(win.doc)
    assert win.doc.page.objects[TEXT].geometry.x == was + 1


def test_an_open_colour_picker_holds_an_update(win):
    from PySide6 import QtCore

    from ctgedit.ui.colour_picker import ColourPicker

    win._set_selection([TEXT])
    _pump()
    held = []

    def look():
        held.append(not win._genie_may_land(win.doc))
        ColourPicker.last_opened.pick_pair(0xFF0000)

    QtCore.QTimer.singleShot(0, look)
    win.props.section("Appearance").findChildren(PanelSwatch)[0].click()
    _pump()
    assert held == [True] and win._genie_may_land(win.doc)
    assert win.doc.page.objects[TEXT].style.text_colour == 0xFF0000


def test_the_end_of_a_run_waits_for_a_typed_value(win):
    from ctgedit.ui.jobs.when_free import user_busy

    assert not user_busy()
    _type(win, "New")
    assert user_busy()
    win.view.setFocus()
    _pump()
    assert not user_busy() and win.doc.text_caption(TEXT) == "New"


def test_a_page_changed_on_disk_is_reloaded_after_the_typed_value(win, fx_install, tmp_path):
    """'Reload it' (opt/disk_reload always): the value is stored first, so the page has
    changes of the user's and the notice asks."""
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.prefs.settings import app_settings

    app_settings().setValue("opt/disk_reload", "always")
    doc = win.doc
    copy = str(tmp_path / "copy.ctg")
    shutil.copy2(doc.path, copy)
    d = EditableDocument.open(copy)
    d.move_objects([3], 5, 0)
    d.save()
    _type(win, "New")
    shutil.copyfile(copy, doc.path)
    win._check_disk_changes({doc.path})
    assert win.doc is doc and _caption(win).text() == "New"
    assert doc.path in win._disk_pending, "looked at again"
    win.view.setFocus()
    _pump()
    win._check_disk_changes()
    assert win.doc is doc and doc.text_caption(TEXT) == "New"
    assert any("unsaved changes" in n.text for n in doc.ui.notices)
