"""One compile of a project, looked at from a timer: the editor stays usable meanwhile, and
the runs that write pages, libraries or tables wait for it (UpdatePagesRun.busy_text)."""

from __future__ import annotations

from PySide6 import QtCore


class CompileRun(QtCore.QObject):
    """A compile of project ``root`` for editor window ``window``."""

    #: the compiler ended (backend.compiler.CompileResult)
    finished = QtCore.Signal(object)
    #: it could not go on (why)
    failed = QtCore.Signal(str)

    #: what the other runs say they wait for
    writes = "Compile"
    #: the compiler goes on when ctgedit closes (UpdatePagesRun.ends_with_editor)
    outlives = True

    def __init__(self, window, root: str):
        super().__init__(window)
        self._window, self._root = window, root
        self._compile = None

    def start(self) -> None:
        """Start the compiler; raises CompileError when it cannot run."""
        from ...backend import compiler
        from .helper_job import POLL_MS
        from . import taskbar, tasks
        from .job_progress import JobProgress
        from .update_run import UpdatePagesRun

        self._compile = compiler.Compile(self._root)
        UpdatePagesRun.writers.append(self)
        self._prog = JobProgress(
            self._window, "Compile", "Compiling project %s…" % self._root, cancel="Cancel", modal=False
        )
        self._token = tasks.begin(
            "compile", "Compiling %s…" % self._root, cancel=self._prog.cancel, window=self._window
        )
        self._bar = taskbar.ProgressReporter(self._prog.prog, self._window)
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self.look)
        self._timer.start()

    def writing(self) -> bool:
        from shiboken6 import isValid

        return self._compile is not None and isValid(self)  # (its window is still there)

    def look(self) -> None:
        """Look at the compiler once (the timer's step)."""
        from . import tasks

        if self._compile is None:
            return
        try:
            result = self._compile.step()
        except Exception as e:  # noqa: BLE001 -- said
            from ...infra.logsetup import note_exception

            note_exception("compile_run.look")
            self._end(ok=False)
            self.failed.emit(str(e))
            return
        if result is not None:
            self._end(ok=result.outcome == "completed" and not result.errors)
            self.finished.emit(result)
            return
        if self._prog.cancelled:
            self._compile.cancel()
            tasks.progress(self._token, 0, 0, "Stopping the compile of %s…" % self._root)
        else:
            self._prog.set(self._prog.head)

    def _end(self, ok: bool) -> None:
        from . import tasks
        from .update_run import UpdatePagesRun

        self._compile = None
        self._timer.stop()
        if self in UpdatePagesRun.writers:
            UpdatePagesRun.writers.remove(self)
        self._bar.finish()
        self._prog.close()
        tasks.end(self._token, ok=ok, tell=False)  # (the window's message says it)
        self.deleteLater()
