"""Undo journal for files we patch in place, replace or move."""

from __future__ import annotations

from ..infra.paths import path_key
from .fileio import move_file, replace_file

import base64
import contextlib
import errno
import glob
import itertools
import json
import os
import shutil
import threading
import time
from typing import Dict, List, Optional, Tuple

_local = threading.local()
_seq = itertools.count(1)
SUFFIX = ".jnl"
#: the notes of the journals recover_project rolled back (take_notes / recover_stale drain it)
_NOTES: List[dict] = []
_NOTES_LOCK = threading.Lock()


class JournalRecoveryError(OSError):
    """A dead writer's journal of a project could not be rolled back (a table it patched
    cannot be written now): nothing may write the project until it is."""


def journal_dir() -> str:
    d = os.environ.get("CTG_JOURNAL_DIR")
    if d:
        return d
    from ..infra.paths import data_dir

    return data_dir("journal")


class _File:
    __slots__ = ("id", "path", "size", "end", "logged")

    def __init__(self, fid: int, path: str, size: int):
        self.id, self.path, self.size, self.end = fid, path, size, size
        self.logged = False  # its 'file' line is in the journal


class Transaction:
    """One journal (created lazily at the first write)."""

    def __init__(self, label: str):
        self.label = label
        self.path: Optional[str] = None
        self._fh = None
        self._files: Dict[str, _File] = {}
        self.depth = 0
        self.written: List[str] = []  # files this transaction changed
        self._temps: List[str] = []  # files that go when it ends, either way
        self._moved: set = set()  # the paths replace() and move() changed
        # the project locks of the folders it writes (released at its end)
        self._locks = contextlib.ExitStack()
        self._locked: set = set()

    def hold(self, folder: str) -> None:
        """Take the project lock of ``folder`` for the rest of the transaction (once)."""
        from . import projectlock

        key = projectlock.key_of(folder)
        if key in self._locked:
            return
        self._locks.enter_context(projectlock.project(folder))
        self._locked.add(key)

    def _release_locks(self) -> None:
        self._locked.clear()
        stack, self._locks = self._locks, contextlib.ExitStack()
        stack.close()

    # -- journal file ------------------------------------------------------------
    def _line(self, obj: dict) -> None:
        if self._fh is None:
            d = journal_dir()
            os.makedirs(d, exist_ok=True)
            self.path = os.path.join(
                d, "%d-%d-%d%s" % (os.getpid(), next(_seq), int(time.time() * 1000), SUFFIX)
            )
            self._fh = open(self.path, "w", encoding="utf-8")
            from ..infra.paths import process_started

            # ('lock': written under the project lock protocol, so recover_project may
            # roll it back whatever its writer's pid says)
            self._fh.write(
                json.dumps(
                    {
                        "op": "begin",
                        "pid": os.getpid(),
                        "started": process_started(),
                        "lock": 1,
                        "label": self.label,
                        "time": time.time(),
                    }
                )
                + "\n"
            )
        self._fh.write(json.dumps(obj) + "\n")
        # to the OS before the data write it protects: a crash of this
        # process then keeps it (fsync would also cover a power cut, at a
        # cost per write)
        self._fh.flush()

    def _file(self, path: str, fh) -> _File:
        key = path_key(path)
        f = self._files.get(key)
        if f is None:
            pos = fh.tell()
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(pos)
            # the journal itself starts with the first WRITE: a file opened
            # for patching and only read (an index lookup) leaves none behind
            f = _File(len(self._files), os.path.abspath(path), size)
            self._files[key] = f
        return f

    def before_write(self, f: _File, fh, n: int) -> None:
        if not f.logged:
            self._line({"op": "file", "id": f.id, "path": f.path, "size": f.size})
            f.logged = True
        pos = fh.tell()
        old = b""
        if pos < f.size:
            old = fh.read(min(n, f.size - pos))
            fh.seek(pos)
        end = max(f.end, pos + n)
        self._line(
            {"op": "w", "id": f.id, "off": pos, "old": base64.b64encode(old).decode("ascii"), "end": end}
        )
        f.end = end
        if f.path not in self.written:
            self.written.append(f.path)

    # -- whole files -----------------------------------------------------------------
    def scratch(self, path: str) -> str:
        """``path``, a file of this transaction's own: it is removed when the transaction
        ends, whichever way (and by the recovery when this process dies)."""
        path = os.path.abspath(path)
        self.hold(os.path.dirname(path))
        self._line({"op": "temp", "path": path})
        self._temps.append(path)
        return path

    def _whole(self, *paths: str) -> None:
        """``paths`` are replaced or moved as whole files: never patched in place too (the
        recovery undoes the moves before the patches)."""
        for p in paths:
            if path_key(p) in self._files:
                raise ValueError("%s is patched in this update" % os.path.basename(p))
            self._moved.add(path_key(p))

    def replace(self, new: str, path: str) -> None:
        """Put the finished file ``new`` in the place of ``path``; ``path`` is there at
        every moment and an undo brings the old one back."""
        path, new = os.path.abspath(path), os.path.abspath(new)
        self.hold(os.path.dirname(path))
        self._whole(path)
        old = self.scratch("%s.%d-%d.old" % (path, os.getpid(), next(_seq)))
        try:
            os.link(path, old)
        except OSError:  # swallow-ok: a file system without hard links: a copy
            shutil.copy2(path, old)
        self._line({"op": "swap", "path": path, "old": old, "size": os.path.getsize(new)})
        replace_file(new, path)
        self.written.append(path)

    def move(self, src: str, dst: str, own: bool = False) -> None:
        """Rename ``src`` to ``dst``, which must not exist. ``own``: ctgedit's own data (the
        earlier versions of a page): no project's file, and one that cannot be put back
        keeps no project waiting."""
        src, dst = os.path.abspath(src), os.path.abspath(dst)
        if not own:
            self.hold(os.path.dirname(src))
            self.hold(os.path.dirname(dst))
        self._whole(src, dst)
        if os.path.exists(dst) and path_key(src) != path_key(dst):
            raise FileExistsError(errno.EEXIST, "There is a file of that name already", dst)
        self._line({"op": "move", "src": src, "dst": dst, "own": int(own)})
        move_file(src, dst)
        self.written.append(dst)

    # -- end -------------------------------------------------------------------------
    def _close_journal(self, committed: bool = False) -> None:
        if self._fh is not None:
            if committed:
                # a journal whose delete then fails (a virus scanner holding
                # it) must never be replayed over the finished update
                with contextlib.suppress(OSError):
                    self._fh.write(json.dumps({"op": "commit"}) + "\n")
                    self._fh.flush()
            with contextlib.suppress(OSError):
                self._fh.close()
            self._fh = None

    def commit(self) -> None:
        try:
            self._close_journal(committed=True)
            # (a file left behind keeps the journal: the next holder of the lock removes it)
            if self.path and _drop_temps(self._temps):
                with contextlib.suppress(OSError):
                    os.remove(self.path)
        finally:
            self._release_locks()

    def rollback(self) -> List[str]:
        """Restore every patched file; returns the files restored. The
        journal is kept when a file could not be restored (the next start
        tries again). The project locks are released after the replay."""
        try:
            self._close_journal()
            if not self.path:
                return []
            log = _read(self.path)
            restored, skipped, errors = _replay(log, check_size=False)
            if not skipped and not errors:
                # (kept when it can be neither removed nor marked: the next holder of the
                # project's lock replays it again, before anything is written)
                _finish(self.path, log)
            return restored
        finally:
            self._release_locks()


