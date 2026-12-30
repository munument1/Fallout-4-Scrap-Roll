"""Development survey for Scrap Roll's original Commonwealth illustration.

Coordinates use Fallout4.esm worldspace 0x3C, X east, Y north and Z up.
The reader visits the world water datum, exterior cell water metadata and
landscape heights only. Each 4096-unit cell is reduced to eight intervals per
axis. The coarse lattice lives in memory. Only rough water outlines are saved.
Bridges, buildings, rocks, water meshes and collision are outside this survey.

Example for a small central planning window:
    survey = load(bounds=(-32768, -32768, 32768, 32768))
    point = survey.sample(12706, -17196)
    if point is not None:
        print(point.height, point.water, point.wet, point.surface)
"""
from __future__ import annotations

import argparse
from array import array
import json
import math
import os
from pathlib import Path
import struct
from typing import NamedTuple
import zlib


WORLD = 0x3C
CELL = 4096
STEP = 512
DIV = CELL // STEP
WIDTH = DIV + 1
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data")
HEADER = struct.Struct("<4sIII8x")
SUB = struct.Struct("<4sH")
WORLD_TAG = int.from_bytes(b"WRLD", "little")
LIMIT = 4 << 20


class Sample(NamedTuple):
    height: float
    water: float | None

    @property
    def wet(self):
        return self.water is not None and self.water > self.height

    @property
    def surface(self):
        return self.water if self.wet else self.height


class _Tile(NamedTuple):
    water: float | None
    heights: array


def _fields(data):
    """Iterate bounded subrecords, including extended XXXX sizes."""
    data = memoryview(data)
    p = 0
    extended = None
    while p < len(data):
        if p + SUB.size > len(data):
            raise ValueError("Truncated terrain field")
        tag, size = SUB.unpack_from(data, p)
        p += SUB.size
        if tag == b"XXXX":
            if extended is not None or size != 4 or p + size > len(data):
                raise ValueError("Invalid extended terrain field")
            extended = struct.unpack_from("<I", data, p)[0]
            p += 4
            continue
        if extended is not None:
            size, extended = extended, None
        if p + size > len(data):
            raise ValueError("Terrain field exceeds its record")
        yield tag, data[p:p + size]
        p += size
    if extended is not None:
        raise ValueError("Missing extended terrain field")


def _payload(f, size, flags):
    if size > LIMIT:
        raise ValueError("Unexpectedly large terrain record")
    data = f.read(size)
    if len(data) != size:
        raise ValueError("Truncated terrain record")
    if flags & 0x40000:
        if len(data) < 4:
            raise ValueError("Truncated compressed terrain record")
        expected, = struct.unpack_from("<I", data)
        if expected > LIMIT:
            raise ValueError("Unexpectedly large decompressed terrain record")
        stream = zlib.decompressobj()
        data = stream.decompress(data[4:], expected + 1)
        if not stream.eof or len(data) != expected:
            raise ValueError("Terrain record length mismatch")
    return data


def _entries(f, end):
    """Leave the file at the payload when yielding. Skip unneeded groups."""
    pos = f.tell()
    while pos < end:
        if end - pos < HEADER.size:
            raise ValueError("Truncated record header")
        f.seek(pos)
        tag, size, flags, number = HEADER.unpack(f.read(HEADER.size))
        if tag == b"GRUP":
            if size < HEADER.size:
                raise ValueError("Invalid terrain group")
            size -= HEADER.size
        pos += HEADER.size + size
        if pos > end:
            raise ValueError("Record extends beyond its containing group")
        yield tag, size, flags, number, pos


