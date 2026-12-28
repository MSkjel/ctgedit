"""The Simulate window's status strip, and what the panels show first."""

import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import fake_ctsim as F  # noqa: E402
from ctgedit.sim import client as C  # noqa: E402
from qtkit import app as _app  # noqa: E402
from test_sim_engine_source import _rect_page, _sim, hub, page_file, servers, wait_for  # noqa: E402, F401
from test_sim_one_per_project import engine  # noqa: E402, F401

pytestmark = pytest.mark.skipif(os.name != "nt", reason="named pipes need Windows")


class _Win:
    """The Simulate window on one page of a fake simulator."""

    def __init__(self, hub, page_file, **kw):  # noqa: F811
        from ctgedit.ui.simulate.window import SimulateWindow

        self.srv = F.FakeServer(os.path.dirname(page_file), os.environ[C.SERVERS_ENV], pages=True, **kw)
        self.srv.start()
        self.win = SimulateWindow()
        self.win.resize(1300, 900)
        self.win.show()
        self.sim = _sim(hub, demo=False)
        self.sp = self.win.open_page(page_file, page=_rect_page(), sim=self.sim)
        assert self.wait(lambda: self.sim.page_active() and "Tank1.Level" in self.win.inputs._tags)

    def wait(self, cond, timeout=15.0):
        return wait_for(lambda: (self.win.tick(), cond())[1], timeout=timeout, pump=_app().processEvents)

    def groups(self):
        """The Inputs list: [(group title or None, [its tags])] in order."""
        root, out = self.win.inputs.model.invisibleRootItem(), []
        for r in range(root.rowCount()):
            it = root.child(r, 0)
            if it.hasChildren():
                out.append((it.text(), [it.child(k, 0).text() for k in range(it.rowCount())]))
            else:
                out.append((None, [it.text()]))
        return out

    def close(self):
        self.win.close()
        self.win.deleteLater()
        self.srv.stop()
        _app().processEvents()


@pytest.fixture
def sim_win(servers, hub, page_file):  # noqa: F811
    _app()
    w = _Win(hub, page_file)
    yield w
    w.close()


# -- the state ----------------------------------------------------------------------------
def test_a_simulator_that_does_not_answer_is_not_shown_as_running(sim_win):
    w = sim_win
    w.win.strip.act_run.trigger()
    assert w.wait(lambda: w.sim.clock_state().running and w.sim.clock_state().time > 0)
    w.srv.frozen = True
    assert w.wait(lambda: w.win.strip.state.text().startswith("Not answering for"), timeout=8)
    stood = w.sim.clock_state().time
    w.wait(lambda: False, timeout=1.0)
    assert w.sim.clock_state().time == stood  # (no time is made up)
    assert w.win.strip.banner.isVisibleTo(w.win) and w.win.strip.act_restart.isVisible()
    w.srv.frozen = False
    assert w.wait(lambda: not w.win.strip.state.text().startswith("Not answering"), timeout=8)


def test_the_speed_reached_shows_when_it_is_less_than_asked(sim_win):
    w = sim_win
    w.srv.reached = 4.2
    w.win.strip.speed.setCurrentIndex(w.win.strip.speed.findData(10.0))
    w.win.strip.act_run.trigger()
    assert w.wait(lambda: "4.2" in w.win.strip.reached.text() and w.win.strip.reached.isVisibleTo(w.win))
    w.srv.reached = 10.0
    assert w.wait(lambda: not w.win.strip.reached.isVisibleTo(w.win))


def test_the_page_of_a_simulator_that_crashed_keeps_its_last_values(sim_win):
    w = sim_win
    assert w.wait(lambda: w.sp.scene.sim_states().get(11) is not None)
    was = w.sp.scene.sim_states()[11]
    w.srv.crash()
    assert w.wait(lambda: w.sim.ended)
    assert w.win.strip.state.text().startswith("Stopped at")
    assert "last values" in w.win.strip.banner.text()
    assert "as it is saved" not in w.win.strip.banner.text()
    assert w.sp.scene.sim_states()[11] == was and w.sp.canvas.dimmed


