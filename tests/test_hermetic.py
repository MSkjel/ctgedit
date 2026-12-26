"""The hermetic guard catches what it should."""

import glob
import os
import re
import subprocess
import sys
import textwrap

import pytest

import hermetic

R2 = r"C:\ProgramData\AVEVA Plant SCADA 2023 R2"
BIN = r"C:\Program Files (x86)\AVEVA Plant SCADA\Bin"


def test_open_of_the_install_is_refused():
    with hermetic.guarding() as seen:
        with pytest.raises(hermetic.HermeticViolation):
            open(os.path.join(R2, "Config", "citect.ini"), "rb")
        with pytest.raises(hermetic.HermeticViolation):
            open(BIN.replace("\\", "/") + "/fx.dll", "rb")  # forward slashes too
    assert len(seen) == 2 and "open of" in seen[0]


def test_listings_and_globs_of_the_install_are_refused():
    with hermetic.guarding() as seen:
        for call in (
            lambda: os.listdir(R2),
            lambda: list(os.scandir(BIN)),
            lambda: glob.glob(r"C:\ProgramData\AVEVA Plant SCADA*\Config\*.ini"),
        ):
            with pytest.raises(hermetic.HermeticViolation):
                call()
    assert [s.split(" ")[0] for s in seen] == ["os.listdir", "os.scandir", "glob.glob"]


def test_a_swallowed_refusal_is_still_noted():
    with hermetic.guarding() as seen:
        try:
            os.listdir(R2)
        except Exception:  # noqa: BLE001 -- what a careless caller does
            pass
    assert seen and R2 in seen[0]


def test_com_imports_are_refused():
    with hermetic.guarding() as seen:
        for name in ("win32com.client", "pythoncom", "comtypes"):
            with pytest.raises(ImportError):
                __import__(name)
    assert [s for s in seen if s.startswith("import of")] == [
        "import of win32com",
        "import of pythoncom",
        "import of comtypes",
    ]  # (the package first)


def test_citect_programs_are_not_started():
    with hermetic.guarding() as seen:
        for args in (
            ["CtDraw32.exe"],
            [os.path.join(BIN, "CtCmp32.exe"), "/I", "x"],
            ["cmd", "/c", "start", "CitectIDE.exe"],
        ):
            with pytest.raises(hermetic.HermeticViolation):
                subprocess.Popen(args)
    assert len(seen) == 3, seen
    assert "CtDraw32" in seen[0] and "CtCmp32" in seen[1] and "CitectIDE" in seen[2]


def test_citect_registry_keys_are_refused():
    winreg = pytest.importorskip("winreg")
    with hermetic.guarding() as seen:
        with pytest.raises(hermetic.HermeticViolation):
            winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Citect")
    assert seen and "Citect" in seen[0]


def test_the_network_is_refused_but_loopback_goes_through():
    import socket

    with hermetic.guarding() as seen:
        with pytest.raises(hermetic.HermeticViolation):
            socket.getaddrinfo("api.github.com", 443)
        with socket.socket() as s, pytest.raises(hermetic.HermeticViolation):
            s.connect(("192.0.2.1", 443))
        a, b = socket.socketpair()  # loopback
        a.close()
        b.close()
    assert len(seen) == 2 and "api.github.com" in seen[0]


def test_the_rest_goes_through(tmp_path):
    p = tmp_path / "fx.txt"
    with hermetic.guarding() as seen:
        p.write_text("fx")
        assert os.listdir(tmp_path) == ["fx.txt"]
        assert glob.glob(str(tmp_path / "*.txt"))
        r = subprocess.run([sys.executable, "-c", "print(1)"], capture_output=True)
        assert r.returncode == 0
    assert seen == []


def test_the_rules():
    assert hermetic.blocked_path(r"c:\programdata\aveva\product documentation")
    assert hermetic.blocked_path(b"C:/Program Files/AVEVA Plant SCADA/Bin")
    assert not hermetic.blocked_path(r"C:\ProgramData\Fx")
    assert not hermetic.blocked_path(3)
    assert hermetic.blocked_program(None, '"C:\\Fx\\CtDraw32.exe" /x')
    assert not hermetic.blocked_program(None, "taskkill /F /PID 12")
    assert not hermetic.blocked_program(None, ["tasklist", "/FI", "IMAGENAME eq CtDraw32.exe"])


