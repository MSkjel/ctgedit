# Pictures and bitmaps

A bitmap is a picture stored inside the page. A flashing bitmap holds two pictures that the
runtime shows in turn. A metafile is a drawing that stays sharp at any size.

## Import pictures

- Objects > Picture > Import… places PNG, BMP, JPEG, GIF and other images as bitmaps, SVG as a
  bitmap at the placed size, and `.wmf` and `.emf` files as metafiles.
- Objects > Picture > Import Recent lists favourite and recent pictures.
- Drag picture files from Explorer onto the page.
- [[Ctrl+V]] pastes a picture or picture files.
- Edit > Paste Special… chooses **Device Independent Bitmap**, **Enhanced Metafile**, or
  **Picture, choosing its size and transparency…**.

## Picture options

Before a picture is placed:

- **Size on the page**: its own size, fit the visible page, or a typed size.
- **Place it as** (metafiles): a sharp drawing or a bitmap.
- **Pixels**: store the picture at its size on the page, which is smaller and sharper.
- **Transparency**: none, the picture's own, or a colour you **Pick** from the preview, with a
  **Tolerance**.
- Keep it in Objects > Picture > Import Recent as a favourite.

## Replace, export and resample a picture

Select one bitmap or metafile:

- Tools > Pictures > Replace Picture… swaps in another file, keeping position, size, animations,
  commands, name and AN.
- Tools > Pictures > Export Picture… saves a bitmap as PNG, BMP or JPEG (two files if flashing), or a
  metafile as `.wmf` or PNG.
- Tools > Pictures > Resample Picture to Its Size stores a stretched bitmap at its displayed size,
  which is sharper and often smaller.

## Duplicate pictures

Each page stores its own copy of a picture, so a logo on 50 pages is stored 50 times. Tools >
Pictures > Find Duplicate Pictures… lists pictures stored more than once. For one:

- **Make Symbol and Link Everywhere…** stores it once as a library symbol and links every copy
  to it.
- **Replace Everywhere…** swaps in another file for every copy.

Pages are backed up first. Pages open in the Graphics Builder are skipped.

## Flashing bitmaps

- Objects > Picture > Import As Flashing… asks for the primary picture, then the flashing one.
- Objects > Picture > Symbol As Flashing… does the same with two bitmap symbols from the libraries.

## Transparent paste colour

Tools > Colours > Transparent Paste Colour… picks a colour, such as the white around an icon,
that becomes transparent in pasted and imported pictures.

## Convert to bitmap

Tools > Pictures > Convert to Bitmap turns the selected objects into one bitmap of how they look.
The bitmap has no animation, so use it for decoration only.

## The bitmap editor

Select a bitmap and choose Tools > Pictures > Bitmap Editor ([[F9]]):

- **Pen** draws pixels; the right button draws transparent ones.
- **Eraser** makes pixels transparent.
- **Fill** fills an area.
- **Eye Dropper** ([[Shift+P]]) picks a colour.
- **Select** and **Crop** keep an area; **Trim** removes transparent edges.
- **Rotate Left**, **Rotate Right**, **Flip Horizontal** and **Flip Vertical**.
- A flashing colour draws flashing pixels.
- **Show** picks **Both states**, **On state** or **Off state**.
- Zoom with [[Ctrl+=]] and [[Ctrl+-]]. [[Ctrl+Z]] / [[Ctrl+Y]] undo and redo inside the editor.

**Apply to Page** puts the changes on the page as one undo step; **Cancel** discards them. The
editor can't edit metafiles, linked symbols or genie bitmaps.

## Bitmap size

**Bitmap Size…** in the editor adds (**Grow**) or removes (**Shrink**) pixels at the edges, up to
8192 x 8192.

> **Coming from the Graphics Builder:** it doesn't import SVG or EMF, and has no picture options,
> Replace or Export Picture.

See [The Bitmap Editor](aveva:1172116) and [Import Graphics](aveva:1172155) in the AVEVA help.
