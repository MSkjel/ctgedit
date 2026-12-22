# Compile and run

## What saving does and what compiling does

**Saving** writes the page and its rows in the project database. **Compiling** builds the
runtime's files from the project database. Save, then compile, before expecting the runtime to
show a change. File > Run in Plant SCADA does both.

## Compile the project

File > Compile Project ([[Alt+F10]]) saves the current page if needed, then compiles the page's
project, or the project that includes it.

A page outside the active install's projects can't be compiled or run from here.

## Compile results

The [Findings panel](troubleshooting.md#the-findings-panel), on **Compile**, lists the messages,
errors first. Messages about the current page are bold. **Go To** (or a double-click) opens the
message's page and selects the object whose AN it names. A Cicode file opens in the program Windows
uses for it. The messages of a page saved since the compile are dimmed: compile again to see
whether they are gone.

The editor stays usable while the project compiles. Save, Update Pages and the other commands that
change project files wait until it has finished. The results open behind your work, and **Show
Results** in the message opens them again.

By default the panel opens only when the compile has errors or didn't finish. Settings > Jobs >
"After Compile, show the results" can show it for warnings too, or always. See
[Compile Messages](aveva:1096199) in the AVEVA help for the codes.

## Run

File > Run in Plant SCADA ([[F5]]) saves and compiles, then shows the updated page in the running
runtime without restarting it. If the runtime runs another project, ctgedit asks before stopping
it. After a compile the question waits in a message, so it never interrupts you. With no runtime
running, it starts one.

A library element can't run on its own: the command is **Open Runtime Manager** then. **Simulate
Page** ([[Ctrl+F5]]) runs a page without the runtime.

Settings > Jobs can make Run ask before compiling, offering **Run Without
Compiling**.

## The fast-display file

The runtime draws a page from its `.ctF` when there is one, else from its `.ctg`. A save rebuilds
the `.ctF`, or removes it when it can't be made exactly. With Settings > Libraries > Write fast
display files off, every save removes it.

> **Coming from the Graphics Builder:** Compile ([[Alt+F10]]) and Run ([[F5]]) are the same
> commands and keys. Run refreshes the page in a running runtime instead of restarting it.

See [Compile a Project](aveva:1096197), [Incremental Compilation](aveva:1096203) and
[Runtime Manager](aveva:1121971) in the AVEVA help.
