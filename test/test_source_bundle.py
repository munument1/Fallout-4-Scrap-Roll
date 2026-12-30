"""Check the source ZIP in disposable directories without opening Fallout 4 assets."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools"))
import source_bundle as sb


class Sources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = sb.gather()

    def test_inputs_and_exclusions(self):
        self.assertEqual(set(self.files), sb.SOURCE | set(sb.SHARED))
        self.assertEqual(len([name for name in self.files if name.endswith(".png")]), 56)
        for key in self.files:
            self.assertIn(Path(key).suffix, {".md", ".py", ".json", ".txt", ".png", ".wav", ".mp3", ".in", ".psc"})
            self.assertNotIn(key.split("/")[0], {"build", "dist", "qa", "standalone", "src", "static_scan"})
        self.assertTrue(set(sb.release.BUILDER).issubset(self.files))
        self.assertNotIn("papyrus/ScrapRollLots.psc",self.files)
        self.assertTrue({"tools/lot_titles.py","tools/world_zones.py","tools/dlc_boards.py",
                         "tools/pile.py","art/shell/prompts.json"}.issubset(self.files))
        self.assertTrue({"docs/SCALE.md","tools/boston_scale.py","art/boston-land.json",
                         "tools/districts.py","tools/districts_qa.py","test/hud_units.py",
                         "test/district_labels.py", "tools/harbor_blend.py", "test/test_ground_edges.py",
                         "test/test_drive_pex.py", "test/ground_anchors.py", "test/ground_reference.py"}.issubset(self.files))
        self.assertIn(b'"gate_m":28120',self.files["art/boston-land.json"])
        self.assertTrue({"build_all.py", "tools/source_bundle.py", "test/test_source_bundle.py", "test/static_pickups.py",
                         "docs/BUILD.md", "audio/Rollout.wav", "audio/Rollout.mp3"}.issubset(self.files))
        self.assertFalse({"test/lab.py", "test/play.py", "test/session.py", "test/make_probe.py"} & self.files.keys())

    def test_malformed_sources_fail(self):
        with self.assertRaises(sb.release.InvalidBuild):
            sb.verify_inputs({**self.files, "qa/game/private.png":b"x"})
        with self.assertRaises(sb.release.InvalidBuild):
            sb.check_png("truncated", self.files["art/green_d.png"][:-6])
        path = b"Q:" + b"/Users" + b"/example"
        with self.assertRaises(sb.release.InvalidBuild):
            sb.portable("readme", path)
        fallback = b'CAP = P.home()/"temp/example/Caprica.exe"'
        self.assertEqual(sb.portable("tools/pap.py", fallback), b'CAP = "Caprica.exe"')

    def test_extraction_and_readback(self):
        preview = sb.destination(ROOT / "build/source-preview")
        preview.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(prefix=".check-", dir=preview) as scratch:
            out = Path(scratch)
            sb.publish(out, self.files)
            shot = out / sb.NAME
            expected = f"{sha256(shot.read_bytes()).hexdigest()}  {shot.name}\n".encode("ascii")
            self.assertEqual((out / sb.DIGEST).read_bytes(), expected)
            root = out / "checkout"
            with ZipFile(shot) as archive:
                self.assertEqual(set(archive.namelist()), set(self.files))
                archive.extractall(root)
            self.assertTrue(all(p.is_relative_to(root) for p in sb.source_paths(root).values()))
            self.assertEqual(sb.gather(root), self.files)
            for args in (["build_all.py", "--help"], ["BuildCatalog.py", "--help"],
                         ["tools/release.py", "--help"], ["tools/source_bundle.py", "--check", "--out", str(out)]):
                result = subprocess.run([sys.executable, "-I", "-B", "-S", *args], cwd=root,
                                        capture_output=True, timeout=120)
                self.assertEqual(result.returncode, 0, result.stderr.decode("utf8", errors="replace"))
            self.assertFalse(any((root / name).exists() for name in ("qa", "build", "dist", "standalone")))
            (out / sb.DIGEST).write_bytes(b"mismatch\n")
            with self.assertRaisesRegex(sb.release.InvalidBuild, "checksum mismatch"):
                sb.verify(out, self.files)


if __name__ == "__main__":
    unittest.main(verbosity=2)
