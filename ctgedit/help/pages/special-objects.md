# Trends, Cicode objects, web content and ActiveX

These are placed with the tools under **More tools** (the dots in the tool row), or the Objects menu.
Their properties open once placed.

## Trends

Objects > Trend, then drag a box (or click for the default size). On Appearance > General:

- **Cluster name**: blank if the client connects to one cluster.
- **Pens**: up to 8, each a trend tag (for SPC use `tag.XUCL`, `tag.X` …) and a **Pen colour**.
- **Samples**: **Number of samples** and **Pixels per sample**, which set the width.
- **Command**: a Cicode command stored with the trend (up to 64 characters).
- **Display all trend types as periodic**.

Trends can have keyboard commands but not touch commands. See [Add a Trend](aveva:1172142).

## Cicode objects

Objects > Cicode Object, then click. It's a point, drawn as an `f(x)` icon.

- **Command**: runs continually while the page is shown (up to 254 characters).
- **Display as**: **Browse…** shows a library bitmap symbol; **Use Default** goes back to the
  icon.

See [Add a Cicode Object](aveva:1172144).

## Web content

Objects > Insert > Web Content, then drag a box.

- **URL**: the full address, protocol included (up to 2048 characters).
- **Enable 'Print' in context menu**.

At runtime it's drawn over everything else. Name it (Access > General) to change its URL with
DspWebContentSetURL.

> **Warning:** a web page in Plant SCADA can take the operator away from the plant controls. Read
> AVEVA's loss of control warning on the object's page before using it on an operator page.

See [Add a Web Content Object](aveva:1172149) and [Web Content](aveva:1172242).

## ActiveX controls

### Insert an ActiveX control

Objects > Insert > ActiveX Control… lists the controls ctgedit carries and the ones the project
already uses. Pick one, click **Insert**, then drag its box. Objects > Insert > Process Analyst and
Scheduler place those two directly.

**Control Properties…** opens the control's own property pages. OK there stores the new settings
as one undo step.

A control that is registered on this computer draws itself on the page; others show as a box. To
show every control as a box, turn off Settings > Drawing > "Draw embedded controls as they look".

### Tag association

Appearance > **Tag Association** links control properties to variable tags:

1. Select a **Property**, or type one if the control isn't installed.
2. Type the **Tag**. **Bindable** shows if the control reports changes.
3. Pick the **Event** that makes Plant SCADA read the property.

**List Property Types** shows which tag types fit. **Clear Property** removes all associations.
See [Tag Association](aveva:1172151).

<!-- limit:WP26 -->
> **Coming from the Graphics Builder:** the page shows a picture of each control, so a control
> doesn't move or change while you edit. A control that paints nothing outside the Graphics
> Builder shows as a box.

<!-- limit:WP26 -->
> A new Plant SCADA Meter, Process Analyst or Scheduler needs Plant SCADA's Example project
> installed.

See [Add an ActiveX Object](aveva:1172150) and [Add a Database Exchange Control](aveva:1172154).
