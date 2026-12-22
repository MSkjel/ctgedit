"""Canvas and editing settings reach every place they should."""

from ctgedit.ui.main_window import MainWindow
import contextlib
import gc
import os
import shutil
import types

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

from PySide6 import QtCore, QtWidgets  # noqa: E402
from qtkit import app as _app

MB = 1024 * 1024


def _pump(n=3):
    for _ in range(n):
        QtWidgets.QApplication.processEvents()


@pytest.fixture
def view():
    _app()
    from ctgedit.ui.editor.canvas import CanvasView

    v = CanvasView()
    v.setScene(QtWidgets.QGraphicsScene(-2000, -2000, 4000, 4000, v))
    v.resize(500, 400)
    v.show()
    _pump()
    yield v
    v.close()
    v.deleteLater()


def _doc(fx_install, name="FxCopy.ctg"):
    from ctgedit.editing import EditableDocument

    dst = os.path.join(fx_install.project("FxMain"), name)
    shutil.copyfile(fx_install.page("FxShapes"), dst)
    return EditableDocument.open(str(dst))


# ------------------------------------------------------------------ Messages stay
def test_messages_stay_times_the_canvas_notes(view):
    """The arrow keys' readout, an Alt+click's note and flash, and the alignment lines after
    an arrow key stay 0.7, 1 or 1.6 times as long."""
    from ctgedit.ui.prefs.settings import app_settings

    st = app_settings()

    def times():
        view.show_key_pill("10, 20  (+1, 0)")
        view.flash_pill("2 of 5: Text", QtCore.QPoint(20, 20))
        view._flash_outline([0])
        # (an arrow-key burst whose box lines up with a target)
        view.scene()._items = {}
        view._smart_guides, view._moving = True, False
        view._nudge = {"guides": True, "off": QtCore.QPointF(0, 0)}
        view._sg_bbox = QtCore.QRectF(10, 10, 20, 20)
        view._sg_targets_x, view._sg_targets_y = [10.0], []
        view.flash_alignment_guides()
        view._nudge = None
        out = (
            view._key_pill_timer.interval(),
            view._flash_timer.interval(),
            view._flash_unit_timer.interval(),
            view._sg_flash.interval(),
        )
        view.hide_key_pill()
        for t in (view._flash_timer, view._flash_unit_timer, view._sg_flash):
            t.stop()
        return out

    assert times() == (800, 1500, 600, 900)
    st.setValue("ui/message_time", "long")
    assert times() == (1280, 2400, 960, 1440)
    st.setValue("ui/message_time", "short")
    assert times() == (560, 1050, 420, 630)


# ------------------------------------------------------------------ Text size
class _FarScene(QtWidgets.QGraphicsScene):
    """A scene whose page is out of view (the Page chip shows)."""

    def page_rect(self):
        return QtCore.QRectF(3000, 3000, 200, 100)


def test_text_size_sizes_the_canvas_readouts_and_the_page_chip(view, monkeypatch):
    from ctgedit.ui.style import theme

    view.setScene(_FarScene(-500, -500, 4000, 4000, view))
    view.centerOn(0, 0)
    _pump()

    def sizes():
        pill = view._pill_box(QtCore.QPoint(50, 50), "100, 200")
        chip = view.page_chip_rect()
        assert chip is not None
        return pill.height(), pill.width(), chip.height()

    monkeypatch.setitem(theme._state, "scale", 1.0)
    small = sizes()
    monkeypatch.setitem(theme._state, "scale", 1.5)
    big = sizes()
    assert all(b > s for b, s in zip(big, small)), (small, big)


# ------------------------------------------------------------------ the wheel
def test_a_notch_scrolls_the_lines_windows_says(view):
    """Shift + the wheel, a sideways wheel and a touchpad's notch scroll as many lines as
    the plain wheel does in Qt's own scroll (Windows' mouse setting)."""
    from ctgedit.ui.editor import viewnav

    hints = QtWidgets.QApplication.instance().styleHints()
    before = hints.wheelScrollLines()
    bar = view.horizontalScrollBar()
    try:
        hints.setWheelScrollLines(7)
        assert viewnav.wheel_lines() == 7
        assert viewnav.notch_px(120, bar) == 7 * max(1, bar.singleStep())
        dx, _dy = viewnav.wheel_scroll_px(view, 240, 0, "notch")
        assert dx == -14 * max(1, bar.singleStep())
        hints.setWheelScrollLines(1)
        assert viewnav.notch_px(120, bar) == 1 * max(1, bar.singleStep())
    finally:
        hints.setWheelScrollLines(before)


