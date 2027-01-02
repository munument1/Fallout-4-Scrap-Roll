"""Ball-follow session and its measurements.

    python -B test/collect/follow.py report <folder>      read the saved samples again, no game needed
    python -B test/collect/follow.py run [part ...]       needs the private lab, see docs/FOLLOW.md

The plugin must be a build with SRC_DIAGNOSTICS, packaged by collector/check.py --follow --marks --dll.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import time

import psutil

ROOT = Path(__file__).resolve().parents[2]
STAGE = ROOT / "build/collect"
RESULTS = STAGE / "follow-results"
FIELDS = ("dt", "cost", "yaw", "feet", "body", "target", "drawn", "contact", "mark", "eyes", "slope", "hit", "arms", "palm_left", "palm_right")
RADIUS = 64.


def measure(samples):
    """Everything here compares the node read back from the scene with the player at the same moment."""
    rows = [dict(zip(FIELDS, s)) for s in samples]
    flat = lambda a, b: math.hypot(a[0]-b[0], a[1]-b[1])
    out = {"frames": len(rows), "seconds": round(sum(r["dt"] for r in rows), 2)}
    if len(rows) < 2:
        return out
    gaps = [r["dt"]*1000 for r in rows[1:]]
    pairs = list(zip(rows, rows[1:]))
    moving = [(a, b) for a, b in pairs if flat(a["feet"], b["feet"]) > .2]
    way = [flat(r["drawn"], r["feet"]) for r in rows]
    roll = sum(math.acos(max(-1., min(1., sum((a["mark"][i]-a["drawn"][i])*(b["mark"][i]-b["drawn"][i])
                                              for i in range(3))/RADIUS**2))) for a, b in pairs)
    forward = [(b["mark"][0]-b["drawn"][0], b["mark"][1]-b["drawn"][1]) for b in rows]
    out.update({
        "player_way": round(sum(flat(a["feet"], b["feet"]) for a, b in pairs), 1),
        "player_net": round(flat(rows[0]["feet"], rows[-1]["feet"]), 1),
        "ball_net": round(flat(rows[0]["drawn"], rows[-1]["drawn"]), 1),
        "ball_way": round(sum(flat(a["drawn"], b["drawn"]) for a, b in pairs), 1),
        "distance_min_median_max": [round(f(way), 2) for f in (min, statistics.median, max)],
        "drawn_minus_contact_max": round(max(math.dist(r["drawn"], r["contact"]) for r in rows), 4),
        "feet_minus_body_max": round(max(math.dist(r["feet"], r["body"]) for r in rows), 3),
        "height_error_max": round(max(abs(r["drawn"][2]-r["target"][2]) for r in rows), 2),
        "height_step_max": round(max(abs(b["drawn"][2]-a["drawn"][2]) for a, b in pairs), 2),
        "ball_step_max": round(max(math.dist(a["drawn"], b["drawn"]) for a, b in pairs), 2),
        "frames_player_moved": len(moving),
        "frames_ball_moved_with_player": sum(flat(a["drawn"], b["drawn"]) > .05 for a, b in moving),
        "frame_ms_median_p99_max": [round(x, 2) for x in (statistics.median(gaps), sorted(gaps)[int(len(gaps)*.99)], max(gaps))],
        "plugin_ms_median_max": [round(f([r["cost"] for r in rows]), 3) for f in (statistics.median, max)],
        "mark_turn_degrees": round(math.degrees(roll), 1),
        "feet_rise": round(max(r["feet"][2] for r in rows) - min(r["feet"][2] for r in rows), 1),
        "yaw_turned_degrees": round(math.degrees(sum(abs(math.remainder(b["yaw"]-a["yaw"], 2*math.pi)) for a, b in pairs)), 1),
        "palm_gap_median_max": [round(f([max(r["palm_left"], r["palm_right"]) for r in rows if r["arms"] > .95] or [-1.]), 1)
                                for f in (statistics.median, max)] if "palm_left" in rows[0] else None,
        "first_mark_offset": [round(v, 1) for v in forward[0]],
    })
    return out


def report(folder):
    table = {p.stem: measure(json.loads(p.read_text("utf8"))["samples"]) for p in sorted(Path(folder).glob("*.json"))
             if p.stem != "summary"}
    for name, row in table.items():
        print("==", name)
        for k, v in row.items():
            print(f"   {k:32} {v}")
    return table


def lab():
    driver = os.environ.get("SCRAPROLL_LAB_DRIVER")
    if not driver or not (Path(driver) / "lab.py").is_file():
        raise SystemExit("Set SCRAPROLL_LAB_DRIVER to the folder of the private lab driver. docs/FOLLOW.md has the manual procedure.")
    sys.path.insert(0, driver)
    import lab as L
    return L


def install(L, folder):
    sys.path.insert(0, str(ROOT / "collector"))
    import follower
    files = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file() and "MCM" not in p.parts}       # that menu is not in the lab
    assert set(files) == {"ScrapRollCollector.esp", "ScrapRollCollector - Main.ba2", "ScrapRollCollector - Textures.ba2", follower.DLL}
    L.own_lab()
    assert L.idle() and not L.ACTIVE.exists() and not L.TRIAL
    before = set(json.loads((L.LAB / "build.json").read_text("utf8")))
    allowed = L.allowed
    L.allowed = lambda f: f in files or f in before or allowed(f)
    L.MOTOR, L.RUNTIME, L.PLUGINS, L.TRIAL_FILES = follower.DLL, tuple(files), ("ScrapRollCollector.esp",), files
    L.runtime_manifest = lambda: {k: L.digest(v) for k, v in files.items()}
    L.deploy()


BALL = "ScrapRoll/Collector/Ball.nif"


class Ball:
    def __init__(self, s):
        self.s = s
        self.weapon = s.call("world.find", spec="ScrapRollCollector.esp|0x801")["formId"].removeprefix("0x")
        self.out = RESULTS / s.prefix
        self.out.mkdir(parents=True)

    def ask(self, **params):
        return self.s.call("plugin.call", module="ScrapRollCollector.dll", export="ScrapRollCollector_TestV1", params=params)

    def state(self, label):
        r = self.ask(do="state")
        self.s.note(label, r)
        return r

    def phase(self, name, act, shot=True, settle=12):
        self.ask(do="clear")
        act()
        if settle:
            self.s.wait(settle)
        r = self.ask(do="read")
        (self.out / f"{name}.json").write_text(json.dumps(r), "utf8")
        m = measure(r["samples"])
        self.s.note(name, {k: m.get(k) for k in ("frames", "player_net", "ball_net", "distance_min_median_max",
                                                 "feet_rise", "yaw_turned_degrees", "height_step_max", "frame_ms_median_p99_max")} | {"later": r["laterMoves"], "tasks": r["tasks"]})
        # With nothing around, the ball has to stay at its full distance. Once the player's own arms were taken for a wall.
        if name in ("free-camera", "hands-right", "forward"):
            assert m["distance_min_median_max"][0] > 86, f"{name}: the ball is pulled in, {m['distance_min_median_max']}"
        if shot:
            self.s.shot(name)
        return r

    def equip(self, on=True):
        self.s.c(f"player.{'equipitem' if on else 'unequipitem'} {self.weapon}")
        self.s.wait(25)


def face(s, yaw):
    """In third person the keys follow the camera, not the body. Turn in first person so that both agree."""
    s.call("camera.set", mode="first"); s.wait(20)
    s.c(f"player.setangle z {yaw}"); s.c("player.setangle x 12"); s.wait(20)
    s.third()


SCENE_INSIDE = os.environ.get("SRC_INSIDE") == "1"


def outdoors(s):
    from isolated import street
    street(s, p=(-41668., 58097., 3985.), yaw=270)
    for c in ("tgm", "tcai"):
        s.c(c)
    s.c("set SRCGiven to 2")            # the first ball and its picture have parts of their own, gift and arrival
    face(s, 270)
    s.wait(20)
    return Ball(s)


def walk(s):
    b = outdoors(s)
    b.state("before")
    s.c(f"player.additem {b.weapon} 1")
    b.equip()
    for i in range(4):
        r = b.state(f"equipped-{i}")
        if r["live"]:
            break
        s.wait(60)
        if i == 1:
            b.equip()
    s.shot("equipped")
    assert r["live"], "no ball"
    # Photograph the ball while the player walks. A ball left behind would show at once.
    def forward():
        s.call("input.button", sequence=[{"key": "event:Forward", "startMs": 0, "holdMs": 1500}])
    b.phase("forward", forward)
    b.phase("sprint", lambda: s.call("input.button", sequence=[
        {"key": "event:Forward", "startMs": 0, "holdMs": 1600}, {"key": "event:Sprint", "startMs": 150, "holdMs": 1300}]))
    b.phase("back", lambda: s.key("event:Back", 1100, 0))
    b.phase("left", lambda: s.key("event:StrafeLeft", 800, 0))
    b.phase("right", lambda: s.key("event:StrafeRight", 800, 0))
    def spin():
        for _ in range(14):
            s.call("input.mouse", dx=180, dy=0)
            s.wait(1)
    b.phase("turn", spin)
    b.phase("jump", lambda: s.key("event:Jump", 120, 50))
    s.call("camera.set", mode="first"); s.wait(40)
    b.phase("first", forward)
    # Only in first person does the mouse turn the player. In third person it turns the camera alone.
    b.phase("first-turn", spin)
    b.phase("first-jump", lambda: s.call("input.button", sequence=[
        {"key": "event:Forward", "startMs": 0, "holdMs": 1100}, {"key": "event:Jump", "startMs": 250, "holdMs": 120}]))
    s.c("player.drawweapon"); s.wait(40)
    b.phase("attack", lambda: s.key("MouseLeft", 120, 25))
    s.third(); s.wait(20)
    x, y, z = s.pos()
    s.cam((x+280, y-350, z+190), (x, y, z+55)); s.shot("outside")
    s.third()


def contact(s):
    """Cans on the way must be noticed, cans beside and behind must not. Nothing is picked up."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1")
    b.equip()
    def put(distance, direction):
        r = s.call("world.place", form="0x1F90A", distance=distance, direction=direction)
        return int(r.get("ref", r)["formId"], 16)
    way = [put(d, 0) for d in (200, 260, 320)]
    off = [put(210, 2), put(210, 3), put(200, 1)]
    s.wait(60)
    b.ask(do="clear", watch=[f"0x{i:08X}" for i in way + off])
    s.key("event:Forward", 1500, 10)
    r = b.state("contact")
    hit = set(r["touched"])
    where = {f"{i:08X}": [round(v) for v in s.pos(f"{i:08X}")] for i in way + off}
    s.note("cans", {"way": [i in hit for i in way], "off": [i in hit for i in off], "gaps": r["gaps"], "where": where, "player": s.pos()})
    s.shot("contact")
    b.ask(watch=[])


