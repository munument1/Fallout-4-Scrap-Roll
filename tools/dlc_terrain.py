"""Read-only, in-memory placement surveys for the two expansion boards.

All world and region identifiers refer to the on-disk masters, before load
order remapping. XY, elevations and water levels use the same native units as
commonwealth_terrain. Both stages share one transform derived from the playable
border. No terrain grids or game records are written by this module.
"""
from __future__ import annotations

import math
import os
from pathlib import Path
import struct
from typing import NamedTuple

import commonwealth_terrain as base


class Source(NamedTuple):
    plugin: str
    world: int
    border: str


REGIONS = {
    "Harbor": Source("DLCCoast.esm", 0x01000B0F, "DLC03BorderRegion"),
    "Nuka": Source("DLCNukaWorld.esm", 0x0100290F, "DLC04NukaBorderDUPLICATE000"),
}
REGION_TAG = int.from_bytes(b"REGN", "little")
HALF_SPAN = 12000.


def _source(region):
    if region not in REGIONS:
        raise ValueError(f"Expected Harbor or Nuka, got {region!r}")
    return REGIONS[region]


def _polygons(record, source):
    """Keep only the named border in the requested exterior world."""
    fields = list(base._fields(record))
    name = next((bytes(v).split(b"\0", 1)[0] for k, v in fields if k == b"EDID"), None)
    world = next((int.from_bytes(v, "little") for k, v in fields if k == b"WNAM"), None)
    if name != source.border.encode("ascii") or world != source.world:
        return ()
    loops = []
    for tag, raw in fields:
        if tag != b"RPLD":
            continue
        if len(raw) % 8 or len(raw) < 24:
            raise ValueError("Invalid playable border polygon")
        loop = tuple(struct.iter_unpack("<ff", raw))
        if not all(math.isfinite(v) for p in loop for v in p):
            raise ValueError("Nonfinite playable border vertex")
        if loop[0] == loop[-1]:
            loop = loop[:-1]
        area = sum(a*d-b*c for (a,b),(c,d) in zip(loop, loop[1:]+loop[:1]))
        if not area:
            raise ValueError("Degenerate playable border polygon")
        loops.append(loop)
    return tuple(loops)


def _world(f, source):
    """Find the default elevations, enclosing cell group and playable rings."""
    end = f.seek(0, os.SEEK_END)
    f.seek(0)
    defaults = span = None
    loops = []
    for tag, _, label, kind, stop in base._entries(f, end):
        if tag != b"GRUP" or kind or label not in (base.WORLD_TAG, REGION_TAG):
            continue
        for sig, size, flags, number, limit in base._entries(f, stop):
            if label == REGION_TAG:
                if sig == b"REGN" and not flags & 0x20:
                    loops.extend(_polygons(base._payload(f, size, flags), source))
            elif sig == b"WRLD" and number == source.world and not flags & 0x20:
                for key, raw in base._fields(base._payload(f, size, flags)):
                    if key == b"DNAM":
                        if len(raw) < 8:
                            raise ValueError("Invalid worldspace default levels")
                        defaults = struct.unpack_from("<ff", raw)
                        break
            elif sig == b"GRUP" and number == 1 and flags == source.world:
                span = (f.tell(), limit)
    if not span or not defaults or not all(map(math.isfinite, defaults)):
        raise ValueError(f"Missing exterior terrain or default levels in {source.plugin}")
    if not loops:
        raise ValueError(f"Missing {source.border} in {source.plugin}")
    f.seek(span[0])
    return span[1], defaults, tuple(loops)


class Survey(base.Survey):
    """A coarse surface sampler and stable, uncropped board transform."""

    def __init__(self, region, tiles, defaults, borders):
        self.region = region
        self.world = _source(region).world
        self.default_land = defaults[0]
        self.borders = borders
        if not tiles:
            raise ValueError(f"No sampled exterior cells in {region}")
        super().__init__(tiles, defaults[1])
        xs, ys = zip(*(p for ring in borders for p in ring))
        west, south, east, north = min(xs), min(ys), max(xs), max(ys)
        self.border_bounds = (west, south, east, north)
        self.center = ((west + east) / 2, (south + north) / 2)
        self.scale = 2 * HALF_SPAN / max(east - west, north - south)

    def contains(self, x, y):
        """True in any playable polygon, including its boundary."""
        w, s, e, n = self.border_bounds
        if not (w <= x <= e and s <= y <= n):
            return False
        for ring in self.borders:
            inside = False
            a, b = ring[-1]
            for c, d in ring:
                if (min(a, c) <= x <= max(a, c) and min(b, d) <= y <= max(b, d)
                        and abs((x-a)*(d-b) - (y-b)*(c-a)) < 1.e-7):
                    return True
                if (b > y) != (d > y) and x < a + (y-b)*(c-a)/(d-b):
                    inside = not inside
                a, b = c, d
            if inside:
                return True
        return False

    def reference(self):
        ref = super().reference()
        ref["worldspace"] = f"0x{self.world:08X}"
        ref["border_bounds"] = self.border_bounds
        return ref


def load(region, data=None, *, bounds=None):
    """Sample local CELL/LAND records. Optional native XY bounds trim only the grid."""
    source = _source(region)
    clip = None
    if bounds is not None:
        west, south, east, north = bounds
        if not (west < east and south < north and all(map(math.isfinite, bounds))):
            raise ValueError("Expected a finite, nonempty west/south/east/north extent")
        clip = (math.floor(west/base.CELL), math.floor(south/base.CELL),
                math.ceil(east/base.CELL), math.ceil(north/base.CELL))
    folder = Path(data if data is not None else os.environ.get("FALLOUT4_DATA", base.DEFAULT_DATA))
    tiles, pending = {}, {}
    with (folder / source.plugin).open("rb", buffering=128*1024) as f:
        end, defaults, borders = _world(f, source)
        for kind, number, record in base._terrain(f, end, clip, pending):
            if kind == b"CELL":
                meta = base._metadata(record)
                if meta is not None:
                    x, y = meta[0]
                    if clip is None or (clip[0] <= x < clip[2] and clip[1] <= y < clip[3]):
                        pending[number] = meta
                continue
            meta = pending.pop(number, None)
            if meta is None:
                continue
            coords, flags, level = meta
            for tag, raw in base._fields(record):
                if tag == b"VHGT":
                    tiles[coords] = base._Tile(base._water(flags, level, defaults[1]),
                                               base._heights(raw))
                    break
    return Survey(region, tiles, defaults, borders)
