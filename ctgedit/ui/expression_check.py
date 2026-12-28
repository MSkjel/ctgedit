"""Check the Cicode typed in an expression field."""

from __future__ import annotations

from ..infra.paths import path_key

import os
import sys
import threading
import time
from collections import deque
from typing import Callable, Dict, Optional

from PySide6 import QtCore

from ..infra import gcguard, logsetup

log = logsetup.get("expression_check")

#: the simulator started for checks ends after this long without one (seconds)
IDLE_STOP_S = 300.0

Callback = Callable[[dict], None]


class _Simulator:
    """The simulator that checks for the projects of one compiled project. It is private: no
    simulation ever uses it."""

    def __init__(self, opener: Callable):
        self.opener = opener
        self.session = None
        self._lock = threading.Lock()
        self._last_used = time.monotonic()

    def check(self, text: str, kind: str, project_dir: str, inputs: bool = True) -> dict:
        """sim/checks.check_field; a session that fails is started again by the next check."""
        from ..sim.checks import check_field

        with self._lock:
            self._last_used = time.monotonic()
            try:
                if self.session is None or not self.session.alive:
                    self._drop()
                    self.session = self.opener()
                    engine_started()
                return check_field(self.session, text, kind, project_dir, inputs)
            except Exception as e:  # noqa: BLE001  # swallow-ok: the field shows the error
                self._drop()
                return {"error": str(e).strip() or type(e).__name__}

    def running(self):
        """Its session, None while it does not run."""
        s = self.session
        return s if s is not None and s.alive else None

    def idle(self) -> bool:
        return time.monotonic() - self._last_used >= IDLE_STOP_S and not self._lock.locked()

    def close(self) -> None:
        with self._lock:
            self._drop()

    def _drop(self) -> None:
        s, self.session = self.session, None
        if s is not None:
            try:
                s.close()
            except Exception:  # noqa: BLE001  # swallow-ok: a session that is gone already
                pass


#: compiled project (its folder's key) -> its _Simulator
_SIMULATORS: Dict[str, _Simulator] = {}
_LOCK = threading.Lock()


def _simulator(project_dir: str) -> _Simulator:
    """The simulator that checks for ``project_dir`` (any thread)."""
    from ..io.tagscope import compiled_unit

    folder, root = compiled_unit(project_dir)

    def start():
        from ..sim import client as C
        from .simulate.window import engine_setting

        if C.disabled():
            raise C.EngineNotFound("The Cicode simulator is switched off.")
        return C.open_session(
            folder, root=root, engine_path=engine_setting() or None, viewer=False, attach=False
        )

    with _LOCK:
        key = path_key(folder)
        if key not in _SIMULATORS:
            _SIMULATORS[key] = _Simulator(start)
        return _SIMULATORS[key]


