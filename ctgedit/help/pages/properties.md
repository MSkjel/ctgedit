# Object properties and animation

Two places change an object:

- the **Properties panel** shows the most used settings and applies changes at once;
- **Object Properties** (double-click, Edit > Object Properties…, or the selection bar) has every
  setting, on the Graphics Builder's tabs.

## The Properties panel

With one object selected the panel shows:

- **Name**, **AN** and **Tool tip**. The AN is only editable with Settings > Editing > Allow
  changing an object's AN.
- **Geometry**: position and size.
- **Appearance**: style tiles (see [Named styles](colours.md#named-styles)), colours, fill, line,
  corner radius and 3D effect.
- **Text**: caption, font, style, alignment and effect. Type the start of a font name and press
  [[Enter]] to pick it.
- The object's animations, grouped by kind.
- **Add animation…** to add one.
- **Input**: touch and keyboard commands.
- For a genie, **Genie Parameters…**, **Edit Definition** and **Inputs**: each value the genie
  is given and the fields it ends up in. Double-click a field to select its objects.
- For an object in a genie, **Set by the genie**: the fields the genie's inputs set, with their
  values. Double-click an input to select the genie.
- **All properties**: every stored setting, named as in Object Properties.

With several objects selected:

- an **Arrange** row with the align, distribute and size commands;
- **Selection**: X, Y, W and H, for the whole **Selection** or for **Each** object;
- the colours, line and font fields they share;
- their animations, with how many of them have each ("2 of 3"), and **Add animation…** for the
  kinds they can all have;
- **Inputs**, for several copies of one genie, and the [Inputs Table](genies.md#genie-parameters).

A value the objects don't share shows **Mixed**. Typing a value sets it on all of them.
Object Properties edits one object: its title and the line at the top say which.

With a drawing tool armed and nothing selected, the panel shows the look of the next object (see
[The look of new objects](drawing.md#the-look-of-new-objects)). With nothing selected it shows
the page.

Every change is one undo step ([[Ctrl+Z]]).

### Search properties

**Search properties** filters the panel by setting name or value. **In Object Properties** lists
the sheet pages that match; click one to open it. [[Ctrl+F]] focuses the search, [[Down]] or
[[Enter]] goes to the first field it shows, [[Esc]] clears it.

### Sections

Click a section's title to fold it. The **⋯** button has **Open in Object Properties**,
**Remove** (for animations), **Fold All Others** and the label layout.

### Keys in the panel

- [[Enter]] applies; [[Tab]] applies and moves on.
- [[Esc]] restores the field. A second [[Esc]] returns to the page.
- [[Ctrl+Z]] undoes typing in a field, or the last change if you haven't typed.
- In number fields, [[Up]] and [[Down]] step by 1, [[Shift]] by 10, [[Ctrl]] by the grid.

### Typing sums

Number fields take sums: 344+10, 1366/2, (100+20)*3. Start with an operator to change the
current value: +20, *2, /2.

### Dragging labels

Drag a number field's label sideways to change it: 1 per 2 pixels, 10 with [[Shift]], finer with
[[Alt]]. [[Esc]] cancels.

### Geometry

- The 3 x 3 squares pick which point X and Y refer to. That point stays put when you change W or
  H.
- The chain between W and H keeps proportions.
- Lines also show **Length** and **Angle**.

## The property sheet

Object Properties has the tabs the Graphics Builder shows for that kind of object.

- **OK** applies and closes, **Apply** applies and stays, **Cancel** closes. Each Apply is one
  undo step.
- The sheet stays open and shows the object you select, on the same tab when that object has it.
  While it has values not applied, it stays on its object, which the page marks.
  Opening another object's sheet applies them first.
- **Pin** keeps a sheet on its object; select another object and open its sheet for a second one.
  A pin badge marks a pinned sheet's object on the page.
- [[Ctrl+Enter]] is OK, also while you type in a text. [[Ctrl+Tab]] shows the next page of the
  sheet, [[Ctrl+Shift+Tab]] the one before. The keys that go to a panel or open a window, such as
  [[Alt+1]] and [[Ctrl+K]], work here too.
- [[Ctrl+S]] applies the sheet and saves the page. [[Ctrl+Z]] undoes in the page unless the field
  has typing to undo.
- **Clear Property** removes a page's settings.
- Values that can't be stored block Apply. Other advice, such as an unknown tag, does not.

### Dots and greyed pages

A tab with settings has a small dot after its name. Some pages exclude each other, such as a horizontal slider
and horizontal movement: the other is greyed once you type into one.

### Genie members and template objects

Objects inside a placed genie come from the genie's library element, so their sheet is
read-only. Use **Edit Definition** to change the genie. Access > General stays editable per copy.

Objects from the page template are read-only while templates are locked (see
[Page templates](templates.md)).

## Expressions

Expression fields take a tag, an equipment item or any Cicode expression. Tags and functions are
suggested as you type.

### Colours, underlines and hints

Expression and command fields colour their Cicode.

- A **red wavy underline** marks what the compiler refuses, such as `==` or a string that is not
  closed.
- An **amber wavy underline** marks a tag or function the project doesn't have. Hold the pointer
  over it to see similar names; right-click it for **Replace with**.
- A genie parameter may give its default after `=`: `%WebIP="127.0.0.1"%`.
- Inside a function call, its arguments show above the field. [[Esc]] hides them.
- After the `:` of a display format (`Level:###.# EU`), the hint shows how the value will look.
- Hold the pointer over a name to see what it is. While the Simulate window runs a page of the
  project, a tag also shows its value.
- [[Ctrl]]+click a project function, or press [[F12]] on it, to open its `.ci` file.
- Type an equipment name and a dot (`Plant.Pump1.`) to choose from the level below it.

### Edit in a larger box

Right-click an expression or command field and choose **Edit in a Larger Box…**, or press
[[Shift+F2]]. Line breaks become spaces when you press **OK**, so use `/* */` for a comment with
more text after it.

### Check

Expression and command fields are compiled with the project's Cicode when you pause typing. The
mark at the end of the field shows the result: a green tick, a warning sign or a red cross. Hold
the pointer over it to read the messages. A command box shows them under it. The first check can
take a few seconds.

What a sheet shows is checked when it opens, and only a problem gets a mark. The Properties
panel does so once a check or the Simulate window has started the project's simulator: selecting
an object does not start it.

In a genie or super genie, parameters (`%Tag%`) and associations (`?INT 2?`) are only checked as
names.

### The Wizard

The button at the end of an expression field (or **Wizard** next to a command field) opens a menu
that inserts at the cursor:

### Insert a tag

**Insert Tag…** lists the tags, local variables and equipment items the page can use. See
[The Tags panel](tags-panel.md#which-tags-are-listed).

### Insert a function

**Insert Function…** lists built-in Cicode functions and the project's own. **Insert arguments**
inserts the argument names too.

### Insert a trend tag

**Insert Trend Tag…** lists the trend tags the page can use.

### Specify range

Movement, scaling, rotation, fill level and some fill colour fields have **Specify range** to set
the expression's minimum and maximum. Otherwise the tag's engineering range is used, or 0 to
32000.

## Appearance

### Appearance > General

Depends on the object:

- **Lines**: width, style and colour.
- **Rectangles, ellipses and polygons**: line, fill, **Filled** and **Gradient**. Rectangles have
  **Border**, **Extra line** and **Corner radius**; ellipses a **Type** with start and end angles;
  polygons **Open (polyline)**.
- **Pipes**: width, **Highlight colour** and **Lowlight colour**.
- **Text**: see [Text, numbers and fonts](text-and-numbers.md).
- **Buttons**: **Text**, **Symbol** or **Target** type, fill colours and the caption font.
- **Symbol sets**: see [Symbol sets](symbol-sets.md).
- **Placed symbols and templates**: see [Symbol linkage](library-elements.md#symbol-linkage).

Colour fields open the colour picker (see [Colours](colours.md)).

### 3D Effects

**None**, **Shadowed**, **Raised**, **Lowered** or **Embossed**, with **Depth** and its colours.
The effect grows the object's outline by its depth.

### Display value

See [Display values](text-and-numbers.md#display-values).

### Visibility

**Hidden when**: a condition that hides the object at runtime. The editor always draws it.

### Vertices

A polygon's points. Give a point an **Expression** with **From** and **To** offsets to animate
it. Save the page before opening it in the Graphics Builder.

### Trend

See [Trends](special-objects.md#trends).

### Web content

See [Web Content](special-objects.md#web-content).

### ActiveX control

See [ActiveX controls](special-objects.md#activex-controls).

### Tag association

See [Tag association](special-objects.md#tag-association).

## Movement

**Horizontal** and **Vertical** move the object between two offsets as an expression goes from
its minimum to maximum. **Rotational** turns it between two angles about its **Centre axis
offset**.

### Centre axis offset

The point the object turns about or grows from: **Express** picks a point on its outline,
**Custom** takes an offset from its centre.

## Scaling

**Horizontal** and **Vertical** scale the object between two percentages, from its Centre axis
offset.

## Fill

### Fill colour

Fill > **Colour** changes the fill at runtime:

| Type | The fill is |
|---|---|
| On / Off | the ON colour while the condition is TRUE, OFF otherwise |
| Multi-state | one colour per combination of up to 5 conditions (A to E) |
| Array | the colour at the expression's value (0 to 255) |
| Threshold | a colour per threshold |
| Gradient | a blend between the colours at minimum and maximum |

The OFF colour, state 0, array colour 0 and gradient minimum are the object's own fill colour.

### Fill level

Fill > **Level** fills part of the object by an expression, between two percentages, in a
direction, with a colour for the unfilled part.

## Input

### Touch commands

Input > **Touch** runs Cicode on **Up**, **Down**, **Repeat** (at a rate) or **Double-click**,
each with an optional log message. Tick an event to write its command.

### Keyboard commands

Input > **Keyboard Commands** runs a command when the operator types a key sequence over the
object. **Add…** a sequence (key names, `#` for each digit of an argument), then its
**Command**, **Security** and **Log message**.

## Slider

**Horizontal**, **Vertical** and **Rotational** sliders let the operator drag the object to set a
**Tag**, within the movement's offsets or angles. **Continuous update of tag** writes while
dragging.

## Access

Access > **General**:

- **Object AN** (editable only with the setting on; must be unique).
- **Name**: letters, digits and `_`, starting with a letter, at most 32 characters, unique among
  its siblings.
- **Description** (128 characters) and **Tool tip** (48 characters).
- **Object area**, **Privilege level** and **Log device**.

### Disable

**Disable when**, **Disable on insufficient area or privilege**, and the **Disable style**:
Embossed, Greyed, Hidden or Unchanged.

### Identification

ActiveX controls: **Object name**, **Event class** and **Persist ActiveX data between page
transitions**.

## Metadata

Name / value pairs Cicode reads at runtime (DspAnGetMetadata). Names use letters, digits and `_`
(a genie's `%parameter%` is allowed); values are up to 255 characters.

**Add** starts a row. A placed genie keeps no metadata of its own: add it in the genie's
definition.

## Alarm Indicator

Groups and genies can show a border and flag while their equipment has an active alarm.

- **Has Alarm Indicator** turns it on.
- **Highest priority alarm from**: the **Equipment**, whether to count children, and **Include
  equipment references in count**.
- **Border Appearance**: **Is Inside**, **Width**, **Padding** and **Frame colour**.
- **Flag Appearance**: **Show Flag** and its **Position**.

<!-- limit:WP18 -->
> **Coming from the Graphics Builder:** it greys this tab on a placed genie. ctgedit can set it
> there, and the Graphics Builder keeps the setting.

## Cicode

### Cicode object

The **Command** runs continually while the page is shown. **Display as** picks a library symbol
instead of the `f(x)` icon. See [Cicode objects](special-objects.md#cicode-objects).

## Where the settings are stored

The property names you'll see in Find and Replace and compile messages:

| Setting | Names |
|---|---|
| Hidden when | `VISIBLE` |
| Movement, rotation | `MVX`, `MVY`, `ROT` + `…MINPT` / `…MAXPT`, `ROTMINPC` / `ROTMAXPC`, `ROTMODE` |
| Scaling | `SZX`, `SZY` + `…MINPC` / `…MAXPC`, `…MODE` / `…ORG` |
| Fill colour | `COLMODE`, `COL_A` … `COL_E`, `COL_MAXON`, `COL_STA_n`, `COL_ARR`, `COL_EXP`, `COL_THR_n` |
| Fill level | `FIL`, `FILMINPC`, `FILMAXPC`, `FILMODE`, `FILCOL` |
| Display value | `TXTMODE`, `TXT_OFF`, `TXT_ON`, `TXT_A` … `TXT_E`, `STATE_n`, `ARRAY_n`, `TXT_STR` |
| Sliders | `MVXSL`, `MVYSL`, `ROTSL` + `…SLMODE` |
| Access | `__AN_NAME__`, `DESC`, `COMMENT`, `AREA`, `PRIV`, `DEVICE` |
| Disable | `DISABLED`, `DISMODE`, `GREY_STYLE` |
| Metadata | `METADATA_n` |
| Alarm indicator | `AI_ON`, `AI_WIDTH`, `AI_PADDING`, `AI_INSIDE`, `AI_COLOUR`, `AI_FLAG_LOC` … |
| Vertices | `VERTEX_VERTEXPn`, `VERTEX_VERTFROMXn` … |

> **Coming from the Graphics Builder:** the tabs, fields and defaults are the same. The sheet
> doesn't block the editor and every Apply can be undone.

See the AVEVA help: [Edit Common Object Properties](aveva:1172156), [Movement](aveva:1172160),
[Fill](aveva:1172167), [Sliders](aveva:1172170), [Input](aveva:1172174), [Access](aveva:1172177),
[Metadata](aveva:1172180) and [Alarm Indicator](aveva:1172183).
