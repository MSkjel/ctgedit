"""Rich tool tips for command buttons."""

from __future__ import annotations

import html
from typing import Optional

from PySide6 import QtCore, QtGui, QtWidgets

#: dynamic properties a window sets on its actions (main_window._describe_actions)
DESCRIPTION_PROP = "ctgDescription"
#: (what a greyed command needs: a sentence of NEEDS)
NEEDS_PROP = "ctgNeeds"

#: dynamic properties a button sets when its tip differs from its command's (the
#: Search field's magnifier)
TIP_NAME_PROP = "ctgTipName"
TIP_TEXT_PROP = "ctgTipText"
#: the key a button's tip names when its own action has none (the header Search field's
#: magnifier names the command palette's key)
TIP_KEY_PROP = "ctgTipKey"

#: the property install() sets on a button that shows the rich tip
RICH_TIP_PROP = "ctgRichTip"
#: what a greyed command's status tip ends with now ('' while it is enabled):
#: show_need_in_status_tip keeps it in step, description() leaves it out
SHOWN_NEED_PROP = "ctgShownNeed"

#: what a command that cannot run now needs, for the tips, the status bar and the command
#: search: by its ViewState.ENABLE_WHEN rule, by its own name (ViewState.CUSTOM_ENABLE) or by
#: its family ('align' of 'align.left')
NEEDS = {
    # the rules
    "doc": "Open a page first.",
    "sel": "Select an object first.",
    "multi": "Select two or more objects first.",
    "group": "Select two or more objects first.",
    "three": "Select three or more objects first.",
    "page": "Open a page first. A library element cannot do this.",
    "project": "Open a page of a project first.",
    "tab": "Open a page first.",
    # the commands with a rule of their own
    "act_undo": "There is nothing to undo.",
    "act_redo": "There is nothing to redo.",
    "act_repeat": "Run an align, order, rotate, flip, group, lock or text command first.",
    "act_revert": "Open a page that is saved on disk first.",
    "act_new_from_last": "Create a page with File > New first.",
    "act_close_all": "There is no tab to close.",
    "act_close_others": "There is no other tab to close.",
    "act_close_right": "There is no tab to the right to close.",
    "act_close_saved": "There is no saved tab to close.",
    "act_reopen_closed": "Close a page first.",
    "act_next_page": "Open two or more pages first.",
    "act_prev_page": "Open two or more pages first.",
    "goto_tab": "Open more pages first.",
    "act_prev_view": "There is no view to go back to.",
    "act_next_view": "There is no view to go forward to.",
    "act_paste_appearance": "Copy an appearance first, then select objects.",
    "act_paste_animation": "Copy an animation first, then select objects.",
    "act_ungroup": "Select a group or a genie first.",
    "act_cut_link": "Select a symbol first.",
    "act_select_same_element": "Select a symbol or genie first.",
    "act_select_same_fill": "Select an object with a fill first.",
    "act_select_same_line_colour": "Select an object with a line first.",
    "act_select_same_line_width": "Select an object with a line first.",
    "act_select_same_font": "Select a text, number or button first.",
    "act_select_same_size": "Select an object first.",
    "act_select_same_anim": "Select an animated object first.",
    "act_edit_definition": "Select one genie or symbol of a library first.",
    "act_update_composite": "Select one composite genie first.",
    "act_lock_background": "Select one large filled rectangle or picture first.",
    "act_cut_template_link": "Open a page with a template first.",
    "act_edit_template": "Open a page with a template first.",
    "act_update_page_template": "Open a page with a template first.",
    "act_genie_params": "Select a genie first.",
    "act_attach_super": "Select one genie first, or open a genie of a library.",
    "act_genie_form": "Select one genie first, or open a genie of a library.",
    "act_replace_genie": "Open a page or a library genie first.",
    "act_paste_composite": "Open a page first.",
    "act_hotspot": "Open a symbol or genie of a library first.",
    "act_compose_nested": "Open a symbol or genie of a library first.",
    "act_used_by": "Select one symbol or genie first, or open a library element.",
    "act_update_users": "Select one symbol or genie first, or open a library element.",
    "act_bitmap_editor": "Select one picture first.",
    "act_replace_picture": "Select one picture first.",
    "act_export_picture": "Select one picture first.",
    "act_resample_picture": "Select one stretched picture first.",
    "act_font_dialog": "Select a text, number or button first.",
    "act_edit_text": "Select one text, number or button first.",
    "act_underlay_version": "Turn on earlier versions in Settings > Pages first.",
    "act_underlay_show": "Underlay a page or a picture first.",
    "act_underlay_above": "Underlay a page or a picture first.",
    "act_underlay_move": "Show an underlay first.",
    "act_underlay_remove": "Underlay a page or a picture first.",
    "act_align_dialog": "Select two or more objects first.",
    # the families
    "align": "Select two or more objects first.",
    # (Align and Align... with the Align window's Align to at The page)
    "align_page": "Select an object first.",
    "textflag": "Select a text, number or button first.",
    "justify": "Select a text, number or button first.",
    "effect": "Select a text, number or button first.",
    "tool": "Open a page first.",
    "insert": "Open a page first.",
    "v34": "Open a page first.",
}


