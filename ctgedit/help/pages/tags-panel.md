# The Tags panel

The Tags panel (on the left; View > Panels > Go to Tags, [[Ctrl+T]]) lists
the variable tags the current page can use.

## Which tags are listed

The panel lists the tags of the page's project, the projects it includes, and the projects
compiled with it. A tag added in Plant SCADA Studio shows when you come back to ctgedit.

- **Project:** shows the tags of one project only, or of all of them.
- **From:** is shown when several compiled projects include the page's project. It chooses
  the compiled project whose tags are listed.

## The columns

Point at a cut-off cell for the whole text, drag a divider, or right-click the column titles for
**Fit Columns to Contents**.

## Find a tag

Type in the search box to find tags by name, type, equipment or comment. [[Ctrl+T]] goes
straight to the search box.

## Use a tag

- **Double-click** a tag to select the objects that use it on the page.
- **Ctrl+C** copies its name.
- **Right-click** it for **Find in Project** and **Replace Tag…**, on all pages of the project.
- **Drag** a tag into any text or expression field to type its name there.
- **Drag** a tag onto a placed genie. A genie with one tag parameter is bound at once; otherwise
  its parameter dialog opens with the tag name on the clipboard.

## Where the page uses a tag

Choose a tag: **On this page** lists every field that names it, by its tag name or its
equipment reference (`Pump1.Speed`), and whether it **Reads** or **Writes** the tag.
**May use** means the field makes the name when the page runs, or gives the tag or its
equipment to a function or a popup. Double-click a use to select its object. **Mark on page**
outlines the objects, blue where they read the tag and amber where they write it.

Expression fields also complete tag names as you type (see
[Expressions](properties.md#expressions)).

> **Coming from the Graphics Builder:** its Insert Tag stops at 5,000 rows ('List too big.');
> ctgedit lists every tag the page can use.

See [Tag Extensions](aveva:1064764) in the AVEVA help for how tags and equipment items are
referenced in expressions.
