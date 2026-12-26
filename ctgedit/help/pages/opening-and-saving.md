# Opening, creating and saving pages

## The page browser

File > Open… ([[Ctrl+O]]) opens the page browser. The same window is used for Save As, new pages,
and picking templates or library elements.

- **Left**: projects, **Recent pages** and **Active install** (every page of the install).
- **Middle**: tabs for **Pages**, **Templates**, **Symbols**, **Genies** and **Super Genies**,
  a search box, and the results.
- **Right**: a preview. **Live render** (or [[Space]]) draws the page itself instead of its
  thumbnail.

### Tree or flat project list

**Tree** nests projects under the projects that include them; **Flat** lists each once. **With
included projects** lists a project's pages together with its includes'.

### Search and filters

Search matches names, titles, comments, areas, projects and libraries; every word must match.
Letters in order also work (`mtr` finds `motor`). Field filters: `tpl:normal`, `res:HD1080`,
`proj:Example`. A lone `!` shows only system pages.

With no match in the chosen project, Open lists the matches in the other projects.

Below the results, **Show** chooses whether system pages are listed and **Sort** orders the
results. Pages not registered in their project are marked "Not registered".

### Open

Double-click a page, or select it and click **Open**. Templates and library elements open in
their own tab (see [Editing symbols, genies and templates](library-elements.md)). **Browse…**
opens a `.ctg` from anywhere.

To follow a link, right-click the button or genie on the page > **Open Page** and its name.

> **Coming from the Graphics Builder:** File > Find is the browser's search box. The browser shows
> every project at once.

## Create a page or library element

File > New… ([[Ctrl+N]]) opens the browser in New mode. Choose **Page**, **Template**,
**Symbol**, **Genie** or **Super Genie**, and the project. The bottom bar says what's still needed.

### A new page

1. Choose the **Style**, **Resolution** and **Designed for showing title bar**, and click a
   template.
2. Leave **Linked** ticked to keep the template's objects locked and following the template.
   Cleared, they become ordinary objects.
3. Type the **Page name** and click **Create Page**.

Nothing is written until the first save. See [Page templates](templates.md).

### A new template, symbol, genie or super genie

Choose the **Library** (or **New Library**) and type a **Name** (at most 31 characters). Draw at
least one object and save. Start a super genie's name
with `!`. See [Editing symbols, genies and templates](library-elements.md) and
[Super genies](super-genies.md).

## Save a page

File > Save ([[Ctrl+S]]) writes:

- the page (`.ctg`), with a new thumbnail;
- the fast-display file (`.ctF`), or removes the old one;
- the page's rows in the project database and its Page Properties.

A failed save leaves the old page intact, and each save keeps the old version (see
[Earlier versions of a page](#earlier-versions-of-a-page)). A page made on another computer can
shift texts by a pixel on its first save, as in the Graphics Builder.

ctgedit asks first when:

- the page changed on disk since you opened it;
- it's open in the Graphics Builder (see
  [Working alongside the Graphics Builder](graphics-builder.md));
- it was damaged when opened: **Overwrite** or **Save As…**.

Read-only pages are saved with Save As.

File > Save All saves every changed page and element in every window.

## Save As

File > Save As… ([[Ctrl+Shift+S]]): pick the project and type the name. **Browse…** saves
outside the install.

## Export a picture of the page

File > Export Page… saves the page as PNG (at 100 to 300 %), SVG or PDF, without editor marks.

## Close, revert and recent pages

- File > Close Page ([[Ctrl+W]]) and Close All Pages ([[Ctrl+Shift+W]]).
- Window > Close Others, Close to the Right and Close Saved. Pinned tabs stay (see
  [Document tabs](the-window.md#document-tabs)).
- Window > Reopen Closed Page ([[Ctrl+Shift+T]]).
- File > Revert to Saved… discards unsaved changes and reloads from disk.
- File > Recent Pages.
- File > Print… ([[Ctrl+P]]) prints the page fitted to the paper.

## Earlier versions of a page

Each save keeps the previous version in `%LOCALAPPDATA%\ctgedit\history`. File > Page History…
lists them, newest first. They follow a page you rename or move. For a version:

- **Open Read-Only** opens it in its own tab to look at or copy from.
- **Compare** marks the differences on the canvas and in the
  [Changes panel](the-window.md#changes-panel).
- **Underlay** draws it faded under the page (see [The underlay](underlay.md)).
- **Restore** puts it back as one undo step, not saved yet. Unsaved changes are kept as a version
  first.
- To put back one object, use **Compare**, then **Restore This Object** in the Changes panel.

Settings > Pages > Recovery and history sets how many versions to keep (10) and the space they
may use (200 MB).

## Unsaved changes

Closing a page with unsaved changes asks **Save**, **Don't Save** or **Cancel**. A page changed
only by automatic updates defaults to **Don't Save**.

When several pages close at once, one list shows them all. Pages changed only by automatic
updates start unticked (see [Pages](settings.md#pages)).

- **Save All** saves the ticked pages and closes the rest without saving (**Save 1, Discard 1**).
- **Discard All** closes them all without saving.
- **Cancel** closes nothing.

## Opening where you left off

Pages open at the zoom and position you left them (Settings > Canvas > **Open a page at: Where I
left it**). On start, ctgedit reopens the last session's tabs (Settings > General > **When ctgedit starts**).

When another program changes an open page, ctgedit offers **Reload** or **Ignore**. When another
program saves a library an open page uses, ctgedit updates the page's symbols and genies; each
update can be undone (see [Genies](genies.md)).

## Notices over the page

A bar over the canvas shows when a page is read-only, made from a super genie, open in the
Graphics Builder too, damaged, changed by another program, or updated when it opened, with a
button to act on it. The notices also go to the bell (see
[Messages and tasks](the-window.md#messages-and-tasks)).

## Delete a page or library element

In the page browser, select the page and click **Delete…**:

- **Delete Page and Files** removes the files and the database rows.
- **Remove from Project Only** removes the rows and compiled page but keeps the `.ctg`.

The question says how many pages and menu items open the page. **Show Details…** lists them.

The page is backed up first; **Project > Restore Backup** puts it back. Compile the project
afterwards. Deleting a library element first lists the pages that use it.

## Move a page to another project

In the page browser, select the page and click **Move…**, then choose the project. A backup is
made first; **Project > Restore Backup** puts it back. If the project already has a page of that
name, rename one of them first. If the project's database is in use, the page isn't moved.

Pages that open the moved page by name find it only where the new project is included. Compile
both projects afterwards.

See the AVEVA help for [creating](aveva:1172099) and [opening or saving](aveva:1172100) pages.
