"""A shared install (CTG_SCADA_SHARE): another computer's install through a file share."""

from __future__ import annotations

import datetime
import os
import struct

import pytest

import hermetic
from ctgedit.format.dbf import Dbf
from ctgedit.infra import install

#: the server's own install folder, as its files name it
SERVER = r"C:\ProgramData\AVEVA Plant SCADA 2099 Server"


def _write_dbf(path, fields, rows):
    desc = b"".join(
        n.encode("ascii").ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([ln]) + b"\0" * 15 for n, ln in fields
    )
    hlen = 32 + len(desc) + 1
    rlen = 1 + sum(ln for _n, ln in fields)
    d = datetime.date.today()
    head = struct.pack("<BBBBIHH20x", 3, d.year - 1900, d.month, d.day, 0, hlen, rlen)
    with open(path, "wb") as fh:
        fh.write(head + desc + b"\x0d" + b"\x1a")
    with Dbf(path) as t:
        t.append([t.encode(r) for r in rows])


def _project(folder, includes=()):
    os.makedirs(folder, exist_ok=True)
    _write_dbf(os.path.join(folder, "pages.DBF"), [("NAME", 64)], [])
    if includes:
        _write_dbf(os.path.join(folder, "include.dbf"), [("NAME", 64)], [{"NAME": n} for n in includes])
    with open(os.path.join(folder, "Main.ctg"), "wb") as fh:
        fh.write(b"")


@pytest.fixture
def share(tmp_path, monkeypatch):
    """A share holding Config and User of a server install; one project, Away, lives in
    another folder of the share (registered by a path outside the server's install folder)."""
    root = tmp_path / "server_share"
    away = tmp_path / "projects_share" / "Away"
    user = root / "User"
    (root / "Config").mkdir(parents=True)
    user.mkdir()
    (root / "Config" / "citect.ini").write_text(
        "[CtEdit]\nUSER=%s\\User\nRun=%s\\User\\Plant\n[Animator]\nFastDisplay=1\n" % (SERVER, SERVER),
        encoding="cp1252",
    )
    _project(str(user / "Plant"), includes=["Lib"])
    _project(str(user / "Lib"))
    _project(str(user / "Include"))
    _project(str(away), includes=["Lib"])
    _write_dbf(
        str(user / "MASTER.DBF"),
        [("NAME", 64), ("PATH", 254)],
        [
            {"NAME": "Plant", "PATH": SERVER + r"\User\Plant"},
            {"NAME": "Lib", "PATH": SERVER + r"\User\Lib"},
            {"NAME": "Include", "PATH": SERVER + r"\User\Include"},
            {"NAME": "Away", "PATH": str(away)},
        ],
    )
    monkeypatch.delenv(install.ENV, raising=False)
    monkeypatch.setenv(install.SHARE_ENV, str(root))
    # no install of this machine (the real Bin folders are not the test's to look at)
    monkeypatch.setattr(install, "_BIN_GLOBS", ())
    monkeypatch.setattr(install, "_TOOL_DIRS", ())
    from ctgedit.infra import caches

    caches.clear("tests")
    yield {"root": str(root), "user": str(user), "away": str(away)}
    caches.clear("tests")


def _same(a, b):
    return a is not None and os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def test_the_install_is_the_share(share):
    with hermetic.guarding() as seen:
        assert install.mode() == "shared" and install.is_shared() and install.is_overridden()
        assert _same(install.root(), share["root"])
        assert _same(install.active_ini(), os.path.join(share["root"], "Config", "citect.ini"))
        # the ini's USER= names the server's folder: it is moved under the share
        assert _same(install.user_dir(), share["user"])
        assert install.bin_dirs() == [] and install.bin_dir() is None
    assert seen == []


def test_master_paths_move_under_the_share(share):
    from ctgedit.format.projects import master_projects

    m = master_projects(share["user"])
    assert _same(m["plant"], os.path.join(share["user"], "Plant"))
    assert _same(m["include"], os.path.join(share["user"], "Include"))
    # a path outside the server's install folder is kept as written
    assert _same(m["away"], share["away"])


def test_a_path_is_moved_whether_or_not_it_exists_here(tmp_path):
    twin = tmp_path / "twin"
    (twin / "User" / "P").mkdir(parents=True)
    m = install.PathMap([install.PathRule.of(str(twin), r"\\srv\scada")])
    assert m.local(str(twin / "User" / "P")) == r"\\srv\scada\User\P"