def stairs(s):
    """SRC_STAIRS is form,distance,turn. The default is a base-game flight, one storey high."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1")
    form, distance, turn = os.environ.get("SRC_STAIRS", "0x95B10,420,0").split(",")
    r = s.call("world.place", form=form, distance=float(distance), direction=0)
    ref = r.get("ref", r)["formId"].removeprefix("0x")
    s.c(f"{ref}.setangle z {270 + float(turn)}")
    s.c(f"{ref}.disable"); s.c(f"{ref}.enable")
    b.equip()
    s.wait(40)
    s.shot("stairs-before")
    b.phase("stairs-up", lambda: s.key("event:Forward", 1550, 5))
    # Put the player on the top landing of the default flight. Timing the climb is not exact enough.
    s.move((-42126., 58098., 4162.), 90)
    face(s, 90)
    s.wait(30)
    s.shot("stairs-top")
    b.phase("stairs-down", lambda: s.key("event:Forward", 1700, 5))


def life(s):
    b = outdoors(s)
    for form in (b.weapon, "00004822"):
        s.c(f"player.additem {form} 1")
    seen = {}
    def look(label, live):
        r = b.state(label)
        seen[label] = (r["live"], r["drawn"], r["copies"]) == (live, live, int(live))
    def loaded():
        time.sleep(3)
        for i in range(20):
            if s.call("wait.state", state="ingame", timeoutMs=2000)["reached"]:
                break
            menus = s.call("input.state")["menus"]
            print("waiting", s.call("harness.status").get("state"), menus, flush=True)
            if "MessageBoxMenu" in menus:
                s.shot(f"message-{i}")
                s.call("input.button", key="Enter", holdMs=75)
        else:
            raise AssertionError("the game did not come back")
        s.wait(90)
    b.equip(); look("equipped", True)
    b.equip(False); look("unequipped", False)
    b.equip(); look("again", True)
    s.c("player.equipitem 00004822"); s.wait(40); look("pistol", False); s.shot("pistol")
    for _ in range(3):
        b.equip(); s.c("player.equipitem 00004822"); s.wait(4)
    b.equip(); look("after quick swaps", True)
    s.c("save srcfollow"); s.wait(60)
    s.c("load srcfollow"); loaded(); look("loaded", True); s.shot("loaded")
    s.c("coc ConcordMuseum01"); loaded()
    s.third(); look("interior", True)
    b.phase("interior", lambda: s.key("event:Forward", 700, 0))
    s.call("camera.set", mode="first"); s.wait(40); s.shot("interior-first")
    s.note("life", seen)


def eyes(s):
    """First person: the ball is in the picture and the player's own body is not, before and after unequipping."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1")
    b.equip()
    s.call("camera.set", mode="first"); s.wait(40)
    s.shot("eyes")
    s.c("player.setangle x 45"); s.wait(20); s.shot("eyes-down")
    b.phase("eyes-walk", lambda: s.call("input.button", sequence=[{"key": "event:Forward", "startMs": 0, "holdMs": 900}]))
    s.c("player.setangle x 0"); s.c("player.drawweapon"); s.wait(50); s.shot("eyes-drawn")           # only bare fists
    s.key("MouseLeft", 120, 8); s.shot("eyes-punching"); s.wait(40)
    s.third(); s.wait(20); s.shot("eyes-third")
    s.call("camera.set", mode="first"); s.wait(30); b.equip(False); s.shot("eyes-unequipped")
    s.third(); s.wait(20); s.shot("eyes-third-unequipped")


def plain(s):
    """The build for players: SRC_STAGE=Follow. It has no test entry, so this only takes photographs."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1")
    b.equip()
    s.wait(30); s.shot("plain")
    s.key("event:Forward", 1200, 5); s.shot("plain-walked")
    x, y, z = s.pos()
    s.cam((x-40, y-330, z+120), (x-50, y, z+60)); s.shot("plain-side")
    s.third()


def burst(s, name, count, step=2):
    """Photographs a few frames apart while the player keeps walking by himself."""
    for i in range(count):
        s.ctx.shot(f"{s.prefix}-{name}-{i:02}"); s.wait(step)


def hands(s):
    """Third person. Auto-move keeps the player walking while the pictures are taken from the side."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1")
    s.c("player.additem 000F6D86 1"); s.c("player.equipitem 000F6D86"); s.wait(40); s.shot("before")
    b.equip(); s.wait(90)
    b.state("still")
    x, y, z = s.pos()
    s.cam((x-40, y-230, z+110), (x-45, y, z+75)); s.shot("still-side")
    b.phase("free-camera", lambda: s.wait(60), settle=0)
    s.cam((x+150, y+40, z+120), (x-45, y, z+75)); s.shot("still-behind"); s.cam((x-60, y-150, z+190), (x-45, y, z+75)); s.shot("still-above")
    s.third(); s.wait(10)
    b.phase("hands-right", lambda: s.key("event:StrafeRight", 1600, 0), settle=0)
    b.phase("hands-left", lambda: s.key("event:StrafeLeft", 1400, 0), settle=0)
    b.phase("hands-back", lambda: s.key("event:Back", 1000, 0), settle=0)
    face(s, 270)
    s.key("event:AutoMove", 90, 20)
    x, y, z = s.pos()
    s.cam((x-170, y-300, z+120), (x-170, y, z+70), 1)
    burst(s, "walk", 4)
    s.third(); s.key("event:AutoMove", 90, 20)
    s.c("player.drawweapon"); s.wait(50); s.shot("drawn")
    b.phase("punch", lambda: s.key("MouseLeft", 120, 0), shot=False, settle=8); s.shot("punching"); s.wait(40); s.shot("punched")
    b.equip(False); s.wait(90); s.shot("after")
    s.note("hard hats", s.c("player.getitemcount 000F6D86"))
    s.note("party hats", s.c(f"player.getitemcount {b.weapon[:-1]}2"))


THINGS = {"can": "0x1F90A", "pistol": "0x4822", "ammo": "0x1F276", "stimpak": "0x23736", "cup": "0x211C4"}


def loaded(s):
    time.sleep(3)
    for i in range(20):
        if s.call("wait.state", state="ingame", timeoutMs=2000)["reached"]:
            break
        if "MessageBoxMenu" in s.call("input.state")["menus"]:
            s.call("input.button", key="Enter", holdMs=75)
    else:
        raise AssertionError("the game did not come back")
    s.wait(90)


def collect(s):
    """In a settlement, things made while playing stay. Elsewhere they are picked up, put in the hold and kept by a save."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1")
    b.equip()
    def put(form, distance, direction=0):
        r = s.call("world.place", form=form, distance=distance, direction=direction)
        return r.get("ref", r)["formId"]
    def gone(ids):
        out = []
        for i in ids:
            try:
                r = s.call("world.get", ref=i); r = r.get("ref", r); out.append(bool(r["deleted"] or r["disabled"]))
            except Exception:
                out.append(True)
        return out
    def brief(label):
        r = b.ask(do="state")
        s.note(label, {k: r[k] for k in ("taken", "kept", "held_items", "worth", "skin", "flight", "choosing", "pieces", "waiting", "near", "refused", "hat", "live")})
        return r
    home = [put(THINGS["can"], d) for d in (200, 260)]
    s.wait(50); s.key("event:Forward", 1300, 20)
    s.note("settlement, gone", gone(home)); brief("settlement")
    s.c("coc ConcordMuseum01"); loaded(s)
    s.third(); s.wait(30); brief("museum")
    ids = {k: put(f, 150 + 26*i) for i, (k, f) in enumerate(THINGS.items())}
    s.wait(50); s.shot("collect-before")
    s.key("event:Forward", 1300, 20)
    s.wait(60); s.shot("collect-after")
    x, y, z = s.pos(); a = math.radians(s.call("world.get", ref="0x14")["ref"]["angle"][2])
    bx, by = x + 88*math.sin(a), y + 88*math.cos(a)
    for i, (u, v, h) in enumerate(((150, 40, 110), (60, 150, 150), (60, -150, 150))):
        s.cam((bx + u*math.sin(a) + v*math.cos(a), by + u*math.cos(a) - v*math.sin(a), z + h), (bx, by, z + 64)); s.shot(f"ball-{i}")
    s.third()
    s.note("museum, gone", dict(zip(ids, gone(ids.values())))); kept = brief("collected")
    s.c("save srccollect"); s.wait(60); s.c("load srccollect"); loaded(s); s.wait(90)
    back = brief("loaded"); s.shot("collect-loaded")
    s.note("collect", {"kept over a load": kept["held_items"] == back["held_items"] > 0, "covered again": back["pieces"] > 0})
    counts = lambda: {k: s.c(f"player.getitemcount {f}") for k, f in (THINGS | {"cap": "F"}).items()}
    s.note("before", counts())
    away(s, 60); s.note("menus", s.call("input.state")["menus"]); s.shot("ask")
    s.key("Down", 90, 15); s.key("Enter", 90, 60); brief("into the inventory"); s.note("after", counts())
    away(s, 90); brief("nothing left"); s.shot("empty")


def there(s, i):
    try:
        r = s.call("world.get", ref=i); r = r.get("ref", r); return not (r["deleted"] or r["disabled"])
    except Exception:
        return False


def owned(s):
    """The ball is put right on top of things that belong to somebody in the base game."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1"); b.equip()
    for cell, at, ids in (("GoodneighborTheMemoryDen", (1925, -165, 2), ("0x106E6B", "0x106E6A", "0x106E69")),
                          ("Vault81", (-2665, -2365, -526), ("0x19DAA1", "0x19DAA0", "0x19DA9F"))):
        s.c(f"coc {cell}"); loaded(s); s.call("camera.set", mode="first"); s.move(at, 0); s.third(); s.wait(90)
        r = b.ask(do="state", watch=list(ids)); s.shot(cell)
        s.note(cell, {"left alone": [there(s, i) for i in ids], "taken": r["taken"], "held_items": r["held_items"], "refused as owned": r["refused"][5],
                      "gaps": r["gaps"], "at": [round(v) for v in s.pos()]})


