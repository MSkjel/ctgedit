# Settings

Tools > Settings… ([[Ctrl+,]], the gear at the right of the ribbon, or
[open it from here](action:options)) shows every page in one scrolling list. Click a page on the
left to jump to it.

Changes apply as you edit; typed paths and numbers apply when you leave the box. **Revert to
Opening Values** puts back everything the window opened with; **Undo Last Change** puts back the
last setting changed, one step at a time.

Every setting's tool tip says what it does and what its default is.

## Searching and resetting settings

Type in the search box ([[Ctrl+F]]) to filter settings across all pages. The **.\*** button
makes it a regular expression.

A changed setting has an accent bar on its left. Right-click a setting for **Reset to Default**
and **Copy Setting Name**. Search for **@modified** to see only what you've changed.

## Appearance

The preview at the top shows your choices before they apply.

- **Window**: theme, accent colour, density, text size, high contrast, and when the keyboard
  focus shows.
- **Messages**: how long messages stay, results shown over the page, and taskbar progress. See
  [Messages and tasks](the-window.md#messages-and-tasks).
- **Document tabs**: where new tabs open, **After closing a tab, show** (the tab next to it, or
  the page you had open before), confirming before closing a pinned tab, tab width and close
  buttons. See [Document tabs](the-window.md#document-tabs).
- **Panels**: tabs above or below, and compact title bars.
- **Objects panel**: what rows show, rename on second click, double-click action, and following
  the page selection. See [Reading a row](objects-panel.md#reading-a-row) and
  [The Objects panel](objects-panel.md).
- **Table columns**: how columns fit their content. See [Panels](the-window.md#panels).
- **Tags panel columns**: starting column widths for the [Tags panel](tags-panel.md#the-columns).

## Canvas

- **Page and grid**: grid and snap, what shows outside the page (see
  [Around the page](the-window.md#around-the-page)), the page edge, grid style and
  the pixel grid. See [Grid and snap](drawing.md#grid-and-snap).
- **Guidelines**: guideline width, grab and snap distance, colour, and smart guides.
- **Selection**: selection colour, handle size, outlines and the padlock pointer.
- **Opening a page**: where a page opens (where you left it, fitted or 100 %) and how many page
  views are remembered. See
  [Opening where you left off](opening-and-saving.md#opening-where-you-left-off).
- **Underlay**: defaults for new underlays. See [The underlay](underlay.md).

## Mouse

- **Mouse**: whether the wheel zooms (default) or scrolls, also in the Simulate window, touchpad
  panning, the back and forward buttons, double-click on the empty page, and Mouse Slow Speed.
- **Zoom and scroll**: zoom step, animated zoom, edge scrolling, scroll bars, touch screen and
  pen, the margin Fit Page leaves, and saved views.
- **Navigation**: the navigation bar, the navigator and the cross hair.
- **Selecting**: dragging on large objects, clicking into a group, and scrolling to objects
  selected in a panel. See [Select with the keyboard](selecting-and-arranging.md#select-with-the-keyboard).
- **Moving and copying**: the modifier key scheme (Graphics Builder or design tools), which key
  drags a copy, the paste offset and where paste goes. See
  [Move](selecting-and-arranging.md#move).

## Keyboard

- **Keys**: the keymap, **ctgedit** (default; [[A]] is the Symbol tool, [[S]] opens the command
  palette), **Graphics Builder** ([[S]] is the Symbol tool) or **Design tools** ([[Ctrl+G]]
  groups, [[Ctrl+Shift+G]] ungroups). The Graphics Builder's function keys are in every keymap.
  - Search by command name, menu or key ("ctrl+d"). **Record Keys** filters by the next key you
    press.
  - Keys marked **Fixed** (arrows, Esc, Space, Enter and so on) can't be reassigned.
  - Double-click a command to change its keys. A key already in use shows in red: **Use
    Anyway** moves it, **Choose Another** picks a different key. **Remove** clears the
    command's keys and **Reset** restores the keymap's.
  - The Simulate window's commands are listed last. Their keys only work in the Simulate
    window (see [The page](simulate.md#the-page)).
  - **Reset All** drops all your own keys. **Export…** and **Import…** save and load keymaps.
- **Arrow keys**: the move step, what Shift and Ctrl + arrow do, and whether arrows follow the
  grid.
- **Tab key**: Tab selects the next object, and in what order.
- **Command palette and Quick Open**: where Quick Open searches first, and how many rows show.
- **Other windows**: zoom keys in the Bitmap Editor and magnifier, and the manual's text size.

## Editing

- **Tools**: show the old V3 / V4 tools, and keep the current tool after drawing. The tool keys
  are on the [Keyboard](#keyboard) page.
- **Text**: double-click to edit in place, and whether Enter starts a new line or finishes. See
  [Text, numbers and fonts](text-and-numbers.md).
- **Expressions**: colours, hints and tag suggestions in Cicode fields. See
  [Check](properties.md#check) and [Expressions](properties.md#expressions).
- **New objects**: colours and style of new objects (see
  [The look of new objects](drawing.md#the-look-of-new-objects)), style previews (see
  [Named styles](colours.md#named-styles)), whether new objects open their properties, and
  where a placed symbol lands.
- **Objects**: allow changing an object's AN, which tab Object Properties opens on (see
  [The property sheet](properties.md#the-property-sheet)), confirm deletes, and the animation
  point count that turns the status bar amber (see [The status bar](the-window.md#the-status-bar)).
- **Genie forms**: skip the genie form, and add a Group button to it.
- **Arrange**: what Align aligns to (see [Align objects](selecting-and-arranging.md#align-objects)),
  and turning gradients with the shape.
- **Properties panel**: number fields, label dragging, and X, Y, W and H with several objects
  selected. See [The Properties panel](properties.md#the-properties-panel).
- **Undo and redo**: undo memory, and whether Undo and Redo select what they change. See
  [Undo and the saved state](the-window.md#undo-and-the-saved-state).

## Drawing

Where ctgedit and the Graphics Builder draw differently, pick which you want.

- **Labels**: how `@(…)` labels show (see [Text, numbers and fonts](text-and-numbers.md#labels-in-several-languages)),
  and stacked labels: only the top copy (default) or every copy, as the Graphics Builder does.
- **Genies**: draw a composite genie from its own objects (default) or its composition cache.
- **Texts and buttons**: whether an uneven resize stretches text, and XP-style buttons.
- **Pictures**: when picture options open (see [Picture options](bitmaps.md#picture-options)),
  what Ctrl+V takes from other programs, and a colour to make transparent.
- **Embedded controls**: ActiveX and the other controls show as they look (default) or as
  boxes. See [ActiveX controls](special-objects.md#activex-controls).

## Pages

- **When a page opens**: reapply a changed template (see
  [Page templates](templates.md#when-a-template-changes)), update changed symbols and genies, and
  use placeholders for missing libraries (see
  [A genie, symbol or template is missing](troubleshooting.md#a-genie-symbol-or-template-is-missing-or-empty)).
- **New pages**: the default name, editing template objects on pages, and system pages in Page
  Properties' Previous and Next lists.
- **Printing**: the default print orientation.
- **Files and folders**: what to do when another program changes an open page (see
  [Notices over the page](opening-and-saving.md#notices-over-the-page)), and the text code page.
- **Recovery and history**: autosave interval, earlier versions to keep (see
  [Earlier versions of a page](opening-and-saving.md#earlier-versions-of-a-page)), and batch
  backups to keep (see [Restore a backup](troubleshooting.md#restore-a-backup)).
- **Starting and switching pages**: what opens on start, Ctrl+Tab order (see
  [Document tabs](the-window.md#document-tabs)), and recent pages kept.
- **Open and Save As**: the preview pane, and matching names with the letters in order (`mtr`
  finds `motor`). See [The page browser](opening-and-saving.md#the-page-browser).

## Libraries

- **After saving**: write fast display files (.ctF), what to update after saving a template or
  super genie, what to do with the genies and closed pages that use a saved element (see
  [When you save a genie](library-elements.md#when-you-save-a-genie) and
  [When a template changes](templates.md#when-a-template-changes)), close the Graphics Builder
  after saving a library (see [Close the Graphics Builder](graphics-builder.md#close-the-graphics-builder)),
  and warn before saving into a library that ships with Plant SCADA.
- **Library folders**: extra library folders, a shared install, path mappings and a shared
  styles file (see [Named styles](colours.md#named-styles)).
- **Library panel**: card preview and recent elements. See
  [Find an element](library-panel.md#find-an-element).

**Write fast display files (.ctF)** is Plant SCADA's own setting, shared with the runtime and
the Graphics Builder.

### Shared install

Use this on a computer without Plant SCADA, to work on another computer's projects through a
file share. Pick the shared folder that holds its `Config` and `User` folders (for example
`\\server\AVEVA Plant SCADA 2023 R2`, or a mapped drive). Restart to use it. Leave it empty to
use this computer's own install.

- Projects the other computer keeps outside its install folder, such as `D:\Projects`, need a
  row in [Path mappings](#path-mappings).
- citect.ini is never changed. Change it on the computer Plant SCADA is installed on.
- Compile, the runtime and the Graphics Builder are off: they need Plant SCADA on this computer.

### Path mappings

Each row reads a folder the install's files name (for example `D:\Projects`) as a folder this
computer reaches (for example `\\server\Projects`). The longest match wins; capitals do not
matter. Restart to use them.

- **Check Projects** shows where each project of the install is found with the rows.
- When `CTG_SCADA_SHARE` or `CTG_PATH_MAP` is set where ctgedit is started, it is used
  instead of the setting.
- The project list keeps its paths as they are, for the computer that runs the project.

## Jobs

- **Compile and run**: ask whether to compile before Run, and when to show compile results.
- **Helper processes**: how many work at once. See [Helper processes](#helper-processes).
- **Progress figures**: elapsed time, time left and counts. See
  [Progress figures](update-pages.md#progress-figures).
- **Busy projects**: how long saves wait when another ctgedit is writing the same project. See
  [When a page cannot be updated](update-pages.md#when-a-page-cannot-be-updated).
- **Long jobs**: timings for background tasks and large saves.

## Ribbon

- **Groups shown**: hide ribbon groups you don't use. Their commands stay in the menus and the
  palette.
- **My Commands**: your own group at the end of the Design tab.
- **Quick Access**, **Right-click menu** and **Selection toolbar**: which commands they hold.
- **Contextual tabs**: selecting a text, shape or genie opens its tab. Off by default.
- **Tool tips**: show the key and a description in tool tips.

**Reset All Settings…** shows every group again and empties My Commands.

## Simulate

See [Simulate settings](simulate.md#simulate-settings). Page code may only use DLLs and SQL
databases if you allow it here (see [DLLs and databases](simulate.md#dlls-and-databases)).

## Advanced

- **Diagnostics**: developer tools, and checking each opened page's display (see
  [Check the page display](troubleshooting.md#check-the-page-display)).
- **Updates**: look for a new version on start (see [Updates](getting-started.md#updates)).
- **Settings window**: the pause before a change applies.

## Reset, export and import

They are in the **Manage Settings** menu at the bottom left.

- **Reset All Settings…** asks first, then resets every setting except fast display files.
  **Undo Reset** puts the values back.
- **Export…** saves the groups you tick (options, keys, ribbon, layout, styles, colours, recent
  pages, guidelines) to a file.
- **Import…** loads them. **Merge** (default) only sets what's in the file; **Replace** also
  resets the rest of those groups.

## Where ctgedit keeps its settings and files

- Settings: the registry, under `HKEY_CURRENT_USER\Software\ctgedit\editor`.
- Logs, recovery copies and backups: `%LOCALAPPDATA%\ctgedit` (Help > Open Log Folder).
- Nothing is written into pages or projects.

Environment variables for support: `CTG_LIB_PATH` (extra library folders), `CTG_SCADA_SHARE`
(the shared install), `CTG_PATH_MAP` (the path mappings), `CTG_SCADA_BIN` (the
Plant SCADA `Bin` folder), `CTG_CODEPAGE` (the code page), `CTG_SETTINGS_INI` (an INI file
instead of the registry) and `CTG_DATA_DIR` (the data folder).

## Coming from the Graphics Builder

Each option of the Graphics Builder's Options dialog is on the page that fits it. Searching for
its Graphics Builder name finds it.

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

They are stored separately from the Graphics Builder's, except fast display files, which both
share.

See [Set Graphics Builder Options](aveva:1172083) in the AVEVA help.

## Helper processes

Long jobs run in helper processes, so the editor stays usable: Update Pages, Update Users, the
update of pages after a library save, Find in closed pages and Check Project. More helpers
finish sooner, but each uses about 400 MB.

Settings > Jobs > **Helper processes at once** is the most that work at the same time, for all
jobs together:

- **Automatic** uses half the processors, at most 4, and fewer when memory is short. You can
  pick 1 to 16 instead.
- Each window always has one helper for its open tabs.
- **Pages each helper gets at least** (8 by default): a job over fewer pages starts fewer
  helpers.
