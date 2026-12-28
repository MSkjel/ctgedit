# Text, numbers and fonts

## Add text

Choose the Text tool ([[T]]), click and type. [[Enter]] starts a new line; [[Ctrl+Enter]],
[[Tab]] or clicking elsewhere finishes; [[Esc]] cancels. While the Text tool stays on, that click
starts the next text, so several labels are click, type, click, type.

## Editing text in place

Double-click a text or button, or select it and press [[F2]] (Text > Edit Text in Place), to edit
its caption on the page. [[F2]] again finishes. Settings > Editing can make double-click open the
properties instead.

On a number or a string value [[F2]] goes to its expression in the Properties panel. On/off,
multi-state and array texts, genie texts and template texts can't be edited in place.

## Fonts

- The Text menu has **Bold** ([[Ctrl+B]]), **Italic** ([[Ctrl+I]]), **Underline** ([[Ctrl+U]]),
  **Strikeout**, the three justifications and the 3D effects.
- Text > Font… sets **Font**, **Size**, **Style** and **Alignment** for every selected text,
  number and button, including those in selected groups. It stays open and follows the
  selection.
- Appearance > General also sets **Foreground** and **Script**.

The alignment decides which way a text's box grows.

## Display values

Object Properties > Appearance > **Display Value** makes a text show a value. Choose the **Type**:

| Type | Shows |
|---|---|
| On / Off | the **ON text** while a condition is TRUE, the **OFF text** otherwise |
| Multi-state | one text per combination of up to 5 conditions (A to E) |
| Array | the text at the expression's value (0 to 255) |
| Numeric | an expression's value, with a **Format** |
| String | the text an expression returns |

The OFF text, state 0 and array row 0 are the object's own caption. **Format** uses `#` per digit
(`####.#`); `#!` adds engineering units; `<default>` uses the tag's own format.

At design time a number shows its format, a string display `="expression"`, and a state text its
first state.

## Numbers

The Number tool ([[N]]) asks for the **Expression** and an optional **Format**. Change them later
in the Properties panel, for one number or for several at once. Double-click a number to open its
Display Value page.

## Labels in several languages

Captions written as `@(Label)` are translated at runtime from the project's language tables. View
> Labels sets how the editor shows them:

- **As Stored: @(text)** (default): `@(Full Milk)`.
- **Native Text**: `Full Milk`.
- a project language: the translation, such as `Vollmilch`.

The page keeps `@(Full Milk)` either way.

## Characters a page can store

Pages store text in the install's Windows code page (Windows-1252 for Western European languages).
Characters it can't store are refused with a message.

> **Coming from the Graphics Builder:** the Text menu, Font dialog and display value types are the
> same.

See the AVEVA help: [Add Text](aveva:1172129) and [Display Value (Numeric)](aveva:1172133).
