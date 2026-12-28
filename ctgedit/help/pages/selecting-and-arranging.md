# Selecting, moving and arranging

## Select objects

With the Select tool ([[V]]):

- Click an object to select it. Groups, genies and symbols select as one unit.
- [[Shift]]+click or [[Ctrl]]+click adds or removes an object.
- Drag on empty space for a selection box. The arrow of **Select** in the tool row (or Edit >
  Select > Selection Box) sets what it takes: Enclose (fully inside), Touch (anything it crosses) or
  Auto (right-to-left touches, left-to-right encloses).
- [[Shift]]+drag adds to the selection, [[Ctrl]]+drag toggles.
- Drag starting on a large background panel also makes a box. To move the panel, click it
  first; Edit > Lock > **Lock as Background** keeps it out of the way.
- [[Shift]]+drag starting on any unselected object makes a box that adds to the selection.
- Click one of several selected objects to select only it. Dragging it moves them all.
- [[Alt]]+click cycles through overlapping objects under the pointer. Right-click where objects
  overlap for a **Select** list.
- Edit > Select All ([[Ctrl+A]]) selects everything editable; [[Esc]] deselects.
- **Select only**, under the same arrow, limits clicks to one kind of object. The status bar then
  says so; click that to select everything again.

To work inside a group, double-click it: the object under the pointer is selected, and clicks pick
the group's objects until you click outside it. Duplicate, [[Ctrl]]+drag and Group work on them
inside the group, and Undo and Delete keep you in it. [[Esc]] goes up one level: it selects the
group, then leaves the group that one is in.

Inside a genie, use the [Objects panel](objects-panel.md), or [[Ctrl]]+double-click to open the
inner object's own properties.

### Select Same, Invert Selection, Select Previous

Edit > Select also has:

- **Invert Selection** ([[Ctrl+Shift+I]]).
- **Select Same**: objects like the last selected one, by element ([[Ctrl+Alt+A]]), kind,
  colour, size, font or animation.
