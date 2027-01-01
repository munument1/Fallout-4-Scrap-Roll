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
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
STAGE = ROOT / "build/collect"
RESULTS = STAGE / "follow-results"
FIELDS = ("dt", "cost", "yaw", "feet", "body", "target", "drawn", "contact", "mark", "eyes", "slope", "hit")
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
        "update_ms_median_p99_max": [round(x, 2) for x in (statistics.median(gaps), sorted(gaps)[int(len(gaps)*.99)], max(gaps))],
        "plugin_ms_median_max": [round(f([r["cost"] for r in rows]), 3) for f in (statistics.median, max)],
        "mark_turn_degrees": round(math.degrees(roll), 1),
        "feet_rise": round(max(r["feet"][2] for r in rows) - min(r["feet"][2] for r in rows), 1),
        "yaw_turned_degrees": round(math.degrees(sum(abs(math.remainder(b["yaw"]-a["yaw"], 2*math.pi)) for a, b in pairs)), 1),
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
    files = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}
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
                                                 "feet_rise", "yaw_turned_degrees", "height_step_max", "update_ms_median_p99_max")} | {"later": r["laterMoves"], "tasks": r["tasks"]})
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


def outdoors(s):
    from isolated import street
    street(s, p=(-41668., 58097., 3985.), yaw=270)
    for c in ("tgm", "tcai"):
        s.c(c)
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


PARTS = {"eyes": eyes, "plain": plain, "walk": walk, "contact": contact, "stairs": stairs, "life": life}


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
    started = time.monotonic()
    L.run(lambda ctx: [part(Session(ctx)) for part in parts])
    print("Session", round(time.monotonic()-started), "s", flush=True)


if __name__ == "__main__":
    main()
