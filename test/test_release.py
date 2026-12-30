"""Offline archive regressions. Use python -I -B -S test/test_release.py from the project.

No game installation is needed. Corruption tests use in-memory copies, and publication
tests write only to fresh temporary directories under build/release-preview.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools"))
import release as r

PREVIEW = ROOT / "build/release-preview"


class ExtrasIndexChecks(unittest.TestCase):
    """Exercise the stock plugin in memory without building the game archives."""
    @classmethod
    def setUpClass(cls):
        cls.raw = r.read(ROOT / "build/Expanded" / r.EXTRA[0])
        cls.side = json.loads(r.read(ROOT / "extensions/display/ScrapRollExtras.json"))
        cls.records = r.plugin(r.EXTRA[0], cls.raw)

    def test_stock_index(self):
        self.assertEqual(sha256(self.raw).hexdigest(), self.side["esp_sha256"])
        r.check_extra_lists(self.records, self.side)
        self.assertEqual(len(self.records), 9 + 386 + 4035)
        self.assertEqual(list(self.records)[:9], list(range(0x800, 0x809)))
        self.assertEqual(struct.unpack_from("<fII", self.raw, 30), (1., 4431, max(self.records) + 1))
        self.assertIn("extensions/actor_zones.py", r.BUILDER)

    def test_strict_extras_header(self):
        group = 24 + struct.unpack_from("<I", self.raw, 4)[0]
        for offset, bad in ((34, len(self.records)), (38, max(self.records) + 2), (group + 8, 0),
                            (group + 12, 1), (group + 16, 1), (group + 24 + 20, 0)):
            changed = bytearray(self.raw)
            struct.pack_into("<I", changed, offset, bad)
            with self.subTest(offset=offset), self.assertRaises(r.InvalidBuild):
                r.plugin(r.EXTRA[0], bytes(changed))

    def test_each_root_matches_disk(self):
        for key in r.EXTRA_LISTS:
            rows = self.side[key].copy()
            rows[0] = dict(rows[0], form_id=rows[0]["form_id"] + 1)
            with self.subTest(key=key), self.assertRaises(r.InvalidBuild):
                r.check_extra_lists(self.records, {**self.side, key: rows})
        with self.assertRaises(r.InvalidBuild):
            r.check_extra_lists(self.records, {**self.side, "schema": 2})

    def test_changed_disk_and_manifest(self):
        # Equal JSON and LNAM rows alone cannot guarantee a valid Find index.
        for key in ("actors", "leveled", "worlds", "cells"):
            fid = r.EXTRA_LISTS[key]
            rows = self.side[key].copy()
            fields = self.records[fid][1].copy()
            rows[0], rows[1] = rows[1], rows[0]
            fields[1], fields[2] = fields[2], fields[1]
            with self.subTest(key=key), self.assertRaises(r.InvalidBuild):
                r.check_extra_lists({**self.records, fid: ("FLST", fields)}, {**self.side, key: rows})
        # The player and a base already assigned to LVLN must both be rejected.
        for form in (7, r.formlist(self.records, 0x806)[0]):
            rows = self.side["actors"].copy()
            rows[0] = dict(plugin="Fallout4.esm", form_id=form)
            fields = self.records[0x805][1].copy()
            fields[1] = ("LNAM", struct.pack("<I", form))
            with self.subTest(form=form), self.assertRaises(r.InvalidBuild):
                r.check_extra_lists({**self.records, 0x805: ("FLST", fields)}, {**self.side, "actors": rows})

    def test_zone_addresses_and_indices(self):
        zones = self.side["zones"]
        rooms, outside = zones["interiors"], zones["exteriors"]
        w, x, y, members = outside[0]
        # These out-of-range coordinates alias the original linear address.
        alias = [w, x + 1, y - 256, members]
        for changed in (dict(step=2048), dict(interiors=rooms[:-1]),
                        dict(interiors=[[-1], *rooms[1:]]), dict(interiors=[[True], *rooms[1:]]),
                        dict(exteriors=[alias, *outside[1:]]), dict(exteriors=[outside[1], *outside[1:]]),
                        dict(exteriors=[outside[1], outside[0], *outside[2:]])):
            with self.subTest(field=next(iter(changed))), self.assertRaises(r.InvalidBuild):
                r.check_extra_lists(self.records, {**self.side, "zones": {**zones, **changed}})

    def test_zone_members_and_extra_records(self):
        first_outside = list(self.records)[9 + 386]
        non_actor = self.records[0x800][1][1]
        for fid in (0x1000, first_outside):
            parts = self.records[fid][1]
            for bad in ([parts[0], non_actor, *parts[2:]], [*parts, parts[1]],
                        [("EDID", b"OtherZone\0"), *parts[1:]]):
                with self.subTest(fid=fid), self.assertRaises(r.InvalidBuild):
                    r.check_extra_lists({**self.records, fid: ("FLST", bad)}, self.side)
        missing = self.records.copy()
        missing.pop(first_outside)
        with self.assertRaises(r.InvalidBuild):
            r.check_extra_lists(missing, self.side)
        with self.assertRaises(r.InvalidBuild):
            r.check_extra_lists({**self.records, max(self.records) + 1: self.records[first_outside]}, self.side)


class ReleaseChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r.destination(PREVIEW, True).mkdir(exist_ok=True)
        cls.packages = r.load(allow_missing_readme=True)
        cls.core, cls.full, cls.kit = cls.packages.values()
        cls.plugins = {key: r.plugin(key, cls.full[key]) for key in r.MASTERS}
        cls.summary = json.loads((ROOT / "extensions/display/atlas-summary.json").read_text("utf8"))

    def sandbox(self):
        scratch = tempfile.TemporaryDirectory(prefix=".test-", dir=PREVIEW)
        self.addCleanup(scratch.cleanup)
        return Path(scratch.name)

    def test_variants(self):
        self.assertEqual(set(self.full) - set(self.core), set(r.EXTRA))
        self.assertTrue(all(self.full[name] == data for name, data in self.core.items()))
        self.assertEqual(set(self.kit), set(r.BUILDER))
        self.assertEqual(len(self.kit), 10)
        for archive, plugins in [(self.core, r.CORE), (self.full, r.CORE + r.EXTRA)]:
            self.assertEqual({key for key in archive if key.endswith((".esp", ".esl"))}, set(plugins))
            self.assertEqual({key for key in archive if key.endswith(".pex")}, set(r.PEX))
            self.assertEqual({key for key in archive if key.endswith(".hkx")}, set(r.POSES))
            self.assertEqual({name for name in archive if name.startswith("Interface/")},
                             {"Interface/ScrapRollIris.swf","Interface/ScrapRollTransit.swf", *r.control_art()})
            for name in archive:
                self.assertFalse(name.startswith(("Data/", "F4SE/", "test/", "build/")))
                self.assertNotIn(Path(name).suffix.lower(), (".dll", ".exe", ".py", ".ba2", ".ini", ".esm"))
            self.assertIn("Meshes/ScrapRoll/Wear/HelmetGO.nif", archive)
            self.assertIn("Meshes/ScrapRoll/Wear/Helmet.nif", archive)
            self.assertNotIn("Meshes/ScrapRoll/Helmet.nif", archive)
            self.assertIn("Meshes/ScrapRoll/HatStand.nif", archive)
            self.assertEqual({key for key in archive if key.endswith(".wav")}, set(r.MUSIC))
            self.assertEqual(sum(n for _,n in r.TRACKS),324)
            self.assertEqual(len(r.DISTRICTS),23)
            for district in r.DISTRICTS:
                self.assertIn(f"Meshes/ScrapRoll/{district}.nif",archive)
            self.assertIn("docs/SCALE.md",archive)
            self.assertIn(b"MassGIS",archive["docs/SCALE.md"])
            self.assertIn(b"28.12 km",archive["docs/SCALE.md"])

    def test_strict_paths_and_excluded_inputs(self):
        for name in ("", "/file", "a\\b", "dir/.", "..", "a/../b", "C:/file", "dir//a", "NUL.txt",
                     "dir/COM5.exe", "dir/name.", "s/name:stream", "a\nb"):
            with self.subTest(name=name), self.assertRaises(r.InvalidBuild):
                r.canonical(name)
        with self.assertRaises(r.InvalidBuild):
            r.order(["a.txt", "A.txt"])
        for path in ("dist", "build/Arcade/zips", "build/Expanded", "standalone/Data"):
            with self.subTest(path=path), self.assertRaises(r.InvalidBuild):
                r.destination(path, True)
        root = self.sandbox()
        for path in ("Test.dll", "Fallout4.esm", "Interface/ScrapRollHud.swf", "F4SE/Plugins/HeadlessHarness.dll",
                     "Meshes/Actors/Other.nif", "Scripts/TestProbe.pex", "secret.txt"):
            file = root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"unexpected")
            with self.subTest(file=path), self.assertRaisesRegex(r.InvalidBuild, "Unapproved staged file"):
                r.inventory(root)
            file.unlink()
        with self.assertRaisesRegex(r.InvalidBuild, "Missing staged files"):
            r.inventory(root)

    def test_hardlink_refusal(self):
        scratch = self.sandbox()
        actual = scratch / "user-file"
        actual.write_bytes(b"do not overwrite")
        archive = scratch / r.OUTPUTS[0]
        try:
            os.link(actual, archive)
        except OSError as exc:
            self.skipTest(str(exc))
        with self.assertRaises(r.InvalidBuild):
            r.destination(scratch, True)
        self.assertEqual(actual.read_bytes(), b"do not overwrite")

    def test_plugin_record_validation(self):
        name = "ScrapRoll.esp"
        blob = self.core[name]
        group = blob.index(b"GRUP")
        bad_id = bytearray(blob)
        struct.pack_into("<I", bad_id, group + 24 + 12, 0x800)
        for changed in (blob.replace(b"Fallout4.esm", b"Unknown0.esm"), blob[:-1], bytes(bad_id),
                        b"XXXX" + blob[4:]):
            with self.assertRaises(r.InvalidBuild):
                r.plugin(name, changed)
        name = "ScrapRollCostume.esl"
        wrong = self.core[name].replace(b"Wear\\HelmetGO.nif", b"Wear\\PackTest.nif")
        self.assertNotEqual(wrong, self.core[name])
        with self.assertRaises(r.InvalidBuild):
            r.models({**self.plugins, name:r.plugin(name, wrong)}, self.kit)

    def test_single_plugin_layout(self):
        with self.assertRaises(r.InvalidBuild):
            r.canonical("Other Mod - Main.ba2")
        for k in r.ARCHIVES:
            self.assertEqual(r.canonical(k), k)
        key = "Scripts/ScrapRollRun.pex"
        for retired in ("ScrapRollYard.esp", "ScrapRollCostume.esl"):
            corrupt = {**self.full, key:self.full[key] + retired.encode("ascii")}
            with self.assertRaisesRegex(r.InvalidBuild, "Retired plugin"):
                r.script_checks(corrupt)

    def test_stale_pair(self):
        for name in r.EXTRA:
            with self.subTest(name=name), self.assertRaises(r.InvalidBuild):
                r.expanded_checks(self.plugins, {**self.full, name:self.full[name][:-1]}, self.summary)
        with self.assertRaises(r.InvalidBuild):
            r.expanded_checks(self.plugins, self.full, {**self.summary, "rows": self.summary["rows"] - 1})

    def test_appended_hook_and_wrong_animation(self):
        key = "Scripts/ScrapRollRun.pex"
        blob = self.core[key].replace(b"ScoreItem", b"ProbeItem")
        self.assertNotEqual(blob, self.core[key])
        with self.assertRaisesRegex(r.InvalidBuild, "Diagnostic or stale methods"):
            r.script_checks({**self.core, key:blob})
        with self.assertRaises(r.InvalidBuild):
            r.media_checks({**self.core, r.POSES[0]:self.core[r.POSES[0]][:-16]})
        for track in r.MUSIC:
            with self.subTest(track=track), self.assertRaises(r.InvalidBuild):
                r.media_checks({**self.core, track:self.core[track][:-16]})

    def test_node_material_and_map_validation(self):
        key = "Meshes/ScrapRoll/Core.nif"
        replaced = self.core[key].replace(b"SRPin5_3", b"XXPin5_3")
        self.assertNotEqual(self.core[key], replaced)
        with self.assertRaisesRegex(r.InvalidBuild, "attachment node"):
            r.mesh_checks({key:replaced}, {key})
        with self.assertRaisesRegex(r.InvalidBuild, "Missing model"):
            r.mesh_checks({}, {key})
        key = "Materials/ScrapRoll/Orange.bgsm"
        with self.assertRaises(r.InvalidBuild):
            r.material_checks({key:self.core[key]}, {key})
        key = "Textures/ScrapRoll/Orange_n.dds"
        with self.assertRaisesRegex(r.InvalidBuild, "mip payload"):
            r.dds_size(key, self.core[key][:-1])

    def test_full_only_download(self):
        folder = self.sandbox()
        digest = r.full_release(folder, self.packages)
        self.assertEqual([p.name for p in folder.iterdir()], [r.OUTPUTS[1]])
        self.assertEqual(digest, r.full_release(folder, self.packages, check=True))
        with zipfile.ZipFile(folder / r.OUTPUTS[1]) as z:
            self.assertEqual(set(z.namelist())-set(r.GUIDES), {"ScrapRoll.esp", *r.ARCHIVES})
            self.assertEqual(struct.unpack_from("<I", z.read("ScrapRoll.esp"), 8)[0], 0)
            for name, kind in zip(r.ARCHIVES, (b"GNRL", b"DX10"), strict=True):
                with z.open(name) as f:
                    self.assertEqual(f.read(12), b"BTDX" + struct.pack("<I", 1) + kind)
        other = folder / r.OUTPUTS[0]
        other.write_bytes(b"existing unrelated ZIP")
        with self.assertRaisesRegex(r.InvalidBuild, "clean directory"):
            r.full_release(folder, self.packages)
        self.assertEqual(other.read_bytes(), b"existing unrelated ZIP")

    def test_publication_rollback(self):
        folder = self.sandbox()
        old = {name:b"prior release " + name.encode("ascii") for name in (*r.OUTPUTS, r.SUMS)}
        for name, data in old.items():
            (folder / name).write_bytes(data)
        replace = os.replace

        def busy(src, dst):
            if dst.name == r.OUTPUTS[1]:
                raise PermissionError("archive locked")
            replace(src, dst)

        tiny = {name:{"stub.txt":b"test"} for name in r.OUTPUTS}
        with patch.object(r.os, "replace", busy), self.assertRaises(PermissionError):
            r.publish(folder, tiny)
        self.assertEqual({p.name:p.read_bytes() for p in folder.iterdir()}, old)

    def test_reproducible_full_archives_and_standalone_builder(self):
        folder, second = self.sandbox(), self.sandbox()
        r.publish(folder, self.packages)
        digest = []
        for name, files in self.packages.items():
            r.write_zip(second / name, dict(reversed(list(files.items()))))
            check = sha256((second / name).read_bytes()).hexdigest()
            self.assertEqual(sha256((folder / name).read_bytes()).hexdigest(), check)
            digest.append(f"{check}  {name}\n")
            with zipfile.ZipFile(folder / name) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(set(archive.namelist()), set(files))
                if name == r.OUTPUTS[-1]:
                    target = folder / "builder"
                    archive.extractall(target)
        self.assertEqual((folder / r.SUMS).read_bytes(), "".join(digest).encode("ascii"))
        result = subprocess.run([sys.executable, "-I", "-B", "-S", "BuildCatalog.py", "--help"],
                                cwd=target, capture_output=True, check=True, timeout=30)
        self.assertIn(b"--data", result.stdout)
        self.assertIn(b"--plugin", result.stdout)
        with zipfile.ZipFile(folder / r.OUTPUTS[-1], "a") as archive:
            archive.writestr("unexpected.txt", b"bad")
        with self.assertRaisesRegex(r.InvalidBuild, "Wrong contents"):
            r.check_zip(folder / r.OUTPUTS[-1], self.kit)


if __name__ == "__main__":
    unittest.main(verbosity=2)
