"""A save whose page keeps an old .ctF (the runtime has it open) does not end in a green tick."""

from qtkit import app as _app


def test_a_save_that_leaves_an_old_ctf_is_a_warning(fx_page, monkeypatch):
    _app()
    from ctgedit.ui.main_window import MainWindow
    from ctgedit.ui import notify
    from ctgedit.ui.window import auto_changes

    path = fx_page("FxShapes")
    ctf = path[:-1] + "F"
    with open(ctf, "wb") as fh:
        fh.write(b"old")
    said = []
    monkeypatch.setattr(auto_changes, "warn", lambda *_a, **_k: None)
    monkeypatch.setattr(notify, "notify", lambda _w, text, level="", **_k: said.append((text, level)))
    win = MainWindow()
    try:
        win.open_document(path)
        win.doc.move_object(0, 8, 0)
        with open(ctf, "rb"):  # (Windows: a file open elsewhere is not deleted)
            assert win.save()
        win.doc.move_object(0, 8, 0)
        assert win.save()
    finally:
        win.doc.dirty = False
        win.close()
    (kept, first), (_text, then) = [s for s in said if s[0].startswith("Saved")]
    assert first == "warning" and "The runtime keeps showing the old page" in kept
    assert then == "success"
