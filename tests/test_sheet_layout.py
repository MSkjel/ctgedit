"""The Object Properties sheet's layout: sections are headings (no frames inside the tab),
and the labels of a page share one column."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtWidgets  # noqa: E402
from qtkit import app as _app


@pytest.fixture()
def win(fx_install):
    _app()
    from ctgedit.ui.main_window import MainWindow

    w = MainWindow()
    w.open_document(fx_install.page("FxShapes"))
    yield w
    for dlg in list(w._dialogs.values()):
        dlg._ctg_dropped = True
        dlg.reject()
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.deleteLater()
    QtWidgets.QApplication.processEvents()


def test_sections_are_headings_and_labels_share_a_column(win):
    i = win.doc.create_object("rectangle", (20, 20, 120, 80), None, colour=0x3366CC)
    win._refresh()
    win.object_properties(i)
    dlg = win._dialogs.get(("objprops", i))
    page = dlg.page_widget("general")
    boxes = page.findChildren(QtWidgets.QGroupBox)
    assert len(boxes) >= 2 and all(b.isFlat() and "border: none" in b.styleSheet() for b in boxes)
    inner = dlg._tabs.currentWidget()
    assert isinstance(inner, QtWidgets.QTabWidget) and inner.documentMode()  # (one frame)
    labels = []
    for form in page.findChildren(QtWidgets.QFormLayout):
        for r in range(form.rowCount()):
            item = form.itemAt(r, QtWidgets.QFormLayout.LabelRole)
            w = item.widget() if item is not None else None
            if isinstance(w, QtWidgets.QLabel) and w.text():
                labels.append(w)
    assert len({w.minimumWidth() for w in labels}) == 1  # one label column
