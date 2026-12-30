# SPDX-License-Identifier: GPL-3.0-only
"""Local index of winning actor placements for candidate searches.

Use placements(catalog.sources(roots, plugins)) followed by index(rows).
References, actor bases, worlds and cells use (owner filename, local ID).
Coordinates describe authored placements. Actors can move or spawn elsewhere,
so a live lookup still needs discovery outside the indexed candidates.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from math import floor, isfinite
from struct import Struct
from typing import Iterable

from . import catalog


Form = tuple[str, int]
Bucket = tuple[Form, int, int]
STEP = 4096
_POSITION = Struct("<3f")


@dataclass(frozen=True, slots=True)
class Placement:
    ref: Form
    base: Form
    world: Form | None
    cell: Form
    x: float
    y: float
    z: float
    persistent: bool


@dataclass(slots=True)
class Zones:
    exterior: dict[Bucket, tuple[Form, ...]]
    interior: dict[Form, tuple[Form, ...]]

    def lookup(self, world: Form | None, cell: Form, x: float, y: float) -> tuple[Form, ...]:
        """Pass world=None for an interior. Exterior parent cell IDs are ignored."""
        if world is None:
            return self.interior.get(cell, ())
        return self.exterior.get((world, floor(x / STEP), floor(y / STEP)), ())


def _records(source: catalog.Source):
    """Read zone headers and ACHR payloads, skipping unrelated records."""
    with source.file.open("rb", buffering=256 * 1024) as stream:
        def visit(start, stop, depth=0, world=0, cell=0, persistent=False):
            if depth > 20:
                raise catalog.CatalogError(f"{source.name} has deeply nested groups")
            p = start
            while p < stop:
                stream.seek(p)
                header = stream.read(24)
                if len(header) != 24:
                    raise catalog.CatalogError(f"{source.name} has a short header at {p}")
                tag, size, label, code = catalog.HEADER.unpack_from(header)
                end = p + size + (0 if tag == b"GRUP" else 24)
                if not p + 24 <= end <= stop:
                    raise catalog.CatalogError(f"{source.name} has a malformed record at {p}")
                if tag == b"GRUP":
                    if depth or catalog.U.pack(label) in (b"WRLD", b"CELL"):
                        # World children, cell children, persistent children.
                        yield from visit(p + 24, end, depth + 1, label if code == 1 else world,
                                         label if code == 6 else cell, persistent or code == 8)
                elif tag == b"WRLD" or (tag == b"CELL" and not world):
                    yield tag, code, not (label & 0x20)
                elif tag == b"ACHR":
                    flags, ref = label, code
                    if size > catalog.MAX_RECORD:
                        raise catalog.CatalogError(f"{source.name} has an oversized ACHR at {p}")
                    if flags & 0x20 or not cell:
                        yield tag, ref, None
                    else:
                        raw = stream.read(size)
                        if len(raw) != size:
                            raise catalog.CatalogError(f"{source.name} has a short ACHR at {p}")
                        data = dict(catalog.entries(catalog._decode(raw, 0, size, flags)))
                        if len(data.get(b"NAME", b"")) != 4 or len(data.get(b"DATA", b"")) != 24:
                            raise catalog.CatalogError(f"{source.name} has an incomplete ACHR at {p}")
                        base, = catalog.U.unpack(data[b"NAME"])
                        xyz = _POSITION.unpack_from(data[b"DATA"])
                        if not base or not all(map(isfinite, xyz)):
                            raise catalog.CatalogError(f"{source.name} has an invalid ACHR at {p}")
                        yield tag, ref, (base, world, cell, *xyz, persistent or bool(flags & 0x400))
                p = end

        yield from visit(source.start, source.file.stat().st_size)


def placements(inputs: Iterable[catalog.Source]) -> tuple[Placement, ...]:
    """Resolve overrides in load order before assigning positions to zones.

    Initially disabled and dead actors remain eligible. An override into a
    missing location or an unselected master retires the previous position.
    """
    files = tuple(inputs)
    selected = {src.name.casefold(): src.name for src in files}
    winners = {}
    locations = {b"WRLD": set(), b"CELL": set()}
    for src in files:
        def resolve(raw):
            owner, local = src.resolve(raw)
            if not local or owner.casefold() not in selected:
                return None
            return selected[owner.casefold()], local

        for tag, raw, row in _records(src):
            ref = resolve(raw)
            if ref is None:
                continue
            if tag in locations:
                if row:
                    locations[tag].add(ref)
                else:
                    locations[tag].discard(ref)
                continue
            winners.pop(ref, None)
            if row is None:
                continue
            base, world, cell, x, y, z, persistent = row
            actor, parent = resolve(base), resolve(cell)
            space = resolve(world) if world else None
            if actor and parent and (not world or space):
                winners[ref] = Placement(ref, actor, space, parent, x, y, z, persistent)
    return tuple(p for _, p in sorted(winners.items())
                 if (p.world in locations[b"WRLD"] if p.world else p.cell in locations[b"CELL"]))


def index(rows: Iterable[Placement]) -> Zones:
    """Build exact interior lists and 3×3 exterior unions, including empty neighbors."""
    inside = defaultdict(set)
    outside = defaultdict(set)
    for actor in rows:
        if actor.world is None:
            inside[actor.cell].add(actor.base)
            continue
        # A persistent reference can be stored in a world-wide parent cell.
        # Its DATA coordinates locate the actual bucket, including west/south.
        ix, iy = floor(actor.x / STEP), floor(actor.y / STEP)
        for x in range(ix - 1, ix + 2):
            for y in range(iy - 1, iy + 2):
                outside[actor.world, x, y].add(actor.base)

    def freeze(table):
        return {key: tuple(sorted(table[key])) for key in sorted(table)}

    return Zones(freeze(outside), freeze(inside))


def layout(inputs, bases):
    """Encode locations as ordered owner IDs and memberships as indices into bases."""
    files = tuple(inputs)
    rank = {src.name: i for i, src in enumerate(files)}
    member = {(r["plugin"], r["form_id"]): i for i, r in enumerate(bases)}
    zones = index(p for p in placements(files) if p.base in member)
    exterior = {k: v for k, v in zones.exterior.items()
                if -128 <= k[1] <= 127 and -128 <= k[2] <= 127}

    def order(form):
        return rank[form[0]], form[1]

    def members(forms):
        return [member[f] for f in sorted(forms, key=order)]

    def identities(forms):
        return [{"plugin": owner, "form_id": fid} for owner, fid in forms]

    worlds = sorted({w for w, _, _ in exterior}, key=order)
    cells = sorted(zones.interior, key=order)
    if len(worlds) > 254 or len(cells) > 0xF000:
        raise catalog.CatalogError("Actor world or cell tables exceed the available FormID ranges")
    number = {w: i for i, w in enumerate(worlds)}
    tables = {
        "step": STEP,
        "interiors": [members(zones.interior[cell]) for cell in cells],
        "exteriors": sorted([number[w], x, y, members(values)] for (w,x,y), values in exterior.items()),
    }
    return identities(worlds), identities(cells), tables
