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
CARS = "1A304B 1B2DB3 194634 E6CC2 188D20 1B8AA6 1A6395".split()
CONE, CART = "24843", "625E4"
window = []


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


def ready(s, yaw, at=None, hour=13):
    """Third person, clear sky, nothing of the interface on the picture."""
    b = F.outdoors(s)
    if at: s.move(at, yaw); F.face(s, yaw)
    s.c(f"set gamehour to {hour}"); s.c("tdetect"); s.c(f"player.additem {b.weapon} 1"); hwnd(); s.wait(40); return b


def go(s, ms): s.key("event:Forward", ms, 0)


def junk(s):
    """Rolling along a street that is full of junk."""
    b = ready(s, 270); p = path(s); home = p[0]; rng = random.Random(4); long = sum(math.dist(u[:2], v[:2]) for u, v in zip(p, p[1:])); print("path", round(long), flush=True)
    for i in range(54): lay(s, p, JUNK[i % len(JUNK)], 260 + i*(long - 350)/54, 62*math.sin(i*1.9) + rng.uniform(-14, 14))
    s.move(home, 270); F.face(s, 270); s.wait(60); b.equip(); s.wait(120); s.c("tm"); take(s, "junk", lambda: go(s, 6500)); s.c("tm")
    F.around(s, "junk")


def arrival(s):
    """The very first ball: the quest, the sky, the Star Keeper, and the ball falls down. SRC_TWIST=1 fetches him in a bad pose."""
    b = ready(s, 270); s.c("set SRCGiven to 0"); home = s.pos(); hwnd()
    b.ask(do="state", hudway=2 if os.environ.get("SRC_TWIST") else 0)
    def act():
        time.sleep(5.2); go(s, 1100); time.sleep(7)
        s.c(f"player.equipitem {b.weapon}"); time.sleep(20)
    take(s, "arrival" + ("-twist" if os.environ.get("SRC_TWIST") else ""), act)


def first(s):
    """The ball comes out as it is equipped, and takes the first few things."""
    b = ready(s, 270); p = path(s, 2600)
    for i, f in enumerate(("1F90A", "211C4", "22C1F0", "192D5D", "1F90A", "1C9E92")): lay(s, p, f, 300 + 70*i, (-1)**i*26)
    s.move(p[0], 270); F.face(s, 270); s.wait(90); s.c("tm")
    def act(): s.c(f"player.equipitem {b.weapon}"); time.sleep(1.6); go(s, 2600)
    take(s, "first", act); s.c("tm")


def road(s):
    """Cones, carts and cars."""
    b = ready(s, 270); p = path(s); long = sum(math.dist(u[:2], v[:2]) for u, v in zip(p, p[1:])); n = [CONE, CART, CONE, CARS[0], CART, CARS[3], CONE, CARS[2], CARS[4], CART, CARS[1]]
    for i, f in enumerate(n): lay(s, p, f, 320 + i*(long - 420)/len(n), 30*(-1)**i if f in (CONE, CART) else 0, 14, 70 if f in CARS else 20*i)
    s.move(p[0], 270); F.face(s, 270); s.wait(90); b.equip(); s.wait(120); s.c("tm"); take(s, "road", lambda: go(s, 6800)); s.c("tm"); F.around(s, "road")


def boxes(s):
    """Everything in the boxes, and the boxes stay."""
    b = ready(s, 270); p = path(s, 4000); ids = [lay(s, p, f, 320 + 190*i, 34*(-1)**i, 4, 90) for i, f in enumerate(("1A037F", "5D8F8", "64A3C", "59A9A", "1A0380"))]
    for k, i in enumerate(ids): [s.c(f"{i}.additem {f} 1") for f in (JUNK[k*3 % 16], JUNK[(k*3 + 1) % 16], JUNK[(k*3 + 2) % 16], "22C1F0")]
    s.move(p[0], 270); F.face(s, 270); s.wait(90); b.equip(); s.wait(120); s.c("tm"); take(s, "boxes", lambda: go(s, 4200)); s.c("tm"); F.around(s, "boxes")


def raiders(s):
    """Fallen raiders stick, the standing ones only lose their things."""
    b = ready(s, 270); p = path(s, 5200)
    for i in range(5): d = lay(s, p, ("EDCCF", "20F489")[i % 2], 380 + 200*i, 26*(-1)**i); s.wait(6); s.c(f"{d}.kill")
    s.move(p[0], 270); F.face(s, 270); s.wait(200); b.equip(); s.wait(120); s.c("tm"); take(s, "raiders", lambda: go(s, 5400)); s.c("tm"); F.around(s, "raiders")


def skins(s):
    """One short roll with each skin."""
    b = ready(s, 270); home = s.pos(); s.c("tm")
    b.equip()
    for n, name in enumerate(("beach", "melon", "brass", "atomic", "night"), 1):
        s.move(home, 270); F.face(s, 270); b.ask(do="state", skin=n); s.wait(90); take(s, f"skin-{name}", lambda: go(s, 2200))
    s.c("tm")


def launch(s):
    """Hold reload, choose the sky, and watch Father."""
    b = ready(s, 270); p = path(s, 3200); rng = random.Random(2)
    for i in range(26): lay(s, p, JUNK[i % len(JUNK)], 250 + i*24, 60*math.sin(i*1.9))
    s.move(p[0], 270); F.face(s, 270); s.wait(60); b.equip(); s.wait(120); go(s, 3200); s.wait(30)
    def act():
        s.call("input.button", key="R", holdMs=900); time.sleep(1.7); s.call("input.button", key="Enter", holdMs=90); time.sleep(14.5)
    take(s, "launch", act)


def settlement(s):
    """Starlight Drive-In of the player's own: the ball clears the yard. Seen from the same place before and after."""
    b = F.outdoors(s); bench = "1D0E2"; s.c(f"player.additem {b.weapon} 1"); s.c(f'{bench}.cf "WorkshopScript.SetOwnedByPlayer" 1'); s.c("tdetect"); hwnd()
    loose = "96658 96657 96650 96651 96659 1B87DE 1B87E2 1D10F 9664F 9664D 1B87E0 96653 1D0FE".split(); F.over(s, loose[0]); s.c("set gamehour to 13"); at = {f: [float(s.c(f"{f}.getpos {q}").split(">>")[1]) for q in "xyz"] for f in loose}; print(at, flush=True)
    s.wait(200); b.equip(); s.wait(90); s.c("tm"); x, y, z = at[loose[0]]
    take(s, "yard", lambda: [F.over(s, f) for f in loose]); s.c("tm"); F.around(s, "yard")


if __name__ == "__main__":
    F.PARTS.update(junk=junk, first=first, arrival=arrival, road=road, boxes=boxes, raiders=raiders, skins=skins, launch=launch, settlement=settlement); F.main()
