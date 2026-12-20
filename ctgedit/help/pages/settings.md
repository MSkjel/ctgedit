# Settings

Tools > Settings… ([[Ctrl+,]], the gear at the right of the ribbon, or
[open it from here](action:options)) shows every page in one scrolling list: Appearance,
Canvas, Mouse, Keyboard, Editing, Drawing, Pages, Libraries, Jobs, Ribbon, Simulate and
Advanced. Click a page on the left to jump to it. The Simulate window's Settings button opens
the Simulate page, also when no editor window is open.

Changes apply as you edit. Typed paths and numbers apply when you leave the box. **Close** keeps
them. **Revert to Opening Values** puts back everything the window opened with; **Undo Last
Change** puts back only the setting changed last, one step at a time.

Every setting's tool tip says what it does and what its default is.

## Searching and resetting settings

Type in the search box ([[Ctrl+F]]) to filter settings across all pages. The **.\*** button
makes it a regular expression.

A changed setting has an accent bar on its left. Right-click a setting for **Reset to Default**
and **Copy Setting Name**. Search for **@modified** (or the funnel at the end of the search box,
Show Modified Settings Only) to see only what you've changed.

## Appearance

The preview at the top shows your choices before they apply.

- **Window**: theme (Dark, Light or Match Windows), accent colour, density (Compact,
  Comfortable or Touch), text size, following the Windows text size, high contrast, and when
  the keyboard focus shows. The accent is adjusted where needed so text on it stays readable.