def _world(f):
    """Enter only the world group for the exterior Commonwealth."""
    end = f.seek(0, os.SEEK_END)
    f.seek(0)
    for tag, _, label, kind, stop in _entries(f, end):
        if tag != b"GRUP" or kind != 0 or label != WORLD_TAG:
            continue
        default = None
        for sig, size, flags, number, limit in _entries(f, stop):
            if sig == b"WRLD" and number == WORLD:
                for field, raw in _fields(_payload(f, size, flags)):
                    if field == b"DNAM":
                        default, = struct.unpack_from("<f", raw, 4)
                        break
            if sig == b"GRUP" and number == 1 and flags == WORLD:
                return limit, default
    raise ValueError("Commonwealth worldspace 0x3C missing from Fallout4.esm")


def _terrain(f, end, clip=None, pending=None, parent=None, depth=0):
    """Stream cells and their first LAND without reading placed references."""
    if depth > 6:
        raise ValueError("Unexpected nesting of exterior cell groups")
    for tag, size, flags, number, stop in _entries(f, end):
        if tag == b"GRUP":
            if number in (4, 5):
                if clip is not None:
                    # Group labels are signed block coordinates in YX order.
                    gy, gx = struct.unpack("<hh", flags.to_bytes(4, "little"))
                    side = 32 if number == 4 else 8
                    if ((gx + 1) * side <= clip[0] or gx * side >= clip[2] or
                            (gy + 1) * side <= clip[1] or gy * side >= clip[3]):
                        continue
                yield from _terrain(f, stop, clip, pending, None, depth + 1)
            elif number == 6 and (pending is None or flags in pending):
                yield from _terrain(f, stop, clip, pending, flags, depth + 1)
            elif number == 9 and parent is not None:
                yield from _terrain(f, stop, clip, pending, parent, depth + 1)
        elif tag == b"CELL" and not (flags & 0x20):
            yield tag, number, _payload(f, size, flags)
        elif tag == b"LAND" and parent is not None and not (flags & 0x20):
            yield tag, parent, _payload(f, size, flags)
            return


def _metadata(record):
    coords = None
    level = None
    flags = 0
    for tag, raw in _fields(record):
        if tag == b"XCLC":
            coords = struct.unpack_from("<ii", raw)
        elif tag == b"XCLW":
            level, = struct.unpack_from("<f", raw)
        elif tag == b"DATA":
            flags = int.from_bytes(raw, "little")
    if coords is not None and not (flags & 1):
        return coords, flags, level
    return None


def _heights(raw):
    """Integrate the first-column and per-row differences at coarse spacing."""
    if len(raw) != 1096:
        raise ValueError(f"Unexpected landscape height field size {len(raw)}")
    origin, = struct.unpack_from("<f", raw)
    if not math.isfinite(origin):
        raise ValueError("Nonfinite landscape elevation")
    deltas = raw[4:4 + 33 * 33].cast("b")
    stride = 32 // DIV
    heights = array("f")
    for y in range(33):
        start = y * 33
        origin += deltas[start]
        if y % stride:
            continue
        current = origin
        heights.append(8 * current)
        for i in range(start + 1, start + 33, stride):
            current += sum(deltas[i:i + stride])
            heights.append(8 * current)
    return heights


def _water(flags, level, default):
    if not flags & 2:
        return None
    # Some cells inherit the worldspace water plane via an extreme sentinel.
    if level is None or not math.isfinite(level) or abs(level) >= 1.0e8:
        if default is None or not math.isfinite(default):
            raise ValueError("Missing Commonwealth default water level")
        return default
    return level


def _bounds(keys):
    if not keys:
        return None
    xs, ys = zip(*keys)
    return min(xs) * CELL, min(ys) * CELL, (max(xs) + 1) * CELL, (max(ys) + 1) * CELL


