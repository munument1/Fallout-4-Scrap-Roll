"""The played shots of the trailer, recorded from the window of the isolated test game while the ball is really rolled there.
python -B film/shoot.py run <shot ...>     writes build/film/takes/<shot>.mkv"""
import ctypes as X
import ctypes.wintypes as Y
import math
import os
import random
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"test/collect"))
import follow as F
import psutil

OUT = ROOT/"build/film/takes"
JUNK = "22C1F0 1F90A 211C4 192D5D 1A7DA5 1C9E92 1C88E7 1C7F28 14DD32 1F90A 14DD23 1C7F23 1C7F1F 211C4 14DD17 1A7DA6".split()      # bear, can, cup, fan, globe, clock, typewriter, camera, pin, toy car, oil, tape, ball
CARS = "1A304B 1B8A9B 188D20 1A3052 1A6602 188D20 1B2DB3".split()
CONE, CART = "24843", "625E4"
window = []
SIDE = CHECK = False


def hwnd():
    """The game's window, 1920 by 1080 and beside the desktop, without the focus."""
    if window: return window[0]
    u = X.windll.user32; pid = next(p.pid for p in psutil.process_iter(["name"]) if p.info["name"] == "Fallout4.exe"); found = []

    def each(h, _):
        q, r = Y.DWORD(), Y.RECT(); u.GetWindowThreadProcessId(h, X.byref(q)); u.GetClientRect(h, X.byref(r))
        if q.value == pid and r.right >= 600: found.append((h, r.right, r.bottom))
        return True
    u.EnumWindows(X.WINFUNCTYPE(X.c_bool, Y.HWND, Y.LPARAM)(each), 0); h, w, k = found[0]; r = Y.RECT(); u.GetWindowRect(h, X.byref(r))
    u.SetWindowPos.argtypes = [Y.HWND, Y.HWND] + [X.c_int]*4 + [Y.UINT]; u.SetWindowPos(h, 1, u.GetSystemMetrics(76) + u.GetSystemMetrics(78) + 40, 0, r.right - r.left + 1920 - w, r.bottom - r.top + 1080 - k, 0x0450)
    time.sleep(1); u.GetClientRect(h, X.byref(r)); print("window", r.right, r.bottom, flush=True); window.append(h); return h


