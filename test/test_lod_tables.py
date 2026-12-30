"""Run python test/test_lod_tables.py with only the checked-out Python sources.

The yard plugin is assembled and inspected entirely in memory. The catalog,
model names, transforms and bounds are invented. No archives or meshes are read.
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import re
from struct import pack, unpack
import sys
from types import SimpleNamespace
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "travel" / "yard"))
import inspect_yard as audit
import scale_cells as yard


def source(name, box):
    slots = ("LOD/Medium.nif", "", "LOD/Shared.nif", "")
    return SimpleNamespace(model="Invented/" + name + ".nif", bounds=box, lod_slots=slots,
                           lod=tuple(p for p in slots if p))


INVENTORY = {
    101: source("Boathouse", (-45, -60, -3, 95, 100, 105)),
    202: source("DryDock", (-150, -4, -15, 127, 78, 70)),
}
LOAD = 1 << 24
# The runtime level, entry cell, pickup STAT block and displayed name form
# an external contract. Keep expected values independent of scale_cells.
EXPANSIONS = (
    (4, "HarborCity", 0x3001, 0x104000, "Far Harbor"),
    (5, "HarborRelief", 0x3301, 0x105000, "The Island"),
    (6, "NukaCity", 0x3601, 0x204000, "Nuka-Town USA"),
    (7, "NukaRelief", 0x3901, 0x205000, "Nuka-World"),
)


def instance(index, paired, shift):
    base = INVENTORY[index]
    item = dict(source=index, model=base.lod[-1] if paired else base.model, box=base.bounds,
                xyz=[shift, -shift, 16.25], angles=[.125, -.25, .5], scale=.375 if paired else 1.)
    if paired:
        item["near"] = base.model
    return item


def boards():
    models, stages = {}, {}
    for name in ("City", "Relief", "Earth"):
        mesh = "Map"+name+"Floor"
        models[mesh] = dict(box=[-20, -20, -1, 20, 20, 0])
        stages[name] = dict(names=[mesh], diameter_m=[1])
    return dict(models=models, stages=stages)


def lot(data, stage, index, items):
    mesh = "Map"+stage+"Test"+str(index)
    data["stages"][stage]["names"].append(mesh)
    data["models"][mesh] = dict(box=[-170, -90, -30, 198, 119, 129], origin=[137, -251, 9],
                               pickup=dict(index=index, title="Test slip"), plate=mesh+"Plate",
                               instances=items)


def mixed():
    data = boards()
    for stage in ("City", "Relief"):
        lot(data, stage, 4095, [instance(101, False, 1), instance(101, True, 2),
                                instance(202, False, 3), instance(202, True, 4)])
        lot(data, stage, 7, [instance(101, False, 5)])
        lot(data, stage, 0, [instance(101, True, 6)])
    return data


def seven(data):
    for level, stage, _, _, title in EXPANSIONS:
        floor = "Map"+stage+"Ground"
        data["models"][floor] = dict(box=[-15000, -15000, -1, 15000, 15000, 3])
        names = [floor]
        data["stages"][stage] = dict(names=names, diameter_m=[24 if level in (4, 6) else 650])
        # Deliberately use the same unsorted indices in all four regions.
        for index in (4095, 0, 1):
            mesh = f"Map{stage}Lot{index:04d}"
            names.append(mesh)
            row = dict(box=[-120, -80, 0, 120, 80, 90], origin=[level, 12000-index, 4],
                       pickup=dict(index=index, title=f"{title} pier {index}"))
            if index == 1:
                row["mounted"] = dict(name=mesh+"Pin", box=[-130, -92, 0, 130, 92, 102],
                                      sha256="1"*64, draws=1, triangles=368)
            data["models"][mesh] = row
    return data


def build(data):
    audit.check_sources(data["models"], INVENTORY)
    raw, report = yard.build_maps(yard.create(), data)
    records, _ = audit.inspect_plugin(raw)
    return {uid-LOAD: rec for uid, rec in records.items() if uid}, report


def members(records, local):
    return [audit.number(value)-LOAD for key, value in records[local][3] if key == b"LNAM"]


class Tables(unittest.TestCase):
    def test_seven_courses(self):
        old, _ = build(mixed())
        data = seven(mixed())
        raw, report = yard.build_maps(yard.create(), data)
        records, groups = audit.inspect_plugin(raw)
        header = dict(records.pop(0)[3])
        self.assertEqual(header[b"MAST"], b"Fallout4.esm\0")
        self.assertEqual(unpack("<fII", header[b"HEDR"]), (1., len(records)+len(groups), 0x20A000))
        records = {uid-LOAD: row for uid, row in records.items()}
        self.assertEqual(max(records), 0x209FFF)
        self.assertEqual(sum(row[0] == b"CELL" for row in records.values()), 8)
        # Every legacy record retains its flags, owner groups and field bytes.
        self.assertEqual({uid: records[uid] for uid in old}, old)
        self.assertEqual({uid for uid, row in records.items() if row[0] == b"FLST"},
                         {0x1A01, 0x1A02, 0x1A04, 0x1A05, 0x1A06, 0x1A07, 0x1A11, 0x1A12})
        for level, stage, cell, base, title in EXPANSIONS:
            with self.subTest(course=stage):
                tag, flags, owner, fields = records[cell]
                self.assertEqual((tag, flags), (b"CELL", 0))
                self.assertEqual(owner[-2:], ((2, cell%10), (3, cell//10%10)))
                self.assertEqual(dict(fields)[b"FULL"], (title+"\0").encode())
                self.assertEqual(dict(fields)[b"EDID"], f"ScrapRoll{stage}01\0".encode())
                self.assertEqual(report[stage]["native_ref_count"], 0)
                self.assertNotIn("lod_flist", report[stage])
                self.assertEqual(report[stage]["collision_markers"], 41)
                self.assertEqual(report[stage]["focus_height"], 576.)
                xy = (7050, 3575) if level in (4, 5) else (1200, -8100)
                self.assertEqual(report[stage]["entries"], [(*xy, 0)])
                self.assertEqual(members(records, 0x1A00+level), [base, base+1, base+4095])
                self.assertEqual(dict(records[0x1F00+0x100*level][3])[b"MODL"],
                                 f"ScrapRoll\\Map{stage}Ground.nif\0".encode())
                for slot, model in ((1, 0x34), (4, 0x32)):
                    tag, flags, path, fields = records[cell+slot]
                    self.assertEqual((tag, flags, path[-1]), (b"REFR", 0x400, (8, LOAD+cell)))
                    self.assertEqual(audit.number(dict(fields)[b"NAME"]), model)
                    self.assertEqual(unpack("<6f", dict(fields)[b"DATA"]), (*xy, 584., 0., 0., 0.))
                self.assertNotIn(cell+2, records)
                self.assertNotIn(cell+3, records)
                for index in (4095, 0, 1):
                    model = f"Map{stage}Lot{index:04d}"
                    fid = base+index
                    tag, flags, path, values = records[fid+0x2000]
                    self.assertEqual((tag, flags, path[-1]), (b"REFR", 0x400, (8, LOAD+cell)))
                    self.assertEqual(audit.number(dict(values)[b"NAME"]), LOAD+fid)
                    self.assertEqual(unpack("<6f", dict(values)[b"DATA"])[:3], (level, 12000-index, 4))
                    self.assertNotIn(b"XESP", dict(values))
                    for uid, suffix in ((fid, ""), (fid+0x4000, "Pin" if index == 1 else "")):
                        tag, _, _, fields = records[uid]
                        self.assertEqual(tag, b"STAT")
                        self.assertEqual(dict(fields)[b"MODL"], f"ScrapRoll\\{model}{suffix}.nif\0".encode())
                        self.assertEqual(dict(fields)[b"FULL"], f"{title} pier {index}\0".encode())

    def test_seven_routes(self):
        directory = Path(__file__).resolve().parents[1]/"travel"
        expected = [(1, 0x1000), (2, 0x1300), (3, 0x1600)]
        expected.extend((level, cell) for level, _, cell, _, _ in EXPANSIONS)
        for name in ("ScrapRollRoutes.psc.in", "ScrapRollRoutes.psc"):
            source = (directory/name).read_text("utf8")
            cells = source.split("Int Function MapCell(Int level) Global")[1].split("EndFunction")[0]
            pairs = re.findall(r"If level == (\d+)\s+Return (0x[0-9a-fA-F]+)", cells)
            self.assertEqual([(int(level), int(cell, 16)) for level, cell in pairs], expected)
            self.assertTrue(cells.strip().endswith("Return 0"))
            move = source.split("Bool Function ToMap(Int level, Int entry) Global")[1].split("EndFunction")[0]
            self.assertIn("targetId == 0 || entry < 0 || entry > 2 || (level >= 3 && entry > 0)", move)
            self.assertIn("Return MovePlayer(targetId+1+entry,0x34,0,targetId,3,true,", move)

    def test_region_isolation(self):
        data = seven(boards())
        records, _ = build(data)
        self.assertNotIn(0x1A11, records)
        self.assertNotIn(0x1A12, records)
        for level, stage, _, _, _ in EXPANSIONS:
            self.assertNotIn(0x1A10+level, records)
            with self.subTest(stage=stage), self.assertRaises(AssertionError):
                partial = deepcopy(data)
                for mesh in partial["stages"].pop(stage)["names"]:
                    del partial["models"][mesh]
                yard.check_map_data(partial)
            for paired in (True, False):
                with self.subTest(stage=stage, paired=paired), self.assertRaises(AssertionError):
                    invalid = deepcopy(data)
                    lot(invalid, stage, 7, [instance(101, paired, 4)])
                    yard.check_map_data(invalid)

    def test_release_map_contract(self):
        # No stage files are needed. Exercise the same reader as the archive
        # verifier, including Earth's ninth static and the highest slot.
        import release
        data = seven(mixed())
        for i in range(8):
            name = f"MapEarthOrbit{i}"
            data["stages"]["Earth"]["names"].append(name)
            data["models"][name] = dict(box=[0, 0, 0, 10, 10, 10])
        blob, _ = yard.build_maps(yard.create(), data)
        records = release.plugin("ScrapRollYard.esp", blob)
        release.check_yard_maps(records, data)
        with self.assertRaisesRegex(release.InvalidBuild, "Incomplete set"):
            release.check_yard_maps(records, mixed())
        for destination, source in (
                (0x3002, 0x3602),            # wrong approach
                (0x1A04, 0x1A06),            # lot list from the other city
                (0x1A14, 0x1A11),            # unwanted LOD table
                (0x106000, 0x206000),        # cross-region reference
                (0x108001, 0x108000),        # stale pin
                (0x209FFF, 0x109FFF),        # region offset lost
                (0x20A000, 0xC000),          # spare LOD marker
                (0x2600, 0x2500),            # wrong static base
                (0x2208, 0x1608)):           # wrong Earth overflow slot
            with self.subTest(form=hex(destination)), self.assertRaises(release.InvalidBuild):
                release.check_yard_maps({**records, destination: records[source]}, data)
        with self.assertRaisesRegex(release.InvalidBuild, "Unexpected native"):
            bad = deepcopy(data)
            bad["models"]["MapNukaCityLot0001"]["instances"] = [instance(101, True, 3)]
            release.check_yard_maps(records, bad)

    def test_legacy_ids(self):
        data = boards()
        records, _ = build(data)
        for cell in (0x1000, 0x1300, 0x1600):
            self.assertEqual(records[cell+8][0], b"STAT")
        self.assertNotIn(0x1A01, records)
        lot(data, "City", 9, [instance(101, False, 5)])
        records, report = build(data)
        self.assertEqual(members(records, 0x1A01), [0x4009])
        self.assertEqual(members(records, 0x1A02), [])
        self.assertNotIn(0x1A11, records)
        self.assertNotIn(0x1A12, records)
        for slot in (0x2000, 0x2100, 0x1608, 0x4009, 0x8009, 0xA000):
            self.assertEqual(records[slot][0], b"STAT")
        self.assertEqual(records[0x6009][1], 0x400)
        child = dict(records[0xA001][3])
        self.assertEqual(audit.number(child[b"NAME"]), LOAD+0xA000)
        self.assertEqual(unpack("<II", child[b"XESP"]), (LOAD+0x6009, 0))
        self.assertEqual(report["City"]["native_ref_count"], 1)

    def test_sparse_pairs_and_interleaved_singles(self):
        records, report = build(mixed())
        self.assertEqual(records[0xDFFF][0], b"REFR")
        self.assertEqual(records[0xE000][0], b"STAT")
        for offset, stage in enumerate(("City", "Relief")):
            root = 0x6000 + offset*0x1000
            self.assertEqual(members(records, 0x1A01+offset),
                             [root-0x2000+i for i in (0, 7, 4095)])
            self.assertEqual(members(records, 0x1A11+offset),
                             [root-0x2000+i for i in (0, 4095)])
            self.assertEqual(report[stage]["lod_parent_count"], 4)
            self.assertEqual(report[stage]["lod_pair_count"], 3)
            self.assertEqual(report[stage]["native_ref_count"], 9)
            self.assertEqual(report[stage]["native_model_count"], 3)
            self.assertNotIn(root+7+0x4000, records)
            self.assertNotIn(root+7+0x6000, records)
            hit = root+4095
            close, far = hit+0x4000, hit+0x6000
            for parent, flags in ((hit, 0x400), (close, 0xC00), (far, 0x400)):
                tag, bits, groups, fields = records[parent]
                self.assertEqual((tag, bits, groups[-1][0]), (b"REFR", flags, 8))
                self.assertNotIn(b"XESP", dict(fields))
                self.assertEqual(unpack("<6f", dict(fields)[b"DATA"])[:3], (137., -251., 9.))
            # All originals and alternatives retain their own transforms.
            children = []
            for uid, (tag, flags, groups, fields) in records.items():
                child = dict(fields)
                if uid < 0xE000 or b"XESP" not in child:
                    continue
                parent, invert = unpack("<II", child[b"XESP"])
                if parent-LOAD not in (hit, close, far):
                    continue
                self.assertEqual((tag, flags, groups[-1][0], invert), (b"REFR", 0, 9, 0))
                base = dict(records[audit.number(child[b"NAME"])-LOAD][3])
                children.append((parent-LOAD, base[b"MODL"], child))
            self.assertEqual([p for p, _, _ in children], [hit, far, close, hit, far, close])
            for j in (1, 4):
                for key in (b"DATA", b"XSCL"):
                    self.assertEqual(children[j][2][key], children[j+1][2][key])
                self.assertEqual(children[j][1], b"LOD\\Shared.nif\0")
                self.assertTrue(children[j+1][1].startswith(b"Invented\\"))
            # Simulate same-state enable parents independently of Papyrus.
            disabled = {p for p in (hit, close, far) if records[p][1] & 0x800}
            def visible():
                return [m for p, m, _ in children if p not in disabled]
            self.assertEqual(visible().count(b"LOD\\Shared.nif\0"), 2)
            self.assertEqual(len(visible()), 4)
            disabled = {far}
            self.assertTrue(all(m.startswith(b"Invented\\") for m in visible()))
            self.assertEqual(len(visible()), 4)
            disabled = {hit, close, far}
            self.assertEqual(visible(), [])

    def test_shared_envelope_and_empty_stage(self):
        data = boards()
        lot(data, "Relief", 42, [instance(101, True, 0), instance(202, True, 1)])
        records, _ = build(data)
        self.assertEqual(members(records, 0x1A11), [])
        self.assertEqual(members(records, 0x1A12), [0x5000+42])
        boxes = {dict(rec[3])[b"MODL"]: unpack("<6h", dict(rec[3])[b"OBND"])
                 for uid, rec in records.items() if uid >= 0xE000 and rec[0] == b"STAT"}
        self.assertEqual(boxes[b"LOD\\Shared.nif\0"], (-150, -60, -15, 127, 100, 105))
        self.assertEqual(boxes[b"Invented\\DryDock.nif\0"], INVENTORY[202].bounds)

    def test_reject_bad_sources(self):
        data = mixed()
        for change in [dict(near=None), dict(near="../Escape.nif"), dict(near="lod/shared.NIF"),
                       dict(near=INVENTORY[202].model), dict(model="LOD/Medium.nif"),
                       dict(model="LOD/Absent.nif"), dict(box=(-1, -1, -1, 2, 2, 2))]:
            with self.subTest(change=change), self.assertRaises(AssertionError):
                bad = deepcopy(data)
                bad["models"]["MapCityTest4095"]["instances"][1].update(change)
                yard.check_map_data(bad)
                audit.check_sources(bad["models"], INVENTORY)
        for index in (-1, 4096, True):
            with self.subTest(index=index), self.assertRaises(AssertionError):
                bad = boards()
                lot(bad, "City", index, [instance(101, True, 0)])
                yard.check_map_data(bad)

    def test_reject_wrong_owner_and_initial_state(self):
        data = mixed()
        raw, _ = yard.build_maps(yard.create(), data)
        near = LOAD+0xAFFF
        link = yard.sub("XESP", pack("<II", near, 0))
        for parent, flags in ((near+0x2000, 0), (near-0x4000, 0), (near, 1), (near, 2)):
            with self.subTest(parent=parent, flags=flags), self.assertRaises(AssertionError):
                changed = raw.replace(link, yard.sub("XESP", pack("<II", parent, flags)), 1)
                yard.verify_maps(changed, data)
        head = pack("<II", 0xC00, near)
        with self.assertRaises(AssertionError):
            yard.verify_maps(raw.replace(head, pack("<II", 0x400, near), 1), data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
