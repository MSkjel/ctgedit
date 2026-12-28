# Editing symbols, genies and templates

Symbols (`.ctl`), genies and super genies (`.ctm`) and page templates (`.ctt`) are **elements**
of library files. ctgedit edits an element in its own tab, like a page.

## Open an element for editing

- File > Open…, then the Templates, Symbols, Genies or Super Genies tab.
- Right-click a placed genie, symbol or template > **Edit Definition (library.element)**, or
  Tools > Page Template > Edit Page Template for the current page's template.
- Right-click a card in the Library panel > **Edit Element**.

The tab is named `library.element`, with a mark for its kind: ◇ symbol, ◆ genie or super genie,
▭ template. The **hot spot** (a circle with a cross) is the point that lands where you click when
placing the element.

## Save an element

File > Save writes the element back into its library. Then:

- open pages that place it are updated. Those with no changes of yours are saved; save the
  others to keep it;
- ctgedit offers to run [Update Pages](update-pages.md) for the other pages;
- a genie with attached super genies creates any super genie pages the project lacks.

File > Save As… saves it into another library or under another name (at most 31 characters).

> **Warning:** the Graphics Builder keeps loaded elements in memory and writes its own copy back
> the next time it saves them. Close it after changing a library in ctgedit (Tools >
> External Tools > Close Graphics Builder).

> **Warning:** libraries that ship with Plant SCADA (Include, the style projects, SA_Library …)
> are replaced on upgrade and shared by every project. ctgedit warns before saving into one.
> Save a copy into your own library instead.

## Hot spot

In a symbol's or genie's tab, drag the hot spot marker, or double-click it (Tools > Genies and
Symbols > Hot Spot Location…) to type a position or snap it to **Top left**, **Centre** or **Bottom
left**.

After Update Pages, copies already placed shift by the opposite of the move. Templates have no
hot spot.

## Copy to library

Select objects and choose Tools > Genies and Symbols > Copy to Library…, or right-click a group:

1. **Kind**: **Genie** or **Symbol**. It is Genie when the objects have a tag, a command, an input
   or a genie in them.
2. **Project**: this project or one it includes.
3. **Library**: pick one, type a new name, or **New Library…**.
4. Click an element to replace it, or **New** to type a new name. **Delete…** deletes the selected
   element after listing the pages that use it.
5. **Name**: at most 31 characters.

The objects become one element with its hot spot at their centre.

A new genie takes the place of the objects on the page, after you fill in its inputs. Cancel keeps
the objects as drawn. Edit > Undo ([[Ctrl+Z]]) brings them back too.

> **Coming from the Graphics Builder:** its Copy To only makes symbols. ctgedit can also make a
> genie or super genie.

## Cut link

Tools > Genies and Symbols > Cut Link turns a placed symbol into a plain group that no longer
follows its library. It keeps its position, size, AN, name, properties and commands.

It is refused for genies, symbol set states, symbols inside genies, symbols turned by a
non-quarter angle, and symbols whose library isn't installed. For the page template use
Tools > Page Template > Cut Link to Template… (see
[Page templates](templates.md#cut-the-link-to-the-template)).

<!-- limit:WP31 -->
> **Coming from the Graphics Builder:** its Cut Link keeps the placement as a transformation of
> the copied objects; ctgedit applies it to the objects. The page looks the same.

## Symbol linkage

A placed symbol's Appearance > General page shows what it's linked to, with a preview.
**Browse…** points it at another element, keeping position, scale and turn. **Edit Symbol** /
**Edit Template** opens the element. "Not found on this project's include path" means the link
is broken.

## Used by

Tools > Genies and Symbols > Used By… (or right-click a card or a Page Browser element > Used By…)
lists everything that uses the element, in its project and every project that includes it:

- **Uses it directly**: pages and elements that place it.
- **Uses it through other genies**, with **Through** naming the genies in between.

**Status** shows whether each has the element's current version:

- **Out of date**: it placed an older version.
- **Out of date once ... is updated**: it's current, but a genie in between holds an older copy.

**Open** opens the selected item. **Show only what needs an update** filters the list.

## Update users

**Update Out of Date…** in Used By, or Tools > Genies and Symbols > Update Users…, brings
everything that uses the element up to date: first the genies, templates and symbols that place it,
then the pages.

Pages open in a tab are updated there, and saved when you have no changes on them; save the
others yourself. A genie open with unsaved changes is skipped. Libraries that ship with Plant
SCADA aren't changed. Every file is backed up first. See
[The summary](update-pages.md#the-summary).

## Compose nested genies again

A genie placed inside an element is kept as a copy, which each save brings up to date.
Tools > Genies and Symbols > **Compose Nested Genies Again** rebuilds every copy as one undo step.
Use it when a nested genie looks out of date though Used By says it is current.

If a copy can't be composed, the message names it and the copy stays as it was.

## When you save a genie

Pages and genies that use the genie pick up the new version without Update Users:

- **Open pages** and **genies open in a tab** update right after the save. Your unsaved edits
  stay. The update is one undo step.
- **Library genies and closed pages** follow Settings > Libraries > Closed pages
  that use a saved symbol, genie or template: ask, update in the background, or leave them. Every
  file is backed up first. The result stays in the bell, with what was skipped under Details.
- **Pages left out of date** show in the status bar until they are updated. Click there to update
  them.
- **Pages that aren't registered** in their project are left alone, here and in Update Users.
- **Opening a page or genie** updates the genies that changed since it was saved. You can undo
  it.

Project > Update Pages with "Save the library genies and templates in the chain first" saves every
changed genie of the projects at once (see [The chain](update-pages.md#the-chain)).

Saving a symbol works the same way.

<!-- limit:WP31 -->
Saving a genie made with an older Graphics Builder can shift a caption or extent slightly.

## Rename or delete an element

Right-click it in the page browser or the Library panel > Rename element… or Delete element….
ctgedit lists the pages that place it first.

## Pack libraries

Deleting or replacing elements leaves unused space in a library. Project > Pack Libraries… rewrites
a project's libraries without it (tick "And the projects it includes" for those too) and offers
to delete unused composite genie compositions. Everything is backed up first. A message says how
it went. Close the Graphics Builder first: Pack Libraries won't run while it's open.

See [Symbols](aveva:1172200), [Copy an Object to the Library](aveva:1172198) and
[Pack Libraries](aveva:1172118) in the AVEVA help.
