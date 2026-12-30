"""Check the generated lot tree offline. Pass --pex path/to/ScrapRollLots.pex
to run its bytecode against the actual boards, without loading the game.
"""
import argparse
import json
import operator
from pathlib import Path
import random
import re
import struct
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import lot_titles
from pex import Id, Pex

COMPILED = None


def fixture():
    data = {"stages": {}, "models": {}}
    for stage in ("City", "Relief"):
        names = []
        for i in (0, 2, 3, 9, 14, 4011, 4095):
            name = f"Map{stage}Lot{i}"
            names.append(name)
            model = {"pickup": {"index": i, "title": f"Place {i}"}}
            if i != 9:
                model["origin"] = [10.5, -i % 3, 1000]
            data["models"][name] = model
        data["stages"][stage] = {"names": names}
    return data


class Generator(unittest.TestCase):
    def test_sparse_and_missing(self):
        data = fixture()
        text = lot_titles.render(data)
        self.assertEqual(text.count("Return 6\n"), 2)
        self.assertIn('Return "Place 9"', text)
        self.assertNotIn("new ", text.lower())
        actual = re.findall(r"outIDs\[count\] = (0x\w+)", text)
        expected = [base+i for base in (0x4000, 0x5000) for i in (0, 2, 3, 14, 4011, 4095)]
        self.assertCountEqual([int(s, 16) for s in actual], expected)
        for stage in data["stages"].values():
            stage["names"].reverse()
        self.assertEqual(lot_titles.render(data), text)

    def test_no_points(self):
        data = fixture()
        for model in data["models"].values():
            model.pop("origin", None)
        text = lot_titles.render(data)
        self.assertIn("Int Function Query(", text)
        self.assertNotIn("outIDs[count]", text)
        self.assertIn('Return "Place 4095"', text)

    def test_pair_metadata(self):
        data = fixture()
        data["models"]["MapCityLot0"]["instances"] = [{"model": "single.nif"}]
        data["models"]["MapReliefLot4095"]["instances"] = [
            {"model": "single.nif"}, {"model": "distant.nif", "near": "full.nif"}]
        paired = lot_titles.render(data).split("Bool Function Paired")[1].split("EndFunction")[0]
        self.assertIn("If localID < 0x5FFF", paired)
        self.assertEqual(paired.count("Return true"), 1)

    def test_invalid_coordinate(self):
        for origin in ([], [0], [False, 0], [0, float("nan")], [float("inf"), 1]):
            data = fixture()
            data["models"]["MapCityLot0"]["origin"] = origin
            with self.assertRaises(ValueError):
                lot_titles.render(data)


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


class GridVM:
    """Execute just the arithmetic subset used here, without a staged Arcade.
    Any native call, array allocation, or read outside the output contract fails.
    """
    ops = {"CmpEq": operator.eq, "CmpGt": operator.gt, "CmpGte": operator.ge,
           "CmpLt": operator.lt, "CmpLte": operator.le, "FAdd": operator.add,
           "FSub": operator.sub, "FMul": operator.mul, "FDiv": operator.truediv,
           "IAdd": operator.add}

    def __init__(self, path):
        self.script = Pex(Path(path).read_bytes())
        self.steps = 0
        for _, _, _, code in self.script.functions.values():
            for op, args in code:
                if op.startswith("Call"):
                    assert op == "CallStatic" and args[0].lower() == self.script.name.lower()
                assert op != "ArrayCreate"

    def run(self, fn, *args):
        _, params, _, code = self.script.functions[fn]
        assert len(params) == len(args)
        v = {name: value for (name, _), value in zip(params, args)}

        def read(arg):
            return v[arg] if isinstance(arg, Id) else arg

        pc = 0
        while pc < len(code):
            op, a = code[pc]
            self.steps += 1
            if op == "Return":
                return read(a[0])
            if op.startswith("Jmp"):
                pc += a[-1] if op == "Jmp" or bool(read(a[0])) == (op == "JmpT") else 1
                continue
            if op == "CallStatic":
                v[a[2]] = self.run(a[1], *(read(x) for x in a[3:]))
            elif op == "Assign":
                v[a[0]] = read(a[1])
            elif op == "Not":
                v[a[0]] = not read(a[1])
            elif op == "ArrayLength":
                v[a[0]] = len(read(a[1]))
            elif op == "ArraySetElement":
                array, i = read(a[0]), read(a[1])
                assert 0 <= i < len(array)
                array[i] = read(a[2])
            else:
                value = self.ops[op](read(a[1]), read(a[2]))
                v[a[0]] = f32(value) if op.startswith("F") else value
            pc += 1
        raise AssertionError(f"{fn} did not return")


