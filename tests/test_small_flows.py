"""Small steps of everyday work: the names of undo steps and how long their message stays,
the Properties panel after Save As, a colour several objects share, a genie form cancelled,
the name list of an expression and Quick Open's empty list."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtTest, QtWidgets  # noqa: E402
from test_canvas_select_ux import _close, _open, _pump  # noqa: E402

BLUE = 0x3366CC


@pytest.fixture()
def win(tmp_path, fx_page):
    w = _open(tmp_path, fx_page("FxTplBlank"))
    yield w
    _close(w)


def _draw(w, tool="rectangle", rect=(100, 420, 160, 460)):
    w._set_tool(tool)
    w._on_draw_committed(tool, {"rect": rect})
    return w._sel[0]


@pytest.mark.parametrize(
    "tool, title",
    [("rectangle", "Add Rectangle"), ("ellipse_outline", "Add Ellipse"), ("button", "Add Button")],
)
def test_a_drawn_object_is_named_in_its_undo_step(win, tool, title):
    _draw(win, tool)
    assert win.act_undo.text() == "Undo %s" % title


def test_a_property_is_named_in_its_undo_step(win):
    i = _draw(win)
    assert win.doc.ensure_property(i, "VISIBLE", "1")
    win._update_actions()
    assert win.act_undo.text() == "Undo Hidden When"
    assert win.doc.remove_property(i, "VISIBLE")
    win._update_actions()
    assert win.act_undo.text() == "Undo Remove Hidden When"


@pytest.mark.parametrize("back", [False, True])
def test_what_undo_said_goes_with_the_next_edit(win, back):
    i = _draw(win)
    win.undo()
    if back:
        win.redo()
    said = win.statusBar().currentMessage()
    assert said == ("Redid Add Rectangle." if back else "Undid Add Rectangle.")
    win._update_actions()
    assert win.statusBar().currentMessage() == said  # (no edit: it stays its time)
    i = i if back else win.doc.create_object("rectangle", (10, 420, 60, 460), None)
    win.doc.move_objects([i], 5, 5)
    win._refresh()
    assert win.statusBar().currentMessage() == ""


def test_save_as_names_the_new_page_in_the_properties_panel(win, monkeypatch):
    from ctgedit.ui.browser import PageBrowserDialog

    win._set_selection([])
    _pump(4)

    def shown():
        return [x.text() for x in win.props.findChildren(QtWidgets.QLabel) if x.isVisible()]

    old = os.path.splitext(os.path.basename(win.doc.path))[0]
    assert old in shown()
    new = os.path.join(os.path.dirname(win.doc.path), "FxSavedCopy.ctg")
    monkeypatch.setattr(PageBrowserDialog, "get_save_path", staticmethod(lambda *a, **k: new))
    assert win.save_as()
    _pump(4)
    assert "FxSavedCopy" in shown() and old not in shown()


def test_the_picker_starts_with_the_colour_several_objects_share(win, monkeypatch):
    from ctgedit.ui import colour_picker

    two = [
        win.doc.create_object("rectangle", (100 + 80 * k, 420, 160 + 80 * k, 460), None, colour=BLUE)
        for k in range(2)
    ]
    texts = [
        win.doc.create_object("text", (100, 500 + 30 * k, 200, 522 + 30 * k), None, colour=BLUE, text="T")
        for k in range(2)
    ]
    win._refresh()
    started = []
    monkeypatch.setattr(
        colour_picker, "choose_colour", lambda _p, cur=None, *a, **k: started.append(cur) and None
    )
    win.props._on_multi_slot_colour(two, "fill", None)
    win.props._on_multi_slot_colour(two, "line", None)
    win.props._on_multi_foreground(texts, None)
    assert [c and c[0] & 0xFFFFFF for c in started] == [BLUE] * 3
    # not shared: the picker starts with none
    win.doc.set_foreground(texts[1], 0xFF0000)
    win.props._on_multi_foreground(texts, None)
    assert started[-1] is None


def test_a_cancelled_genie_form_keeps_the_tool(win, monkeypatch):
    from ctgedit.ui.dialog import genie_dialogs

    class Form:
        def __init__(self, *_a, **_k):
            pass

        def exec(self):
            return QtWidgets.QDialog.Rejected

    monkeypatch.setattr(genie_dialogs, "GeniePasteDialog", Form)
    monkeypatch.setattr(win.doc, "genie_parameters", lambda *_a: {"Tag": ""})
    win._arm_symbol_placement("fx_lib", "fx_lamp", "ctm")
    n = len(win.doc.page.objects)
    win._on_draw_committed("symbol", {"rect": (100, 420, 100, 420), "click": True})
    assert len(win.doc.page.objects) == n
    assert win.view.tool() == "symbol" and win._pending_symbol == ("fx_lib", "fx_lamp", "ctm")
    # 'Keep the tool after drawing' off: back to Select, as after placing one
    win._keep_tool = False
    win._on_draw_committed("symbol", {"rect": (100, 420, 100, 420), "click": True})
    assert win.view.tool() == "select"


def test_enter_takes_an_expression_that_is_its_only_suggestion(fx_install):
    from ctgedit.ui.objprops.expression import ExpressionContext, ExpressionField, completion_model_for

    ctx = ExpressionContext(fx_install.project("FxMain"))
    ctx.tag_index()
    f = ExpressionField(ctx, field_kind="expr")
    f.set_names(completion_model_for(fx_install.project("FxMain")))
    names = f.completion_names("fx_")
    name = next(n for n in names if f.completion_names(n) == [n])
    f.show()
    f.setFocus()
    popup = f.name_completer().popup()
    try:
        QtTest.QTest.keyClicks(f, name[:-1])
        assert popup.isVisible()
        QtTest.QTest.keyClicks(f, name[-1])
        assert not popup.isVisible()
        entered = []
        f.returnPressed.connect(lambda: entered.append(f.inner_text()))
        QtTest.QTest.keyClick(f, QtCore.Qt.Key_Return)
        assert entered == [name]
        # a function is offered still: taking it adds its bracket
        f.clear()
        QtTest.QTest.keyClicks(f, "FxToggle")
        assert popup.isVisible()
    finally:
        popup.hide()
        f.close()
        f.deleteLater()


def test_quick_open_says_where_it_looked(win):
    win.quick_open(prefill="p:zzqq")
    _pump()
    q = win.quick_open_popup
    try:
        text = q._empty_text("p:zzqq", "find", ("page",), "zzqq")
        assert text == 'No page in this project matches "zzqq". Tab searches all projects'
        q.set_scope("install")
        assert q._empty_text("p:zzqq", "find", ("page",), "zzqq") == 'No page matches "zzqq"'
    finally:
        q.hide()
