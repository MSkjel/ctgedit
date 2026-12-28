# Genies

A genie is a group of objects in a genie library (`.ctm`) with **parameters**, such as a tag or
equipment name, that you fill in each time you place it. You change a placed genie through its
parameters, and the genie itself through its definition.

## Place a genie

Drag a genie from the [Library panel](library-panel.md), double-click it there and click the page,
or use Objects > Genie… ([[F11]]). ctgedit asks for its parameters, in the genie's **form** if
its library has one (see [Genie forms](#genie-forms)). The second time, the form starts from the
values you used last, with the number of its tag and labels one higher: P201_RUN and P-201 become
P202_RUN and P-202. A dotted name counts on its last number: Line1.PMP01 becomes Line1.PMP02. The
changed fields are framed and named above the form. Defaults, expressions
and values picked from a list stay as they were. Hold [[Shift]] as you click or drop to place it
with those values and no form.

To place several in a row, set **Copies** in the form. **Step** is how much the numbers go up from
one copy to the next, and **Across** and **Down** are the distances between them. The page shows
their outlines before you place them, and one Undo takes them all away. Equipment the project does
not have is named in the message.

An outline of the genie's true size follows the pointer and shows where it lands. Super genie pages
it opens that the project lacks are created too (see [Super genies](super-genies.md)).

A genie can't be placed inside itself, directly or through other genies. ctgedit refuses and
names the chain.

## Genie parameters

Double-click a placed genie (or Edit > Genie Parameters…) to change its parameters. OK rebuilds
the genie with the new values, as one undo step. Every object keeps its AN.

With several copies of one genie selected, Genie Parameters… opens the **Inputs Table**: one row
per genie and one column per input. Select cells in a column, then **Fill Down** ([[Ctrl+D]])
copies the top one and **Number Series** counts on from it by **Step**. Cells copy to and paste
from a spreadsheet. A value that names a tag the project doesn't have is marked. OK changes all
the genies as one undo step.

A genie inside another genie is set through the outer genie, so double-click opens the outermost
one. To set an inner genie, [[Ctrl]]+double-click it, or double-click its row in the Objects
panel.

Each field suits what the genie does with its value:

- **Expression or command**: suggests tags as you type, and the Wizard inserts tags and Cicode
  functions. A name that is not a tag gets a warning.
- **Part of tag names** (the genie uses `%Tag%_PV`, `%Tag%_SP`): suggests the values that make
  the project's tags.
- **Text** (captions, tool tips): a plain box.

The genie's Cicode is compiled with your values when you pause typing. Problems show at the start
of the field: a tag the project does not define, or a page the genie opens that does not exist.

Under the form, the dialog shows where the genie uses the parameter you are editing.
Situational Awareness genies get pickers (see
[Situational Awareness pages](situational-awareness.md)).

Drag a tag from the [Tags panel](tags-panel.md) onto a genie with one tag or equipment parameter
to bind it.

## Replace a genie

Tools > Genies and Symbols > Replace Genie… swaps placed genies for another genie, as one undo step.

- **Replace**: tick the genies to replace. **Placed here only** and **Search genies** narrow the
  list.
- **Which**: the selected ones, all on this page, or all pages of a project (below).
- **With**: the new genie.
- **Parameters of the new genie**: a parameter with the same name as an old one is filled with
  `%Name%`, keeping each genie's value. Use `%Tag%` or `%Tag%_PV` to map from other names, or a
  fixed text. A blank takes the default.
- **Line up by**: the **Hot spot** (see [Hot spot](library-elements.md#hot-spot)) or the
  **Top-left corner**. Size, turn, mirror, name, AN and group membership are kept.

This also fixes genies whose library is missing. Composite genies aren't replaced.

### All pages of the project

Choose **All pages of the project:** and the project, as in
[Find and Replace](selecting-and-arranging.md#find-and-replace). Tick **And the projects it
includes** for those too. ctgedit asks first, then changes and saves the library genies,
templates and pages that place it.

Open pages and genies are changed in their tabs but not saved. Pages open in the Graphics Builder,
shipped libraries and unregistered pages are left alone and named under **Show Results** in the
message at the end. Everything is backed up first.

## Genie forms

A genie library can have a form file (`<library>.frm`) that lays out the genie's dialog: title,
prompts, field widths and drop-down lists.

- Parameters the form doesn't show are listed under **Other parameters (not on this form)**.
- A form with errors is reported and the default rows are shown instead.
- Genies that ship with Plant SCADA have a **Genie Reference** button.

## Design a genie form

Tools > Genies and Symbols > **Genie Form…** (with a genie open, or one placed genie selected), or
**Edit Genie Form…** in the Library panel, opens the form designer.

- A column is a character, a row is a line. Drag items to move them and field edges to resize.
- **Add Prompt**, **Add Field** and **Add Rule** add items. Double-click a parameter (or **Add to
  the Form**) to add its prompt and field together.
- A field has a **Parameter**, **Length**, **Width**, and optional **List form**, **List field**
  and **List filter** for drop-downs.
- **Title** is the dialog caption.
- **Preview** shows the resulting dialog.
- Problems the Graphics Builder would refuse are shown under the grid and block Save.

## Editing a genie's definition

Right-click a placed genie > **Edit Definition (library.element)** opens the genie itself. Save
it and the open pages that use it update at once; Project > Update Pages updates the rest. See
[Editing symbols, genies and templates](library-elements.md).

To make a new genie, choose File > New… > Genie, draw it, and use `%name%` (or `%name=default%`)
in texts and expressions for each parameter. See [Define Genie Substitutions](aveva:1172206) and
[Use the IFDEF Macro](aveva:1172210) in the AVEVA help.

## Copying placed genies

Copy, paste and duplicate make an independent placed genie with its own AN. Clashing names get
`_1`, `_2` and so on.

> **Coming from the Graphics Builder:** the dialog lists the same parameters, values and forms.
> A form's "readonly" access has no effect in either editor.

See [Genies](aveva:1172204), [Genie Forms](aveva:1172211) and
[Genie Parameters Dialog Box](aveva:1172216) in the AVEVA help.
