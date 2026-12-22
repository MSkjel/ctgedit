"""One budget for every job's helper processes (Settings > Jobs > Helper
processes): what Automatic gives, a page job's share, the open tabs' extra helpers."""

import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _setup(monkeypatch, cpus=8, free=10000, running=0, tabs=0):
    from ctgedit.infra import workers
    from ctgedit.ui.jobs import helper_budget as HB

    monkeypatch.setattr(workers, "free_memory_mb", lambda: free)
    monkeypatch.setattr(os, "cpu_count", lambda: cpus)
    monkeypatch.setattr(workers, "running_count", lambda: running)
    monkeypatch.setattr(HB, "_tabs_working", lambda: tabs)
    return HB


def test_automatic_takes_the_processors_and_the_memory(monkeypatch):
    from ctgedit.ui.prefs import settings as S

    S.app_settings().setValue("opt/helper_processes", 0)
    _setup(monkeypatch, cpus=8, free=10000)
    assert S.helper_limit() == 4  # half the processors, at most 4
    _setup(monkeypatch, cpus=6, free=None)
    assert S.helper_limit() == 3
    _setup(monkeypatch, cpus=2, free=None)
    assert S.helper_limit() == 1


def test_no_more_helpers_start_than_free_memory_holds(monkeypatch):
    from ctgedit.ui.prefs import settings as S

    for count in (0, 16):  # (Automatic, and a count set)
        S.app_settings().setValue("opt/helper_processes", count)
        for kind, mb in S.HELPER_MB.items():
            HB = _setup(monkeypatch, cpus=8, free=3 * mb - 1)
            assert HB.parts_for(1000, kind) == HB.room(kind) == 2, kind
            HB = _setup(monkeypatch, cpus=8, free=100)
            assert HB.parts_for(1000, kind) == 1 and HB.room(kind) == 0  # (always one)
        # the running helpers have their memory: it is not counted twice
        HB = _setup(monkeypatch, cpus=8, free=2 * S.HELPER_MB["check"], running=2)
        assert HB.parts_for(1000, "check") == 2
    # a helper of Check Project has a simulator beside it
    assert S.HELPER_MB["check"] > S.HELPER_MB["find"]


def test_a_count_set_is_the_limit(monkeypatch):
    from ctgedit.ui.prefs import settings as S

    S.app_settings().setValue("opt/helper_processes", 16)
    _setup(monkeypatch, cpus=2, free=400)
    assert S.helper_limit() == 16
    S.app_settings().setValue("opt/helper_processes", 99)
    assert S.helper_processes() == 16  # (the range)
    S.app_settings().setValue("opt/helper_processes", "garbled")
    assert S.helper_processes() == 0  # (Automatic)


def test_a_page_job_gets_a_helper_for_each_few_pages(monkeypatch):
    from ctgedit.ui.prefs import settings as S

    st = S.app_settings()
    st.setValue("opt/helper_processes", 16)
    HB = _setup(monkeypatch)
    assert HB.parts_for(1000, "find") == 16
    assert HB.parts_for(20, "find") == 2  # (8 pages a helper at least)
    assert HB.parts_for(7, "find") == 1 and HB.parts_for(0, "find") == 1
    st.setValue("opt/pages_per_helper", 2)
    assert HB.parts_for(20, "find") == 10


def test_the_helpers_of_every_job_share_the_budget(monkeypatch):
    from ctgedit.ui.prefs import settings as S

    S.app_settings().setValue("opt/helper_processes", 4)
    HB = _setup(monkeypatch, running=1, tabs=1)
    assert HB.in_use() == 2 and HB.room("find") == 2
    assert HB.parts_for(1000, "find") == 2  # (two others work already)
    assert HB.tab_may_add()
    HB = _setup(monkeypatch, running=3, tabs=1)
    assert HB.parts_for(1000, "find") == 1  # (always one: a job never waits for another)
    assert not HB.tab_may_add()  # (a tab has its window's own helper still)


def test_a_window_pool_counts_its_working_helpers(monkeypatch):
    from PySide6 import QtWidgets

    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from ctgedit.ui.jobs import genie_jobs as GJ, helper_budget as HB

    pool = GJ.GenieJobs()
    try:
        assert pool in set(HB._POOLS)
        assert pool.working() == 0
        busy = GJ.WarmWorker()
        pool.extra.append(busy)
        monkeypatch.setattr(pool, "_load", lambda w: [object()] if w is busy else [])
        assert pool.working() == 1
    finally:
        pool.shutdown()


def test_the_chains_closed_pages_shared_between_helpers(fx_install, tmp_path, monkeypatch):
    """The update after a genie save shares its closed pages between helpers as Update Pages
    does (genie_worker.pages_in_parts): each page to the helper that claims it, and the
    report holds them all, as one helper's would."""
    import shutil
    import types

    from ctgedit.infra import workers
    from ctgedit.io.project import Project
    from ctgedit.workers import genie_worker as GW

    main = fx_install.project("FxMain")
    pages = [fx_install.page("FxGenies")]
    for n in ("FxCopyA", "FxCopyB", "FxCopyC"):
        shutil.copy(fx_install.page("FxGenies"), os.path.join(main, n + ".ctg"))
        assert Project(main).add_page_record(n)
        pages.append(os.path.join(main, n + ".ctg"))
    started = []

    def start(cmd, **_k):
        # (the other helper, run here and first: it claims every page before this one looks)
        started.append(cmd)
        assert GW.users_main(cmd[-2:]) == 0
        return types.SimpleNamespace(wait=lambda *a: 0, poll=lambda: 0, kill=lambda: None)

    monkeypatch.setattr(workers, "start", start)
    prog = str(tmp_path / "chain.progress")
    stopped: list = []
    progress, skip_now = GW._progress_and_skip(prog, "", "", stopped, phase="pages")
    rep = GW.pages_in_parts(
        pages, 2, progress=progress, skip_now=skip_now, work=prog, records=prog + GW.RECORDS_SUFFIX
    )
    assert len(started) == 1
    assert sorted(r["name"] for r in rep.records) == ["FxCopyA", "FxCopyB", "FxCopyC", "FxGenies"]
    assert not rep.failed and rep.not_checked == 0
    # (the other helper's records are in its own file beside the chain's, read with it)
    own, other = GW.records_files(prog)
    assert len(open(other).read().splitlines()) == 4
    assert not os.path.exists(own) or not open(own).read().strip()
    assert len(GW._chain_records(prog)) == 4
    assert not os.path.isdir(prog + ".claims")


def test_a_stop_reaches_the_other_helpers(fx_install, monkeypatch):
    """Update Users' pages step in the window shares its pages the same way; Stop there writes
    the stop file the other helpers read, and the run's files go at the end."""
    import types

    from ctgedit.infra import workers
    from ctgedit.workers import genie_worker as GW

    seen = {}

    def start(cmd, **_k):
        req = json.load(open(cmd[-2], encoding="utf-8"))
        seen.update(cancel=req["cancel_file"], skip=req["skip_file"], work=os.path.dirname(cmd[-2]))
        return types.SimpleNamespace(wait=lambda *a: 0, poll=lambda: 0, kill=lambda: None)

    monkeypatch.setattr(workers, "start", start)
    stopped = []

    def progress(i, n, name):
        stopped.append(os.path.exists(seen["cancel"]))
        return False  # (Stop)

    page = fx_install.page("FxGenies")
    rep = GW.pages_in_parts([page], 2, progress=progress, skip_now=lambda p: True)
    assert rep.stopped
    assert not os.path.exists(seen["work"])  # (its own folder: gone)
