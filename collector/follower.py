"""The playable package: gear, ball, hold, the lists of things that may be collected, one script and the native plugin."""
from __future__ import annotations

import json
from pathlib import Path

import buildkit as K
import catalog
import gear
import keeper
import shell
import skins
import songs
from kit import Model
from models import ell

BALL = "Meshes/ScrapRoll/Collector/Ball.nif"
DLL = "F4SE/Plugins/ScrapRollCollector.dll"
HOLD, ROOM, HOLD_REF = 0x813, 0x814, 0x815
SCRIPT = "SRCCollector"
SWITCHES = 0x8A0        # in the order of Collector::Switch in native/src/collect.hpp: name, text, help, on
SETTINGS = (
    ("Junk", "Junk", "Loose junk on the ground.", 1),
    ("Aid", "Ammo, aid, food and drink", "Loose ammunition, chems, food and drink.", 1),
    ("Gear", "Weapons and armor", "Loose weapons, armor and clothes.", 1),
    ("Paper", "Books, holotapes, notes and keys", "Everything that can be read or opens a lock.", 0),
    ("Personal", "Quest items and collectibles", "They go straight into your inventory and are never launched.", 1),
    ("Others", "Things that belong to others", "Taking them is stealing.", 0),
    ("Boxes", "Contents of containers", "The container stays where it is.", 1),
    ("BoxesLocked", "Contents of locked containers", "The lock stays as it is.", 0),
    ("Bodies", "Bodies", "The dead stick to the ball with all they carry.", 1),
    ("Living", "Gear of living enemies", "Humans, ghouls, synths and super mutants lose what they carry. Enemies in power armor lose the armor plates.", 1),
    ("Loose", "Cones, carts and other movable things", "They turn into scrap when the ball is emptied.", 1),
    ("Cars", "Vehicles", "Only those that can be pushed. The rest is fixed to the ground.", 1),
    ("Tidy", "Debris in your settlements", "What the workshop could scrap. Nothing you built or moved, no furniture, containers, doors or crops.", 1),
    ("Trees", "Trees and plants in your settlements", "They do not grow back.", 0),
    ("Music", "Songs while you roll", "As loud as the music of the game.", 1),
)
MCM = "MCM/Config/ScrapRollCollector/config.json"
ASK, ANSWER, EMPTY, ASK_HOME, GIVEN, WELCOME, ERRAND, BODIES = 0x816, 0x817, 0x818, 0x819, 0x81A, 0x81B, 0x81D, 0x848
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
    text = "On the ball: %.0f things, %.0f bodies. Legendary: %.0f.\n\nThe Star Keeper pays %.0f caps for it, the bodies and what they carry too. What is launched does not come back, but legendary gear always goes to you. Otherwise everything is yours and the bodies are put down here."
    return [
        message(ASK, "SRCAsk", text, ("Launch it for caps", "Put it into my inventory", "Keep rolling")),
        message(ASK_HOME, "SRCAskHome", text, ("Launch it for caps", "Put it into the workshop", "Keep rolling")),
        message(EMPTY, "SRCEmpty", "Nothing is on the ball yet."),
        message(WELCOME, "SRCWelcome", "Roll over things to pick them up. Hold the reload key to lower the ball and empty it."),
        ("GLOB", GIVEN, K.fields(EDID=K.z("SRCGiven"), FLTV=K.P("<f", 0.)), 0),
        ("FLST", BODIES, K.fields(EDID=K.z("SRCBodies")), 0),
        ("GLOB", ANSWER, K.fields(EDID=K.z("SRCAnswer"), FLTV=K.P("<f", 0.)), 0),
    ]