def test_a_hermetic_session_fails_a_test_that_reaches_out(tmp_path):
    """The plugin end to end, in a pytest of its own (CTG_HERMETIC=1, -p hermetic): the
    test that swallowed its refusal fails, the others pass, the install is 'none'."""
    t = tmp_path / "test_fx_reach.py"
    t.write_text(
        textwrap.dedent(
            """
        import os

        def test_reaches_out():
            try:
                os.listdir(r"%s")
            except Exception:
                pass

        def test_stays_home(tmp_path):
            (tmp_path / "fx").write_text("fx")

        def test_no_install():
            assert os.environ["CTG_SCADA_ROOT"] == "none"
            assert "CTG_SCADA_BIN" not in os.environ
    """
            % R2
        )
    )
    here = os.path.dirname(os.path.abspath(__file__))
    env = dict(
        os.environ,
        CTG_HERMETIC="1",
        CTG_SCADA_BIN=r"C:\Fx\Bin",
        PYTHONPATH=os.pathsep.join([here, os.path.dirname(here)]),
    )
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "hermetic", "-p", "no:cacheprovider", str(t)],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(tmp_path),
        timeout=120,
    )
    out = r.stdout + r.stderr
    assert r.returncode == 1, out
    assert "1 failed, 2 passed" in out, out
    assert "it reached outside its fake install" in out and "os.listdir" in out, out


def _run_plugin(tmp_path, files):
    """Run a pytest of its own on ``files`` (name -> source) with the guard on."""
    for name, src in files.items():
        (tmp_path / name).write_text(textwrap.dedent(src))
    here = os.path.dirname(os.path.abspath(__file__))
    env = dict(os.environ, CTG_HERMETIC="1", PYTHONPATH=os.pathsep.join([here, os.path.dirname(here)]))
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "hermetic",
            "-p",
            "no:cacheprovider",
            "-rA",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(tmp_path),
        timeout=120,
    )
    return r.returncode, r.stdout + r.stderr


def test_a_failing_or_skipped_test_is_reported_once(tmp_path):
    """A test that reached out and then failed shows its notes in its own report, with no
    second error at teardown; a skip that reached out fails, named by its phase."""
    code, out = _run_plugin(
        tmp_path,
        {
            "test_fx_once.py": """
        import os
        import pytest

        def _reach():
            try:
                os.listdir(r"%s")
            except Exception:
                pass

        def test_fails_too():
            _reach()
            raise ValueError("fx")

        def test_skips():
            _reach()
            pytest.skip("fx")
    """
            % R2
        },
    )
    assert code == 1, out
    assert "2 failed" in out and "error" not in out.lower().replace("valueerror", ""), out
    assert "hermetic (call)" in out and "it also reached outside" in out, out
    assert "hermetic test (call)" in out and "teardown" not in out, out


def test_reaches_between_tests_fail_the_run(tmp_path):
    """A refusal noted after a test's teardown (a background thread) is not dropped: the
    run lists it and fails, though every test passed."""
    code, out = _run_plugin(
        tmp_path,
        {
            "conftest.py": """
            import os

            def pytest_runtest_logfinish(nodeid, location):
                try:
                    os.listdir(os.path.join(r"%s", nodeid.rsplit("::", 1)[-1]))
                except Exception:
                    pass
        """
            % R2,
            "test_fx_between.py": """
            def test_first():
                pass

            def test_last():
                pass
        """,
        },
    )
    assert code == 1, out
    assert "2 passed" in out, out
    assert "between tests, a background thread reached outside" in out, out
    assert "test_first" in out and "test_last" in out, out


def test_the_forced_environment_is_the_fixtures():
    """No library folder of the machine; the fixtures' 96 dpi and code page 1252."""
    env = {"CTG_LIB_PATH": r"C:\Fx\Libs", "CTG_TEXT_DPI": "144", "CTG_CODEPAGE": "1250"}
    hermetic.force_environment(env)
    assert "CTG_LIB_PATH" not in env
    assert env["CTG_TEXT_DPI"] == "96" and env["CTG_CODEPAGE"] == "1252"
    assert os.environ["CTG_TEXT_DPI"] and os.environ["CTG_CODEPAGE"]  # (tests/conftest.py)


def test_no_control_is_registered_without_the_real_install(monkeypatch):
    """With a fake install or none, io/activex reads no HKCR class: the same answer on
    every machine."""
    from ctgedit.io import activex as AX

    seen = []
    monkeypatch.setattr(AX, "_reg", lambda path, value="": seen.append(path) or "FxControl")
    AX._control_info.cache_clear()
    AX._control_members.cache_clear()
    try:
        for root in ("none", r"C:\FxInstall"):
            monkeypatch.setenv("CTG_SCADA_ROOT", root)
            assert AX.control_info("{6A3F1C2E-5B7D-4E8A-9C0F-1D2E3F405162}") is None
            assert AX.control_members("{6A3F1C2E-5B7D-4E8A-9C0F-1D2E3F405162}") is None
        assert seen == []
        monkeypatch.delenv("CTG_SCADA_ROOT")
        info = AX.control_info("{6A3F1C2E-5B7D-4E8A-9C0F-1D2E3F405162}")
        assert info is not None and info.name == "FxControl" and seen
    finally:
        AX._control_info.cache_clear()
        AX._control_members.cache_clear()


