"""An empty or cut page or library says what is wrong with it; an element left with keyboard
commands only is saved."""

import os
import shutil

import pytest


@pytest.mark.parametrize("size, says", [(0, "empty"), (7, "only 7 bytes|ends too early")])
def test_a_page_or_library_too_short_says_so(fx_install, tmp_path, size, says):
    from ctgedit.editing import EditableDocument, ElementDocument
    from ctgedit.format.container import Container
    from ctgedit.format.element import LibraryFile
    from ctgedit.io.updatepages import stale_reason

    lib = os.path.join(fx_install.project("FxLib"), "fxsym.ctl")
    page = fx_install.page("FxShapes")
    for p in (lib, page):
        with open(p, "rb") as fh:
            data = fh.read()[:size]
        with open(p, "wb") as fh:
            fh.write(data)
    for read in (
        lambda: Container.parse(data),
        lambda: LibraryFile(data),
        lambda: LibraryFile.open(lib),
        lambda: ElementDocument.open_element(lib, "fx_box"),
        lambda: EditableDocument.open(page),
        lambda: EditableDocument.from_bytes(data, page),
        lambda: stale_reason(page),
    ):
        with pytest.raises(ValueError, match=says):
            read()


def test_a_library_cut_inside_its_directory_says_so(fx_install):
    from ctgedit.format.element import LibraryFile

    with open(os.path.join(fx_install.project("FxLib"), "fxsym.ctl"), "rb") as fh:
        data = fh.read()[:60]
    with pytest.raises(ValueError, match="cut short"):
        LibraryFile(data)


@pytest.mark.parametrize("lib, name", [("fxmore.ctl", "fx_flash2"), ("fxsym.ctl", "fx_box")])
def test_an_element_left_with_a_keyboard_command_only_is_saved(fx_install, tmp_path, lib, name):
    from ctgedit.editing import ElementDocument
    from ctgedit.format import geometry as G

    path = str(tmp_path / lib)
    shutil.copy(os.path.join(fx_install.project("FxLib"), lib), path)
    d = ElementDocument.open_element(path, name)
    k = d.create_object("animation_keyboard", (10, 10, 60, 30))
    code = d.parsed.page.objects[k].type_code
    d.delete_objects(d.page.roots()[:-1])
    d.save()
    again = ElementDocument.open_element(path, name)
    assert [o.type_code for o in again.parsed.page.objects] == [code]
    # its root has the command's own box, as any group of it
    boxes = [G.parse_geom_header(o.body_raw) for o in again.session.pe.tree]
    assert len(boxes) == 2 and boxes[0].rect1 == boxes[1].rect1 and boxes[0].rect2 == boxes[1].rect2
