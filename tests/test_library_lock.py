"""Every write of a library reads it again under its lock: a pack, a delete, a rename and a
save at the same time keep each other's work."""

import os
import threading

import pytest


@pytest.fixture
def lib(fx_install):
    """FxLib with a deleted element in two of its libraries (something to pack)."""
    from ctgedit.format import element as E

    folder = fx_install.project("FxLib")
    for name in ("fxgenie.ctm", "fxsym.ctl"):
        p = os.path.join(folder, name)
        E.delete_library_element(p, E.LibraryFile.open(p).element_names()[-1])
    return folder


def _moved(path, name=None):
    """An element document of ``path`` with an edit, and its name."""
    from ctgedit.editing import ElementDocument
    from ctgedit.format.element import LibraryFile

    d = ElementDocument.open_element(path, name or LibraryFile.open(path).element_names()[0])
    d.move_objects([d.page.roots()[0]], 7, 7)
    return d


def test_an_element_saved_while_the_libraries_are_packed_is_kept(lib, monkeypatch):
    from ctgedit.format import element as E
    from ctgedit.format import projects as PJ
    from ctgedit.infra import backups

    paths = [os.path.join(lib, n) for n in ("fxgenie.ctm", "fxsym.ctl")]
    docs = [_moved(p) for p in paths]
    want = [d.serialize_element() for d in docs]
    threads = []
    real = backups.backup_file

    def during(folder, kind, path, data=None, **kw):
        # (the first of the two is being packed: both tabs save now)
        if path == paths[0]:
            for d, content in zip(docs, want):
                t = threading.Thread(target=E.store_element, args=(d.path, d.element_name, content))
                t.start()
                threads.append(t)
            threads[1].join(30)
            assert not threads[1].is_alive() and threads[0].is_alive()  # (it waits for its library)
        return real(folder, kind, path, data, **kw)

    monkeypatch.setattr(PJ.backups, "backup_file", during)
    res = PJ.pack_libraries(lib, backup=backups.new_folder("pack"))
    for t in threads:
        t.join(30)
    assert set(paths) <= set(res.packed) and not res.failures
    for d, content in zip(docs, want):
        f = E.LibraryFile.open(d.path)
        assert E.stored_content(f, f.find(d.element_name)) == content


def test_a_pack_is_no_change_of_an_open_element(lib):
    from ctgedit.format import projects as PJ

    p = os.path.join(lib, "fxgenie.ctm")
    d = _moved(p)
    block = d.baseline_block_sha1()
    assert p in PJ.pack_libraries(lib).packed
    assert not d.changed_on_disk() and d.stored_block_sha1() == block
    d.save(expect_stored=True)
    assert not d.dirty


@pytest.mark.parametrize("what", ["delete", "rename"])
def test_a_delete_or_rename_waits_for_a_save_and_keeps_it(lib, what):
    from ctgedit.format import element as E
    from ctgedit.format import projectlock

    p = os.path.join(lib, "fxgenie.ctm")
    first, other = E.LibraryFile.open(p).element_names()[:2]
    d = _moved(p, first)
    content = d.serialize_element()
    args = (
        (E.delete_library_element, p, other)
        if what == "delete"
        else (E.rename_library_element, p, other, "new")
    )
    t = threading.Thread(target=args[0], args=args[1:])
    with projectlock.file(p):
        t.start()
        t.join(0.3)
        assert t.is_alive()
        E.store_element(p, first, content)
    t.join(30)
    f = E.LibraryFile.open(p)
    assert E.stored_content(f, f.find(first)) == content
    assert other not in f.element_names() and ("new" in f.element_names()) is (what == "rename")


def test_a_failed_pack_leaves_a_library_saved_since(lib, monkeypatch):
    from ctgedit.format import element as E
    from ctgedit.format import fileio
    from ctgedit.format import projects as PJ

    p = os.path.join(lib, "fxgenie.ctm")
    d = _moved(p)
    content = d.serialize_element()
    real = fileio.write_atomic

    def write(path, data):
        if path.endswith("fxsym.ctl"):
            E.store_element(p, d.element_name, content)  # (saved after its pack)
            raise OSError(28, "No space left on device")
        return real(path, data)

    monkeypatch.setattr(fileio, "write_atomic", write)
    with pytest.raises(PJ.PackError):
        PJ.pack_libraries(lib)
    f = E.LibraryFile.open(p)
    assert E.stored_content(f, f.find(d.element_name)) == content
