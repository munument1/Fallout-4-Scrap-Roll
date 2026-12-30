"""Check the compiled HUD functions without launching the game.

Run python -B test/hud_units.py with CAPRICA set to the compiler executable
or use --pex PATH to check an existing HUD PEX. The shared Sim interpreter
reads the Arcade test fixtures. Compilation only writes into a temporary folder.
"""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
import mechanics as core
from pap import CAP

MAX_INT = 2**31 - 1


def compile_hud():
    with TemporaryDirectory(prefix="scrap-roll-hud-") as tmp:
        work = Path(tmp)
        (work / "flags.flg").write_text("Flag Hidden 0\n", encoding="utf8")
        (work / "ScriptObject.psc").write_text("Scriptname ScriptObject Native\n", encoding="utf8")
        (work / "Debug.psc").write_text(
            "Scriptname Debug Native\n"
            "Function Notification(string text) Global Native\n"
            "Function MessageBox(string text) Global Native\n", encoding="utf8")
        source = core.ROOT / "papyrus/ScrapRollHud.psc"
        shutil.copyfile(source, work / source.name)
        cmd = [str(CAP.resolve() if CAP.is_file() else CAP), "-g", "fallout4", "-r", "--final",
               "--enable-debug-info=0", "-f", "flags.flg", "--async-read=0", "--async-write=0",
               source.name]
        result = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(result.stdout.decode("utf8", "replace"))
        return core.Pex((work / "ScrapRollHud.pex").read_bytes())


def checked(value):
    assert -2**31 <= value <= MAX_INT, ("Papyrus integer overflow", value)
    return value


def checked_cast(kind, value, cast=core.cast):
    result = cast(kind, value)
    return checked(result) if kind.lower() == "int" else result


class Hud(core.Sim):
    def __init__(self, script):
        assert script.name == "ScrapRollHud"
        self.script, self.state, self.outputs = script, {}, []

    def run(self, name, *args):
        return self.execute(self.script, name, args)

    def static(self, cls, fn, args):
        if cls.lower() == "scraprollhud":
            return self.run(fn, *args)
        assert cls.lower() == "debug" and fn in ("Notification", "MessageBox") and len(args) == 1
        self.outputs.append((fn, args[0]))

    def message(self, name, args, text):
        self.outputs.clear()
        self.run(name, *args)
        expected = "Notification" if name == "Notify" else "MessageBox"
        assert self.outputs == [(expected, text)], (name, args, self.outputs)


def expected_cm(cm):
    cm = max(cm, 0)
    value, unit = (cm, "m") if cm < 100_000 else ((cm + 500) // 1000, "km")
    return f"{value // 100}.{value % 100:02d} {unit}"


def distances(hud):
    # All centimetres through the first kilometre. Check both signs and the
    # entire final rounding interval near the signed integer limit.
    centimetres = [-2**31, -1, *range(100_001), *range(MAX_INT-1000, MAX_INT+1)]
    for cm in centimetres:
        assert hud.run("LengthCM", cm) == expected_cm(cm), cm
    # One centimetre on either side of every ten-metre midpoint up to 100 km.
    midpoints = range(100_500, 10_000_000, 1000)
    for midpoint in midpoints:
        for cm in (midpoint-1, midpoint, midpoint+1):
            expected = expected_cm(cm)
            assert hud.run("LengthCM", cm) == expected, cm
            assert hud.run("LengthM", cm / 100.) == expected, cm
    tests = (
        (-30_000_000, "0.00 m"), (-.001, "0.00 m"), (0., "0.00 m"),
        (.004, "0.00 m"), (.005, "0.01 m"), (.18, "0.18 m"),
        (.994, "0.99 m"), (.995, "1.00 m"), (9.995, "10.00 m"),
        (999.99, "999.99 m"), (999.994, "999.99 m"), (999.995, "1.00 km"),
        (1_000., "1.00 km"), (1_004.999, "1.00 km"), (1_005., "1.01 km"),
        (1_995., "2.00 km"), (25_390., "25.39 km"), (100_000., "100.00 km"),
        (21_474_836., "21474.84 km"), (29_999_994., "29999.99 km"),
        (29_999_996., "30000.00 km"), (30_000_000., "30000.00 km"),
    )
    for metres, result in tests:
        actual = hud.run("LengthM", metres)
        assert actual == result, (metres, actual, result)
    assert not hud.outputs
    return len(centimetres) + 6*len(midpoints) + len(tests)


def displays(hud):
    for sec, clock in ((-1, "00:00"), (0, "00:00"), (59, "00:59"), (60, "01:00"),
                       (180, "03:00"), (3600, "60:00"), (MAX_INT, "35791394:07")):
        assert hud.run("Clock", sec) == clock
    assert hud.run("Items", 1) == "1 item" and hud.run("Items", MAX_INT) == "2147483647 items"
    hud.message("Notify", (False, 2, .18, 1, "구부러진 깡통", ""),
                "0.18 m    00:02    + 구부러진 깡통")
    hud.message("Notify", (True, 65, 25_390., 17, "灯台", ""),
                "25.39 km    01:05    + 灯台")
    hud.message("Notify", (True, 5, 1_005., 20, "Lamp", "Ready!"),
                "1.01 km    00:05    Ready!")
    hud.message("Notify", (True, 0, 100_000., 20, "", ""),
                "100.00 km    00:00 left    20 items")
    hud.message("Notify", (False, 7, 999.99, 1, "", ""),
                "999.99 m    00:07    1 item")
    # One native result dialog remains available for a manual screenshot.
    hud.message("ShowResult", (True, 0, 25_390., 42, "CITY", "Boston", 2_539_500, 180, False, .18, False),
                "SCRAP ROLL    /    TIME ATTACK    03:00\nBoston\n\n"
                "25.39 km    /    42 items    /    CITY\nStart  0.18 m    /    Best  25.40 km")
    hud.message("ShowResult", (False, 59, 999.99, 1, "", "Here", 0, 180, False, .5, False),
                "SCRAP ROLL    /    FREE PLAY    00:59\nHere\n\n999.99 m    /    1 item\nStart  0.50 m")
    hud.message("ShowResult", (False, 75, 30_000_000., MAX_INT, "", "Here", MAX_INT, 180, True, 1000., False),
                "SCRAP ROLL    /    SCAVENGE    01:15\nHere\n\n30000.00 km    /    2147483647 items"
                "\nStart  1.00 km    /    Best  21474.84 km")
    hud.message("ShowResult", (True, 143, .61, 25, "TOOLS", "Here", 0, 180, False, .18, True),
                "SCRAP ROLL    /    TIME ATTACK\nEARLY FINISH    00:37\nHere\n\n"
                "0.61 m    /    25 items    /    TOOLS\nStart  0.18 m\n\nConfirm to return to the main menu.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pex", type=Path)
    args = parser.parse_args()
    hud = Hud(core.Pex(args.pex.read_bytes()) if args.pex else compile_hud())
    # The shared interpreter uses Python integers. Fail on any out-of-range
    # intermediate instead of letting arbitrary precision conceal a VM overflow.
    ops = {k: (lambda a, b, op=op: checked(op(a, b))) for k, op in core.OPS.items() if k.startswith("I")}
    with patch.object(core, "cast", checked_cast), patch.dict(core.OPS, ops):
        count = distances(hud)
        displays(hud)
    print(f"HUD PEX passed {count:,} distance checks, clock, counts, 5 notifications and 4 results.")


if __name__ == "__main__":
    main()
