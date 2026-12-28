"""Delete and rename pages and library elements."""

from __future__ import annotations

from ..infra.logsetup import note_exception as _note_exc

from .names import name_list, plural


import os
from typing import Callable, List, Optional, Sequence

from PySide6 import QtWidgets
from .messages import choose, notice_box, warn
from .window.texts import command_path

PAGE_FILES = "files"  # delete the page and its files (CtDraw: Yes)
PAGE_PROJECT = "project"  # remove it from the project only (CtDraw: No)

#: before a delete / rename: False cancels; else what to run once it succeeded (the open
#: tabs closed), or True for nothing
BeforeHook = Callable[[str, str, str], object]


def _ask_before(before, kind: str, path: str, element: str):
    """(go on, the step for after a success)."""
    if before is None:
        return True, None
    got = before(kind, path, element)
    return bool(got), (got if callable(got) else None)


def _after(step) -> None:
    if step is not None:
        step()


_KIND_NOUN = {"symbol": "symbol", "genie": "genie", "supergenie": "super genie", "template": "template"}
_LIST_MAX = 8


def _warn(parent, title: str, text: str) -> None:
    warn(parent, title, text)


def _another_run(parent, title: str, what: str) -> bool:
    """A run that reads or writes the projects' files goes on (a compile, Update Pages ...):
    said, and ``what`` waits."""
    from .jobs.update_run import UpdatePagesRun

    why = UpdatePagesRun.busy_text(what)
    if why:
        _warn(parent, title, why)
    return bool(why)


def _notice(parent, title: str, text: str) -> None:
    """A NON-blocking notice (the deletion is done; this is a caveat)."""
    notice_box(parent, title, text).show()


def _builder_notice(parent, text: str) -> None:
    """The notice that the Graphics Builder still holds the old elements, with its Close
    Graphics Builder button (ui/builder_close)."""
    from .builder_close import add_close_button, auto_close

    window = parent.window() if parent is not None else None
    text = auto_close(window, text)  # (the option: the builder is closed instead)
    if not text:
        return
    box = notice_box(parent, "Close the Graphics Builder", text)
    add_close_button(box, window)
    box.show()


def _page_stem(path: str) -> str:
    return os.path.splitext(os.path.basename(path))[0]


def _project_name(path: str) -> str:
    return os.path.basename(os.path.dirname(os.path.abspath(path)))


def _open_in_builder(project: str, page: str) -> bool:
    try:
        from ..backend.graphics_builder import open_pages

        return any(p.lower() == project.lower() and n.lower() == page.lower() for p, n in open_pages())
    except Exception:  # noqa: BLE001  # swallow-ok: a hint only, CtDraw may not be running
        return False


def touch_catalog(catalog, directory: str) -> None:
    """The page and library lists read ``directory`` again (its pages or libraries changed)."""
    try:
        if catalog is None:
            from ..io.catalog import catalog_for

            catalog = catalog_for()
        catalog.touch(directory)
    except Exception:  # noqa: BLE001
        _note_exc("lifecycle.touch_catalog")
        pass


# --------------------------------------------------------------------------- pages
def _say_openers(box, path: str, info: str) -> None:
    """The Delete question says what opens the page at ``path``, with the places behind Show
    Details. The other pages are read by the helper process while the question shows."""
    from shiboken6 import isValid

    from ..features import find_replace as FR
    from ..features.page_links import openers
    from ..infra.paths import data_dir
    from ..io.catalog import catalog_for
    from ..workers import find_worker as FW
    from .jobs.helper_job import HelperJob

    dirs = [p.dir for p in catalog_for().compiled_with(os.path.dirname(path))]
    opts = FR.FindOptions(
        _page_stem(path),
        scopes=frozenset((FR.SCOPE_EXPR, FR.SCOPE_PARAM, FR.SCOPE_PAGE)),
        inside_templates=True,
    )
    req = {
        "format": FW.FORMAT,
        "mode": "find",
        "projects": dirs,
        "skip": [path],
        "options": FW.options_to_json(opts),
    }
    job = HelperJob(
        box.parent(), FW.command, req, data_dir("find"), label="Delete Page", task=False, tell=False
    )

    def found(res: dict) -> None:
        job.deleteLater()
        if not isValid(box) or not box.isVisible():
            return
        said = "What opens it could not be read."
        if not res.get("error"):
            got = openers(path, dirs, res["rows"])
            n = len(got.pages), got.menu_items
            what = " and ".join(plural(k, w) for k, w in zip(n, ("page", "menu item")) if k)
            said = "%s %s it." % (what or "No page or menu item", "open" if sum(n) > 1 else "opens")
            if res.get("failed"):
                said += " %s could not be read." % plural(len(res["failed"]), "page")
            if got.places:
                box.setDetailedText("\n".join(got.places))
        box.setInformativeText("%s\n\n%s" % (said, info))

    job.finished.connect(found)
    box.finished.connect(job.stop)
    if job.start():
        box.setInformativeText("Looking for what opens it…\n\n" + info)


