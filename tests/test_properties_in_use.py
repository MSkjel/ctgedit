"""The Properties panel while it is in use: one click after typing, the Tab key down the form,
and what is typed when a command comes next."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_canvas_select_ux import _close, _open, _pump  # noqa: E402

Key = QtCore.Qt.Key
LEFT = QtCore.Qt.LeftButton


@pytest.fixture()
def win(tmp_path, fx_page):
    w = _open(tmp_path, fx_page("FxTplBlank"))
    w.dock_props.show()
    w.dock_props.raise_()
    w.activateWindow()
    _pump()
    yield w
    _close(w)


def _new(win, kind="rectangle", box=(100, 420, 160, 460), **kw):
    i = win.doc.create_object(kind, box, None, **kw)
    win._refresh()
    win._set_selection([i])
    _pump()
    return i


def _focus():
    return QtWidgets.QApplication.focusWidget()


def _field(win, key, cls=QtWidgets.QWidget):
    return next(w for w in win.props.widget().findChildren(cls) if w.property("propKey") == key)


def _type(win, key, text):
    """``text`` typed in the field, not stored yet."""
    f = _field(win, key)
    f.setFocus()
    _pump(2)
    _focus().selectAll()
    QTest.keyClicks(_focus(), text)


def _click(w, pos=None):
    """One click, as the mouse does it: the focus goes first."""
    QTest.mouseClick(w, LEFT, QtCore.Qt.NoModifier, pos or w.rect().center())


def _name(win, i):
    return win.doc.object_name(i)


# -- one click after typing ------------------------------------------------------------------
def _check(win, i):
    was = win.doc.page.objects[i].style.filled
    box = win.props.section("Appearance").findChild(QtWidgets.QCheckBox)
    _click(box, QtCore.QPoint(8, box.height() // 2))
    _pump(3)
    return win.doc.page.objects[i].style.filled != was


def _arrow(win, i):
    f = _field(win, "line_width")
    was = f.value()
    _click(f, QtCore.QPoint(f.width() - 6, 5))
    QTest.qWait(20)
    return _field(win, "line_width").value() == was + 1


def _fold(win, i):
    sec = win.props.section("Appearance")
    was = sec.folded()
    _click(sec.header.chevron)
    _pump(3)
    folded = win.props.section("Appearance").folded()
    win.props.section("Appearance").set_folded(was)
    return folded != was


def _list(win, i):
    combo = _field(win, "line_style")
    _click(combo)
    _pump(3)
    pop = QtWidgets.QApplication.activePopupWidget()
    shown = pop is not None and pop.parentWidget() is combo and win.props.widget().isAncestorOf(combo)
    for key in (Key.Key_End, Key.Key_Return):
        QTest.keyClick(combo.view(), key)
    _pump(3)
    return shown and win.doc.page.objects[i].style.line_style == 4


def _picker(win, i):
    from ctgedit.ui.colour_picker import ColourButton, ColourPicker

    swatch = win.props.section("Appearance").findChildren(ColourButton)[0]
    seen = []

    def look():
        pop = QtWidgets.QApplication.activePopupWidget()
        at = pop.parentWidget() if isinstance(pop, ColourPicker) else None
        seen.append(at is not None and win.props.isAncestorOf(at) and at.isVisible())
        if pop is not None:
            pop.close()

    QtCore.QTimer.singleShot(50, win, look)
    _click(swatch)
    _pump(3)
    return seen == [True]


@pytest.mark.parametrize("control", [_check, _arrow, _fold, _list, _picker], ids=lambda f: f.__name__[1:])
def test_one_click_after_typing_does_what_it_says(win, control):
    i = _new(win)
    _type(win, "__AN_NAME__", "Part1")
    assert control(win, i)
    _pump(3)
    assert _name(win, i) == "Part1" and _field(win, "__AN_NAME__").text() == "Part1"


def test_a_click_in_another_field_puts_the_caret_there(win):
    _new(win)
    _type(win, "COMMENT", "Main pump")
    _type(win, "__AN_NAME__", "Part1")
    tip = _field(win, "COMMENT")
    _click(tip, QtCore.QPoint(tip.fontMetrics().horizontalAdvance("Main p"), tip.height() // 2))
    caret = tip.cursorPosition()
    assert 0 < caret < 9
    _pump(3)
    QTest.keyClicks(_focus(), "X")
    assert _focus() is _field(win, "COMMENT")
    assert _focus().text() == "Main pump"[:caret] + "X" + "Main pump"[caret:]


def test_one_click_on_the_page_after_typing_selects(win):
    i = _new(win)
    j = _new(win, box=(300, 420, 380, 480))
    win._set_selection([i])
    _pump()
    _type(win, "__AN_NAME__", "Part1")
    vp = win.view.viewport()
    _click(vp, win.view.mapFromScene(QtCore.QPointF(340, 450)))
    _pump(3)
    assert win._sel == [j] and _name(win, i) == "Part1"


def test_the_arrow_steps_from_the_size_the_typing_made(win):
    """W typed with the proportions kept makes H another: one click on H's arrow steps that."""
    i = _new(win, box=(100, 420, 200, 470))
    win.props._geom["chain"].setChecked(True)
    f = win.props._geom["w"]
    f.setFocus()
    f.selectAll()
    QTest.keyClicks(f, "200")
    h = win.props._geom["h"]
    _click(h, QtCore.QPoint(h.width() - 6, 5))
    win.props.flush_pending_steps()
    _pump(3)
    win.props._geom["chain"].setChecked(False)
    assert win.doc.page.objects[i].geometry.extent_y == 101


