# Welcome to ctgedit

ctgedit edits AVEVA Plant SCADA (Citect) graphics pages (`.ctg`) and the symbols, genies, super
genies and templates in project libraries (`.ctl`, `.ctm`, `.ctt`), without the Graphics Builder.

A save writes the page, its fast-display file (`.ctF`) and its rows in the project database, so
the compiler and runtime see the change. Project > Compile Project ([[Alt+F10]]) and Project > Run in
Plant SCADA ([[F5]]) compile and run from ctgedit. See [Compile and run](compile-and-run.md).

## Which projects ctgedit edits

ctgedit works on the active install: the one Studio, the Graphics Builder and the runtime use.
Pages from another install show their project in amber.

The start page names the install and how many projects it has. When no install is found,
File > Open's **Browse…** opens a page from any project folder, and Settings > Libraries >
"Shared install" reads another computer's install.

## Finding your way

| To | Read |
|---|---|
| Open a page, make a first change, save it | [Getting started](getting-started.md) |
| Learn the tool row, panels and canvas | [The editor window](the-window.md) |
| Create pages and library elements | [Opening, creating and saving pages](opening-and-saving.md) |
| Set a page's title, template, events and keys | [Page properties](page-properties.md) |
| Draw and change objects | [Drawing objects](drawing.md), [Selecting, moving and arranging](selecting-and-arranging.md) |
| Animate objects and add commands | [Object properties and animation](properties.md) |
| Place and edit symbols and genies | [The Library panel](library-panel.md), [Genies](genies.md) |
| Bring pages up to date after a library change | [Update Pages](update-pages.md) |
| Compile and see the page in the runtime | [Compile and run](compile-and-run.md) |
| See what's different from the Graphics Builder | [Coming from the Graphics Builder](differences.md) |
| Fix a problem | [Troubleshooting](troubleshooting.md) |

Press [[F1]] anywhere for help on what you're working with. Help > Keyboard Shortcuts lists every
key ([Keyboard shortcuts](keyboard-shortcuts.md)).

> **Coming from the Graphics Builder:** tools, properties, genies, templates, libraries and most
> keys work the same. Pages open as tabs, property windows stay open, and saving never needs the
> Graphics Builder. See [Coming from the Graphics Builder](differences.md).

## Using the manual

- **Search** finds sections and menu commands. Click a section to open it, or a command to run it.
- Menu paths (View > Smart Guides) are links: click to show the command in its menu, [[Shift]] +
  click to run it. Settings links open Settings on that option.
- [[Ctrl+=]] and [[Ctrl+-]] change the text size, [[Ctrl+0]] resets it.

## About this manual

For Plant SCADA itself (Cicode, tags, equipment, the runtime), see AVEVA's help, such as
[Graphics Builder in the AVEVA help](aveva:1172081). Help > Cicode Function Reference (AVEVA)
opens the Cicode function list.