def boxes(s):
    """Loot leaves a box and the box stays. A locked one and somebody's own are left alone, and so is a key in a box."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1"); b.equip()
    s.c("coc ConcordMuseum01"); loaded(s); s.third(); s.wait(30)
    def put(form, distance, direction):
        r = s.call("world.place", form=form, distance=distance, direction=direction); return r.get("ref", r)["formId"]
    ids = {"plain": put("0x670B1", 200, 0)}
    def fill(i): s.c(f"{i[2:]}.additem 1F90A 3"); s.c(f"{i[2:]}.additem 23E372 1")      # three cans and a key
    fill(ids["plain"])
    def inside(label, **watch):
        r = b.ask(do="state", **watch); s.note(label, dict(zip(ids, r["inside"]))); return r
    s.wait(50); inside("things and lock before", watch=list(ids.values())); s.shot("box-before")
    s.key("event:Forward", 1100, 20); s.wait(90); s.shot("box-after")
    r = inside("things and lock after"); s.note("still there", {k: there(s, i) for k, i in ids.items()})
    s.note("boxes", {k: r[k] for k in ("taken", "held_items", "pieces", "emptied", "refused")} | {"closest": dict(zip(ids, r["gaps"]))})      # below 0 the ball was on it
    # The locked one: laid down without the ball, which then comes out right on top of it.
    s.c(f"player.unequipitem {b.weapon}"); s.wait(60)
    ids = {"locked": put("0x670B1", 110, 0)}; fill(ids["locked"]); s.note("lock", s.c(f"{ids['locked'][2:]}.lock 50")); s.wait(40)
    inside("locked before", watch=list(ids.values())); b.equip(); s.wait(90); s.shot("locked"); k = inside("locked after")
    s.note("locked box", {"closest": k["gaps"], "refused as locked": k["refused"][8], "emptied": k["emptied"] - r["emptied"], "still there": there(s, ids["locked"])})
    s.c("coc GoodneighborHotelRexford"); loaded(s); s.call("camera.set", mode="first"); s.move((2338, -345, -254), 180); s.third(); s.wait(90)
    q = b.ask(do="state"); s.shot("owned-locker")
    s.note("owned locker", {"taken": q["taken"] - r["taken"], "emptied": q["emptied"] - r["emptied"], "refused as owned": q["refused"][5], "at": [round(v) for v in s.pos()]})


def raised(s):
    """After the ball was emptied or a game loaded the hands may be down. Then the same long press would draw it, not lower it."""
    out = lambda: s.call("plugin.call", module="ScrapRollCollector.dll", export="ScrapRollCollector_TestV1", params={"do": "state"})["live"]
    if not out(): s.key("R", 90, 90); s.note("drawn first", out())


def launched(s):
    """Press the key, wait until the question is really on the screen, answer it with the first button."""
    shown = lambda: "MessageBoxMenu" in s.call("input.state")["menus"]
    def until(want, what):
        end = time.time() + 8
        while shown() != want:
            assert time.time() < end, what
            time.sleep(.05)
    s.note("fighting", s.c("player.isincombat")); raised(s)
    s.call("input.button", key="R", holdMs=900); until(True, "no question came up")
    time.sleep(.5); s.call("input.button", key="Enter", holdMs=90); until(False, "the question stayed")


def stage(s):
    """Stops the clock of the picture and looks at single moments, and at what the height of the stage does. SRC_MOMENTS="height:second ..." """
    b = outdoors(s)
    if SCENE_INSIDE: s.c("coc ConcordMuseum01"); loaded(s)
    s.third(); s.wait(30); s.c("tcai"); s.c("tdetect"); s.c(f"player.additem {b.weapon} 1"); b.equip(); s.wait(40)
    s.c(f"{b.weapon[:-2]}15.additem 1F90A 20"); b.ask(stage=[2500, 2.2]); launched(s); s.wait(100)
    for word in os.environ.get("SRC_MOMENTS", "2500:2.2 2500:3.0 2500:4.2 2500:4.95 2500:5.5 2500:6.5 2500:7.5 2500:7.95 2500:8.6 2500:9.3").split():
        up, t = map(float, word.split(":")[:2]); b.ask(stage=[up, t]); s.wait(45); s.shot(f"stage-{up:.0f}-{int(t*100):04d}")
        r = b.ask(do="state"); s.note(word, {"face": r["face"], "nodes": r["nodes"], "t": r["scene"]["t"], "his3d": r["scene"]["his3d"][2], "at": r["scene"]["at"][2]})
    b.ask(stage=[2500, -1]); s.wait(60)


def picture(s, b, name, act=None, every=.55, pieces=False, load=None):
    """One launch with the picture, photographed along its own clock. `act` happens once, in the middle of it."""
    hold, home = b.weapon[:-2] + "15", s.pos()
    for form, n in (("1F90A", 40), ("F", 25)): s.c(f"{hold}.additem {form} {n}")
    if pieces:          # after a load the ball shows what is in the hold
        s.c("save srcpieces"); s.wait(60); s.c("load srcpieces"); loaded(s); s.wait(120); s.note(name + " pieces", b.ask(do="state")["pieces"])
    launched(s); begin = time.time(); last = None; ended = False
    while time.time() - begin < 26:
        q = b.ask(do="state")["scene"]
        if q["t"] >= 0 and (last is None or q["t"] - last > every):
            last = q["t"]; s.note(name, {k: q[k] for k in ("t", "at", "his3d", "camera")}); s.shot(f"{name}-{int(q['t']*100):04d}")
            if act and last > 3.5: act(); act = None
        elif last is not None and q["t"] < 0: ended = True; break
        else: time.sleep(.03)
    def after(label):
        s.wait(70); q = b.ask(do="state")
        s.note(label, {"ended": ended, "acted": act is None, "last": last, "scene": q["scene"], "moved": [round(x - y, 1) for x, y in zip(s.pos(), home)], "caps": s.c("player.getitemcount F"), "held": q["held_items"], "grown": q["grown"], "culling": q["culling"], "menus": s.call("input.state")["menus"],
               "stage": [s.c(f"{b.weapon[:-2]}{n}.getdisabled")[-4:] for n in ("54", "56", "57")]})
        s.shot(f"{name}-{label.split()[-1]}")
    after(name + " over")
    if load:
        s.c(f"load {load}"); loaded(s); s.wait(200); after(name + " loaded")


def scene(s):
    """The picture after the launch along its clock, then cut short by a key."""
    b = outdoors(s)
    s.third(); s.wait(30); s.c("tcai"); s.c("tdetect"); s.c(f"player.additem {b.weapon} 1"); b.equip(); s.wait(40)
    picture(s, b, "scene")
    picture(s, b, "skip", lambda: s.call("input.button", key="Space", holdMs=90), 1.7)


def inside(s):
    """Under a roof: things on the ball, a save in the middle of the picture, a load of it, and then somebody who attacks."""
    b = outdoors(s)
    s.c("coc ConcordMuseum01"); loaded(s); s.wait(60); s.note("fighting in the museum", s.c("player.isincombat"))
    s.c("coc DebugRange"); loaded(s)            # nobody lives here
    s.third(); s.wait(30); s.c(f"player.additem {b.weapon} 1"); b.equip(); s.wait(40)
    picture(s, b, "inside", lambda: s.c("save srcscene"), pieces=True, load="srcscene")
    def away(): s.c("load srcpieces"); loaded(s)            # an older game is loaded while the picture is still on
    picture(s, b, "away", away, 1.7)
    picture(s, b, "fight", lambda: s.c("player.placeatme 22B62E 1"), 1.7)


def rooms(s):
    """What is drawn of the stage in different rooms, at different heights, before and after a load. Each word of SRC_ROOMS is cell:height,height."""
    b = outdoors(s); hold = b.weapon[:-2] + "15"
    s.c(f"player.additem {b.weapon} 1"); b.equip(); s.wait(40)
    for word in os.environ.get("SRC_ROOMS", "DebugRange:2500,1500,900,500 load:2500 ConcordMuseum01:2500 load:2500").split():
        cell, heights = word.split(":"); heights = [float(h) for h in heights.split(",")]
        if cell == "load": s.c("save srcroom"); s.wait(60); s.c("load srcroom"); loaded(s)
        else: here = cell; s.c(f"coc {cell}"); loaded(s)
        s.third(); s.wait(60); s.c(f"{hold}.additem 1F90A 20"); b.ask(stage=[heights[0], 5.5]); launched(s); s.wait(150)
        for up in heights:
            b.ask(stage=[up, 5.5]); s.wait(40); s.shot(f"{here}-{'loaded-' if cell == 'load' else ''}{up:.0f}")
            q = b.ask(do="state"); s.note(word, {"t": q["scene"]["t"], "his3d": q["scene"]["his3d"], "nodes": q["nodes"]})
        s.note(f"{here} lights", q["lights"])
        b.ask(stage=[2500, -1]); s.key("Space", 90, 200); s.note(f"{here} culling during and after", [q["culling"], b.ask(do="state")["culling"]])


def lamps(s):
    """Do our lights shine at all? One beside the player in a dark room, and one of the base game for comparison."""
    b = outdoors(s); s.c("coc DmndDugoutInn01"); loaded(s); s.c(f"player.additem {b.weapon} 1"); b.equip()
    s.third(); s.wait(60); s.c("player.setangle x 0"); s.shot("none")
    for name, form in (("stage", f"{b.weapon[:-2]}55"), ("glim", f"{b.weapon[:-2]}59"), ("base", "1FA401")):
        r = s.call("world.place", form="0x" + form, distance=120, direction=180); i = r.get("ref", r)["formId"]
        s.c(f"{i[2:]}.setpos z {s.pos()[2] + 130:.0f}"); s.wait(60); s.shot(name); s.note(name, i); s.c(f"{i[2:]}.disable"); s.wait(40)
    s.shot("none-again")


# A spread of junk of the base game, by form.
JUNK = """1F90A 211C4 59A80 5A0D3 69081 AEC5B E7E71 1362DF 155033 15C852 15C89F 171947 181032 1831AC 184DD1 186C4D 187A91 188955 188A04 18E4E7
194430 1999AB 1A89A0 1A8A7C 1ABC69 1C34BF 1CC26F 1D0307 2057E3 23A518 245B36 2492DC""".split()


def heap(s):
    """Everything collected stays on the ball. How it looks and what it costs with hundreds of things, and after a load."""
    b = outdoors(s); hold = b.weapon[:-2] + "15"; have = 0
    s.c(f"player.additem {b.weapon} 1"); b.equip(); s.wait(40)
    b.phase("heap-0", lambda: s.key("event:Forward", 2500, 20), shot=False)
    for each in [int(n) for n in os.environ.get("SRC_HEAP", "3 10 32").split()]:
        for f in JUNK: s.c(f"{hold}.additem {f} {each - have}")
        have = each; s.wait(10)
        b.ask(do="dress"); t = time.time(); s.wait(5)
        while (r := b.ask(do="state"))["waiting"] and time.time() - t < 60: s.wait(10)
        n = r["held_items"]
        s.note(f"heap-{n}", {"pieces": r["pieces"], "waiting": r["waiting"], "layer": r["layer"], "covered in s": round(time.time() - t, 1)})
        s.shot(f"heap-{n}")
        face(s, 270 if each != have else 90 if s.pos()[0] < -41700 else 270); b.phase(f"heap-{n}-walk", lambda: s.key("event:Forward", 2500, 20))
        x, y, z = s.pos(); s.cam((x - 90, y + 330, z + 120), (x - 40, y, z + 64)); s.shot(f"heap-{n}-side"); s.third(); s.wait(20)
    s.c("save srcheap"); s.wait(90); s.c("load srcheap"); loaded(s); t = time.time(); s.wait(10)
    while (r := b.ask(do="state"))["waiting"] and time.time() - t < 60: s.wait(10)
    s.note("heap loaded", {"pieces": r["pieces"], "held": r["held_items"], "waiting": r["waiting"]}); s.shot("heap-loaded")
    # Where nobody attacks, or the short launch without the picture takes its place.
    s.c("coc DebugRange"); loaded(s); s.third(); s.wait(60); s.note("heap indoors", b.ask(do="state")["pieces"]); picture(s, b, "heap-sky", every=.45)


def launch(s):
    """Everything goes up and a trader's price for it comes back in caps, the better the more charisma there is."""
    b = outdoors(s)
    s.c("coc ConcordMuseum01"); loaded(s); s.third(); s.wait(30)
    s.c(f"player.additem {b.weapon} 1")
    hold = b.weapon[:-2] + "15"
    def put(form, distance):
        r = s.call("world.place", form=form, distance=distance, direction=0)
        return r.get("ref", r)["formId"]
    can = put(THINGS["can"], 230)
    s.wait(40); b.equip(); s.wait(40)
    s.key("event:Forward", 1300, 20); s.wait(60)
    s.note("can still there", there(s, can))
    for form, n in ((THINGS["can"][2:], 45), ("4822", 3), ("F", 25)):
        s.c(f"{hold}.additem {form} {n}")
    worth = lambda: b.ask(do="state")["worth"]
    prices = {}
    for c in (1, 4, 7, 10, 15, 20):
        s.c(f"player.setav charisma {c}"); s.wait(6); prices[c] = worth()
    s.note("worth by charisma", prices); s.c("player.setav charisma 3"); s.wait(6); plain = worth()
    for perk in ("1D2456", "D75E2"): s.c(f"player.addperk {perk}")
    s.wait(10); s.note("charisma 3, without and with the trader perks", [plain, worth()])
    caps = lambda: s.c("player.getitemcount F")
    s.note("caps before", caps()); r = b.ask(do="state"); s.note("in the hold", r["held_items"])
    s.note("fighting", s.c("player.isincombat"))
    away(s, 25); s.shot("ask"); s.key("Enter", 90, 1)
    end, begun = time.time() + 26, False
    while time.time() < end:
        t = b.ask(do="state")["scene"]["t"]; begun |= t >= 0
        if begun and t < 0: break
        time.sleep(.1)
    s.note("picture shown", begun); s.wait(120); s.shot("next-ball")
    r = b.ask(do="state"); s.note("launched", {k: r[k] for k in ("held_items", "pieces", "choosing", "flight", "skin", "arms", "palms", "busy", "grown", "off")})
    s.note("caps after", caps())


