# Colours

## Choosing a colour

Every colour field opens the same colour picker:

- The grid is the **project's palette**: the standard colours, **Transparent** and the project's
  favourites.
- **Recent** holds your last colours.
- The field at the bottom takes a typed or pasted colour: **#3A7BD5**, **3A7BD5**, **58,123,213**,
  **rgb(58, 123, 213)** or a palette colour's name.
- The eye dropper (**Pick from Page**) takes a colour from the page or screen.
- **Edit…** opens Edit Favourite Colours.

A colour can **flash** between an on and an off colour at runtime: tick **Flashing** next to it.
**Transparent** means no colour.

## Which colour is which

| Object | Its colours |
|---|---|
| Line | the line colour |
| Rectangle, ellipse, polygon | the line (border) and the fill; a gradient's second colour |
| Pipe | the highlight and lowlight colours it is shaded between |
| Text | the foreground |
| Button | the caption colour, and with Custom fill colour the Up and Down colours |
| Any shape with a 3D effect | the highlight, lowlight and shadow colours |

A fill colour that changes at runtime is set on Fill > Colour (see
[Fill colour](properties.md#fill-colour)).

## Favourite colours

Tools > Colours > Edit Favourite Colours… (or **Edit…** in the picker):

1. Make the colour with the wheel, by numbers, by **Hex**, with the eye dropper, or from
   **Recent**. Tick **Flashing** for an on / off pair.
2. Give it a **Name**.
3. **Add**, **Replace** or **Clear** a favourite slot.

Favourites are saved in the project's `citect.pal`, so the Graphics Builder sees them too.

## Swap colours

Tools > Colours > Swap Colours… replaces one colour with another:

- Choose **From** and **To**.
- **Colours in use** lists the colours present; click one to make it From, [[Shift]]+click for To.
- **From any colour** changes every colour to To.
- **Swap range** changes every shade of From's hue to the same shade of To's hue.

**Apply to** is the selection or the whole page. Placed genies and symbols, locked objects,
template objects and runtime fill animations are not changed.

## Adjust colours

Tools > Colours > Adjust Colours… shifts hues, lightness and saturation:

- **Hue**: move a **From hue range** to a **To hue range**.
- **Lightness** and **Saturation**: -100 % to +100 %, optionally for **Selected hues only**.

It changes the same objects as Swap Colours.

## Named styles

A named style keeps a look: line, fill, colours, gradient, corners, border, font and alignment.
Styles show as tiles in the ribbon's **Styles** group and the Properties panel.

- **Click** a tile to apply it to the selection.
- **Point** at a tile to preview it on the page. Settings > Editing > "Preview a style on the
  page when you point at it" turns this off.
- **Right-click** a tile for more commands.

Edit > Styles has **Save Appearance as Style…**, **Set as Default for New Objects** (see
[The look of new objects](drawing.md#the-look-of-new-objects)) and **Manage Styles…** (rename,
reorder, import and export `.ctgstyles` files).

Styles are kept in ctgedit's settings, not the project. To share styles with a team, export them
to a shared folder and set Settings > Libraries > "Shared styles file". Shared styles
appear under **Shared** and are read-only.

## Transparent paste colour

Tools > Colours > Transparent Paste Colour… sets the colour made transparent in pasted or imported
pictures. See [Pictures and bitmaps](bitmaps.md#transparent-paste-colour).

> **Coming from the Graphics Builder:** the palette, favourites, Swap Color and Adjust Colors give
> the same results. The Graphics Builder changes only the selection; ctgedit can also change the
> whole page. <!-- limit:WP33 -->

See the AVEVA help: [Colors](aveva:1172090), [Color Picker](aveva:1172091),
[Swap Color](aveva:1172093) and [Adjust Colors](aveva:1172094).
