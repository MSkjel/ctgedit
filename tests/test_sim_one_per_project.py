"""One simulation per compiled project; the checks run in a simulator of their own."""

import json
import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from ctgedit.sim import client as C  # noqa: E402
from ctgedit.ui import expression_check as EC  # noqa: E402
from qtkit import app as _app  # noqa: E402
from test_sim_engine_source import _rect_page, _sim, wait_for  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt", reason="named pipes need Windows")

FAKE = os.path.join(HERE, "fake_ctsim.py")
PY = getattr(sys, "_base_executable", "") or sys.executable


class _Started(list):
    """The servers started, and what they were asked."""

    record = ""

    def requests(self, command):
        with open(self.record, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh]
        return [r for r in rows if command in json.dumps(r)]


@pytest.fixture
def engine(tmp_path, monkeypatch):
    """Every simulator this process starts is the fake one; its requests are recorded."""
    monkeypatch.setenv(C.SERVERS_ENV, str(tmp_path / "servers"))
    monkeypatch.delenv(C.DISABLE_ENV, raising=False)
    record = str(tmp_path / "requests.jsonl")
    argv = [PY, FAKE, "--pages", "--record", record, "--trend", "11=Tank1.Level"]
    loc = C.EngineLocation(FAKE, "test", argv=argv)
    monkeypatch.setattr(C, "find_engine", lambda setting=None: loc)
    started = _Started()
    start = C.StartedServer.start.__func__

    def note(cls, *a, **kw):
        srv = start(cls, *a, **kw)
        started.append(srv)
        return srv

    monkeypatch.setattr(C.StartedServer, "start", classmethod(note))
    from ctgedit.io import tagscope as TS

    _app()
    for name in ("FxMain", "FxLib"):
        TS.choose_root(name, "FxOther")  # (it compiles both)
    started.record = record
    yield started
    TS.clear()
    EC.shutdown_all()
    EC._CHECKERS.clear()
    C.HUB.shutdown()
    for srv in started:
        srv.stop(timeout=3, grace=0)


def _check(folder, text="1+1"):
    got = []
    EC.checker_for(folder).check(text, "expression", got.append)
    assert wait_for(lambda: got, timeout=30, pump=_app().processEvents)
    return got[0]


def _live(folder, page):
    sim = _sim(C.HUB, demo=False)
    sim.start(os.path.join(folder, page + ".ctg"), _rect_page())
    assert wait_for(lambda: sim.page_active(), timeout=30), sim.status()
    return sim


def test_simulate_after_a_field_check_starts_its_own_simulation(engine, fx_install):
    folder = fx_install.project("FxDemo")
    _check(folder)
    sim = _live(folder, "Overview")
    try:
        assert not sim.session.attached
        assert len({s.pid for s in engine}) == 2
    finally:
        sim.stop()


def test_a_field_check_never_joins_the_simulation(engine, fx_install):
    folder = fx_install.project("FxMain")
    sim = _live(folder, "FxMain")
    try:
        _check(folder)
        assert len({s.pid for s in engine}) == 2
    finally:
        sim.stop()


def test_the_projects_of_one_compiled_project_share_a_checker(engine, fx_install):
    _check(fx_install.project("FxMain"))
    _check(fx_install.project("FxLib"))
    assert len(engine) == 1


def test_the_projects_of_one_compiled_project_share_a_simulation(engine, fx_install):
    a = _live(fx_install.project("FxMain"), "FxMain")
    b = _live(fx_install.project("FxLib"), "FxLib")
    try:
        assert a.session is b.session
        assert len(engine) == 1
    finally:
        a.stop()
        b.stop()


def test_the_simulation_ends_with_its_last_page(engine, fx_install):
    sim = _live(fx_install.project("FxMain"), "FxMain")
    srv = sim.session.server
    sim.stop()
    t0 = time.monotonic()
    assert wait_for(lambda: not srv.running(), timeout=5), "still running after %.1f s" % (
        time.monotonic() - t0
    )


def test_a_page_with_trends_never_moves_the_clock(engine, fx_install):
    """The trends' history is filled in the simulator: time stays the user's."""
    sim = _live(fx_install.project("FxDemo"), "Overview")
    try:
        wait_for(lambda: engine.requests("fillTrendHistory"), timeout=5)
        assert not engine.requests('"step"') and sim.clock_state().time < 5.0
        assert len(engine.requests("fillTrendHistory")) == 1
    finally:
        sim.stop()


@pytest.fixture
def shown(engine, fx_install, monkeypatch):
    """The Properties panel, and five objects with a 'Hidden when' that does not compile."""
    from ctgedit.editing import EditableDocument
    from ctgedit.ui.objprops import checked_field
    from ctgedit.ui.panels.properties import PropertyPanel

    monkeypatch.setattr(checked_field, "CHECK_PAUSE_MS", 1)
    doc = EditableDocument.open(fx_install.page("FxShapes"))
    five = [doc.create_object("rectangle", (20 * k, 20, 20 * k + 10, 40), None) for k in range(5)]
    for i in five:
        doc.ensure_property(i, "VISIBLE", "bad + %d" % i)
    panel = PropertyPanel()
    panel.resize(300, 900)
    panel.show()
    yield doc, five, panel
    panel.deleteLater()
    _app().processEvents()


def _field(panel):
    from ctgedit.ui.objprops.expression import ExpressionField

    return next(f for f in panel.widget().findChildren(ExpressionField) if f.text().startswith("bad"))


def _pump(ms):
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        _app().processEvents()


def test_a_click_on_an_object_starts_no_simulator_and_a_sheet_starts_one(engine, shown):
    from ctgedit.ui.objprops.sheet import ObjectPropertiesDialog, sheet_target

    doc, five, panel = shown
    for i in five:
        panel.set_target(doc, [i])
        _pump(60)
        assert _field(panel).isVisible() and _field(panel).check_result() is None
    assert len(engine) == 0
    dlg = ObjectPropertiesDialog(doc, five[0])
    try:
        dlg.show()
        dlg.show_page(sheet_target("visibility", "VISIBLE"))
        # (the field the panel shows waited for it)
        assert wait_for(lambda: _field(panel).check_result(), timeout=30, pump=_app().processEvents)
        assert _field(panel).advice_text().startswith("Syntax error") and len(engine) == 1
        # it runs now: the next object is checked, and nothing more is started
        panel.set_target(doc, [five[1]])
        assert wait_for(lambda: _field(panel).check_result(), timeout=30, pump=_app().processEvents)
        assert len(engine) == 1
    finally:
        dlg.reject()
        dlg.deleteLater()


def test_a_field_only_shown_is_checked_by_the_simulation_that_runs(engine, fx_install, shown):
    doc, five, panel = shown
    panel.set_target(doc, [five[0]])
    _pump(60)
    sim = _live(fx_install.project("FxMain"), "FxMain")
    try:
        assert wait_for(lambda: _field(panel).check_result(), timeout=30, pump=_app().processEvents)
        assert len(engine) == 1
    finally:
        sim.stop()


def test_typing_in_the_panel_starts_a_simulator(engine, shown):
    doc, five, panel = shown
    panel.set_target(doc, [five[0]])
    _field(panel).insert("bad ")
    assert wait_for(lambda: _field(panel).check_result(), timeout=30, pump=_app().processEvents)
    assert len(engine) == 1
