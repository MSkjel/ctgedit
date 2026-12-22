"""Editing settings."""

import json
import os
import shutil
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from qtkit import app as _app

#: the symbol a test places (library, element, extension)
SYMBOL = ("fxsym", "fx_box", "ctl")
#: the small page the window opens (FxMain)
SMALL_PAGE = "FxMaster"

LEFT = QtCore.Qt.LeftButton
NOMOD = QtCore.Qt.NoModifier


def _pump(n=3):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


# ------------------------------------------------------------------------- the window
@pytest.fixture()
def win(fx_install, monkeypatch):
    _app()
    from ctgedit.infra import backups
    from ctgedit.ui.main_window import MainWindow

    # (process-wide values the window sets from Settings: put back after the test)
    monkeypatch.setattr(MainWindow, "MRU_MAX", MainWindow.MRU_MAX)
    monkeypatch.setattr(backups, "KEEP", backups.KEEP)
    monkeypatch.setattr(backups, "MAX_AGE_DAYS", backups.MAX_AGE_DAYS)
    dst = fx_install.page(SMALL_PAGE)
    w = MainWindow()
    w.open_document(str(dst))
    w.resize(1300, 900)
    w.show()
    w.activateWindow()
    w.act_snap.setChecked(False)
    w.view.set_snap(False)
    w.view.set_smart_guides(False)
    w.view.set_zoom(1.0)
    w.view.centerOn(QtCore.QPointF(300, 300))
    _pump()
    yield w
    w.view.finish_text_edit(False)
    for e in getattr(w, "_docs", []):
        e["doc"].dirty = False
    if w in MainWindow.instances:
        MainWindow.instances.remove(w)
    w.hide()


def _apply_setting(w, key, value):
    """Change the row of ``key`` in the Settings window as the user does, then Close (the
    change applies as it does live)."""
    from ctgedit.ui.prefs.settings_dialog import SettingsDialog

    dlg = SettingsDialog(w)
    dlg.show()
    _pump()
    box = dlg._row_widgets[key]
    if isinstance(box, QtWidgets.QCheckBox):
        box.setChecked(bool(value))
    elif isinstance(box, QtWidgets.QComboBox):
        k = box.findData(value)
        assert k >= 0, (key, value)
        box.setCurrentIndex(k)
    else:
        box.setValue(int(value))
    dlg.close_live()
    _pump()
    from ctgedit.ui.prefs.settings import app_settings

    assert str(app_settings().value(key)) == str(value), key


def _me(view, kind, sp, buttons=QtCore.Qt.NoButton, mods=NOMOD):
    vp = view.mapFromScene(QtCore.QPointF(*sp))
    g = view.viewport().mapToGlobal(vp)
    return QtGui.QMouseEvent(kind, QtCore.QPointF(vp), QtCore.QPointF(g), LEFT, buttons, mods)


def _click(view, sp):
    view.mousePressEvent(_me(view, QtCore.QEvent.MouseButtonPress, sp, LEFT))
    view.mouseReleaseEvent(_me(view, QtCore.QEvent.MouseButtonRelease, sp))
    _pump(1)


def _drag(view, a, b):
    view.mousePressEvent(_me(view, QtCore.QEvent.MouseButtonPress, a, LEFT))
    view.mouseMoveEvent(_me(view, QtCore.QEvent.MouseMove, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), LEFT))
    view.mouseMoveEvent(_me(view, QtCore.QEvent.MouseMove, b, LEFT))
    view.mouseReleaseEvent(_me(view, QtCore.QEvent.MouseButtonRelease, b))
    _pump(1)


def _rect(w, l, t, r, b):
    i = w.doc.create_object("rectangle", (l, t, r, b), None, colour=0x3366CC)
    w._refresh()
    return i


def _box(w, i):
    return w.doc.unit_box(i)