def need_of(name: str, rule: str = "") -> str:
    """What the command ``name`` ('act_x', 'align.left') with the ENABLE_WHEN ``rule`` needs
    ('' = it can always run)."""
    return NEEDS.get(name) or NEEDS.get(rule) or NEEDS.get(name.split(".", 1)[0], "")


def command_name(action: QtGui.QAction) -> str:
    """The command's name as a tip shows it: no '&' access key, no trailing '…'."""
    text = (action.text() or action.iconText() or "").replace("&&", "\0").replace("&", "")
    text = text.replace("\0", "&").strip()
    for tail in ("…", "..."):
        if text.endswith(tail):
            text = text[: -len(tail)].rstrip()
    return text


def first_key(action: QtGui.QAction) -> str:
    """The command's first key in the system's words ('Ctrl+D'), '' when it has none."""
    for k in action.shortcuts():
        if not k.isEmpty():
            return k.toString(QtGui.QKeySequence.NativeText)
    return ""


def description(action: QtGui.QAction) -> str:
    """One sentence of what the command does: its status tip (without the need a greyed
    command's status tip ends with), a tool tip of its own (one that is not just the name)
    or the description its window gave it."""
    name = command_name(action)
    for text in (base_status_tip(action), action.toolTip(), action.property(DESCRIPTION_PROP)):
        text = (text or "").strip()
        if text and text.replace("&", "").rstrip("…").strip() != name and not text.startswith("<"):
            return text if text.endswith((".", "?", "!", ")")) else text + "."
    return ""


def own_tip(action: QtGui.QAction) -> str:
    """The sentence a command's own tool tip gives ('' when it is just the name, or HTML):
    the status bar line of a command without a DESCRIPTIONS entry."""
    name = command_name(action)
    text = (action.toolTip() or "").strip()
    if not text or text.startswith("<") or text.replace("&", "").rstrip("…").strip() == name:
        return ""
    return text


def needs(action: QtGui.QAction) -> str:
    """What a greyed command needs ('' while it is enabled or nothing is known)."""
    if action.isEnabled():
        return ""
    return action.property(NEEDS_PROP) or ""


def base_status_tip(action: QtGui.QAction) -> str:
    """The command's status tip without the need it ends with while greyed."""
    text = action.statusTip() or ""
    shown = action.property(SHOWN_NEED_PROP) or ""
    if shown and text.endswith(shown):
        return text[: -len(shown)]
    return text


def _sync_need_tip(action: QtGui.QAction) -> None:
    try:
        base = base_status_tip(action)
        need = needs(action)
    except RuntimeError:  # the action is gone
        return
    end = ""
    if need:
        end = " " + need if base else need
        if base and not base.endswith((".", "?", "!", ")")):
            end = "." + end
    new = base + end
    action.setProperty(SHOWN_NEED_PROP, end)
    if new != action.statusTip():
        action.setStatusTip(new)


#: the need of ``action`` changed (NEEDS_PROP set anew): its status tip follows
refresh_need_tip = _sync_need_tip


def show_need_in_status_tip(action: QtGui.QAction) -> None:
    """A greyed menu item says why in the status bar: while the command is
    disabled its status tip ends with what it needs ('Edit the page template. Open a page
    with a template.'); enabled again, the need goes. The rich tips show the need on a line
    of their own (description() leaves it out of the sentence). Once per action."""
    if action.property(SHOWN_NEED_PROP) is not None:
        return
    action.setProperty(SHOWN_NEED_PROP, "")
    action.enabledChanged.connect(lambda _on=False, a=action: _sync_need_tip(a))
    _sync_need_tip(action)


def help_topic(widget: Optional[QtWidgets.QWidget], action: QtGui.QAction) -> str:
    from .. import help as _help

    t = _help.help_of(action)
    if not t and widget is not None:
        try:
            t = _help.topic_for(widget)
        except RuntimeError:
            t = ""
    return t or ""


def _widget_text(widget: Optional[QtWidgets.QWidget], prop: str) -> str:
    if widget is None:
        return ""
    try:
        return str(widget.property(prop) or "")
    except RuntimeError:  # the button is gone
        return ""


