# Simulate a page

The Simulate window runs a page: objects move, change colour, fill, show values and swap
symbols. You can change the tags the page reads and click its buttons. Nothing is saved, and
the page in the editor doesn't change.

If the simulator can't run a page, the window shows it as saved and says why at the top.

## The status strip

The strip at the top says what the simulation of the current tab does:

- **Run** ([[F5]]) starts the clock and **Pause** ([[Shift+F5]]) stops it. **Step** ([[F10]]) runs
  one scan while paused. Settings > Simulate can make it ten scans or one second.
- **Restart** ends the simulation and starts it again with the project as it is now. Tags,
  alarms and held values start over; the open pages stay.
- **Stop** ends the simulation. Its pages turn grey and keep their last values.
- The state and the simulated time come from the simulator. If it doesn't answer for 3 seconds,
  the strip says so: wait for a long step, or click **Restart**.
- **Speed** runs from 0.25x to 10x. If the simulator can't keep up, the speed it reaches shows
  beside it.
- **Project** is the project the page runs in.
- **User** sets who's logged in ([The user](#the-user)).
- **Held** counts the tags held at your value. Click it to release one or all of them.
- **Errors** counts the errors logged. Click it to see them in Outputs.

**Restart** and **Stop** are off for a simulation another program started, such as VS Code.

## Open a page in the simulator

- Tools > Simulate Page ([[Ctrl+F5]]), the Simulate button next to Compile and Run, or
  right-click the page and choose **Simulate Page**.
