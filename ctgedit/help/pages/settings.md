# Settings

Tools > Settings… ([[Ctrl+,]], or [open it from here](action:options)) shows every page in one
scrolling list. Click a page on the left to jump to it.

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

- **Window**: theme, accent colour, density and text size. Windows' own text size and high
  contrast are followed too.
- **Messages**: how long messages stay. See
  [Messages and tasks](the-window.md#messages-and-tasks).
- **Toolbars**: the commands of the toolbar beside the selection, and the icons at the top of the
  right-click menu.

## General

- **Starting ctgedit**: what opens when it starts, and looking for a new version (see
  [Updates](getting-started.md#updates)).
- **Compile and run**: ask whether to compile before Run.
- **Background jobs**: how many helper processes work at once. See
  [Helper processes](#helper-processes).

## Canvas

- **Page and grid**: grid and snap (see [Grid and snap](drawing.md#grid-and-snap)), what shows
  outside the page (see [Around the page](the-window.md#around-the-page)), and the zoom pages
  open at (see [Opening where you left off](opening-and-saving.md#opening-where-you-left-off)).
- **Guidelines**: show them, snap to them, and smart guides.
- **Mouse**: whether the wheel zooms (default) or scrolls, also in the Simulate window, touchpad
  panning, double-click on the empty page, the keys held while dragging (Graphics Builder or
  design tools, see [Move](selecting-and-arranging.md#move)) and the padlock pointer.
- **Navigation bar**: where it sits, or never.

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
- **Arrow keys**: how far an arrow key moves the selection. [[Ctrl]] and an arrow key moves it
  10 times as far.

## Editing

- **Tools**: keep the current tool after drawing, and show the old V3 / V4 tools. The tool keys
  are on the [Keyboard](#keyboard) page.
- **New objects**: whether they open their properties. Their colours and style are set with the
  tools: see [The look of new objects](drawing.md#the-look-of-new-objects).
- **Objects**: double-click a text to edit it in place (see
  [Text, numbers and fonts](text-and-numbers.md)), what a double-click does in the
  [Objects panel](objects-panel.md), allow changing an object's AN, and allow editing the
  template's objects on a page.

## Pages

- **Keeping pages up to date**: whether an open page takes the new versions of its template,
  symbols and genies (see [Page templates](templates.md#when-a-template-changes)), and what to
  do when another program changes an open page (see
  [Notices over the page](opening-and-saving.md#notices-over-the-page)).
- **Recovery and history**: recovery copies, earlier versions to keep (see
  [Earlier versions of a page](opening-and-saving.md#earlier-versions-of-a-page)), and batch
  backups to keep (see [Restore a backup](troubleshooting.md#restore-a-backup)).
- **Text**: the code page of page text.

## Libraries

- **After saving**: write fast display files (.ctF), what to do with the genies and closed pages
  that use a saved element (see
  [When you save a genie](library-elements.md#when-you-save-a-genie) and
  [When a template changes](templates.md#when-a-template-changes)), and close the Graphics
  Builder after saving a library (see
  [Close the Graphics Builder](graphics-builder.md#close-the-graphics-builder)).
- **Folders and files**: extra library folders, a shared styles file (see
  [Named styles](colours.md#named-styles)), a shared install and path mappings.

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

## Simulate

See [Simulate settings](simulate.md#simulate-settings). Page code may only use DLLs and SQL
databases if you allow it here (see [DLLs and databases](simulate.md#dlls-and-databases)).

## Reset, export and import

They are in the **Manage Settings** menu at the bottom left.

- **Reset All Settings…** asks first, then resets every setting except fast display files.
  **Undo Reset** puts the values back.
- **Export…** saves the groups you tick (options, keys, toolbars, layout, styles, colours, recent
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

Where each option of the Graphics Builder's Options dialog is now. Searching Settings for the
Graphics Builder's name finds the ones that are there.

| Graphics Builder | ctgedit |
|---|---|
| Display properties on new | Editing > New objects open their properties |
| Display properties on copy | Not needed: the Properties panel shows what you pasted |
| Save template warning | Libraries > Closed pages that use a saved symbol, genie or template |
| Modify AN field | Editing > Allow changing an object's AN |
| Disable genie forms | Not needed: a genie always asks in its form |
| Display group button | Not needed: the Objects panel lists a genie's members |
| Compile enquiry message | General > Ask whether to compile before Run |
| Fast runtime display | Libraries > Write fast display files (.ctF) |
| List system pages | Not needed: type a system page's name in Page Properties |
| Show version 3.xx/4.xx tools | Editing > Show the old V3 and V4 tools |
| XP style buttons by default | The Button tool's options in the Properties panel |
| Transparent paste | Tools > Colours > Transparent Paste Colour… |

They are stored separately from the Graphics Builder's, except fast display files, which both
share.

See [Set Graphics Builder Options](aveva:1172083) in the AVEVA help.

## Helper processes

Long jobs run in helper processes, so the editor stays usable: Update Pages, Update Users, the
update of pages after a library save, Find in closed pages and Check Project. More helpers
finish sooner, but each uses 400 MB, or 600 MB for Check Project.

Settings > General > **Helper processes at once** is the most that work at the same time, for all
jobs together:

- **Automatic** uses half the processors, at most 4. You can pick 1 to 16 instead.
- Fewer start when free memory does not hold them.
- Each window always has one helper for its open tabs.
- A job over few pages starts fewer helpers: each gets at least 8 pages.
