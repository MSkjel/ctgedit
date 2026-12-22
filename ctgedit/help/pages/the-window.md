# The editor window

Every command is in the menus; the ribbon, panels and context menus are shortcuts to them.

## The ribbon

**Quick Access** (top left) has New, Open, Save, Undo and Redo. On the right are
[Search](#search) ([[Ctrl+K]]), Compile Project, Run, Simulate Page and Settings ([[Ctrl+,]]).
A greyed command's tool tip says what it needs.

The **Design** tab:

| Group | What it has |
|---|---|
| Select | the Select tool, Goto Object, Find, locking, the **Filter** menu (what a click or a box selects) |
| Place | Symbol, Paste Genie, Symbol Set, Import; its group menu has the other paste commands |
| Create | the drawing tools and [Colours](drawing.md#the-look-of-new-objects) for new objects |
| Styles | [named styles](colours.md#named-styles); point to preview, click to apply |
| Modify | Duplicate, Rotate, Flip, Adjust Position and Size, Convert to Bitmap, Cut Link, Delete |
| Arrange | align, Align…, Distribute, Group, Ungroup, Order; its group menu has Make Same Size and Space |
| Properties | Genie Parameters, Object Properties, Page Properties, Copy / Paste Appearance and Animation |

The **Tools** tab has **Colours**, **Project** (Check Project and the project jobs), **Library**,
**Pictures** and **External Tools**. **Text**,
**Shape** and **Genie** tabs appear when the selection has text, shapes or genies.

### Group menus

Click a group's name for a menu of all its commands.

### When the window is narrow

Buttons lose their labels first: Styles, Modify and Create, then Arrange, then the rest. Then
groups fold into one button: Properties and Styles first, then Arrange and Modify, then Create.
Place keeps its Symbol tool and shows its other commands as icons.

### Collapse the ribbon

View > Layout > Collapse the Ribbon ([[Ctrl+F1]]), or double-click a tab, leaves only the tab row. Click
a tab to show its commands.

### Tool tips

Press [[F1]] while pointing at a command for its help. Settings > Ribbon turns the longer tips
off, hides groups and adds your own (see [Settings](settings.md#ribbon)).

## The canvas

Right-click an object for its commands, or empty space for Paste, Fit Page, Fit All Objects and
Page Properties. An accent frame round the canvas means the keyboard is on the page.

## Zoom and pan

- **Mouse wheel**: zooms about the pointer. [[Alt]] + wheel zooms finely, [[Shift]] + wheel
  scrolls sideways. Settings > Mouse can make the wheel scroll instead.
- **Touchpad**: pinch zooms. Settings > Canvas turns on two-finger panning.
- **Touch screen and pen**: two fingers pan and pinch, a long press opens the context menu.
- **Pan**: drag with the middle button, hold [[Space]] and drag, or use the **Hand** tool
  ([[H]]).
- **Zoom In / Zoom Out** ([[Ctrl+=]] / [[Ctrl+-]]) step through round levels from 2 % to 6400 %.
- **Zoom Box** ([[Z]]): drag a box to zoom to it. Click zooms in 2x, [[Alt]] + click zooms
  out. Hold [[Z]] to use it briefly; [[Ctrl+Shift]] + drag also works.
- **Middle double-click**: Fit All Objects.
- When the page is out of view, click the **Page** chip at the edge for Fit Page.

## Previous View and Next View

View > Zoom > Previous View ([[Alt+Left]]) goes back to before the last zoom or pan; Next View
([[Alt+Right]]) goes forward. So do the mouse's back and forward buttons.

## Saved views

View > Saved Views keeps named views of a page. **Save Current View…** adds one; **Manage Saved
Views…** reorders, renames and removes them. They aren't saved in the page.

## The navigation bar

The bar at the bottom of the canvas has the zoom and view tools. Click the zoom level to type
one. Right-click the bar for **Customise…** and **Position**.

## The rulers

View > Show Rulers ([[Ctrl+R]]) shows rulers in page pixels. Drag from a ruler onto the page to
make a [guideline](drawing.md#guidelines). Double-click a ruler for Guidelines Setup, or the
corner for Fit Page.

## The navigator

View > Show Navigator ([[Ctrl+Shift+N]]) shows a small map of the page with the visible part framed.
Click to jump, drag the frame to pan. View > Panels > Navigator shows it as a panel.

## Around the page

You can draw and move objects outside the page too, within -32000 to 32000.

- View > Zoom > Fit Page ([[Ctrl+0]]) shows the whole page with a margin.
- View > Zoom > Fit All Objects ([[Ctrl+3]]) shows everything, including objects off the page:
  [Fit All Objects](action:zoom_all).
- View > Zoom > Zoom to Selection ([[Ctrl+2]]) centres the selection.
- View > Zoom > Zoom 100% ([[Ctrl+1]]).

View > Outside the Page chooses what surrounds the page. Settings > Canvas sets the page edge and
shadow.

Animation points (old records that reserve an AN) show as a small cross with their AN.

## Panels

| Panel | Use it to |
|---|---|
| [Objects](objects-panel.md) | see the page's objects as a tree, select inside groups and genies, hide objects while you work |
| [Library](library-panel.md) | find and place symbols and genies |
| [Tags](tags-panel.md) | find tags and equipment and drag them onto genies |
| [Properties](properties.md) | change the selected objects, or the page |
| [Findings](troubleshooting.md#the-findings-panel) | see what Check Page, Check Project, Compile and Check Workspace found |
| [History](#history-panel) | see the undo steps and jump to any of them |
| [Changes](#changes-panel) | see what changed since the save |

View > Panels shows or hides each. Drag a panel by its title to dock, stack or float it.
Double-click a floating panel's title to dock it again.

## Document tabs

Each open page or library element has a tab with its own undo history, selection and zoom. A
lock means read-only; a dot means unsaved changes. A middle click closes a tab. Settings >
Appearance can open new tabs next to the current one.

Right-click a tab for:

| Command | What it does |
|---|---|
| Close Page | closes it ([[Ctrl+W]]) |
| Close Others | closes every other tab |
| Close to the Right | closes the tabs after it |
| Close Saved | closes tabs without unsaved changes |
| Close All Pages | closes every tab ([[Ctrl+Shift+W]]) |
| Pin Tab / Unpin Tab | keeps the tab at the left |
| Reopen Closed Page | reopens the last closed page ([[Ctrl+Shift+T]]) |
| Copy Path, Copy Name | copies the path or name |
| Show in Explorer | opens its folder |
| Show in Page Browser… | opens File > Open with it selected |
| Page Properties…, Revert to Saved… | as in the File menu |
| Move to New Window, Move to Window | moves the page to another window |

Close commands leave pinned tabs open. See
[Unsaved changes](opening-and-saving.md#unsaved-changes).


| Keys | What they do |
|---|---|
| [[Ctrl+Tab]], [[Ctrl+Shift+Tab]] | the page shown before (hold Ctrl for the list) |
| [[Ctrl+PgDown]], [[Ctrl+PgUp]] | the next or previous tab |
| [[Alt+Shift+1]] to [[Alt+Shift+9]] | tab 1 to 9 |
| [[Ctrl+Shift+T]] | Reopen Closed Page |

Drop a `.ctg` file from Explorer on the window to open it.

Window > New Window opens another editor window. Window > Move to New Window, or dragging a tab
out of the bar, moves a page to its own window.

The open tabs come back next time (see
[Opening where you left off](opening-and-saving.md#opening-where-you-left-off)).

## The status bar

From left to right:

- **Selection**: click for the Properties panel, double-click to set its position and size.
- **Messages** and **background tasks**. See [Messages and tasks](#messages-and-tasks).
- **Hidden objects**: click to show them.
- **Underlay**: click to show or hide the [underlay](underlay.md).
- **Problems**, such as missing symbols.
- **Pages out of date**: pages left with an older version of a genie you saved. Click it to update
  them (see [When you save a genie](library-elements.md#when-you-save-a-genie)).
- **Pointer position**.
- **Snap**, **Guidelines** and **Smart Guides** toggles.
- **Project**: click for its pages and includes. Amber when it isn't the active install.
- **The bell**: the message history.

Right-click the status bar to choose its fields.

## Messages and tasks

Click the bell (or View > Messages) for every message. A red badge counts new errors. The tasks
button shows what's running, with **Cancel**.

For a bug report, use **Copy Details** in the error box; **Open Log** opens the activity log.

## The drawing toolbox

View > Show Tools ([[F3]]) opens a floating window with the drawing tools.

## The magnifier

View > Zoom > Magnifier ([[F10]]) magnifies the area round the pointer 2x to 16x. The mouse wheel
changes it.

## Search

Search finds commands, pages, symbols, genies, tags, objects, settings and manual sections.
Press [[Ctrl+K]], or [[S]] over the page to open it at the pointer with the tool box. Type part
of a name, word starts ("dist h") or initials ("dh"). The Graphics Builder's command names work
too.

| Keys | What they do |
|---|---|
| [[Up]], [[Down]], [[Page Up]], [[Page Down]], [[Home]], [[End]] | move in the list |
| [[Enter]] or a click | run, open or place |
| [[Shift+Enter]] | run and keep the list open; on a library element, edit it |
| [[Alt+Enter]] or [[Ctrl+Enter]] | change the command's keys (see [Keyboard](settings.md#keyboard)); open a page in a new window; select every object listed |
| [[Ctrl+C]] | copy the highlighted name |
| [[Esc]] | close the list |

### Prefixes

| Prefix | Finds | Enter |
|---|---|---|
| `>` | commands only | runs it |
| `@` | objects on the page, by AN, name, kind, element, text or tag (`@valve`) | selects and shows it |
| `:` and a number | the object with that AN (`:581`) | selects and shows it |
| `?` | manual sections (`?smart guides`) | opens the section |
| `set:` | settings with their current value (`set:grid`) | opens Settings on it |
| `p:` `s:` `g:` `tpl:` `sg:` `t:` `f:` | pages, symbols, genies, templates, super genies, tags, functions | as in [Quick Open](#quick-open) |

### The tool box

With [[S]] over the page, the list starts with tiles for the drawing tools and your pinned
commands. Press [[1]] to [[9]] or click a tile. Right-click a row for **Pin to the Tool Box**.

## Keyboard shortcuts

Help > Keyboard Shortcuts ([[Ctrl+/]]) lists every command's keys. **Record Keys** finds a key;
**Change…** reassigns it (see [Keyboard](settings.md#keyboard)). See also the
[keyboard shortcut reference](keyboard-shortcuts.md).

Keys that work everywhere:

- [[Alt+0]] goes to the page; [[Alt+1]] to [[Alt+5]] go to the Objects panel, Library search,
  Tags search, Properties and History.
- [[Ctrl+F6]] cycles between the page, panels and tabs; [[Ctrl+Shift+F6]] goes back.
- [[Tab]] moves through a panel's fields and out of its lists; [[Esc]] returns to the page and
  puts the Select tool back.
- [[Delete]] deletes objects only while the page or the Objects panel has the keyboard.
- [[F4]] (Edit > Repeat) repeats the last arrange, rotate, group, lock or text command.

## Quick Open

File > Quick Open ([[Ctrl+Shift+O]]) finds pages, symbols, genies, templates, super genies,
tags and Cicode functions of the project and its includes. Initials work ("pl2" finds
Pump_Line2). The [Search](#search) prefixes work here too.

- [[Tab]] switches between **This project** and **All projects**.
- [[Enter]] opens or places the item; [[Shift+Enter]] edits a library element; [[Ctrl+Enter]]
  opens a page in a new window.

## Searching with a regular expression

The **.\*** button of a search box switches it to regular expressions (not case-sensitive;
`^` and `$` anchor). An invalid one gets a red frame. In Find and Replace, **Replace with** can
use `\1` or `\g<name>`.

## Isolate Selection

View > Isolate Selection ([[Ctrl+Alt+I]]) hides everything but the selection while you edit. Run
it again to bring the rest back.

## Undo and the saved state

Edit > Undo ([[Ctrl+Z]]) and Redo ([[Ctrl+Y]]) name the step they act on and select what
changed. Undoing back to the saved state clears the unsaved mark.

## History panel

View > Panels > History ([[Alt+5]]) lists the undo steps, oldest first. The current state is
bold, steps you can redo are italic, and the saved state is marked **Saved**.

Double-click a row to go to that state; Redo brings later steps back.

## Mark Changes Since Save

View > Changes > Mark Changes Since Save marks what differs from the saved file: new objects in green,
changed ones in amber, removed ones as a red dashed outline. View > Changes > Next Change ([[Alt+F5]]) and
Previous Change ([[Alt+Shift+F5]]) step through them. To compare with an older version, see
[Earlier versions of a page](opening-and-saving.md#earlier-versions-of-a-page).

## Changes panel

View > Panels > Changes lists each new, changed or removed object with what changed, old value and
new value. Double-click a row to go to the object. **Restore This Object** puts the object back as
it was in the saved file, or in the version you compare with, as one undo step.

## More room for drawing

View > Layout > More Room for Drawing ([[Ctrl+Shift+F1]]) hides the Objects, Library and Tags panels,
collapses the ribbon and fits the page. [[Alt+1]] to [[Alt+3]] still show those panels. Turn it
off to get the layout back.

## Focus Mode and resetting the layout

View > Layout > Focus Mode hides the menu bar ([[Alt]] shows it). View > Layout > Reset UI Layout
restores the default panels and ribbon. View > Refresh rereads the page's libraries and redraws.

> **Coming from the Graphics Builder:** the toolbox is the ribbon's Design tab (the floating one
> is on [[F3]]); Tools > Options is Tools > Settings. For its look, set Outside the Page to Page
> colour, turn on Grid outside the page, and turn off Page shadow.
