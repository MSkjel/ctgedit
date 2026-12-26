"""Every dialog lays out for the window's text size: no text cut off, the window no smaller than
its layout, no control outside it or over another (tests/dialog_gallery.py)."""

import os

import pytest

from qtkit import app as _app

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import dialog_gallery as G  # noqa: E402


@pytest.fixture
def ctx(fx_install):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_install.page("FxShapes"))
    w.resize(1280, 860)
    yield G.Context(w, fx_install.root)
    for e in list(w._docs):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.close()


@pytest.mark.parametrize("scale", [1.0, 1.5])
@pytest.mark.parametrize("name", sorted(G.BUILDERS))
def test_the_dialog_fits_its_text(ctx, name, scale):
    from PySide6 import QtWidgets

    from ctgedit.ui.style import theme

    theme.apply_theme(QtWidgets.QApplication.instance(), "dark", scale)
    dlg = G.BUILDERS[name](ctx)
    try:
        G.show(dlg)
        problems = G.layout_problems(dlg)
        assert not problems, "%s at %d%%: %s" % (name, scale * 100, "; ".join(problems))
    finally:
        G.close(dlg)


@pytest.mark.parametrize("name", sorted(G.BUILDERS))
def test_the_dialog_keys(ctx, name):
    """Enter, the first focus, the shortcut letters (G.keyboard_problems), the filled button
    (G.primary_problems) and the fields' labels (G.label_problems)."""
    dlg = G.BUILDERS[name](ctx)
    try:
        G.show(dlg)
        dlg.activateWindow()
        problems = G.keyboard_problems(dlg) + G.primary_problems(dlg) + G.label_problems(dlg)
        assert not problems, "%s: %s" % (name, "; ".join(problems))
    finally:
        G.close(dlg)


def test_the_check_sees_a_wrapped_label_that_is_cut_off():
    from PySide6 import QtWidgets

    _app()
    dlg = QtWidgets.QDialog()
    note = QtWidgets.QLabel("some words that need more than one line in a narrow column", dlg)
    note.setWordWrap(True)
    note.setGeometry(0, 0, 80, 16)
    dlg.resize(200, 200)
    dlg.show()
    assert any("text cut off" in p for p in G.layout_problems(dlg))
    note.setFixedHeight(note.heightForWidth(80))
    assert not any("text cut off" in p for p in G.layout_problems(dlg))
    dlg.close()
    dlg.deleteLater()


@pytest.mark.parametrize("name", ["Settings", "Replace Genie"])
def test_enter_in_a_field_leaves_the_window_open(ctx, name):
    """What was typed is not lost, and the window stays for the next field."""
    from PySide6 import QtCore, QtTest, QtWidgets

    dlg = G.BUILDERS[name](ctx)
    try:
        G.show(dlg)
        fields = [e for e in dlg.findChildren(QtWidgets.QLineEdit) if e.isVisible() and e.isEnabled()]
        assert fields
        for e in fields[:6]:
            e.setFocus()
            QtTest.QTest.keyClick(e, QtCore.Qt.Key_Return)
            QtWidgets.QApplication.processEvents()
            assert dlg.isVisible()
    finally:
        G.close(dlg)
