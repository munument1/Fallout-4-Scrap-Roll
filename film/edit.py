"""Cuts the trailer: drawn scenes, played shots, the song and the sounds of the launch.
python -B film/edit.py <out.mp4> [from-bar to-bar] [scale=.5]     needs FFMPEG, build/film/toon and build/film/takes"""
import math
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]; FILM = ROOT/"build/film"; FF = os.environ["FFMPEG"]
FPS, BAR, LENGTH = 60, 240/138, 92.5
W, H = 1920, 1080
RED, YELLOW, GREEN, BLUE, PINK, WHITE = "#ff4b3e", "#ffd52e", "#7be028", "#3fb6ff", "#ff6fae", "#fffaf0"

# first bar, shot, seconds into it, speed, how it comes in: cut or ball. yard-clear and yard-full are chosen runs of "blink", keep-yard-* the views of "settlement", copied so that filming again leaves them alone
CUTS = [
    (0, "toon/opening", 0, 1, "cut"),
    (3, "takes/arrival", 12.9, 1, "ball"), (4, "takes/arrival", 18.1, 1, "cut"), (5, "takes/arrival", 20.3, 1, "cut"), (6, "takes/arrival", 22.85, 1, "cut"),
    (7, "takes/first", 3.9, 1, "cut"), (8, "takes/junk", 3.9, 1, "cut"), (9, "takes/junk", 6.1, 1, "cut"), (10, "takes/junk-side", 1.7, 1, "cut"), (11, "takes/junk-side", 5.9, 1, "cut"),
    (12, "toon/parade", 0, 1, "ball"),
    (14.5, "takes/boxes", 1.6, 1, "ball"), (15.5, "takes/boxes", 3.5, 1, "cut"), (16.5, "takes/boxes-side", 3.6, 1, "cut"),
    (17.5, "toon/street", 0, 1, "ball"),
    (20, "takes/road", 1.95, 1, "ball"), (20.75, "takes/road-side", 2.0, 1, "cut"), (21.5, "takes/road-side", 3.4, 1, "cut"), (22.5, "takes/road", 5.4, 1, "cut"),
    (23.5, "takes/raiders-side", 4.3, 1, "ball"), (24.25, "takes/raiders", 5.3, 1, "cut"), (25, "takes/raiders", 1.6, 1, "cut"), (25.75, "takes/raiders", 3.0, 1, "cut"),
    (27, "takes/keep-yard-before-0", .9, 1, "ball"), (27.75, "takes/yard-clear", 1.2, 1, "cut"), (29, "takes/keep-yard-after-0", .9, 1, "cut"),
    (30, "toon/wardrobe", 0, 1, "ball"),
    (33, "takes/launch", 1.95, 1, "cut"),
    (34, "takes/launch", 4.25, 1, "cut"), (39.5, "takes/launch", 14.3, 1, "cut"),
    (40.5, "takes/skin-beach", 1.5, 1, "ball"), (41.5, "takes/skin-melon", 1.2, 1, "cut"), (42.5, "takes/skin-atomic", 1.5, 1, "cut"), (43.5, "takes/skin-brass", 1.5, 1, "cut"), (44.5, "takes/skin-night", 1.2, 1, "cut"),
    (45.25, "takes/junk", 7.1, 1, "cut"), (45.75, "takes/road", 7.1, 1, "cut"), (46.25, "takes/raiders-side", 5.6, 1, "cut"), (46.75, "takes/road-side", 7.2, 1, "cut"),
    (47.25, "takes/junk-side", 4.6, 1, "cut"), (47.75, "takes/yard-full", 1.5, 1, "cut"), (48.25, "takes/boxes-side", 2.4, 1, "cut"), (48.625, "takes/junk-side", 7.2, 1, "cut"),
    (49, "toon/ending", 0, 1, "ball"),
]
# first bar, last bar, text, colour, height on the picture
WORDS = [
    (4.1, 5, "A BALL IS BORN", YELLOW, .86), (7.05, 8.9, "TOO MUCH JUNK?", WHITE, .86), (9, 11.9, "ROLL IT!", YELLOW, .86),
    (14.6, 17.4, "IT EMPTIES BOXES, TOO", WHITE, .86), (20.1, 23.4, "YES, REAL CARS", YELLOW, .86),
    (23.6, 24.9, "RAIDERS STICK", WHITE, .86), (25, 26.9, "THE LIVING LOSE THEIR GUNS", PINK, .86),
    (27.1, 28.9, "CLEAN UP YOUR SETTLEMENT", WHITE, .86), (29.05, 29.95, "TA-DA!", YELLOW, .86),
    (34.05, 35.3, "LAUNCH IT!", YELLOW, .86), (36.9, 38.4, "FATHER IS PLEASED", WHITE, .88), (39.55, 40.45, "GET PAID IN CAPS", YELLOW, .86),
    (40.6, 45.1, "CRAFT SKINS FOR CAPS", WHITE, .86), (45.25, 48.9, "10 SONGS TO ROLL TO", PINK, .86),
]
# seconds on the film, sound, loudness
SOUNDS = [(4*BAR + .7, "Star", .55), (5*BAR + .05, "Thumb", .6), (34*BAR, "Launch", .8), (34*BAR + 5.1, "Thumb", .7), (34*BAR + 7.2, "Gather", .7), (34*BAR + 8.1, "Star", .8)]


