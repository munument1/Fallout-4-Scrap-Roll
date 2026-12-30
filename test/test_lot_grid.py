"""Check the six lot trees offline, including disjoint district contacts.

Pass --boards qa/boards.json to check a fresh board report. Pass --pex
path/to/ScrapRollLots.pex to run bytecode against that report without the game.
"""
import argparse
from collections import defaultdict
from functools import lru_cache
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
REPORT = None
# Independent local STAT ranges. Level 3 is Earth and has no street contacts.
STAGES = {
    "City": (1, 0x4000), "Relief": (2, 0x5000),
    "HarborCity": (4, 0x104000), "HarborRelief": (5, 0x105000),
    "NukaCity": (6, 0x204000), "NukaRelief": (7, 0x205000),
}
BASE = dict(STAGES.values())
GAPS = (-1, 0, 0x3FFF, 0x6000, 0x7FFF, 0x103FFF, 0x106000, 0x1FFFFF,
        0x203FFF, 0x206000, 0x207FFF, 0xFFFFFF)


def fixture():
    data = {"stages": {}, "models": {}}
    for stage, (level, _) in STAGES.items():
        names = []
        for i in (0, 2, 3, 9, 14, 4011, 4095):
            name = f"Map{stage}Lot{i}"
            names.append(name)
            model = {"pickup": {"index": i, "title": f"Place {i}"}}
            if i != 9:
                model["origin"] = [10.5, level*10 + i % 3, 1000]
            if i == 2:
                # A district spans the split. Its first point is a real guide
                # position. Its model origin is deliberately in empty space.
                model["pickup"]["contacts"] = [
                    [310.75, level], [-1400.5, level, 0], [2.5, level], [310.75, level]]
            data["models"][name] = model
        data["stages"][stage] = {"names": names}
    return data


def _body(text, name):
    return text.split(" Function "+name+"(", 1)[1].split("EndFunction", 1)[0]


def _lookup(text, name, local):
    """Interpret the generator's balanced constant lookup before compilation."""
    active = [True]
    for line in _body(text, name).splitlines()[1:]:
        line = line.strip()
        if line.startswith("If localID < "):
            bounds = [int(x, 16) for x in re.findall("0x[0-9A-F]+", line)]
            take = local < bounds[0] or len(bounds) == 2 and local >= bounds[1]
            active.append(active[-1] and take)
        elif line == "EndIf":
            active.pop()
        elif active[-1] and line.startswith("Return "):
            return json.loads(line[7:])
    raise AssertionError((name, local))