def test_a_notch_scrolls_a_screen_or_nothing_when_windows_says_so(view, monkeypatch):
    """Windows' 0 lines is no scroll (Qt's own plain-wheel scroll stays put too), and only
    'One screen at a time' (WHEEL_PAGESCROLL: below 0 as Qt reports it, or more than 100
    lines) scrolls a screen a notch."""
    from ctgedit.ui.editor import viewnav

    assert viewnav.wheel_lines(0) == 0
    assert viewnav.wheel_lines(5) == 5 and viewnav.wheel_lines(100) == 100
    assert viewnav.wheel_lines(-1) == viewnav.WHEEL_SCREEN
    assert viewnav.wheel_lines(0xFFFF) == viewnav.WHEEL_SCREEN
    bar = view.horizontalScrollBar()
    monkeypatch.setattr(viewnav, "wheel_lines", lambda: 0)
    assert viewnav.notch_px(120, bar) == 0
    assert viewnav.wheel_scroll_px(view, 240, 120, "notch") == (0, 0)
    monkeypatch.setattr(viewnav, "wheel_lines", lambda: viewnav.WHEEL_SCREEN)
    assert viewnav.notch_px(240, bar) == 2 * max(1, bar.pageStep())


# ------------------------------------------------------------------ the size of a click
def _click(view, tool):
    got = []
    view.drawCommitted.connect(lambda t, payload: got.append((t, payload)))
    view.set_tool(tool)
    view._draw_start = QtCore.QPointF(100, 100)
    view._commit_box_or_line(QtCore.QPointF(100, 100))
    return got[-1][1]["rect"] if got else None


def test_the_button_tools_style_holds_the_size_of_a_click(view):
    from ctgedit.ui.editor import draw_styles as DS

    assert _click(view, "button") == (100, 100, 210, 136)  # (the factory size)
    DS.set_click_size("button", 120, 40)
    assert DS.click_size("button") == (120, 40)
    assert _click(view, "button") == (100, 100, 220, 140)
    # the look is not the size: a style change keeps it, style_for never gives it
    DS.set_tool_field("button", "font_size", 12)
    assert DS.click_size("button") == (120, 40)
    assert "click_w" not in DS.style_for("button", "button") and DS.tool_style("button") == {"font_size": 12}
    DS.set_click_size("button", 5000, 0)
    assert DS.click_size("button") == (DS.CLICK_SIZE_RANGE[1], DS.CLICK_SIZE_RANGE[0])
    # Reset to the factory look: the factory size again
    DS.reset_tool("button")
    assert DS.click_size("button") == (110, 36) and DS.tool_style("button") == {}


def test_new_button_shows_the_size_of_a_click(fx_install):
    _app()
    from ctgedit.ui.editor import draw_styles as DS
    from ctgedit.ui.panels.properties import PropertyPanel

    doc = _doc(fx_install)
    panel = PropertyPanel()
    panel.resize(300, 900)
    panel.show()
    try:
        panel.set_target(doc, [])
        _pump()
        panel.set_tool("button")
        _pump()
        assert panel.section("New Button") is not None

        def field(key):
            return next(
                w for w in panel.widget().findChildren(QtWidgets.QWidget) if w.property("propKey") == key
            )

        w, h = field("click_w"), field("click_h")
        assert (w.value(), h.value()) == (110, 36)
        w.setValue(120)
        w.editingFinished.emit()
        _pump()
        field("click_h").setValue(40)
        field("click_h").editingFinished.emit()
        _pump()
        assert DS.click_size("button") == (120, 40)
        panel._reset_tool("button")
        _pump()
        assert DS.click_size("button") == (110, 36)
        # a text and a number are fitted to their text: no size of a click
        panel.set_tool("text")
        _pump()
        assert not any(
            x.property("propKey") == "click_w" for x in panel.widget().findChildren(QtWidgets.QWidget)
        )
    finally:
        panel.close()
        panel.deleteLater()


