# UI guide

## Text

`tools/check_ui_text.py` checks the rules a script can check.

- Plain, short sentences. Say what happens, not how it works inside.
- UK spelling: colour, centre, organise.
- No em or en dashes. Use a colon, a comma or two sentences.
- Commands and menu items in title case (Save As, Update Pages); messages in sentence case.
- A command that opens a dialog ends in an ellipsis (Page Properties…); one that only asks
  now and then (Save, Run, Compile Project) does not.
- A command that shows or hides a part of the window reads "Show X" (Show Rulers, Show
  Navigator); a mode keeps its own name (Snap to Grid, Focus Mode).
- Every command is in the menus; the tool row holds what is used often, each in its own
  place, grey when it cannot run. A row of buttons is a `ToolBand` or an `OverflowRow`, so
  nothing is cut off in a narrow window; look at it at 2560 px too, not only at 1366. Command
  icons come from style/glyphs_cmd.ACTION_ICONS, one glyph per meaning.
- Tooltips say what a control acts on and its scope (this page, the open pages, the project).
- Say only what the user needs to act: one short sentence for a tooltip or a setting's tip
  (about 12 words), at most two for a message. Leave out how it works inside, edge cases,
  history, what CtDraw does, other places to find the same thing, and parentheses that add
  detail. A tooltip that only repeats the label is left out. A warning about lost work stays.
- Error messages say what went wrong and what to do next, without codes the user cannot act on.
- Name a button by its action (Replace, Save All, Discard), not OK, when the action is
  destructive or not obvious.

## Dialogs and windows

- A new dialog reuses the picker an existing dialog uses for the same choice.
- Enter is the safe default when a dialog would discard or overwrite something. In a dialog
  with fields to type in, Enter is never Close or Cancel (`ui/dialog_buttons` sees to it).
- Long-running work shows progress and can be stopped ("Stop" / "Stop After This Page").
- Windows that stay open while the user works (Find and Replace, the Simulate window) are modeless and follow the page shown.
- Dialogs and panels lay out for the window's text size; nothing is a fixed pixel size that
  text does not fit. tests/test_dialog_layout.py checks every dialog of tests/dialog_gallery.py
  at 100 % and 150 % (a new dialog gets a builder there); `tools/dialog_gallery.py` saves their
  screenshots.
- A project is picked with `pick_fields.ProjectScopeField`; a dialog's other choices are kept
  with `ui/remember` (`keep`, `keep_one_of`, `file_path`). Values of the object being edited are
  loaded from it, not remembered.
- A helper-process run in a dialog goes through `jobs/helper_job.DialogJob` (progress, Stop,
  Open Log); a run of the window's, through `JobProgress`.
- Questions and notices go through `ui/messages` (`confirm`, `confirm_destructive`, `choose`,
  `ask_save`, `warn`, `inform`, `error_box`, `ask_text`, `ask_item`), never a raw QMessageBox;
  `CTG_NO_MODAL_QUESTIONS=1` makes one the test did not answer raise instead of waiting.
- Buttons come from `ui/dialog_buttons`: `dialog_buttons` (OK named for its action, Cancel,
  Apply) or `close_buttons` (Close only: a dialog that shows something or applies as you
  go). The dialog's own actions (`extra=`) sit left (ResetRole); OK / Cancel / Apply / Close
  and Help together right. `safe_default=True` makes Cancel the Enter default when OK
  deletes, discards or overwrites (no default when the dialog has fields). The accent fill marks the dialog's one action, always the
  same button (`theme.set_primary`; `dialog_buttons` sets it on OK), never Cancel or Close. No two controls share an Alt letter.
- OK / Cancel when the dialog's changes apply on OK; Close when they apply as made, or the
  dialog only shows. Never both models for the same kind of window.
- A widget class never hides one of Qt's getters (`style()`, `rect()`, `font()` ...) with a
  method or attribute of its own (tests/test_widget_getters.py).

## Sections

