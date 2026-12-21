# Composite genies

A composite genie is built from a **template** (an XML file in a project's `Composite Genies`
folder; SA_Library ships Drive, Valve, Meter …) and a set of **options**: which parts to show,
where, and for which equipment.

## Insert a composite genie

1. Choose Edit > Library > Paste Composite Genie….
2. Pick the **Template**. A template whose file has problems is marked and cannot be chosen;
   select it to see the problems.
3. Set the options (see [Presentation options](#presentation-options)). OK stays disabled while
   an option is not valid.
4. Click OK, then click on the page to place the genie's top-left corner.

Composite genies can be placed on pages, templates and super genies, not inside a genie or a
symbol.

## Presentation options

Double-click a placed composite genie (or right-click > Edit Composite Genie…) to change its
options:

- An option that only applies when another one has a certain value is shown only then.
- A value that is not valid is marked in red with the reason; tick **Show only parameters with
  invalid input** to list them.
- **Search parameters** finds an option by name.

OK composes the genie again with the new options, as one undo step. The options are read-only
when:

- the template isn't in the project or its includes;
- the template file has problems;
- the composite is part of another genie or of the page template;
- the composite is locked.

## Keep composite genies up to date

When a template, or a genie it uses, changes:

- right-click the composite > **Update Composite Genie** composes it again with the newest
  template, keeping its options;
- Project > Update Pages with "Genies and super genies" does it for every page
  ([Update Pages](update-pages.md)).

Project > Pack Libraries offers to delete compositions that nothing uses any more.

## Rules

- Change a composite genie only through its options. Its objects are rebuilt every time the page
  opens, so they cannot be edited.
- Never change or delete files in `_CompositionCaches` yourself.

> **Coming from the Graphics Builder:** Paste Composite Genie, Edit Composite Genie and the
> Presentation Options form work the same. ctgedit lists the problems of a template file instead
> of refusing it.

See [Composite Genies](aveva:1172219), [Insert a Composite Genie](aveva:1172148_1) and
[Composite Genie Templates](aveva:1172223) in the AVEVA help.
