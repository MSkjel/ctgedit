"""Run garbage collection on the GUI thread only.

A full collection sets what it leaves aside (gc.freeze): the next one walks only what is new
since, a few ms instead of every object of every open page. Garbage among what was set aside
(a closed page) goes with a whole collection, which waits for the user to pause."""

from __future__ import annotations

import gc
import os
import sys
import threading

#: a full collection waits at least for this many young-collection survivors
FULL_MIN = 100_000
#: how long the user has left the mouse and the keyboard alone (ms) before a whole collection
IDLE_MS = 2000
#: the timer's period (ms)
PERIOD_MS = 200
#: timer ticks without a young collection before the editor counts as quiet
QUIET_TICKS = 3

#: ``aged``: the objects set aside since the last whole collection, ``long_lived``: those it
#: left; ``released``: a page went since
_state = {
    "owner": None,
    "pending": 0,
    "long_lived": 0,
    "aged": 0,
    "released": False,
    "timer": None,
    "young": 0,
    "full": 0,
    "whole": 0,
    "quiet": 0,
}


def installed() -> bool:
    return _state["owner"] is not None


def install() -> bool:
    """Collect on THIS thread only from now on (idempotent). True when it was installed now.
    CTG_GC_GUARD=0 leaves the automatic collector alone (an A/B switch for diagnostics)."""
    if _state["owner"] is not None or os.environ.get("CTG_GC_GUARD") == "0":
        return False
    _state.update(owner=threading.get_ident(), pending=0, quiet=0, aged=0, long_lived=0, released=False)
    gc.disable()
    gc.freeze()
    return True


def install_timer(parent=None) -> None:
    """A Qt timer on the owner thread that runs :func:`tick` (idempotent; ``parent`` = the
    application, so it outlives every window)."""
    if _state["owner"] != threading.get_ident():
        return
    t = _state["timer"]
    if t is not None:
        try:
            t.isActive()  # still alive?
            return
        except RuntimeError:
            _state["timer"] = None
    from PySide6 import QtCore

    if parent is None:
        parent = QtCore.QCoreApplication.instance()
    t = QtCore.QTimer(parent)
    t.setInterval(PERIOD_MS)
    t.timeout.connect(tick)
    t.start()
    _state["timer"] = t


def before_worker() -> bool:
    """Call on the GUI thread before starting a worker that allocates Python objects."""
    qtcore = sys.modules.get("PySide6.QtCore")
    if qtcore is None:
        return installed()
    app = qtcore.QCoreApplication.instance()
    # the application lives on the main thread (app.main, every test)
    if app is None or threading.current_thread() is not threading.main_thread():
        return installed()
    install()
    install_timer(app)
    return installed()


def uninstall() -> None:
    """The automatic collector again (after a full collection on this thread)."""
    if _state["owner"] is None:
        return
    t, _state["timer"] = _state["timer"], None
    if t is not None:
        try:
            t.stop()
            t.deleteLater()
        except RuntimeError:
            pass
    _state["owner"] = None
    gc.unfreeze()
    gc.enable()


def _young() -> tuple:
    """(freed, collected?) -- the young generation when it is due."""
    thr0 = gc.get_threshold()[0] or 2000
    n = gc.get_count()[0]
    if n < thr0:
        return 0, False
    freed = gc.collect(0)
    _state["young"] += 1
    _state["pending"] += max(0, n - freed)
    return freed, True


def _full_due(urgent_only: bool) -> bool:
    return _state["pending"] > (4 * FULL_MIN if urgent_only else FULL_MIN)


def _full() -> int:
    """Collect what is new since the last one, and set the rest of it aside."""
    seen = gc.get_stats()[2]["candidates"]
    freed = gc.collect()
    _state["aged"] += gc.get_stats()[2]["candidates"] - seen - freed
    gc.freeze()
    _state["full"] += 1
    _state["pending"] = 0
    return freed


def _whole_due(urgent_only: bool) -> bool:
    many = max(4 * FULL_MIN, _state["long_lived"])
    if urgent_only:
        return _state["aged"] > 2 * many  # memory: whatever the moment
    return _state["released"] or _state["aged"] > many


def _whole() -> int:
    """Collect everything, what was set aside too."""
    gc.unfreeze()
    _state["aged"] = 0
    freed = _full()
    _state["long_lived"], _state["aged"] = _state["aged"], 0
    _state["released"] = False
    _state["whole"] += 1
    return freed


def page_opened() -> None:
    """A page was just opened: what was made for it lives as long as it does, so it is set
    aside without a walk."""
    if _state["owner"] == threading.get_ident():
        _state["aged"] += _state["pending"]
        _state["pending"] = 0
        gc.freeze()


def page_closed() -> None:
    """A page went: a whole collection at the user's next pause frees it."""
    _state["released"] = True


def collect_due(urgent_only: bool = False) -> int:
    """Collect what CPython's automatic collector would have by now -- only on the owner
    thread (anywhere else: nothing). Returns the number of objects freed. ``urgent_only``: a
    full collection only when memory needs it (see the module)."""
    if _state["owner"] != threading.get_ident():
        return 0
    freed, _y = _young()
    if _whole_due(True):
        freed += _whole()
    elif _full_due(urgent_only):
        freed += _full()
    return freed


def checkpoint() -> int:
    """The hot-path hook (reader.derive_page): the young generation now; the full collection
    waits for a quiet moment (:func:`tick`) unless memory would pile up."""
    return collect_due(True)


def _buttons_down() -> bool:
    try:
        from PySide6 import QtGui

        return QtGui.QGuiApplication.mouseButtons() != QtGui.Qt.MouseButton.NoButton
    except Exception:  # noqa: BLE001 -- swallow-ok: no Qt application
        return False


def _idle_ms() -> int:
    """How long ago the user last touched the mouse or the keyboard."""
    if sys.platform != "win32":
        return IDLE_MS
    import ctypes

    last = (ctypes.c_uint * 2)(8, 0)  # (LASTINPUTINFO: its size, the tick)
    ctypes.windll.user32.GetLastInputInfo(last)
    return (ctypes.windll.kernel32.GetTickCount() - last[1]) & 0xFFFFFFFF


def tick() -> int:
    """The timer: the young generation when due, the regular full collection when quiet, a
    whole one when the user pauses."""
    if _state["owner"] != threading.get_ident():
        return 0
    freed, young = _young()
    _state["quiet"] = 0 if young else _state["quiet"] + 1
    quiet = _state["quiet"] >= QUIET_TICKS and not _buttons_down()
    if _whole_due(True) or (quiet and _whole_due(False) and _idle_ms() >= IDLE_MS):
        freed += _whole()
    elif _full_due(not quiet):
        freed += _full()
    return freed


def stats() -> dict:
    """{installed, young, full, whole, pending, long_lived} (diagnostics / tests)."""
    return {
        "installed": installed(),
        "young": _state["young"],
        "full": _state["full"],
        "whole": _state["whole"],
        "pending": _state["pending"],
        "long_lived": _state["long_lived"],
    }
