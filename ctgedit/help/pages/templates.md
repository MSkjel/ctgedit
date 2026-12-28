# Page templates

A page template gives pages a shared frame: title area, navigation buttons, alarm banner,
background and size. Templates are elements of `.ctt` libraries. The library is the **style**
(such as `sxw_style_1` or `normal`), and the element name ends with the **resolution**:
`normal@HD1080` is for a window with a title bar, `normal@-HD1080` for one without.

| Resolution | Size |
|---|---|
| VGA | 640 x 480 |
| SVGA | 800 x 600 |
| XGA | 1024 x 768 |
| SXGA | 1280 x 1024 |
| HD720 | 1280 x 720 |
| HD768 | 1366 x 768 |
| HD1080 | 1920 x 1080 |
| WUXGA | 1920 x 1200 |
| UHD4K | 3840 x 2160 |
| User Defined | the page's own View area |

A page **linked** to its template holds a locked copy of the template's objects. Change the
template instead, or lift the lock with Settings > Editing or Edit > Lock > Break Lock Mode.

## The template picker

New Page, Page Properties > Appearance and a template's Linkage page use the same picker: pick
the **Style**, **Resolution** and **Designed for showing title bar**, then click a thumbnail. A
template that isn't installed shows as "Name (not found)".

## Create a page from a template

1. File > New… ([[Ctrl+N]]) > **Page**.
2. Choose the **Style** and **Resolution**, and **Designed for showing title bar**. With no page
   open it starts on the template most pages of the project use.
3. Click the template.
4. Keep **Linked** ticked so the page follows later template changes.
5. Click **Create Page**, choose the project, type the name and save.

## Page defaults

File > Page Defaults… sets the **Style**, **Resolution**, **Designed for showing title bar** and
**Background colour** for new pages in the project.

## Change a page's template

On Page Properties > Appearance, pick another template and click Apply. The template objects are
replaced and the page takes the new size, colour and page properties; your own objects stay. See
[Page properties](page-properties.md#template).

## Template inputs

Some templates take inputs, such as a page label. Double-click the template on the page to edit
them.

## When a template changes

After a template is saved, the pages that use it are out of date:

- **Opening** such a page applies the template again (you can undo). Settings > Pages can turn
  this off; Tools > Page Template > Update Template on This Page then does it by hand.
- **Saving a template** updates open pages linked to it at once. Closed pages follow Settings >
  Libraries > Closed pages that use a saved symbol, genie or template: ask, update in the
  background, or leave them (see
  [When you save a genie](library-elements.md#when-you-save-a-genie)).
- **Project > Update Pages** updates every page at once: see [Update Pages](update-pages.md).

Applying a template again keeps the page's own parameter values, size, colour and page
properties, unless `[Animator] TemplateUpdate` is 1.

## Edit a template

Tools > Page Template > Edit Page Template (or right-click the empty page) opens the current page's
template. File > Open's Templates tab opens any template; File > New… > Template creates one.

> **Warning:** templates that ship with Plant SCADA are overwritten on upgrade and shared by every
> project. ctgedit warns before saving into one. Save a copy into your own library instead.

## A template built on another template

A template can hold a copy of another template. When the inner template changes, opening or
saving the outer one brings its copy up to date. Update Pages with the chain box ticked does the
same before it updates the pages.

A template can't hold a copy of itself, directly or through other templates.

## Cut the link to the template

Tools > Page Template > Cut Link to Template… turns the template's objects into ordinary objects. A
changed template is applied first, so you keep what you see. It can only be undone while the page
is open.

<!-- limit:WP07 -->
> **Coming from the Graphics Builder:** its own Cut Link writes records that its next load changes
> again; ctgedit writes them as that load leaves them. The page looks the same.

## Situational Awareness pages

Situational Awareness content pages link to the `situational_awareness` templates. See
[Situational Awareness pages](situational-awareness.md). Template menus are filled at runtime, so
the editor shows placeholders.

See the AVEVA help: [Page Templates](aveva:1172095), [Screen Resolution](aveva:1172096),
[Sizing the Runtime Window](aveva:1172097) and [Create a Template](aveva:1172114).