def test_a_project_registered_on_the_servers_drive_needs_a_rule(share, monkeypatch):
    """Away is registered at a path of this test's own disk (as written, it is reachable);
    a rule moves it where the rule says."""
    from ctgedit.format.projects import master_projects

    assert _same(master_projects(share["user"])["away"], share["away"])
    moved = os.path.join(os.path.dirname(share["away"]), "Moved")
    os.makedirs(moved)
    monkeypatch.setenv(install.MAP_ENV, share["away"] + ">" + moved)
    from ctgedit.infra import caches

    caches.clear("tests")
    assert _same(master_projects(share["user"])["away"], moved)


def test_includes_resolve_through_the_shared_master(share):
    from ctgedit.format.projects import include_search_dirs

    got = include_search_dirs(os.path.join(share["user"], "Plant"))
    assert [os.path.basename(p) for p in got] == ["Lib", "Include"]
    assert all(_same(os.path.dirname(p), share["user"]) for p in got)


def test_a_project_outside_the_user_folder_finds_its_includes(share):
    # Away's folder holds no MASTER.DBF: its includes are named in the install's
    from ctgedit.format.projects import include_search_dirs

    got = include_search_dirs(share["away"])
    assert [os.path.basename(p) for p in got] == ["Lib", "Include"]
    assert all(_same(os.path.dirname(p), share["user"]) for p in got)


def test_the_catalog_lists_the_shared_projects(share):
    from ctgedit.io.catalog import ProjectCatalog

    cat = ProjectCatalog()
    by = {p.name: p for p in cat.projects()}
    assert {"Plant", "Lib", "Include", "Away"} <= set(by)
    assert all(by[n].exists for n in ("Plant", "Lib", "Include", "Away"))
    assert _same(by["Plant"].dir, os.path.join(share["user"], "Plant"))
    assert cat.project_for_dir(share["away"]) is by["Away"]
    assert len(cat.installs) == 1


def test_citect_ini_is_never_written(share):
    from ctgedit.io import citect_config as cc

    ini = os.path.join(share["root"], "Config", "citect.ini")
    before = open(ini, "rb").read()
    with pytest.raises(cc.IniWriteError):
        cc.set_fast_display(False)
    with pytest.raises(cc.IniWriteError):
        cc.set_ini_value("CtEdit", "Run", "x", ini=ini)
    from ctgedit.backend import runtime

    with pytest.raises(RuntimeError):
        runtime.set_run_project(os.path.join(share["user"], "Plant"))
    assert open(ini, "rb").read() == before
    assert not os.path.exists(ini + cc.BACKUP_SUFFIX)
    # reading it still works
    assert cc.fast_display_enabled() is True


def test_compile_the_runtime_and_com_are_off(share, monkeypatch):
    from ctgedit.backend import compiler, graphics_builder

    # (even with a Bin folder named: the share's paths are the server's)
    monkeypatch.setenv("CTG_SCADA_BIN", share["root"])
    with pytest.raises(compiler.CompileError, match="installed on this computer"):
        compiler.scada_bin()
    with pytest.raises(graphics_builder.GraphicsBuilderError, match="installed on this computer"):
        graphics_builder.GraphicsBuilder().open()


def test_the_fake_root_wins_over_a_share(share, monkeypatch, tmp_path):
    monkeypatch.setenv(install.ENV, "none")
    assert install.mode() == "none" and install.user_dir() is None


def test_no_share_is_the_machines_own_install(monkeypatch):
    monkeypatch.delenv(install.ENV, raising=False)
    monkeypatch.delenv(install.SHARE_ENV, raising=False)
    assert install.mode() == "real" and not install.is_shared()
    assert install.PathMap().local(r"C:\a\..\b") == r"C:\b"


def test_the_simulator_is_started_with_the_install_and_joins_only_its_own(share, monkeypatch):
    from ctgedit.sim import client

    monkeypatch.setenv(install.MAP_ENV, r"D:\Projects>\\srv\Projects")
    from ctgedit.infra import caches

    caches.clear("tests")
    args = client.install_arguments()
    assert args[:2] == ["--install", install.current().folder]
    assert args[2:] == ["--map", r"D:\Projects>\\srv\Projects"]
    env = client.server_environment()
    assert not any(k in env for k in client.ENGINE_INSTALL_ENV)
    req = client.install_request()
    hello = {
        "installation": {
            "request": {
                "folder": share["root"].upper(),
                "ini": None,
                "maps": [["d:\\projects\\", "\\\\SRV\\Projects"]],
            }
        }
    }
    assert client.same_install(hello, req)
    other = {"installation": {"request": {"folder": share["root"], "ini": None, "maps": []}}}
    assert not client.same_install(other, req)
    # a server before revision 31 read the machine's install with no rules
    assert not client.same_install({}, req)
    assert client.same_install({}, {"folder": None, "ini": None, "maps": []})


