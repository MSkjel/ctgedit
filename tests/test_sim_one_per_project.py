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
        # turned on again in Settings: filled again, still without a step
        sim.set_trend_history(False)
        sim.set_trend_history(True)
        assert wait_for(lambda: len(engine.requests("fillTrendHistory")) == 2)
        assert not engine.requests('"step"')
    finally:
        sim.stop()
