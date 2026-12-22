"""Series of genie values: Paste Genie's copies and the Inputs Table's Number Series."""

from __future__ import annotations

from typing import Dict, List

from . import new_object_colours as NC


def series_values(ref: str, decl: dict, first: dict, count: int, step: int) -> List[Dict[str, str]]:
    """The values of ``count`` copies of genie ``ref``: ``first``, then each ``step`` numbers
    on from the one before, stepped as the next Paste Genie would."""
    out = [dict(first)]
    with NC.genie_values_kept(ref):
        for _ in range(count - 1):
            values = out[-1]
            for _ in range(step):
                NC.note_genie_values(ref, values)
                values = NC.next_genie_values(ref, decl) or values
            out.append(dict(values))
    return out
