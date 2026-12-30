"""Run python test/test_lod_tables.py with only the checked-out Python sources.

The yard plugin is assembled and inspected entirely in memory. The catalog,
model names, transforms and bounds are invented. No archives or meshes are read.
"""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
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


def build(data):
    audit.check_sources(data["models"], INVENTORY)
    raw, report = yard.build_maps(yard.create(), data)
    records, _ = audit.inspect_plugin(raw)
    return {uid-LOAD: rec for uid, rec in records.items() if uid}, report


def members(records, local):
    return [audit.number(value)-LOAD for key, value in records[local][3] if key == b"LNAM"]


class Tables(unittest.TestCase):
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