def ask_delete_page(parent, path: str) -> Optional[str]:
    """CtDraw's page Delete question with explicit buttons: PAGE_FILES,
    PAGE_PROJECT or None (cancel)."""
    name, proj = _page_stem(path), _project_name(path)
    info = (
        "Delete Page and Files deletes %s.ctg and its files. Remove from Project Only "
        "keeps %s.ctg on disk." % (name, name)
    )
    if name.startswith("!"):
        info += "\n\nThis is a system page (!). Objects that open it at runtime stop working."
    if _open_in_builder(proj, name):
        info += "\n\nIt is open in the Graphics Builder. Close it there without saving."
    info += "\n\nA backup is made first. Compile the project afterwards."
    files, project = "Delete Page and Files", "Remove from Project Only"
    got = choose(
        parent,
        "Delete Page",
        "Delete page '%s' from project '%s'?" % (name, proj),
        [files, project],
        detail=info,
        destructive=files,
        made=lambda box: _say_openers(box, path, info),
    )
    return PAGE_FILES if got == files else PAGE_PROJECT if got == project else None


def delete_page(
    parent, path: str, *, before: Optional[BeforeHook] = None, ask: Optional[Callable] = None, catalog=None
) -> Optional[dict]:
    """Ask, then delete page ``path`` (see :func:`ctgedit.io.project.delete_page`).
    Returns its report, or None when cancelled / refused."""
    if _another_run(parent, "Delete Page", "Delete the page"):
        return None
    choice = (ask or ask_delete_page)(parent, path)
    if choice not in (PAGE_FILES, PAGE_PROJECT):
        return None
    go, after = _ask_before(before, "page", path, "")
    if not go:
        return None
    rep = _delete_page_now(parent, path, choice == PAGE_FILES, catalog, "Delete Page")
    if rep is None:
        return None
    _after(after)  # (removed from the project: its tabs close now, not before)
    _report_left_files(parent, "Delete Page", path, rep)
    return rep


def _report_left_files(parent, title: str, path: str, rep: dict) -> None:
    if rep["errors"]:
        _warn(
            parent,
            title,
            "'%s' was removed from project '%s', but these files could not be deleted:\n\n%s"
            "\n\nDelete them in Explorer."
            % (_page_stem(path), _project_name(path), "\n".join(rep["errors"])),
        )


def _delete_page_now(
    parent, path: str, files: bool, catalog, title: str, moved_to: str = ""
) -> Optional[dict]:
    """Back up, then delete page ``path`` (``moved_to``: it is that file now): its report, or
    None (said)."""
    from ..io.project import delete_page as _delete_page
    from ..io.updatepages import backup_page_for_delete

    pdir = os.path.dirname(os.path.abspath(path))
    name = _page_stem(path)
    try:
        backup = backup_page_for_delete(path)
    except OSError as e:
        # (the project database is busy: another ctgedit process is writing it)
        _warn(parent, title, "Page '%s' was not deleted: %s" % (name, e))
        return None
    if backup is None and os.path.exists(path):
        _warn(
            parent,
            title,
            "Page '%s' was not deleted: no backup of it could be made (in %s)."
            % (name, os.path.dirname(os.path.dirname(path))),
        )
        return None
    try:
        rep = _delete_page(pdir, name, files=files, moved_to=moved_to)
        rep["backup"] = backup
    except PermissionError as e:
        _warn(
            parent,
            title,
            "Page '%s' could not be deleted: the project database is locked (%s).\n\n"
            "Close Plant SCADA Studio or wait for the compile, then try again." % (name, e),
        )
        return None
    except (OSError, ValueError) as e:
        _warn(parent, title, "Page '%s' could not be deleted: %s" % (name, e))
        return None
    finally:
        touch_catalog(catalog, pdir)
    return rep


