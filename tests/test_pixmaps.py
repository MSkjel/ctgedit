"""The UI's pictures on a screen at 150 %: made at the screen's own pixels, never stretched."""

import json
import os
import subprocess
import sys

_PROBE = r"""
import json, types
from PySide6 import QtCore, QtGui, QtWidgets
app = QtWidgets.QApplication([])
out = {}

def note(name, pm):
    size = pm.deviceIndependentSize()
    out[name] = [pm.devicePixelRatio(), size.width(), size.height()]

def note_icon(name, icon, n):
    # (an icon of too few pixels gives them unstretched: a smaller ratio)
    pm = icon.pixmap(QtCore.QSize(n, n), 1.5)
    out[name] = [pm.width() / n, n, n]

big = QtGui.QImage(480, 360, QtGui.QImage.Format_RGB32)
big.fill(QtGui.QColor("red"))
bigpm = QtGui.QPixmap.fromImage(big)

from ctgedit.ui import colour_picker, pick_fields
from ctgedit.ui.browser import preview, thumbs
from ctgedit.ui.dialog import colour_dialogs
from ctgedit.ui.editor import canvas
from ctgedit.ui.objprops import expression, sheet
from ctgedit.ui.panels import changes_dock, library_panel, properties_parts
from ctgedit.ui.simulate import alarm_panels

note("swatch", colour_picker.swatch_pixmap(0xFF0000, None, 36, 16))
note("hatched", properties_parts.hatched_pixmap(40, 14))
note("template", pick_fields.thumbnail_pixmap(None, QtCore.QSize(120, 80)))
note("cursor", canvas._rotate_cursor().pixmap())
note("wheel", colour_dialogs.ColourWheel()._image())
note_icon("wizard", expression._wizard_icon(), 16)
note_icon("tab mark", sheet.check_icon(), 14)
note_icon("change", changes_dock.kind_icon("new"), 12)
note_icon("alarm", alarm_panels.badge("unack_on"), 12)

label = preview._ImageLabel()
label.resize(300, 200)
label.set_source(bigpm)
note("preview", label.pixmap())

buf = QtCore.QBuffer()
buf.open(QtCore.QIODevice.WriteOnly)
big.save(buf, "BMP")
summary = types.SimpleNamespace(thumb_bmp=bytes(buf.data()), without_thumbnail=lambda: summary)
thumbs.load_summary = lambda entry, want_thumbnail=True: summary
entry = types.SimpleNamespace(key="k", kind="symbol", library="Fx", name="a")
service = thumbs.ThumbnailService(threads=1)
service.request(entry)
service.wait_idle()
note("list card", service.pixmap(entry, "card"))
note("list row", service.pixmap(entry, "row"))
service.shutdown()

panel = library_panel.LibraryPanel()
panel._thumbs.pixmap = lambda e, which: bigpm
note("library card", panel.card_pixmap(entry, 96, 72))
note("library drag", panel.drag_pixmap(entry))
print("RESULT" + json.dumps(out), flush=True)
os._exit(0)
"""


def test_every_picture_is_made_at_the_screens_pixels(tmp_path):
    env = dict(os.environ, QT_SCALE_FACTOR="1.5")
    env.update(
        PYTHONPATH=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        CTG_SETTINGS_INI=str(tmp_path / "settings.ini"),
        CTG_DATA_DIR=str(tmp_path / "data"),
    )
    r = subprocess.run(
        [sys.executable, "-c", "import os\n" + _PROBE],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
        encoding="utf-8",
    )
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith("RESULT")]
    assert lines, r.stderr[-3000:]
    got = json.loads(lines[0][len("RESULT") :])
    soft = {name: v for name, v in got.items() if abs(v[0] - 1.5) > 0.05}
    assert not soft, soft
    # the sizes on the screen stay what the layout asked for
    assert got["swatch"][1:] == [36, 16] and got["template"][1:] == [120, 80]
    assert got["library card"][1:] == [96, 72]
    assert got["list card"][1] <= 168 and got["list card"][2] <= 104
    assert got["library drag"][1] < 64  # (a small card: the canvas shows the true size)
