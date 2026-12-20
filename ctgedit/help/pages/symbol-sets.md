# Symbol sets

A symbol set shows one of several library symbols, chosen at runtime by an expression: a pump
that is green when it runs and grey when it stops, a valve in four positions.

## Place a symbol set

Choose Tools > Draw > Symbol Set and click the page. Its properties open at once.

## Choose the type and the symbols

Double-click a symbol set to open its **Symbol Set Properties**. Choose the **Type**:

| Type | Shows |
|---|---|
| On / Off | the ON symbol while **ON symbol when** is TRUE, the OFF symbol otherwise |
| Multi-state | one symbol for each combination of up to 5 conditions (A is the lowest bit; a blank condition is FALSE) |
| Array | symbol n for the value n of the **Array expression** (0 to 255) |
| Animated | the frames in turn while **Animate when** is TRUE (at the rate of `[Page]AnmDelay`), the Off frame otherwise |

Under **Symbols**, select a state and click **Edit…** to choose its library symbol, or **Clear**
to show nothing in that state. For Array and Animated, **Add…** and **Remove** add and remove
states.

**Other Properties…** opens the rest of the set's properties (movement, scaling, fill, input,
access).

## At design time

The editor shows the set in its first state that has a symbol. Each symbol is placed with its own
origin on the set's hot spot, so the size can change between states.

## Keep it a symbol set

A symbol set can't be ungrouped: its states would become loose symbols the runtime cannot switch.
To change the symbols, use its properties.

> **Coming from the Graphics Builder:** this is its Symbol Set tool and Appearance > General page.
> With Settings > Editing > "Show the old V3 and V4 tools", Tools > V3/V4 Objects > Animated
> Symbol places the old animated symbol.

See [Add a Symbol Set](aveva:1172137) in the AVEVA help.
