"""Run python test/test_harbor_survey.py offline with Python 3.11 or newer.

The default suite builds a tiny, invented harbor in a temporary directory.
Add --local to also check an existing placement cache against the installed
master selected by FALLOUT4_DATA. The optional check only reads those files.
"""
from __future__ import annotations

import math
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import commonwealth_survey as scene
import commonwealth_terrain as land


# The invented IDs are four printable letters, including the world selector.
def number(label):
    return int.from_bytes(label, "little")


def field(tag, data):
    return pack("<4sH", tag, len(data)) + data


def record(tag, label, data, flags=0):
    if flags & scene.COMPRESSED:
        data = pack("<I", len(data)) + zlib.compress(data)
    return pack("<4sII4s8x", tag, len(data), flags, label) + data


def group(label, level, data):
    return pack("<4sI4sI8x", b"GRUP", len(data) + 24, label, level) + data


def catalog():
    def base(label, title, folder, box):
        data = (field(b"EDID", title + b"\0") + field(b"OBND", pack("<6h", *box))
                + field(b"MODL", folder + b"/invented.mesh\0"))
        return record(b"STAT", label, data)

    small = (-40, 10, -8, 260, 90, 72)
    large = (-300, -400, 0, 300, 400, 500)
    return group(b"STAT", 0, (
        base(b"SPAN", b"BridgeOfFoam", b"art", small)
        + base(b"HALL", b"CoralHall", b"architecture/warehouse", large)
        + base(b"FARX", b"CoralOutline", b"lod", large)
        + base(b"HIDE", b"InvisibleBridge", b"architecture", large)
        + base(b"TINY", b"BridgeOfDust", b"art", (0, 0, 0, 4, 8, 2))
    ))


def objects():
    def place(label, base, flags=0, scale=1.0, extra=b""):
        pose = pack("<6f", 311, 703, -23, 0, 0, math.pi / 2)
        data = (field(b"NAME", base) + field(b"DATA", pose)
                + field(b"XSCL", pack("<f", scale)) + extra)
        return record(b"REFR", label, data, flags)

    marker = field(b"XMRK", b"") + field(b"EDID", b"Copper Cove\0")
    return (place(b"DECK", b"SPAN", scene.COMPRESSED, 1.5, field(b"XESP", b"TIDE"))
            + place(b"COLD", b"HALL", scene.DISABLED)
            + place(b"FADE", b"FARX")
            + place(b"GONE", b"SPAN", scene.DELETED)
            + place(b"VOID", b"HIDE")
            + place(b"MOTE", b"TINY")
            + place(b"FLAT", b"SPAN", scale=0)
            + place(b"NANS", b"SPAN", scale=math.nan)
            + place(b"BOAT", b"NONE", extra=marker)
            + place(b"BUOY", b"NONE", scene.DISABLED, extra=marker))


