"""The Qt application of a test process, and a picture of a canvas."""


def app():
    """The process's QApplication, made on first use (offscreen: tests/conftest.py)."""
    from PySide6 import QtWidgets

    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def lists_read(popup):
    """The search ``popup`` (the command search, Quick Open) with all its lists read: its
    thread done and their rows shown."""
    import time

    end = time.monotonic() + 20
    while popup._sources.reading() and time.monotonic() < end:
        app().processEvents()
        time.sleep(0.002)
    app().processEvents()


def collect():
    """Every object nothing holds goes, those of a page the editor's collector set aside too
    (ctgedit/infra/gcguard.py)."""
    import gc

    gc.unfreeze()
    gc.collect()


def heading(action):
    """The text of a menu's heading (ctgedit/ui/menu_heading.py), '' for any other action."""
    from PySide6 import QtWidgets

    label = action.defaultWidget() if isinstance(action, QtWidgets.QWidgetAction) else None
    return label.text() if isinstance(label, QtWidgets.QLabel) else ""


def canvas_picture(view):
    """``view``'s page as the canvas draws it, without the widgets laid over the canvas (the
    scroll bars, shown by a scroll; the navigation bar). A test comparing two pictures of a
    canvas takes them with this, not viewport().grab(). (The canvas itself holds still in the
    tests: ctgedit/ui/editor/canvas_look.still.)"""
    from PySide6 import QtCore, QtGui, QtWidgets

    vp = view.viewport()
    QtWidgets.QApplication.processEvents()
    dpr = vp.devicePixelRatioF()
    img = QtGui.QImage(
        round(vp.width() * dpr), round(vp.height() * dpr), QtGui.QImage.Format_ARGB32_Premultiplied
    )
    img.setDevicePixelRatio(dpr)
    img.fill(0)
    vp.render(img, QtCore.QPoint(), QtGui.QRegion(), QtWidgets.QWidget.RenderFlag.DrawWindowBackground)
    return img


def fake_compiler(monkeypatch, result=None, looks=0):
    """The compiler replaced by one that ends with ``result`` (None: a clean compile) after
    ``looks`` looks; never the real one. Returns the projects it compiled."""
    from ctgedit.backend import compiler
    from ctgedit.ui.jobs import helper_job

    ran = []

    class Compile:
        cancelled = False

        def __init__(self, project):
            ran.append(project)
            self.project, self.left = project, looks

        def cancel(self):
            Compile.cancelled = True

        def step(self):
            self.left -= 1
            if self.left >= 0 and not Compile.cancelled:
                return None
            if result is not None:
                return result
            return compiler.CompileResult(
                project=self.project,
                outcome="cancelled" if Compile.cancelled else "completed",
                exit_code=0,
                seconds=1.0,
            )

    monkeypatch.setattr(compiler, "Compile", Compile)
    monkeypatch.setattr(helper_job, "POLL_MS", 1)
    return ran


def compile_ended(seconds=10.0):
    """Run the event loop until no compile goes on."""
    import time

    from PySide6 import QtWidgets

    from ctgedit.ui.jobs.update_run import UpdatePagesRun

    end = time.monotonic() + seconds
    while UpdatePagesRun.writer() == "Compile" and time.monotonic() < end:
        QtWidgets.QApplication.processEvents()
        time.sleep(0.001)
    assert UpdatePagesRun.writer() != "Compile"
    QtWidgets.QApplication.processEvents()
