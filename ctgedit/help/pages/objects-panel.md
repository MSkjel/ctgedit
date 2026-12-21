# The Objects panel

The Objects panel (View > Panels > Objects) lists the page's objects as a tree, in drawing order
(first drawn at the top).

## Reading a row

`pump_b  D100  Genie (1)                    AN 588`

- First, the object's name, or else what identifies it: a genie's element and tag, a text's
  caption, an expression.
- Then, dimmer: its kind, the first tag it reads, and `[touch, 2 keys]` for input commands.
- At the right: its AN.

The tool tip has the full details, including the values each level of nested genies gets.
Template objects are grey; large pictures are amber. Right-click the header > **Columns** to add
columns.

## Selecting

Selecting a row selects the object on the page and vice versa. [[Shift]] and [[Ctrl]] select
several. This is how you reach an object inside a group or genie (genie members are read-only).

[[F]] zooms to the selected object.

## Renaming

To name a top-level object (or one in a plain group):

double-click its row, select it and press [[F2]], or right-click > **Rename…**. [[Enter]] applies,
[[Esc]] cancels, and an empty name removes it. To rename many at once, use Edit > Rename Objects…
([[Ctrl+Alt+N]]). Settings > Appearance can make a double-click zoom to the object or open its
properties instead.

## The eye and the padlock

Point at a row, or select it, to see an eye and a padlock. A hidden or locked object always
shows its eye or padlock. Settings > Appearance > Objects panel can show them on every row.

- Click the **eye** to hide the object while you edit. Hidden objects are still saved and shown
  at runtime.
- [[Alt]]+click an eye to show only that object; again to show everything.
- Drag down over several eyes to set them all the same way.
- Click the **padlock** of a top-level row to lock or unlock it (saved in the page).

View > Show All Hidden Objects shows everything again.

## Search and filter

Type in the search box to list matching objects: names, genie bindings (`Tag=D100`), elements,
text, expressions and commands. [[Enter]] selects the matches.

Fields narrow the search:

| Word | Lists |
|------|-------|
| `name:Pump` | objects whose name has 'Pump' |
| `tag:Pump_` | objects bound to, or reading, a tag with 'Pump_' |
| `an:581` | the object of AN 581 |
| `kind:genie` | genies (also `kind:text`, `kind:symbol` ...) |
| `lib:valve` | objects of a library element with 'valve' |
| `is:hidden`, `is:locked` | hidden or locked objects (also `is:named`, `is:animated`) |

The `.*` button switches to regular expressions. **Filter**, beside the search box, filters by
**Kinds** and **States**.

## Keys in the panel

| Key | Does |
|-----|------|
| [[Enter]] | a top-level row: what a double-click on the page does; a member: its own properties |
| [[Shift+Enter]] | selects the parent |
| [[Space]] | hides or shows the selected objects |
| [[F2]] | renames |
| [[F]] | zooms to the selected object |
| [[Ctrl+A]] | selects the listed rows |
| [[Delete]] | deletes the selected objects |
| [[Up]], [[Down]] | move the selection |

## The right-click menu

The same commands as on the canvas. For genie members, order, Cut and Delete are off.

> **Coming from the Graphics Builder:** this panel replaces Goto Object's tree for everyday work
> (Goto Object is still on [[Ctrl+G]]). Hiding objects never changes the page.
