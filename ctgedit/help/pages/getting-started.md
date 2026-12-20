# Getting started

## Start ctgedit

- `ctgedit` reopens the pages you had open last time, or shows the start page.
- `ctgedit MyPage.ctg` opens that page, in the ctgedit already running if there is one (Settings >
  Pages and libraries > "Open pages in the ctgedit already running").
- `ctgedit --new-instance` starts a separate editor.

If ctgedit did not close normally, it offers the unsaved changes it kept (see
[Recover unsaved changes](troubleshooting.md#recover-unsaved-changes)).

## The start page

With no page open, the canvas shows your recent pages, **Open Page…** ([[Ctrl+O]]) and **New…**
([[Ctrl+N]]).

## Open a page

1. Choose File > Open… ([[Ctrl+O]], or [open it from here](action:open)).
2. Pick the project on the left, then the page. The search box finds pages by name, title or
   comment.
3. Click **Open**, or double-click the page.

See [The page browser](opening-and-saving.md#the-page-browser).

## Make a change

1. Click an object to select it. Drag it to move it; drag a handle to resize it.
2. Double-click it for its properties (a genie opens its parameters).
3. To draw, pick a tool on the ribbon's Design tab, or press its key over the canvas ([[R]]
   rectangle, [[T]] text, [[L]] line), and drag on the page.

[[Ctrl+Z]] undoes, [[Ctrl+Y]] redoes.

## Save

File > Save ([[Ctrl+S]]) writes everything the compiler and runtime need. See
[Opening, creating and saving pages](opening-and-saving.md#save-a-page).

> **Warning:** if the page is also open in the Graphics Builder, saving it there later
> overwrites your change. Close it there without saving, or reopen it there after saving here.

## Compile and run

- File > Compile Project ([[Alt+F10]]) compiles the project and lists the messages.
- File > Run in Plant SCADA ([[F5]]) saves, compiles and shows the page in the runtime.

See [Compile and run](compile-and-run.md).

## Updates

When a new version is out, the status bar says so; click it to see what's new. **Install**
updates and restarts ctgedit, asking about unsaved pages first. Help > Check for Updates checks
now; Settings > Advanced > Updates turns the check off.

## Next steps

- [The editor window](the-window.md)
- [Drawing objects](drawing.md) and [Object properties and animation](properties.md)
- [Symbols and genies: the Library panel](library-panel.md)

> **Coming from the Graphics Builder:** you don't choose a project first. Each page works with
> its own project and its includes. Pages open as tabs; Window > New Window opens another window.