# -- the keyboard ------------------------------------------------------------------------------
def _walk(win, key=Key.Key_Tab):
    """The propKeys Tab reaches from the panel's search until it leaves the panel."""
    win.props.focus_search()
    _pump(2)
    out = []
    for _ in range(80):
        QTest.keyClick(_focus(), key)
        _pump(1)
        if not win.props.isAncestorOf(_focus()):
            return out
        if _focus().property("propKey"):
            out.append(_focus().property("propKey"))
    raise AssertionError("Tab does not leave the panel")


def test_tab_goes_from_the_search_down_the_form(win):
    i = _new(win)
    keys = _walk(win)
    assert keys[:7] == ["__AN_NAME__", "COMMENT", "x", "y", "w", "h", "line_width"]
    # several objects
    j = _new(win, box=(300, 420, 380, 480))
    win._set_selection([i, j])
    _pump()
    keys = _walk(win)
    assert [k for k in keys if k in ("x", "y", "w", "h", "line_width")] == ["x", "y", "w", "h", "line_width"]
    # nothing selected: the page
    win._set_selection([])
    _pump()
    keys = _walk(win)
    assert keys[:2] == ["page_w", "page_h"]


def test_a_section_opened_later_has_its_place_in_the_tab_order(win):
    win.doc.ensure_property(_new(win), "VISIBLE", "Hide_It")
    win._refresh()
    _pump()
    sec = win.props.section("All properties")
    assert sec.folded() and not sec.is_filled()
    sec.set_folded(False, remember=False)
    _pump()
    keys = _walk(win)
    inside = [w.property("propKey") for w in sec.findChildren(QtWidgets.QWidget) if w.property("propKey")]
    assert inside and keys[-len(set(inside)) :] == list(dict.fromkeys(inside))


@pytest.mark.parametrize("key", [Key.Key_Down, Key.Key_Return])
def test_down_or_enter_in_the_search_goes_to_the_first_field_found(win, key):
    _new(win)
    win.props.focus_search()
    QTest.keyClick(_focus(), key)
    assert _focus().property("propKey") == "__AN_NAME__"
    win.props.focus_search()
    QTest.keyClicks(_focus(), "line width")
    QTest.keyClick(_focus(), key)
    assert _focus().property("propKey") == "line_width"


def test_tab_stores_the_value_and_goes_on_to_the_next_field(win):
    i = _new(win)
    _type(win, "__AN_NAME__", "Part1")
    for want, text in (("COMMENT", "Main pump"), ("sectionMenu", ""), ("x", "120"), ("y", "430"), ("w", "")):
        while (_focus().property("propKey") or _focus().objectName()) != want:
            QTest.keyClick(_focus(), Key.Key_Tab)
            assert win.props.isAncestorOf(_focus()), want  # (at once: no key goes to the page)
        QTest.keyClicks(_focus(), text)
    g = win.doc.page.objects[i].geometry
    assert (g.x, g.y) == (120, 430)
    assert _name(win, i) == "Part1" and win.doc.object_properties(i)["COMMENT"] == "Main pump"
    assert _focus().lineEdit().selectedText() == "60"  # (Tab selects the value)


