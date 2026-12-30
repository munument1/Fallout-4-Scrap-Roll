"""Exercise the region list offline. --compile-fixtures also runs real Papyrus.

The optional compiler pass requires the travel and arcade build inputs. It
emits only short-lived fixtures in build/extra-checks, never a game install.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT/"tools"), str(ROOT/"travel")]
import regions


def listings(count):
    """Dotted stems deliberately share names across regular and light plugins."""
    rows = []
    for i in range(count):
        rows.append({
            "label": "Joe's Pier & Docks (West)" if i == 0 else f"Island {i+1:02d}",
            "plugin": ("O'Brien.Coast + West.ESP", "O'Brien.Coast + West.esl", "Port.esm")[i%3],
            "marker": f"{0x901+i//3:06X}", "world": "000800",
            "offset": [i/10, -384, 384] if i else [0.02345, 198.125, -4],
            "heading": (-1, 0, 359.9999, 183.75)[i%4],
        })
    return rows


class RegionData(unittest.TestCase):
    def test_example(self):
        example = ROOT/"travel/regions.example.json"
        rows = regions.read(example)
        guide = (ROOT/"docs/REGIONS.md").read_text("utf8")
        block = guide.partition("```json\n")[2].partition("\n```")[0]
        self.assertEqual(json.loads(block), json.loads(example.read_text("utf8")))
        self.assertEqual(rows, [
            dict(label="Red Rocket", plugin="Fallout4.esm", marker=0x1647E8,
                 world=0x3C, vector=(0, 0, 0, -1), code=5),
            dict(label="Example Island", plugin="ExampleIsland.esp", marker=0x805,
                 world=0x800, vector=(0, 0, 8, 45), code=6),
        ])
        self.assertLessEqual(len(regions.read()), 72)

    def test_json_shape(self):
        row = listings(1)[0]
        for bad in (None, "", {}, [False], [123], [[row]], [dict(row, cell="0")],
                    listings(73), *[[{k: v for k, v in row.items() if k != field}]
                                    for field in ("world", "marker", "plugin", "label")]):
            with self.subTest(kind=type(bad), size=len(str(bad))), self.assertRaises(ValueError):
                regions.validate(bad)
        for text in ('[', '[{},]'):
            with self.subTest(text=text), patch.object(Path, "read_text", return_value=text):
                with self.assertRaises(json.JSONDecodeError):
                    regions.read()
        # With the last value retained, each of these would otherwise pass.
        base = '{"label":"Pier","plugin":"Island.esp","marker":"901","world":"800"'
        for extra in ('"label":"Dock"', '"mar\\u006ber":"902"'):
            text = '[' + base + ',' + extra + '}]'
            with self.subTest(text=text), patch.object(Path, "read_text", return_value=text):
                with self.assertRaisesRegex(ValueError, "Duplicate key"):
                    regions.read()

    def test_numeric_and_form_boundaries(self):
        row = listings(1)[0]
        for field in ("world", "marker"):
            for val in (None, 12, False, "", "0", "000000", "0x034", "-1", " 123",
                        "0000001", "FE001805", "01000805", "1000000", "AAAAG", "1.5", "12\n"):
                with self.subTest(field=field, val=val), self.assertRaises(ValueError):
                    regions.validate([dict(row, **{field:val})])
            with self.assertRaises(ValueError):
                regions.validate([dict(row, plugin="Map.EsL", **{field:"001000"})])
        self.assertEqual(regions.validate([dict(row, marker="fFFfff")])[0]["marker"], 0xFFFFFF)
        self.assertEqual(regions.validate([dict(row, plugin="Map.ESL", marker="Fff")])[0]["marker"], 4095)
        for xyz in (None, True, (), [1, 2], [1, 2, 3, 4], "xyz", [384.01, 0, 0],
                    [0, -384.0001, 0], [0, 0, False], [0, 0, "1"], [10**400, 0, 0],
                    [0, float("inf"), 0], [0, 0, float("nan")]):
            with self.subTest(offset=xyz), self.assertRaises(ValueError):
                regions.validate([dict(row, offset=xyz)])
        for yaw in (None, False, "0", -1.0001, -.001, 359.99999, 360, 400,
                    float("nan"), float("inf")):
            with self.subTest(heading=yaw), self.assertRaises(ValueError):
                regions.validate([dict(row, heading=yaw)])
        for yaw in (-1, 0, 359.9999):
            vector = regions.validate([dict(row, offset=[-384, 384, 0], heading=yaw)])[0]["vector"]
            self.assertEqual(vector, (-384, 384, 0, yaw))

    def test_names_and_code_boundaries(self):
        row = listings(1)[0]
        for label in ("", "a"*28, " left", "right ", "_here", "Port\nBay", "A\tB", "A\u0000B",
                      "Bây", 'N"EW', "A\\B", "A@LABELS@", "Markup <b>", "A%1", "Next",
                      "back", "sCrAp YaRd", "More regions", "Keep rolling", "RESUME MAP",
                      "commonwealth", "Far Harbor", "Nuka-World", 4, None):
            with self.subTest(label=label), self.assertRaises(ValueError):
                regions.validate([dict(row, label=label)])
        for plugin in ("", " A.esp", "a.esp ", "a.exe", "..\\foo.esp", "mods/hi.esm", "a..b.esp",
                       "Folder:Map.esm", 'a".esm', "a\nb.esp", "a@.esm", "Map.eſp", "İsland.esp",
                       "A"*107+".esp", "é.esm", "a\0.esp", None, 1):
            with self.subTest(plugin=plugin), self.assertRaises(ValueError):
                regions.validate([dict(row, plugin=plugin)])
        for plugin in ("ScrapRoll.esp", "ScrapRollArcade.esp", "ScrapRollYard.esp", "ScrapRollAtlas.esp",
                       "ScrapRollExtras.esp", "ScrapRollQuiet.esl", "ScrapRollCostume.esl"):
            for spelling in (plugin, plugin.upper(), plugin.lower()):
                with self.subTest(plugin=spelling), self.assertRaises(ValueError):
                    regions.validate([dict(row, plugin=spelling, marker="901", world="3C")])
        self.assertEqual(len(regions.validate([dict(row, label="B"*27, plugin="A"*106+".esm")])), 1)
        for other in (dict(row, label=row["label"].upper(), marker="903"),
                      dict(row, label="Other", plugin=row["plugin"].lower(), marker="901")):
            with self.assertRaises(ValueError):
                regions.validate([row, other])
        with self.assertRaises(ValueError):
            regions.validate([dict(row, world="901")])
        # Whitelisted punctuation remains literal in both quoted Papyrus strings.
        data = regions.blocks(regions.validate([row]))
        self.assertIn('Return "Joe\'s Pier & Docks (West)"', data["REGION_NAMES"])
        self.assertEqual(data["EXTRA_LOOKUP"].count('"O\'Brien.Coast + West.ESP"'), 2)
        self.assertIn("RegionalLanding(0x000901, 0x000800, 4, 0.0234, 198.1250, -4.0000, -1.0000)",
                      data["REGION_GO"])

    def test_every_page_count(self):
        for size in range(73):
            records = regions.validate(listings(size))
            rows = []
            regions.menus(lambda *args: rows.append(args), records)
            pages = (size+5)//6
            with self.subTest(size=size):
                self.assertEqual([r[0] for r in rows], [0x83B, 0x83C, *range(0x870, 0x870+pages)])
                self.assertEqual([r["code"] for r in records], list(range(5, size+5)))
                self.assertEqual(regions.blocks(records)["ADDITIONS"], str(size))
                for i, destination in enumerate(("Scrap Yard", "Resume map")):
                    choices = ["Keep rolling", "Commonwealth", "Far Harbor", "Nuka-World", destination]
                    self.assertEqual(rows[i][-1], choices + (["More regions"] if size else []))
                for i, row in enumerate(rows[2:]):
                    options = ["Back", *[r["label"] for r in records[i*6:i*6+6]]]
                    self.assertEqual(row[-1], options + (["Next"] if i+1 < pages else []))
                    self.assertLessEqual(len(row[-1]), 8)


def compile_fixtures(quest):
    """Build executable variants without writing the generator's normal outputs."""
    import arcade
    import build_routes as compiler
    import verify_routes as checks
    scratch = ROOT/"build/extra-checks"
    scratch.mkdir(parents=True, exist_ok=True)
    quest_bytes = quest.read_bytes()
    with tempfile.TemporaryDirectory(dir=scratch, prefix="f8-") as td:
        wd = Path(td)
        compiler.declarations(wd, compiler.APIS)
        (wd/"flags.flg").write_text("Flag Hidden 0\nFlag Conditional 1\n", "utf8")
        (wd/"ScrapRollArcade.psc").write_text(compiler.arcade_script(), "utf8")
        shutil.copyfile(compiler.HERE/"ScrapRollTravel.psc", wd/"ScrapRollTravel.psc")
        for rows in (regions.read(ROOT/"travel/regions.example.json"),
                     regions.validate(listings(7)), regions.validate(listings(72))):
            with patch.object(regions, "read", return_value=rows), patch.object(arcade, "OUT", wd):
                code = compiler.produce()
                arcade.build([])  # Only the actual menu records are needed.
            (wd/compiler.PSC.name).write_text(code, "utf8")
            pex = wd/compiler.PEX.name
            if pex.exists():
                pex.unlink()
            subprocess.run([str(compiler.CAPRICA.resolve()), "-g", "fallout4", "-r", "--final",
                            "--enable-debug-info=0", "-f", "flags.flg", "--async-read=0", "--async-write=0",
                            compiler.PSC.name], cwd=wd, check=True)
            raw = compiler.clean(pex.read_bytes(), compiler.NAME, compiler.FUNCTIONS)
            compiler.verify_routes_pex(raw, rows)
            report = checks.test_f8(quest_bytes, raw, wd/"ScrapRoll.esp", rows, fixtures=True)
            print("PASS compiled F8 fixture", report, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compile-fixtures", action="store_true",
                        help="Use Caprica, the game data and staged travel scripts for PEX checks.")
    parser.add_argument("--quest", type=Path, default=ROOT/"build/Arcade/Scripts/ScrapRollRun.pex")
    args = parser.parse_args()
    if not unittest.main(argv=[sys.argv[0]], exit=False).result.wasSuccessful():
        raise SystemExit(1)
    if args.compile_fixtures:
        compile_fixtures(args.quest)
