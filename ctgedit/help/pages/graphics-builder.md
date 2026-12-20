# Working alongside the Graphics Builder and Studio

ctgedit and the Graphics Builder edit the same files, so you can use both on one project, but
not on the same page or library at the same time. Plant SCADA Studio starts a Graphics Builder
of its own, even when you do not see it.

## The Graphics Builder keeps its own copy

The Graphics Builder works on a copy of a page in memory. After you save the page in ctgedit it
still shows the old version, and if you save the page there, its copy overwrites your change.

So ctgedit asks before saving a page that is also open in the Graphics Builder. **Save Anyway**
saves; then reopen the page in the Graphics Builder. Better: close the page in the Graphics
Builder without saving first.

For the same reason:

- Update Pages skips pages that are open in the Graphics Builder;
- Pack Libraries is refused while the Graphics Builder runs;
- the Graphics Builder keeps the library elements it has loaded until it is closed. After
  changing a library in ctgedit, close the Graphics Builder before you use that library there.

## Close the Graphics Builder

Tools > **Close Graphics Builder** (also on the reminder) closes it, so that it reads the
libraries again when it next opens. Studio goes on without it.

With a page open there, ctgedit asks first. **Close It** closes it as its own Close button does,
so it asks about unsaved changes. If it is still open after 15 seconds, **Wait** gives it more
time, **End It** ends it at once and loses what it hasn't saved, and **Cancel** leaves it open.

Settings > Libraries > **Close the Graphics Builder after saving a library** does this each time
you save a library element.

## A page changed by another program

When the Graphics Builder or another program changes a page or library you have open, ctgedit
asks what to do. **Reload** shows the version on disk. With unsaved changes you choose between
**Reload (Discard Mine)** and **Keep Mine**.

Tick **Don't ask again** to keep your answer, or set it in Settings > Pages > **When another
program changes an open page**. A page with unsaved changes is always asked about.

## The install and project

ctgedit works on the active install: the one Studio, the Graphics Builder and the runtime use.
The status bar shows each page's project, in amber when the page is not in the active install.

## Studio's own tasks

Tags, equipment, content types, menus, alarms, the include list, clusters and the runtime setup
are configured in Plant SCADA Studio. Tools > External Tools starts the Plant SCADA tools:
**Plant SCADA Studio** ([[F12]]), **Cicode Editor**, **Runtime Manager**, **Computer Setup
Wizard** and **Computer Setup Editor**.

> **Coming from the Graphics Builder:** you do not need the Graphics Builder to make a page
> reach the compiler and the runtime: a ctgedit save writes the same files and database rows.
> Keep one editor per page at a time and nothing is lost.

See [Graphics Builder](aveva:1172081) in the AVEVA help.