def test_restart_starts_a_new_simulation_with_the_projects_tags(engine, fx_install):  # noqa: F811
    """The tag tables changed: a notice says so, and Restart runs the project as it is now."""
    from ctgedit.ui.simulate.window import SimulateWindow

    folder = fx_install.project("FxDemo")
    win = SimulateWindow()
    win.show()
    sim = _sim(C.HUB, demo=False)

    def wait(cond, timeout=30.0):
        return wait_for(lambda: (win.tick(), cond())[1], timeout=timeout, pump=_app().processEvents)

    try:
        win.open_page(os.path.join(folder, "Overview.ctg"), page=_rect_page(), sim=sim)
        assert wait(lambda: sim.page_active() and win.strip.act_restart.isEnabled())
        assert not win.tags_row.isVisibleTo(win)
        first = sim.session.server.pid
        time.sleep(0.05)
        table = os.path.join(folder, "variable.DBF")
        with open(table, "ab") as fh:
            fh.write(b"\x1a")
        assert wait(lambda: win.tags_row.isVisibleTo(win))
        win.strip.act_restart.trigger()
        assert wait(lambda: sim.page_active() and sim.session.server.pid != first)
        assert not win.tags_row.isVisibleTo(win) and not engine[0].running()
        # it dies: the status holds its exit code
        engine[-1].proc.kill()
        assert wait(lambda: sim.ended and "ended by itself" in win.strip.banner.text())
        assert "exit code" in sim.status().detail
        win.strip.act_restart.trigger()
        assert wait(lambda: sim.page_active())
        # Stop ends it and leaves the page as it is
        win.strip.act_stop.trigger()
        assert wait(lambda: sim.ended and not engine[-1].running())
        assert win.strip.act_restart.isEnabled() and not win.strip.act_stop.isEnabled()
    finally:
        win.close()
        win.deleteLater()


# -- the user's value against Cicode's --------------------------------------------------------
def test_a_value_cicode_writes_over_can_be_held(sim_win):
    w = sim_win
    inp = w.win.inputs
    assert w.wait(lambda: inp.select_tag("Pump1.Run"))
    w.sim.set_tag("Pump1.Run", 0)
    tag = w.srv.by_name["pump1.run"]
    assert w.wait(lambda: tag["value"] == 0 and "pump1.run" in {n for c in w.srv.conns for n in c.subscribed})
    assert not inp.overwritten.isVisibleTo(inp)
    tag["value"] = 1  # (Cicode's write)
    w.srv._tag_changed(tag)
    assert w.wait(lambda: inp.overwritten.isVisibleTo(inp))
    assert "Cicode wrote 1 over your 0" in inp.overwritten.text()
    inp.overwritten.linkActivated.emit("hold")
    assert w.wait(lambda: "pump1.run" in w.srv.locked and tag["value"] == 0)
    assert w.wait(lambda: not inp.overwritten.isVisibleTo(inp) and inp.hold.isChecked())
    # it is counted in the strip, listed first, and let go there
    assert w.wait(lambda: w.win.strip.held.isVisibleTo(w.win)) and "1" in w.win.strip.held.text()
    assert w.groups()[0] == ("Held at your value", ["Pump1.Run"])
    w.win.strip.held_menu.aboutToShow.emit()
    assert [a.text() for a in w.win.strip.held_menu.actions() if a.text()][0] == "Release Pump1.Run"
    w.win._release_held(None)
    assert w.wait(lambda: "pump1.run" not in w.srv.locked and not w.win.strip.held.isVisibleTo(w.win))
    assert w.groups()[0][0] != "Held at your value"


