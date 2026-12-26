# Super genies

A super genie is a popup page kept in a genie library: one design shared by many pieces of
equipment. It is an element named `<name>@SUPER` in a `.ctm` library, and its expressions use
**associations** (`?name?`, `?REAL 1?` …) instead of fixed tags. At runtime a genie opens it with
AssPopUp(), AssWin() or a similar function and passes the tags.

The runtime needs a page made from the super genie, named after it without `@SUPER` (for example
`!PumpDetail`). ctgedit makes that page for you.

## Create a super genie

1. File > New… > **Super Genie**, choose the project and library and type the name. Start it
   with `!` (for example `!PumpDetail`) so its page is a system page.
2. Draw the popup. Use `?name?` in expressions for the values passed in at runtime.
3. File > Page Properties… > **Associations** lists the associations with their defaults (see
   [Associations](page-properties.md#associations)).
4. Save. Open pages made from it are made again at once; save them to keep it. ctgedit offers to
   run Update Pages for the others.

## Attach super genies

A genie "attaches" the super genies it opens, so that placing the genie creates their pages.

1. Open the genie for editing (right-click a placed genie > Edit Definition, or File > Open >
   Genies).
2. Choose Tools > Genies and Symbols > Attach Super Genies…
3. **Add…** picks a super genie; **Remove**, **Move Up** and **Move Down** change the list.
4. Click OK, then save the genie.

A super genie cannot attach other super genies.

## Pages created from a super genie

When you place or save a genie that has attached super genies, ctgedit creates every super genie
page the project and its includes do not have yet. The status bar names them; compile the
project to use them.

Update Pages makes such a page again from its super genie, so do not edit it. When you open
one, ctgedit asks:

- **Edit Super Genie** opens the super genie itself;
- **Open Read-Only** shows the page without letting you change it;
- **Open Page** (only when Plant SCADA's `[CtDraw.RSC] AllowEditSuperGeniePage` is 1) opens it
  for editing.

## Place a super genie

Objects > Super Genie… ([[Ctrl+F11]]) lists the super genies of the project's libraries and
places the chosen one where you click.

> **Coming from the Graphics Builder:** super genies, Attach Super Genies and the pages created
> at placement work the same way. ctgedit offers Edit Super Genie / Open Read-Only where the
> Graphics Builder only refuses to open the page.

See [Super Genies](aveva:1172236), [Create a New Super Genie](aveva:1172237),
[Attach a Super Genie to a Genie](aveva:1172239) and [Dynamic Associations](aveva:1172244) in the
AVEVA help.
