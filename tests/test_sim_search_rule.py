"""The Simulate lists search as every search box does (TextMatch)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_a_tag_matches_by_the_search_rule():
    from ctgedit.infra.textmatch import TextMatch
    from ctgedit.ui.simulate.sources import TagInfo, tag_matches

    t = TagInfo(name="Pump_1_Run", type="DIGITAL", equipment="Area.Pump1", item="Run", comment="Main pump")
    for text in ("pump_1", "digital", "area.pump1.run", "MAIN PUMP"):
        assert tag_matches(t, TextMatch(text)), text
    # '*' and '?' are plain characters, not wildcards
    assert not tag_matches(t, TextMatch("pump*run"))
    assert tag_matches(t, TextMatch("pump.*run", regex=True))


def test_the_simulator_gets_the_same_rule():
    """The simulator reads '*' and '?' in a plain filter as wildcards: a plain text with one
    goes as the regular expression of that very text."""
    import re

    from ctgedit.ui.simulate.sources import engine_filter

    assert engine_filter("", False) == (None, False)
    assert engine_filter(" pump ", False) == ("pump", False)
    assert engine_filter("^p.*", True) == ("^p.*", True)
    flt, rx = engine_filter("a*b?", False)
    assert rx and re.search(flt, "xa*b?y") and not re.search(flt, "aXXb")
    # (it takes a plain filter as one part of the name: several words go as an expression too)
    flt, rx = engine_filter("run cv01", False)
    assert rx and re.search(flt, "cv01_run") and not re.search(flt, "cv01_stop")


def test_the_simulate_search_boxes_say_the_same():
    from qtkit import app as _app

    _app()
    from ctgedit.ui.simulate.alarm_panels import AlarmsPanel, EquipmentPanel
    from ctgedit.ui.simulate.panels import InputsPanel, OutputsPanel
    from ctgedit.ui.simulate.sources import TAG_SEARCH_TIP

    inputs = InputsPanel()
    assert inputs.search.placeholderText() == "Search tags"
    assert inputs.search.toolTip().startswith(TAG_SEARCH_TIP)
    assert AlarmsPanel().search.placeholderText() == "Search alarms"
    assert EquipmentPanel().search.placeholderText() == "Search equipment"
    out = OutputsPanel()
    assert out.search.placeholderText() == "Search the log"
    assert out.search.maximumWidth() > 10000  # (no fixed width)