class Generator(unittest.TestCase):
    def test_sparse_and_missing(self):
        data = fixture()
        text = lot_titles.render(data)
        self.assertEqual(lot_titles.LEVELS, {s: i for s, (i, _) in STAGES.items()})
        self.assertEqual(lot_titles.BASES, {s: b for s, (_, b) in STAGES.items()})
        for level,base in BASE.items():
            self.assertIn(f"If stage == {level}\n        Return 6\n", _body(text,"Size"))
            self.assertIn(f"If stage == {level}\n        Return 0x{base:04X}\n", _body(text,"First"))
        self.assertIn('Return "Place 9"', text)
        self.assertNotIn("new ", text.lower())
        actual = re.findall(r"count=Sample\((0x\w+),", text)
        expected = [base+i for base in BASE.values() for i in (0, 2, 2, 2, 2, 3, 14, 4011, 4095)]
        self.assertCountEqual([int(s, 16) for s in actual], expected)
        self.assertIn("While match >= 0 && outIDs[match] != lot",text)
        self.assertEqual(text.count("If dist < outSq[match]"),1)
        self.assertEqual(text.count("outSq[match] = dist"),1)
        for stage in data["stages"].values():
            stage["names"].reverse()
        self.assertEqual(lot_titles.render(data), text)

    def test_sparse_lookup_roundtrip(self):
        data = fixture()
        data["models"]["MapHarborReliefLot4095"]["instances"] = [{"near":"full.nif"}]
        data["models"]["MapNukaCityLot0"]["pickup"]["title"] = 'Store "A"'
        text = lot_titles.render(data)
        for stage, (level, base) in STAGES.items():
            for i in (0, 1, 2, 3, 9, 10, 14, 4010, 4011, 4094, 4095):
                row = data["models"].get(f"Map{stage}Lot{i}",{})
                lot = row.get("pickup",{})
                guide = lot.get("contacts",[row.get("origin",[0.,0.])])[0][:2]
                self.assertEqual(_lookup(text,"Title",base+i),lot.get("title",""))
                self.assertEqual(_lookup(text,"Paired",base+i),base+i==0x105FFF)
                self.assertEqual([_lookup(text,"Guide"+a,base+i) for a in "XY"],guide)
            self.assertEqual(_lookup(text,"GuideY",base+2),float(level))
        for fid in GAPS:
            for name, value in (("Title",""),("Paired",False),("GuideX",0.),("GuideY",0.)):
                self.assertEqual(_lookup(text,name,fid),value,(name,fid))

    def test_cross_part_contacts(self):
        data = fixture()
        samples = [[i-500., 158.] for i in range(835)]
        data["models"]["MapNukaReliefLot2"]["pickup"]["contacts"] = samples
        text = lot_titles.render(data)
        sections = re.findall(r"Int Function NukaReliefPart\d+\(.*?EndFunction",text,re.S)
        self.assertGreater(len(sections),1)
        self.assertTrue(all("count=Sample(0x205002," in s for s in sections))
        self.assertEqual(sum(s.count("count=Sample(0x205002,") for s in sections),len(samples))
        self.assertEqual(_lookup(text,"GuideX",0x205002),samples[0][0])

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
        for contacts in ([],[[1]],[[None,2]],[[0,0],[1,float("inf")]],[[False,1]]):
            data = fixture()
            data["models"]["MapHarborCityLot0"]["pickup"]["contacts"] = contacts
            with self.assertRaises(ValueError):
                lot_titles.render(data)

    def test_lot_slot_bounds(self):
        for stage in STAGES:
            for invalid in (-1,4096,True,2):
                data = fixture()
                data["models"][f"Map{stage}Lot0"]["pickup"]["index"] = invalid
                with self.assertRaises(ValueError):
                    lot_titles.render(data)


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


class _GridPex(Pex):
    """Share identifier objects across the many identical arithmetic leaves."""
    def __init__(self, raw):
        self._intern = {}
        super().__init__(raw)

    def val(self):
        if self.b[self.pos] != 1:
            return super().val()
        self.pos += 1
        word = self.st()
        if word not in self._intern:
            self._intern[word] = Id(word)
        return self._intern[word]


class GridVM:
    """Execute just the arithmetic subset used here, without a staged Arcade.
    Any native call, array allocation, or read outside the output contract fails.
    """
    ops = {"CmpEq": operator.eq, "CmpGt": operator.gt, "CmpGte": operator.ge,
           "CmpLt": operator.lt, "CmpLte": operator.le, "FAdd": operator.add,
           "FSub": operator.sub, "FMul": operator.mul, "FDiv": operator.truediv,
           "IAdd": operator.add, "ISub": operator.sub}

    def __init__(self, path):
        self.script = _GridPex(Path(path).read_bytes())
        assert self.script.name.lower()=="scraprolllots"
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
            elif op in ("FNeg","INeg"):
                v[a[0]] = -read(a[1])
            elif op == "Not":
                v[a[0]] = not read(a[1])
            elif op == "ArrayLength":
                v[a[0]] = len(read(a[1]))
            elif op == "ArrayGetElement":
                array, i = read(a[1]), read(a[2])
                assert 0 <= i < min(len(array),v["count"]), (fn,i,v["count"])
                v[a[0]] = array[i]
            elif op == "ArraySetElement":
                array, i = read(a[0]), read(a[1])
                assert 0 <= i < len(array) and i <= v["count"]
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