# ------------------------------------------------------------------- keep the tool
def test_keep_the_tool_after_drawing_and_placing(win):
    w, v = win, win.view
    doc = w.doc
    n0 = len(doc.page.objects)
    # off: back to Select after one rectangle
    _apply_setting(w, "opt/keep_tool", False)
    w.tool_actions["rectangle"].trigger()
    _drag(v, (60, 300), (120, 340))
    assert len(doc.page.objects) == n0 + 1
    assert v.tool() == "select" and w.tool_actions["select"].isChecked()
    # a typed text: back to Select too
    w.tool_actions["text"].trigger()
    _click(v, (60, 400))
    QTest.keyClicks(v, "Hi")
    _click(v, (400, 420))  # a click elsewhere stores it
    assert len(doc.page.objects) == n0 + 2 and v.tool() == "select"
    # kept (the default): two rectangles with one pick of the tool; Esc goes back to Select
    _apply_setting(w, "opt/keep_tool", True)
    assert w._keep_tool and v.KEEP_TOOL
    w.tool_actions["rectangle"].trigger()
    _drag(v, (160, 300), (220, 340))
    _drag(v, (260, 300), (320, 340))
    assert len(doc.page.objects) == n0 + 4
    assert v.tool() == "rectangle" and w.tool_actions["rectangle"].isChecked()
    QTest.keyClick(v, QtCore.Qt.Key_Escape)
    _pump(1)
    assert v.tool() == "select"
    # the Text tool stays for the next text; Esc in an empty one goes back to Select
    w.tool_actions["text"].trigger()
    _click(v, (60, 460))
    QTest.keyClicks(v, "One")
    _click(v, (400, 470))
    assert len(doc.page.objects) == n0 + 5 and v.tool() == "text"
    _click(v, (60, 500))
    assert v.text_editing()
    QTest.keyClick(v, QtCore.Qt.Key_Escape)
    _pump(1)
    assert not v.text_editing() and v.tool() == "select"
    assert len(doc.page.objects) == n0 + 5


def test_keep_the_tool_after_placing_a_symbol(win):
    w, v = win, win.view
    doc = w.doc
    n0 = len(doc.page.roots())
    _apply_setting(w, "opt/keep_tool", False)  # (off: back to Select)
    w._pending_symbol = SYMBOL
    w._set_tool("symbol")
    _click(v, (100, 200))
    assert len(doc.page.roots()) == n0 + 1 and v.tool() == "select"
    assert w._pending_symbol is None
    # (a click places it at its own size, its top left at the click)
    (i,) = w._sel
    w_, h_ = doc.library_element_size(*SYMBOL)
    assert _box(w, i) == (100, 200, 100 + w_, 200 + h_)
    _apply_setting(w, "opt/keep_tool", True)
    w._pending_symbol = SYMBOL
    w._set_tool("symbol")
    _click(v, (100, 200))
    _click(v, (300, 200))
    assert len(doc.page.roots()) == n0 + 3
    assert v.tool() == "symbol" and w._pending_symbol == SYMBOL


# ------------------------------------------------------------------ copy and paste
def _menu_paste(w, sp):
    """Right-click at page point ``sp`` and choose Paste in the menu."""
    v = w.view
    gp = v.viewport().mapToGlobal(v.mapFromScene(QtCore.QPointF(*sp)))
    found = []

    def choose():
        menu = QtWidgets.QApplication.activePopupWidget()
        try:
            act = next((a for a in (menu.actions() if menu is not None else ()) if a is w.act_paste), None)
            found.append(act)
        finally:
            if menu is not None:
                menu.hide()
        if found[0] is not None:
            found[0].trigger()

    QtCore.QTimer.singleShot(50, choose)
    v.contextRequested.emit(gp, [])
    _pump()
    assert found and found[0] is not None, "no Paste in the right-click menu"


def test_paste_with_the_default_puts_a_picture_in_the_middle_of_the_view(win, monkeypatch):
    from ctgedit.ui.dialog import picture_import as PI

    # (where it lands, not the options: OK in the options window)
    monkeypatch.setattr(PI.PictureImportDialog, "exec", lambda self: QtWidgets.QDialog.Accepted)
    w, v = win, win.view
    img = QtGui.QImage(30, 20, QtGui.QImage.Format_RGB32)
    img.fill(QtGui.QColor(30, 30, 200))
    QtWidgets.QApplication.clipboard().setImage(img)
    _menu_paste(w, (60, 60))
    (p,) = w._sel
    c = v.mapToScene(v.viewport().rect().center())
    l, t, r, b = _box(w, p)
    assert abs((l + r) / 2 - c.x()) <= 2 and abs((t + b) / 2 - c.y()) <= 2