class ExpressionChecker(QtCore.QObject):
    """The checker of one project folder (:func:`checker_for`). ``inputs``: its fields are a
    library element's, whose %Name% are filled in when it is placed; on a page one is an error."""

    #: (callback, result): delivered on the GUI thread
    _ready = QtCore.Signal(object, object)
    #: a simulator started, maybe the project's (:meth:`running`)
    started = QtCore.Signal()

    def __init__(self, project_dir: str, parent=None, inputs: bool = True):
        super().__init__(parent)
        self.project_dir = project_dir
        self.inputs = inputs
        self._ready.connect(self._deliver)
        self._jobs: deque = deque()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._idle = QtCore.QTimer(self)
        self._idle.setInterval(int(IDLE_STOP_S * 1000))
        self._idle.timeout.connect(lambda: self.close(idle_only=True))
        #: a simulator of its own (tests); None = its compiled project's
        self.simulator: Optional[_Simulator] = None

    # -- the public part (GUI thread) --------------------------------------------------
    def check(self, text: str, kind: str, callback: Callback) -> None:
        """Compile ``text`` ('expression', 'range', 'display' or 'command') on the checker's thread;
        ``callback(result)`` on the GUI thread with ``{"ok", "errors", "warnings"}`` or
        ``{"error": text}`` (sim/checks.check_field)."""
        self._idle.start()
        self._ask(text, kind, callback, True)

    def check_if_running(self, text: str, kind: str, callback: Callback) -> None:
        """:meth:`check` that starts no simulator: ``callback`` is only called when one runs."""
        if self.running():
            self._ask(text, kind, callback, False)

    def running(self) -> bool:
        """A simulator runs for the project: the checks' own, or the Simulate window's."""
        return self._session() is not None

    def _ask(self, text: str, kind: str, callback: Callback, start: bool) -> None:
        with self._lock:
            # (one thread for all that is asked at once: starting one takes about 10 ms)
            self._jobs.append((text, kind, callback, start))
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(target=self._run, name="expression-check", daemon=True)
        self._thread.start()

    def close(self, idle_only: bool = False) -> None:
        """End its simulator now, or only when no check used it lately; a later check starts it
        again."""
        gcguard.before_worker()
        threading.Thread(
            target=self._close, args=(idle_only,), name="expression-check-close", daemon=True
        ).start()

    # -- any thread ----------------------------------------------------------------------
    def _simulator(self) -> _Simulator:
        return self.simulator or _simulator(self.project_dir)

    def _session(self):
        """The session of a simulator that runs for the project, None without one."""
        client = sys.modules.get("ctgedit.sim.client")
        own = [s for s in (self.simulator, *list(_SIMULATORS.values())) if s is not None and s.running()]
        if not own and not (client is not None and client.HUB.sessions()):
            return None  # (none at all: the project's scope is not read for it)
        s = self._simulator().running()
        if s is None and client is not None:
            from ..io.tagscope import compiled_unit

            s = client.HUB.running(*compiled_unit(self.project_dir))
        return s

    # -- its thread ----------------------------------------------------------------------
    def _check_running(self, text: str, kind: str) -> Optional[dict]:
        from ..sim.checks import check_field

        session = self._session()
        try:
            return (
                check_field(session, text, kind, self.project_dir, self.inputs)
                if session is not None
                else None
            )
        except Exception:  # noqa: BLE001  # swallow-ok: it ended meanwhile; the next to start is asked
            return None

    def _run(self) -> None:
        gcguard.before_worker()
        simulator = self._simulator()
        while True:
            with self._lock:
                if not self._jobs:
                    self._thread = None
                    return
                text, kind, callback, start = self._jobs.popleft()
            if start:
                result = simulator.check(text, kind, self.project_dir, self.inputs)
            else:
                result = self._check_running(text, kind)
            if result is not None:
                self._ready.emit(callback, result)

    def _close(self, idle_only: bool) -> None:
        s = self._simulator()
        if not idle_only or s.idle():
            s.close()

    # -- the GUI thread -------------------------------------------------------------------
    def _deliver(self, callback, result) -> None:
        try:
            callback(result)
        except Exception:  # noqa: BLE001
            logsetup.note_exception("expression_check.deliver")


#: (project folder's key, inputs) -> its checker
_CHECKERS: Dict[tuple, ExpressionChecker] = {}


def checker_for(project_dir: Optional[str], inputs: bool = True) -> Optional[ExpressionChecker]:
    """The checker of a project folder's pages (``inputs`` False) or library elements, made on
    first use; None without a folder (a page outside a project)."""
    if not project_dir:
        return None
    key = (path_key(project_dir), inputs)
    c = _CHECKERS.get(key)
    if c is None:
        c = _CHECKERS[key] = ExpressionChecker(project_dir, inputs=inputs)
    return c


def checker_for_context(context) -> Optional[ExpressionChecker]:
    """The checker of the document an ExpressionContext was made for."""
    return checker_for(getattr(context, "project_dir", None), getattr(context, "inputs", True))


def checker_for_document(doc) -> Optional[ExpressionChecker]:
    """The checker of ``doc``'s project (a page's folder; a library element's library folder)."""
    path = getattr(doc, "path", "") or ""
    if not path:
        return None
    return checker_for(os.path.dirname(os.path.abspath(path)), has_inputs(doc))


def has_inputs(doc) -> bool:
    """A %Name% in ``doc`` is an input its placing fills in: a library element's."""
    from ..editing import ElementDocument

    return isinstance(doc, ElementDocument)


def engine_started() -> None:
    """A simulator runs that did not before (any thread): each checker says so."""
    for c in list(_CHECKERS.values()):
        c.started.emit()


def shutdown_all() -> None:
    """End the simulators started for checks (each also ends with this process)."""
    with _LOCK:
        sims = list(_SIMULATORS.values())
        _SIMULATORS.clear()
    for s in sims:
        gcguard.before_worker()
        threading.Thread(target=s.close, name="expression-check-close", daemon=True).start()


def summary(result: dict) -> str:
    """One line per problem of a check result ('' when it found none)."""
    if result.get("error"):
        return "Not checked: %s" % result["error"]
    lines = []
    for e in result.get("errors") or ():
        col = e.get("column") or 0
        name = e.get("name") or ""
        lines.append(
            "%s%s%s"
            % (name + " " if name else "", e.get("message") or "", (" (column %d)" % col) if col else "")
        )
    for w in result.get("warnings") or ():
        lines.append(str(w.get("message") or ""))
    return "\n".join(lines)


from ..infra import caches as _caches  # noqa: E402

_caches.register("expression_check.checkers", _CHECKERS, on=("tests",))
_caches.register("expression_check.simulators", _SIMULATORS, clear=shutdown_all, on=("tests",))