class Shot:
    """Frames of one file, read forward."""
    def __init__(self, name, start, speed, k):
        self.w, self.h = round(W*k), round(H*k)
        show = "" if name.startswith("toon") else "crop=trunc(ih*16/9):ih,"
        self.p = subprocess.Popen([FF, "-v", "error", "-ss", f"{start:.3f}", "-i", str(FILM/f"{name}.{'mp4' if name.startswith('toon') else 'mkv'}"), "-vf",
                                   f"{show}setpts=(PTS-STARTPTS)/{speed},fps={FPS},scale={self.w}:{self.h}:flags=lanczos", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
        self.last = None

    def next(self):
        b = self.p.stdout.read(self.w*self.h*3)
        if len(b) == self.w*self.h*3: self.last = np.frombuffer(b, np.uint8).reshape(self.h, self.w, 3)
        return self.last

    def close(self): self.p.stdout.close(); self.p.kill(); self.p.wait()


@lru_cache(None)
def letters(text, colour, k):
    """The words big and fat on a dark rim, slightly dancing."""
    f = ImageFont.truetype("C:/Windows/Fonts/ariblk.ttf", round(104*k)); pad = round(34*k)
    boxes = [f.getlength(c) for c in text]; out = Image.new("RGBA", (round(sum(boxes)) + 2*pad, round(190*k)))
    for ring, c in ((round(15*k), "#1d1233"), (0, colour)):
        x = pad; d = ImageDraw.Draw(out)
        for i, (ch, w) in enumerate(zip(text, boxes)): d.text((x, round(94*k) + (-1)**i*round(4*k)), ch, font=f, fill=c, anchor="lm", stroke_width=ring, stroke_fill=c); x += w
    return out


@lru_cache(None)
def ball(k):
    """The ball that rolls over the picture from one part to the next."""
    r = round(640*k); y, x = np.mgrid[-r:r, -r:r]/r; q = x*x + y*y; z = np.sqrt(np.maximum(0, 1 - q)); light = np.clip(-.45*x - .6*y + .66*z, 0, 1)
    c = np.array([255, 122, 14])*(.55 + .55*light[..., None]) + 255*.7*np.power(light, 60)[..., None]
    return np.dstack([np.clip(c, 0, 255), 255*np.clip((1 - np.sqrt(q))*r, 0, 1)]).astype(np.uint8)


def paste(frame, rgba, cx, cy):
    h, w = frame.shape[:2]; n, m = rgba.shape[:2]; x, y = round(cx - m/2), round(cy - n/2); a, b, c, d = max(0, x), max(0, y), min(w, x + m), min(h, y + n)
    if a >= c or b >= d: return
    s = rgba[b - y:d - y, a - x:c - x]; t = s[..., 3:].astype(np.float32)/255; frame[b:d, a:c] = frame[b:d, a:c]*(1 - t) + s[..., :3]*t


PARTS = (0, 21.5, 41.5, LENGTH/BAR)     # each begins with a plain cut, so the parts can be drawn side by side


def whole(out):
    """The whole film: the parts are drawn at the same time, then joined without drawing them again, with the sound of the whole."""
    out = Path(out); names = [out.with_name(f"{out.stem}-part{i}.mp4") for i in range(len(PARTS) - 1)]
    draw = lambda part: subprocess.run([sys.executable, "-B", __file__, str(part[0]), str(part[1]), str(part[2]), "sound=0"]).returncode
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "3"))) as pool:      # a part needs about a gigabyte
        if any(pool.map(draw, zip(names, PARTS, PARTS[1:]))): raise SystemExit("a part failed")
    lines = out.with_suffix(".txt"); lines.write_text("".join(f"file '{n.as_posix()}'\n" for n in names), encoding="utf8")
    done = subprocess.run([FF, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lines)] + music() + ["-filter_complex", mix(0, LENGTH), "-map", "0:v", "-c:v", "copy", "-map", "[a]", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(out)]).returncode
    for n in (*names, lines): n.unlink()
    raise SystemExit(done)