# -- the user's own settings and data folder -------------------------------------------------
def test_the_users_own_store_is_refused(monkeypatch):
    """Without its variables ctgedit would open the user's settings and data folder: refused."""
    import winreg

    from ctgedit.infra.paths import data_dir
    from ctgedit.ui.prefs.settings import app_settings

    monkeypatch.delenv("CTG_SETTINGS_INI")
    monkeypatch.delenv("CTG_DATA_DIR")
    with hermetic.guarding() as seen:
        for call in (
            app_settings,
            lambda: data_dir("logs"),
            lambda: os.listdir(hermetic.USER_DATA),
            lambda: open(os.path.join(hermetic.USER_DATA, "logs", "fx.log"), "a"),
            lambda: winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\ctgedit\editor"),
        ):
            with pytest.raises(hermetic.HermeticViolation):
                call()
    assert len(seen) == 5 and all("the user's own" in s for s in seen), seen
    assert not hermetic.user_path(hermetic.USER_DATA + "-fx")


def test_a_tests_undo_keeps_the_isolation(monkeypatch, fx_install, tmp_path):
    """monkeypatch.undo() takes back what the test set, not what the shared fixtures did."""
    monkeypatch.setenv("CTG_DATA_DIR", str(tmp_path / "mine"))
    monkeypatch.undo()
    assert os.environ["CTG_DATA_DIR"] == str(tmp_path / "ctgedit_data")
    assert os.environ["CTG_SETTINGS_INI"] == str(tmp_path / "ctgedit_settings.ini")
    assert os.environ["CTG_SCADA_ROOT"] == fx_install.root
    assert os.environ["CTG_NO_MODAL_QUESTIONS"] == "1"


def _run_scratch(tmp_path, source, hermetic_run):
    """Run ``source`` as a test file outside tests/, in a pytest that inherits no isolation."""
    (tmp_path / "test_fx_scratch.py").write_text(textwrap.dedent(source))
    here = os.path.dirname(os.path.abspath(__file__))
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([here, os.path.dirname(here)]))
    for k in ("CTG_SETTINGS_INI", "CTG_DATA_DIR", "CTG_HERMETIC"):
        env.pop(k)
    if hermetic_run:
        env["CTG_HERMETIC"] = "1"
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "hermetic", "-p", "no:cacheprovider", str(tmp_path)],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(tmp_path),
        timeout=120,
    )
    return r.returncode, r.stdout + r.stderr


def test_a_scratch_file_takes_the_isolation_from_conftest(tmp_path):
    """``from conftest import *`` gives each test its own settings, and the run's own to a
    module's fixture, to the code after a test and to a child process."""
    code, out = _run_scratch(
        tmp_path,
        """
        import os
        import subprocess
        import sys

        import hermetic
        import pytest
        from conftest import *

        RUN = os.path.join(hermetic._S.run_dir, "settings.ini")

        @pytest.fixture(scope="module")
        def early():
            assert os.environ["CTG_SETTINGS_INI"] == RUN
            yield
            assert os.environ["CTG_SETTINGS_INI"] == RUN
            code = "from ctgedit.infra.paths import data_dir; print(data_dir())"
            r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
            assert r.stdout.strip() == os.path.join(hermetic._S.run_dir, "data")

        def test_own(early, tmp_path):
            assert os.environ["CTG_SETTINGS_INI"] == str(tmp_path / "ctgedit_settings.ini")
            assert os.environ["CTG_DATA_DIR"] == str(tmp_path / "ctgedit_data")
        """,
        True,
    )
    assert code == 0 and "1 passed" in out, out


def test_a_run_without_the_install_guard_fails_on_the_users_store(tmp_path):
    """tests_corpus/ and tests_live/ run without CTG_HERMETIC: the user's store is closed to
    them too, and a swallowed refusal fails the test."""
    code, out = _run_scratch(
        tmp_path,
        """
        import os

        from shared_fixtures import *
        from shared_fixtures import __all__

        def test_reaches(monkeypatch):
            from ctgedit.infra.paths import data_dir

            monkeypatch.delenv("CTG_DATA_DIR")
            try:
                data_dir("logs")
            except Exception:
                pass
        """,
        False,
    )
    assert code == 1 and "1 failed" in out and "the user's own data folder" in out, out


def test_only_app_settings_opens_the_users_settings():
    """The refusal sits in ui/prefs/settings.app_settings: no other code makes a QSettings
    that is not a file's."""
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    found = []
    for folder in ("ctgedit", "tests", "tests_corpus", "tests_live", "tools"):
        for path in glob.glob(os.path.join(repo, folder, "**", "*.py"), recursive=True):
            text = open(path, encoding="utf-8").read()
            for m in re.finditer(r"QSettings\((?!\))([^\n]*)", text):
                if "IniFormat" not in m.group(1) or "else" in m.group(1):
                    found.append(os.path.relpath(path, repo).replace("\\", "/"))
    assert found == ["ctgedit/ui/prefs/settings.py"]