def around(s, name):
    x, y, z = s.pos(); a = math.radians(s.call("world.get", ref="0x14")["ref"]["angle"][2])
    bx, by = x + 88*math.sin(a), y + 88*math.cos(a)
    for i, (u, v, h) in enumerate(((230, 60, 130), (60, 230, 150), (60, -230, 150))):
        s.cam((bx + u*math.sin(a) + v*math.cos(a), by + u*math.cos(a) - v*math.sin(a), z + h), (bx, by, z + 64)); s.shot(f"{name}-{i}")
    s.third()


def bodies(s):
    """The dead stick to the ball, survive a load and a change of region, and come down on one heap with all they carry."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1"); b.equip()
    look = lambda label: s.note(label, {k: v for k, v in b.ask(do="state").items() if k in ("bodies", "pieces", "refused", "worth", "kept", "layer", "held_items")})
    look("before")
    kinds, dead = os.environ.get("SRC_KINDS", "20F489 EDCCF 63EA0 B2BF2 64C5E").split(), []
    for i, kind in enumerate(kinds):
        s.c("player.setangle z 270")
        r = s.call("world.place", form="0x" + kind, distance=330, direction=0); dead.append(r.get("ref", r)["formId"][2:])
        s.wait(25)
        if kind in os.environ.get("SRC_SETTLERS", "14CEA8").split(): s.note("linked", s.c(f'{dead[-1]}.cf "ObjectReference.SetLinkedRef" {os.environ.get("SRC_BENCH", "1D0E2")} 54BA6'))
        s.c(f"{dead[-1]}.kill 14"); s.wait(int(os.environ.get("SRC_REST", "60"))); s.shot(f"lying-{kind}"); s.note(f"carries {kind}", [s.c(f"{dead[-1]}.getitemcount")[-60:], s.c(f"{dead[-1]}.inv")[:900]])
        at = [float(s.c(f"{dead[-1]}.getpos {q}").split(">>")[1]) for q in "xy"]
        if abs(at[1] - 58097) < 900: s.c(f"player.setpos x {at[0] + 260}"); s.c(f"player.setpos y {at[1]}"); s.wait(15)          # not yet on the ball
        s.key("event:Forward", 1000, 20); look(f"after {kind}"); s.shot(f"carried-{kind}")
        s.c("player.setpos x -41668"); s.c("player.setpos y 58097"); s.wait(15)
    s.note("dead", dict(zip(dead, kinds)))
    if os.environ.get("SRC_LEAVE"):          # one more stays behind where it fell
        r = s.call("world.place", form="0x" + os.environ["SRC_LEAVE"], distance=900, direction=0); d = r.get("ref", r)["formId"][2:]
        s.wait(25); s.c(f"{d}.kill"); s.wait(40); s.note("stays", d)
    around(s, "ball")
    s.c("save srcbodies"); s.wait(60); s.c("load srcbodies"); loaded(s); s.third(); s.wait(300); look("loaded"); around(s, "loaded")
    day = float(s.c("getglobalvalue gamedayspassed").split(">>")[1]); s.c(f"set gamedayspassed to {day + 45}")        # long after the region has been filled again
    s.c("coc SanctuaryExt"); loaded(s); s.third(); s.wait(100); look("elsewhere, 45 days later")
    x, y, z = s.pos(); away(s, 25); s.shot("ask"); s.key("Down", 90, 8); s.key("Enter", 90, 1)
    a = math.radians(s.call("world.get", ref="0x14")["ref"]["angle"][2])
    s.cam((x + 88*math.sin(a) + 330*math.cos(a), y + 88*math.cos(a) - 330*math.sin(a), z + 150), (x + 88*math.sin(a), y + 88*math.cos(a), z + 40), 1)
    for i in range(5): s.shot(f"falling-{i}"); s.wait(10)
    s.wait(60); look("down"); b.equip(False); s.wait(30)
    hx, hy = x + 88*math.sin(a), y + 88*math.cos(a)
    for i, (u, v) in enumerate(((260, 0), (0, 260))): s.cam((hx + u, hy + v, z + 170), (hx, hy, z + 30)); s.shot(f"heap-{i}")
    s.third()
    s.note("where", [(k, s.c(f"{d}.getpos z")[-8:], s.c(f"{d}.getdead")[-4:], s.c(f"{d}.getitemcount F")[-5:]) for k, d in zip(kinds, dead)]); s.note("player", z)
    s.note("left on them", [(k, s.c(f"{d}.inv")[:600]) for k, d in zip(kinds, dead)]); s.note("player has", s.c("player.inv")[:3000])


def rob(s):
    """Living enemies lose what they carry and live on. A settler and a friend keep theirs. Later they are still without it."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1"); b.equip()
    look = lambda label: s.note(label, {k: v for k, v in b.ask(do="state").items() if k in ("robbed", "pieces", "refused", "worth", "bodies", "held_items")})
    kinds, them = os.environ.get("SRC_KINDS", "DE969 147389 1533A7 B2BF2 14CEA8").split(), []
    for kind in kinds:
        s.c("player.setangle z 270"); r = s.call("world.place", form="0x" + kind, distance=420, direction=0); them.append(r.get("ref", r)["formId"][2:]); s.wait(50)
        d = them[-1]; s.note(f"{kind} before", [s.c(f"{d}.gethostiletoactor player")[-10:], s.c(f"{d}.inv")[:900]]); s.shot(f"before-{kind}")
        at = [float(s.c(f"{d}.getpos {q}").split(">>")[1]) for q in "xy"]; s.c(f"player.setpos x {at[0] + 300}"); s.c(f"player.setpos y {at[1]}"); s.wait(15)
        s.key("event:Forward", 900, 60); look(f"after {kind}"); s.shot(f"after-{kind}"); s.note(f"{kind} after", [s.c(f"{d}.getdead")[-5:], s.c(f"{d}.inv")[:600]])
        s.c("player.setpos x -41668"); s.c("player.setpos y 58097"); s.wait(15)
    around(s, "ball")
    s.c("tcai"); s.wait(240); s.shot("fighting"); s.note("fighting", [(k, s.c(f"{d}.isincombat")[-5:], s.c(f"{d}.getdead")[-5:], s.c(f"{d}.inv")[:300]) for k, d in zip(kinds, them)]); s.c("tcai")
    s.c("save srcrob"); s.wait(60); s.c("coc DebugRange"); loaded(s); s.wait(60); s.c("coc SanctuaryExt"); loaded(s); s.wait(90)
    s.note("later", [(k, s.c(f"{d}.inv")[:500]) for k, d in zip(kinds, them)])
    s.c("load srcrob"); loaded(s); s.third(); s.wait(150); look("loaded"); s.note("loaded", [(k, s.c(f"{d}.inv")[:500]) for k, d in zip(kinds, them)]); s.shot("loaded")
    s.c(f"{them[0]}.kill"); s.wait(60); s.note("dead", s.c(f"{them[0]}.inv")[:500])