- **Select Objects Using Tag…**: objects whose expressions, commands or genie parameters name a
  tag (`LOOP_1` doesn't match `LOOP_10`).
- **Select Previous** ([[Ctrl+Alt+Shift+A]]): the selection before the last change.

These skip locked, template and hidden objects.

### Select with the keyboard

- [[Tab]] and [[Shift+Tab]] step through objects in reading order. [[Ctrl+F6]] goes to the panels.
- [[Ctrl+Alt]] + an arrow selects the nearest object in that direction.
- [[Enter]] opens the properties (a genie's parameters). [[Shift+Enter]] selects the parent group
  or genie,
  [[Ctrl+Enter]] the first object inside it.
- [[Shift+F10]] or the Menu key opens the context menu.

### The selection toolbar

A small toolbar next to the selection has common commands. Settings > Appearance changes them;
**View > Canvas > Show Selection Toolbar** turns it off.

## Move

- Drag the selection. It snaps to the grid ([[F8]]), guidelines and, with Smart Guides, other
  objects. [[Esc]] before letting go cancels.
- [[Alt]]+drag moves without snapping.
- [[Shift]] while dragging keeps the move horizontal or vertical.
- [[Ctrl]] when you let go drops a copy instead.
- Settings > Canvas > **Keys held while dragging** can switch to the design tools' keys:

| While you drag | Default (Graphics Builder keys) | Design tools keys |
|---|---|---|
| Keep horizontal or vertical | [[Shift]] | [[Shift]] |
| Drop a copy | [[Ctrl]] | [[Alt]] |
| Move without snapping | [[Alt]] | [[Alt+Shift]] |

- Arrow keys move one step; [[Home]], [[Page Up]], [[End]] and [[Page Down]] move diagonally.
  [[Ctrl]] + arrow moves 10 steps. Settings > Keyboard sets the step.
- Arrow key moves that follow each other are one undo step, until a pause of a second.
- With nothing selected, arrow keys scroll the page.

## Resize

- Drag a handle. Groups and genies resize as a whole. [[Esc]] cancels.
- [[Ctrl]] keeps proportions; [[Shift]] resizes about the centre. With design-tool keys,
  [[Shift]] keeps proportions and [[Alt]] works from the centre.
- With several objects selected, the handles scale the whole selection.
- [[Shift]] + arrow resizes from the top-left corner; [[Ctrl+Shift]] + arrow keeps proportions.
- Text resized evenly changes point size; resized unevenly it stretches.

## Reshape lines, polygons and pipes

Select a single line, polygon, polyline or pipe to see its nodes.

- Click a node to select it; [[Ctrl]]+click to add or remove.
- Drag nodes, or move them with the arrow keys.
- [[Insert]] or [[+]] adds a node on the outline at the pointer.
- [[Delete]] deletes selected nodes. Polygons and pipes keep at least two.

Nodes can be animated on the Vertices tab ([Object properties](properties.md#vertices)).

## Delete

Edit > Delete ([[Delete]]). Settings > Keyboard can add the Graphics Builder's minus keys
([[-]], [[Num -]]).

## Cut, copy, paste and duplicate

Cut, Copy and Paste ([[Ctrl+X]] / [[Ctrl+C]] / [[Ctrl+V]]) work across tabs and windows. Edit >
Duplicate ([[Ctrl+D]]) copies next to the original.

- Duplicate repeats the last offset: duplicate, move the copy, then each [[Ctrl+D]] continues at
  the same spacing.
- Copies get new ANs; clashing names get `_1`, `_2` and so on.
- Paste lands next to the original.
- Pasting a picture from another program makes a [bitmap](bitmaps.md). Pasting text makes one
  text object for each line.
- In another program, copied objects paste as a picture.

## Paste special

When the clipboard holds more than one kind, such as a table's text and its picture, Edit >
Paste Special… asks which to paste.

## Copy an appearance or an animation, and styles

Edit > Styles > Copy Appearance ([[Ctrl+Alt+C]]) copies an object's look; Paste Appearance
([[Ctrl+Alt+V]]) applies it to the selection.

Edit > Styles > Copy Animation ([[Ctrl+Alt+Shift+C]]) copies what moves, fills, shows, disables or
commands an object. Paste Animation ([[Ctrl+Alt+Shift+V]]) gives it to the selection. It replaces
their animations of the same kinds, keeps the others, and leaves out what an object can't have.

Edit > Styles keeps named looks: see [Named styles](colours.md#named-styles).

## Lock objects

Locked objects can't be selected by clicking, moved or changed. Template objects are locked too.
Objects you lock stay selected, with a padlock instead of handles; a padlock also shows on a locked
object under the pointer.

- Edit > Lock > Lock Object ([[Ctrl+L]]) locks the selection. When it is locked the command is
  Unlock Object. With nothing selected the key unlocks the object under the pointer.
- Edit > Lock > Unlock All Objects ([[Ctrl+Alt+L]]), or right-click a locked object.
- Edit > Lock > Break Lock Mode ignores locks while it's on. The status bar shows it; click
  there to turn it off.
- The padlock in the Objects panel toggles one object (see
  [The eye and the padlock](objects-panel.md#the-eye-and-the-padlock)).

## Rename objects

An object's name is how Cicode finds it. Edit > Rename… renames one in the Objects panel (see
[Renaming](objects-panel.md#renaming)). Edit > Rename Objects… ([[Ctrl+Alt+N]]) renames several:

- **Pattern**: `Valve_{n:02}` gives Valve_01, Valve_02 and so on. Fields: `{n}`, `{name}`,
  `{element}`, `{kind}`, `{an}`.
- **Find and Replace**, optionally with a regular expression.

Invalid or clashing names show in red.

Edit > Hide > Hide or Show Selection ([[Ctrl+Shift+H]]) hides objects in the editor only. Edit >
Hide > Show All Hidden Objects or [[Ctrl+Z]] brings them back.

## Group and ungroup

Arrange > Group Objects ([[Ctrl+Shift+G]]) and Ungroup Objects ([[Ctrl+Shift+U]]). Groups can
have their own animation and input.

Ungroup also breaks a placed genie or a symbol of several objects into plain objects, with the look
and the values they have on the page. They no longer follow the library; a genie inside it still
does. It is refused when the library isn't installed, or when the genie is turned by an angle that
isn't a multiple of 90 degrees. To keep a symbol together as a group, use
[Cut Link](library-elements.md#cut-link).

## Change the order

Later objects cover earlier ones. Arrange > Bring to Front (`Ctrl+Shift+]` or [[Alt+Home]]), Bring
Forward (`Ctrl+]` or [[Alt+PgUp]]), Send Backward (`Ctrl+[` or [[Alt+PgDown]]) and Send to Back
(`Ctrl+Shift+[` or [[Alt+End]]). Objects never go behind the page template.

## Align objects

- Arrange > Align Left ([[Alt+Shift+Left]]), Align Horizontal Centres ([[Alt+Shift+C]]), Align
  Right ([[Alt+Shift+Right]]), Align Top ([[Alt+Shift+Up]]), Align Vertical Centres
  ([[Alt+Shift+M]]) and Align Bottom ([[Alt+Shift+Down]]). 
- Arrange > Align… ([[Ctrl+Shift+A]]) does both directions at once, with **Even (centres)**
  spacing for three or more objects. The page previews the result; **Apply** moves the objects.
- **Align to** chooses the selection, the object selected last, or the page: in Arrange > Align To,
  **Align To** in the tool row and the Align window. It is the selection again the next time ctgedit
  starts.
- **Use genie hot spots** lines up genies by their placement points, whatever their labels'
  widths.
- Arrange > Distribute Horizontally ([[Alt+Shift+H]]) / Vertically ([[Alt+Shift+V]]) spaces
  centres equally.
- Arrange > Space Equally… makes the gaps between edges equal, or sets a fixed gap.
- Arrange > Arrange in Grid… lays the selection out in rows and columns.
- Arrange > Make Same Size uses the last selected object's size.

## Rotate and flip

Arrange > Rotate 90° Clockwise ([[Ctrl+Shift+R]]), Rotate 90° Anticlockwise ([[Ctrl+Shift+L]]),
Flip Horizontal ([[Ctrl+Shift+M]]) and Flip Vertical ([[Ctrl+Shift+V]]) turn or mirror about the
centre. The round grip above the selection turns it in quarter turns.

## Exact position and size

Arrange > Adjust Position and Size… ([[Ctrl+Shift+P]]) sets the top-left position and the size, by
percentage or in pixels. The window follows the selection.

## Go to an object

Edit > Go to Object… ([[Ctrl+G]]) shows the page's objects as a tree. Type an AN or the start of a
name in **Object AN** (use `Group.Name` for names inside groups). **Go To** selects and zooms to
the object; **Properties…** opens it. **Columns** adds more detail, such as position, element and
genie parameters, and makes it searchable.

## Find and replace

Edit > Find… ([[Ctrl+F]]) and Replace… ([[Ctrl+H]]) open one window that stays open.

1. **Find what** (not case-sensitive) and **Replace with**.
2. **Look in**: this page, all open pages, or all pages of a project and its includes.
   **Replace All** on closed pages asks first, backs each page up, and saves it; **Open Backup
   Folder** shows the backups.
3. **Options**:
   - **Search in**: text, expressions and commands, genie parameters, names and metadata, page
     properties.
   - **Include**: objects inside genies, symbols and the page template.
   - **Match**: anywhere, whole names and words, or whole fields.
   - **Filters**: **Add Filter** adds a row that keeps or leaves out pages, fields, genies and
     symbols, or objects by name (`CMD`, `^Tag$`, `pumps.pump_`, `AN12`). With its .* on, the
     text is a regular expression. For example, Find what `.+` (with .* on), Fields matching
     `^Tag$` and Genies and symbols matching `fx_pump` lists the Tag of every fx_pump genie.
   - **Add Genie Condition** checks another input on the same placed Genie. For example, to
     change `P101` to `P201` in **Tag** only where **Area** contains `Water`: Find what `P101`,
     Replace with `P201`, a **Fields** filter matching `^Tag$` with .* on, and the condition
     **Area** **contains** `Water`. Leave **Find what** blank to just list the matching Genies.
4. **Find All** lists the matches. When replacing, the **Becomes** column shows each field
   after the change: what goes is red, what comes is green. **Find Next** ([[F3]]),
   **Replace**, **Replace All**, **Go To** and **Properties…** work from there.

A tag is found by its tag name and by its equipment reference, whichever you type. Replace it
with another tag and each place gets the new tag's name of the same kind.

A search of a whole project also lists the alarms, trends, menus and other tables of the
project, and its Cicode files, that hold the text. Replace All leaves those: change them in
Plant SCADA Studio.

Rows that can't be replaced are grey, with the reason in the tool tip.

After a Replace All the list shows each field it changed, with its **Old text** and **New
text**, until the next search. A page marked • is not saved yet.

**Undo Replace All** takes it all back, closed pages from their backup. A
page you changed again since is left as it is. **Stop** during a Replace All keeps the pages
saved so far; Undo Replace All puts them back.

### Templates in Find and Replace

**Find what**, **Replace with** and the value of a genie condition can use the other inputs of
the same placed Genie. Write the input's name in double braces, or pick it from the **{}**
button in the box.

| Write | To get |
|---|---|
| `{{ Equip }}_CMD` | the genie's Equip, then `_CMD` |
| `{{ inputs["Line 1"] }}` | an input with a space or a dot in its name |
| `{{ match }}` | the text that was found |
| `{{ this.page }}`, `{{ this.genie }}` | the page's name, the genie's name |
| `{{ Equip\|lower }}`, `{{ Tag\|replace("_", ".") }}` | the input changed: lower case, one text for another |
| `{{ "%03d" % (Nr\|int + 100) }}` | a sum, written with three digits |
| `{{ Area\|default("A1") }}` | `A1` where the genie has no Area |
| `{% if Area == "A1" %}X{% else %}Y{% endif %}` | one text or another |
| `{{ groups[1] }}` | the first group, with .* on (`\1` works too) |

For example, to list the Genies whose **Tag** does not follow their **Equip**: leave **Find
what** blank and add the condition **Tag** **does not contain** `{{ Equip }}`.

A field whose Genie does not have the input is left as it is, and **Becomes** says why. The templates are [Jinja](https://jinja.palletsprojects.com)
templates.

## Retarget a page

Tools > Retarget Page… changes the tags, genie inputs, labels and object names of a page in one
table, to reuse a page for other equipment.

1. To change only some objects, select them first.
2. Type what to **Find** and **Replace with**, then **Fill** ([[Enter]]). P101 to P102 also turns `P-101` into
   `P-102`. Or type in the **New** column.
3. Look at the new texts. A tag the project doesn't have is marked **Unknown tag**.
4. **Retarget** changes them all as one undo step, and the table shows what changed. With
   unknown tags it asks first.

## Rename pages

Project > Rename Pages… renames a project's pages, one or many at once.

1. Pick the **Project**, then tick the pages. **Show** filters the list.
2. Name them with a **Pattern** (`{name}`, `{title}`, `{n}`, `{n:02}`) or **Find and Replace**.
   **New name** shows the result; a name that can't be used is red, with the reason in its tool
   tip.
3. **Rename** renames each page's files and database rows. **Update the pages that link to them**
   also changes other pages' Previous, Next and Parent page. **Update the project's tables that
   name them** changes equipment pages and content, menu items, alarm help pages and the startup,
   home and splash pages. An equipment or menu name without `_HD1080` or `_UHD4K` changes when
   every resolution of that page is renamed.

Close the pages in the Graphics Builder first. Pages open here stay open and save under their new
name. **Undo Rename** gives the old names back, also from the rename's message in the bell after
the window is closed. The project tables a rename changes are backed up first.

**Check References** runs [Check Project](troubleshooting.md#check-project) to find Cicode that
still opens a page by its old name, such as `PageDisplay("Overview")`; **Replace References**
there changes them, after a backup. Its result stays in the bell with the pages it saved, also
when you close the window during the run. A name given to a genie is changed in the genie's
inputs. One in a genie's definition is listed, not changed: edit the genie. Compile the project to
use the new names.

> **Coming from the Graphics Builder:** Find and Replace is ctgedit's own, not Studio's. Align
> moves nothing until Apply. Go to Object stays open after Go To.
>
> A copied genie that refers to its own AN is bound to the copy's AN in ctgedit; the Graphics
> Builder's copy keeps driving the original. <!-- limit:WP22 -->

See the AVEVA help: [Manipulate Graphics Objects](aveva:1172184),
[Align Objects](aveva:1172194) and [Adjust Position and Size](aveva:1172199).
