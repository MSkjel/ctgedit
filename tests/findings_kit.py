"""The Findings panel without a window, for the tests of its sources."""


def project_panel(pdir="", renames=None, **kw):
    """(the panel, its Check Project source) for project folder ``pdir``; ``renames`` as Rename
    Pages gives them; ``kw``: ProjectSource's callables."""
    from ctgedit.ui.panels.findings import FindingsPanel
    from ctgedit.ui.panels.findings_project import ProjectSource

    src = ProjectSource(None, project_dir=lambda: pdir, **kw)
    panel = FindingsPanel([src])
    src._set_renames(renames or {})
    src.scope()
    panel.show()  # (one not on the screen is filled when it is needed)
    return panel, src


def set_search(panel, text):
    panel.search.setText(text)
    panel.search.flush()


def pick(panel, k):
    panel.tree.setCurrentItem(panel.tree.topLevelItem(k))