# --------------------------------------------------------------------------- move a page
def move_targets(path: str, catalog=None) -> List[tuple]:
    """(label, folder) of the projects page ``path`` can move to: the registered projects
    of the live install with a pages.DBF, not its own. Labels name the folder when two
    projects share a name."""
    from ..infra.paths import path_key

    try:
        if catalog is None:
            from ..io.catalog import catalog_for

            catalog = catalog_for()
        projects = catalog.projects()
    except Exception:  # noqa: BLE001
        _note_exc("lifecycle.move_targets")
        return []
    own = path_key(os.path.dirname(os.path.abspath(path)))
    ps = [p for p in projects if p.registered and p.has_pages_dbf and not p.is_folder and p.key != own]
    names = [p.name.lower() for p in ps]
    return [(p.name if names.count(p.name.lower()) == 1 else "%s (%s)" % (p.name, p.dir), p.dir) for p in ps]


def ask_move_page(parent, path: str, targets: List[tuple]) -> Optional[str]:
    """The project folder to move page ``path`` to, or None (cancelled)."""
    name, proj = _page_stem(path), _project_name(path)
    if not targets:
        _warn(parent, "Move Page", "There is no other project to move '%s' to." % name)
        return None
    dlg = QtWidgets.QInputDialog(parent)
    dlg.setWindowTitle("Move Page")
    dlg.setLabelText(
        "Move page '%s' from project '%s' to:\n\n"
        "A backup is made first. Pages that open it by name find it only where the new "
        "project is included. Compile both projects afterwards." % (name, proj)
    )
    dlg.setComboBoxItems([t[0] for t in targets])
    dlg.setComboBoxEditable(False)
    dlg.setOkButtonText("Move")
    if dlg.exec() != QtWidgets.QDialog.Accepted:
        return None
    label = dlg.textValue()
    return next((d for t, d in targets if t == label), None)


def move_page(
    parent, path: str, *, before: Optional[BeforeHook] = None, ask: Optional[Callable] = None, catalog=None
) -> Optional[str]:
    """Move page ``path`` to another project: saved there (its pages.DBF row and keyboard
    rows copied, as Save As does), then deleted here with a backup. The page stays here, and
    the copy goes, unless the other project took all of it. The new path, or None."""
    from ..editing import EditableDocument
    from ..editing_base import check_page_name

    if _another_run(parent, "Move Page", "Move the page"):
        return None
    target = (ask or ask_move_page)(parent, path, move_targets(path, catalog))
    if not target:
        return None
    name = _page_stem(path)
    dest = os.path.join(target, name + ".ctg")
    if os.path.exists(dest):
        _warn(
            parent,
            "Move Page",
            "Project '%s' already has a page '%s'. Rename one of them first." % (_project_name(dest), name),
        )
        return None
    try:
        check_page_name(name, target)
    except ValueError as e:
        _warn(parent, "Move Page", "Page '%s' cannot be moved there: %s" % (name, e))
        return None
    go, after = _ask_before(before, "page", path, "")
    if not go:
        return None
    try:
        doc = EditableDocument.open(path)
        if doc.damage:  # (the copy would hold only what could be read)
            raise ValueError("it is damaged (%s). Restore it from a backup first." % doc.damage[0])
        doc.save(dest)
    except Exception as e:  # noqa: BLE001
        _note_exc("lifecycle.move_page", path=path, target=target)
        _warn(parent, "Move Page", "Page '%s' was not moved: %s" % (name, e))
        return None
    finally:
        touch_catalog(catalog, target)
    lost = _not_taken_over(doc, path, dest)
    rep = None if lost else _delete_page_now(parent, path, True, catalog, "Move Page", dest)
    if rep is None:
        said = "Page '%s' was not moved%s" % (name, ": " + lost if lost else ".")
        if not _take_back(doc, dest):
            said += "\n\nThe copy in project '%s' could not be removed. Delete it there." % _project_name(
                dest
            )
        touch_catalog(catalog, target)
        _warn(parent, "Move Page", said)
        return None
    _after(after)  # (the old file is gone: its tabs show a page that moved)
    _report_left_files(parent, "Move Page", path, rep)
    if doc.save_warning:
        _warn(parent, "Move Page", doc.save_warning)
    return dest


def _not_taken_over(doc, path: str, dest: str) -> str:
    """Why the page saved at ``dest`` is not all of the page at ``path`` yet: its project
    did not register it, or has no place for some of its properties. '' when it is."""
    from ..io import pgregister
    from ..io.project import Project

    if doc.record_refused or doc.rows_pending or not doc.page_record_registered():
        return doc.save_warning or "project '%s' did not register it." % _project_name(dest)
    name = _page_stem(path)
    src, dst = os.path.dirname(os.path.abspath(path)), os.path.dirname(os.path.abspath(dest))
    try:
        old, new = Project(src).read_page_record(name) or {}, Project(dst).read_page_record(name) or {}
        keys = [pgregister.page_keyboard_rows(d, name) for d in (src, dst)]
    except (OSError, ValueError, KeyError) as e:
        return "its properties could not be compared: %s" % e
    lost = [k for k, v in old.items() if v.strip() and (new.get(k) or "").strip() != v.strip()]
    if len(keys[0]) != len(keys[1]):
        lost.append("keyboard commands")
    if lost:
        return "project '%s' cannot store its %s." % (_project_name(dest), name_list(lost, _LIST_MAX))
    return ""