class _Patched:
    """A file opened for in-place update whose writes are journaled."""

    def __init__(self, fh, txn: Transaction, f: _File, own: bool):
        self._fh, self._txn, self._f, self._own = fh, txn, f, own
        self.closed_ok = None

    def write(self, data) -> int:
        self._txn.before_write(self._f, self._fh, len(data))
        n = self._fh.write(data)
        # another handle on the same file (and the next pre-image read)
        # must see it
        self._fh.flush()
        return n

    def truncate(self, size=None):
        raise OSError("journaled files cannot be truncated")

    def close(self, ok: bool = True) -> None:
        if self.closed_ok is not None:
            return
        self.closed_ok = ok
        try:
            self._fh.close()
        finally:
            if self._own:
                (self._txn.commit if ok else self._txn.rollback)()

    def __getattr__(self, name):  # read / seek / tell / flush / fileno
        return getattr(self._fh, name)

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        # a file of its own transaction rolls back when its block fails
        self.close(ok=et is None)


def _stack() -> List[Transaction]:
    s = getattr(_local, "stack", None)
    if s is None:
        s = _local.stack = []
    return s


def active() -> Optional[Transaction]:
    s = _stack()
    return s[-1] if s else None


def _pop(txn: Transaction, ok: bool) -> None:
    s = _stack()
    txn.depth -= 1
    if txn.depth > 0:
        return
    if s and s[-1] is txn:
        s.pop()
    if ok:
        txn.commit()
    else:
        txn.rollback()