- A section of a dialog or a panel is a heading (`theme.section_heading`) above its rows, no
  frame. A framed QGroupBox is kept only where CtDraw's own sheet frames a group the user
  must tell apart at a glance (the object sheet's tabs), and for a checkable group.
- Headings are never made by hand (`setBold`, `font-weight`, `<b>`); a bold font is a type
  role (`theme.font("body_strong")`, `"caption_strong"`).
- Labels end in a colon in dialogs, and in none in Properties.

## Shared pieces

Use these; tests/test_ui_unified.py lists the files that still go around them.

- Colours: `theme.color(role)`, `theme.dim_colour()`, `theme.fixed(name)` (page art). No hex
  or rgb literal in ui/ outside the theme and the glyphs.
- Shapes and tints: `theme.radius(kind)` / `radius_qss(kind)` ('control' 3 px, 'surface'
  6 px); `theme.accent_colour(level)` / `accent_rgba(level)` ('wash', 'tint', 'strong').
- Surfaces: `theme.surface_qss` (every popup), `ui/banner.Banner` (info, warning, error,
  read-only), `theme.chip_qss`, `theme.toggle_qss` (a toggle is a tint with an accent edge,
  never a solid fill), `ui/segmented.SegmentedControl` (two to five views of one
  content; the chosen one is raised with a line under it, no accent).
- Menus: a checkable item has no icon (it takes the check mark's place). A button of dots with
  a menu sets the `bareMenu` property: no arrow beside the dots.
- Pictures: `ui/pixmaps` makes and scales every pixmap at the screen's ratio.
- Empty lists: `theme.empty_state` in a panel or dialog, `theme.empty_overlay(view, text)`
  over a list, tree or table. Never a label above or below the list.
- Search: `theme.SearchField` with `theme.search_placeholder("things")` ('Search tags': no
  count, no key, no 'Filter'); it matches by `TextMatch` (`field.matcher()`, `MatchProxy`).
- Rows and cards: `ui/rows.NoteRowDelegate` (a name, a dim note, a count), `ui/cards`
  (the card frame, well, badges and text of every thumbnail grid); row heights from
  `theme.row_height()` (it follows Density).
- Numbers: `number_field.NumberField`, never a plain spin box.
- A field that takes no edit: read only where its text is read or copied, else disabled. The
  theme gives neither a fill.
- The Properties panel: the labels have one width for every object
  (`properties_parts.label_column`), a longer one takes two lines. A section's heading says
  how many of the objects it is for; a field only when its number is another one.
- Keys and menu paths in texts: `keymap.key_text`, `keymap.menu_path`,
  `keymap.command_text`; never write 'Ctrl+L' or 'Edit > Lock' into a message.

## Feedback

- `notify.say(where, text, level)`: the result of a command, a refusal or a failure. It has a
  level (info, success, warning, error), stays for its reading time and is kept in the bell.
  `undo=True` adds Undo for the step just made; every edit that says something offers it.
- `notify.hint(where, text)`: a transient line while the pointer moves or a drag runs; never
  kept.
- A question is `ui/messages`; a lasting state over a page or form is a Banner.
- `statusBar().showMessage` is for ui/notify and the status bar only.

## State

- A document's UI state (fold state, scroll, chosen tab) lives in `doc.ui`
  (`DocumentUiState`), not on the window.
- Settings keys are declared once in `ui/prefs/settings.py`, with their defaults.
- A row of the Settings window is declared once, in `ui/prefs/setting_rows.ROWS`: page,
  section, label, kind, tool tip and what applies it. The window builds every field from it
  and applies each change as you edit (Close keeps it; no OK / Cancel / Apply). A field of its
  own (`kind="widget"`) has `value()`, `set_value()` and a `changed` signal. Every row has a
  tool tip and a named section; units are written px, ms, s, min.

## Help

Every user-visible feature has a page or a section in the built-in manual
(`ctgedit/help/pages/`, listed in `toc.json`). Change the manual with the feature.