def featured(s):
    """The game shows some things large when the player gets them. First without the ball, then out of the hold, then off a body."""
    b = outdoors(s); hold = b.weapon[:-2] + "15"; things = os.environ.get("SRC_FEATURED", "EC4F7 178B63").split()
    def watch(label):
        for i in range(4): s.wait(25); s.shot(f"{label}-{i}")
        s.key("Escape", 60, 20); s.key("Escape", 60, 40); s.note(label, "still running")
    for t in things: s.c(f"player.additem {t} 1"); watch(f"console-{t}")
    s.c(f"player.additem {b.weapon} 1"); b.equip(); s.wait(60)
    for t in things: s.c(f"player.additem {t} 1"); watch(f"ball-{t}")
    for t in things:
        s.c(f"{hold}.additem {t} 1"); s.wait(20); away(s, 25); s.key("Down", 90, 8); s.key("Enter", 90, 1); watch(f"hold-{t}"); s.note("worth", b.ask(do="state")["worth"])


def legendary(s):
    """A legendary gun from the ground and one from a body are not sold. They come to the player as they were."""
    b = outdoors(s); s.c(f"player.additem {b.weapon} 1"); b.equip()
    look = lambda label: s.note(label, {k: v for k, v in b.ask(do="state").items() if k in ("rare", "worth", "bodies", "pieces", "held_items")})
    def put(form, mod=None):
        s.c("player.setangle z 270"); r = s.call("world.place", form="0x" + form, distance=230 if form == "4822" else 330, direction=0); d = r.get("ref", r)["formId"][2:]; s.wait(25)
        if mod: s.note("mod", s.c(f"{d}.attachmod {mod}")[-80:])
        return d
    def roll(): s.wait(20); s.key("event:Forward", 1000, 60); s.c("player.setpos x -41668"); s.c("player.setpos y 58097"); s.wait(15)
    for kind in os.environ.get("SRC_KINDS", "17E6F9").split():
        d = put(kind); s.c(f"{d}.kill"); s.wait(60); s.note("carries", s.c(f"{d}.inv")[:900])
        at = [float(s.c(f"{d}.getpos {q}").split(">>")[1]) for q in "xy"]; s.c(f"player.setpos x {at[0] + 260}"); s.c(f"player.setpos y {at[1]}"); roll(); look("legendary body")
    s.c("coc ConcordMuseum01"); loaded(s); s.third(); s.wait(40)            # in a settlement guns lying about are the player's
    for label, mod in (("plain gun", None), ("legendary gun", "1F6AD4")):
        r = s.call("world.place", form="0x4822", distance=230, direction=0); d = r.get("ref", r)["formId"][2:]; s.wait(30)
        if mod: s.note("mod", [s.c(f"{d}.attachmod {mod}")[-80:], s.c(f"{d}.amod {mod}")[-80:]])
        s.key("event:Forward", 900, 60); look(label)
    s.c("save srclegend"); s.wait(60); s.c("load srclegend"); loaded(s); s.third(); s.wait(200); look("loaded")
    away(s, 25); s.shot("ask"); s.key("Enter", 90, 1)
    for k in range(6): s.wait(15); s.note(f"menus {k}", s.call("input.state")["menus"])
    look("launched")
    end, begun = time.time() + 30, False
    while time.time() < end:
        t = b.ask(do="state")["scene"]["t"]; begun |= t >= 0
        if begun and t < 0: break
        time.sleep(.1)
    for k in range(40):                      # the caps first, then the legendary thing, shown large until a button is pressed
        open_ = s.call("input.state")["menus"]
        if "ExamineMenu" in open_: break
        s.wait(10)
    s.note("shown large", [k, open_, s.c("player.getitemcount F")]); closed(s); s.wait(100); look("after the picture"); have = s.c("player.inv"); s.note("in the pocket", have[:900])
    # what came back is dropped, rolled up from the ground and then put into the workshop of an own settlement
    s.key("R", 90, 90)
    mine = [m[1] for m in re.finditer(r"\(00([0-9A-F]{6})\)", have) if m[1] not in ("021B3B", "00000F")]
    for form in mine: s.c(f"player.drop {form} 1")
    s.wait(60); look("dropped"); s.key("event:Forward", 700, 60); s.key("event:Back", 1400, 60); look("rolled up again")
    hold, home = b.weapon[:-2] + "15", os.environ.get("SRC_BENCH", "1D0E2")
    s.c("coc StarlightDriveInExt"); loaded(s); s.third(); s.c("player.setpos x -41668"); s.c("player.setpos y 58097"); s.wait(90); s.c(f'{home}.cf "WorkshopScript.SetOwnedByPlayer" 1'); s.wait(300); s.c(f"{hold}.additem 1F90A 7")
    away(s, 150); s.key("Down", 90, 15); s.key("Enter", 90, 120); closed(s); s.wait(120); look("put into the workshop")
    s.note("workshop", [(f, s.c(f"{home}.getitemcount {f}")[-8:], s.c(f"player.getitemcount {f}")[-8:]) for f in mine + ["1F90A"]])


def away(s, frames=25):
    """The long press that puts the weapon away, and with it the question comes."""
    raised(s); s.call("input.button", key="R", holdMs=900)
    end = time.time() + 4
    while time.time() < end and "MessageBoxMenu" not in s.call("input.state")["menus"]: time.sleep(.05)
    s.wait(frames)


def control(s):
    """The ball comes with the weapon. Putting it away or taking it out of the hand brings the question, a tap of the key does not."""
    b = outdoors(s); s.third(); s.note("detection", s.c("tdetect")); s.c("player.stopcombat"); s.c(f"player.additem {b.weapon} 1")
    hold = b.weapon[:-2] + "15"; asked = lambda: "MessageBoxMenu" in s.call("input.state")["menus"]
    def look(label):
        r = b.ask(do="state"); s.note(label, {k: r[k] for k in ("copies", "hat", "arms", "pieces", "held_items", "choosing", "flight", "held")} | {"asked": asked(), "caps": s.c("player.getitemcount F")[-6:], "gun": s.c("player.getequipped 4822")[-3:]})
    fill = lambda n=5: [s.c(f"{hold}.additem 1F90A {n}"), s.wait(20)]
    pick = lambda downs: ([s.key("Down", 90, 8) for _ in range(downs)], s.key("Enter", 90, 60))
    s.c(f"player.equipitem {b.weapon}"); s.wait(90); look("equipped, nothing else pressed"); s.shot("equipped")
    s.call("input.button", key="R", holdMs=900); s.wait(120); look("put away empty"); s.shot("away-empty")
    s.key("R", 90, 90); look("drawn again")
    fill(); s.key("R", 90, 90); look("a tap with five on it")
    away(s); look("put away with five"); s.shot("asked"); pick(2); s.wait(90); look("keep rolling"); s.shot("rolling-on")
    away(s); look("put away a second time"); pick(2); s.wait(150); away(s); pick(1); s.wait(60); look("into the pocket")
    s.key("R", 90, 90); fill(); s.c(f"player.unequipitem {b.weapon}"); s.wait(60); look("taken out of the hand"); pick(2); s.wait(150); look("kept, back in the hand"); s.shot("back")
    s.c("player.additem 4822 1"); s.c("player.equipitem 4822"); s.wait(60); look("changed to a gun"); s.shot("gun"); pick(0); s.wait(40); look("launched with the gun"); s.shot("gun-flight")
    for _ in range(60):
        if b.ask(do="state")["flight"] < 0 and _ > 5: break
        s.wait(15)
    s.wait(200); look("after the launch"); s.shot("gun-after")
    s.c(f"player.equipitem {b.weapon}"); s.wait(120); fill(); look("the ball again")
    s.c("save srccontrol"); s.wait(60); s.c("load srccontrol"); loaded(s); s.third(); s.wait(150); look("loaded")
    s.c("coc ConcordMuseum01"); loaded(s); s.third(); s.wait(90); look("another place")
    s.note("detection", s.c("tdetect")); s.c("coc StarlightDriveInExt"); loaded(s); s.third(); s.c("tgm")
    r = s.call("world.place", form="0x20749", distance=500, direction=0); foe = r.get("ref", r)["formId"].removeprefix("0x"); s.c(f"{foe}.startcombat player"); s.wait(240)
    look("in a fight"); s.c("player.equipitem 4822"); s.wait(60); look("changed to a gun in the fight"); s.shot("fight-gun")