def _key_of(action: QtGui.QAction, widget: Optional[QtWidgets.QWidget]) -> str:
    return first_key(action) or _widget_text(widget, TIP_KEY_PROP)


def rich_tip(action: QtGui.QAction, widget: Optional[QtWidgets.QWidget] = None) -> str:
    """The rich tip (HTML) of ``action`` shown on ``widget``."""
    from .theme import COLORS

    name = html.escape(_widget_text(widget, TIP_NAME_PROP) or command_name(action))
    key = _key_of(action, widget)
    head = '<td style="font-weight:600; white-space:pre;">%s</td>' % name
    if key:
        head += (
            '<td width="10"></td><td style="background-color:%s; color:%s; '
            'padding:0px 4px; white-space:pre;">%s</td>'
            % (COLORS.get("raised", "#343941"), COLORS.get("text_dim", "#969ca5"), html.escape(key))
        )
    parts = ['<table cellspacing="0" cellpadding="0"><tr>%s</tr></table>' % head]
    desc = _widget_text(widget, TIP_TEXT_PROP) or description(action)
    if desc:
        parts.append('<p style="margin-top:4px; margin-bottom:0px;">%s</p>' % html.escape(desc))
    need = needs(action)
    if need:
        parts.append(
            '<p style="margin-top:4px; margin-bottom:0px; color:%s;">%s</p>'
            % (COLORS.get("warn", "#d9a441"), html.escape(need))
        )
    if help_topic(widget, action):
        parts.append(
            '<p style="margin-top:4px; margin-bottom:0px; color:%s;">F1 for help</p>'
            % COLORS.get("text_dim", "#969ca5")
        )
    return "<qt>%s</qt>" % "".join(parts)


def tip_for(widget: QtWidgets.QWidget) -> str:
    """The tip ``widget`` shows now, '' when it hosts no command (Qt's own tip then)."""
    action = action_of(widget)
    if action is None:
        return ""
    return rich_tip(action, widget)


def action_of(widget: QtWidgets.QWidget) -> Optional[QtGui.QAction]:
    try:
        if isinstance(widget, QtWidgets.QToolButton) and widget.defaultAction() is not None:
            return widget.defaultAction()
        if isinstance(widget, QtWidgets.QToolButton) and widget.menu() is not None:
            return widget.menu().menuAction()  # (a menu button: its own name and sentence)
    except RuntimeError:  # the button is gone
        return None
    return None


def _owner(win: Optional[QtWidgets.QWidget]) -> Optional[QtWidgets.QWidget]:
    """The window ``win`` answers for: a tool window (the drawing toolbox) for the editor
    window it belongs to."""
    while win is not None and win.windowType() == QtCore.Qt.Tool and win.parentWidget() is not None:
        win = win.parentWidget().window()
    return win


def pointer_topic() -> str:
    """The help topic of the command button under the mouse, or ''."""
    try:
        w = QtWidgets.QApplication.widgetAt(QtGui.QCursor.pos())
        while w is not None and not w.property(RICH_TIP_PROP):
            if w.isWindow():
                return ""
            w = w.parentWidget()
        if w is None:
            return ""
        active = QtWidgets.QApplication.activeWindow()
        if active is not None and _owner(active) is not _owner(w.window()):
            return ""
        action = action_of(w)
        return help_topic(w, action) if action is not None else ""
    except RuntimeError:  # the button went away under the mouse
        return ""


def accessible_shortcut(action: QtGui.QAction) -> str:
    """'Shortcut: R' for an accessible description, '' without a key."""
    key = first_key(action)
    return "Shortcut: %s" % key if key else ""


class _TipFilter(QtCore.QObject):
    """Answers a ToolTip event on a command button with the tip of that moment."""

    def eventFilter(self, obj, ev) -> bool:  # noqa: N802 -- Qt naming
        if ev.type() != QtCore.QEvent.Type.ToolTip:
            return False
        try:
            text = tip_for(obj)
        except RuntimeError:  # the button is being deleted
            return False
        if not text:
            return False
        QtWidgets.QToolTip.showText(ev.globalPos(), text, obj, obj.rect())
        return True


def install(widget: QtWidgets.QWidget) -> QtWidgets.QWidget:
    """Give ``widget`` (a button hosting a command) the rich tip. Once per widget."""
    if widget.property(RICH_TIP_PROP):
        return widget
    app = QtWidgets.QApplication.instance()
    f = getattr(app, "_ctg_tip_filter", None)
    if f is None:
        f = app._ctg_tip_filter = _TipFilter(app)  # (one per application)
    widget.installEventFilter(f)
    widget.setProperty(RICH_TIP_PROP, True)
    return widget