def test_enter_stores_the_value_and_stays(win):
    i = _new(win)
    f = win.props._geom["x"]
    f.setFocus()
    f.selectAll()
    QTest.keyClicks(f, "120")
    QTest.keyClick(f, Key.Key_Return)
    _pump()
    assert win.doc.page.objects[i].geometry.x == 120 and _focus() is win.props._geom["x"]


def test_tab_does_not_stop_at_the_title_bars_search(win):
    assert not win.header_search.field.focusPolicy() & QtCore.Qt.TabFocus


# -- typed, then a command -----------------------------------------------------------------------
def test_a_command_works_on_what_is_typed(win):
    i = _new(win)
    _type(win, "__AN_NAME__", "Part1")
    win.act_save.trigger()
    assert _name(win, i) == "Part1" and not win.doc.dirty


def test_another_page_shown_keeps_what_is_typed(win, tmp_path, fx_page):
    import shutil

    i = _new(win)
    doc = win.doc
    shutil.copy(fx_page("FxMany"), tmp_path / "Other.ctg")
    win.open_document(str(tmp_path / "Other.ctg"))
    win.doc_tabs.setCurrentIndex(0)
    _pump()
    assert win.doc is doc
    win._set_selection([i])
    _pump()
    _type(win, "__AN_NAME__", "Part1")
    win.doc_tabs.setCurrentIndex(1)
    _pump()
    assert doc.object_name(i) == "Part1"


# -- typed, then the tab closes ------------------------------------------------------------------
def _typed_on_a_saved_page(win):
    i = _new(win)
    win.doc.save()
    assert not win.doc.dirty
    _type(win, "__AN_NAME__", "Part1")
    return win.doc, i


def _x_button(win):
    bar = win.doc_tabs
    _click(bar.tabButton(bar.currentIndex(), QtWidgets.QTabBar.RightSide).button)


def _middle_button(win):
    bar = win.doc_tabs
    at = bar.tabRect(bar.currentIndex()).center()
    QTest.mouseClick(bar, QtCore.Qt.MiddleButton, QtCore.Qt.NoModifier, at)


@pytest.mark.parametrize(
    "close", [_x_button, _middle_button, lambda win: win.close_all_tabs()], ids=["x", "middle", "close all"]
)
def test_a_tab_closed_while_a_value_is_typed_asks_to_save_it(win, monkeypatch, close):
    doc, i = _typed_on_a_saved_page(win)
    asked = []
    monkeypatch.setattr(win, "_ask_save_on_close", lambda d, *a, **k: asked.append(d))  # (Cancel)
    close(win)
    _pump()
    assert asked == [doc] and win.doc is doc
    assert doc.object_name(i) == "Part1"


def test_save_in_that_question_writes_what_is_typed(win, monkeypatch):
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.messages import SAVE

    doc, i = _typed_on_a_saved_page(win)
    monkeypatch.setattr(win, "_ask_save_on_close", lambda *a, **k: SAVE)
    _x_button(win)
    _pump()
    assert win.doc is None
    assert EditableDocument.open(doc.path).object_name(i) == "Part1"


# -- the colour picker goes with its object --------------------------------------------------------
@pytest.mark.parametrize("dropper", [False, True], ids=["open", "eye dropper"])
def test_a_colour_picker_whose_object_goes_picks_nothing(win, dropper):
    """The object is undone while its colour picker is open: the picker ends, nothing is
    picked, and the panel goes on following the page."""
    from ctgedit.ui.colour_picker import ColourPicker
    from ctgedit.ui.panels.properties_widgets import PanelSwatch

    one = _new(win)
    _new(win, box=(200, 420, 260, 460))
    before = win.doc.page.objects[one].style.fill_colour
    stuck = []

    def undo():
        if dropper:
            ColourPicker.last_opened.start_dropper()
        win.act_undo.trigger()

    QtCore.QTimer.singleShot(0, undo)
    end = QtCore.QTimer(singleShot=True, interval=4000)
    end.timeout.connect(lambda: (stuck.append(True), QtWidgets.QApplication.exit()))
    end.start()
    _click(win.props.section("Appearance").findChildren(PanelSwatch)[0])
    end.stop()
    _pump()
    assert not stuck and not win.props._hold.held()
    assert QtWidgets.QWidget.mouseGrabber() is None and QtWidgets.QWidget.keyboardGrabber() is None
    assert win.doc.page.objects[one].style.fill_colour == before
    win._set_selection([one])
    win.doc.set_object_name(one, "Part7")
    win._refresh()
    _pump()
    assert _field(win, "__AN_NAME__").text() == "Part7"