@contextlib.contextmanager
def transaction(label: str):
    """Journal every :func:`open_patch` write made inside the block (on this
    thread) as ONE unit: an exception rolls every file back, completion
    discards the journal. Nested blocks join the outer one. The files must
    be closed before the block ends (the rollback rewrites them)."""
    cur = active()
    if cur is not None:
        cur.depth += 1
        try:
            yield cur
        finally:
            cur.depth -= 1
        return
    txn = Transaction(label)
    txn.depth = 1
    _stack().append(txn)
    try:
        yield txn
    except BaseException:
        _pop(txn, ok=False)
        raise
    _pop(txn, ok=True)


def open_patch(path: str):
    """``open(path, 'r+b')`` with journaled writes."""
    txn = active()
    own = txn is None
    if own:
        txn = Transaction("patch %s" % os.path.basename(path))
    try:
        if path_key(path) in txn._moved:
            raise ValueError("%s is replaced in this update" % os.path.basename(path))
        txn.hold(os.path.dirname(os.path.abspath(path)))
        fh = open(path, "r+b")
    except BaseException:
        if own:
            txn._release_locks()
        raise
    try:
        f = txn._file(path, fh)
    except BaseException:
        fh.close()
        if own:
            txn.commit()
        raise
    return _Patched(fh, txn, f, own)


# ------------------------------------------------------------------------------ replay
class _Log:
    """A journal file as read: ``head``, the files patched and their writes, the replaced
    and moved files, the files to remove, and whether the update was finished (nothing of
    it is undone then)."""

    def __init__(self) -> None:
        self.head: dict = {}
        self.files: Dict[int, dict] = {}
        self.writes: List[dict] = []
        self.moves: List[dict] = []  # (the 'swap' and 'move' lines, in order)
        self.temps: List[str] = []
        self.done = False

    def folders(self) -> List[str]:
        """The project folders it touches (own data left out)."""
        out = {os.path.dirname(f["path"]) for f in self.files.values()}
        out |= {os.path.dirname(t) for t in self.temps}
        for m in self.moves:
            if m["op"] == "swap":
                out.add(os.path.dirname(m["path"]))
            elif not m.get("own"):
                out |= {os.path.dirname(m["src"]), os.path.dirname(m["dst"])}
        return sorted(out)


def _read(path: str) -> _Log:
    log = _Log()
    torn = False
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh):
            try:
                obj = json.loads(line)
            except ValueError:
                # a torn last line: its write never started (only the commit mark
                # _mark_done adds can follow it)
                torn = True
                continue
            op = obj.get("op")
            if op == "commit":
                log.done = True
                log.writes, log.moves = [], []
                return log
            if torn:
                continue
            if n == 0 and op == "begin":
                log.head = obj
            elif op == "file":
                log.files[obj["id"]] = dict(obj, end=obj["size"])
            elif op == "w" and obj.get("id") in log.files:
                log.writes.append(obj)
                log.files[obj["id"]]["end"] = obj["end"]
            elif op in ("swap", "move"):
                log.moves.append(obj)
            elif op == "temp":
                log.temps.append(obj["path"])
    return log


def _drop_temps(paths) -> bool:
    """Remove the files of a finished (or undone) update that are left; whether all went."""
    left = False
    for p in paths:
        try:
            os.remove(p)
        except FileNotFoundError:
            pass
        except OSError:
            left = True
    return not left