- The page runs as it is in the editor, unsaved edits included, and follows later edits (see
  [Editing while simulating](#editing-while-simulating)).
- A page that was only copied into the folder, never saved into the project, can't run. Open it
  in ctgedit and save it.
- Close a tab to stop its simulation. Right-click a tab for **Close**, **Close Others**,
  **Reload Page** and **Edit Page in Editor**.

## Docking the Simulate window

Drag the window's title bar into the editor window to dock it, or out again to float it.

While you work in it, keys go to the simulated page, not the editor. Closing the Simulate
window, or the editor window it's docked in, ends its simulations at once.

## The Cicode simulator

- All pages of a project share one simulation: tags, clock and log. So do the pages of the
  projects compiled together with it.
- An included project runs as part of the project that compiles it. When several projects
  compile it, the [Tags panel](tags-panel.md)'s **From:** box picks which.
- If something's wrong, a line under the [status strip](#the-status-strip) says what happened and
  what to do.
- **Choose Simulator…** picks ctsim.exe if ctgedit can't find it.
- The checks in expression fields use a simulator of their own. They never change a simulation.

## The page

- The page is drawn as the runtime shows it: no animation point marks or Cicode object icons,
  and labels show their text rather than `@(...)`.
- Zoom and pan as on the editor canvas. A new tab fits the page; Settings > Simulate can open
  pages at 100 % instead.
- Only the left button runs touch commands and moves sliders. Other buttons and modified clicks
  run the keyboard commands for those mouse keys (RBUTTON_UP, MBUTTON_DN and so on).
- Keys go to the page's keyboard commands (Ctrl+S is KEY_S_CTRL). Open Page, Inspector, Copy
  Image and the zoom keys stay with the window. **Page Keys** on the toolbar turns key
  forwarding off.

## Editing while simulating

- Edit the page in the editor and it reloads in the simulator a second after your last change.
  Its open events run again; tags, alarms and the clock keep their state.
- Saving a genie, symbol or template library the page uses reloads the page too.
- When the editor updates the page from its libraries after the simulation started, **Reload
  Page** picks it up. **Also when the editor updates it from its libraries** (Settings >
  Simulate) reloads automatically instead.
- With **Reload the page when it changes in the editor or on disk** off, use **Reload Page**.
- Saving a .ci file of the project recompiles it (**Reload Cicode when a .ci file changes**).
  Compile errors show in Outputs; the old code keeps running until the file compiles.
- Changed tags, equipment, alarms or trends reach the simulation when it starts. When they change,
  a line over the page says so; click **Restart** to use them.
- A simulation another program started (such as VS Code) isn't reloaded automatically.
  **Reload Cicode** on the toolbar compiles the changed files.

## Windows the page opens

- Pinned windows (WinNewPinAt, workspace panes) are drawn inside their parent.
- Popups and other windows float over the Simulate window. Drag the caption to move one. The
  Inputs panel follows the window you last clicked.
- Zoom over a popup, or drag its corner, to size it separately. Double-click its caption to
  follow the page's zoom again.
- Closing a tab closes the windows opened from it and runs the page's close events.
- **Open each window in a tab of its own** and **Open each page in a new tab** (Settings >
  Simulate) give windows and page changes their own tabs.

## Opening other pages

**Open Page…** ([[Ctrl+O]]) opens another page of the project in a new tab, in the same
simulation: same tags, alarms, clock and user.

## The project's startup code

When the simulator starts, it reaches your page the way a runtime user does:

1. The project's startup page shows in window 0.
2. The startup code runs (Include's `_CitectBegin`, then the project's `StartupCode`), on a fast
   clock.
3. Your page is shown in window 0, as a page button would show it.

So the page sees whatever the startup code set up, and its back button has somewhere to go.
Outputs lists what ran.

Turn it off with **Run the project's startup code** (Settings > Simulate), or run it at normal
speed with **Run the startup code on a fast clock** off.

## SA pages and their workspace

A Situational Awareness page needs its workspace: opened alone, its trees, lists and buttons
stay empty. When the startup page builds a workspace, the Simulate window builds it too and
shows your page in its pane. Each pane gets its own tab. If there's no pane for the page, it
opens on its own and Outputs says why.

Turn it off with **Run SA pages inside their workspace** (Settings > Simulate).

## Dialogs the page shows

Popup menus and `Message`, `Input` and `Form` dialogs open over the Simulate window. The calling
task waits for your answer; the rest of the simulation keeps running. A dialog nobody answers
closes after 60 seconds.

## Back to the editor

[[Shift]] + right-click an object on the simulated page for **Edit in Editor**, **Show in
Editor** and **Inspect Object**. A plain right-click goes to the page. Outputs lines have **Edit
in Editor** too.

## DLLs and databases

A DLL runs its own code on your computer, and a database the page connects to is the real one.
So page Cicode can only call DLLs (`DLLOpen`, `DLLCall`) and SQL databases (`SQLConnect`,
`SQLExec`) if you allow it, in Settings > Simulate > DLLs and databases. Both are **off** by
default.

| Setting | What happens |
|---|---|
| **Off** | `DLLOpen` fails as for a missing file and `SQLConnect` as for a down database. Outputs lists the calls under Not simulated. |
| **Ask** | You're asked before a DLL loads, a database connects, or a statement other than `SELECT` runs. Unanswered questions are denied after 60 seconds. Page expressions can't wait: their call fails and your answer applies from the next call. |
| **On** | Everything is allowed. |

**Allowed DLLs…** and **Allowed Databases…** manage the always-allowed lists. **Call time
limit** stops DLL calls that never return. The simulator is 32-bit, like the runtime, and uses
the same DLLs and ODBC drivers.

## Devices, trends and schedules

The simulator keeps these for the length of a simulation:

- **Devices**: text, dBASE and printer devices write files in the simulation's own folder,
  never the project's.
- **Event trends**: samples a page writes can be read back.
- **Special days**: groups and their days can be added, changed, removed and listed.
- **Server restarts**: `ServerRestart` takes the server offline for 5 simulated seconds.
- **Run-time key commands** (`KeySetSeq`) work until another page is shown.

## The user

**User** in the status strip sets who's logged in. Objects that need a privilege only take clicks
when the user has it.

- **Full access** (default): every privilege everywhere.
- **Not logged in**: as the runtime starts.
- A project user: their roles, no password needed.

## Inputs

The Inputs panel lists the tags the page reads, grouped by equipment. Click an object on the page
to list its tags first. Held tags stay above them.

- **Search tags** finds tags by name, type, equipment or comment
  ([regular expressions](the-window.md#searching-with-a-regular-expression) too).
- Tags the page's Cicode reads while it runs are added under **Read by the page's Cicode**.
- Clear **Only tags this page reads** to list every tag in the simulation.
- Select a tag to change it under **Selected tag**, with its **Quality**. Double-click a
  digital tag to toggle it.
- **Hold** keeps your value: Cicode can't change it until you clear it.
- When Cicode writes over a value you just set, the panel says so. **Hold my value** sets it again
  and holds it.
- For a popup, the **Association** column shows where each tag comes from.

### Tags the project does not define

These are listed under **Not defined in the project** and read as not found, as in the runtime.
Tick **Simulate undefined tags** (Settings > Simulate) to set them in the simulator. The project
isn't changed.

### Page variables

Values the page keeps with `PageSetInt` / `PageSetStr` are listed under **Page variables** once
the code has used them. Open the group and select one to set it, for example to show a menu without clicking.

### Parameters

Parameters read with `ParameterGet` are listed under **Parameters** as `[Section]Name`, with
where each value came from. Select one to override it for the simulation; clear it to restore
the project value.

A saved parameter change shows before you compile, but a deleted parameter keeps its old value
until you do. Code that copied a parameter into a variable at startup must run again to see the
new value.

### Alarms and equipment

- **Alarms**: the configured alarms and their state. Select one and set its **State**. It stays
  until one of its tags changes. Its name and equipment are in the tool tip.
- **Equipment**: MODE and STATE for each equipment. Double-click a value to set it.

Widen the panel to see the other columns.

### Driving a tag

**Drive** writes a signal to a tag: **Ramp**, **Sine**, **Random** or **Square** (with
**Duty**), between Min and Max over Period seconds. **Off** stops it.

### Properties

The **Properties** tab overrides a tag's definition for the simulation: scaling, units, format,
address and so on. Overrides are bold; **Reset** puts the project's value back.

## Watch

Type a tag name or a function call with literal arguments and press Enter. Its value updates
every second. A call that changes something changes it every time, so use watches for reading.
**Call a function in the page's window** runs a call once.

Both boxes suggest tags and functions as you type, like an expression field (see
[Colours, underlines and hints](properties.md#colours-underlines-and-hints)).

## Scenarios and snapshots

**Scenario** on the toolbar:

- **Record** records your tag writes and clicks; choose it again to save them.
- **Play Scenario…** plays a scenario file. **Stop Scenario** stops it.
- **Save Snapshot…** and **Load Snapshot…** save and restore tags, overrides and page variables.

## Simulate settings

**Settings…** on the toolbar opens Tools > Settings at its Simulate page. A change applies at
once. Most options are described where they apply on this page. The others:

- **Run the clock when a page opens**.
- **Ask before closing a simulation with a recording or changed tags**.
- **Space+drag pans the page** (on). Off sends [[Space]] to the page.
- **User at start**, **Clock speed at start**, **Step runs** and **Open a page at**.
- **Show trend history from the start** (on): trends fill with each pen's first value. The clock
  isn't moved.
- **A text before its value**: what a Cicode-driven text shows until it gets a value.
- **Draw text without smoothing, like the runtime** (on).
- **Panels**: how many tags Inputs lists, how many lines Outputs keeps, and how often the
  Inspector and Watch refresh.
- **Simulator**: which ctsim.exe to use.

## Outputs

The Outputs panel shows what the simulation did. **Log** lists each line with its type:

| Type | What it holds |
|---|---|
| Cicode error | Hardware errors the page's Cicode raised |
| Task | Tasks started, ended and halted |
| Cicode message | TraceMsg, ErrLog, DspError and other messages |
| Tag write | Values written to tags, alarms, equipment and parameters |
| Not simulated | Calls the simulator doesn't simulate |
| Reload | Cicode files and pages reloaded |
| Startup | Load notes, startup code and workspace |
| Scenario | Scenario steps and results |
| Simulator | The simulator's own notes |

Select a line to see all of it below the list, with the call stack.

- The **error**, **warning** and **info** buttons toggle each level. **Types** toggles each
  type; Task lines are hidden by default.
- Right-click a line to hide its message, hide or show only its type, copy it, or **Show on
  Page**.
- **Group repeats** (on) folds identical lines into one row with a **Count**.
- **Clear Log** empties the log and the error marks on the page.

## Debugging on the page

- **Show errors on the page** (on) marks objects whose code reported an error (red) or warning
  (orange), with a count.
- **Show object numbers (AN) in tool tips** adds the AN to tool tips.
- **Not Simulated** lists the functions the page called that the simulator doesn't simulate.

## The Inspector

**Inspector** ([[Ctrl+I]]) shows what the current page is made of while it runs:

- **Objects**: every object with its state and error. Select one for its genie values,
  expressions, tags and associations.
- **Tags**: the page's tags with value, quality, source and the objects that use them.
- **Associations**: each window's associations, and `?names?` the window lacks.
- **Variables**: page variables and parameters.
- **Windows**: the open windows and what each shows.
- **Performance**: **Start** times scans, expressions, functions and tasks, with a call tree
  and a flame graph.

**Evaluate Parts** runs each call in an object's expressions and shows the results.

## Debugging page code with VS Code

The Cicode debugger in VS Code attaches to the simulation. Unlike the runtime, page code stops
at breakpoints: the whole simulation waits and the status strip says where. Turn this off
with **Stop at breakpoints in page code**.

Hardware errors in page code show in VS Code's Debug Console but don't stop it, unless **Also
stop page code on its hardware errors** is on.

## Copying a picture of the page

**Copy Image** ([[Ctrl+Shift+C]]) copies the whole page at its own size, with its pinned windows
and popups, whatever the zoom.

Cicode's `WinFile` and `WinPrint` write their picture into the simulator's sandbox folder;
`WinCopy` puts it on the clipboard.

## How the states are drawn

The Simulate window follows the runtime's rules: hidden objects aren't drawn, disabled ones are
greyed by their disable style, and bad or uncertain quality shows as a black dot pattern.

- Trends draw the samples the simulator sends. Turn on **Show trend history from the start** to
  see a long trend's whole span.
- ActiveX text boxes accept typing. A ciText combo box shows the items Cicode added.

## What the page's Cicode draws

What Cicode's display functions (DspText, DspSym, DspButton and so on) draw shows on the page.
Buttons drawn this way take clicks. A bar shows as a plain level box. Trends, charts and web
content set by Cicode aren't shown yet.

> **Coming from the Graphics Builder:** the Graphics Builder has no simulator. You only see a
> page run in the Plant SCADA runtime, after a compile.
