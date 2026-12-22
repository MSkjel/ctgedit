"""Failures at each step of an update of project files: the disk full, a file held by another
program, the process killed (format/journal, format/fileio)."""

import contextlib
import errno
import glob
import os


class Killed(BaseException):
    """The process ended here: nothing after this ran."""


class Faults:
    """Counts the steps an update takes on the disk (journal lines, patches, file writes,
    replaces and renames) and fails one of them: ``with faults.at(k, "kill"): update()``.
    ``fired``: the step was reached. Modes: "kill" (no rollback runs), "full" (that step
    fails once), "stays full" (every later one too)."""

    def __init__(self, monkeypatch):
        from ctgedit.format import dbf, fileio, journal

        self.k, self.mode, self.n, self.fired, self.dead = None, "", 0, False, False
        T = journal.Transaction
        for obj, name in (
            (T, "_line"),
            (journal._Patched, "write"),
            (journal, "replace_file"),
            (journal, "move_file"),
            (journal, "_drop_temps"),
            (fileio, "replace_file"),
            (dbf, "_finish_file"),
        ):
            monkeypatch.setattr(obj, name, self._step(getattr(obj, name)))
        for name in ("commit", "rollback"):
            monkeypatch.setattr(T, name, self._unless_dead(getattr(T, name)))

    def _step(self, real):
        removes = real.__name__ == "_drop_temps"  # (a full disk still removes files)

        def run(*a, **kw):
            if removes and self.mode != "kill":
                return real(*a, **kw)
            self.n += 1
            if self.k is not None and not self.dead:
                if self.n == self.k or (self.mode == "stays full" and self.n > self.k):
                    self.fired = True
                    if self.mode == "kill":
                        self.dead = True
                        raise Killed()
                    raise OSError(errno.ENOSPC, "No space left on device")
            return real(*a, **kw)

        return run

    def _unless_dead(self, real):
        def run(txn, *a):
            if not self.dead:
                return real(txn, *a)
            with contextlib.suppress(OSError):
                if txn._fh is not None:
                    txn._fh.close()
            txn._fh = None
            txn._release_locks()

        return run

    @contextlib.contextmanager
    def at(self, k, mode):
        """Fail step ``k`` (1 = the first); the failure itself is swallowed."""
        self.k, self.mode, self.n, self.fired, self.dead = k, mode, 0, False, False
        try:
            yield self
        except Killed, OSError:
            if not self.fired:
                raise
        finally:
            self.k = None


def files(folder) -> dict:
    """{name: bytes} of the files of ``folder``."""
    return {f.name: f.read_bytes() for f in sorted(folder.iterdir()) if f.is_file()}


def journals() -> list:
    from ctgedit.format import journal

    return sorted(glob.glob(os.path.join(journal.journal_dir(), "*.jnl")))


def recover(folder) -> None:
    """What the next writer of the project does first."""
    from ctgedit.format import journal, projectlock

    with projectlock.project(str(folder)):
        pass
    journal.take_notes()


def hold(path, share: int = 3):
    """A handle on ``path`` as another program has it (``share`` 3 = read and write, no
    delete; 0 = nothing): the function that closes it."""
    import ctypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = ctypes.c_void_p
    h = k32.CreateFileW(ctypes.c_wchar_p(str(path)), 0x80000000, share, None, 3, 0x80, None)
    assert h and h != ctypes.c_void_p(-1).value
    return lambda: k32.CloseHandle(ctypes.c_void_p(h))
