"""The end of a background run waits while the user is in the middle of something."""

from __future__ import annotations

import contextlib
from typing import Callable

from PySide6 import QtCore, QtWidgets

#: ms between two looks at whether the user has finished
POLL_MS = 200


def user_busy() -> bool:
    """A dialog is open, or something goes on in an editor window: on the canvas (a text typed
    in place, a drag, a shape half drawn) or in the Properties panel (a value being typed)."""
    from ..main_window_base import editor_windows

    if QtWidgets.QApplication.activeModalWidget() is not None:
        return True
    for w in editor_windows():
        with contextlib.suppress(RuntimeError):  # (a window being destroyed)
            if w.page_in_use():
                return True
    return False


def when_free(parent: QtCore.QObject, then: Callable[[], object]) -> None:
    """Run ``then`` now, or once the user has finished what he is doing."""
    if not user_busy():
        then()
        return
    timer = QtCore.QTimer(parent)

    def look():
        if not user_busy():
            timer.stop()
            timer.deleteLater()
            then()

    timer.timeout.connect(look)
    timer.start(POLL_MS)


def wait_until_free(parent: QtCore.QObject) -> None:
    """Return once the user has finished what he is doing; the editor works meanwhile."""
    if user_busy():
        loop = QtCore.QEventLoop(parent)
        when_free(loop, loop.quit)
        loop.exec()
