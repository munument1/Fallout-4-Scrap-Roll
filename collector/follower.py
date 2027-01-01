"""The ball-follow package: gear, one ball model and the native plugin. No quest, no script, no collection."""
from __future__ import annotations

from pathlib import Path

import buildkit as K
import shell
from kit import Model
from models import ell

BALL = "Meshes/ScrapRoll/Collector/Ball.nif"
DLL = "F4SE/Plugins/ScrapRollCollector.dll"
UPRIGHT = (1, 0, 0, 0, 1, 0, 0, 0, 1)


def marked_ball():
    """Test only. Green spots show the turn of a plain ball, and SRCMark is its north pole for the measurements."""
    m = Model("SRCMarkedBall")
    ell(m, "Orange", (0, 0, 0), 64., 72, 36)
    for axis in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
        ell(m, "Green", tuple(59*a for a in axis), 14., 24, 12)
    return shell.sockets(m.compile(), [("SRCMark", (0, 0, 64), UPRIGHT)])


def build(gear_rows, gear_files, dll: Path | None, marks=False):
    files = dict(gear_files)
    files[BALL] = marked_ball() if marks else shell.mesh()[BALL]
    package = K.package(list(gear_rows), files)
    assert b"VMAD" not in package[K.PLUGIN]
    if dll:
        package[DLL] = dll.read_bytes()
        assert package[DLL][:2] == b"MZ"
    return package