- **Messages**: how long messages stay, results shown over the page, and taskbar progress. See
  [Messages and tasks](the-window.md#messages-and-tasks).
- **Document tabs**: where new tabs open, **After closing a tab, show** (the tab next to it, or
  the page you had open before), confirming before closing a pinned tab, tab width, close
  buttons and pinned tab names. See [Document tabs](the-window.md#document-tabs).
- **Panels**: tabs above or below, and compact title bars.
- **Objects panel**: what rows show, where the eye and padlock go, rename on second click,
  double-click action, following the page selection, and keeping the filter. See
  [Reading a row](objects-panel.md#reading-a-row) and [The Objects panel](objects-panel.md).

None of this is saved in pages or printed.

## Canvas

- **Page and grid**: the grid and snap switches of the View menu, what shows outside the page
  (see [Around the page](the-window.md#around-the-page)), the page edge and shadow, grid style
  and major lines, the grid outside the page, and the pixel grid. See
  [Grid and snap](drawing.md#grid-and-snap).
- **Guidelines**: the View menu's switches, guideline width, grab and snap distance, colour,
  and smart guides with their outline and snap radius.
- **Selection**: selection colour, handle size, outline width, the box around several selected
  objects, the hover outline, the live selection box preview, and the padlock pointer.
- **Opening a page**: where a page opens (where you left it, fitted or 100 %), the most a small
  page or an element zooms in, and how many page views are remembered. See
  [Opening where you left off](opening-and-saving.md#opening-where-you-left-off).
- **Underlay**: defaults for new underlays, remembering them per page, and drawing resolution.
  See [The underlay](underlay.md).

## Mouse

- **Mouse**: the wheel zooms (default) or scrolls (the Simulate window follows the same
  choice), touchpad panning (off by default, since Windows reports touchpads as small wheel
  turns), how precise the pointer has to be, the back and forward buttons, double-click on the
  empty page, and how slow Mouse Slow Speed is.
- **Zoom and scroll**: wheel zoom step, stopping at 100 %, round zoom levels, animated zoom,
  middle double-click, the most Zoom to Selection zooms in, edge scrolling and its speed, scroll
  bars, touch screen and pen, the margin Fit Page leaves, and saved views a page keeps.
- **Navigation**: where the navigation bar sits and how it fades, overlay opacity, the
  navigator's size, corner and hiding, and the cross hair.
- **Selecting**: dragging on large objects, clicking a selected object in a group,
  Ctrl+Shift+drag, and scrolling to objects selected in a panel. See
  [Select with the keyboard](selecting-and-arranging.md#select-with-the-keyboard).
- **Moving and copying**: the modifier key scheme (Graphics Builder or design tools), which key
  drags a copy, whether Duplicate repeats the last offset, the paste offset, whether paste goes
  next to the original or at the pointer, and whether pasted objects open their properties. See
  [Move](selecting-and-arranging.md#move).

## Keyboard

- **Keys**: the keymap, **ctgedit** (default; [[A]] is the Symbol tool, [[S]] opens the command
  palette), **Graphics Builder** ([[S]] is the Symbol tool) or **Design tools** ([[Ctrl+G]]
  groups, [[Ctrl+Shift+G]] ungroups). The Graphics Builder's function keys are in every keymap.
  - Search by command name, menu or key ("ctrl+d"). **Record Keys** filters by the next key you
    press.
  - The table shows each command's keys, where they work (**Window** or **Canvas**), and
    whether they're the keymap's (**Default**) or yours (**User**). Keys marked **Fixed**
    (arrows, Esc, Space, Enter and so on) can't be reassigned.
  - Double-click a command to change its keys. A key already in use shows in red: **Use
    Anyway** moves it, **Choose Another** picks a different key. **Remove** clears the
    command's keys and **Reset** restores the keymap's.
  - The Simulate window's commands are listed last. Their keys only work in the Simulate
    window, so they don't clash with the editor's. While Page Keys is on, the simulated page
    gets every key except a few window commands (see [The page](simulate.md#the-page)).
  - **Reset All** drops all your own keys. **Export…** and **Import…** save and load keymaps.
- **Arrow keys**: the move step, what Shift and Ctrl + arrow do, the large step, whether arrows
  follow the grid, whether quick presses join into one undo step, and scrolling the page with
  nothing selected.
- **Tab key**: Tab selects the next object, and in what order.
- **Command palette and Quick Open**: whether the palette opens with the last search, where
  Quick Open searches first, and how many rows they show.
- **Other windows**: whether + and - zoom in the Bitmap Editor and magnifier, and which key
  resets the manual's text size.

Key changes apply everywhere at once: menus, tool tips, the palette and Help > Keyboard
Shortcuts.

## Editing

- **Tools**: show the old V3 / V4 tools, and keep the current tool after drawing. The tool keys
  are on the [Keyboard](#keyboard) page.
- **Text**: double-click to edit in place, and whether Enter starts a new line or finishes. See
  [Text, numbers and fonts](text-and-numbers.md).
- **Expressions**: colours and hints in Cicode fields, tag suggestions, and how long a pause in
  typing before the Cicode is checked. See [Check](properties.md#check) and
  [Expressions](properties.md#expressions).
- **New objects**: colours of new objects, the style they take (see
  [The look of new objects](drawing.md#the-look-of-new-objects)), whether a style previews on the
  page when you point at it (see [Named styles](colours.md#named-styles)), whether new objects
  open their properties, what Esc does while drawing point by point, and whether a placed symbol
  lands by its top left or centre.
- **Objects**: allow changing an object's AN, which tab Object Properties opens on (see
  [The property sheet](properties.md#the-property-sheet)), confirm deletes, and the animation
  point count that turns the status bar amber (see [The status bar](the-window.md#the-status-bar)).
- **Genie forms**: skip the genie form, and add a Group button to it.
- **Arrange**: align to the selection box, the last selected object, or the page (see
  [Align objects](selecting-and-arranging.md#align-objects)), turn gradients with the shape, and
  turn about the same centre each time so four quarter turns land exactly where they started.
- **Properties panel**: arrow keys in number fields, label dragging and its speed, what X, Y, W
  and H mean with several objects selected, and whether the property search survives a
  selection change. See [The Properties panel](properties.md#the-properties-panel).
- **Undo and redo**: undo memory, and whether Undo and Redo select and show what they change,
  and for how long. See [Undo and the saved state](the-window.md#undo-and-the-saved-state).

## Drawing

Where ctgedit and the Graphics Builder draw differently, pick which you want. Open pages redraw.

- **Labels**: how `@(…)` labels show (see [Text, numbers and fonts](text-and-numbers.md#labels-in-several-languages)),
  and stacked labels: only the top copy (default) or every copy, as the Graphics Builder does.
- **Genies**: draw a composite genie from its own objects (default) or its composition cache.
- **Texts and buttons**: whether an uneven resize stretches text (on, as the Graphics Builder
  does), and XP-style buttons.
- **Pictures**: when picture options open (see [Picture options](bitmaps.md#picture-options)),
  what Ctrl+V takes from other programs, the size that's flagged as large, and a colour to make
  transparent.
- **Embedded controls**: ActiveX, Process Analyst and the other controls show as they look
  (default) or as boxes. See [ActiveX controls](special-objects.md#activex-controls).

## Pages

- **When a page opens**: reapply a changed template (see
  [Page templates](templates.md#when-a-template-changes)), update changed symbols and genies,
  rebuild a whole genie when only a nested genie changed, use placeholders for missing libraries
  (see [A genie, symbol or template is missing](troubleshooting.md#a-genie-symbol-or-template-is-missing-or-empty)),
  show the bar listing automatic updates, and how long an automatic update waits so you can
  still redo.
- **New pages**: the default name for new pages, allow editing template objects on pages, and
  list system pages in Page Properties' Previous and Next lists.
- **Printing**: the default print orientation.
- **Files and folders**: how to tell you that another program changed an open page and what to
  do then (see [Notices over the page](opening-and-saving.md#notices-over-the-page)), the text
  code page, and whether unstorable characters are saved as ?.
- **Recovery and history**: autosave interval, how many earlier versions to keep and how much
  space they may use (see [Earlier versions of a page](opening-and-saving.md#earlier-versions-of-a-page)),
  and how many batch backups to keep and for how long (see
  [Restore a backup](troubleshooting.md#restore-a-backup)).
- **Starting and switching pages**: what opens on start, Ctrl+Tab order (see
  [Document tabs](the-window.md#document-tabs)), recent pages kept, and whether a second launch
  goes to the running editor.
- **Open and Save As**: shorten shared name prefixes, when the preview pane shows, whether it
  shows the saved picture or a fresh render, and matching names with the letters in order
  (`mtr` finds `motor`). See [The page browser](opening-and-saving.md#the-page-browser).

## Libraries

- **After saving**: write fast display files (.ctF) and replace out-of-date ones, ask what to
  update after saving a template, offer Update Pages after a super genie save, what to do with
  the genies and closed pages that use a saved genie, symbol or template (ask, update in the
  background, or leave them; see [When you save a genie](library-elements.md#when-you-save-a-genie)
  and [When a template changes](templates.md#when-a-template-changes)), whether open tabs wait for
  the background update and in what order they are updated, close the Graphics Builder after
  saving a library (see [Close the Graphics Builder](graphics-builder.md#close-the-graphics-builder)),
  and warn before saving into a library that ships with Plant SCADA.
- **Library folders**: extra library folders, searching all projects for libraries, a shared
  install, path mappings, a shared styles file (see [Named styles](colours.md#named-styles)), and
  following libraries changed by other programs.
- **Library panel**: card preview, Ctrl+wheel card sizing, and how many recent elements to keep.
  See [Find an element](library-panel.md#find-an-element).

**Write fast display files (.ctF)** is Plant SCADA's own setting (`[Animator] FastDisplay` in
`citect.ini`), shared with the runtime and the Graphics Builder.

### Shared install

Use this on a computer without Plant SCADA, to work on the projects of another computer's
install through a file share. Pick the shared folder that holds its `Config` and `User` folders
(for example `\\server\AVEVA Plant SCADA 2023 R2`, or a mapped drive). Restart to use it.

- Its citect.ini and project list name the other computer's folders. Folders inside its install
  folder are read as the same folders under the share.
- Projects the other computer keeps in other folders, such as `D:\Projects`, need a row in
  [Path mappings](#path-mappings).
- citect.ini is never changed. Change it on the computer Plant SCADA is installed on.
- Compile, the runtime and the Graphics Builder need Plant SCADA on this computer, so they are
  off.
- The Cicode simulator reads the same projects through the same folders.
- Leave it empty to use this computer's own install.

### Path mappings

The install's files can name folders as another computer sees them. Each row reads a folder
they name (for example `D:\Projects`) as a folder this computer reaches (for example
`\\server\Projects`). The row whose folder is the longest match wins; capitals do not
matter. Restart to use them.

- **Check Projects** reads the install's project list with the rows and shows where each
  project is found. A folder without a pages.DBF is named as not a project folder.
- Two rows for the same folder with different folders on this computer cannot be kept.
- When `CTG_SCADA_SHARE` or `CTG_PATH_MAP` is set where ctgedit is started, it is used
  instead of the setting, and the setting's row says so.
- Pages and libraries are read and saved through the mapped folders. The project list keeps
  its paths as they are, for the computer that runs the project.
- The Cicode simulator is started with the same rows.

## Jobs

- **Compile and run**: ask whether to compile before Run, and when to show compile results.
- **Helper processes**: how many helper processes work at once, and the fewest pages each gets.
  See [Helper processes](#helper-processes).
- **Progress figures**: show elapsed time, time left and counts, and how the estimate behaves.
  See [Progress figures](update-pages.md#progress-figures).
- **Busy projects**: how long saves wait when another ctgedit process is writing the same
  project. See [When a page cannot be updated](update-pages.md#when-a-page-cannot-be-updated).
- **Long jobs**: timings for background tasks, helper processes, previews and large saves.

## Ribbon

- **Groups shown**: hide ribbon groups you don't use. Their commands stay in the menus and the
  palette.
- **My Commands**: your own group at the end of the Design tab.
- **Quick Access**, **Right-click menu** and **Selection toolbar**: which commands they hold,
  and how long the selection toolbar waits before showing again.
- **Contextual tabs**: selecting a text, shape or genie opens its tab. Off by default: the tab
  appears and is tinted, and Design stays shown with its drawing tools.
- **Tool tips**: show the key and a description in tool tips.

**Reset All Settings…** shows every group again and empties My Commands.

## Simulate

The Simulate window's options are described in
[Simulate settings](simulate.md#simulate-settings). Changes reach an open Simulate window at
once. They include Space+drag panning, the starting clock speed, what Step runs, the zoom a
page opens at, reload timings, list limits, refresh rates, whether page code may use DLLs
and SQL databases (off by default; see [DLLs and databases](simulate.md#dlls-and-databases)),
and the Cicode simulator to use.

## Advanced

- **Diagnostics**: the developer and diagnostic tools (the thumbnail backdrop and dynamics
  badges), and checking each opened page's display: it draws each page again in a second
  process and reports differences (see [Check the page display](troubleshooting.md#check-the-page-display)).
- **Tables**: how columns fit their content. See [Panels](the-window.md#panels).
- **Tags panel**: starting column widths for the [Tags panel](tags-panel.md#the-columns).
- **Updates**: look for a new version when ctgedit starts (see [Updates](getting-started.md#updates)).
- **Settings window**: the pause before a change applies.

## Reset, export and import

They are in the **Manage Settings** menu at the bottom left.

- **Reset All Settings…** asks first, then resets every setting on every page, except fast
  display files, also the ones the search hides. **Undo Reset** then puts back the values from
  just before it.
- **Export…** saves the groups you tick (options, keys, ribbon, layout, styles, colours, recent
  pages, guidelines) to a file.
- **Import…** loads them. **Merge** (default) only sets what's in the file; **Replace** also
  resets the rest of those groups. Recent pages and window layout aren't ticked by default.

## Where ctgedit keeps its settings and files

- Settings: the registry, under `HKEY_CURRENT_USER\Software\ctgedit\editor`.
- Logs, recovery copies and backups: `%LOCALAPPDATA%\ctgedit` (Help > Open Log Folder).
- Nothing is written into pages or projects.

Environment variables for support: `CTG_LIB_PATH` (extra library folders), `CTG_SCADA_SHARE`
(the shared install), `CTG_PATH_MAP` (the path mappings), `CTG_SCADA_BIN` (the
Plant SCADA `Bin` folder), `CTG_CODEPAGE` (the code page), `CTG_SETTINGS_INI` (an INI file
instead of the registry) and `CTG_DATA_DIR` (the data folder).

## Coming from the Graphics Builder

Each option from the Graphics Builder's Options dialog is on the page that fits it. Searching
for its Graphics Builder name finds it.

| Graphics Builder | ctgedit |
|---|---|
| Display properties on new | Editing > New objects open their properties |
| Display properties on copy | Mouse > Pasted and duplicated objects open their properties |
| Save template warning | Libraries > Ask what to update after saving a template |
| Modify AN field | Editing > Allow changing an object's AN |
| Disable genie forms | Editing > Skip the genie form and open the object properties |
| Display group button | Editing > Add a Group button to genie forms |
| Compile enquiry message | Jobs > Ask whether to compile before Run |
| Fast runtime display | Libraries > Write fast display files (.ctF) |
| List system pages | Pages > List system pages in Page Properties |
| Show version 3.xx/4.xx tools | Editing > Show the old V3 and V4 tools |
| XP style buttons by default | Drawing > Draw new buttons in the XP style |
| Transparent paste | Drawing > Transparent colour in pasted pictures |

They default to the Graphics Builder's values but are stored separately, except fast display
files, which both share.

See [Set Graphics Builder Options](aveva:1172083) in the AVEVA help.

## Helper processes

Long jobs run in helper processes, so the editor stays usable while they work: updating the
open tabs after a genie save, Update Pages, Update Users, the update of closed pages after a
library save, Find in closed pages and Check Project. More helpers finish a big project
sooner, but each uses about 400 MB.

Settings > Jobs > **Helper processes at once** is the most that work at the same
time, for all these jobs together:

- **Automatic** uses half the processors, at most 4, and fewer when memory is short. You can
  pick 1 to 16 instead.
- The open tabs come first. Each window always has one helper for its tabs; more join while
  there is room.
- A job takes the helpers that are free when it starts, and always at least one, so it never
  waits for another job.
- **Pages each helper gets at least** (8 by default): a job over fewer pages starts fewer
  helpers.