@lru_cache(maxsize=1)
def _board_index(report):
    """Independent input oracle. Origins are fallbacks, never extra contacts."""
    boards = json.loads(report.read_text("utf8"))
    missing = STAGES.keys()-boards["stages"].keys()
    if missing:
        raise AssertionError(f"Incomplete board report, missing {sorted(missing)}")
    points,paired,titles,zones = {},set(),{},{}
    for stage,(level,base) in STAGES.items():
        rows = boards["stages"][stage]
        points[level] = {}
        zones[level] = []
        for mesh in rows["names"]:
            model = boards["models"][mesh]
            if "pickup" not in model:
                continue
            lot = model["pickup"]
            fid = base+lot["index"]
            assert base<=fid<base+4096 and fid not in titles, (mesh,fid)
            titles[fid] = lot["title"]
            if "origin" in model:
                samples = lot.get("contacts",[model["origin"]])
                assert samples,mesh
                points[level][fid] = tuple(tuple(map(f32,p[:2])) for p in samples)
            if any("near" in item for item in model.get("instances",())):
                paired.add(fid)
            if "contacts" in lot:
                zones[level].append((lot["source"],tuple(lot["subblock"]),lot["sample_count"],fid))
    return points,paired,titles,zones


class BoardReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if REPORT is None:
            raise unittest.SkipTest("Use --boards or --pex for real board coverage")
        cls.maps,cls.paired,cls.titles,cls.zones = _board_index(REPORT)

    def test_world_ranges(self):
        self.assertEqual(self.maps.keys(),BASE.keys())
        self.assertEqual(self.titles.keys(),set().union(*self.maps.values()))
        for level,points in self.maps.items():
            first = BASE[level]
            self.assertTrue(0<len(points)<=(4096 if level in (1,2) else 2048))
            self.assertEqual(set(points),set(range(first,first+len(points))))
            # The high City deck can reach the outer belt. Lower decks
            # share a shorter clamped drive envelope.
            bound = 17640. if level==1 else 12180.
            for fid,samples in points.items():
                self.assertLessEqual(min(max(abs(x),abs(y)) for x,y in samples),bound+560.,fid)
                self.assertLessEqual(max(max(abs(x),abs(y)) for x,y in samples),17800.,fid)

    def test_district_coverage(self):
        import world_zones
        for level,region in ((2,"Commonwealth"),(5,"Harbor"),(7,"Nuka")):
            rows = self.zones[level]
            self.assertEqual(len(rows),len(self.maps[level]))
            allowed = set(world_zones.NAMED[region]) | set(world_zones.WIDE[region]) | {"XCLC"}
            unique = set()
            for key,subblock,count,fid in rows:
                self.assertIn(key,allowed)
                self.assertNotIn((key,subblock),unique)
                unique.add((key,subblock))
                self.assertEqual(len(subblock),0 if key in world_zones.NAMED[region] else 2)
                samples = self.maps[level][fid]
                self.assertLessEqual(len(samples),count)
                self.assertEqual(len(samples),len(set(samples)))
            if level==2:
                self.assertEqual({key for key,_ in unique if key.startswith("MapDistrict")},
                                 {"MapDistrict"+s for s in world_zones.DISTRICTS})


