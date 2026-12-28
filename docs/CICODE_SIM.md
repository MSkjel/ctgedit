# The Cicode simulator

The Simulate window runs a page's Cicode and animation without Plant SCADA's runtime. The
engine is a separate .NET program in the `external/cicode-sim` submodule.

## The engine

- `ctsim.exe` (shipped with ctgedit): `serve` (the named-pipe server the editor talks to),
  `dap` (a debug adapter) and `servers`.
- `ctsim-dev.exe`: development commands (compile, page runs, world dumps ...).
- Build (Windows, .NET SDK):
  `dotnet build external\cicode-sim\engine\src\ctsim\ctsim.csproj -c Release -f net48`.
  `packaging\build.ps1` builds it and refuses to package without it.
- The protocol is documented in `external/cicode-sim/engine/PROTOCOL.md`.

## The editor's side

| Module | Role |
|---|---|
| `ctgedit/sim/client.py` | The connection to `ctsim serve`: sessions, requests, events. |
| `ctgedit/sim/pagemodel.py` | The page model the engine reads (`ctsim-page/0`): the page's animated objects and their expressions. |
| `ctgedit/sim/state.py` | One animated object's state for one scan, as the engine sends it. |
| `ctgedit/render/sim_states.py` | Draws the states on top of the page scene. |
| `ctgedit/render/sim_drawn.py`, `sim_alarmlists.py` | What the page's Cicode drew: shapes, text, alarm lists. |
| `ctgedit/ui/simulate/` | The Simulate window: status strip, canvas, tags and watch panels, inspector, outputs. |
| `ctgedit/ui/expression_check.py` | The checks in expression fields. |

Processes:

- A simulation belongs to a compiled project (`io/tagscope.compiled_unit`): the pages of every
  project compiled with it share one `ctsim serve`. The last page's close ends it.
- The checks use a private server per compiled project (`serve --private`), which no simulation
  joins. Typing in a field, an object's sheet, New Number and Check Page start it. A field the
  Properties panel only shows starts none: it is checked once that server or a simulation of the
  project runs.
- `client.PROTOCOL_REVISION` is the oldest protocol taken; there is no fallback for an older one.

## Tests

`tests/fake_ctsim.py` is a fake engine for the hermetic suite. `tests_live/` runs the real
engine on the shipped projects. The engine has its own test suite
(`external/cicode-sim/engine/tests`).
