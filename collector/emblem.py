"""The little moving picture of the first quest: somebody in the hat of this mod pushes a ball full of junk.

Drawn here from circles and lines and written as a plain SWF, white shapes shown one after the other, the way the game's own
quest pictures are built. Nothing of the game's drawings is in it.
python -B collector/emblem.py <folder>     writes the SWF and a sheet of its drawings"""
import math
import struct
import sys
import zlib
from pathlib import Path

import cv2
import numpy as np

NAME = "Components\\Quest Vault Boys\\ScrapRoll\\Rolling.swf"
FILE = "Interface/" + NAME.replace("\\", "/")
SIZE, DRAWINGS, HOLD = 1760, 24, 3          # pixels of a drawing, drawings in a turn of the ball, frames each one stays
TWIPS = 7000/SIZE
WHITE, BLACK, EDGE = 255, 0, 15


def draw(k):
    """One drawing. Black is what stays open in the shape."""
    im = np.zeros((SIZE, SIZE), np.uint8); turn = 2*math.pi*k/DRAWINGS
    P = lambda p: (round(p[0]*2*8), round(p[1]*2*8))             # drawn on a sheet of 880, with three bits below the pixel

    def poly(points, c=WHITE, edge=EDGE):
        q = np.array([P(p) for p in points], np.int32)
        if edge: cv2.polylines(im, [q], True, BLACK, round(edge*4), cv2.LINE_8, 3)
        cv2.fillPoly(im, [q], c, cv2.LINE_8, 3)

    def disc(at, r, c=WHITE, edge=EDGE):
        if edge: cv2.circle(im, P(at), round((r + edge)*16), BLACK, -1, cv2.LINE_8, 3)
        cv2.circle(im, P(at), round(r*16), c, -1, cv2.LINE_8, 3)

    def limb(points, wide):
        for more, c in ((2*EDGE, BLACK), (0, WHITE)):
            for a, b in zip(points, points[1:]): cv2.line(im, P(a), P(b), c, round((wide + more)*2), cv2.LINE_8, 3)

    def ring(at, r, wide, c=BLACK): cv2.circle(im, P(at), round(r*16), c, round(wide*2), cv2.LINE_8, 3)

    ball, r = (566, 532), 190

    def stuck(angle, shape, size=1., lift=0.):
        """A thing on the ball, drawn upright in its own space and turned with the ball."""
        a = angle + turn; out, side = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        at = lambda x, y: (ball[0] + out[0]*(r + lift + y*size) + side[0]*x*size, ball[1] + out[1]*(r + lift + y*size) + side[1]*x*size)
        for kind, *v in shape:
            if kind == "p": poly([at(*q) for q in v[0]], v[1] if len(v) > 1 else WHITE, 0 if len(v) > 1 else EDGE)
            else: disc(at(*v[0]), v[1]*size, v[2] if len(v) > 2 else WHITE, 0 if len(v) > 2 else EDGE)
    cone = [("p", [(-46, -30), (46, -30), (46, -6), (-46, -6)]), ("p", [(-32, -6), (32, -6), (8, 74), (-8, 74)]), ("p", [(-25, 14), (25, 14), (20, 32), (-20, 32)], BLACK)]
    can = [("p", [(-27, -30), (27, -30), (27, 52), (-27, 52)]), ("p", [(-27, 4), (27, 4), (27, 24), (-27, 24)], BLACK)]
    bear = [("c", (-32, 62), 18), ("c", (32, 62), 18), ("c", (0, 26), 46), ("c", (-16, 36), 6, BLACK), ("c", (16, 36), 6, BLACK), ("c", (0, 16), 9, BLACK)]
    fan = [("p", [(-9, -30), (9, -30), (9, 20), (-9, 20)]), ("c", (0, 44), 38), ("c", (0, 44), 27, BLACK), ("c", (0, 44), 10), ("p", [(-26, 40), (26, 40), (26, 48), (-26, 48)])]
    bottle = [("p", [(-20, -30), (20, -30), (20, 30), (9, 52), (9, 76), (-9, 76), (-9, 52), (-20, 30)])]
    cart = [("p", [(-50, 0), (38, 0), (52, 50), (-50, 50)]), ("p", [(-38, 12), (-12, 12), (-12, 38), (-38, 38)], BLACK), ("p", [(0, 12), (30, 12), (37, 38), (0, 38)], BLACK), ("c", (-30, -16), 11), ("c", (24, -16), 11)]
    for i, (shape, size) in enumerate(((cone, 1.5), (can, 1.35), (bear, 1.35), (bottle, 1.45), (fan, 1.5), (cart, 1.35))): stuck(2*math.pi*i/6, shape, size)
    disc(ball, r)
    for ring_, n, size in ((118, 5, 26), (0, 1, 40)):
        for i in range(n):
            a = turn + 2*math.pi*i/max(n, 1) + .4
            at = (ball[0] + ring_*math.cos(a), ball[1] + ring_*math.sin(a)); ring(at, size, 11)

    # Whoever pushes: three steps to a turn of the ball.
    step = 3*turn; bob = 7*math.cos(2*step); hip, neck = (176, 520 + bob), (228, 372 + bob)
    ground = ball[1] + r

    def leg(phase):
        """A foot on the ground goes back evenly and comes forward in the air."""
        u = phase/(2*math.pi) % 1
        x, y = (92 - 230*(u/.55), 0) if u < .55 else (-138 + 230*((u - .55)/.45), 62*math.sin(math.pi*(u - .55)/.45))
        foot = (hip[0] - 6 + x, ground - 20 - y); d = math.dist(hip, foot); half = max(108., d/2 + 1)
        up = math.sqrt(half*half - d*d/4); m = ((hip[0] + foot[0])/2, (hip[1] + foot[1])/2); n = ((foot[1] - hip[1])/d, -(foot[0] - hip[0])/d)
        limb([hip, (m[0] + n[0]*up, m[1] + n[1]*up), foot], 46); tilt = -.5*math.sin(math.pi*(u - .55)/.45) if u >= .55 else 0
        limb([foot, (foot[0] + 44*math.cos(tilt), foot[1] - 44*math.sin(tilt) + 2)], 38)

    def arm(lift, phase):
        a = math.pi + .46 - lift + .07*math.sin(phase); hand = (ball[0] + (r + 12)*math.cos(a), ball[1] + (r + 12)*math.sin(a))
        m = ((neck[0] + hand[0])/2 - 6, (neck[1] + hand[1])/2 + 34); limb([(neck[0] - 2, neck[1] + 26), m, hand], 36); disc(hand, 25)
    leg(step + math.pi); arm(-.1, step)
    limb([hip, (neck[0] - 8, neck[1] + 16)], 92); leg(step)
    arm(.42, step + math.pi)
    # From the side the hat is a wheel with a striped cone on it.
    hat = (226, 262 + bob)
    lean = .22; up, side = (math.sin(lean), -math.cos(lean)), (math.cos(lean), math.sin(lean))
    at = lambda x, y: (hat[0] + up[0]*y + side[0]*x, hat[1] + up[1]*y + side[1]*x)
    poly([at(-44, 92), at(44, 92), at(5, 206), at(-5, 206)])
    for y in (112, 148): w = 44 - 39*(y - 92)/114; v = 44 - 39*(y + 16 - 92)/114; poly([at(-w, y), at(w, y), at(v, y + 16), at(-v, y + 16)], BLACK, 0)
    disc(at(0, 214), 17); disc(hat, 104); ring(hat, 76, 12); ring(hat, 34, 12)
    return im