def test_the_settings_set_the_environment_at_a_start(monkeypatch):
    from ctgedit.ui.prefs import settings as S

    monkeypatch.delenv(install.SHARE_ENV, raising=False)
    monkeypatch.delenv(install.MAP_ENV, raising=False)
    S.app_settings().setValue("opt/shared_install", r"\\srv\scada")
    S.app_settings().setValue("opt/path_maps", r"D:\P>\\srv\P")
    try:
        S.apply_shared_install_at_start()
        assert os.environ[install.SHARE_ENV] == r"\\srv\scada"
        assert os.environ[install.MAP_ENV] == r"D:\P>\\srv\P"
        # the environment's own choice wins
        monkeypatch.setenv(install.SHARE_ENV, r"\\other\x")
        monkeypatch.setenv(install.MAP_ENV, "")
        S.apply_shared_install_at_start()
        assert os.environ[install.SHARE_ENV] == r"\\other\x"
        assert os.environ[install.MAP_ENV] == ""
    finally:
        S.app_settings().remove("opt/shared_install")
        S.app_settings().remove("opt/path_maps")


def test_a_garbled_rule_in_the_environment_is_left_out(monkeypatch):
    monkeypatch.setenv(install.MAP_ENV, r"D:\P>\\s\P|nonsense|a>b>c|E:\Q>F:\Q")
    assert [r.text() for r in install.path_maps().rules] == [r"D:\P>\\s\P", r"E:\Q>F:\Q"]
    with pytest.raises(ValueError):
        install.PathMap.parse("nonsense")


def test_the_path_mappings_dialog_lists_where_each_project_is_found(share):
    from PySide6 import QtWidgets
    from qtkit import app as _app

    _app()
    from ctgedit.ui.dialog.path_maps import PathMappingsDialog, P_FOLDER

    dlg = PathMappingsDialog("", share["root"])
    dlg.check_projects()
    rows = {
        dlg.projects.topLevelItem(k).text(0): dlg.projects.topLevelItem(k)
        for k in range(dlg.projects.topLevelItemCount())
    }
    assert set(rows) == {"Plant", "Lib", "Include", "Away"}
    assert _same(rows["Plant"].text(P_FOLDER), os.path.join(share["user"], "Plant"))
    assert "were found" in dlg.summary.text()
    # a rule with one folder only cannot be kept
    dlg._add(r"D:\Projects", "")
    assert dlg.problems() and not dlg.buttons.button(QtWidgets.QDialogButtonBox.Ok).isEnabled()
    dlg.table.item(0, 1).setText(r"\\srv\Projects")
    assert not dlg.problems() and dlg.text() == r"D:\Projects>\\srv\Projects"
    dlg.close()


def _dialog(text="", shared=""):
    from qtkit import app as _app

    _app()
    from ctgedit.ui.dialog.path_maps import PathMappingsDialog

    return PathMappingsDialog(text, shared)


def _found(dlg):
    from ctgedit.ui.dialog.path_maps import P_FOLDER

    return {
        dlg.projects.topLevelItem(k).text(0): dlg.projects.topLevelItem(k).text(P_FOLDER)
        for k in range(dlg.projects.topLevelItemCount())
    }


def test_a_saved_entry_that_is_no_rule_is_kept_for_correction():
    from PySide6 import QtWidgets

    dlg = _dialog(r"D:\A>\\s\A|nonsense|E:\B>\\s\B")
    assert dlg.table.rowCount() == 3
    assert dlg.problems() == ["Row 2 needs both folders."]
    assert not dlg.buttons.button(QtWidgets.QDialogButtonBox.Ok).isEnabled()
    dlg.close()


def test_a_problem_names_the_table_row_and_conflicting_rules_are_refused():
    dlg = _dialog()
    dlg._add("", "")
    dlg._add(r"D:\x", "")
    assert dlg.problems() == ["Row 2 needs both folders."]
    dlg.table.item(1, 1).setText(r"\\s\x")
    assert not dlg.problems()
    # the same folder, written another way, read as two folders
    dlg._add(r"d:/X/", r"\\t\x")
    assert dlg.problems() == ["Rows 2 and 3 read the same folder as different folders. Keep one."]
    dlg.table.item(2, 1).setText(r"\\S\X")
    assert not dlg.problems()
    # a folder inside another is a rule of its own
    dlg._add(r"D:\x\y", r"\\t\y")
    assert not dlg.problems()
    dlg.close()