def songs(s):
    """Records the game while the ball rolls, after it is put away, and during the launch. heard.py tells what was played."""
    b = outdoors(s); s.third(); s.c("tdetect"); s.c(f"player.additem {b.weapon} 1"); s.wait(60)
    pid = next(p.pid for p in psutil.process_iter(["name"]) if p.info["name"] == "Fallout4.exe")
    def record(name, seconds): return subprocess.Popen([os.environ["SRC_LISTEN"], str(pid), str(seconds), str(b.out/f"{name}.wav")], stdout=subprocess.PIPE, creationflags=0x08000000)
    def done(r): s.note("recorded", r.communicate(timeout=60)[0].decode().strip())
    r = record("before", 6); time.sleep(6.5); done(r)
    s.c(f"player.equipitem {b.weapon}"); r = record("rolling", 20); time.sleep(20.5); done(r)
    s.c(f"{b.weapon[:-2]}15.additem 1F90A 5"); s.wait(20)
    s.call("input.button", key="R", holdMs=900); time.sleep(2); s.key("Down", 90, 8); s.key("Enter", 90, 30)
    r = record("away", 10); time.sleep(10.5); done(r)
    s.key("R", 90, 90); r = record("again", 14); time.sleep(14.5); done(r)
    for name, on in (("switched-off", 0), ("switched-on", 1)):       # the console takes the name of a variable, not its number
        s.note(name, [s.c(f"set SRCTakeMusic to {on}")[-60:], s.c("getglobalvalue SRCTakeMusic")[-30:]]); s.wait(90); r = record(name, 8); time.sleep(8.5); done(r)
    s.c(f"{b.weapon[:-2]}15.additem 1F90A 9"); s.wait(20); r = record("launch", 16); launched(s); time.sleep(15); done(r)
    s.note("files", str(b.out))


def tryout(s):
    """The game's own piece for comparison, then ours by the console and by the script. heard.py tells what was played."""
    b = outdoors(s); s.third(); s.c("tdetect"); light = b.weapon[:-3]; pid = next(p.pid for p in psutil.process_iter(["name"]) if p.info["name"] == "Fallout4.exe")
    for name, line, stop in (("silence", "", ""), ("own", "addmusic 3B565", "removemusic 3B565"), ("console", f"addmusic {light}860", f"removemusic {light}860"), ("script", 'cgf "SRCCollector.Tune" 1', 'cgf "SRCCollector.Tune" 0'), ("gone", "", ""), ("ring", 'cgf "SRCCollector.Ring" 0', "")):
        if line: s.c(line)
        r = subprocess.run([os.environ["SRC_LISTEN"], str(pid), "7", str(b.out/f"{name}.wav")], capture_output=True, text=True); s.note(name, r.stdout.strip())
        if stop: s.c(stop); s.wait(60)


def gift(s):
    """The ball comes once: outside in the Commonwealth, after some seconds and some steps."""
    b = outdoors(s); s.c("tdetect"); s.third(); known = b.weapon[:-3] + "81A"
    def has(label): s.note(label, {"balls": s.c(f"player.getitemcount {b.weapon}")[-40:], "given": s.c(f"getglobalvalue {known}")[-40:]})
    has("as the test came here"); s.c("coc DebugRange"); loaded(s); has("inside")
    s.note("set", [s.c("set SRCGiven to 0")[-80:], s.c(f"player.removeitem {b.weapon} 99")[-60:]]); has("at first")
    time.sleep(9); has("inside for nine seconds")
    s.key("event:Forward", 2500, 20); time.sleep(8); has("inside, after steps")
    s.c("coc StarlightDriveInExt"); loaded(s); s.move((-41668., 58097., 3985.), 270); s.third(); s.wait(60); time.sleep(7); has("outside again, standing"); s.key("event:Forward", 3000, 30); time.sleep(1); s.shot("gift"); has("after steps")
    s.c("save srcgift"); s.wait(90); s.c(f"player.removeitem {b.weapon} 99"); s.key("event:Forward", 2500, 20); time.sleep(8); has("thrown away, not given twice")
    s.c("load srcgift"); loaded(s); s.wait(60); has("after a load")


def closed(s):
    """The game stands still while it shows a thing large. Press what closes that."""
    for key in ("Enter", "E", "Tab", "Enter", "E", "Tab"):
        menus = s.call("input.state")["menus"]
        if "ExamineMenu" not in menus: return
        s.key(key, 90, 25); s.note(f"large, pressed {key}", s.call("input.state")["menus"])


def personal(s):
    """What a quest wants and what the game shows large goes straight to the player, from the ground, a body and a box."""
    b = outdoors(s); s.c("coc ConcordMuseum01"); loaded(s); s.third(); s.wait(40); s.c(f"player.additem {b.weapon} 1"); b.equip(); s.wait(40)
    look = lambda label: s.note(label, {k: v for k, v in b.ask(do="state").items() if k in ("refused", "bodies", "pieces", "held_items", "worth")})
    start, turn = s.pos(), s.call("world.get", ref="0x14")["ref"]["angle"][2]
    def put(form, distance=230):
        for axis, v in zip("xyz", start): s.c(f"player.setpos {axis} {v}")
        s.c(f"player.setangle z {math.degrees(turn)}"); s.wait(20)
        r = s.call("world.place", form="0x" + form, distance=distance, direction=0); d = r.get("ref", r)["formId"][2:]; s.wait(30); return d
    def roll(label):
        s.key("event:Forward", 900, 60); look(label)
        closed(s)
        s.key("event:Back", 900, 40)
    has = lambda *f: [s.c(f"player.getitemcount {x}")[-5:] for x in f]
    things = os.environ.get("SRC_SHOWN", "178B63 EC4F7").split()
    s.note("strength before", s.c("player.getav strength"))
    for form in things: put(form); roll(f"ground {form}"); s.note("in the pocket", has(form))
    s.note("strength after", s.c("player.getav strength"))
    d = put(os.environ.get("SRC_KIND", "20F489"), 300); s.c(f"{d}.additem EC4F7 1"); s.c(f"{d}.kill 14"); s.wait(120)
    at = [float(s.c(f"{d}.getpos {q}").split(">>")[1]) for q in "xy"]; x, y, z = s.pos(); s.note("body at", [at, x, y])
    roll("body"); s.note("in the pocket", has("EC4F7") + [s.c(f"{d}.getitemcount EC4F7")[-5:]])
    # a real quest item, in a quest alias, as it lies in the game
    for quest, ref, form, cell in json.loads(os.environ.get("SRC_QUEST", '[["bobblehead","180a2d","178b63",0],["serum","145730","b254d",0],["prop gun","8bb36","8bb31",0],["photo","18ac51","18ac1e",0]]')):
        s.c(f"player.moveto {ref}"); loaded(s); s.third(); s.wait(60); closed(s); s.key("event:Back", 500, 30); closed(s)
        s.note("quest item", [ref, form, s.c(f"{ref}.getdisabled")[-5:], has(form)]); s.key("event:Forward", 1300, 60); closed(s); look(f"quest {quest}"); s.note("in the pocket", has(form))
    away(s, 150); s.key("Enter", 90, 1); s.wait(900); s.note("after the launch", has(*things))


def settler(s):
    """Why the script leaves somebody lying: what it sees of him, and what happens when it is asked by hand."""
    b = outdoors(s)
    for kind, tie in (("14CEA8", True), ("14CEA8", False), ("20F489", False)):
        s.c("player.setangle z 270"); r = s.call("world.place", form="0x" + kind, distance=330, direction=0); d = r.get("ref", r)["formId"][2:]; s.wait(40)
        if tie: s.c(f'{d}.cf "ObjectReference.SetLinkedRef" 1D0E2 54BA6')
        s.c(f"{d}.kill 14" if tie else f"{d}.kill"); s.wait(80)          # only the player can kill a settler, others knock him down
        s.note(f"{kind} {tie}", [(f, s.c(f"{d}.{f}")[-60:]) for f in ("getdead", "getplayerteammate", "getdisabled", "getisid " + kind, "getessential", "isinfaction 1b513")])
        s.note("asked", s.c(f'cgf "SRCCollector.Carry" {int(d, 16) - 2**32} 0')[-120:]); s.wait(120)
        s.note("list", [b.ask(do="state")["bodies"], s.c(f"{d}.getpos z")[-10:], s.c(f"{d}.getdisabled")[-6:]])
    log = (sys.modules["lab"].INI / "Logs/Script/Papyrus.0.log").read_text("utf8", "replace").splitlines()
    s.note("script log", [x[-260:] for x in log if "SRC" in x or "crapRoll" in x][-25:])


