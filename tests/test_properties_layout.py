"""How the Properties panel's forms are laid out: one label column, joined groups, read-only
fields, Mixed and the counts."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from qtkit import app as _app  # noqa: E402

LABEL, FIELD = QtWidgets.QFormLayout.LabelRole, QtWidgets.QFormLayout.FieldRole


@pytest.fixture
def doc(fx_page):
    _app()
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.style.theme import apply_theme

    apply_theme(_app())
    return EditableDocument.open(fx_page("FxSaBlank", "FxSa"))


@pytest.fixture
def panel(doc):
    from ctgedit.ui.panels.properties import PropertyPanel

    p = PropertyPanel()
    p.resize(320, 900)
    p.show()
    yield p
    p.close()


def _show(panel, doc, *sel):
    panel.set_target(doc, list(sel))
    for _ in range(3):
        _app().processEvents()
    return panel.widget()


def _field(panel, key, cls=QtWidgets.QWidget):
    return next(w for w in panel.widget().findChildren(cls) if w.property("propKey") == key)


def _x(w, root):
    return w.mapTo(root, QtCore.QPoint(0, 0)).x()


def _rows(root):
    """(label, its field) of every row shown."""
    for form in root.findChildren(QtWidgets.QFormLayout):
        for r in range(form.rowCount()):
            pair = [form.itemAt(r, role) for role in (LABEL, FIELD)]
            lab, field = (item.widget() if item is not None else None for item in pair)
            if lab is not None and field is not None and field.isVisible():
                yield lab, field


def _objects(doc):
    rect = doc.create_object("rectangle", (20, 20, 120, 80), None)
    line = doc.create_object("line", (20, 120, 120, 120), None)
    text = doc.create_object("text", (20, 200, 120, 220), None, text="abc")
    number = doc.create_object("number", (20, 240, 120, 260), None, text="Loop_1")
    doc.ensure_property(line, "MVX", "Loop_1")  # ('Horizontal movement': wider than the column)
    return rect, line, text, number


def test_the_fields_of_every_object_start_at_one_place(panel, doc):
    objs = _objects(doc)
    edges, rows = {}, 0
    for sel in ((), *((i,) for i in objs), objs):
        root = _show(panel, doc, *sel)
        for lab, field in _rows(root):
            rows += 1
            edges.setdefault(_x(field, root), []).append(lab.text())
            assert _x(lab, root) == _x(field, root) - lab.width() - 8
            # (a longer label takes two lines)
            assert lab.height() >= lab.heightForWidth(lab.width())
    assert rows > 30 and len(edges) == 1, edges
    # a wider panel gives the labels more, for every object again
    (narrow,) = edges
    panel.resize(500, 900)
    wide = {_x(f, root) for _l, f in _rows(root)} if (root := _show(panel, doc, objs[0])) else set()
    assert len(wide) == 1 and wide.pop() > narrow


def test_x_y_w_and_h_are_equally_wide_in_two_columns(panel, doc):
    rect, *_ = _objects(doc)
    root = _show(panel, doc, rect)
    x, y, w, h = (_field(panel, k) for k in "xywh")
    assert len({f.width() for f in (x, y, w, h)}) == 1
    assert _x(x, root) == _x(w, root) and _x(y, root) == _x(h, root)
    chain = root.findChild(QtWidgets.QToolButton, "chain")
    assert _x(w, root) + w.width() < _x(chain, root) < _x(h, root) - chain.width()


def test_large_text_puts_the_labels_above(panel, monkeypatch):
    from ctgedit.ui.style import theme

    assert panel.label_mode() == "beside"
    monkeypatch.setitem(theme._state, "scale", 1.5)
    assert panel.label_mode() == "above"


def test_selection_and_each_touch_and_the_alignment_stays_together(panel, doc):
    rect, line, text, _number = _objects(doc)
    root = _show(panel, doc, rect, line, text)
    a, b = (_field(panel, "multi_apply_" + k) for k in ("selection", "each"))
    assert _x(b, root) <= _x(a, root) + a.width() and b.width() < 100
    for width in (320, 240, 420):
        panel.resize(width, 900)
        root = _show(panel, doc, rect, line, text)
        tops = {k: _field(panel, k).mapTo(root, QtCore.QPoint()).y() for k in ("bold", "strikeout")}
        assert len(set(tops.values())) == 1
        assert (
            len({_field(panel, "justify_" + k).mapTo(root, QtCore.QPoint()).y() for k in ("left", "right")})
            == 1
        )


def test_a_field_that_takes_no_edit_has_a_faint_frame(panel, doc):
    from ctgedit.ui.style.theme import color

    def frame(w):
        im = w.grab().toImage()
        return im.pixelColor(0, im.height() // 2).name()

    rect, *_ = _objects(doc)
    root = _show(panel, doc, rect)
    x, name = _field(panel, "x"), _field(panel, "__AN_NAME__")
    for w in (x, name):
        assert frame(w) == color("field_edge").name()
        w.setReadOnly(True)
        _app().processEvents()
        assert frame(w) == color("border").name()
    assert x.lineEdit().palette().color(QtGui.QPalette.Text) == color("text") and root.isVisible()


def test_placeholders_and_mixed_are_in_the_dim_colour(panel, doc):
    from ctgedit.ui.style.theme import color

    dim = color("text_dim")
    rect, line, text, _number = _objects(doc)
    doc.set_line_style(rect, 1)
    _show(panel, doc, rect, line)
    combo = _field(panel, "line_style")
    assert combo.currentIndex() == -1 and combo.placeholderText() == "Mixed"
    assert combo.palette().color(QtGui.QPalette.Text) == dim
    _show(panel, doc, rect)
    combo = _field(panel, "line_style")
    assert combo.palette().color(QtGui.QPalette.Text) == color("text")
    assert _field(panel, "__AN_NAME__").palette().color(QtGui.QPalette.PlaceholderText) == dim


def test_the_heading_says_the_count_once(panel, doc, monkeypatch):
    from ctgedit.ui.objprops import registry as R
    from ctgedit.ui.panels.properties_parts import PanelSection

    objs = _objects(doc)
    real, without = R.SheetContext.mask.fget, []

    def mask(ctx):  # (the first object has none of these pages)
        gone = sum(R.PAGE_BY_ID[page].bit for page in without) if ctx.index == objs[0] else 0
        return real(ctx) & ~gone

    def said():
        _show(panel, doc)
        panel.drop_kept_forms()
        root = _show(panel, doc, *objs)
        title = next(s.title() for s in root.findChildren(PanelSection) if s.title().startswith("Animation"))
        return title, [w.text() for w in root.findChildren(QtWidgets.QLabel) if " of 4 objects" in w.text()]

    monkeypatch.setattr(R.SheetContext, "mask", property(mask))
    assert said() == ("Animation (4 objects)", [])
    without += ["access"]
    assert said() == ("Animation (3 of 4 objects)", ["4 of 4 objects"] * 2)  # (Hidden when, Disable when)
    without += ["visibility", "disable"]
    assert said() == ("Animation (3 of 4 objects)", [])
