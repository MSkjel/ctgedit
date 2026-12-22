"""The Simulate window's status strip: what the simulation does, its commands and its choices."""

from __future__ import annotations

import dataclasses
from typing import Callable, List, Optional, Tuple

from PySide6 import QtCore, QtGui, QtWidgets

from .. import help as _help
from ..banner import Banner
from ..flow_layout import FlowLayout
from ..names import plural
from ..style import theme
from ..style.theme import sp as _sp
from . import options
from . import sources as S

SPEEDS = options.SPEEDS
#: the action property holding a command's tool tip without its key (set_tip: the key after
#: it follows Settings > Keyboard)
TIP_PROP = "ctg_tip_text"
#: the Step button's tool tip by Simulate Settings > Step runs (options.STEPS)
STEP_TIPS = {
    "scan": "Run one page scan while the clock is paused",
    "ten": "Run ten page scans while the clock is paused",
    "second": "Run one second of simulated time while the clock is paused",
}
#: a status's note role -> the level of the banner under the strip
BANNER_LEVELS = {"warn": "warning", "danger": "error"}


def set_tip(action: QtGui.QAction, tip: str = "") -> None:
    """``action``'s tool tip ``tip`` (else the one it had) with its key after it."""
    if tip:
        action.setProperty(TIP_PROP, tip)
    tip = str(action.property(TIP_PROP) or "")
    if tip:
        key = action.shortcut().toString(QtGui.QKeySequence.NativeText)
        action.setToolTip("%s (%s)" % (tip, key) if key else tip)


@dataclasses.dataclass
class Shown:
    """What the strip shows of one simulation."""

    status: Optional[S.SimStatus] = None  # None: no page is simulated
    clock: Optional[S.ClockState] = None
    silent: float = 0.0  # seconds the simulator has owed an answer (0: it answers)
    paused_in: str = ""  # where a debugger holds the page's Cicode
    held: Tuple[str, ...] = ()  # the names held at their value
    errors: int = 0
    ended: bool = False
    can_restart: bool = False
    #: the simulator's program, when it is older than its source ('' : it is not, or not known)
    outdated: str = ""


def state_of(x: Shown) -> Tuple[str, str, str]:
    """(state, why, level) of ``x``: the state in a word or two with the clock's time, what
    happened and what to do about it ('' when all is well), '' | 'warn' | 'danger'."""
    st, cs = x.status, x.clock
    if st is None:
        return "", "", ""
    if x.silent:
        return (
            "Not answering for %d s" % x.silent,
            "The simulator hangs, or it runs a long step. The page shows its last values. Wait, or click Restart.",
            "warn",
        )
    if x.paused_in:
        return (
            "Held at %.1f s" % cs.time if cs is not None else "Held",
            "Paused by the debugger in %s. Continue it there." % x.paused_in,
            "warn",
        )
    if st.connected and not st.busy and not st.why:
        if cs is None:
            return st.text, x.outdated, "warn" if x.outdated else ""
        text = ("%s  %.1f s" if cs.running else "Paused at %.1f s") % (
            (st.text, cs.time) if cs.running else cs.time
        )
        return text, x.outdated, "warn" if x.outdated else ""
    return st.text, st.why, st.level


def reached_text(cs: Optional[S.ClockState]) -> str:
    """'1.2x reached' while the simulator is slower than the speed asked for, else ''."""
    if cs is None or not cs.running or cs.reached is None or cs.reached >= 0.9 * cs.speed:
        return ""
    return "%s reached" % options.speed_label(round(cs.reached, 0 if cs.reached >= 10 else 1))


