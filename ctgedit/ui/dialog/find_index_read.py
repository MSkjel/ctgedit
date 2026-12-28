"""Find's search of the closed pages its index holds, a slice at a time, so the window goes on
(a helper process reads the pages the index does not hold: workers/find_worker)."""

from __future__ import annotations

import time

from PySide6 import QtCore

from ...features import find_replace as FR
from ...infra.logsetup import note_exception as _note_exc
from ...infra.paths import path_key


class IndexRead(QtCore.QObject):
    """The closed pages' search ``key`` (FindReplaceDialog._closed_search_key) as far as the
    index holds the pages as they are now (features/find_index). A run as ui/jobs/helper_job's
    DialogJob takes one. :attr:`answer`: {'pages': the project's pages in order, 'unread': the
    projects whose pages could not be listed, 'rows': {path key: a page's rows}, 'stale': the
    pages a helper has to read, 'more': the rows went past find_worker.MAX_ROWS, 'tables': the
    rows of the projects' tables and Cicode files}. ``kept_only``: it ends at the first page a
    helper has to read."""

    progress = QtCore.Signal(int, int, str)
    finished = QtCore.Signal(dict)

    label = "Find in closed pages"
    #: seconds of work in one turn of the event loop
    SLICE_S = 0.03

    def __init__(self, parent, key, kept_only: bool = False):
        super().__init__(parent)
        self.key, self.kept_only = key, kept_only
        self.stopping = False
        self.done = False  # (its answer holds every page)
        self.answer: dict = {"pages": [], "unread": [], "rows": {}, "stale": [], "more": False, "tables": []}
        self._pages = self._each_page()

    def read(self) -> bool:
        """One slice of the pages; True when that was the last one."""
        end = time.perf_counter() + self.SLICE_S
        for i, page in self._pages:
            if time.perf_counter() >= end:
                self.progress.emit(i, len(self.answer["pages"]), FR.page_name_of(page))
                return False
        self.done = True
        self.deleteLater()
        return True

    def start(self) -> bool:
        QtCore.QTimer.singleShot(0, self, self._turn)
        return True

    def stop(self) -> None:
        self.stopping = True

    def _turn(self) -> None:
        if not self.stopping and not self.read():
            QtCore.QTimer.singleShot(0, self, self._turn)
            return
        self.finished.emit({"stopped": self.stopping})
        self.deleteLater()

    def _each_page(self):
        """(number, path) of each page once it is looked at."""
        from ...features import find_index as FI
        from ...workers import find_worker as FW

        opts, projects, open_paths = self.key
        ans = self.answer
        ans["pages"] = FW.pages_of(projects, ans["unread"])
        open_keys = {path_key(p) for p in open_paths}
        kept = FI.KeptSearch(opts)
        n = 0
        for i, p in enumerate(ans["pages"]):
            yield i, p
            k = path_key(p)
            if k in open_keys or not FR.page_allowed(opts, p):
                continue
            try:
                got = kept.rows(p)
            except Exception:  # noqa: BLE001
                _note_exc("find_index_read.rows", page=p)
                got = None
            if got is None:
                ans["stale"].append(p)
                if self.kept_only:
                    return
                continue
            ans["rows"][k] = got
            n += len(got)
            if n > FW.MAX_ROWS:
                ans["more"] = True  # (the list is full by this page: the later ones are not read)
                return
        for path in FW.table_rows(projects, opts, ans["tables"], ans["unread"]):
            yield len(ans["pages"]) - 1, path
