# Drawing objects

## Drawing tools

Pick a tool from the tool row, the Objects menu, the floating toolbox ([[F3]]), or press
its key over the canvas:

| Tool | Key | Draws |
|---|---|---|
| Select | [[V]] | (selects and moves objects) |
| Line | [[L]] | a straight line |
| Free Hand Line | [[F]] | a line that follows the pointer |
| Rectangle | [[R]] | a filled rectangle |
| Rectangle (outline) | [[Shift+R]] | a rectangle without fill |
| Ellipse | [[E]] | a filled ellipse |
| Ellipse (outline) | [[Shift+E]] | an ellipse without fill |
| Polygon | [[P]] | a polygon, one click per corner |
| Pipe | [[I]] | a shaded pipe, one click per bend |
| Text | [[T]] | text |
| Number | [[N]] | a number display of a tag or expression |
| Button | [[B]] | a button |
| Symbol | [[A]] | a library symbol or genie |
| Symbol Set | | a symbol that changes with a tag value |
| Measure | [[M]] | nothing; shows a distance (see [Measure](#measure)) |

The tool stays chosen, so you can draw several in a row; [[Esc]] goes back to selecting.
Settings > Editing can return to Select after each object, and can open the properties of each
new object. Trends, Cicode objects, Web Content and ActiveX controls are under **Insert**
in the tool row (see [Trends, Cicode objects, web content and ActiveX](special-objects.md)).

Modifier keys while drawing:

- [[Ctrl]] keeps lines and segments horizontal or vertical, and makes rectangles square and
  ellipses circular.
- [[Shift]] draws rectangles and ellipses from the centre.
- With the design-tool keys (Settings > Canvas), [[Shift]] constrains and [[Alt]] draws from the
  centre.
- [[Alt]] turns snapping off while you drag.

## The look of new objects

**Colours.** With nothing selected, the three colour squares in the tool row set the fill, line
and text colours of new objects. [[Shift+X]] swaps fill and line. Until you pick colours, new
objects contrast with the page. With objects selected, the squares show and set their colours; a
square is dim when nothing selected has that colour. Objects > Colours of New Objects always sets
those of new objects.

**Style per tool.** With a drawing tool armed and nothing selected, the Properties panel shows
**New Rectangle**, **New Text** and so on: set each tool's look there. **Style for new objects**
chooses **This tool's own** or **Last used**.

Edit > Styles > Use Selection as Default makes the selected object's look the default for its
kind (see [Named styles](colours.md#named-styles)).

## Lines

Drag from the start to the end. To move an end later, see
[Reshape](selecting-and-arranging.md#reshape-lines-polygons-and-pipes).

## Free hand lines

Drag; the line follows the pointer.

## Rectangles

Drag from corner to corner. Rounded corners, 3D edges, borders and gradients are in its
properties ([Appearance](properties.md#appearance)).

## Ellipses

Drag the bounding box. An ellipse can also be a pie slice or an arc (Appearance > General > Type).

## Polygons

Click each corner. Finish with a double-click, [[Enter]], [[Esc]] or a right-click; Undo removes it.
[[Backspace]] removes the last corner. A polygon is closed and filled; Appearance > General > Open
(polyline) makes it open.

## Pipes

Click the start, then each bend, and finish like a polygon. For a T piece, start a second pipe
on the first.

## Text

Click (or drag a box) and type. [[Enter]] starts a new line; [[Ctrl+Enter]], [[Tab]] or clicking
elsewhere finishes; [[Esc]] cancels. See [Text, numbers and fonts](text-and-numbers.md).

## Numbers

Click and enter the **Expression** (a tag or Cicode expression) and optional **Format** (`###.#`,
`#.## EU`). See [Text, numbers and fonts](text-and-numbers.md#numbers).

## Buttons

Click for a default-size button, or drag its box. Set the caption, look and command in its
properties (Appearance > General and Input > Touch).

## Symbols and genies

Choose Objects > Symbol ([[F6]]), Genie… ([[F11]]) or Super Genie… ([[Ctrl+F11]]), pick one, then
click where it goes. Drag a box to size a symbol; genies are placed at their own size. Its outline
follows the pointer.

You can also drag from the [Library panel](library-panel.md). See [Genies](genies.md).

## Symbol sets

The Symbol Set tool places a set and opens its properties to choose a symbol per state. See
[Symbol sets](symbol-sets.md).

## Measure

Tools > Measure ([[M]]): drag to see the width, height, distance and angle.

## Grid and snap

View > Grid:

- **Show Grid**.
- **Show Pixel Grid** shows every pixel from 800 %.
- **Snap to Grid** ([[F8]]) snaps drawn points, handles and moved objects' top-left corners.
- **1 px** … **20 px** set the pitch.
- **Grid Setup…** sets separate pitches, the origin, major lines and lines or dots.

The grid is never saved or printed.

## Guidelines

Guidelines are lines across the page that objects snap to.

- View > Guidelines > Guidelines Setup… adds them by position.
- Or drag from a ruler onto the page (see [The rulers](the-window.md#the-rulers)).
- Drag a guideline to move it; hold [[Ctrl]] on release to copy it. Drop it on the page edge to
  delete it.
- Right-click a guideline for **Guideline Position…** and **Delete Guideline**.
- View > Guidelines > Clear All Guidelines.
- **Snap to Guidelines** ([[F7]]) snaps edges and centres within 8 pixels.

Guidelines are kept per page by ctgedit, not in the page file.

## Smart guides

With View > Smart Guides on, a dragged object snaps its edges or centre to other objects and the
page, with a dashed line showing what it lined up with. Hold [[Alt]] to drag freely.

## Cross hairs and slow speeds

- View > Cross Hair Cursor draws lines through the pointer.
- View > Canvas > Text Without Smoothing draws text as the runtime does.
- Tools > Advanced > Mouse Slow Speed slows drags for fine placement.
- Tools > Advanced > Cursor Keys Slow Speed makes arrow keys move 1 pixel instead of Settings >
  Keyboard > "An arrow key moves the selection by".

> **Coming from the Graphics Builder:** the tools, modifiers, type-then-click text, grid and
> guidelines work the same way.
>
> The Graphics Builder keeps one set of guidelines for its whole session; ctgedit keeps them per
> page. When a guideline and a grid point are equally near, ctgedit snaps to the guideline, the
> Graphics Builder to the grid. <!-- limit:WP34 -->

See the AVEVA help: [Use a Grid to Align Objects](aveva:1172086),
[Use Guidelines to Align Objects](aveva:1172087) and [Graphics Objects](aveva:1172122).
