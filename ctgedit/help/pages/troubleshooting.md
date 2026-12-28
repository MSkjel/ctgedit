# Troubleshooting

## A page is not saved

A failed save leaves the page on disk as it was, and your changes stay in the editor. The
message says what went wrong:

- **The file is read-only**: clear the attribute in Explorer, or use Save As.
- **The file is locked by another program**: close the page there and save again.
- **The disk is full**: free space, or save elsewhere.
- **A project table is in use** (Studio has a database view open, or a compile is running): the
  page is saved, and the table is written as soon as it is free. Compile after that.

A leftover `.ctgedit-tmp` file next to a page is from an interrupted save and can be deleted.

## The runtime or the Graphics Builder does not show my change

- **Not the active install**: if the status bar shows the project in amber with "(not the active
  install)", you're editing a copy Plant SCADA doesn't use.
- **Not compiled**: the runtime only shows changes after a compile. Use Project > Run in Plant
  SCADA ([[F5]]) or Project > Compile Project ([[Alt+F10]]).
- **The Graphics Builder still has the old page**: close it there without saving and reopen it
  ([Working alongside the Graphics Builder](graphics-builder.md)).
- **The Graphics Builder shows an old library element**: close it with Tools > External Tools >
  Close Graphics Builder ([Close the Graphics
  Builder](graphics-builder.md#close-the-graphics-builder)).

## A genie, symbol or template is missing or empty

The page uses a library element that can't be found, usually because the project holding it
isn't included. Include it in Plant SCADA Studio, or relink the object (see
[Symbol linkage](library-elements.md#symbol-linkage)).

Such an object draws as a white box with a cross. Hover over it for the element's name.

A template or genie whose library is missing becomes a placeholder when the page opens, as in
the Graphics Builder. It keeps the library name, position and parameter values, and the genie is
placed again once the library is found.

## Tags or equipment are missing from a list

Tag, equipment and function lists come from the page's project, its includes, and the projects
that include it. If a tag is missing, check its project is in that chain. See
[The Tags panel](tags-panel.md#which-tags-are-listed).

## Symbols not found

When library references don't resolve, the status bar shows an amber **N symbols not found**
chip. Click it for each reference, its library, why it wasn't found, and the folders searched.
**Copy** copies it all for a report.

## The Findings panel

What Check Page, Check Project, Compile and Check Workspace found is listed in one panel under the
page. The first box chooses whose findings to see; each list stays until its next check.

- **Enter**, a double-click or **Go To** opens the page, puts the object in the middle of the
  canvas and the keyboard in the field to change in the Properties panel.
- **Next Finding** ([[Alt+F8]]) and **Previous Finding** ([[Alt+Shift+F8]]) do the same from
  anywhere in the window, with the panel closed too.
- **Properties…** opens the window where the field is set: for an object in a genie whose value
  comes from the page, the genie's inputs. **Edit Definition** opens the genie or template.
- A fault in a genie's definition is one row for all the places the genie is at, after the page's
  own findings. Several findings of one placed genie are one row too. Open the row to see each.
- Saving a page checks it again: what you fixed leaves the list.

**Filter** chooses which levels and kinds of finding are listed, and counts them. Click a name to
list only that kind, and again to list all; click tick boxes to choose several. Check Page and
Check Project share it.

## Check Page

Project > Check Page ([[Ctrl+Shift+K]]) lists what would go wrong when the page is compiled or run,
in the [Findings panel](#the-findings-panel). It runs nothing and never changes the page. It finds, for
example:

- expressions and commands that don't compile;
- tags and pages the project doesn't have, also when named as text, such as
  `TagRead("Pump9_PV")`. Not a tag the Cicode only tests for, as `IFDEF` does, or one of an object
  that is never shown. A tag looked up with errors off (`ErrSet(1)`) is Information;
- a dot too many in a name, such as `?Equip?..Level`: it compiles, but shows `#ASC` at runtime, and
  a command stops there. Write one dot. `?Equip?.` with no item after the dot is one too, often from
  a genie input left empty;
- buttons without commands, numbers without expressions, empty symbol sets;
- objects off the page, and button captions wider than the button;
- duplicate key sequences;
- conditions that can never change, or states that can never show;
- objects that take clicks hidden under another one (see [Click map](#click-map));
- a placed genie's input left empty where its Cicode needs it, such as `%Level% > 50`;
- a genie object holding substitution levels its genie doesn't give it, which makes an input
  come out empty, as in `Pump__PV`. Update Pages with **Update every page** ticked repairs it;
- on Situational Awareness pages, the [workspace checks](situational-awareness.md#workspace-checks).

**Check** (then **Check Again**) runs the checks.

## Preview states

View > Preview States ([[Ctrl+Shift+J]]) shows the page as the runtime would for values you
choose, without running anything. The **Preview States** panel lists each condition and
expression of the page once:

- a condition (Hidden when, an On / Off colour or text) is a check box: ticked is TRUE;
- an expression that moves, turns, sizes, fills or colours an object takes a percent of its
  range: drag the slider and the page follows;
- an Array colour, text or symbol takes an index; a display value takes the text it shows.

A condition you haven't set draws as the page stores it. Double-click a field under a row to
select its object. **Draw All as Stored** resets the whole page. Closing the panel ends the
preview.

## Click map

View > Click Map shades what takes a click on the page: a touch command, a button or a slider.
An object that only takes keys has a dashed outline. Point anywhere to see where a click there
goes and what it runs.

The topmost object that takes clicks gets them, so it hides the ones under it. An object
covered entirely is marked red: a click never reaches it. With Preview States open, hidden
objects take no clicks. Objects the page's Cicode hides (`DspShow`) can't be shown on the map.

## Check Project

Project > Check Project runs Check Page on every page of a project, and with **And the projects
it includes**, on those too. It also checks the page events, menus, keyboard commands and the
project's Cicode files. Click **Check** to start; **Stop** ends it. A table another program has
open is named below the list, and the rest is checked.

The search box filters the [list](#the-findings-panel) by text. Kinds the filter hides aren't looked
for, so turning one back on needs another check.

## Pack the project database

Deleting, renaming and saving pages leaves deleted rows in the project's database tables. Project >
Pack Database… removes them and rebuilds the indexes, as Studio's Pack does. It also rebuilds an
index that doesn't match its table. Close Plant SCADA Studio and the Graphics Builder first: a
table another program has open stays as it was. A table the project's change log still names keeps
its rows until the project is compiled.

## Check the page display

If art that should be there doesn't show, the display may be out of date. Project > Check Page
Display ([check it now](action:check_display)) reads the page again and compares. If it differs,
an amber **Display may be out of date** chip appears; click it (or use View > Refresh) to
redraw.

## The activity log

Help > Open Log Folder shows `%LOCALAPPDATA%\ctgedit\logs`. `ctgedit.log` records every save,
every page open, every automatic change and the errors the editor skipped.

## My change to a genie's object was undone

Objects inside a placed genie are rebuilt from the genie's definition when the page opens, so
they're read-only. Change the genie's parameters, or edit its definition and run Update Pages.
For a composite genie, change its options.

## A page opens as damaged

When a page file is incomplete, ctgedit opens what it can and says so. Saving asks first:
**Overwrite** or **Save As…** to keep the original.

## Recover unsaved changes

ctgedit keeps recovery copies of unsaved pages (Settings > Pages sets how often). If it didn't
close normally, the next start offers **Recover Unsaved Changes**:

- **Restore Selected** opens the copies as unsaved changes;
- **Discard Selected** deletes them;
- **Decide Later** keeps them for next time.

If ctgedit stopped during a project database update, the next start rolls it back and lists the
pages to save again (**Open These Pages**).

## Restore a backup

Update Pages, Pack Libraries, Replace All on closed pages, Replace References, Rename Pages,
Delete Page and Duplicate Pictures back up every file they rewrite first. Their results have
**Restore…** ([The summary](update-pages.md#the-summary)). Project > Restore Backup… lists the
backups and the files each holds. A file edited since the run is marked and unticked. Untick
any file to leave it as it is. **Restore** puts the ticked files back, with the pages' database
rows. Pages added to the project since the backup stay in it.

Before it does, Restore Backup backs up the files it replaces. To undo a restore, restore that
"Restore Backup" backup. ctgedit keeps the last 10 backups of each kind for up to 30 days
(Settings > Pages sets how many).

Every failure message has **Open Log**, and **Copy Details** for a report.

## Large pages feel slow

Keep a page under about 3000 animation points, the Graphics Builder help's rule of thumb. Split
the page if it gets larger.

## Report a problem

- Help > About ctgedit… shows the version. **Copy Details** copies version and system details.
- Help > Copy Diagnostics ([copy them now](action:copy_diag)) copies the version, open documents,
  recent activity and the end of the logs. Paste it into your report.