def over(s, form):
    """Put the player so that the ball comes down on a placed thing, and roll a little."""
    at = [float(s.c(f"{form}.getpos {q}").split(">>")[1]) for q in "xyz"]
    s.c(f"player.setpos x {at[0] + 140}"); s.c(f"player.setpos y {at[1]}"); s.c(f"player.setpos z {at[2] + 40}"); s.c("player.setangle z 270"); s.wait(12); s.key("event:Forward", 350, 20)


def drums(s):
    """Walks over the drums of Starlight Drive-In without a stop. The log tells how long after the touch a thing sticks and is gone."""
    b = outdoors(s); s.c(f"player.additem {b.weapon} 1"); b.equip(); s.c(f'{os.environ.get("SRC_BENCH", "1D0E2")}.cf "WorkshopScript.SetOwnedByPlayer" 1'); s.c("tdetect"); s.wait(330)
    for f in "96658 96650 9664F 1B87DE 1B87E2".split():
        at = [float(s.c(f"{f}.getpos {q}").split(">>")[1]) for q in "xyz"]
        for q, v in zip("xyz", (at[0] + 420, at[1], at[2] + 60)): s.c(f"player.setpos {q} {v}")
        s.c("player.setangle z 270"); s.wait(60); s.key("event:Forward", 1500, 20); print(f, s.c(f"{f}.getdisabled")[-5:].strip(), flush=True)
    s.wait(60); s.note("drums", {k: v for k, v in b.ask(do="state").items() if k in ("pieces", "refused", "cost")})


def tidy(s):
    """Starlight Drive-In. Nothing goes while it is somebody else's. When it is the player's, debris and cars go and the rest stays."""
    b = outdoors(s); s.c(f"player.additem {b.weapon} 1"); b.equip(); bench = os.environ.get("SRC_BENCH", "1D0E2")
    look = lambda label: s.note(label, {k: v for k, v in b.ask(do="state").items() if k in ("pieces", "refused", "worth", "kept", "held_items", "cost")})
    loose = "96658 96657 96650 96651 96659 1B87DE 1B87E2 1D10F".split(); still = "9664F 9664D 1B87E0 96653 1D0FE".split(); stay = "30501 15F7A9 335A1 195228".split()
    off = lambda forms: [(f, s.c(f"{f}.getdisabled")[-5:].strip()) for f in forms]
    for f in loose[:3]: over(s, f)
    look("not ours"); s.note("not ours", off(loose[:3]))
    s.c(f'{bench}.cf "WorkshopScript.SetOwnedByPlayer" 1'); s.wait(60)
    r = s.call("world.place", form="0x" + os.environ.get("SRC_CONE", "24843"), distance=60, direction=0); own = r.get("ref", r)["formId"][2:]; over(s, own); s.note("built by the player", off([own]))
    for f in loose + still: over(s, f); s.shot(f"over-{f}")
    look("ours"); s.note("loose", off(loose)); s.note("still", off(still)); around(s, "ball")
    for f in stay: over(s, f)
    look("more"); s.note("sink, stove, tree, lamp", off(stay))
    s.c("save srctidy"); s.wait(60); s.c("load srctidy"); loaded(s); s.third(); s.wait(200); look("loaded"); around(s, "loaded")
    parts = ("731A4", "106D98", "1BF72D", "1FAA5", "AEC5C", "AEC5E", "59B3E")
    s.note("workshop before", s.c(f"{bench}.inv")[:900]); away(s, 150); s.shot("ask"); s.key("Down", 90, 15); s.key("Enter", 90, 120)
    s.note("workshop after", s.c(f"{bench}.inv")[:1500]); look("emptied"); s.note("after", off(loose + still))


def road(s):
    """Cones, carts and a car on an open road, launched for caps. Nothing that is fixed goes."""
    b = outdoors(s); s.c(f"player.additem {b.weapon} 1"); forms = os.environ["SRC_ROAD"].split()
    look = lambda label: s.note(label, {k: v for k, v in b.ask(do="state").items() if k in ("pieces", "refused", "worth", "kept", "held_items", "cost")})
    s.c(os.environ.get("SRC_CELL", "cow Commonwealth -15 11")); loaded(s); s.third(); s.wait(60); b.equip()
    for f in forms: over(s, f); s.shot(f"over-{f}")
    look("road"); s.note("gone", [(f, s.c(f"{f}.getdisabled")[-5:].strip()) for f in forms]); around(s, "ball")
    s.note("caps before", s.c("player.getitemcount F")); launched(s); s.wait(500); s.note("caps after", s.c("player.getitemcount F")); look("after"); s.shot("after")


def crowd(s):
    """As many bodies as the ball takes, what they cost, and all of them up into the sky for caps."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1"); b.equip(); dead = []
    b.phase("crowd-empty", lambda: s.key("event:StrafeLeft", 900, 0), shot=False); s.c("player.setpos y 58097")
    for i in range(int(os.environ.get("SRC_MANY", "14"))):
        s.c("player.setangle z 270"); r = s.call("world.place", form="0x" + ("20F489", "EDCCF")[i % 2], distance=190, direction=0); dead.append(r.get("ref", r)["formId"][2:])
        s.wait(8); s.c(f"{dead[-1]}.kill"); s.wait(30)
        s.key("event:Forward", 250, 6); s.key("event:Back", 250, 6)
    look = lambda label: s.note(label, {k: v for k, v in b.ask(do="state").items() if k in ("bodies", "pieces", "refused", "worth", "kept", "layer", "held_items")})
    look("crowd"); around(s, "crowd")
    b.phase("crowd-full", lambda: s.key("event:StrafeLeft", 900, 0))
    s.c("player.moveto 14"); s.c("coc DebugRange"); loaded(s); s.third(); s.wait(60)
    s.note("caps before", s.c("player.getitemcount F")); launched(s); begin = time.time(); last = -9
    while time.time() - begin < 22:
        t = b.ask(do="state")["scene"]["t"]
        if t >= 0 and t - last > 1.2: last = t; s.shot(f"sky-{int(t*100):04d}")
        elif last >= 0 and t < 0: break
        else: time.sleep(.03)
    s.wait(150); look("after"); s.note("caps after", s.c("player.getitemcount F")); s.note("left", [(d, s.c(f"{d}.getdisabled")[-5:]) for d in dead if "Invalid" not in s.c(f"{d}.getdead")]); s.shot("after")


def workshop(s):
    """In a settlement of the player's own the workshop is offered instead of the inventory, elsewhere and in others' it is not."""
    b = outdoors(s)
    s.third(); s.c(f"player.additem {b.weapon} 1"); b.equip(); s.wait(40)
    hold, bench = b.weapon[:-2] + "15", os.environ.get("SRC_BENCH", "1D0E2")
    fill = lambda: [s.c(f"{hold}.additem {form} {n}") for form, n in (("1F90A", 12), ("4822", 1), ("F", 25))]
    def counts():
        return {who: [s.c(f"{who}.getitemcount {f}") for f in ("1F90A", "4822", "F")] for who in ("player", bench)}
    at = s.call("world.get", ref="0x" + bench); s.note("bench", at.get("ref", at).get("position"))
    for owned in (False, True):
        s.c(f"{bench}.cf \"WorkshopScript.SetOwnedByPlayer\" {int(owned)}"); s.wait(120)
        fill(); s.note(f"owned {owned} before", counts())
        away(s, 150); s.shot(f"ask-{owned}"); s.key("Down", 90, 15); s.key("Enter", 90, 90)
        s.note(f"owned {owned} after", counts() | {"held": b.ask(do="state")["held_items"]})


def bench(s):
    """The way a player does it: caps, the weapons workbench, the list, one skin after the other. Going back costs nothing."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1"); s.c("player.additem F 2000"); b.equip(); s.wait(40)
    s.c("coc DebugRange"); loaded(s)            # a room of the base game with a workbench at (-752, -144, 0)
    s.third(); s.wait(30)
    for form, n in (("1F90A", 30), ("211C4", 20)): s.c(f"{b.weapon[:-2]}15.additem {form} {n}")
    caps = lambda: [s.c("player.getitemcount F")] + [s.c(f"player.getitemcount {b.weapon[:-2]}{n}") for n in range(71, 76)]
    for i, (x, y, yaw) in enumerate(((-752, -230, 0), (-752, -58, 180), (-838, -144, 90), (-666, -144, 270))):
        s.call("camera.set", mode="first"); s.move((x, y, 2), yaw); s.c("player.setangle x 25"); s.wait(45)
        s.key("E", 90, 150)
        menus = s.call("input.state")["menus"]; s.note(f"side {i}", menus)
        if any("Workbench" in m or "Examine" in m for m in menus):
            break
    s.shot("bench"); s.note("caps and loose skins", caps())
    for i, key in enumerate(os.environ.get("SRC_KEYS", "").split()):
        s.key(key, 90, 30); s.shot(f"key-{i}-{key}")
        if key == "Enter": s.wait(40); s.note(f"key {i}", caps()); s.shot(f"made-{i}")
    for key in ("Tab", "Tab", "Tab", "Enter"):        # out of the list, the slot, the weapon, and yes to leaving
        s.key(key, 90, 60)
    s.note("bench left", "ExamineMenu" not in s.call("input.state")["menus"])
    s.wait(90); s.note("caps left", caps())
    s.move((-752, -900, 2), 180); s.third(); s.wait(90)
    look = lambda name: (s.note(name, {k: b.ask(do="state")[k] for k in ("skin", "pieces", "held_items", "live", "off")}), s.shot(name))
    look("skin")
    s.key("Tab", 90, 90); s.key("D", 90, 60); s.shot("pipboy"); s.key("Tab", 90, 90)
    s.c("save srcskin"); s.wait(60); s.c("load srcskin"); loaded(s); s.wait(120); look("skin-loaded")