class StatusStrip(QtWidgets.QWidget):
    """One row over the page (it wraps when the window is narrow): Run or Pause, Restart, Stop
    and Step, what the simulation does, its speed, project, user, held tags and errors. Under
    it a banner says what is wrong and what to do."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SimulateStrip")
        self.setAccessibleName("Simulation status")
        _help.set_help(self, "simulate#the-status-strip")
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(_sp(1), _sp(1), _sp(1), _sp(1))
        lay.setSpacing(_sp(1))
        self._row = FlowLayout(spacing=_sp(1))
        lay.addLayout(self._row)
        self._build_commands()
        self._build_state()
        self._build_counts()
        self.banner = Banner(parent=self)
        self.banner.hide()
        lay.addWidget(self.banner)
        self._users_shown: Optional[tuple] = None
        self._shown: Optional[tuple] = None
        self.set_users([], {"mode": "full"})
        self.show_state(Shown())

    # -- making it -----------------------------------------------------------------------
    def _command(self, icon: str, text: str, tip: str, key: str = "") -> QtGui.QAction:
        """A command with its button in the row."""
        a = QtGui.QAction(theme.icon(icon), text, self)
        if key:
            a.setShortcut(QtGui.QKeySequence(key))
            a.setShortcutContext(QtCore.Qt.WindowShortcut)
        set_tip(a, tip)
        _help.set_help(a, "simulate#the-status-strip")
        b = QtWidgets.QToolButton(self)
        b.setDefaultAction(a)
        b.setAutoRaise(True)
        b.setIconSize(QtCore.QSize(theme.px(16), theme.px(16)))
        b.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self._buttons[a] = b
        self._row.addWidget(b)
        return a

    def _build_commands(self) -> None:
        self._buttons: dict = {}
        self.act_run = self._command("run", "Run", "Run the simulated clock", "F5")
        self.act_pause = self._command("pause", "Pause", "Stop the simulated clock", "Shift+F5")
        # (one place for the two: the one that can be pressed; as wide as the wider)
        pair = [self._buttons[self.act_run], self._buttons[self.act_pause]]
        w = max(b.sizeHint().width() for b in pair)
        for b in pair:
            b.setMinimumWidth(w)
        self.act_restart = self._command(
            "restart", "Restart", "Start the simulation again with the project as it is now"
        )
        self.act_stop = self._command("stop", "Stop", "End the simulation; the page keeps its last values")
        self.act_step = self._command("step", "Step", STEP_TIPS[options.step()], "F10")

    def _field(self, label: str, name: str) -> QtWidgets.QComboBox:
        """A labelled choice in the row (the label and the box wrap together)."""
        w = QtWidgets.QWidget(self)
        h = QtWidgets.QHBoxLayout(w)
        h.setContentsMargins(_sp(1), 0, 0, 0)
        h.setSpacing(_sp(1))
        lb = QtWidgets.QLabel(label)
        theme.set_note_role(lb, "label")
        box = QtWidgets.QComboBox()
        box.setAccessibleName(name)
        lb.setBuddy(box)
        h.addWidget(lb)
        h.addWidget(box)
        self._row.addWidget(w)
        box.field = w
        return box

    def _build_state(self) -> None:
        self.state = QtWidgets.QLabel("")
        self.state.setAccessibleName("State")
        self.state.setFont(theme.font("body_strong"))
        self.state.setContentsMargins(_sp(2), 0, _sp(1), 0)
        self._row.addWidget(self.state)
        self.speed = self._field("Speed:", "Speed")
        self.speed.setToolTip("How fast the simulated clock runs")
        for v in SPEEDS:
            self.speed.addItem(options.speed_label(v), v)
        # (Simulate Settings > Clock speed at start: what a new simulation starts at)
        self.speed.setCurrentIndex(SPEEDS.index(options.start_speed()))
        self.reached = QtWidgets.QLabel("")
        theme.set_note_role(self.reached, "warn")
        self.reached.setToolTip("The computer cannot run this simulation as fast as asked")
        self._row.addWidget(self.reached)
        self.project = QtWidgets.QLabel("")
        theme.set_note_role(self.project)
        self.project.setAccessibleName("Project")
        self.project.setContentsMargins(_sp(2), 0, _sp(1), 0)
        self._row.addWidget(self.project)
        self.user = self._field("User:", "User")
        self.user.setToolTip("Who is logged in to the simulation")
        self.user.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToContents)
        # (the flow puts items at the top of their row: the texts are as high as the boxes)
        for lb in (self.state, self.reached, self.project):
            lb.setMinimumHeight(self.speed.sizeHint().height())

    def _build_counts(self) -> None:
        """The held tags (a menu: release one or all) and the errors (a click shows them
        in Outputs)."""
        self.held = QtWidgets.QToolButton(self)
        self.held.setAutoRaise(True)
        self.held.setIcon(theme.icon("lock"))
        self.held.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.held.setAccessibleName("Held tags")
        self.held.setToolTip("Tags held at your value: Cicode cannot change them. Click to release them.")
        self.held.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        self.held.setProperty("ctgMenu", True)  # (room for its arrow)
        self.held_menu = QtWidgets.QMenu(self.held)
        self.held_menu.aboutToShow.connect(self._fill_held)
        self.held.setMenu(self.held_menu)
        self._row.addWidget(self.held)
        #: (name) -> release it; (None) -> everything
        self.release: Callable[[Optional[str]], None] = lambda _name: None
        self._held_names: Tuple[str, ...] = ()
        self.errors = QtWidgets.QToolButton(self)
        self.errors.setAutoRaise(True)
        self.errors.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.errors.setAccessibleName("Errors")
        self.errors.setToolTip("Show the errors in Outputs")
        self._row.addWidget(self.errors)
        self._theme_changed()

    def _theme_changed(self) -> None:
        from ..notify import level_icon

        self.errors.setIcon(level_icon("error"))

    def _fill_held(self) -> None:
        m = self.held_menu
        m.clear()
        for name in self._held_names[:20]:
            m.addAction("Release %s" % name).triggered.connect(lambda _c=False, n=name: self.release(n))
        if len(self._held_names) > 20:
            m.addAction("… and %d more" % (len(self._held_names) - 20)).setEnabled(False)
        m.addSeparator()
        m.addAction("Release All").triggered.connect(lambda: self.release(None))

    # -- what it shows -------------------------------------------------------------------
    def set_users(self, users, current) -> None:
        """The User choice: Full access, Not logged in, then the project's users; the
        current one selected (no signal)."""
        key = (
            tuple(str(u.get("name")) for u in users),
            str((current or {}).get("mode")),
            str((current or {}).get("name")),
        )
        if key == self._users_shown:
            return
        self._users_shown = key
        with QtCore.QSignalBlocker(self.user):
            self.user.clear()
            self.user.addItem("Full access", "full")
            self.user.addItem("Not logged in", "none")
            for u in users:
                label = str(u.get("name"))
                if u.get("fullName") and u.get("fullName") != u.get("name"):
                    label += " (%s)" % u.get("fullName")
                self.user.addItem(label, "user:" + str(u.get("name")))
            mode = str((current or {}).get("mode") or "full")
            want = "user:" + str(current.get("name")) if mode == "user" else mode
            k = self.user.findData(want)
            self.user.setCurrentIndex(k if k >= 0 else 0)

    def set_speed(self, v: float) -> None:
        """The speed shown (no signal)."""
        k = self.speed.findData(v)
        if k >= 0 and k != self.speed.currentIndex():
            with QtCore.QSignalBlocker(self.speed):
                self.speed.setCurrentIndex(k)

    def show_state(self, x: Shown, actions: tuple = ()) -> None:
        """Show ``x``; ``actions`` = the banner's buttons ((label, slot, tip) each). Cheap when
        nothing changed: the window calls it every tick."""
        st, cs = x.status, x.clock
        text, why, level = state_of(x)
        key = (
            text,
            why,
            level,
            cs,
            st,
            x.held,
            x.errors,
            x.ended,
            x.can_restart,
            tuple(a[0] for a in actions),
        )
        if key == self._shown:
            return
        self._shown = key
        live = cs is not None and not x.ended and not x.silent
        running = bool(cs is not None and cs.running)
        self.act_run.setEnabled(live and not running)
        self.act_pause.setEnabled(live and running)
        self.act_step.setEnabled(live and not running)
        self._buttons[self.act_run].setVisible(not running)
        self._buttons[self.act_pause].setVisible(running)
        shared = bool(st is not None and st.shared)
        self.act_restart.setEnabled(x.can_restart and not shared)
        self.act_stop.setEnabled(x.can_restart and not shared and not x.ended and bool(st and st.connected))
        self.state.setText(text)
        theme.set_note_role(self.state, level or "text")
        self.state.setToolTip(st.detail if st is not None else "")
        self.speed.setEnabled(live)
        if cs is not None:
            self.set_speed(cs.speed)
        reached = reached_text(cs)
        self.reached.setText(reached)
        self.reached.setVisible(bool(reached))
        self.project.setText(st.project if st is not None else "")
        self.project.setToolTip(self.state.toolTip())
        self.project.setVisible(bool(self.project.text()))
        self._held_names = x.held
        self.held.setText(plural(len(x.held), "held tag"))
        self.held.setVisible(bool(x.held))
        self.errors.setText(plural(x.errors, "error"))
        self.errors.setVisible(bool(x.errors))
        if why:
            if tuple(b.text() for b in self.banner.buttons) != tuple(a[0] for a in actions):
                self.banner.set_actions(actions)
            self.banner.show_message(why, BANNER_LEVELS.get(level, "info"))
            self.banner.label.setToolTip(st.detail if st is not None else "")
        else:
            self.banner.hide()

    def buttons(self) -> List[QtWidgets.QToolButton]:
        return list(self._buttons.values())
