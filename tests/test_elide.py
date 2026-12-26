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


def test_the_start_names_share():
    from ctgedit.ui.elide import shared_start

    assert shared_start(["FxPlant_Area_%d" % i for i in range(8)] + ["Other"]) == "FxPlant_Area_"
    assert shared_start(["FxPlant_Area_1", "FxPlant_Area_2"]) == "FxPlant_Area_"
    assert shared_start(["FxPlant.Area.P1", "FxPlant.Area.P2", "Home"]) == "FxPlant.Area."
    assert shared_start(["a", "b", "c", "d"]) == shared_start(["Mixing_L1", "Tanks", "Home"]) == ""
    assert shared_start(["Fx_1", "Fx_2"]) == ""  # (too short to be worth leaving out)
    assert shared_start([]) == shared_start(["FxPlant_Area_1"]) == ""


def test_a_name_keeps_the_part_that_tells_it_apart():
    """A short name stays whole; a long one loses as little of the shared start as it takes,
    then its middle."""
    _app()
    from ctgedit.ui.elide import fit_name, shared_start

    fm = QtGui.QFontMetrics(QtWidgets.QApplication.font())
    names = ["FxPlant_BottleWashers_Sterilising_120_%d" % k for k in range(701, 709)]
    start = shared_start(names)
    assert start == "FxPlant_BottleWashers_Sterilising_120_"
    full = fm.horizontalAdvance(names[0])
    assert fit_name(fm, names[0], full, start) == names[0]
    assert fit_name(fm, names[0], full - 1, start) == "…BottleWashers_Sterilising_120_701"
    w = fm.horizontalAdvance("…Sterilising_120_701")
    assert fit_name(fm, names[0], w, start) == "…Sterilising_120_701"
    for w in (full - 1, full // 2, full // 4):
        shown = [fit_name(fm, n, w, start) for n in names]
        assert len(set(shown)) == len(names) and max(map(fm.horizontalAdvance, shown)) <= w
        # (with nothing shared: both ends)
        cut = fit_name(fm, names[0], w)
        assert cut.startswith("Fx") and cut.endswith("1") and "…" in cut
    assert fit_name(fm, "Home", w, start) == "Home"


def test_a_list_of_names_cuts_them_the_same_way():
    app = _app()
    from ctgedit.ui.elide import NameDelegate

    view = QtWidgets.QTableWidget(3, 2)
    try:
        d = NameDelegate(view)
        view.setItemDelegate(d)
        d.set_names(0, ["FxPlant_Area_Pump_007_Running", "FxPlant_Area_P1", "Home"])
        for c in (0, 1):
            for r, name in enumerate(("FxPlant_Area_Pump_007_Running", "FxPlant_Area_P1", "Home")):
                view.setItem(r, c, QtWidgets.QTableWidgetItem(name))
            view.setColumnWidth(c, view.fontMetrics().horizontalAdvance("…Area_Pump_007_Running") + 12)
        view.show()
        app.processEvents()

        def shown(row, column):
            opt = QtWidgets.QStyleOptionViewItem()
            opt.initFrom(view)
            index = view.model().index(row, column)
            opt.widget, opt.rect = view, view.visualRect(index)
            d.initStyleOption(opt, index)
            return opt.text

        # (every row alike, a name that fits too)
        assert [shown(r, 0) for r in range(3)] == ["…Pump_007_Running", "…P1", "Home"]
        cut = shown(0, 1)
        assert cut.startswith("FxPlant") and cut.endswith("Running") and "…" in cut
        assert shown(1, 1) == "FxPlant_Area_P1"
        # (a column is measured by the whole names)
        whole = view.fontMetrics().horizontalAdvance("FxPlant_Area_Pump_007_Running")
        assert view.sizeHintForColumn(0) > whole > view.columnWidth(0)
        view.setColumnWidth(0, view.sizeHintForColumn(0))
        assert [shown(r, 0) for r in range(3)] == ["FxPlant_Area_Pump_007_Running", "FxPlant_Area_P1", "Home"]
    finally:
        view.close()
        view.deleteLater()
        app.processEvents()