def arrival(s):
    """The first ball: a small quest asks for it, the first time in the hand brings the picture, and only that time."""
    b = outdoors(s); way = os.environ.get("SRC_WAY", "plain"); s.c("tdetect")
    def see(label):
        d = b.ask(do="state"); s.note(label, {k: d.get(k) for k in ("meeting", "falling", "flight", "live", "held_items")} | {"stage": s.c("getstage SRCFirstBall")[-6:], "done": s.c("getqc SRCFirstBall")[-5:], "given": s.c("getglobalvalue SRCGiven")[-5:], "menus": s.call("input.state")["menus"]}); return d
    if way == "made":                   # a ball from elsewhere before the gift: the picture comes, the quest does not
        s.c(f"player.additem {b.weapon} 1"); s.c("set SRCGiven to 0"); s.wait(10)
    else:
        s.c("set SRCGiven to 0"); s.wait(400); s.key("event:Forward", 1500, 60); s.shot("quest"); see("given"); s.wait(120); s.shot("quest-later")
        s.key("Tab", 90, 150); s.key("Tab", 90, 120)
    if way == "fight": s.c("player.placeatme 22B62E 1"); s.wait(120); s.note("fighting", s.c("player.isincombat"))
    begin = time.time(); b.equip(); saved = False; n = 0; last = None
    while time.time() - begin < 24:
        d = b.ask(do="state"); t = d["scene"]["t"]
        if t != last: print("arrival", round(time.time() - begin, 2), {k: d.get(k) for k in ("meeting", "flight", "falling", "live")}, "t", t, flush=True)
        if os.environ.get("SRC_NOSHOT") != "1" and (d["meeting"] >= 0 or t >= 0 or d["falling"] >= 0 or n < 3): s.shot(f"{n:02d}"); n += 1
        if os.environ.get("SRC_NOSHOT") == "1" and t > 5 and not n: s.shot("thumb"); n = 9
        if way == "save" and t > 4 and not saved: s.c("save srcarrival"); saved = True; print("saved", flush=True)
        if way == "skip" and t > 4 and not saved: s.key("Enter", 90, 2); saved = True; print("skipped", flush=True)
        if last is not None and last >= 0 and t < 0 and d["flight"] < 0 and d["falling"] < 0: break
        last = t; time.sleep(.12)
    see("over")
    for i in range(10): time.sleep(1); s.shot(f"after-{i}")
    see("a little later")
    if way == "save": s.c("load srcarrival"); loaded(s); s.wait(200); see("loaded"); s.shot("loaded")
    b.equip(False); s.wait(90); b.equip(); s.wait(20); d = see("a second time"); s.wait(60); d = see("still"); s.shot("second")
    assert d["scene"]["t"] < 0 and d["meeting"] < 0, "the picture came twice"


def words(s):
    """Which part of the picture keeps the game's messages from the screen afterwards?"""
    b = outdoors(s); s.c("tdetect"); s.c(f"player.additem {b.weapon} 1")
    for way in (1, 0):
        b.equip(False); s.wait(60); s.c("set SRCGiven to 1"); b.ask(do="state", hudway=way); b.equip(); time.sleep(5); s.key("Enter", 90, 9); begin = time.time()
        for i in range(9): time.sleep(.9); s.shot(f"way-{way}-{round(10*(time.time() - begin)):03d}")
        s.c("player.additem 1F90A 1"); time.sleep(1); s.shot(f"way-{way}-added"); s.wait(200)


def chemistry(s):
    """A lost ball is made again at the chemistry station, and what the old one carried is still there."""
    b = outdoors(s); s.c(f"player.additem {b.weapon} 1"); b.equip(); s.c(f"{b.weapon[:-2]}15.additem 1F90A 5"); s.wait(60); count = lambda: [s.c(f"player.getitemcount {f}")[-5:] for f in (b.weapon, "731A4", "106D98", "AEC5F")]
    see = lambda label: s.note(label, {k: v for k, v in b.ask(do="state").items() if k in ("held_items", "choosing", "flight", "live")} | {"menu": "MessageBoxMenu" in s.call("input.state")["menus"], "caps, cans": [s.c(f"player.getitemcount {f}")[-5:] for f in ("F", "1F90A")]})
    see("five on it"); s.c(f"player.unequipitem {b.weapon}"); s.wait(120); see("unequipped"); s.key("Tab", 90, 120); see("after Tab")
    if "MessageBoxMenu" in s.call("input.state")["menus"]: s.key("Down", 90, 8); s.key("Down", 90, 8); s.key("Enter", 90, 120); see("keep rolling")
    s.c("coc DebugRange"); loaded(s); s.third(); s.wait(30); see("elsewhere")
    s.c(f"player.removeitem {b.weapon} 99"); s.wait(120); see("the ball is lost")
    if "MessageBoxMenu" in s.call("input.state")["menus"]: s.key("Down", 90, 8); s.key("Down", 90, 8); s.key("Enter", 90, 120); see("lost, keep rolling")
    s.note("balls", count()[0])
    for f in ("731A4", "106D98", "AEC5F"): s.c(f"player.additem {f} 20")
    s.note("still on the ball", {k: v for k, v in b.ask(do="state").items() if k in ("held_items", "choosing")})
    had = os.environ.get("SRC_HAD") == "1"
    if not had: s.c(f"player.removeitem {b.weapon} 99")
    s.move((0, 0, 2), 0) if os.environ.get("SRC_AT") is None else s.move(tuple(map(float, os.environ["SRC_AT"].split())), 0); s.wait(30)
    r = s.call("world.place", form="0x" + os.environ.get("SRC_STATION", "12F2F5"), distance=120, direction=0); s.note("station", r.get("ref", r)); s.wait(60)
    s.call("camera.set", mode="first"); s.c("player.setangle x 20"); s.wait(40); s.note("before", count()); s.key("E", 90, 200); s.note("menus", s.call("input.state")["menus"]); s.shot("station")
    for i, key in enumerate(os.environ.get("SRC_KEYS", "").split()): s.key(key, 90, 40); s.shot(f"key-{i}-{key}")
    s.note("after", count())
    for key in ("Tab", "Tab", "Enter"): s.key(key, 90, 90)        # out of the list, out of the station, yes
    s.wait(120); s.note("left", s.call("input.state")["menus"])
    s.third(); b.equip(); s.wait(120); s.note("again", {k: v for k, v in b.ask(do="state").items() if k in ("skin", "pieces", "held_items", "live")}); s.shot("again")


def preview(s):
    """Our weapon at the workbench next to two of the base game's, to see whether the menu shows a model at all."""
    b = outdoors(s)
    more = os.environ.get("SRC_MORE", "").split()           # other weapons of a trial package, by their last three digits
    for form in (b.weapon, "4822", "142FAB", *(b.weapon[:-3] + n for n in more)): s.c(f"player.additem {form} 1")
    s.c("coc DebugRange"); loaded(s); s.third(); s.wait(30)
    s.call("camera.set", mode="first"); s.move((-752, -230, 2), 0); s.c("player.setangle x 25"); s.wait(45); s.key("E", 90, 150)
    for i in range(3 + len(more)): s.shot(f"item-{i}"); s.key("Down", 90, 60)


def skins(s):
    """Every skin on the ball, one after the other, with things on it that go over."""
    b = outdoors(s)
    s.c(f"player.additem {b.weapon} 1"); b.equip(); s.wait(40)
    s.c("coc DebugRange"); loaded(s); s.move((-752, -900, 2), 180); s.third(); s.wait(40)
    for n in range(6):
        if n == 5: s.c(f"{b.weapon[:-2]}15.additem 1F90A 30")
        b.ask(do="state", skin=n); s.wait(90)
        r = b.ask(do="state"); s.note(f"skin {n}", {k: r[k] for k in ("skin", "pieces", "live", "off")})
        x, y, z = s.pos(); s.cam((x + 170, y - 250, z + 120), (x, y - 88, z + 62)); s.shot(f"skin-{n}"); s.third()


PARTS = {"drums": drums, "tidy": tidy, "road": road, "rob": rob, "legendary": legendary, "settler": settler, "personal": personal, "control": control, "songs": songs, "gift": gift, "tryout": tryout, "featured": featured, "bodies": bodies, "crowd": crowd, "heap": heap, "lamps": lamps, "rooms": rooms, "scene": scene, "inside": inside, "stage": stage, "hands": hands, "collect": collect, "launch": launch, "owned": owned, "boxes": boxes, "bench": bench, "chemistry": chemistry, "arrival": arrival, "words": words, "skins": skins, "preview": preview, "workshop": workshop, "eyes": eyes, "plain": plain, "walk": walk, "contact": contact, "stairs": stairs, "life": life}


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "report":
        table = report(sys.argv[2])
        (Path(sys.argv[2]) / "summary.json").write_text(json.dumps(table, indent=2), "utf8")
        return
    if sys.argv[1:2] != ["run"]:
        raise SystemExit(__doc__)
    L = lab()
    from session import Session
    parts = [PARTS[p] for p in sys.argv[2:] or ["walk"]]
    install(L, STAGE / os.environ.get("SRC_STAGE", "FollowMarked"))
    if os.environ.get("SRC_TRACE"):         # script messages, in Documents/My Games/Fallout4/Logs/Script
        plain_profile = L.profile
        def traced(*a, **k):
            prefs, custom = plain_profile(*a, **k)
            return prefs, custom + b"[Papyrus]\r\nbEnableLogging=1\r\nbEnableTrace=1\r\nbLoadDebugInformation=1\r\n"
        L.profile = traced
    if os.environ.get("SRC_NOSHOT"):        # a picture taken before the game shows an item large ends in the graphics driver
        Session.shot = lambda self, name: None
    started = time.monotonic()
    L.run(lambda ctx: [part(Session(ctx)) for part in parts])
    print("Session", round(time.monotonic()-started), "s", flush=True)


if __name__ == "__main__":
    main()
