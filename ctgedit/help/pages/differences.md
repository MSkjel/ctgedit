# Coming from the Graphics Builder

ctgedit edits the same pages, symbols, genies and templates as the Graphics Builder. This page
maps its commands, lists what works differently, and what isn't supported yet.

## Where the commands are

| Graphics Builder | ctgedit |
|---|---|
| File > New, Open, Save, Save As, Save All | the same (Open and Save As use the [page browser](opening-and-saving.md#the-page-browser)) |
| File > Close ([[Ctrl+F4]]) | File > Close Page ([[Ctrl+W]] or [[Ctrl+F4]]) |
| File > Find | the search box of File > Open |
| File > Import, Import As Flashing | Objects > Picture |
| File > Properties, Defaults | File > Page Properties…, File > Page Defaults… |
| File > Compile ([[Alt+F10]]), Run ([[F5]]) | Project > Compile Project, Project > Run in Plant SCADA (the same keys) |
| File > Print, Print Setup | the same |
| Edit > Insert ActiveX Control, Process Analyst | Objects > Insert |
| Edit > Paste Symbol ([[F6]]), Paste Genie ([[F11]]), Paste Super Genie ([[Ctrl+F11]]), Paste Composite Genie | Objects > Symbol, Genie…, Super Genie…, Composite Genie… |
| Edit > Paste Symbol As Flashing | Objects > Picture > Symbol As Flashing… |
| Edit > Cut Link, Copy to Library, Attach Super Genies | Tools > Genies and Symbols |
| Edit > Lock object, Unlock Object, Break Lock Mode | Edit > Lock |
| Edit > Properties, Genie Parameters | Edit > Object Properties…, Edit > Genie Parameters… |
| Edit > Edit Composite Genie | the same, for the genie selected |
| View > Refresh, Show Tools ([[F3]]), Cross Hair Cursor | View > Refresh, View > Layout > Show Tools, View > Cross Hair Cursor |
| View > Show Status Bar | View > Layout > Show Status Bar |
| View > Show Zoom ([[F10]]) | View > Zoom > Magnifier ([[F10]]) |
| View > Grid Setup, Snap to Grid ([[F8]]) | View > Grid |
| View > Guidelines Setup, Snap to Guidelines ([[F7]]) | View > Guidelines |
| View > Show Tool Bar, Show Scroll Bars | always there (View > Layout > Focus Mode hides the menu bar and the panels) |
| View > Cursor Keys Slow Speed | Tools > Advanced > Cursor Keys Slow Speed |
| Objects menu (the drawing tools) | the same, the tool row, the toolbox ([[F3]]) |
| Objects > Trend, Cicode Object, Web Content, Scheduler | Objects and Objects > Insert (and Insert in the tool row) |
| Text menu | the same |
| Arrange > Adjust Position and Size, Align | the same, with the same keys |
| Arrange > Rotate… ([[Ctrl+Shift+R]]), Mirror… ([[Ctrl+Shift+M]]) | Rotate 90° Clockwise / Anticlockwise, Flip Horizontal / Vertical (no dialog) |
| Arrange > Group, Ungroup, Bring to Front, Send to Back, Bring Forwards, Send Backwards | the same |
| Tools > Goto Object ([[Ctrl+G]]) | Edit > Go to Object… |
| Tools > Swap Colors, Adjust Colors, Edit Favorite Colors | Tools > Colours |
| Tools > Convert to Bitmap, Bitmap Editor ([[F9]]) | Tools > Pictures |
| Tools > Update Pages in Active and Included Projects | Project > Update Pages… |
| Tools > Pack Libraries in Active (and Included) Projects | Project > Pack Libraries… |
| Tools > Plant SCADA Studio ([[F12]]), Cicode Editor, Computer Setup Wizard / Editor, Runtime Manager | Tools > External Tools |
| Tools > Options | Tools > Settings… ([[Ctrl+,]]): search for the option's name |
| Variable Tags ([[Ctrl+T]]) | View > Panels > Go to Tags |
| Window > Cascade, Tile | the same; pages are tabs, Window > New Window opens another window |
| Window > Arrange Icons | none: pages are tabs |
| Help > Cicode Functions | Help > Cicode Function Reference (AVEVA) |

## What works differently

- **Tabs**: pages and library elements open as tabs, each with its own undo, selection and zoom.
- **Saving needs no Graphics Builder**: a save writes the page, its fast-display file and its
  database rows ([Compile and run](compile-and-run.md)). See
  [Working alongside the Graphics Builder](graphics-builder.md).
- **Properties**: property windows stay open, the Properties panel edits the selection directly,
  and several objects can be edited at once.
- **Windows stay open**: Go to Object, Align, Font, Grid Setup, Guidelines Setup, the colour tools,
  the bitmap editor and Used By.
- **Undo** covers everything, including page properties, template changes and genie parameters.
- **Finding things**: the page browser searches every project, the Library panel the whole
  include chain, and the command palette ([[Ctrl+K]]) every command.
- **Tags and lists** come from the page's project, its includes and the projects that include it.
- **Placing**: smart guides snap to other objects; guidelines are per page. When a guideline and
  a grid point are equally near, ctgedit snaps to the guideline, the Graphics Builder to the
  grid. <!-- limit:WP34 -->
- **Labels**: View > Labels shows `@(…)` labels as stored, as source text, or translated.
- **Colours**: Swap and Adjust Colours can change the whole page (the Graphics Builder only
  changes the selection). <!-- limit:WP33 -->
- **Find and Replace** also replaces genie texts through their parameters.
- **Copies of genies**: a copied genie that refers to its own AN is bound to the copy's AN; the
  Graphics Builder's copy keeps driving the original. <!-- limit:WP22 -->
- **Alarm indicators** can be set on a placed genie (the Graphics Builder greys the tab but keeps
  the setting). <!-- limit:WP18 -->
- **Cut Link** of a turned or scaled symbol applies the placement to the objects; the Graphics
  Builder keeps it as a transformation. The page looks the same. <!-- limit:WP31 -->
- **Ungroup** of a genie leaves the genies inside it the values it passed on to them; the Graphics
  Builder leaves those values out.
- **Cut Link to Template** writes the objects as the Graphics Builder's next load leaves them.
  <!-- limit:WP07 -->
- **Super genie pages**: where the Graphics Builder refuses to open one, ctgedit offers the super
  genie or a read-only view.
- **Update Pages** asks what to update and backs up every page.
- **Used By** includes indirect users; **Update Users** saves the genies in between, then
  updates pages. Saving some older genies moves a caption or extent slightly.
  <!-- limit:WP31 -->
- **Help**: [[F1]] opens this manual on what you're doing.

## Not supported yet

- **ActiveX controls** are drawn from a picture of each one, not run on the page. A control
  that isn't registered on this computer shows as a box. <!-- limit:WP26 -->
- **Database Exchange and Pelco camera controls** already used in the project can be placed from
  Objects > Insert > ActiveX Control…. <!-- limit:WP26 -->
- **Industrial Graphics symbols** are edited in the Industrial Graphics Editor. Display a published
  Industrial Graphics page in a [Web Content object](special-objects.md#web-content). <!--
  limit:WP31 -->

See [Troubleshooting](troubleshooting.md) when something doesn't work as described.