def music(): return ["-i", str(ROOT/"audio/BigRoll.xwm")] + [a for _, n, _ in SOUNDS for a in ("-i", str(ROOT/f"audio/{n}.xwm"))]


def mix(begin, end):
    graph = ["[1:a]volume=1[m]"] + [f"[{i + 2}:a]adelay={round(t*1000)}:all=1,volume={v}[s{i}]" for i, (t, _, v) in enumerate(SOUNDS)]
    return ";".join(graph + ["[m]" + "".join(f"[s{i}]" for i in range(len(SOUNDS))) + f"amix={len(SOUNDS) + 1}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.2,aresample=48000,atrim={begin}:{end},asetpts=PTS-STARTPTS[a]"])


def main():
    if len(sys.argv) == 2: whole(sys.argv[1])
    args = [a for a in sys.argv[2:] if "=" not in a]; k = float(dict(a.split("=") for a in sys.argv[2:] if "=" in a).get("scale", 1)); w, h = round(W*k), round(H*k)
    begin, end = (float(args[0])*BAR, min(LENGTH, float(args[1])*BAR)) if args else (0, LENGTH); frames = range(round(begin*FPS), round(end*FPS))
    sound = music() + ["-filter_complex", mix(begin, end), "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "256k"] if "sound=0" not in sys.argv else []
    enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-"] + sound
                           + ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart", sys.argv[1]], stdin=subprocess.PIPE)
    at = -1; now = old = None; WIPE = .42
    for f in frames:
        t = f/FPS; bar = t/BAR; i = max(j for j, c in enumerate(CUTS) if c[0]*BAR <= t + 1e-6)
        if i != at:
            first, name, start, speed, way = CUTS[i]
            if old: old.close()
            old = now if way == "ball" else (now and now.close()); now = Shot(name, start + (t - first*BAR)*speed, speed, k); at = i; since = first*BAR
        frame = now.next().copy()
        if old:
            u = (t - since)/WIPE
            if u < 1: x = round((-.4 + 1.8*u)*w); before = old.next(); frame[:, max(0, min(w, x)):] = before[:, max(0, min(w, x)):]; paste(frame, ball(k), x, h/2)
            else: old.close(); old = None
        for a, b, text, colour, y in WORDS:
            if a <= bar < b:
                s = (bar - a)*BAR; left = (b - bar)*BAR; grow = 1 + .9*math.exp(-9*s)*math.cos(17*s) - 1*math.exp(-22*s)*1.9 if s < .5 else 1; grow = max(.02, min(1.25, grow))*min(1, left/.1)
                grow *= 1 + .018*math.cos(2*math.pi*bar*4); im = letters(text, colour, k); n = (max(1, round(im.width*grow)), max(1, round(im.height*grow)))
                paste(frame, np.asarray(im.resize(n, Image.BILINEAR).rotate(1.2*math.sin(math.pi*bar*2), Image.BILINEAR, expand=True)), w/2, h*y)
        try: enc.stdin.write(frame.tobytes())
        except OSError: break
        if f % 600 == 0: print(f"{t:.0f} s", flush=True)
    enc.stdin.close(); raise SystemExit(enc.wait())


if __name__ == "__main__": main()