def _take_back(doc, dest: str) -> bool:
    """Remove the page ``doc`` just saved at ``dest`` again, its rows too; False when it is
    still there."""
    from ..io import pendingrows
    from ..io.project import delete_page as _delete_page

    if not doc.record_refused:
        try:
            return not _delete_page(os.path.dirname(dest), _page_stem(dest))["errors"]
        except (OSError, ValueError) as e:
            _note_exc("lifecycle.take_back", path=dest, why=str(e))
            return False
    pendingrows.clear(dest)  # (no row was written)
    gone = True
    for p in (dest, os.path.splitext(dest)[0] + ".ctF"):
        try:
            os.remove(p)
        except FileNotFoundError:
            pass
        except OSError:
            gone = False
    return gone


# --------------------------------------------------------------------------- elements
def _kind(lib_path: str, element: str) -> str:
    from ..format.element import element_kind

    return _KIND_NOUN.get(element_kind(lib_path, element), "element")


def _is_system_library(lib_path: str) -> bool:
    from ..format.projects import IMPLICIT_INCLUDE_PROJECTS

    return _project_name(lib_path).lower() in {n.lower() for n in IMPLICIT_INCLUDE_PROJECTS}


def _ref(lib_path: str, element: str) -> str:
    return "%s.%s" % (os.path.splitext(os.path.basename(lib_path))[0], element)


def element_usage(lib_path: str, element: str, catalog=None) -> List:
    """The page entries that place ``library.element`` ([] when unknown)."""
    try:
        if catalog is None:
            from ..io.catalog import catalog_for

            catalog = catalog_for()
        return catalog.element_usage(lib_path, element)
    except Exception:  # noqa: BLE001 -- the warning is a hint, never a blocker
        _note_exc("lifecycle.element_usage")
        return []


def element_holders(lib_path: str, element: str) -> List[str]:
    """'library.element (project)' of the library elements that place ``element``
    ([] when unknown)."""
    try:
        from ..io import genieusage as GU

        index = GU.build_index(GU.scope_projects(lib_path), pages=False)
        users = index.usage(lib_path, element).direct()
        return ["%s (%s)" % (u.ref.label, u.ref.project) for u in users]
    except Exception:  # noqa: BLE001 -- the warning is a hint, never a blocker
        _note_exc("lifecycle.element_holders", library=lib_path)
        return []


SUPER_NOTE = "The pages and genies that open a super genie are not listed."


def usage_text(usage: List, lib_path: str = "", element: str = "", holders: Sequence[str] = ()) -> str:
    """'It is placed on 3 pages: A, B and C.' and the library elements that use it (the first
    few named); for a super genie, a note that its runtime uses cannot be listed."""
    note = ("\n\n" + SUPER_NOTE) if lib_path and _kind(lib_path, element) == "super genie" else ""
    out = []
    if usage:
        names = ["%s (%s)" % (e.name, e.project) for e in usage]
        out.append("It is placed on %s: %s." % (plural(len(usage), "page"), name_list(names, _LIST_MAX)))
    if holders:
        n = plural(len(holders), "library element")
        out.append("It is used in %s: %s." % (n, name_list(holders, _LIST_MAX)))
    if not out:
        out = ["No page or library element of its project, or of the projects that include it, uses it."]
    return "\n\n".join(out) + note


def ask_delete_element(parent, lib_path: str, element: str, usage: List) -> bool:
    """Delete or Cancel (Enter) before a library element is deleted, with the pages and the
    library elements that use it."""
    holders = element_holders(lib_path, element)
    info = usage_text(usage, lib_path, element, holders)
    if usage or holders:
        info += "\n\nThey keep what they show now, but their link is broken."
    if _is_system_library(lib_path):
        info += "\n\n%s is in the %s project, which every project includes." % (
            os.path.basename(lib_path),
            _project_name(lib_path),
        )
    info += "\n\nThe element is marked deleted in its library; %s frees its space." % command_path(
        parent, "act_pack_libs", "Pack Libraries"
    )
    return (
        choose(
            parent,
            "Delete %s" % _kind(lib_path, element).title(),
            "Delete %s '%s' from %s?"
            % (_kind(lib_path, element), _ref(lib_path, element), os.path.basename(lib_path)),
            ["Delete"],
            detail=info,
            warning=bool(usage or holders),
            destructive="Delete",
            details="\n".join(["%s / %s" % (e.project, e.name) for e in usage] + holders)
            if max(len(usage), len(holders)) > _LIST_MAX
            else "",
        )
        == "Delete"
    )


