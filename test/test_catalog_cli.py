"""Run isolated CLI tests. Pass --data for a real base game + six DLC build."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "catalog-cli"
REAL_DATA = None
KIT = ("BuildCatalog.py", "extensions/__init__.py", "extensions/catalog.py", "extensions/actor_zones.py",
       "extensions/screen.py", "extensions/make_extras.py", "extensions/core_ids.json",
       "extensions/README.md", "tools/atlas.py", "tools/contact.py")
STOCK = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm",
         "DLCworkshop02.esm", "DLCworkshop03.esm", "DLCNukaWorld.esm")
NAMES = ("ScrapRollExtras.esp", "ScrapRollAtlas.esp")
ZIP_NAME = "ScrapRollCatalog.zip"
WORD = struct.Struct("<I")


def field(tag, data):
    return struct.pack("<4sH", tag, len(data)) + data


def record(tag, fid, payload, flags=0):
    return struct.pack("<4sIIIIHH", tag, len(payload), flags, fid, 0, 131, 0) + payload


def fixture(path, nickname, fid, masters=(), flags=0):
    """A tiny synthetic junk plugin and fake filename for catalog lookup only."""
    header = field(b"HEDR", struct.pack("<fII", 1., 2, 0x900))
    for name in masters:
        header += field(b"MAST", name.encode() + b"\0") + field(b"DATA", bytes(8))
    model = path.parent / "Meshes" / "Props" / (nickname + ".nif")
    model.parent.mkdir(parents=True, exist_ok=True)
    model.write_bytes(b"Synthetic file for a filename check")
    data = (field(b"EDID", nickname.encode() + b"\0")
            + field(b"OBND", struct.pack("<6h", -3, -4, 0, 3, 4, 5))
            + field(b"FULL", b"Tin\0")
            + field(b"CVPA", struct.pack("<Ii", 0x123, 1))
            + field(b"MODL", ("Props\\" + nickname + ".nif\0").encode()))
    child = record(b"MISC", fid, data)
    group = struct.pack("<4sI4sIII", b"GRUP", 24 + len(child), b"MISC", 0, 0, 0)
    path.write_bytes(record(b"TES4", 0, header, flags) + group + child)


def subrecords(raw):
    p = 0
    while p < len(raw):
        tag, size = struct.unpack_from("<4sH", raw, p)
        end = p + 6 + size
        if end > len(raw):
            raise ValueError("Invalid subrecord size")
        yield tag, raw[p + 6:end]
        p = end


def read_plugin(case, raw, groups):
    """Independently walk the generated flat TES4 groups without loading the game."""
    tag, size, flags, form = struct.unpack_from("<4sIII", raw)
    case.assertEqual((tag, flags, form), (b"TES4", 0, 0))
    p = 24 + size
    header = list(subrecords(raw[24:p]))
    version, count, _ = struct.unpack("<fII", dict(header)[b"HEDR"])
    case.assertEqual(version, 1.)
    masters = [v[:-1].decode() for k, v in header if k == b"MAST"]
    result = {}
    actual = []
    while p < len(raw):
        tag, size, kind, level = struct.unpack_from("<4sI4sI", raw, p)
        case.assertEqual((tag, level), (b"GRUP", 0))
        case.assertGreaterEqual(size, 24)
        stop = p + size
        case.assertLessEqual(stop, len(raw))
        p += 24
        actual.append(kind)
        while p < stop:
            sig, n, flags, fid = struct.unpack_from("<4sIII", raw, p)
            case.assertEqual((sig, flags, fid >> 24), (kind, 0, len(masters)))
            case.assertNotIn(fid, result)
            case.assertLessEqual(p + 24 + n, stop)
            result[fid] = (sig, list(subrecords(raw[p + 24:p + 24 + n])))
            p += 24 + n
        case.assertEqual(p, stop)
    case.assertEqual(actual, groups)
    case.assertEqual(count, len(result) + len(actual))
    return masters, result


def form_lists(records):
    return {fid & 0xFFFFFF: [WORD.unpack(v)[0] for tag, v in parts if tag == b"LNAM"]
            for fid, (kind, parts) in records.items() if kind == b"FLST"}


class CatalogCLI(unittest.TestCase):
    def setUp(self):
        OUT.mkdir(parents=True, exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=OUT, prefix="cli-test-")
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.kit = self.tmp / "Portable kit"
        for name in KIT:
            to = self.kit / name
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, to)
        self.data = self.tmp / "Game" / "Data"
        self.mod = self.tmp / "Mod folder"
        fixture(self.data / STOCK[0], "Tin", 0x800, flags=1)
        fixture(self.data / STOCK[1], "Bowl", 0x01000800, STOCK[:1], 1)
        fixture(self.mod / "Addon.esl", "Can", 0x01000025, STOCK[:1], 0x201)
        fixture(self.mod / "Extra.esp", "Plate", 0x02004620, [STOCK[0], "Addon.esl"])

    def cli(self, *args, error=False):
        # No site packages, project test fixtures, SDK or inherited PYTHONPATH.
        command = [sys.executable, "-I", "-S", "-B", str(self.kit / "BuildCatalog.py")]
        run = subprocess.run(command + [str(a) for a in args], cwd=self.tmp, capture_output=True,
                             text=True, errors="replace", timeout=300)
        self.assertEqual(run.returncode, 2 if error else 0, run.stdout + "\n" + run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        return run.stderr if error else run.stdout

    def inspect(self, path, expected_masters):
        with ZipFile(path) as archive:
            self.assertEqual(archive.namelist(), list(NAMES))
            self.assertIsNone(archive.testzip())
            extras, atlas = (archive.read(name) for name in NAMES)
        masters, base = read_plugin(self, extras, [b"FLST"])
        self.assertEqual(masters, list(expected_masters))
        masters2, companion = read_plugin(self, atlas, [b"KYWD", b"FLST", b"RFCT", b"ARTO"])
        self.assertEqual(masters2, [STOCK[0], NAMES[0]])
        entry, visual = form_lists(base), form_lists(companion)
        self.assertTrue(set(range(0x800, 0x809)) <= set(entry))
        self.assertEqual(list(entry), sorted(entry))
        self.assertEqual(set(visual), {0x810, 0x811, 0x812, *range(0x820, 0x831)})
        rows = [(lst, item) for lst in (0x800, 0x802, 0x803, 0x804) for item in entry[lst]]
        self.assertEqual(len(rows), len({item for _, item in rows}))
        occupied = {item for _, item in rows} | set(entry[0x801])
        for lst in (0x805, 0x806, 0x807, 0x808):
            ids = entry[lst]
            self.assertEqual(ids, sorted(set(ids)))
            self.assertTrue(all((i >> 24) < len(masters) and i & 0xFFFFFF for i in ids))
            self.assertNotIn(7, ids)
            self.assertTrue(occupied.isdisjoint(ids))
            occupied.update(ids)
        names = {fid & 0xFFFFFF: dict(parts)[b"EDID"][:-1].decode()
                 for fid, (_, parts) in base.items()}
        self.assertEqual((names[0x807], names[0x808]), ("ActorWorlds", "ActorCells"))
        sources = set(entry[0x805] + entry[0x806])
        self.assertLessEqual(len(entry[0x807]), 254)
        self.assertLessEqual(len(entry[0x808]), 0xF000)
        worlds = set()
        for number, ids in entry.items():
            if number <= 0x808:
                continue
            self.assertTrue(ids and ids == sorted(set(ids)) and sources.issuperset(ids))
            if number < 0x10000:
                self.assertTrue(0x1000 <= number < 0x1000 + len(entry[0x808]))
                self.assertEqual(names[number], f"ActiveCell{number-0x1000}")
            else:
                w, x, y = (number >> 16)-1, ((number >> 8) & 255)-128, (number & 255)-128
                self.assertEqual(names[number], f"ActiveWorld{w}X{x}Y{y}".replace("-", "M"))
                worlds.add(w)
        self.assertEqual(worlds, set(range(len(entry[0x807]))))
        self.assertTrue(all(0x1000+i in entry for i in range(len(entry[0x808]))))
        for lst in (0x810, 0x811, 0x812):
            self.assertEqual(len(visual[lst]), len(rows))
        mapped = {}
        for idx, (_, source) in enumerate(rows):
            self.assertLess(source >> 24, len(masters))
            effect, metric, family = (visual[lst][idx] for lst in (0x810, 0x811, 0x812))
            self.assertEqual(companion[family][0], b"KYWD")
            self.assertEqual(companion[metric][0], b"KYWD")
            if effect == 0x0200080E:
                self.assertEqual(metric, effect)
                continue
            self.assertEqual(effect & 0xFFFF, idx)
            self.assertEqual(companion[effect][0], b"RFCT")
            art, shader, flags = struct.unpack("<III", dict(companion[effect][1])[b"DATA"])
            self.assertEqual((art, shader, flags), (0x02780000 + idx, 0, 4))
            self.assertEqual(companion[art][0], b"ARTO")
            fields = dict(companion[art][1])
            self.assertEqual(set(fields), {b"EDID", b"OBND", b"MODL", b"MODT", b"DNAM"})
            self.assertEqual(fields[b"EDID"], f"SRVisual_{idx:05d}\0".encode())
            self.assertEqual(fields[b"DNAM"], WORD.pack(1))
            mapped[idx] = (fields[b"MODL"][:-1].decode(), struct.unpack("<6h", fields[b"OBND"]))
        self.assertTrue(mapped)
        choices = set()
        for tier in range(17):
            for effect in visual[0x820 + tier]:
                idx = effect & 0xFFFF
                self.assertEqual(effect, visual[0x810][idx])
                self.assertEqual(((effect >> 16 & 0xFF) - 1) // 7, tier)
                model = mapped[idx][0].casefold()
                self.assertNotIn(model, choices)
                choices.add(model)
        self.assertEqual(choices, {model.casefold() for model, _ in mapped.values()})
        return rows, mapped, len(choices)

    def test_automatic_selection_and_default_output(self):
        self.cli("--data", self.data, "--data", self.mod)
        output = self.kit / "build" / "catalog-cli" / ZIP_NAME
        rows, _, _ = self.inspect(output, STOCK[:2])
        self.assertEqual(rows, [(0x800, 0x800), (0x800, 0x01000800)])
        self.assertEqual(list(output.parent.iterdir()), [output])

    def test_explicit_plugins_and_repeatability(self):
        target = self.tmp / "Install archive.zip"
        args = ["--data", self.data, "--data", self.mod, "--no-auto-dlc",
                "--plugin", STOCK[0], "--plugin", "Addon.esl", "--plugin", "Extra.esp"]
        self.cli(*args, "--output", target)
        rows, mapped, _ = self.inspect(target, [STOCK[0], "Addon.esl", "Extra.esp"])
        self.assertEqual([item for _, item in rows], [0x800, 0x01000025, 0x02004620])
        self.assertEqual(mapped[1][0], r"Props\Can.nif")
        self.assertEqual(mapped[2][0], r"Props\Plate.nif")
        original = target.read_bytes()
        self.cli(*args, "--out", target)
        self.assertEqual(target.read_bytes(), original)
        self.cli(*args, "--max-junk", "1", "--out", self.tmp / "Short")
        self.inspect(self.tmp / "Short" / ZIP_NAME, STOCK[:1])

    def test_no_writes_to_inputs_or_partial_archives(self):
        for invalid in (self.data / "Subfolder", self.mod / "Archive.zip"):
            self.cli("--data", self.data, "--data", self.mod, "--out", invalid, error=True)
            self.assertFalse(invalid.exists())
        target = self.tmp / "Previous.zip"
        target.write_bytes(b"preserve previous output")
        for arg in (["--plugin", "missing.esp"], ["--plugin", NAMES[1]],
                    ["--plugin", NAMES[0]], ["--max-junk", "-1"], ["--max-junk", "0"]):
            self.cli("--data", self.data, *arg, "--out", target, error=True)
            self.assertEqual(target.read_bytes(), b"preserve previous output")

    def test_installed_six_dlc(self):
        if REAL_DATA is None:
            self.skipTest("Pass --data to build against Fallout4.esm and all six DLC")
        target = OUT / ZIP_NAME
        result = self.cli("--data", REAL_DATA, "--out", target)
        rows, mapped, distinct = self.inspect(target, STOCK)
        # Resolve every active model against the local source records again.
        sys.path.insert(0, str(ROOT))
        try:
            from extensions.catalog import iter_records, sources
            from extensions.actor_zones import placements
            from extensions.screen import WEAPON_MODELS
        finally:
            del sys.path[0]
        with ZipFile(target) as archive:
            _, base_lists = read_plugin(self, archive.read(NAMES[0]), [b"FLST"])
        actual = form_lists(base_lists)
        actors = list(iter_records(REAL_DATA, STOCK, groups={"NPC_", "LVLN"}))
        for lst, group in ((0x805, "NPC_"), (0x806, "LVLN")):
            expected = sorted(STOCK.index(a.plugin) << 24 | a.form_id for a in actors
                              if a.group == group and (a.plugin, a.form_id) != (STOCK[0], 7))
            self.assertTrue(expected, group)
            self.assertEqual(actual[lst], expected, group)
        # Rebuild each queried neighborhood from source placements, including
        # persistent references that live outside their parent cell's grid.
        def disk(form):
            return STOCK.index(form[0]) << 24 | form[1]
        placed = placements(sources(REAL_DATA, STOCK))
        expected_zones = {}
        for p in placed:
            if p.world is None:
                key = 0x1000 + actual[0x808].index(disk(p.cell))
                expected_zones.setdefault(key, set()).add(disk(p.base))
                continue
            w = actual[0x807].index(disk(p.world)) + 1
            for i in range(-1, 2):
                for j in range(-1, 2):
                    x, y = int(p.x//4096)+i, int(p.y//4096)+j
                    key = (w << 16) | ((x+128) << 8) | (y+128)
                    expected_zones.setdefault(key, set()).add(disk(p.base))
        self.assertEqual(len(placed), 10391)
        self.assertEqual(sum(p.persistent for p in placed), 1155)
        self.assertEqual((len(actual[0x807]), len(actual[0x808]), len(expected_zones)), (10, 386, 4421))
        self.assertEqual({k: v for k,v in actual.items() if k > 0x808},
                         {k: sorted(v) for k,v in expected_zones.items()})
        records = {(r.plugin, r.form_id): r for r in iter_records(REAL_DATA, STOCK)}
        for i, (category, fid) in enumerate(rows):
            key = (STOCK[fid >> 24], fid & 0xFFFFFF)
            base = records[key]
            if i not in mapped:
                continue
            if category == 0x804 and base.plugin == STOCK[0] and base.form_id in WEAPON_MODELS:
                base = records[(STOCK[0], WEAPON_MODELS[base.form_id][1])]
            self.assertEqual(mapped[i], (base.modl, base.obnd), key)
        self.assertIn(str(len(rows)), result)
        self.assertIn(str(len(mapped)), result)
        self.assertIn(str(distinct), result)
        print(result.strip())
        print("ZIP SHA-256", hashlib.sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, help="Installed game Data with all six original DLC")
    args = parser.parse_args()
    if args.data:
        REAL_DATA = args.data.resolve()
    unittest.main(argv=[sys.argv[0]], verbosity=2)
