"""Find's index of the closed pages (features/find_index) filled with the pages a search left
out unread, in a helper that works only while no other does."""

from __future__ import annotations

from typing import List

from PySide6 import QtCore

#: ms until it looks again whether the machine is free
WAIT_MS = 2000
#: it gives up after this many runs that were ended before their first page
TRIES = 5


def fill(window, pages: List[str]) -> None:
    """Fill the index with ``pages`` while ``window`` is open."""
    if window is None or not pages:
        return
    got = window.__dict__.get("_index_fill")
    if got is None:
        got = window.__dict__["_index_fill"] = IndexFill(window)
    got.start(pages)


class IndexFill(QtCore.QObject):
    def __init__(self, window):
        super().__init__(window)
        self.pages: List[str] = []
        self.job = None
        self._tries = 0
        self._timer = QtCore.QTimer(self, singleShot=True, interval=WAIT_MS)
        self._timer.timeout.connect(self._run)

    def start(self, pages: List[str]) -> None:
        self.pages, self._tries = list(pages), 0
        if self.job is None:
            self._timer.start()

    def stop(self) -> None:
        """The window closes."""
        from ...infra import workers

        self.pages = []
        self._timer.stop()
        workers.end_idle()

    def _run(self) -> None:
        from ...infra.paths import data_dir
        from ...workers import find_worker as FW
        from . import helper_budget
        from .helper_job import HelperJob

        if helper_budget.in_use() or not helper_budget.room("find"):
            self._timer.start()
            return
        req = {"format": FW.FORMAT, "mode": "index", "pages": self.pages}
        job = HelperJob(
            self, FW.command, req, data_dir("find"), label="Find index", task=False, stream=True, idle=True
        )
        job.finished.connect(self._ended)
        if job.start():
            self.job = job

    def _ended(self, res: dict) -> None:
        self.job.deleteLater()
        self.job = None
        done = {r["record"] for r in res["streamed"]}
        self.pages = [p for p in self.pages if p not in done]
        self._tries = 0 if done else self._tries + 1
        if self.pages and self._tries < TRIES:
            self._timer.start()
