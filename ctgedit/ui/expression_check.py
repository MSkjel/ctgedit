"""Check the Cicode typed in an expression field."""

from __future__ import annotations

from ..infra.paths import path_key

import os
import threading
import time
from typing import Callable, Dict, Optional

from PySide6 import QtCore

from ..infra import gcguard, logsetup

log = logsetup.get("expression_check")

#: the simulator started for checks ends after this long without one (seconds)
IDLE_STOP_S = 300.0

Callback = Callable[[dict], None]


class _Simulator:
    """The simulator that checks for the projects of one compiled project. It is private: no
    simulation ever uses it, and it uses none."""

    def __init__(self, opener: Callable):
        self.opener = opener
        self.session = None
        self._lock = threading.Lock()
        self._last_used = time.monotonic()

    def check(self, text: str, kind: str, project_dir: str) -> dict:
        """sim/checks.check_field; a session that fails is started again by the next check."""
        from ..sim.checks import check_field

        with self._lock:
            self._last_used = time.monotonic()
            try:
                if self.session is None or not self.session.alive:
                    self._drop()
                    self.session = self.opener()
                return check_field(self.session, text, kind, project_dir)
            except Exception as e:  # noqa: BLE001  # swallow-ok: the field shows the error
                self._drop()
                return {"error": str(e).strip() or type(e).__name__}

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

        return C.open_session(
            folder, root=root, engine_path=engine_setting() or None, viewer=False, attach=False
        )

    with _LOCK:
        key = path_key(folder)
        if key not in _SIMULATORS:
            _SIMULATORS[key] = _Simulator(start)
        return _SIMULATORS[key]


class ExpressionChecker(QtCore.QObject):
    """The checker of one project folder (:func:`checker_for`)."""

    #: (callback, result): delivered on the GUI thread
    _ready = QtCore.Signal(object, object)

    def __init__(self, project_dir: str, parent=None):
        super().__init__(parent)
        self.project_dir = project_dir
        self._ready.connect(self._deliver)
        self._idle = QtCore.QTimer(self)
        self._idle.setInterval(int(IDLE_STOP_S * 1000))
        self._idle.timeout.connect(lambda: self.close(idle_only=True))
        #: a simulator of its own (tests); None = its compiled project's
        self.simulator: Optional[_Simulator] = None

    # -- the public part (GUI thread) --------------------------------------------------
    def check(self, text: str, kind: str, callback: Callback) -> None:
        """Compile ``text`` ('expression' or 'command') on a thread; ``callback(result)`` on
        the GUI thread with ``{"ok", "errors", "warnings"}`` or ``{"error": text}``
        (sim/checks.check_field)."""
        self._idle.start()
        t = threading.Thread(
            target=self._run, args=(text, kind, callback), name="expression-check", daemon=True
        )
        t.start()

    def close(self, idle_only: bool = False) -> None:
        """End its simulator now, or only when no check used it lately; a later check starts it
        again."""
        gcguard.before_worker()
        threading.Thread(
            target=self._close, args=(idle_only,), name="expression-check-close", daemon=True
        ).start()

    # -- the threads ---------------------------------------------------------------------
    def _simulator(self) -> _Simulator:
        return self.simulator or _simulator(self.project_dir)

    def _run(self, text: str, kind: str, callback: Callback) -> None:
        gcguard.before_worker()
        self._ready.emit(callback, self._simulator().check(text, kind, self.project_dir))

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


_CHECKERS: Dict[str, ExpressionChecker] = {}


def checker_for(project_dir: Optional[str]) -> Optional[ExpressionChecker]:
    """The checker of a project folder (one per folder, made on first use); None without
    one (a page outside a project)."""
    if not project_dir:
        return None
    key = path_key(project_dir)
    c = _CHECKERS.get(key)
    if c is None:
        c = _CHECKERS[key] = ExpressionChecker(project_dir)
    return c


def checker_for_document(doc) -> Optional[ExpressionChecker]:
    """The checker of ``doc``'s project (a page's folder; a library element's library folder)."""
    path = getattr(doc, "path", "") or ""
    if not path:
        return None
    return checker_for(os.path.dirname(os.path.abspath(path)))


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