def distance_sq(px, py, x, y, dx, dy):
    # Brute-force reference with the same single precision as deck positions.
    u, v = f32(px-x), f32(py-y)
    denom = f32(f32(dx*dx) + f32(dy*dy))
    if denom:
        t = min(1., max(0., f32(f32(f32(u*dx) + f32(v*dy))/denom)))
        u, v = f32(u-f32(t*dx)), f32(v-f32(t*dy))
    return f32(f32(u*u) + f32(v*v))


class Compiled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if COMPILED is None:
            raise unittest.SkipTest("Use --pex to exercise compiled geometry")
        cls.vm = GridVM(COMPILED)
        boards = json.loads(lot_titles.BOARDS.read_text("utf8"))
        cls.maps = {}
        cls.paired = set()
        for stage, name, base in ((1, "City", 0x4000), (2, "Relief", 0x5000)):
            points = {}
            for mesh in boards["stages"][name]["names"]:
                row = boards["models"][mesh]
                if "pickup" in row and "origin" in row:
                    points[base+row["pickup"]["index"]] = tuple(map(f32, row["origin"][:2]))
                if "pickup" in row and any("near" in item for item in row.get("instances", ())):
                    cls.paired.add(base+row["pickup"]["index"])
            cls.maps[stage] = points

    def query(self, stage, params, lengths=(128, 128)):
        ids, sq = [-1]*lengths[0], [-1.]*lengths[1]
        self.vm.steps = 0
        n = self.vm.run("Query", stage, *params, ids, sq)
        self.assertTrue(0 <= n <= min(*lengths, 128))
        self.assertEqual(len(set(ids[:n])), n)
        self.assertEqual(ids[n:], [-1]*(len(ids)-n))
        self.assertEqual(sq[n:], [-1.]*(len(sq)-n))
        return dict(zip(ids[:n], sq[:n]))

    def check(self, stage, params, lengths=(128, 128)):
        x, y, dx, dy, r = map(f32, params)
        actual = self.query(stage, (x, y, dx, dy, r), lengths)
        expected = {}
        if r >= 0:
            for fid, (px, py) in self.maps.get(stage, {}).items():
                d = distance_sq(px, py, x, y, dx, dy)
                if d <= f32(r*r):
                    expected[fid] = d
        self.assertEqual(len(actual), min(len(expected), *lengths, 128), (stage, params))
        self.assertEqual(actual, {key: expected[key] for key in actual}, (stage, params))

    def test_every_origin(self):
        for stage, points in self.maps.items():
            self.assertEqual(self.vm.run("Size", stage), len(points))
            groups = {}
            for key, point in points.items():
                groups.setdefault(point, set()).add(key)
            for (x, y), keys in groups.items():
                result = self.query(stage, (x, y, 0., 0., 0.))
                self.assertEqual(len(result), min(len(keys), 128))
                self.assertTrue(result.keys() <= keys and all(v == 0 for v in result.values()))

    def test_every_pair(self):
        actual = {key for key in range(0x3fff, 0x6001) if self.vm.run("Paired", key)}
        self.assertEqual(actual, self.paired)

    def test_sweeps(self):
        rng = random.Random(4831)
        for stage, points in self.maps.items():
            for params in ((0, -8360, 0, 0, 580), (0, -7500, 0, -900, 580),
                           (0, 0, 0, 0, 2600), (-12000, -12000, 24000, 24000, 2600),
                           (-12300, 0, 24600, 0, 180), (20000, -20000, 0, 0, 250)):
                self.check(stage, params)
            for _ in range(36):
                x, y = rng.choice(list(points.values()))
                dx, dy = rng.uniform(-1300, 1300), rng.uniform(-1300, 1300)
                radius = rng.choice((0., 1., 450., 600., 1600., 2600.))
                self.check(stage, (x, y, dx, dy, radius))
                self.check(stage, (x-radius, y, 0, 0, radius))

    def test_contract(self):
        for stage in (0, 3, -1):
            self.assertEqual(self.vm.run("Size", stage), 0)
            self.check(stage, (0, 0, 0, 0, 2600))
        for arrays in ((None, [0.]), ([0], None), (None, None)):
            self.assertEqual(self.vm.run("Query", 1, 0., 0., 0., 0., 2600., *arrays), 0)
        self.check(1, (0, 0, 0, 0, -100))
        for lengths in ((0, 1), (2, 0), (1, 100), (90, 3), (150, 160)):
            self.check(1, (-15000, 0, 30000, 0, 2600), lengths)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument("--pex", type=Path)
    opts, rest = parser.parse_known_args()
    COMPILED = opts.pex
    unittest.main(argv=[sys.argv[0], *rest])