def tile(label, x, y, elevation, *, water=True, level=None, refs=b""):
    """Encode a mathematical surface as signed row and column differences."""
    cell = field(b"XCLC", pack("<ii", x, y)) + field(b"DATA", bytes([2 if water else 0]))
    if level is not None:
        cell += field(b"XCLW", pack("<f", level))
    origin = elevation(0, 0) - 3
    deltas = []
    for j in range(33):
        previous = elevation(0, j - 1) if j else origin
        for i in range(33):
            current = elevation(i, j)
            deltas.append(current - previous)
            previous = current
    height = pack("<f1089b3x", origin, *deltas)
    # Use an extended field inside a compressed record to exercise both decoders.
    data = field(b"XXXX", pack("<I", len(height))) + field(b"VHGT", b"") + height
    terrain = record(b"LAND", label.lower(), data, scene.COMPRESSED)
    body = record(b"CELL", label, cell) + group(label, 6, group(label, 9, terrain + refs))
    return group(pack("<hh", y // 32, x // 32), 4,
                 group(pack("<hh", y // 8, x // 8), 5, body))


def harbor():
    # The reader also checks the world label against the name of the survey.
    name = scene.__name__.partition("_")[0].title().encode("ascii")
    world = field(b"EDID", name + b"\0") + field(b"DNAM", pack("<2f", -88, 64))
    cells = (tile(b"WEST", -1, 0, lambda i, j: 10 + 2*i - 3*j + i*j)
             + tile(b"PORT", 0, 0, lambda i, j: -5, water=False, level=257, refs=objects())
             + tile(b"BANK", 1, 0, lambda i, j: i - 10, level=48)
             + tile(b"ISLE", 2, 0, lambda i, j: 12 - abs(i-16) - abs(j-16), level=0)
             + tile(b"DEEP", 0, -1, lambda i, j: -2, level=math.inf))
    other = tile(b"SKIP", 0, 1, lambda i, j: 3)
    worlds = (record(b"WRLD", b"WAVE", world) + group(b"MOON", 1, other)
              + group(b"WAVE", 1, cells))
    return record(b"TES4", b"TEST", b"") + catalog() + group(b"WRLD", 0, worlds)


class Harbor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(cls.enterClassContext(TemporaryDirectory()))
        cls.enterClassContext(patch.multiple(scene, OUT=tmp, DB=tmp/"cache.sqlite3",
                                             COMMONWEALTH=number(b"WAVE")))
        cls.enterClassContext(patch.object(land, "WORLD", number(b"WAVE")))
        (tmp/"Fallout4.esm").write_bytes(harbor())
        cls.folder = tmp
        cls.scene = cls.enterClassContext(scene.load(tmp))
        cls.terrain = land.load(tmp)

    def test_exterior_selection(self):
        cells = {(c.grid_x, c.grid_y): c for c in self.scene.cells()}
        self.assertEqual(set(cells), {(-1, 0), (0, 0), (1, 0), (2, 0), (0, -1)})
        self.assertEqual(self.scene.meta["cell_bounds_inclusive"], [-1, -1, 2, 0])
        self.assertEqual(cells[1, 0].water, 48)
        self.assertIsNone(cells[0, -1].water)
        c = land.CELL
        self.assertEqual(self.terrain.cell_count, len(cells))
        self.assertEqual(self.terrain.bounds, (-c, -c, 3*c, c))
        self.assertEqual(self.terrain.dry_bounds, (-c, 0, 3*c, c))
        for xy in [(-1, -1), (0, c), (3*c, 0), (-c-1, 0)]:
            self.assertIsNone(self.terrain.sample(*xy))
            self.assertIsNone(self.terrain.wet(*xy))

    def test_placement_filters(self):
        def ids(*args, **kwargs):
            return [p.ref for p in self.scene.placements(*args, **kwargs)]

        self.assertEqual(ids(), [number(b"DECK")])
        self.assertEqual(ids(include_disabled=True), [number(b"COLD"), number(b"DECK")])
        self.assertEqual(ids(categories="proxy"), [number(b"FADE")])
        self.assertEqual(ids(categories={"bridge"}, subtypes="deck", kits={"crossing"}), ids())
        self.assertEqual(ids(kits="warehouse"), [])
        self.assertEqual(ids(categories=[]), [])
        self.assertTrue(self.scene.get(number(b"COLD")).disabled)
        self.assertEqual(self.scene.meta["counts"]["invalid_transforms"], 2)
        self.assertEqual(len(list(self.scene.landmarks())), 2)
        markers = list(self.scene.landmarks((311, 703, 311, 703), include_disabled=False))
        self.assertEqual([m.name for m in markers], ["Copper Cove"])

    def test_clockwise_rotation_and_intersection(self):
        p, = self.scene.placements()
        self.assertEqual(p.cell, number(b"PORT"))
        self.assertEqual(p.enable_parent, number(b"TIDE"))
        self.assertAlmostEqual(p.yaw, -90, places=4)
        self.assertEqual(p.dimensions, (450, 120, 120))
        for got, expected in [(p.transform(2, 6, 4), (320, 700, -17)),
                              (p.center, (386, 538, 25)),
                              (p.world_bounds, (326, 313, -35, 446, 763, 85))]:
            for actual, target in zip(got, expected, strict=True):
                self.assertAlmostEqual(actual, target, places=4)
        east = p.world_bounds[3]
        self.assertEqual(list(self.scene.placements((east, 400, east, 400))), [p])
        self.assertFalse(list(self.scene.placements((east+1, 400, east+2, 401))))
        with self.assertRaises(ValueError):
            list(self.scene.placements((2, 2, 1, 3)))

    def test_interpolation_and_water(self):
        # The cross term requires north and south rows to use different slopes.
        c = land.CELL
        for i, j in [(0, 0), (1.5, 6.5), (2, 6), (5.25, 9.5), (31.75, 31.5)]:
            h = 8 * (10 + 2*i - 3*j + i*j)
            point = self.terrain.sample(-c + c*i/32, c*j/32)
            self.assertAlmostEqual(point.height, h)
            self.assertEqual(point.wet, h < 64)
            self.assertEqual(point.surface, max(h, 64))
        self.assertEqual(self.terrain.sample(0, 0), (-40, None))
        self.assertEqual(self.terrain.sample(0, -1), (-16, 64))
        self.assertEqual(self.terrain.sample(c, 0), (-80, 48))
        self.assertFalse(self.terrain.wet(c*1.5, 0))

    def test_clipping_and_shorelines(self):
        c = land.CELL
        west = land.load(self.folder, bounds=(-c+1, 2, 0, c))
        self.assertEqual(west.bounds, (-c, 0, 0, c))
        self.assertIsNone(west.height(0, 0))
        bank = land.load(self.folder, bounds=(c, 0, 2*c, c))
        line, = bank.shorelines()
        self.assertEqual(set(line), {(3*c//2, land.STEP//2), (3*c//2, c-land.STEP//2)})
        island = land.load(self.folder, bounds=(2*c, 0, 3*c, c))
        ring, = island.shorelines()
        self.assertEqual(ring[0], ring[-1])
        self.assertGreaterEqual(len(set(ring)), 4)
        self.assertFalse(island.wet(2.5*c, c/2))
        self.assertTrue(island.wet(2*c, 0))
        for box in [(1, 1, 1, 2), (0, 0, math.inf, 2), (0, c, c, 2*c)]:
            with self.subTest(bounds=box), self.assertRaises(ValueError):
                land.load(self.folder, bounds=box)


if __name__ == "__main__":
    if "--local" in sys.argv:
        sys.argv.remove("--local")

        class LocalCache(unittest.TestCase):
            def test_installed_sampling(self):
                source = scene.resolve_source()
                self.assertTrue(scene.DB.is_file(), "Build the local placement survey first.")
                with scene.Survey(scene.DB) as survey:
                    self.assertEqual(survey.meta["stamp"], scene._stamp(source), "Stale cache")
                    p = next(survey.placements(categories="bridge"))
                    x, y, _ = p.center
                    r = land.CELL
                    terrain = land.load(source.parent, bounds=(x-r, y-r, x+r, y+r))
                    self.assertEqual(terrain.default_water, survey.meta["default_water"])
                    checked = 0
                    for cell in survey.cells():
                        s = terrain.sample((cell.grid_x+.5)*r, (cell.grid_y+.5)*r)
                        if s is None:
                            continue
                        water = cell.water if cell.water is not None else terrain.default_water
                        self.assertEqual(s.water, water if cell.flags & 2 else None)
                        self.assertTrue(math.isfinite(s.surface))
                        checked += 1
                    self.assertEqual(checked, terrain.cell_count)

    unittest.main(verbosity=2)