def test_browse_with_no_selected_row_adds_one(monkeypatch, tmp_path):
    from PySide6 import QtWidgets

    dlg = _dialog(r"D:\A>\\s\A|E:\B>\\s\B")
    dlg.table.setCurrentCell(0, 0)
    dlg.table.clearSelection()
    assert not dlg.b_remove.isEnabled()
    monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory", lambda *a, **k: str(tmp_path))
    dlg._browse()
    assert dlg.table.rowCount() == 3
    assert dlg.table.item(0, 1).text() == r"\\s\A"
    assert dlg.table.item(2, 1).text() == os.path.normpath(str(tmp_path))
    assert dlg._selected_rows() == [2]
    dlg.close()


def test_changed_rows_clear_the_last_check(share):
    dlg = _dialog("", share["root"])
    dlg.check_projects()
    assert _found(dlg)
    dlg._add(r"D:\x", r"\\s\x")
    assert not _found(dlg) and "changed" in dlg.summary.text()
    dlg.close()


def test_an_empty_folder_is_not_a_project(share, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    dlg = _dialog("%s>%s" % (share["away"], empty), share["root"])
    dlg.check_projects()
    assert _found(dlg)["Away"].startswith("Not a project folder")
    assert dlg.summary.text() == "1 of 4 projects was not found."
    dlg.close()


def test_a_missing_or_garbled_project_list_is_said(share):
    master = os.path.join(share["user"], "MASTER.DBF")
    os.replace(master, master + ".away")
    dlg = _dialog("", share["root"])
    dlg.check_projects()
    assert dlg.summary.text().startswith("There is no project list")
    with open(master, "wb") as fh:
        fh.write(b"abc")
    dlg.check_projects()
    assert "could not be read" in dlg.summary.text()
    dlg.close()


def test_the_summary_counts():
    from ctgedit.ui.dialog.path_maps import _summary

    assert _summary(1, 0, "U") == "The project was found."
    assert _summary(1, 1, "U") == "The project was not found."
    assert _summary(3, 0, "U") == "All 3 projects were found."
    assert _summary(3, 2, "U") == "2 of 3 projects were not found."
    assert "no projects" in _summary(0, 0, "U")


def test_a_cleared_shared_install_checks_this_computers(share, monkeypatch):
    seen = []
    monkeypatch.setattr(
        install,
        "resolve_machine",
        lambda maps: seen.append(maps) or install.Install("real", None, None, None, maps),
    )
    dlg = _dialog("", "")
    assert dlg.resolved().mode == "real" and seen
    assert dlg._shared == "" and install.is_shared()
    dlg.close()


def test_the_launch_environment_wins_and_the_settings_say_so(monkeypatch):
    from ctgedit.ui.prefs import settings as S

    monkeypatch.setenv(install.SHARE_ENV, r"\\deploy\scada")
    monkeypatch.delenv(install.MAP_ENV, raising=False)
    monkeypatch.setattr(S, "_LAUNCH_INSTALL_ENV", None)
    S.app_settings().setValue("opt/path_maps", r"D:\P>\\srv\P")
    try:
        S.apply_shared_install_at_start()
        assert S.install_env_override(install.SHARE_ENV) == r"\\deploy\scada"
        # the setting's rules were applied: they are not the environment's
        assert os.environ[install.MAP_ENV] == r"D:\P>\\srv\P"
        assert S.install_env_override(install.MAP_ENV) is None
    finally:
        S.app_settings().remove("opt/path_maps")


def test_63_a_cancelled_browse_changes_nothing(share, monkeypatch):
    from PySide6 import QtWidgets

    dlg = _dialog(r"D:\A>\\s\A", share["root"])
    dlg.check_projects()
    found = _found(dlg)
    dlg.table.clearSelection()
    monkeypatch.setattr(QtWidgets.QFileDialog, "getExistingDirectory", lambda *a, **k: "")
    dlg._browse()
    assert dlg.table.rowCount() == 1 and _found(dlg) == found
    # an edit that leaves the rules as they were keeps the check too
    dlg.table.item(0, 1).setText(r"\\s\A ")
    assert _found(dlg) == found
    dlg.close()
