# Update Pages

A page keeps its own copy of every template, genie and linked symbol it uses. When you change
one in its library, pages keep the old copy until they're updated. Project > Update Pages… updates
them all at once, across a project and the projects it includes.

## Run Update Pages

1. Choose Project > Update Pages… (or [open it from here](action:update_pages)). Nothing needs to
   be open.
2. Under **Projects**, pick the **Root project**. Any project can be the root, even one with no
   pages of its own. **Browse…** picks a project folder that isn't listed.
3. Under **Projects to update**, tick the projects whose pages you want updated. See
   [The include tree](#the-include-tree).
4. Under **Update**, choose what to bring up to date:
   - **Page templates**: pages whose template changed get the new template objects, also when
     [a template it is built on](templates.md#a-template-built-on-another-template) changed. "Also apply
     the template's page size, page colour and page properties" copies those too.
   - **Genies and super genies**: placed genies are composed again, keeping their parameter
     values.
   - **Symbols**: placed symbols take the new size and shape, keeping their position.
   - **Save the library genies and templates in the chain first**: see [The chain](#the-chain).
   - **Update every page, also the ones that are up to date**: rewrites every page. Use it when
     a page doesn't match its library but Update Pages says it's up to date. It's much slower.
5. Leave **Back up each page before it is changed** ticked.
6. Click **Update Pages**.

To see the scope first, click **Find Out-of-Date Pages** under **Out of date**. It lists each
page the run would update, and why. It changes nothing. Untick a page to leave it out of the run.

A progress window shows how far it has got (see [Progress figures](#progress-figures)). You can
keep working meanwhile: a page you open is left by the run and updated in its tab at the end,
once you have finished typing or dragging on the canvas.
**Stop After This Page** stops the run; the pages already done stay updated.

Only pages that use a changed element are rewritten. Compile the project afterwards to see the
changes in the runtime.

- **Pages open in ctgedit** are updated in their tabs. One with unsaved changes of yours stays
  unsaved: save it to keep the update.
- **Pages open in the Graphics Builder** are skipped, since it would overwrite them. Close them
  there and run Update Pages again.
- Page files that aren't registered in their project are left alone.

## The summary

When the run ends, a message says how it went. **Show Results** in it opens the summary (the
bell keeps the message). Its table lists each page the run touched: updated, left as it was,
skipped or failed, and what changed. Double-click a page to open it.

- **Copy** puts the text and the table on the clipboard.
- **Open Log** opens the activity log, which says what happened to each page.
- **Restore…** opens Restore Backup on this run's backup.
- **Open Backup Folder** shows the backup, if one was made.
- **Compile Project** compiles the project so the runtime shows the changes.

## The include tree

- Each project appears once, where it's first included.
- Projects with no pages are greyed out.
- AVEVA's Include and System projects aren't listed and are never changed.
- ctgedit remembers the projects you clear, per root project.

## The chain

A genie that places another genie keeps its own copy of it, and so does a template. If genie B
places a changed genie A, Update Pages on its own gives the pages the new A, but B in its
library keeps the old one.

"Save the library genies and templates in the chain first" fixes that: it saves every genie,
super genie, template and symbol in the ticked projects' libraries that places a changed
element, as Edit > Library > Update Users does (see
[Update users](library-elements.md#update-users)).

"Also compose their nested genies again where they differ from their libraries" catches genies
that claim to be up to date but hold an old nested copy. This is slow on large libraries.

The chain leaves alone libraries of projects you didn't tick, libraries that ship with Plant
SCADA, and genies open in a tab with unsaved changes. Restart the Graphics Builder afterwards,
since it keeps the old library elements in memory.

## Progress figures

The progress window shows what it's doing, the time left, and how many pages were updated,
unchanged, skipped or failed. Settings > Jobs > Progress figures turns these off or tunes the
estimate.

## Helper processes

Pages are updated in helper processes so the editor stays usable. Settings > Jobs > Helper
processes sets how many (see [Helper processes](settings.md#helper-processes)).

## When a page cannot be updated

- **The project database is in use** (Plant SCADA Studio has it open): close Studio and run
  again.
- **Changed by another save**: if the page keeps changing, run again later.
- **Rows not written yet**: the next run writes the page's database rows first.
- **Not checked**: pages left after Stop After This Page. Run again to check them.

You can keep editing while Update Pages runs. Your own saves wait for it.

## How ctgedit knows a page is out of date

A page is out of date when a library element it uses has a newer version, or when a genie it
places nests a genie that changed. A page can stay out of date when only a nested genie changed
and its parent genie hasn't been saved again (see [The chain](#the-chain)).

Placeholders the Graphics Builder left for a missing library (see
[A genie, symbol or template is missing](troubleshooting.md#a-genie-symbol-or-template-is-missing-or-empty))
are placed again once the library is back.

## Undo an Update Pages run

With the backup option on, Project > Restore Backup… puts the pages, their database rows and any
library files back. See [Restore a backup](troubleshooting.md#restore-a-backup).

## Other ways a page catches up

- Opening a page updates its changed template, symbols and genies. You can undo it, and turn it
  off in Settings > Libraries. See
  [When you save a genie](library-elements.md#when-you-save-a-genie).
- Saving a template, symbol or super genie offers to run Update Pages.
- Tools > Update Template on This Page reapplies the current page's template.

> **Coming from the Graphics Builder:** this is its Tools > Update Pages, with a free choice of
> root and included projects, a choice of what to update, parallel helpers and a backup.

See [Update Pages in the AVEVA help](aveva:1172117).