def take(s, name, act, tail=.4):
    """Records while act() plays."""
    OUT.mkdir(parents=True, exist_ok=True); h = hwnd(); path = OUT/f"{name}.mkv"
    p = subprocess.Popen([os.environ["FFMPEG"], "-v", "error", "-y", "-f", "lavfi", "-i", f"gfxcapture=hwnd={h}:capture_cursor=0:max_framerate=60,hwdownload,format=bgra", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14",
                          "-threads", "4", "-vf", "crop=trunc(iw/2)*2:trunc(ih/2)*2", "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    time.sleep(1.2); begin = time.time(); act(); time.sleep(tail); print("take", name, f"{time.time() - begin:.1f} s", flush=True); p.communicate(b"q", timeout=40)


def path(s, ms=6500):
    """Walks ahead once without the ball, notes the ground, and goes back."""
    job = [s.pos()]
    for _ in range(round(ms/400)):
        s.key("event:Forward", 400, 2); q = s.pos()
        if math.dist(q[:2], job[-1][:2]) > 20: job.append(q)
    return job


def along(points, far):
    """A point of the path this far on, and the heading there."""
    for a, b in zip(points, points[1:]):
        d = math.dist(a[:2], b[:2])
        if far <= d: k = far/d; return [u + (v - u)*k for u, v in zip(a, b)], math.atan2(b[0] - a[0], b[1] - a[1])
        far -= d
    return points[-1], math.atan2(points[-1][0] - points[-2][0], points[-1][1] - points[-2][1])


def lay(s, points, form, far, side=0., up=12., turn=0.):
    (x, y, z), a = along(points, far); r = s.call("world.place", form="0x" + form, distance=300, direction=0); i = r.get("ref", r)["formId"][2:]
    for c in ("disable", f"setpos x {x + side*math.cos(a)}", f"setpos y {y - side*math.sin(a)}", f"setpos z {z + up}", f"setangle z {math.degrees(a) + turn}", "enable"): s.c(f"{i}.{c}")
    return i


STREET, WAY = (-80781., 89013., 7800.), 49.3         # the road through Sanctuary, flat and straight for 3000 units
EYES = dict(side="1 350 60 55 0", left="1 -330 120 70 0", front="1 150 430 45 0", low="1 -210 260 -35 25", high="1 190 -330 330 0", back=None)


def ready(s, yaw=WAY, at=STREET, hour=13):
    """Third person in the street, clear sky, nothing of the interface on the picture."""
    b = F.outdoors(s); s.c("coc SanctuaryExt"); F.loaded(s); s.move(at, yaw); F.face(s, yaw)
    s.c(f"set gamehour to {hour}"); s.c("fw 2b52a"); s.c("tdetect"); s.c(f"player.additem {b.weapon} 1"); b.ask(do="state", stage=1); hwnd(); s.wait(40); return b


def go(s, ms): s.key("event:Forward", ms, 0)


def home(s): s.move(STREET, WAY); F.face(s, WAY); s.wait(60)


def roll(b, name, ms, *eyes):
    """Records one roll up the street. The camera changes at the times given: (seconds, name of EYES)."""
    s = b.s; s.c("tm")
    b.ask(do="state", eye=EYES[eyes[0][1]] or "0")
    def act():
        begin = time.time(); s.call("input.button", key="event:AutoMove", holdMs=90)
        for when, eye in eyes[1:]: time.sleep(max(0, when - time.time() + begin)); b.ask(do="state", eye=EYES[eye] or "0")
        time.sleep(max(0, ms/1000 - time.time() + begin)); s.call("input.button", key="event:AutoMove", holdMs=90)
    take(s, name + "-side"*SIDE, act); b.ask(do="state", eye="0"); s.c("tm"); r = b.ask(do="state"); print(name, "on the ball", r["pieces"], "bodies", r["bodies"], "refused", r["refused"], "at", [round(v) for v in s.pos()], flush=True)


def straight(s, ms):
    """The path of a roll this long."""
    p = path(s, ms); print("path", [[round(v) for v in q] for q in p[::4] + p[-1:]], flush=True); home(s); return p


def junk(s):
    """Rolling along a street that is full of junk."""
    b = ready(s); p = straight(s, 6500); rng = random.Random(4); long = sum(math.dist(u[:2], v[:2]) for u, v in zip(p, p[1:]))
    for i in range(54): lay(s, p, JUNK[i % len(JUNK)], 240 + i*(long - 300)/54, 62*math.sin(i*1.9) + rng.uniform(-14, 14))
    s.wait(60); b.equip(); s.wait(150); roll(b, "junk", 6500, *(((0, "left"), (2.2, "low"), (4.3, "high")) if SIDE else ((0, "back"), (2.4, "side"), (4.6, "front")))); F.around(s, "junk")


def arrival(s):
    """The very first ball: the quest, the sky, the Star Keeper, and the ball falls down. SRC_TWIST=1 fetches him in a bad pose."""
    b = ready(s); s.c("set SRCGiven to 0"); hwnd()
    b.ask(do="state", hudway=2 if os.environ.get("SRC_TWIST") else 0)
    def act():
        time.sleep(5.2); go(s, 1100); time.sleep(7)
        s.c(f"player.equipitem {b.weapon}"); time.sleep(20)
    take(s, "arrival" + ("-twist" if os.environ.get("SRC_TWIST") else ""), act)


def first(s):
    """The ball comes out as it is equipped, and takes the first few things."""
    b = ready(s); p = straight(s, 2600)
    for i, f in enumerate(("1F90A", "211C4", "22C1F0", "192D5D", "1F90A", "1C9E92")): lay(s, p, f, 300 + 70*i, (-1)**i*26)
    s.wait(90); s.c("tm")
    def act(): s.c(f"player.equipitem {b.weapon}"); time.sleep(1.6); go(s, 2600)
    take(s, "first", act); s.c("tm")


def road(s):
    """Cones, carts and cars."""
    b = ready(s); p = straight(s, 6800); long = sum(math.dist(u[:2], v[:2]) for u, v in zip(p, p[1:])); n = [CONE, CART, CONE, CARS[0], CART, CARS[3], CONE, CARS[2], CARS[4], CART, CARS[1]]
    for i, f in enumerate(n): lay(s, p, f, 320 + i*(long - 420)/len(n), 30*(-1)**i if f in (CONE, CART) else 0, 14, 70 if f in CARS else 20*i)
    s.wait(90); b.equip(); s.wait(150); roll(b, "road", 6800, *(((0, "high"), (2.4, "left"), (4.6, "front")) if SIDE else ((0, "back"), (2.4, "low"), (4.5, "side")))); F.around(s, "road")


def boxes(s):
    """Everything in the boxes, and the boxes stay."""
    b = ready(s); p = straight(s, 4200); ids = [lay(s, p, f, 320 + 190*i, 34*(-1)**i, 4, 90) for i, f in enumerate(("1A037F", "5D8F8", "64A3C", "59A9A", "1A0380"))]
    for k, i in enumerate(ids): [s.c(f"{i}.additem {f} 1") for f in (JUNK[k*3 % 16], JUNK[(k*3 + 1) % 16], JUNK[(k*3 + 2) % 16], "22C1F0")]
    s.wait(90); b.equip(); s.wait(150); roll(b, "boxes", 4200, *(((0, "left"), (2, "front")) if SIDE else ((0, "side"), (2.1, "high")))); F.around(s, "boxes")


def raiders(s):
    """Fallen raiders stick, the standing ones only lose their things."""
    b = ready(s); p = straight(s, 5400)
    for i in range(5):
        d = lay(s, p, ("EDCCF", "20F489")[i % 2], 380 + 200*i, 26*(-1)**i); s.wait(6)
        if i != 2: s.c(f"{d}.kill")
    s.wait(200); b.equip(); s.wait(150); roll(b, "raiders", 5400, *(((0, "high"), (2.7, "left")) if SIDE else ((0, "back"), (1.8, "side"), (3.6, "front")))); F.around(s, "raiders")


def skins(s):
    """One short roll with each skin."""
    b = ready(s); b.equip()
    for n, name in enumerate(("beach", "melon", "atomic", "night", "brass"), 1):
        home(s); b.ask(do="state", skin=n); s.wait(60); roll(b, f"skin-{name}", 2200, (0, ("side", "front", "left", "low", "side")[n - 1]))


def launch(s):
    """Hold reload, choose the sky, and watch Father."""
    b = ready(s); p = straight(s, 3200); rng = random.Random(2)
    for i in range(26): lay(s, p, JUNK[i % len(JUNK)], 250 + i*24, 60*math.sin(i*1.9))
    s.wait(60); b.equip(); s.wait(150); go(s, 3200); s.wait(30)
    def act():
        s.call("input.button", key="R", holdMs=900); time.sleep(1.7); s.call("input.button", key="Enter", holdMs=90); time.sleep(14.5)
    take(s, "launch", act)


def thumb(s):
    """For the thumbnail: the hat behind a ball that has just taken something, the player's face, and Father's."""
    b = ready(s); p = straight(s, 5200)
    for i in range(44): f = ("22C1F0", CONE, "192D5D", "1F90A", CART, "1C88E7", "14DD32", "1A7DA5")[i % 8]; lay(s, p, f, 240 + i*42, 66*math.sin(i*1.9))
    EYES.update(t1="1 190 130 80 20", t2="1 -190 130 80 20", t3="1 230 30 95 25", t4="1 -215 -40 100 25", t5="1 90 210 120 30")
    s.wait(60); b.equip(); s.wait(150); roll(b, "thumb-roll", 6000, (0, "t1"), (1.3, "t2"), (2.5, "t3"), (3.7, "t4"), (4.8, "t5"))
    s.c("tm"); s.call("input.button", key="R", holdMs=900); time.sleep(1.7)
    def act():
        s.call("input.button", key="Enter", holdMs=90); time.sleep(4.2); s.c("fov 32"); time.sleep(4.5); s.c("fov 80"); time.sleep(4)
    take(s, "thumb-father", act); s.wait(60); s.c("fov 50")
    def face():
        for eye in ("3 0 85 4 0", "3 40 75 2 0", "3 -40 75 2 0", "3 65 50 6 0", "3 -65 50 6 0"): b.ask(do="state", eye=eye); time.sleep(1.2)
    take(s, "thumb-face", face); s.c("fov 80"); b.ask(do="state", eye="0"); s.c("tm")


def legs(s, name="yard-run"):
    """Straight runs through the yard, each without a stop."""
    for k, f in enumerate("96658 96650 1B87DE 1D10F".split()):
        at = [float(s.c(f"{f}.getpos {q}").split(">>")[1]) for q in "xyz"]
        for q, v in zip("xyz", (at[0] + 420, at[1], at[2] + 60)): s.c(f"player.setpos {q} {v}")
        s.c("player.setangle z 270"); s.wait(60); take(s, f"{name}-{k}", lambda: s.key("event:Forward", 2600, 10))


def blink(s):
    """Does the player ever vanish? The scene of the settlement, first with the game's own camera, then with the one of the film."""
    global CHECK; CHECK = True; settlement(s); CHECK = False


def backed(s):
    """The player with the back to a shed, so the game's camera has no room. Seen from above, with a note of every frame."""
    b = F.outdoors(s); s.c(f"player.additem {b.weapon} 1"); hwnd(); s.c("set gamehour to 13"); s.c("tdetect"); b.equip(); s.wait(240); s.c("tm")
    at = [float(s.c(f"1D10F.getpos {q}").split(">>")[1]) for q in "xyz"]
    for q, v in zip("xyz", (at[0] + 420, at[1], at[2] + 60)): s.c(f"player.setpos {q} {v}")
    s.c("player.setangle z 270"); s.wait(40); b.ask(do="state", eye=EYES["high"], watch=1); s.key("event:Forward", 2600, 10)
    def turn():
        for a in (270, 300, 330, 0, 30, 60, 90, 120, 150, 180): s.c(f"player.setangle z {a}"); s.wait(25)
        s.key("event:Forward", 500, 5)
    take(s, "backed", turn); b.ask(do="state", eye="0"); take(s, "backed-game", turn); s.c("tm")


def settlement(s):
    """Starlight Drive-In of the player's own: the ball clears the yard. Seen from the same place before and after."""
    b = F.outdoors(s); bench = "1D0E2"; s.c(f"player.additem {b.weapon} 1"); s.c(f'{bench}.cf "WorkshopScript.SetOwnedByPlayer" 1'); s.c("tdetect"); hwnd()
    loose = "96658 96657 96650 96651 96659 1B87DE 1B87E2 1D10F 9664F 9664D 1B87E0 96653 1D0FE".split(); F.over(s, loose[0]); s.c("set gamehour to 13"); at = {f: [float(s.c(f"{f}.getpos {q}").split(">>")[1]) for q in "xyz"] for f in loose}; print(at, flush=True)
    s.wait(200); s.c("fw 2b52a"); b.equip(); s.wait(90); s.c("tm")
    near = [v for v in at.values() if math.dist(v[:2], at[loose[0]][:2]) < 1500]; x, y, z = (sum(v[i] for v in near)/len(near) for i in range(3)); print("middle", [round(v) for v in (x, y, z)], len(near), flush=True)
    def view(name):
        for k, (u, v, h) in enumerate(((1100, -700, 620), (-900, -900, 560))): s.cam((x + u, y + v, z + h), (x, y, z), 40); take(s, f"yard-{name}-{k}", lambda: time.sleep(1.8)); s.shot(f"yard-{name}-{k}")
        s.third(); s.wait(20)
    view("before"); F.face(s, 270);
    for n, eye in (("blink-film-a", EYES["high"]), ("blink-game", "0"), ("blink-film-b", EYES["high"])) if CHECK else (("yard-run", EYES["high"]),): b.ask(do="state", eye=eye, **({"watch": 1} if n != "blink-game" and n != "blink-film-b" else {})); s.wait(20); legs(s, n)
    b.ask(do="state", eye="0"); s.c("player.setpos x -41668"); s.c("player.setpos y 58097"); s.wait(40); view("after"); s.c("tm")


def scout(s):
    """Two streets from above, with cars 800 units apart as a scale, and the ball rolling there seen by the cameras for filming."""
    b = F.outdoors(s); s.c("tdetect"); s.c(f"player.additem {b.weapon} 1")
    for cell in ("ConcordExt", "SanctuaryExt"):
        s.c(f"coc {cell}"); F.loaded(s); s.c("set gamehour to 13"); s.third(); s.wait(60); x, y, z = s.pos(); print(cell, [round(v) for v in (x, y, z)], flush=True)
        for u, v in ((0, 0), (800, 0), (0, 800), (0, 1600)):
            i = s.call("world.place", form="0x" + CARS[0], distance=300, direction=0); i = i.get("ref", i)["formId"][2:]
            for c in ("disable", f"setpos x {x + u}", f"setpos y {y + v}", f"setpos z {z + 250}", "enable"): s.c(f"{i}.{c}")
        for u, v in ((0, 0), (0, 2000), (2000, 0), (0, -2000), (-2000, 0)): s.cam((x + u, y + v - 1, z + 2600), (x + u, y + v, z), 30); s.shot(f"{cell}-{u}-{v}")
        s.third()
    F.face(s, 90); b.equip(); s.wait(60)
    for name, eye in (("side", "1 330 40 50 0"), ("front", "1 120 420 30 0"), ("low", "1 -260 160 -30 10")):
        b.ask(do="state", eye=eye); s.wait(20); s.shot(f"eye-{name}"); s.key("event:Forward", 900, 0); s.shot(f"eye-{name}-rolled"); print(name, s.pos(), flush=True)


if __name__ == "__main__":
    for n in ("junk", "road", "boxes", "raiders"):
        def aside(s, f=globals()[n]): global SIDE; SIDE = True; f(s); SIDE = False
        F.PARTS[n + "-side"] = aside
    F.PARTS.update(junk=junk, first=first, arrival=arrival, road=road, boxes=boxes, raiders=raiders, skins=skins, launch=launch, thumb=thumb, settlement=settlement, blink=blink, backed=backed, scout=scout); F.main()