def _library_written(lib_path: str, catalog) -> str:
    from ..editing import ctdraw_cache_warning, libraries_changed

    libraries_changed()
    touch_catalog(catalog, os.path.dirname(os.path.abspath(lib_path)))
    return ctdraw_cache_warning()


def delete_element(
    parent,
    lib_path: str,
    element: str,
    *,
    before: Optional[BeforeHook] = None,
    ask: Optional[Callable] = None,
    catalog=None,
) -> bool:
    """Warn about what uses it, ask, then delete ``element`` from its
    library (marked deleted until Pack Libraries). True when deleted."""
    if _another_run(parent, "Delete", "Delete the element"):
        return False
    usage = element_usage(lib_path, element, catalog)
    if not (ask or ask_delete_element)(parent, lib_path, element, usage):
        return False
    go, after = _ask_before(before, "element", lib_path, element)
    if not go:
        return False
    from ..format.element import delete_library_element

    try:
        ok = delete_library_element(lib_path, element)
    except OSError as e:
        _warn(
            parent,
            "Delete",
            "%s could not be deleted: %s\n\nClose the library in other programs and try again."
            % (_ref(lib_path, element), e.strerror or e),
        )
        return False
    if not ok:
        _warn(
            parent,
            "Delete",
            "%s is no longer in %s. It may have been deleted or renamed."
            % (_ref(lib_path, element), os.path.basename(lib_path)),
        )
        return False
    _after(after)
    note = _library_written(lib_path, catalog)
    if note:
        _builder_notice(parent, note)
    return True


def ask_element_name(parent, lib_path: str, element: str, usage: List) -> Optional[str]:
    """The new name (validated, not yet taken), or None."""
    from ..format.element import LibraryFile, check_element_name

    prompt = "New name for %s %s:" % (_kind(lib_path, element), _ref(lib_path, element))
    holders = element_holders(lib_path, element)
    if usage or holders:
        prompt += "\n\n%s\n\nThey keep the old name and lose their link." % usage_text(usage, holders=holders)
    if _kind(lib_path, element) == "super genie":
        prompt += "\n\n" + SUPER_NOTE + " Cicode that opens it by the old name stops working."
    text = element
    while True:
        from .messages import ask_text

        text = ask_text(parent, "Rename %s" % _kind(lib_path, element).title(), prompt, text)
        if text is None:
            return None
        new = text.strip()
        if new == element:
            return None
        err = check_element_name(new)
        if not err:
            try:
                other = LibraryFile.open(lib_path).find(new)
            except OSError:
                other = None
            if other is not None and other.name.lower() != element.lower():
                err = "%s already has an element named '%s'." % (os.path.basename(lib_path), new)
        if not err:
            return new
        _warn(parent, "Rename", err)


def rename_element(
    parent,
    lib_path: str,
    element: str,
    *,
    before: Optional[BeforeHook] = None,
    ask: Optional[Callable] = None,
    catalog=None,
) -> Optional[str]:
    """Ask for a new name, then rename ``element`` in its library. Returns the
    name written (a super genie keeps '@SUPER'), or None."""
    if _another_run(parent, "Rename", "Rename the element"):
        return None
    usage = element_usage(lib_path, element, catalog)
    new = (ask or ask_element_name)(parent, lib_path, element, usage)
    if not new or new == element:
        return None
    go, after = _ask_before(before, "element", lib_path, element)
    if not go:
        return None
    from ..format.element import rename_library_element

    try:
        written = rename_library_element(lib_path, element, new)
    except (KeyError, ValueError) as e:
        _warn(
            parent,
            "Rename",
            "%s could not be renamed: %s" % (_ref(lib_path, element), e.args[0] if e.args else e),
        )
        return None
    except OSError as e:
        _warn(
            parent,
            "Rename",
            "%s could not be renamed: %s\n\nClose the library in other programs and try again."
            % (_ref(lib_path, element), e.strerror or e),
        )
        return None
    _after(after)
    note = _library_written(lib_path, catalog)
    if note:
        _builder_notice(parent, note)
    return written