# ------------------------------------------------------------------ the typing preview
def test_a_new_text_is_typed_in_its_styles_font(view):
    from ctgedit.render.scene import font_px
    from ctgedit.ui.editor import draw_styles as DS

    view.set_tool("text")
    view._begin_placement(QtCore.QPointF(10, 10))
    f = view._inplace.font()
    assert f.family() == "Arial" and f.pixelSize() == font_px(14)  # (a click's text)
    view.finish_text_edit(False)
    DS.set_tool_style("text", {"font": "Verdana", "font_size": 20, "bold": True, "italic": True})
    view._begin_placement(QtCore.QPointF(10, 10), "A")
    f = view._inplace.font()
    assert f.family() == "Verdana" and f.pixelSize() == font_px(20)
    assert f.bold() and f.italic() and not f.underline()
    view.finish_text_edit(False)
    # Last used: the last text's look
    DS.set_mode("last")
    DS.set_last_field("text", "font_size", 9)
    assert view.new_text_font().pixelSize() == font_px(9)


# ------------------------------------------------------------------ the paste offset
def test_dropped_pictures_land_the_paste_offset_apart(monkeypatch):
    from ctgedit.ui.dialog import bitmap_import as BI

    monkeypatch.setattr(BI, "open_source", lambda p: p)
    monkeypatch.setattr(BI, "add_recent", lambda paths: None)
    placed = []

    class Doc:
        @contextlib.contextmanager
        def batch(self, label):
            yield

    class Bar:
        def showMessage(self, *a):  # noqa: N802
            pass

    class W:
        doc, PASTE_OFFSET = Doc(), 10

        def _pictures_from(self, sources, trigger, failed):
            return [types.SimpleNamespace(path="") for _s in sources]

        def _place_picture(self, pic, where):
            placed.append(where)
            return len(placed)

        def _refresh(self):
            pass

        def statusBar(self):  # noqa: N802
            return Bar()

    w = W()
    MainWindow._import_files(w, ["a.png", "b.png", "c.png"], at=(100, 100), trigger="drop")
    assert placed == [(100, 100), (110, 110), (120, 120)]


# ------------------------------------------------------------------ Undo memory
def test_undo_memory_caps_one_open_page(fx_install, monkeypatch):
    """With one page open the page keeps two thirds of the undo memory: 256 MB of 384 MB."""
    from ctgedit import editing

    assert editing.UNDO_BYTES_TOTAL == 384 * MB
    gc.collect()
    doc = _doc(fx_install)
    root = doc.page.roots()[0]

    def steps(n, size):
        for _k in range(n):
            doc.move_objects([root], 1, 0)
        for c in doc._undo:  # (each step as large as a big page's)
            c.nbytes = size
        doc.move_objects([root], 1, 0)  # (the newest step measures itself)

    monkeypatch.setattr(editing, "UNDO_BYTES_TOTAL", 4096 * MB)
    steps(20, 20 * MB)  # 400 MB of history: all kept
    assert len(doc._undo) == 21 and not getattr(doc, "undo_trimmed", 0)
    for c in doc._undo:
        c.nbytes = 0
    monkeypatch.setattr(editing, "UNDO_BYTES_TOTAL", 64 * MB)
    steps(10, 4 * MB)  # 31 steps of 4 MB: 10 fit in 42.7 MB
    assert len(doc._undo) == 11
    assert editing._undo_total(doc) <= 64 * MB * 2 // 3
    monkeypatch.setattr(editing, "UNDO_BYTES_TOTAL", 384 * MB)  # (the default)
    assert editing._undo_page_cap() == 256 * MB
    steps(20, 20 * MB)  # 31 steps of 20 MB: 12 fit in 256 MB
    assert len(doc._undo) == 13
    assert 240 * MB <= editing._undo_total(doc) <= 256 * MB
