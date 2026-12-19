"""Text is cut with an ellipsis only when it does not fit (ui/elide.py)."""

import os
import pathlib
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1] / "ctgedit" / "ui"


def _app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_a_text_given_its_own_width_is_not_cut():
    _app()
    from ctgedit.ui.elide import elided

    for pt in (8.25, 9.0, 9.75, 10.5):
        f = QtGui.QFont()
        f.setPointSizeF(pt)
        fm = QtGui.QFontMetrics(f)
        for name in ("ExampleSA", "Kult_Include_Something", "Tab_Style_Include"):
            assert elided(fm, name, QtCore.Qt.ElideMiddle, fm.horizontalAdvance(name)) == name
            cut = elided(fm, name, QtCore.Qt.ElideMiddle, fm.horizontalAdvance(name) // 2)
            assert cut != name and "…" in cut


def test_the_ui_cuts_text_through_the_helper_only():
    """QFontMetrics.elidedText cuts a text given its own width at a display scale over
    100 %: every caller goes through ui/elide.elided."""
    bad = []
    for p in ROOT.rglob("*.py"):
        if p.name == "elide.py" and p.parent == ROOT:
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\.elidedText\(", line):
                bad.append("%s:%d" % (p.relative_to(ROOT.parent), n))
    assert not bad, "use ui/elide.elided: " + ", ".join(bad)
