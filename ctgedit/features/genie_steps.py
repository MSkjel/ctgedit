"""The number the next placement of a genie counts up: the one its typed tag and labels share.
Paste Genie's copies and the Inputs Table's Number Series count on from it."""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Mapping

#: a plain tag or label (letters, digits, '_', '-' and spaces: no operator or quote), or a
#: dotted name: an equipment or its item
_PLAIN = re.compile(r"[\w \-]+|\w+(\.\w+)+")
_NUMBER = re.compile(r"[0-9]+")


def _is_name(value: str) -> bool:
    if not _PLAIN.fullmatch(value) or not any(c.isalpha() for c in value):
        return False
    try:
        float(value)  # ('1E5' is a number)
    except ValueError:
        return True
    return False


def stepped_values(
    values: Mapping, defaults: Mapping, chosen: Iterable[str] = (), by: int = 1
) -> Dict[str, str]:
    """The values of ``values`` (parameter -> value) that change for the next placement, with
    their new value. Only a typed name counts: one that is not the genie's default
    (``defaults``) nor picked from a list (``chosen``). The number most of them hold goes ``by``
    higher in each that holds it, its width kept (P201_RUN and P-201 -> P202_RUN and P-202);
    a value with other numbers only stays. A dotted name counts on its last number only."""
    low = {str(k).lower(): str(v or "") for k, v in defaults.items()}
    picked = {str(k).lower() for k in chosen}
    names = {
        k: str(v)
        for k, v in values.items()
        if str(k).lower() not in picked
        and str(v or "") != low.get(str(k).lower(), "")
        and _is_name(str(v or ""))
    }
    held = {k: [int(n) for n in _NUMBER.findall(v)] for k, v in names.items()}
    held = {k: ns[-1:] if "." in names[k] else ns for k, ns in held.items() if ns}
    if not held:
        return {}
    # (a tie: the number that ends the most values, then the first value's last number)
    order = [n for ns in held.values() for n in reversed(ns)]
    step = max(
        dict.fromkeys(order),
        key=lambda n: (sum(n in ns for ns in held.values()), sum(ns[-1] == n for ns in held.values())),
    )
    out = {}
    for k, ns in held.items():
        if step not in ns:
            continue
        m = [m for m in _NUMBER.finditer(names[k]) if int(m.group()) == step][-1]
        out[k] = names[k][: m.start()] + str(step + by).zfill(len(m.group())) + names[k][m.end() :]
    return out


def series_values(
    first: Mapping, count: int, step: int, defaults: Mapping, chosen: Iterable[str] = ()
) -> List[Dict[str, str]]:
    """The values of ``count`` copies: ``first``, then each ``step`` numbers on. With nothing
    typed to count, the genie's own defaults do: a series asks for it."""
    counted = defaults if stepped_values(first, defaults, chosen) else {}
    return [{**first, **stepped_values(first, counted, chosen, step * k)} for k in range(count)]
