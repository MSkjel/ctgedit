"""Run a job in a helper process and watch it from the GUI."""

from __future__ import annotations

from ...infra.paths import folder_key, path_key


import contextlib
import json
import os
import tempfile
import time
from typing import Callable, List, Optional

from PySide6 import QtCore, QtWidgets

from ...workers.batchjob import finish_unfinished, read_records, saved_before_end

#: ms between looks at a helper's progress
POLL_MS = 300
#: ms a helper that only reads has to stop by itself (HelperJob ``reads``)
STOP_MS = 300


class HelperJob(QtCore.QObject):
    """One helper process run."""

    progress = QtCore.Signal(int, int, str)
    finished = QtCore.Signal(dict)

    def __init__(
        self,
        parent,
        command: Callable[[str, str], List[str]],
        request: dict,
        folder: str,
        skip_paths: Optional[Callable[[], List[str]]] = None,
        label: str = "job",
        task: bool = True,
        stream: bool = False,
        tell: bool = True,
        writes: str = "",
        reads: bool = False,
        idle: bool = False,
    ):
        """``writes``: the name of a job that writes pages, libraries or tables (the other
        runs wait for it: UpdatePagesRun.writers); the answer of one that failed has what it
        saved before (batchjob.saved_before_end). ``reads``: it writes none, so Stop ends its
        process when it does not stop at once; the answer is then {'format', 'stopped'} and
        what it streamed. ``idle``: a job that reads, ended when another helper starts
        (infra/workers.start)."""
        super().__init__(parent)
        assert not (writes and (reads or idle))
        self.writes = writes
        self._reads, self._idle = reads or idle, idle
        self._command, self._request, self._folder = command, dict(request), folder
        self._skip = skip_paths or (lambda: [])
        self._skip_written: Optional[str] = None
        self.label = label
        self._proc = None
        self._timer = None
        self._began = 0.0
        self._files: dict = {}
        self._paths: List[str] = []
        self.stopping = False
        #: shown as a background task in the status bar (ui/jobs/tasks.py; HelperJobs shows one
        #: task for its parts)
        self._show_task = task
        self._stream, self._tell = stream or bool(writes), tell
        self.task: Optional[int] = None
        #: the records read so far (:meth:`new_records`); the last ones are read at the end,
        #: before the files go, and wait in ``_unread`` for the next look
        self._tail = RecordTail()
        self._unread: List[dict] = []

    def start(self) -> bool:
        """Start the helper; False (logged) when it could not start."""
        from ...infra import workers

        try:
            os.makedirs(self._folder, exist_ok=True)
            fd, req = tempfile.mkstemp(prefix="%d-" % os.getpid(), suffix=".json", dir=self._folder)
            os.close(fd)
            base = req[:-5]
            self._files = {
                "progress_file": base + ".progress",
                "skip_file": base + ".skip",
                "cancel_file": base + ".cancel",
            }
            if self._stream:
                self._files["records_file"] = base + ".records"
            self._write_skip()
            with open(req, "w", encoding="utf-8") as fh:
                json.dump(dict(self._request, **self._files), fh)
            self._answer = base + ".answer.json"
            self._paths = [req, self._answer] + list(self._files.values())
            self._began = time.time()
            self._proc = workers.start(self._command(req, self._answer), idle=self._idle)
            if not self._idle:
                workers.track("pages", self._proc)
        except Exception:  # noqa: BLE001
            from ...infra import logsetup

            logsetup.note_exception("helper_job.start")
            return False
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self._poll)
        self._timer.start()
        if self._show_task:
            self.task = begin_task(self, self.label)
        if self.writes:
            from .update_run import UpdatePagesRun

            UpdatePagesRun.writers.append(self)
        return True

    def busy(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def writing(self) -> bool:
        """It runs, or its answer is not read yet (never, once its window is gone)."""
        from shiboken6 import isValid

        return self.busy() or (self._proc is not None and isValid(self))

    def new_records(self) -> List[dict]:
        """The records the helper appended since the last look (``stream``; [] without),
        those it wrote after the last poll before it ended too (read before its files
        go)."""
        out, self._unread = self._unread, []
        path = self._files.get("records_file", "") if self._proc is not None else ""
        if path:
            out += self._tail.take([path])
        return out

    def stop(self) -> None:
        """Ask the helper to stop after the page it is on; one that only reads is ended."""
        if self.busy():
            self.stopping = True
            with contextlib.suppress(OSError):
                open(self._files["cancel_file"], "w").close()
            if self._reads:
                QtCore.QTimer.singleShot(STOP_MS, self, self._end)
            if self.task is not None:
                from . import tasks

                tasks.progress(self.task, 0, 0, "Stopping %s…" % self.label.lower())

    def _end(self) -> None:
        if self.busy():
            self._proc.kill()
        self.finish_now()

    def wait(self, seconds: float = 30) -> None:
        if self._proc is not None:
            with contextlib.suppress(Exception):
                self._proc.wait(seconds)

    def finish_now(self, seconds: float = 60) -> None:
        """Wait for the helper to end, then give its answer (``finished``) now."""
        self.wait(seconds)
        self._poll()

    def _write_skip(self) -> None:
        skip = "\n".join(self._skip())
        if skip == self._skip_written:
            return
        with contextlib.suppress(OSError):
            with open(self._files["skip_file"], "w", encoding="utf-8") as fh:
                fh.write(skip)
            self._skip_written = skip

    def _poll(self) -> None:
        if self._proc is None:
            return
        if self._proc.poll() is None:
            self._write_skip()
            with contextlib.suppress(OSError, ValueError, KeyError):
                with open(self._files["progress_file"], encoding="utf-8") as fh:
                    pr = json.load(fh)
                self.progress.emit(int(pr["i"]), int(pr["n"]), str(pr["name"]))
                if self.task is not None and not self.stopping:
                    from . import tasks

                    tasks.progress(self.task, int(pr["i"]) + 1, int(pr["n"]))
            return
        self._timer.stop()
        try:
            with open(self._answer, encoding="utf-8") as fh:
                res = json.load(fh)
        except OSError, ValueError:
            if self._idle or (self._reads and self.stopping):
                res = {"format": self._request.get("format"), "stopped": True}
            else:
                res = {"error": "the helper gave no answer"}
        if self._stream:
            # (read before the files go: the records of a helper that died are all there is)
            res["streamed"] = read_records(self._files.get("records_file", ""))
            self._unread += self._tail.take([self._files.get("records_file", "")])
            if self.writes and res.get("error"):
                res = {**saved_before_end(finish_unfinished(res["streamed"], self._began)), **res}
        for x in self._paths:
            with contextlib.suppress(OSError):
                os.remove(x)
        self._proc = None
        if res.get("error"):
            from ...infra import logsetup

            logsetup.get("helpers").warning(
                "%s failed: %s\n%s", self.label, res["error"], res.get("trace", "")
            )
        end_task(self.task, self.label, res, self.stopping, tell=self._tell)
        self.task = None
        self.finished.emit(res)


class HelperJobs(QtCore.QObject):
    """Several helper runs on parts of one request, seen as one job."""

    progress = QtCore.Signal(int, int, str)
    finished = QtCore.Signal(dict)

    def __init__(
        self,
        parent,
        command: Callable[[str, str], List[str]],
        request: dict,
        folder: str,
        parts: int,
        total: int,
        merge: Callable[[List[dict]], dict],
        skip_paths: Optional[Callable[[], List[str]]] = None,
        label: str = "job",
        stream: bool = False,
        task: bool = True,
        tell: bool = True,
        fewer_ok: bool = False,
        reads: bool = False,
    ):
        super().__init__(parent)
        self.label = label
        self._total, self._merge = total, merge
        self._jobs = [
            HelperJob(
                self,
                command,
                dict(request, part=[k, parts]),
                folder,
                skip_paths=skip_paths,
                label="%s (%d of %d)" % (label, k + 1, parts),
                task=False,
                stream=stream,
                reads=reads,
            )
            for k in range(parts)
        ]
        self._done: dict = {}
        self._seen: dict = {}
        self.stopping = False
        self._show_task, self._tell = task, tell
        self._fewer_ok = fewer_ok
        #: the parts that started (:meth:`start`)
        self.started = 0
        self.task: Optional[int] = None

    def start(self) -> bool:
        """Start every part; False when one could not start: the started ones are stopped,
        or (``fewer_ok``, at least one started) they go on alone and this is True."""
        for k, job in enumerate(self._jobs):
            job.progress.connect(lambda i, n, name, k=k: self._part_progress(k, i, name))
            job.finished.connect(lambda res, k=k: self._part_finished(k, res))
            if not job.start():
                if self._fewer_ok and k:
                    self._jobs = self._jobs[:k]
                    break
                for j in self._jobs[:k]:
                    j.stop()
                self._jobs = []
                return False
            self.started = k + 1
        if self._show_task:
            self.task = begin_task(self, self.label)
        return True

    def busy(self) -> bool:
        return any(j.busy() for j in self._jobs)

    def new_records(self) -> List[dict]:
        """The records every part appended since the last look (HelperJob.new_records:
        an ended part's last ones too)."""
        return [r for j in self._jobs for r in j.new_records()]

    def stop(self) -> None:
        """Ask every part to stop after the item it is on."""
        if self.busy():
            self.stopping = True
            for j in self._jobs:
                j.stop()
            if self.task is not None:
                from . import tasks

                tasks.progress(self.task, 0, 0, "Stopping %s…" % self.label.lower())

    def wait(self, seconds: float = 30) -> None:
        for j in self._jobs:
            j.wait(seconds)

    def finish_now(self, seconds: float = 60) -> None:
        """Wait for every part to end, then give the answer (``finished``) now."""
        for j in self._jobs:
            j.finish_now(seconds)

    def _part_progress(self, k: int, i: int, name: str) -> None:
        self._seen[k] = i + 1
        done = sum(self._seen.values())
        self.progress.emit(done - 1, self._total, name)
        if self.task is not None and not self.stopping:
            from . import tasks

            tasks.progress(self.task, done, self._total)

    def _part_finished(self, k: int, res: dict) -> None:
        self._done[k] = res
        if len(self._done) == len(self._jobs):
            merged = self._merge([self._done[j] for j in range(len(self._jobs))])
            end_task(self.task, self.label, merged, self.stopping, tell=self._tell)
            self.task = None
            self.finished.emit(merged)


# -- what a job that changes closed pages leaves (Find / Replace, Duplicate Pictures,
#    Replace Genie: batchjob.edit_pages reads them from the request)
def builder_open_pages() -> List[list]:
    """[project, page] of the pages open in the Graphics Builder (the request's
    'builder_open'); [] when it is not running."""
    try:
        from ...backend.graphics_builder import open_pages

        return [list(x) for x in open_pages()]
    except Exception:  # noqa: BLE001 -- swallow-ok: no Graphics Builder running
        return []


def open_documents(dirs, elements: bool = False) -> list:
    """(window, document) of the pages (``elements`` False) or library elements (True) of
    these project folders open in an editor window (an earlier version is not its page)."""
    from .. import main_window as MW
    from ...editing import ElementDocument
    from ..dialog.history_versions import is_version

    want = {path_key(d) for d in dirs}
    out = []
    for w in list(MW.MainWindow.instances):
        for e in getattr(w, "_docs", ()):
            d = e.get("doc")
            path = getattr(d, "path", "") or ""
            if (
                d is None
                or not path
                or not hasattr(d, "parsed")
                or isinstance(d, ElementDocument) != elements
                or is_version(d)
            ):
                continue
            if folder_key(path) in want:
                out.append((w, d))
    return out


class RecordTail:
    """The records a helper appended to its records files since the last look (the
    progress figures of Update Pages: ui/jobs/run_stats). Only complete lines count; a line being
    written is read at the next look. Never raises."""

    def __init__(self):
        self._offsets: dict = {}

    def take(self, paths) -> List[dict]:
        out: List[dict] = []
        for path in paths:
            at = self._offsets.get(path, 0)
            try:
                with open(path, "rb") as fh:
                    fh.seek(at)
                    data = fh.read()
            except OSError:  # swallow-ok: not written yet, or removed at the end
                continue
            end = data.rfind(b"\n") + 1
            if end <= 0:
                continue
            self._offsets[path] = at + end
            for line in data[:end].splitlines():
                try:
                    rec = json.loads(line.decode("utf-8"))
                except ValueError:  # swallow-ok: not a record
                    continue
                if isinstance(rec, dict):
                    out.append(rec)
        return out


def begin_task(job, label: str) -> Optional[int]:
    """The job's background task (its editor window: the one its dialog belongs to)."""
    from . import tasks

    return tasks.begin("helper:%s" % label, "%s…" % label, cancel=job.stop, window=job.parent())


def end_task(token: Optional[int], label: str, res: dict, stopped: bool, tell: bool = True) -> None:
    """The job ended: failed (the error said in the window's messages), stopped, or done.
    ``tell`` False: the job's own window says its result (no message)."""
    if token is None:
        return
    from . import tasks

    t = tasks.registry().tasks.get(token)
    if t is not None and stopped:
        t.cancelled = True
    err = (res or {}).get("error")
    tasks.end(
        token,
        ok=not err,
        summary=("%s failed: %s." % (label, str(err).rstrip(".")))
        if err
        else summary_of(label, res or {}, stopped),
        tell=tell,
    )


class DialogJob:
    """A dialog's helper run (HelperJob / HelperJobs): its progress on the dialog's status line,
    a Stop button shown while it runs, an Open Log button shown when it failed, the answer of
    the run it holds only (one a newer run replaced is dropped), and a stop when the dialog
    closes (:meth:`close`)."""

    def __init__(self, status, stop_tip: str = "Stop"):
        """``status``: the dialog's status line; its Stop button (``stop_tip``: what Stop
        leaves) and Open Log button are :attr:`stop_button` and :attr:`log_button`, hidden
        until they apply: the dialog puts them beside the status line."""
        from ..messages import open_log_button

        self.status = status
        # (no parent yet: the dialog's layout takes them)
        self.stop_button = QtWidgets.QToolButton()
        self.stop_button.setText("Stop")
        self.stop_button.setToolTip(stop_tip)
        self.stop_button.setVisible(False)
        self.stop_button.clicked.connect(self.stop)
        self.log_button = open_log_button()
        #: the run going on (None: none)
        self.job = None

    def running(self) -> bool:
        return self.job is not None

    def say(self, text: str, failed: bool = False, log: Optional[bool] = None) -> None:
        """The status line: ``text``, red when it says something ``failed``, with Open Log
        when the log says more (``log``; by default when it failed)."""
        from ..style.theme import set_note_role

        self.status.setText(text)
        set_note_role(self.status, "danger" if failed else "text_dim")
        self.show_log(failed if log is None else log)

    def run(self, job, *, finished: Callable[[dict], None], failed: str, progress=None) -> bool:
        """Start ``job``; ``progress(i, n, name)`` -> the status line's text (None: as it is),
        ``finished(answer)`` once it ends. False, with ``failed`` said, when it did not start."""
        if progress is not None:
            job.progress.connect(lambda i, n, name: self._progress(job, progress, i, n, name))
        job.finished.connect(lambda res: self._finished(job, finished, res))
        if not job.start():
            self.say("%s The helper process did not start." % failed, failed=True)
            return False
        self.say(self.status.text())
        self.job = job
        self.stop_button.setVisible(True)
        return True

    def _progress(self, job, progress, i: int, n: int, name: str) -> None:
        if job is self.job and not job.stopping:
            text = progress(i, n, name)
            if text is not None:
                self.status.setText(text)

    def _finished(self, job, finished, res: dict) -> None:
        if job is not self.job:
            return
        self.job = None
        self.stop_button.setVisible(False)
        failed = bool(res.get("error") or res.get("failed"))
        if not failed:
            self.say(self.status.text())
        self.show_log(failed)
        finished(res)

    def show_log(self, on: bool) -> None:
        """Open Log beside the status line (a failure the log says more about)."""
        self.log_button.setVisible(on)

    def stop(self) -> None:
        """Ask the run to stop (Stop)."""
        if self.job is not None:
            self.job.stop()
            self.say("Stopping…")

    def close(self, wait: bool = False) -> None:
        """The dialog closes: stop the run; ``wait``: take its answer now (work it did that
        the window must follow)."""
        if self.job is None:
            return
        self.job.stop()
        if wait:
            self.job.finish_now()
        else:
            self.job = None
            self.stop_button.setVisible(False)


def summary_of(label: str, res: dict, stopped: bool = False) -> Optional[str]:
    """What a finished helper says in the window's messages: 'Find in closed pages: 12
    matches in 40 pages.', 'Check Project: 3 findings on 40 pages.', 'Replace All in closed
    pages: 14 replacements in 3 pages.' (None: the task's own '<label>: done.')."""
    from ..names import plural

    how = " (stopped)" if stopped or res.get("stopped") else ""
    if isinstance(res.get("rows"), list):
        what, pages = ("finding", "checked") if "checked" in res else ("match", "searched")
        return "%s%s: %s%s %s %s." % (
            label,
            how,
            "at least " if res.get("more") else "",
            plural(len(res["rows"]), what),
            "on" if what == "finding" else "in",
            plural(int(res.get(pages) or 0), "page"),
        )
    if "replaced" in res:
        return "%s%s: %s in %s." % (
            label,
            how,
            plural(int(res.get("replaced") or 0), "replacement"),
            plural(len(res.get("updated") or ()), "page"),
        )
    return None
