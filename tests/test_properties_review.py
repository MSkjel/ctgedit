"""The Properties panel: range fields, the aspect lock and folded sections of a kept form."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from qtkit import app as _app  # noqa: E402


def _doc(fx_page, name="FxShapes"):
    _app()
    from ctgedit.editing import EditableDocument

    return EditableDocument.open(fx_page(name))


def _panel():
    _app()
    from ctgedit.ui.panels.properties import PropertyPanel

    p = PropertyPanel()
    p.resize(320, 900)
    return p


def _show(panel, doc, sel):
    panel.set_target(doc, sel)
    for _ in range(3):
        _app().processEvents()
    return panel.widget()


def _expr(panel, key):
    from ctgedit.ui.objprops.expression import ExpressionField

    return next(w for w in panel.widget().findChildren(ExpressionField) if w.property("propKey") == key)


def _rect(doc, rect=(5, 5, 80, 60)):
    return doc.create_object("rectangle", rect=rect, colour=0x336699)


def test_esc_in_a_range_number_puts_it_back_and_ctrl_z_is_the_fields(fx_page):
    doc = _doc(fx_page)
    i = _rect(doc)
    assert doc.ensure_property(i, "FIL", "(Lvl)^(0,200)")
    win = QtWidgets.QMainWindow()
    panel = _panel()
    win.setCentralWidget(panel)
    undos = []
    act = QtGui.QAction("Undo", win)
    act.setShortcut(QtGui.QKeySequence.Undo)
    act.triggered.connect(lambda: undos.append(1))
    win.addAction(act)
    win.resize(400, 900)
    win.show()
    win.activateWindow()
    try:
        _show(panel, doc, [i])
        mx = _expr(panel, "FIL").range_field.maximum
        mx.setFocus()
        mx.selectAll()
        QTest.keyClicks(mx, "300")
        QTest.keyClick(mx, QtCore.Qt.Key_Z, QtCore.Qt.ControlModifier)
        _app().processEvents()
        assert not undos  # the field's own undo, not the window's
        mx.selectAll()
        QTest.keyClicks(mx, "300")
        QTest.keyClick(mx, QtCore.Qt.Key_Escape)
        _app().processEvents()
        assert mx.text() == "200"
        mx.clearFocus()
        _app().processEvents()
        assert doc.object_properties(i)["FIL"] == "(Lvl)^(0,200)"
        # a stored edit is the new value Esc returns to
        mx.setFocus()
        mx.selectAll()
        QTest.keyClicks(mx, "250")
        mx.editingFinished.emit()
        assert doc.object_properties(i)["FIL"] == "(Lvl)^(0,250)"
        mx = _expr(panel, "FIL").range_field.maximum
        assert not panel._keys.modified(mx)
    finally:
        win.close()


def test_editing_one_bound_keeps_a_long_other_bound(fx_page):
    doc = _doc(fx_page)
    i = _rect(doc)
    assert doc.ensure_property(i, "FIL", "(Raw)^(0,123456789012)")
    panel = _panel()
    _show(panel, doc, [i])
    rf = _expr(panel, "FIL").range_field
    assert rf.maximum.text() == "123456789012"
    rf.minimum.setText("1")
    rf.minimum.editingFinished.emit()
    assert doc.object_properties(i)["FIL"] == "(Raw)^(1,123456789012)"


def test_clearing_specify_range_shows_the_default_and_keeps_the_draft(fx_page):
    doc = _doc(fx_page)
    i = _rect(doc)
    assert doc.ensure_property(i, "FIL", "(Lvl)^(0,200)")
    panel = _panel()
    _show(panel, doc, [i])
    rf = _expr(panel, "FIL").range_field
    rf.maximum.setText("300")
    rf.maximum.editingFinished.emit()
    rf.check.setChecked(False)
    assert doc.object_properties(i)["FIL"] == "Lvl"
    assert not rf.maximum.isEnabled() and rf.maximum.text() == ""
    assert rf.maximum.placeholderText() == "100.0"
    rf.check.setChecked(True)
    assert (rf.minimum.text(), rf.maximum.text()) == ("0", "300")
    assert doc.object_properties(i)["FIL"] == "(Lvl)^(0,300)"


def test_searching_maximum_keeps_each_expression_row(fx_page):
    doc = _doc(fx_page)
    i = _rect(doc)
    for k, v in (("FIL", "(Lvl)^(0,200)"), ("MVX", "(X)^(0,155)"), ("MVY", "(Y)^(0,160)")):
        assert doc.ensure_property(i, k, v)
    panel = _panel()
    panel.show()
    _show(panel, doc, [i])
    panel.search.setText("Maximum")
    panel._apply_search()
    _app().processEvents()
    for key in ("FIL", "MVX", "MVY"):
        ed = _expr(panel, key)
        assert ed.isVisible(), key
        assert ed.range_field.maximum.isVisible(), key
    panel.search.setText("")
    panel._apply_search()


def test_a_kept_form_follows_the_aspect_lock_and_folded_sections(fx_page):
    from ctgedit.ui.panels import properties_parts as PP
    from ctgedit.ui.prefs.settings import app_settings

    doc = _doc(fx_page)
    a = _rect(doc, (10, 10, 50, 30))
    b = _rect(doc, (60, 10, 100, 30))
    app_settings().setValue(PP.LOCK_ASPECT_KEY, False)
    app_settings().setValue(PP.COLLAPSED_KEY, [])
    try:
        panel = _panel()
        _show(panel, doc, [a])
        _show(panel, doc, [b])
        panel._geom["chain"].setChecked(True)
        geo_b = next(s for s in panel.widget().findChildren(PP.PanelSection) if s.title() == "Geometry")
        geo_b.set_folded(True)
        form_a = _show(panel, doc, [a])
        assert panel.widget() is form_a
        assert panel._geom["chain"].isChecked()
        geo_a = next(s for s in form_a.findChildren(PP.PanelSection) if s.title() == "Geometry")
        assert geo_a.folded()
    finally:
        app_settings().setValue(PP.LOCK_ASPECT_KEY, False)
        app_settings().setValue(PP.COLLAPSED_KEY, [])


def test_controls_taken_from_a_kept_form_follow_the_aspect_lock(fx_page):
    from ctgedit.ui.panels import properties_parts as PP
    from ctgedit.ui.prefs.settings import app_settings

    doc = _doc(fx_page)
    rects = [_rect(doc, (10 + 50 * k, 100, 50 + 50 * k, 120)) for k in range(6)]
    app_settings().setValue(PP.LOCK_ASPECT_KEY, False)
    app_settings().setValue(PP.COLLAPSED_KEY, [])
    try:
        panel = _panel()
        _show(panel, doc, [rects[0]])
        panel._geom["chain"].setChecked(True)
        _show(panel, doc, [rects[1]])
        panel._geom["chain"].setChecked(False)
        for r in rects[2:]:
            _show(panel, doc, [r])
        assert not panel._geom["chain"].isChecked()
        w = panel._geom["w"]
        w.setValue(80)
        w.editingFinished.emit()
        g = doc.page.objects[rects[-1]].geometry
        assert (g.extent_x, g.extent_y) == (80, 20)
    finally:
        app_settings().setValue(PP.LOCK_ASPECT_KEY, False)
        app_settings().setValue(PP.COLLAPSED_KEY, [])