# -- the panels -------------------------------------------------------------------------------
def test_a_clicked_object_lists_its_tags_first(sim_win):
    from ctgedit.ui.simulate.sources import InputEvent

    w = sim_win
    assert w.wait(lambda: len(w.win.inputs._tags) >= 3)
    w.sp.canvas.inputEvent.emit(InputEvent("down", an=11, ans=(11,), x=120, y=120))
    title, tags = w.groups()[0]
    assert title == "Object AN 11" and sorted(tags) == ["Pump1.Run", "Tank1.Level"]
    # the first of them is ready for a value, also after another row was chosen
    inp = w.win.inputs
    assert inp.selected_tag().name == tags[0] and inp.tag_name.text() == tags[0]
    assert inp.select_tag(tags[1])
    w.sp.canvas.inputEvent.emit(InputEvent("down", an=11, ans=(11,), x=120, y=120))
    assert inp.selected_tag().name == tags[0]
    # each tag has one row
    names = [n for _t, rows in w.groups() for n in rows]
    assert len(names) == len(set(names))
    # a click beside the objects: the plain list again
    w.sp.canvas.inputEvent.emit(InputEvent("down", x=5, y=5))
    assert not [t for t, _r in w.groups() if t and t.startswith("Object AN")]


def test_the_log_has_room_for_five_lines_at_its_default_height(sim_win):
    w = sim_win
    log = w.win.outputs.log
    row = log.fontMetrics().lineSpacing() + 6
    assert log.viewport().height() >= 5 * row
    # the tabs share the row of the log's own controls
    out = w.win.outputs
    a = out.tabs.mapTo(out, out.tabs.rect().center()).y()
    b = out.severity_buttons["error"]
    assert abs(a - b.mapTo(out, b.rect().center()).y()) < b.height()


def test_the_page_the_simulation_went_to_follows_the_editor(sim_win, monkeypatch, fx_page):
    """The edits of a page reach the simulation after its Cicode went there, not only those of
    the page it was started with."""
    import shutil

    from ctgedit.ui.simulate import live_reload as L

    w = sim_win

    class _Doc:
        dirty = False
        page = parsed = None
        change_serial = 0

    doc = _Doc()
    other = os.path.join(os.path.dirname(w.sp.page_path), "Overview.ctg")
    shutil.copyfile(fx_page("FxThumb"), other)
    for name in ("editor_document", "editor_documents"):
        many = name.endswith("s")
        monkeypatch.setattr(
            L,
            name,
            lambda path, many=many: (
                ([doc] if many else doc) if "Overview" in path else ([] if many else None)
            ),
        )
    w.srv.paths["overview"] = other
    n = w.sim.window
    on = w.sim._event_listener(w.sim._gen)
    row = {"window": n, "page": "Mixer", "parent": -1, "path": w.sp.page_path, "hasModel": True}
    on("ctsim/windowsChanged", {"windows": [row]})
    w.srv.windows[n] = "Overview"
    on("ctsim/pageChanged", {"window": n, "page": "Overview", "objects": []})
    assert w.wait(lambda: w.sp.title() == "Overview")
    assert w.wait(lambda: w.sp.doc is doc, timeout=5)


def test_a_simulator_built_from_older_source_is_named(tmp_path):
    from ctgedit.ui.simulate.sources import ClockState, SimStatus
    from ctgedit.ui.simulate.strip import Shown, state_of

    source = tmp_path / "engine"
    (source / "bin").mkdir(parents=True)
    exe = source / "bin" / "ctsim.cmd"
    exe.write_text('@echo {"name":"cicode-sim","current":false}\n', encoding="ascii")
    assert C.engine_outdated(str(exe)) is False  # an installed one: no source beside it
    (source / "CicodeSim.sln").write_text("", encoding="ascii")
    assert C.engine_outdated(str(exe)) is True
    exe.write_text('@echo {"name":"cicode-sim","current":true}\n', encoding="ascii")
    assert C.engine_outdated(str(exe)) is False
    # the strip: it runs, and one line says what to do
    x = Shown(
        status=SimStatus("Running", connected=True),
        clock=ClockState(running=True, time=2.0),
        outdated="The simulator is older than its source. Build it.",
    )
    assert state_of(x) == ("Running  2.0 s", "The simulator is older than its source. Build it.", "warn")