# ------------------------------------------------------------------------- Align to
def test_align_to_the_selection_the_last_object_or_the_page(win):
    w, v = win, win.view
    doc = w.doc
    a = _rect(w, 100, 100, 140, 130)
    b = _rect(w, 200, 150, 260, 190)
    c = _rect(w, 300, 120, 320, 140)

    def select_last_b():
        v.select_units([[a], [c], [b]], reveal=False)
        _pump(1)
        assert sorted(w._sel) == sorted([a, b, c]) and v.key_root() == b

    align_left, align_right = w.align_actions[0], w.align_actions[2]
    select_last_b()
    align_left.trigger()
    assert [_box(w, i)[0] for i in (a, b, c)] == [100, 100, 100]  # the selection box
    w.act_undo.trigger()
    w._align_to_chosen("last")
    select_last_b()
    align_left.trigger()
    assert [_box(w, i)[0] for i in (a, b, c)] == [200, 200, 200]  # B stays
    assert _box(w, b)[:2] == (200, 150)
    # the Align window says so and aligns the same way
    w.act_undo.trigger()
    select_last_b()
    w.act_align_dialog.trigger()
    dlg = w._dialogs["align"]
    assert dlg.reference() == "last"
    assert "the object selected last" in dlg._groups["h"].buttons()[2].toolTip()
    dlg.set_choice(horizontal="right")
    dlg._apply()
    assert [_box(w, i)[2] for i in (a, b, c)] == [260, 260, 260]
    dlg.reject()
    # the page: one object is enough
    w._align_to_chosen("page")
    w._set_selection([a])
    assert align_right.isEnabled() and w.act_align_dialog.isEnabled()
    align_right.trigger()
    width = doc.page.appearance.width or doc.parsed.page.page_width
    assert _box(w, a)[2] == width
    # the default keeps one object greyed out
    w._align_to_chosen("selection")
    w._set_selection([a])
    assert not align_right.isEnabled() and not w.act_align_dialog.isEnabled()


# --------------------------------------------------------------------------- safety
def _old_backups(root, ages_days, tag="a"):
    from ctgedit.infra import backups

    now = time.time()
    for n, age in enumerate(ages_days):
        folder = os.path.join(root, "update-pages-old-%s%02d" % (tag, n))
        os.makedirs(folder)
        with open(os.path.join(folder, backups.MANIFEST), "w", encoding="utf-8") as fh:
            json.dump(
                {"kind": "update-pages", "created": now - age * 86400.0, "entries": [{"page": "P%d" % n}]}, fh
            )


def test_the_backups_kept(win, fx_install, tmp_path):
    """Delete Page's backup prunes the folder, each kind on its own: the newest 10, none
    older than 30 days (the newest 3 always) by default; Settings changes the
    number."""
    from ctgedit.infra import backups
    from ctgedit.io import updatepages

    root = backups.backups_root()
    _old_backups(root, [3 * (k + 1) for k in range(12)])  # 3 to 36 days old
    page = tmp_path / "Gone.ctg"
    shutil.copy2(fx_install.page(SMALL_PAGE), page)
    assert updatepages.backup_page_for_delete(str(page))
    assert len(backups.list_backups()) == 10  # the default
    _apply_setting(win, "opt/backup_keep", 20)
    assert (backups.KEEP, backups.MAX_AGE_DAYS) == (20, 30.0)
    _old_backups(root, [40, 50, 60], tag="b")
    assert updatepages.backup_page_for_delete(str(page))
    ages = sorted((time.time() - b.created) / 86400.0 for b in backups.list_backups())
    assert ages[-1] < 30.0  # (the old ones went)
    for _k in range(2):
        assert updatepages.backup_page_for_delete(str(page))
    _apply_setting(win, "opt/backup_keep", 3)
    assert updatepages.backup_page_for_delete(str(page))
    kinds = sorted(b.kind for b in backups.list_backups())
    assert kinds == ["delete-page"] * 3 + ["update-pages"] * 3


def test_align_greyed_out_says_what_it_needs(win):
    from ctgedit.ui.dialog import palette
    from ctgedit.ui.style import tips

    w = win
    w._set_selection([])
    left, dlg = w.align_actions[0], w.act_align_dialog
    assert not left.isEnabled() and not dlg.isEnabled()
    for a in (left, dlg):
        assert tips.needs(a) == "Select two or more objects."
    assert palette.needs_text(w, left, "align.left") == "Select two or more objects first."
    assert palette.needs_text(w, dlg, "act_align_dialog") == "Select two or more objects first."
    w._align_to_chosen("page")
    assert not left.isEnabled() and not dlg.isEnabled()
    for a in (left, dlg):
        assert tips.needs(a) == "Select an object."
    assert palette.needs_text(w, left, "align.left") == "Select an object first."
    assert palette.needs_text(w, dlg, "act_align_dialog") == "Select an object first."
    w._align_to_chosen("selection")
    assert tips.needs(left) == "Select two or more objects."
    assert palette.needs_text(w, dlg, "act_align_dialog") == "Select two or more objects first."


def test_the_design_keymap_says_what_shift_does():
    from ctgedit.ui.prefs import keymap

    text = keymap.presets()["design"]["description"]
    assert "10 steps" in text and "proportions" in text