def _mark_done(path: str) -> bool:
    try:
        with open(path, "a", encoding="utf-8") as fh:
            # (a new line first: the journal may end in a torn line)
            fh.write("\n" + json.dumps({"op": "commit"}) + "\n")
        return True
    except OSError:
        return False


def _finish(path: str, log: _Log) -> bool:
    """A journal that was replayed (or needs no replay) never replays again: its left files
    and the journal are removed, or, when another program holds one (a virus scanner), it
    is marked committed. False when neither could be done."""
    if _drop_temps(log.temps):
        try:
            os.remove(path)
            return True
        except FileNotFoundError:
            return True
        except OSError:
            pass
    return log.done or _mark_done(path)


def _undo_moves(log: _Log, check_size: bool) -> Tuple[List[str], List[str], List[str]]:
    """Put the replaced and moved files back, the last first."""
    restored, skipped, errors = [], [], []
    swaps = [m for m in log.moves if m["op"] == "swap" and os.path.exists(m["old"])]
    keep_new = False
    if check_size:
        for m in swaps:
            try:
                size = os.path.getsize(m["path"])
            except OSError:  # swallow-ok: gone: the old one comes back
                continue
            # (another program wrote it since: a table and its index stay as they are)
            keep_new |= size not in (m["size"], os.path.getsize(m["old"]))
    for m in reversed(log.moves):
        try:
            if m["op"] == "swap":
                if not os.path.exists(m["old"]):
                    continue  # (back already)
                if keep_new:
                    skipped.append(m["path"])
                    continue
                replace_file(m["old"], m["path"])
                restored.append(m["path"])
                continue
            there = os.path.exists(m["dst"])
            same = path_key(m["src"]) == path_key(m["dst"])  # (a change of case)
            if there and (same or not os.path.exists(m["src"])):
                move_file(m["dst"], m["src"])
                restored.append(m["src"])
            elif not there and not os.path.exists(m["src"]):
                skipped.append(m["src"])
        except OSError:
            if m.get("own"):
                skipped.append(m["src"])
            else:
                errors.append(m.get("path") or m["src"])
    return restored, skipped, errors


def _replay(log: _Log, check_size: bool) -> Tuple[List[str], List[str], List[str]]:
    """Put the moved files and the pre-images back and truncate files to their original
    length: (restored, skipped -- changed since or gone --, errors -- they cannot be
    written now)."""
    restored, skipped, errors = _undo_moves(log, check_size)
    for fid, f in log.files.items():
        mine = [w for w in log.writes if w["id"] == fid]
        if not mine:
            continue
        try:
            if check_size and not (f["size"] <= os.path.getsize(f["path"]) <= max(f["size"], f["end"])):
                skipped.append(f["path"])
                continue
            with open(f["path"], "r+b") as fh:
                for w in reversed(mine):
                    old = base64.b64decode(w["old"])
                    if old:
                        fh.seek(w["off"])
                        fh.write(old)
                fh.truncate(f["size"])
            restored.append(f["path"])
        except FileNotFoundError:
            skipped.append(f["path"])  # (gone: nothing to put back)
        except OSError:
            errors.append(f["path"])
    return restored, skipped, errors


def _dead(head: dict, path: str = "") -> bool:
    """The journal's writer has ended (neither this process nor a live one). A journal with
    no begin line on disk yet (its writer is between the create and the first flush) is
    told by the pid its file name starts with."""
    from ..infra.paths import pid_alive

    pid = int(head.get("pid") or 0)
    started = int(head.get("started") or 0)
    if not pid and path:
        with contextlib.suppress(ValueError):
            pid = int(os.path.basename(path).split("-", 1)[0])
    return not (pid and pid_alive(pid, started))


def _journals() -> List[str]:
    return sorted(glob.glob(os.path.join(journal_dir(), "*" + SUFFIX)))


def _note(head: dict, restored, skipped, failed=()) -> dict:
    out = {"label": head.get("label", ""), "restored": list(restored), "skipped": list(skipped)}
    if failed:
        out["failed"] = list(failed)
    return out