def errand():
    """The small quest that comes with the first ball. The script starts it and ends it."""
    import emblem               # needs OpenCV, which the recorded probe does without
    s, z, P = K.sub, K.z, K.P
    def stage(n, done, text):
        return s("INDX", P("<HBB", n, 0, 0)) + s("QSDT", bytes([done])) + s("CNAM", z(text))
    return ("QUST", ERRAND, b"".join((
        s("EDID", z("SRCFirstBall")), s("FULL", z("Get Rolling")), s("DNAM", P("<HBBfB3x", 0, 45, 0, 0., 7)), s("NEXT", b""),
        stage(10, 0, "A ball has rolled up to me. It looks like somebody wants me to push it."),
        stage(20, 1, "The ball came down from the sky. Whatever I roll over sticks to it."),
        s("QOBJ", P("<H", 10)), s("FNAM", K.u(0)), s("NNAM", z("Equip Scrap Roll from your weapons")), s("ANAM", K.u(0)),
        s("SNAM", z(emblem.NAME)))), 0)


def menu():
    """The page for the Mod Configuration Menu. It only flips globals, so the mod works the same without that menu."""
    def switch(i, row):
        return {"text": row[1], "type": "switcher", "help": row[2],
                "valueOptions": {"sourceType": "GlobalValue", "sourceForm": f"{K.PLUGIN}|{SWITCHES + i:X}"}}
    content = []
    for title, first, last in (("Picking up", 0, 8), ("Enemies", 8, 10), ("Scenery", 10, 14), ("Sound", 14, 15)):
        content += [{"text": title, "type": "section"}] + [switch(i, SETTINGS[i]) for i in range(first, last)]
    return json.dumps({"modName": "ScrapRollCollector", "displayName": "Scrap Roll", "minMcmVersion": 2, "pluginRequirements": [K.PLUGIN],
                       "content": content}, indent=2).encode()


def build(dll: Path | None, marks=False):
    import emblem
    meshes = shell.mesh()
    rows, files = gear.make_rolling()
    files[BALL] = marked_ball() if marks else meshes[BALL]
    files.update(skins.files())
    files.update(emblem.files())
    files["Meshes/ScrapRoll/Collector/Port.nif"] = meshes["Meshes/ScrapRoll/Collector/Port.nif"]
    files.update(K.scripts(K.ROOT / "papyrus", [SCRIPT],
                           {"ObjectReference": "Activate GetCurrentDestructionStage ForceAddRagdollToWorld ApplyHavokImpulse IsActivationBlocked IsLocked IsQuestItem RemoveAllItems IsWithinBuildableArea", "ScriptObject": "CastAs GetPropertyValue", "FormList": "RemoveAddedForm Revert AddForm", "Actor": "GetWornItem IsHostileToActor SetHeadTracking IsEssential IsPlayerTeammate",
                            "Math": "Sin Cos", "Quest": "Start SetStage IsRunning CompleteQuest SetObjectiveDisplayed SetObjectiveCompleted", "MusicType": "Add Remove", "Sound": "Play"}))
    scene, _ = keeper.files()
    files.update(scene)
    rows += [row for row in shell.make()[0] if row[1] == HOLD]
    rows += [row for row in catalog.make() if row[1] in (0x840, 0x841, 0x842)]
    files.update(songs.files(marks))
    rows += songs.records(marks) + choice() + gear.skins() + [gear.recipe()] + keeper.records()
    rows += [("GLOB", SWITCHES + i, K.fields(EDID=K.z("SRCTake" + name), FLTV=K.P("<f", float(on))), 0) for i, (name, _, _, on) in enumerate(SETTINGS)]
    rows.append(("GLOB", SWITCHES + len(SETTINGS), K.fields(EDID=K.z("SRCOwnYard"), FLTV=K.P("<f", 0.)), 0))
    rows += [K.quest(SCRIPT), errand()]
    package = K.package(rows, files, [K.holding_cell(ROOM, HOLD_REF, "SRCHoldRoom", HOLD, keeper.actors())])
    package[MCM] = menu()
    if dll:
        package[DLL] = dll.read_bytes()
        if b":\\Users\\" in package[DLL]:
            raise ValueError("The DLL holds folder names of the PC it was built on. Build it again with native/build.bat.")
        assert package[DLL][:2] == b"MZ"
    return package