class Compiled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if COMPILED is None:
            raise unittest.SkipTest("Use --pex to exercise compiled geometry")
        cls.maps,cls.paired,cls.titles,_ = _board_index(REPORT)
        cls.vm = GridVM(COMPILED)

    def query(self, stage, params, lengths=(128, 128)):
        ids, sq = [-1]*lengths[0], [-1.]*lengths[1]
        self.vm.steps = 0
        n = self.vm.run("Query", stage, *params, ids, sq)
        self.assertTrue(0 <= n <= min(*lengths, 128))
        self.assertEqual(len(set(ids[:n])), n)
        self.assertTrue(set(ids[:n])<=self.maps.get(stage,{}).keys())
        self.assertEqual(ids[n:], [-1]*(len(ids)-n))
        self.assertEqual(sq[n:], [-1.]*(len(sq)-n))
        return dict(zip(ids[:n], sq[:n]))

    def check(self, stage, params, lengths=(128, 128)):
        x, y, dx, dy, r = map(f32, params)
        actual = self.query(stage, (x, y, dx, dy, r), lengths)
        expected = {}
        if r >= 0:
            r2 = f32(r*r)
            for fid, samples in self.maps.get(stage, {}).items():
                hits = [d for px,py in samples if (d:=distance_sq(px,py,x,y,dx,dy))<=r2]
                if hits:
                    expected[fid] = hits
        self.assertEqual(len(actual), min(len(expected), *lengths, 128), (stage, params))
        # Once full, an early return may skip the nearer end of an island.
        # Even then the value must be an actual hit of that same district.
        full = len(actual)==min(*lengths,128)
        for fid,dist in actual.items():
            hits = expected[fid]
            if full:
                self.assertIn(dist,hits,(stage,params,fid))
            else:
                self.assertEqual(dist,min(hits),(stage,params,fid))

    def test_every_origin(self):
        for stage, points in self.maps.items():
            self.assertEqual(self.vm.run("First",stage),BASE[stage])
            self.assertEqual(self.vm.run("Size", stage), len(points))
            groups = defaultdict(set)
            for key, samples in points.items():
                for point in samples:
                    groups[point].add(key)
            for (x, y), keys in groups.items():
                result = self.query(stage, (x, y, 0., 0., 0.))
                self.assertEqual(len(result), min(len(keys), 128))
                self.assertTrue(result.keys() <= keys and all(v == 0 for v in result.values()))

    def test_lookups_and_interworld_gaps(self):
        def lookup(key,points):
            self.assertEqual(self.vm.run("Paired",key),key in self.paired,key)
            self.assertEqual(self.vm.run("Title",key),self.titles.get(key,""),key)
            xy = tuple(self.vm.run("Guide"+axis,key) for axis in "XY")
            self.assertEqual(xy,points.get(key,((0.,0.),))[0],key)

        for level,base in BASE.items():
            for key in range(base,base+4096):
                lookup(key,self.maps[level])
        for key in GAPS:
            lookup(key,{})

    def test_disjoint_contacts(self):
        # Query the same pair from both ends. With room for all of the hits,
        # at least one direction must improve a previously accepted distance.
        for stage in (2,5,7):
            groups = sorted(self.maps[stage].values(),key=len,reverse=True)
            self.assertGreater(len(groups[0]),1)
            for group in groups[:4]:
                if len(group)<2:
                    continue
                x,y = group[-1]
                a,b = min(group[:-1],key=lambda p:(p[0]-x)**2+(p[1]-y)**2)
                radius = ((x-a)**2+(y-b)**2)**.5+1.
                self.check(stage,(x,y,0.,0.,radius))
                self.check(stage,(a,b,0.,0.,radius))
                self.check(stage,(a,b,x-a,y-b,120.))
                self.check(stage,(x,y,0.,0.,radius),(1,1))

    def test_sweeps(self):
        rng = random.Random(4831)
        for stage, points in self.maps.items():
            edge = 17640. if stage==1 else 12180.
            self.check(stage,(-edge,edge,2.*edge,-2.*edge,580.))
            for params in ((0, -8360, 0, 0, 580), (0, -7500, 0, -900, 580),
                           (0, 0, 0, 0, 2600), (-12000, -12000, 24000, 24000, 2600),
                           (-12300, 0, 24600, 0, 180), (20000, -20000, 0, 0, 250)):
                self.check(stage, params)
            for _ in range(36):
                x, y = rng.choice(rng.choice(list(points.values())))
                dx, dy = rng.uniform(-1300, 1300), rng.uniform(-1300, 1300)
                radius = rng.choice((0., 1., 450., 600., 1600., 2600.))
                self.check(stage, (x, y, dx, dy, radius))
                self.check(stage, (x-radius, y, 0, 0, radius))

    def test_contract(self):
        for stage in (0, 3, -1, 8, 99):
            self.assertEqual(self.vm.run("Size", stage), 0)
            self.assertEqual(self.vm.run("First", stage), 0)
            self.check(stage, (0, 0, 0, 0, 50000))
        for arrays in ((None, [0.]), ([0], None), (None, None)):
            self.assertEqual(self.vm.run("Query", 1, 0., 0., 0., 0., 2600., *arrays), 0)
        self.check(1, (0, 0, 0, 0, -100))
        for stage in self.maps:
            for lengths in ((0, 1), (2, 0), (1, 100), (90, 3), (150, 160)):
                self.check(stage, (-15000, 0, 30000, 0, 2600), lengths)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, add_help=False)
    parser.add_argument("--pex", type=Path)
    parser.add_argument("--boards", type=Path)
    opts, rest = parser.parse_known_args()
    COMPILED = opts.pex
    REPORT = opts.boards or (lot_titles.BOARDS if COMPILED else None)
    unittest.main(argv=[sys.argv[0], *rest])