def recover_project(project_dir: str) -> List[dict]:
    """Roll back unfinished journals for files in ``project_dir``."""
    from . import projectlock

    want = projectlock.key_of(project_dir)
    own = {path_key(t.path) for t in _stack() if t.path}
    name = os.path.basename(os.path.normpath(project_dir))
    notes = []
    for path in _journals():
        if path_key(path) in own:
            continue
        try:
            log = _read(path)
        except OSError:
            continue  # (removed meanwhile: recovered elsewhere)
        folders = log.folders()
        if not folders:
            # (nothing logged yet: a writer of another project may be starting it)
            if _dead(log.head, path) and not log.moves:
                _finish(path, log)
            continue
        keys = {projectlock.key_of(d) for d in folders}
        if want not in keys:
            continue  # (another project's)
        if len(keys) > 1:
            _recover_shared(path, [d for d in folders if projectlock.key_of(d) != want], name)
            continue
        if log.writes or log.moves:
            restored, skipped, errors = _replay(log, check_size=True)
            if errors:
                raise JournalRecoveryError(
                    "An unfinished update of %s by ctgedit could not be undone: %s cannot "
                    "be written now (is Plant SCADA Studio open?)."
                    % (name, ", ".join(os.path.basename(p) for p in errors))
                )
            if restored or skipped:
                notes.append(_note(log.head, restored, skipped))
        if not _finish(path, log):
            raise JournalRecoveryError(
                "An unfinished update of %s by ctgedit was undone, but its journal %s "
                "cannot be removed now." % (name, os.path.basename(path))
            )
    if notes:
        with _NOTES_LOCK:
            _NOTES.extend(notes)
    return notes


#: how long the recovery of an update of several projects waits for each of the others
SHARED_WAIT = 2.0


def _recover_shared(path: str, others: List[str], name: str) -> None:
    """The unfinished journal ``path`` that also touched the projects ``others``: undone
    with their locks held too (the lock of the last one undoes it)."""
    from . import projectlock

    try:
        with contextlib.ExitStack() as st:
            for d in others:
                st.enter_context(projectlock.project(d, timeout=SHARED_WAIT))
            note = _undo(path)
            if note is not None:
                with _NOTES_LOCK:
                    _NOTES.append(note)
    except projectlock.ProjectBusyError as e:
        raise JournalRecoveryError(
            "An unfinished update of %s and other projects by ctgedit could not be undone. %s" % (name, e)
        ) from e


def take_notes() -> List[dict]:
    """The notes of the journals :func:`recover_project` rolled back since the last call
    (a helper's answer carries them)."""
    with _NOTES_LOCK:
        out = list(_NOTES)
        del _NOTES[:]
    return out


def _undo(path: str) -> Optional[dict]:
    """Undo the journal ``path``, the locks of all its projects held: its note, None when
    nothing was undone."""
    try:
        log = _read(path)
    except OSError:  # swallow-ok: undone meanwhile
        return None
    restored, skipped, errors = _replay(log, check_size=True)
    if errors:
        raise JournalRecoveryError(
            "An unfinished update by ctgedit could not be undone: %s cannot be written now "
            "(is Plant SCADA Studio open?)." % ", ".join(os.path.basename(p) for p in errors)
        )
    _finish(path, log)
    return _note(log.head, restored, skipped) if restored or skipped else None


def recover_stale() -> List[dict]:
    """Roll back the journals of processes that died before finishing them."""
    from . import projectlock

    out = []
    for path in _journals():
        try:
            log = _read(path)
        except OSError:
            continue
        if not _dead(log.head, path):
            continue  # still running (this process, too)
        folders = sorted(log.folders(), key=projectlock.key_of)
        try:
            with contextlib.ExitStack() as st:
                for d in folders:
                    st.enter_context(projectlock.project(d, timeout=SHARED_WAIT))
                try:
                    log = _read(path)
                except OSError:
                    continue  # (rolled back when its lock was taken)
                if not _dead(log.head, path) or sorted(log.folders(), key=projectlock.key_of) != folders:
                    continue  # (its writer had only begun: it is alive)
                note = _undo(path)
                if note is not None:
                    out.append(note)
        except projectlock.ProjectBusyError, projectlock.LockCancelled:
            continue
        except JournalRecoveryError as e:
            out.append(_note(log.head, (), (), [str(e)]))
    return take_notes() + out