class Survey:
    """Reusable coarse worldspace survey. Unknown cells return None."""

    def __init__(self, tiles, default_water):
        if not tiles:
            raise ValueError("No Commonwealth exterior terrain cells found")
        self._tiles = tiles
        self.default_water = default_water
        self.bounds = _bounds(tiles)
        self.dry_bounds = _bounds([key for key, tile in tiles.items()
                                   if tile.water is None or max(tile.heights) >= tile.water])
        self.cell_count = len(tiles)

    def sample(self, x, y):
        """Bilinear ground height and the cell water plane, in game units."""
        cx, cy = math.floor(x / CELL), math.floor(y / CELL)
        tile = self._tiles.get((cx, cy))
        if tile is None:
            return None
        u = (x - cx * CELL) / STEP
        v = (y - cy * CELL) / STEP
        ix, iy = min(DIV - 1, int(u)), min(DIV - 1, int(v))
        u -= ix
        v -= iy
        k = iy * WIDTH + ix
        h = tile.heights
        south = h[k] + u * (h[k + 1] - h[k])
        north = h[k + WIDTH] + u * (h[k + WIDTH + 1] - h[k + WIDTH])
        return Sample(south + v * (north - south), tile.water)

    def height(self, x, y):
        point = self.sample(x, y)
        return None if point is None else point.height

    def wet(self, x, y):
        point = self.sample(x, y)
        return None if point is None else point.wet

    def _rows(self):
        """Scan signed water depths at coarse square centres, two rows at a time."""
        groups = {}
        for (cx, cy), tile in self._tiles.items():
            groups.setdefault(cy, []).append((cx, tile))
        for cy in sorted(groups):
            for j in range(DIV):
                row = {}
                for cx, tile in groups[cy]:
                    start = cx * CELL + STEP // 2
                    if tile.water is None:
                        row.update((start + i * STEP, 128.0) for i in range(DIV))
                        continue
                    h = tile.heights
                    for i in range(DIV):
                        k = j * WIDTH + i
                        mean = (h[k] + h[k + 1] + h[k + WIDTH] + h[k + WIDTH + 1]) * 0.25
                        row[start + i * STEP] = mean - tile.water
                yield cy * CELL + j * STEP + STEP // 2, row

    def shorelines(self):
        """Simplified polylines in XY. Closed loops repeat their first point."""
        graph = {}
        previous_y, south = None, {}
        for y, north in self._rows():
            if previous_y == y - STEP:
                for x, a in south.items():
                    b = south.get(x + STEP)
                    c = north.get(x + STEP)
                    d = north.get(x)
                    if None in (b, c, d) or (a < 0) == (b < 0) == (c < 0) == (d < 0):
                        continue
                    for p, q in _crossings(x, previous_y, a, b, c, d):
                        graph.setdefault(p, []).append(q)
                        graph.setdefault(q, []).append(p)
            previous_y, south = y, north
        return _trace(graph)

    def reference(self):
        """A planning aid with only rough outlines, no height grid or assets."""
        return {
            "worldspace": "0x3C",
            "units": "Game XY, east and north. Bounds exclude upper edges.",
            "bounds": self.bounds,
            "dry_bounds": self.dry_bounds,
            "sample_spacing": STEP,
            "shorelines": self.shorelines(),
        }


