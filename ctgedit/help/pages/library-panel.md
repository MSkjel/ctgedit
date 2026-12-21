# Symbols and genies: the Library panel

The Library panel (View > Panels > Library) lists every symbol and genie the current page can
place: from its project, its includes, and Plant SCADA's Include and System projects.

## Find an element

- Switch between **Symbols** (`.ctl`) and **Genies** (`.ctm`) at the top.
- Type in the search box. Every word must match the name, library or project; `lib.element`
  matches both. Letters in order also match (`mtr` finds `motor`).
- The tree narrows the list to one library, Favourites or Recent.
- Rest the pointer on a card for a large preview. A diamond marks a flashing symbol.
- The dots menu has the grid or the list, the card size, the library tree and **Rescan
  Libraries** ([[F5]]).

## Place an element

- **Drag** a card onto the page.
- Or **double-click** it (or press [[Enter]]) and click the page. Drag a box to size a symbol.
- Genies with parameters ask for them first (see [Place a genie](genies.md#place-a-genie)).

**Paste Symbols Linked** in the dots menu decides whether symbols follow later library changes.
Genies are always linked.

## Favourites and recent elements

Click the star on a card to add it to **Favourites**. **Recent** holds what you placed last.

## The context menu

Right-click a card to edit, rename or delete the element, or see what uses it (**Used By…**).

> **Coming from the Graphics Builder:** the panel replaces the Paste Symbol and Paste Genie
> browsers (still on F6 / F11). Linked works the same.
<!-- limit:WP31 -->
To show an Industrial Graphics page, place a [Web Content object](special-objects.md#web-content)
with the published page's URL. See [Industrial Graphics in Plant SCADA](aveva:1094519).

See [Paste a Symbol](aveva:1172145) and [Paste a Genie](aveva:1172147) in the AVEVA help.