# ---- SWF
class Bits:
    def __init__(self): self.v, self.n = 0, 0

    def put(self, value, n): self.v = self.v << n | value & (1 << n) - 1; self.n += n; return self

    def done(self): pad = -self.n % 8; return (self.v << pad).to_bytes((self.n + pad)//8, "big") if self.n else b""


def need(*v): return max((x if x >= 0 else ~x).bit_length() for x in v) + 1


def rect(x0, x1, y0, y1): n = need(x0, x1, y0, y1); b = Bits().put(n, 5); [b.put(v, n) for v in (x0, x1, y0, y1)]; return b.done()


def tag(code, data):
    return struct.pack("<H", code << 6 | len(data)) + data if len(data) < 63 else struct.pack("<HI", code << 6 | 63, len(data)) + data


def outlines(im):
    found, _ = cv2.findContours(im, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); out = []
    for c in found:
        c = cv2.approxPolyDP(c, 1.5, True)[:, 0]
        if len(c) >= 3 and abs(cv2.contourArea(c)) > 60: out.append([(round((x - SIZE/2)*TWIPS), round((y - SIZE/2)*TWIPS)) for x, y in c.tolist()])
    return out


def shape(i, im):
    """One white fill. Holes are outlines inside outlines."""
    lines = outlines(im); xs, ys = [p[0] for c in lines for p in c], [p[1] for c in lines for p in c]
    b = Bits().put(1, 4).put(0, 4)
    for k, c in enumerate(lines):
        n = need(*c[0]); b.put(0b00101 if not k else 0b00001, 6).put(n, 5).put(c[0][0], n).put(c[0][1], n)
        if not k: b.put(1, 1)
        for (x, y), (u, v) in zip(c, c[1:] + c[:1]):
            dx, dy = u - x, v - y
            if not (dx or dy): continue
            n = max(2, need(dx, dy)); b.put(0b11, 2).put(n - 2, 4)
            if dx and dy: b.put(1, 1).put(dx, n).put(dy, n)
            else: b.put(0, 1).put(int(not dx), 1).put(dx or dy, n)
    b.put(0, 6)
    return tag(2, struct.pack("<H", i) + rect(min(xs), max(xs), min(ys), max(ys)) + b"\x01\x00\xff\xff\xff" + b"\x00" + b.done())


def swf():
    # The 8 in tag 69 says ActionScript 3. Without it the game's menus load the file and show nothing.
    out = rect(0, 11000, 0, 8000) + struct.pack("<HH", 30 << 8, 1) + tag(69, b"\x08\0\0\0") + tag(9, b"\x33\x33\x33") + tag(86, b"\x01\0Scene 1\0\0")
    for k in range(DRAWINGS): out += shape(k + 1, draw(k))
    play = b""
    for k in range(DRAWINGS): play += tag(26, struct.pack("<BHH", 2, 1, k + 1) + b"\x00" if not k else struct.pack("<BHH", 3, 1, k + 1) + b"\x00") + tag(1, b"")*HOLD
    sprite = DRAWINGS + 1
    out += tag(39, struct.pack("<HH", sprite, DRAWINGS*HOLD) + play + tag(0, b""))
    x, y = 5500, 4000; n = need(x, y); out += tag(26, struct.pack("<BHH", 6, 1, sprite) + Bits().put(0, 2).put(n, 5).put(x, n).put(y, n).done()) + tag(1, b"") + tag(0, b"")
    return b"CWS\x11" + struct.pack("<I", 8 + len(out)) + zlib.compress(out, 9)


def files(): return {FILE: swf()}


if __name__ == "__main__":
    to = Path(sys.argv[1]); to.mkdir(parents=True, exist_ok=True); (to/"Rolling.swf").write_bytes(swf())
    sheet = np.vstack([np.hstack([cv2.resize(draw(3*(4*j + i)), (440, 440), interpolation=cv2.INTER_AREA) for i in range(4)]) for j in range(2)])
    cv2.imencode(".png", sheet)[1].tofile(str(to/"Rolling.png")); print(len(swf()), "bytes")
