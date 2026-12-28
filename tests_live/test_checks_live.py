"""The checks of the Cicode with the real engine, on the fake install."""

import os

import pytest

import livekit


@pytest.fixture
def session(fx_install):
    """``session(project)``: an engine of a project of the fake install."""
    from ctgedit.sim import client as C

    engine, opened = livekit.need_engine(), []

    def start(project):
        opened.append(C.open_session(fx_install.project(project), location=engine, attach=False))
        return opened[-1]

    yield start
    for s in opened:
        s.close(True)


def _errors(result):
    return [(e["name"], e["line"], e["column"]) for e in result["errors"]]


def _warnings(result):
    return [(w["kind"], w["name"]) for w in result["warnings"]]


def test_a_genies_field_is_checked_beside_its_inputs(session):
    from ctgedit.sim.checks import check_field

    s = session("FxMain")
    # what is on a later line at the column of an input
    text = 'IF %Tag% THEN\n   Beep(1 + "x");\nEND'
    assert _errors(check_field(s, text, "command")) == [("E2024", 2, 16)]
    for text in (
        '%Tag% + "x"',
        '"Level " + %Tag%_PV',
        "%Fn%(1) + 1",
        '%Tag%.%Item% = "On"',
        'TagRead("%Tag%.PV")',
        "%A% %Op% %B%",
    ):
        result = check_field(s, text, "display")
        assert (result["errors"], result["warnings"]) == ([], []), text
    assert _errors(check_field(s, "Beep(1);\n%Fn%(%AN%);\nNoSuchFn(1);", "command")) == [("E2031", 3, 1)]
    assert _warnings(check_field(s, "%Tag%_PV + No_Such_Tag", "expression")) == [("tag", "No_Such_Tag")]


def test_an_association_has_the_type_it_is_given(session):
    from ctgedit.sim.checks import check_field

    s = session("FxMain")
    assert _errors(check_field(s, '?INT 2? + "x"', "expression", inputs=False)) == [("E2024", 1, 14)]
    assert _errors(check_field(s, '?STRING 2? + "x"', "display", inputs=False)) == []


def _file_rows(fx, *projects):
    """Check Project's rows about the Cicode files of ``projects``."""
    from ctgedit.workers import check_worker as CW

    engine = livekit.need_engine()
    ans = CW.check({"projects": [fx.project(p) for p in projects], "engine": engine.exe})
    assert (ans["engine"], ans["failed"]) == ({}, [])
    return [r for r in ans["rows"] if r.get("file")]


def _write(fx, project, name, text):
    with open(os.path.join(fx.project(project), name), "w", newline="") as f:
        f.write(text)


def test_a_tag_a_cicode_file_names_is_looked_for(fx_install):
    text = "FUNCTION FxCount()\r\n\tNo_Such_Tag = 1;\r\nEND\r\n"
    _write(fx_install, "FxMain", "fxmore.ci", text)
    (r,) = [r for r in _file_rows(fx_install, "FxMain") if r["name"] == "fxmore.ci"]
    assert (r["level"], r["code"], r["subject"]) == ("warning", "tag", "No_Such_Tag")
    assert (r["object"], r["line"], r["column"]) == ("FxCount, line 2", 2, 2)
    assert r["message"] == "The project does not define the tag No_Such_Tag."


def test_an_included_projects_error_does_not_hide_the_projects_own(fx_install):
    _write(fx_install, "FxLib", "zlib.ci", "FUNCTION FxLibBad()\r\n\tNoSuchLibFn(1);\r\nEND\r\n")
    _write(fx_install, "FxMain", "zmain.ci", "FUNCTION FxBad()\r\n\tNoSuchFn(1);\r\nEND\r\n")

    def errors(*projects):
        rows = _file_rows(fx_install, *projects)
        return [(r["project"], r["name"], r["line"]) for r in rows if r["level"] == "error"]

    assert errors("FxMain") == [("FxMain", "zmain.ci", 2), ("FxLib", "zlib.ci", 2)]
    assert sorted(errors("FxMain", "FxLib")) == [("FxLib", "zlib.ci", 2), ("FxMain", "zmain.ci", 2)]


def test_a_vba_field_is_no_error(session):
    from ctgedit.sim.checks import check_field

    s = session("FxMain")
    result = check_field(s, "CiVBA\r\nFxMeter.Value = No_Such_Tag ' it's", "command", inputs=False)
    assert (result["errors"], result["warnings"], result["vba"]) == ([], [], True)
    assert not check_field(s, "Beep(1);", "command")["vba"]
