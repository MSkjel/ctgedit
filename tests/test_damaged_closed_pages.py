"""A batch job leaves a damaged page as it is, and names it: a save would drop the objects that
could not be read."""

import os

import pytest

PAGE = "FxGenies"


@pytest.fixture
def damaged(fx_install):
    """(the project, the page's path, its bytes): a record in the page has lost its header."""
    from ctgedit.editing import EditableDocument
    from ctgedit.format.page import parse_ctg_bytes

    folder = fx_install.project("FxMain")
    path = os.path.join(folder, PAGE + ".ctg")
    with open(path, "rb") as fh:
        data = bytearray(fh.read())
    parsed = parse_ctg_bytes(bytes(data))
    objs = parsed.page.objects
    at = parsed.container.block("page").offset + parsed.page.data_start
    at += sum(8 + o.payload_size for o in objs[: len(objs) * 2 // 3])
    data[at : at + 8] = b"\xff" * 8
    with open(path, "wb") as fh:
        fh.write(data)
    doc = EditableDocument.open(path)
    assert doc.damage and len(doc.page.objects) < len(objs)
    return folder, path, bytes(data)


def _replace_all(folder, path, backup):
    from ctgedit.features import find_replace as FR
    from ctgedit.workers import find_worker as FW

    opts = FR.FindOptions("FX_PUMP1", scopes=frozenset({FR.SCOPE_PARAM}))
    req = {"projects": [folder], "options": FW.options_to_json(opts), "replacement": "FX_PUMP9"}
    out = FW.replace(dict(req, backup=backup))
    assert out["updated"] and not any(r["name"] == PAGE for r in out["changes"])
    return out["updated"], out["failed"]


def _replace_genie(folder, path, backup):
    from ctgedit.workers import genieswap_worker as GW

    req = {"projects": [folder], "old": [["fxgenie", "fx_pump"]], "new": ["fxgenie", "fx_lamp"]}
    out = GW.apply(dict(req, mapping={}, pages=[path], backup=backup))
    return out["updated"], out["failed"]


def _update_pages(folder, path, backup):
    from ctgedit.io import updatepages as UP

    rep = UP.update_pages(folder, only=[path], backup=backup, force=True)
    (r,) = rep.records
    assert r["outcome"] == "failed"
    return [], ["%s: %s" % (r["name"], r["detail"])]


@pytest.mark.parametrize("job", (_replace_all, _replace_genie, _update_pages))
def test_a_damaged_page_is_left_and_named(damaged, tmp_path, job):
    folder, path, data = damaged
    updated, failed = job(folder, path, str(tmp_path / "backup"))
    assert PAGE not in updated
    (why,) = failed
    assert why.startswith(PAGE + ": the page is damaged (only ") and "left as it is" in why
    with open(path, "rb") as fh:
        assert fh.read() == data


def test_the_fixture_pages_are_whole(fx_install):
    """(none of them is left out for a damage it does not have, the old forms neither)"""
    import glob

    from ctgedit.editing import EditableDocument

    pages = glob.glob(os.path.join(fx_install.project("FxMain"), "*.ctg"))
    assert len(pages) > 40
    assert [p for p in pages if EditableDocument.open(p).damage] == []
