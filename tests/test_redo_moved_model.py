"""A step that changes the page's structure and then moves objects shows the right objects moved
again after an undo and a redo."""

import pytest


def _boxes(d):
    return [(o.kind, o.geometry.x, o.geometry.y) for o in d.page.objects]


def _page(fx_install, monkeypatch):
    from ctgedit.editing import EditableDocument

    monkeypatch.setenv("CTG_DERIVE_CHECK", "1")
    d = EditableDocument.open(fx_install.page("FxShapes"))
    for k in range(4):
        d.create_object("rectangle", rect=(20 + 90 * k, 20 + 50 * k, 60 + 90 * k, 40 + 50 * k))
    n = len(d.page.objects)
    d.group_objects([n - 4, n - 3])
    return d


def _ungroup(d):
    d.ungroup_object(next(r for r in reversed(d.page.roots()) if d.page.objects[r].kind == "group"))


def _delete_first(d):
    d.delete_objects([d.page.roots()[0]])


@pytest.mark.parametrize("change", [_ungroup, _delete_first])
@pytest.mark.parametrize("move", ["duplicate", "move"])
def test_redo_moves_the_objects_the_step_moved(fx_install, monkeypatch, change, move):
    d = _page(fx_install, monkeypatch)
    with d.batch("change"):
        change(d)
        d._derive_in_batch()
        last = [d.page.roots()[-1]]
        if move == "duplicate":
            d.duplicate_and_move(last, 15, -7)
        else:
            d.move_objects(last, 15, -7)
    want, stored = _boxes(d), d.serialize()
    for _again in range(2):
        d.undo()
        d._derive()  # (checked against a full derive)
        d.redo()
        assert _boxes(d) == want and d.serialize() == stored
        d._derive()
        assert _boxes(d) == want


def test_undo_takes_back_a_move_made_before_a_structural_change(fx_install, monkeypatch):
    d = _page(fx_install, monkeypatch)
    before = _boxes(d)
    with d.batch("change"):
        d.move_objects([d.page.roots()[-1]], 15, -7)
        _delete_first(d)
    want = _boxes(d)
    d.undo()
    assert _boxes(d) == before
    d.redo()
    assert _boxes(d) == want


def test_a_move_in_the_batch_of_a_structural_change_moves_once(fx_install, monkeypatch):
    d = _page(fx_install, monkeypatch)
    with d.batch("change"):
        _delete_first(d)
        d.move_objects([len(d.parsed.page.objects) - 1], 15, -7)
    want = _boxes(d)
    d._derive()
    assert _boxes(d) == want