def _crossings(x, y, a, b, c, d):
    """March one square. Avoid creating edges along unsurveyed areas."""
    def shift(v, w):
        t = max(0.125, min(0.875, v / (v - w)))
        return round(t * 8) * (STEP // 8)

    edge = []
    if (a < 0) != (b < 0):
        edge.append((x + shift(a, b), y))
    if (b < 0) != (c < 0):
        edge.append((x + STEP, y + shift(b, c)))
    if (d < 0) != (c < 0):
        edge.append((x + shift(d, c), y + STEP))
    if (a < 0) != (d < 0):
        edge.append((x, y + shift(a, d)))
    if len(edge) == 2:
        yield edge[0], edge[1]
    elif len(edge) == 4:
        # Opposite corners are underwater. Use the centre to break the tie.
        if (a + b + c + d < 0) != (a < 0):
            edge = edge[1:] + edge[:1]
        yield edge[0], edge[1]
        yield edge[2], edge[3]


def _simplify(points):
    """Retain broad bends, round to a 256-unit grid and omit tiny ponds."""
    if len(points) < 5:
        return []
    first, last = 0, len(points) - 1
    closed = points[0] == points[-1]
    keep = {first, last}
    work = [(first, last)]
    while work:
        i, j = work.pop()
        x, y = points[i]
        dx, dy = points[j][0] - x, points[j][1] - y
        denom = dx * dx + dy * dy
        best = STEP * STEP
        split = None
        for k in range(i + 1, j):
            u, v = points[k][0] - x, points[k][1] - y
            t = max(0, min(1, (u * dx + v * dy) / denom)) if denom else 0
            dist = (u - t * dx)**2 + (v - t * dy)**2
            if dist > best:
                best, split = dist, k
        if split is not None:
            keep.add(split)
            work.extend(((i, split), (split, j)))
    result = []
    for k in sorted(keep):
        p = tuple(round(v / 256) * 256 for v in points[k])
        if not result or result[-1] != p:
            result.append(p)
    return result if len(result) >= (4 if closed else 2) else []


def _trace(graph):
    """Join open lines before rings. Each interpolated edge has degree 1 or 2."""
    paths = []
    for degree in (1, 2):
        for start in sorted(graph):
            if len(graph.get(start, ())) != degree:
                continue
            points = [start]
            while points[-1] in graph:
                choices = graph.pop(points[-1])
                if len(points) > 1:
                    choices.remove(points[-2])
                if not choices:
                    break
                points.append(min(choices))
            simplified = _simplify(points)
            if simplified:
                paths.append(simplified)
    return sorted(paths, key=lambda line: (-len(line), line[0]))


def load(data=None, *, bounds=None):
    """Read the master once. Pass a Data directory or use FALLOUT4_DATA.

    Optional bounds (west, south, east, north) in game units select intersecting
    cells. The returned bounds expand to the nearest cell edges. Upper edges are
    exclusive. Omit bounds to query the whole world, including distant terrain.
    """
    clip = None
    if bounds is not None:
        west, south, east, north = bounds
        if not (west < east and south < north and all(math.isfinite(v) for v in bounds)):
            raise ValueError("Expected a finite, nonempty west/south/east/north extent")
        clip = (math.floor(west / CELL), math.floor(south / CELL),
                math.ceil(east / CELL), math.ceil(north / CELL))
    folder = Path(data if data is not None else os.environ.get("FALLOUT4_DATA", DEFAULT_DATA))
    path = folder / "Fallout4.esm"
    pending = {}
    tiles = {}
    with path.open("rb", buffering=128 * 1024) as f:
        end, default = _world(f)
        for kind, number, record in _terrain(f, end, clip, pending):
            if kind == b"CELL":
                meta = _metadata(record)
                if meta is not None:
                    x, y = meta[0]
                    if clip is not None and not (clip[0] <= x < clip[2] and clip[1] <= y < clip[3]):
                        continue
                    pending[number] = meta
                continue
            meta = pending.pop(number, None)
            if meta is None:
                continue
            coords, flags, level = meta
            for tag, raw in _fields(record):
                if tag == b"VHGT":
                    tiles[coords] = _Tile(_water(flags, level, default), _heights(raw))
                    break
    return Survey(tiles, default)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Fallout 4 Data directory")
    parser.add_argument("--bounds", nargs=4, type=int, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    parser.add_argument("--out", type=Path, default=ROOT / "build/topography/shorelines.json")
    args = parser.parse_args()
    survey = load(args.data, bounds=args.bounds)
    reference = survey.reference()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(reference, separators=(",", ":")) + "\n", "utf-8")
    print(f"{survey.cell_count} terrain cells, {len(reference['shorelines'])} water outlines")
    print("Survey bounds", survey.bounds, "Dry cell bounds", survey.dry_bounds)
    print(args.out)


if __name__ == "__main__":
    main()
