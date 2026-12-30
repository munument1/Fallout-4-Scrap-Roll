"""Resolve installed Commonwealth terrain references for Scrap Roll.

Only the BA2 header and filename table are visited. There is no DDS or BGSM
reader here. The master supplies texture links and a coarse estimate of land
paint coverage. No installed resources or generated lookup files are bundled.

    native = load(bounds=window)
    d, n, s = native.tiles["grass"]
    key = native.lod_at(x, y)
    if key is not None:
        diffuse, model_space_normal, _ = native.lod[key]
        u, v = native.lod_uv(key, x, y)

Paths are relative to Textures, with forward slashes and archive case.
The terrain LOD normals have the _msn suffix. They are not tangent-space
normal maps. The object atlas uses its own mesh UVs, not terrain coordinates.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import math
import re
from struct import Struct

import commonwealth_survey as scene
import commonwealth_terrain as terrain


_BA2 = Struct("<4sI4sIQ")
_LENGTH = Struct("<H")
_LAYER = Struct("<IBBH")
_TEXTURES = re.compile(r"fallout4 - textures(?:[1-9]\d*|patch)\.ba2", re.I)
_LOD = re.compile(r"terrain/commonwealth/commonwealth\.(\d+)\.(-?\d+)\.(-?\d+)\.dds")
_OBJECTS = "terrain/commonwealth/objects/commonwealth.objects"
_QUARTER = terrain.CELL // 2

# A small palette limits the number of separate material draws. Each label
# names a representative surface, not an assertion of the original blending.
_PALETTE = {
    "rubble": "ground/rubblerock01",
    "brick": "ground/craterdebrisbrickred",
    "asphalt": "roads/asphalt01",
    "dirt": "ground/dirtgravel01",
    "grass": "ground/driedgrass01",
    "scrub": "ground/nf_scrubgrass",
    "forest": "ground/forestfloor01",
    "sand": "ground/coastsanddry01",
    "shore": "ground/coastwetrocksand01",
    "mud": "ground/marshmudfloor01",
    "granite": "rocks/commonwealthrockslab01",
    "ash": "ground/glowingsearubble01",
}


def _names(archive):
    """Seek directly from the fixed header to the BA2 name index."""
    with archive.open("rb", buffering=0) as f:
        header = f.read(_BA2.size)
        if len(header) != _BA2.size:
            raise ValueError("Truncated BA2 header")
        magic, version, kind, count, offset = _BA2.unpack(header)
        if magic != b"BTDX" or kind != b"DX10" or version not in (1, 7, 8):
            raise ValueError("Unexpected texture archive header")
        end = f.seek(0, 2)
        if not _BA2.size <= offset <= end - count*2:
            raise ValueError("Invalid BA2 name table offset")
        f.seek(offset)
        for _ in range(count):
            raw = f.read(2)
            if len(raw) != 2:
                raise ValueError("Truncated BA2 name length")
            size, = _LENGTH.unpack(raw)
            if not 0 < size <= 2048:
                raise ValueError("Invalid BA2 name length")
            raw = f.read(size)
            if len(raw) != size:
                raise ValueError("Truncated BA2 name")
            path = raw.decode("ascii", "replace").replace("\\", "/")
            prefix, _, relative = path.partition("/")
            if prefix.casefold() != "textures" or not relative.lower().endswith(".dds"):
                continue
            if any(s in ("", ".", "..") for s in relative.split("/")) or ":" in relative:
                continue
            if relative.lower().startswith(("landscape/", "terrain/commonwealth/")):
                yield relative


def _index(folder):
    names = {}
    for archive in sorted(folder.iterdir()):
        if _TEXTURES.fullmatch(archive.name) and archive.is_file():
            for relative in _names(archive):
                names[relative.casefold()] = relative
    if not names:
        raise FileNotFoundError("The installed texture archives have no terrain filename index")
    return names


def _paths(names, stem, suffixes):
    return tuple(names.get(stem + suffix + ".dds", "") for suffix in suffixes)


def _atlases(names):
    lod = {}
    for path in names:
        m = _LOD.fullmatch(path)
        if m:
            level, x, y = map(int, m.groups())
            if level > 0 and x % level == y % level == 0:
                lod[level, x, y] = _paths(names, path[:-4], ("", "_msn", "_s"))
    return lod, _paths(names, _OBJECTS, ("", "_n", "_s"))


def _family(path):
    """Group related paint labels into the same twelve draw materials."""
    name = path.rsplit("/", 1)[-1]
    if "prewar" in name or "mirelurk" in name:
        return None
    for key, terms in (
        ("ash", ("glowingsea",)),
        ("brick", ("brick", "diamondrubble")),
        ("asphalt", ("asphalt", "cobblestone", "swland")),
        ("granite", ("riverbedrock", "cliff", "quarry", "rockslab")),
        ("rubble", ("rubble", "rubdense", "debris")),
        ("shore", ("coastwet", "sandwet", "oceanfloor")),
        ("sand", ("coastsand", "grasssand")),
        ("mud", ("mud", "marsh", "silt")),
        ("scrub", ("scrub", "rootseroded")),
        ("grass", ("grass",)),
        ("forest", ("forestfloor", "leaves")),
        ("dirt", ("dirt", "gravel", "commonwealthdefault")),
    ):
        if any(term in name for term in terms):
            return key
    return None


def _links(f, names):
    directory = scene._directory(f)

    def records(tag, fields):
        start, stop = directory[tag]
        f.seek(start)
        while f.tell() < stop:
            sig, size, flags, number, end = scene._span(f, stop)
            if sig == tag and not flags & scene.DELETED:
                yield number, scene._fields(scene._payload(f, size, flags), fields)
            f.seek(end)

    def relative(raw):
        return scene._text(raw).replace("\\", "/").casefold().removeprefix("textures/")

    direct, families = {}, {}
    for number, data in records(b"TXST", {b"TX00", b"TX01", b"TX07", b"MNAM"}):
        diffuse, normal, specular = (relative(data.get(k, b"")) for k in (b"TX00", b"TX01", b"TX07"))
        # Material-only sets contribute a family hint. Never open the material
        # or assume its underlying textures match its filename.
        families[number] = _family(diffuse or relative(data.get(b"MNAM", b"")))
        if diffuse in names and normal in names and specular in names:
            direct[diffuse] = names[diffuse], names[normal], names[specular]
    tiles = {}
    for key, suffix in _PALETTE.items():
        stem = "landscape/" + suffix
        paths = direct.get(stem+"_d.dds") or _paths(names, stem, ("_d", "_n", "_s"))
        if all(paths):
            tiles[key] = paths
    if not tiles:
        raise ValueError("No complete landscape diffuse, normal and specular sets found")
    lookup = {}
    for number, data in records(b"LTEX", {b"TNAM"}):
        if len(data.get(b"TNAM", b"")) == 4:
            family = families.get(scene._word(data[b"TNAM"]))
            if family in tiles:
                lookup[number] = family
    return tiles, lookup


def _clip(bounds, step):
    if bounds is None:
        return None
    w, s, e, n = bounds
    if not (w < e and s < n and all(math.isfinite(v) for v in bounds)):
        raise ValueError("Expected a finite, nonempty native XY rectangle")
    return math.floor(w/step), math.floor(s/step), math.ceil(e/step), math.ceil(n/step)


def _inside(box, x, y):
    return box is None or (box[0] <= x < box[2] and box[1] <= y < box[3])


def _paint(record, lookup):
    """Estimate one family per quadrant from identifiers and field lengths.

    Each quarter has 17 by 17 paint positions. Base paint gets half a grid
    of votes, so a tiny scatter of overlay points cannot replace it. VTXT
    lengths count the affected positions, without reading individual weights.
    """
    votes = [Counter() for _ in range(4)]
    layer = None
    for tag, value in terrain._fields(record):
        if tag in (b"BTXT", b"ATXT"):
            if len(value) != _LAYER.size:
                raise ValueError("Unexpected landscape layer metadata")
            number, quarter, _, _ = _LAYER.unpack(value)
            if quarter >= 4:
                raise ValueError("Invalid landscape quadrant")
            key = lookup.get(number)
            if tag == b"BTXT" and key:
                votes[quarter][key] += 145
            layer = (quarter, key) if tag == b"ATXT" and key else None
        elif tag == b"VTXT" and layer is not None:
            quarter, key = layer
            if len(value):
                votes[quarter][key] += min(289, len(value)//8)
            layer = None
    for quarter, counts in enumerate(votes):
        if counts:
            yield quarter, counts.most_common(1)[0][0]


def _regions(f, lookup, bounds):
    cells = _clip(bounds, terrain.CELL)
    quarters = _clip(bounds, _QUARTER)
    stop, _ = terrain._world(f)
    pending, regions = {}, {}
    for tag, number, record in terrain._terrain(f, stop, cells, pending):
        if tag == b"CELL":
            meta = terrain._metadata(record)
            if meta and _inside(cells, *meta[0]):
                pending[number] = meta[0]
        else:
            coords = pending.pop(number, None)
            if coords is None:
                continue
            for q, family in _paint(record, lookup):
                # SW, SE, NW, NE in native east and north axes.
                x, y = 2*coords[0]+(q & 1), 2*coords[1]+(q >> 1)
                if _inside(quarters, x, y):
                    regions[x, y] = family
    return regions


@dataclass(slots=True)
class Catalog:
    tiles: dict
    lod: dict
    objects: tuple
    _regions: dict
    levels: tuple

    def dominant(self, x, y):
        """Return the estimated quarter-cell family or None for unknown land."""
        return self._regions.get((math.floor(x/_QUARTER), math.floor(y/_QUARTER)))

    def distribution(self, bounds=None):
        """Count classified quarter-cells intersecting the given native extent."""
        box = _clip(bounds, _QUARTER)
        return Counter(value for (x, y), value in self._regions.items() if _inside(box, x, y))

    def lod_at(self, x, y, *, min_level=1):
        """Find the finest available tile key at XY, with half-open east/north."""
        for level in self.levels:
            if level < min_level:
                continue
            span = terrain.CELL*level
            key = level, math.floor(x/span)*level, math.floor(y/span)*level
            if key in self.lod:
                return key
        return None

    def lod_uv(self, key, x, y):
        """Project onto a chosen north-up tile, taking its southwest origin.

        Keep a primitive on one key, splitting at tile boundaries as needed.
        Exact east and north vertices then land at u=1 and v=0. The north-up
        convention is a projection assumption, not an inspection of DDS pixels.
        """
        if key not in self.lod:
            raise KeyError(key)
        level, ix, iy = key
        span = level*terrain.CELL
        return (x-ix*terrain.CELL)/span, 1.-(y-iy*terrain.CELL)/span


def load(data=None, *, bounds=None):
    """Read the installed master and texture indexes with no cache writes.

    Pass the Data directory or set FALLOUT4_DATA. Optional native XY bounds
    limit LAND sampling to intersecting quarters. LOD lookup remains global.
    """
    _clip(bounds, terrain.CELL)
    source = scene.resolve_source(data)
    names = _index(source.parent)
    lod, objects = _atlases(names)
    with source.open("rb") as f:
        tiles, lookup = _links(f, names)
        regions = _regions(f, lookup, bounds)
    return Catalog(tiles, lod, objects, regions, tuple(sorted({key[0] for key in lod})))
