"""The playable package: gear, ball, hold, the lists of things that may be collected, one script and the native plugin."""
from __future__ import annotations

from pathlib import Path

import buildkit as K
import catalog
import gear
import keeper
import shell
from kit import Model
from models import ell

BALL = "Meshes/ScrapRoll/Collector/Ball.nif"
DLL = "F4SE/Plugins/ScrapRollCollector.dll"
HOLD, ROOM, HOLD_REF = 0x813, 0x814, 0x815
SCRIPT = "SRCCollector"
ASK, ANSWER, EMPTY, LEFT = 0x816, 0x817, 0x818, 0x819
UPRIGHT = (1, 0, 0, 0, 1, 0, 0, 0, 1)


def marked_ball():
    """Test only. Green spots show the turn of a plain ball, and SRCMark is its north pole for the measurements."""
    m = Model("SRCMarkedBall")
    ell(m, "Orange", (0, 0, 0), 64., 72, 36)
    for axis in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
        ell(m, "Green", tuple(59*a for a in axis), 14., 24, 12)
    return shell.sockets(m.compile(), [("SRCMark", (0, 0, 64), UPRIGHT)])


def message(form, name, text, buttons=()):
    body = [K.sub("EDID", K.z(name)), K.sub("DESC", K.z(text))]
    if buttons:
        body.append(K.sub("FULL", K.z("Scrap Roll")))
    body += [K.sub("INAM", K.u(0)), K.sub("DNAM", K.u(1 if buttons else 0))]
    if not buttons:
        body.append(K.sub("TNAM", K.u(3)))
    return "MESG", form, b"".join(body + [K.sub("ITXT", K.z(b)) for b in buttons]), 0


def choice():
    return [
        message(ASK, "SRCAsk", "On the ball: %.0f things, worth %.0f points.\n\n"
                "Up in the sky they become %.0f Star Tokens, with %.0f points kept for the next time. The things are gone then.",
                ("Launch into the sky", "Put into my inventory", "Keep rolling")),
        message(EMPTY, "SRCEmpty", "Nothing is on the ball yet."),
        message(LEFT, "SRCLeft", "%.0f of 100 points towards the next Star Token."),
        ("GLOB", ANSWER, K.fields(EDID=K.z("SRCAnswer"), FLTV=K.P("<f", 0.)), 0),
    ]


def build(dll: Path | None, marks=False):
    meshes = shell.mesh()
    rows, files = gear.make_rolling(gear._on_mount(shell.carrier_mesh("SRCHand")))
    files[BALL] = marked_ball() if marks else meshes[BALL]
    files["Meshes/ScrapRoll/Collector/Port.nif"] = meshes["Meshes/ScrapRoll/Collector/Port.nif"]
    files.update(K.scripts(K.ROOT / "papyrus", [SCRIPT],
                           {"ObjectReference": "IsActivationBlocked IsLocked IsQuestItem RemoveAllItems", "Actor": "GetWornItem SetHeadTracking",
                            "Math": "Sin Cos"}))
    scene, _ = keeper.files()
    files.update(scene)
    rows += [row for row in shell.make()[0] if row[1] == HOLD]
    rows += [row for row in catalog.make() if row[1] in (0x840, 0x841, 0x842)]
    rows += choice() + gear.sizes() + keeper.records()
    rows.append(K.quest(SCRIPT))
    package = K.package(rows, files, [K.holding_cell(ROOM, HOLD_REF, "SRCHoldRoom", HOLD, keeper.actors())])
    if dll:
        package[DLL] = dll.read_bytes()
        if b":\\Users\\" in package[DLL]:
            raise ValueError("The DLL holds folder names of the PC it was built on. Build it again with native/build.bat.")
        assert package[DLL][:2] == b"MZ"
    return package
