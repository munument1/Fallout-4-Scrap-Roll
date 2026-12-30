# SPDX-License-Identifier: GPL-3.0-only
"""Generate an exact Commonwealth lookup for temporary movable props.

The reviewed rows in street_ids.json contain a base ID, a kind and sorted
placed IDs from Fallout4.esm. The screen required plain temporary MSTT
placements and a matching Atlas visual. It excluded flags on placements,
base scripts, ownership, linked records, overrides, XCRI/XPRI membership
and detected incoming links or script constants across official files.

Only base IDs go into the search FormList. A match still needs live checks
for identity, eligibility and contact. Kind 2 additionally requires an
intact vehicle with no damage stage. No match grants permission to delete
an original object.
"""
import json
from pathlib import Path


_SOURCE = Path(__file__).with_name("street_ids.json")


def _rows():
    rows = json.loads(_SOURCE.read_text(encoding="ascii"))
    if not isinstance(rows, list):
        raise ValueError("Expected a list of street prop groups")
    counts = {1: 0, 2: 0}
    seen = set()
    previous = 0
    for base, kind, refs in rows:
        if type(base) is not int or not previous < base < 0x1000000:
            raise ValueError("Street bases must be sorted Fallout4.esm IDs")
        if type(kind) is not int or kind not in counts or not isinstance(refs, list) or not refs:
            raise ValueError(f"Invalid street prop group {base:06X}")
        previous = base
        last = 0
        for ref in refs:
            if type(ref) is not int or not last < ref < 0x1000000 or ref in seen:
                raise ValueError(f"Invalid or duplicate street reference in {base:06X}")
            last = ref
            seen.add(ref)
        counts[kind] += len(refs)
    if len(rows) != 62 or counts != {1: 2671, 2: 491} or any(row[0] in seen for row in rows):
        raise ValueError("Street IDs do not match the reviewed prop and vehicle counts")
    return rows


def bases() -> list[int]:
    """Return only the sorted native base IDs for the search FormList."""
    return [row[0] for row in _rows()]


def _runs(refs):
    # Adjacent references can share a comparison only within one base.
    lo = hi = refs[0]
    for ref in refs[1:]:
        if ref != hi + 1:
            yield lo, hi
            lo = ref
        hi = ref
    yield lo, hi


def _branch(lines, rows, variable, leaf_size, emit_leaf, indent=" "):
    # Every leaf returns, so the right half needs no extra nesting.
    if len(rows) <= leaf_size:
        emit_leaf(lines, rows, indent)
        return
    mid = len(rows) // 2
    lines.append(f"{indent}If {variable} < 0x{rows[mid][0]:06X}")
    _branch(lines, rows[:mid], variable, leaf_size, emit_leaf, indent + " ")
    lines.append(indent + "EndIf")
    _branch(lines, rows[mid:], variable, leaf_size, emit_leaf, indent)


def lookup() -> str:
    """Emit global Papyrus functions for ScrapRollData without VM arrays."""
    lines = ["Int Function StreetKind(Int refId, Int baseId) Global"]
    helpers = []
    groups = _rows()
    # Each interior base leaf covers [base, next_base). If these IDs are
    # consecutive, the parent branches have already proved exact equality.
    exact = {a[0] for a, b in zip(groups[1:], groups[2:]) if a[0] + 1 == b[0]}

    def emit_base(body, rows, indent):
        base, kind, refs = rows[0]
        if base not in exact:
            body.extend((f"{indent}If baseId != 0x{base:06X}", indent + " Return 0", indent + "EndIf"))

        def emit_refs(dest, runs, pad):
            tests = [f"refId == 0x{lo:06X}" if lo == hi
                     else f"(refId >= 0x{lo:06X} && refId <= 0x{hi:06X})"
                     for lo, hi in runs]
            dest.extend((pad + "If " + " || ".join(tests), f"{pad} Return {kind}",
                         pad + "EndIf", pad + "Return 0"))

        # Bound the longest branch offsets and instruction count per function.
        runs = list(_runs(refs))
        if len(runs) > 64:
            name = f"StreetRefs{base:06X}"
            body.append(f"{indent}Return {name}(refId)")
            helpers.extend(("", f"Int Function {name}(Int refId) Global"))
            _branch(helpers, runs, "refId", 4, emit_refs)
            helpers.append("EndFunction")
        else:
            _branch(body, runs, "refId", 4, emit_refs, indent)

    _branch(lines, groups, "baseId", 1, emit_base)
    return "\n".join([*lines, "EndFunction", *helpers, ""])
