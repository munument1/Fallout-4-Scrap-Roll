"""Scrap Roll's original, compressed Boston tabletop, authored in hundred-unit squares.

make() is deterministic and has no file I/O. Place every returned model at the
same origin with scale 1. No model contains collision. The shallow sculpted
playing surface ends at +/-122.88. Buildings on the horizon are full relief.
Run python -B tools/board_city.py --preview to check the NIFs and draw proofs.
"""
from contextlib import contextmanager
from math import atan2, cos, degrees, dist, hypot, pi, sin, tau
from random import Random

import numpy as np

import kit
from districts import clean, triangulate

SEA, INK, PAVING, GLASS = "Enamel", "Visor", "Asphalt", "Tread"
METAL, MASON, BONE = "Steel", "Concrete", "Ivory"
GOLD, TURF, TILE, SIGNAL, RUST = "Gold", "Green", "Rose", "Flare", "Orange"
SIDES = (-1, 1)
# Physical repeat lengths, scaled for the board camera. UVs are shared across
# continuous pieces of pavement, the sea and the sloping faces of each roof.
REPEAT = {SEA: 14, INK: 11, PAVING: 12, GLASS: 3.8, METAL: 7.8,
          MASON: 9, BONE: 5, GOLD: 6.2, TURF: 12, TILE: 4,
          SIGNAL: 5, RUST: 5}
EDGE = 225

# Hand-drawn shorelines. The river widens at the west basin, curves between
# the two cities and empties into the wharves on the right.
CAMBRIDGE = [(-EDGE, 51), (-172, 45), (-142, 32), (-123, 25), (-104, 24),
             (-93, 26), (-80, 31), (-66, 39), (-50, 55), (-33, 69),
             (-19, 76), (-4, 82), (9, 82), (29, 81), (45, 88), (60, 90),
             (67, 100), (80, 106), (91, 116), (97, 132), (92, 145),
             (77, 154), (68, EDGE), (-EDGE, EDGE)]
BOSTON = [(-EDGE, -EDGE), (-EDGE, 17), (-184, 20), (-146, 9), (-119, 2),
          (-102, 1), (-88, 3), (-66, 13), (-51, 26), (-37, 41), (-23, 49),
          (-8, 54), (10, 59), (27, 57), (43, 62), (54, 59), (68, 62),
          (78, 54), (74, 44), (69, 31), (72, 20), (67, 8), (60, 3),
          (54, -12), (50, -24), (43, -38), (45, -56), (57, -72), (72, -82),
          (88, -99), (99, -121), (86, -133), (95, -156), (129, -184), (111, -EDGE)]
SOUTH_PORT = [(53, -39), (62, -23), (66, -13), (78, -5), (86, -9),
              (84, -16), (98, -21), (102, -33), (115, -36), (114, -45),
              (106, -51), (110, -66), (102, -73), (110, -89), (100, -92),
              (88, -82), (76, -77), (67, -66), (59, -61)]
EAST_PORT = [(112, 99), (100, 81), (105, 64), (117, 61), (125, 53),
             (124, 38), (133, 28), (147, 27), (161, 16), (201, 31),
             (EDGE, 54), (EDGE, EDGE), (138, EDGE), (145, 160), (120, 134)]
LAND = (BOSTON, CAMBRIDGE, SOUTH_PORT, EAST_PORT)


def oval(x, y, rx, ry, n=12):
    return [(x+rx*cos(i*tau/n), y+ry*sin(i*tau/n)) for i in range(n)]


def rectangle(x, y, w, d, cut=0):
    a, b, c, e = x-w/2, x+w/2, y-d/2, y+d/2
    if not cut:
        return [(a, c), (b, c), (b, e), (a, e)]
    s = min(w*.4, d*.4, cut)
    return [(a+s, c), (b-s, c), (b, c+s), (b, e-s),
            (b-s, e), (a+s, e), (a, e-s), (a, c+s)]


def offsets(points, half_width):
    """Joined miters. Keep both edges of a winding road on the same stations."""
    p = np.asarray(points, float)
    v = np.diff(p, axis=0)
    v /= np.linalg.norm(v, axis=1)[:, None]
    n = v[:, [1, 0]] * [-1, 1]
    left, right = np.vstack([n[:1], n]), np.vstack([n, n[-1:]])
    a = (left+right)*half_width/(1+(left*right).sum(1))[:, None]
    return p-a, p+a


def dashed(points, step, fraction=.51):
    edges = list(zip(points, points[1:]))
    length = sum(dist(a, b) for a, b in edges)
    n = max(1, int(round(length/step)))
    off = 0.
    for a, b in edges:
        size = dist(a, b)
        ux, uy = (b[0]-a[0])/size, (b[1]-a[1])/size
        while off+length/(2*n) < size:
            mid = off+length/(2*n)
            yield a[0]+ux*mid, a[1]+uy*mid, length/n*fraction, degrees(atan2(uy, ux))
            off += length/n
        off -= size


class Layer(kit.Model):
    def __init__(self, suffix, seed):
        super().__init__("MapCity"+suffix)
        self.rng = Random(seed)
        self.center = np.zeros(3)
        self.rot = np.eye(3)
        self.begin()

    @contextmanager
    def at(self, x, y, heading=0, z=0.):
        p, m = self.center, self.rot
        self.center = p+m@kit.V(x, y, z)
        self.rot = m@kit.rz(heading)
        try:
            yield
        finally:
            self.center, self.rot = p, m

    def surf(self, k, local):
        # Keep positive winding and project each vertical or angled face in
        # its own frame. The existing Model writer packs UVs into binary16.
        p = self.center+np.asarray(local)@self.rot.T
        a = kit.unit(p[1]-p[0])
        n = kit.unit(kit.cross(a, p[2]-p[0]))
        uv = p[:, :2] if n[2] > .99999 else (p-p[0])@np.stack([a, kit.cross(n, a)], 1)
        if k == METAL and n[2] > .99999 and abs(p[0, 2]-.056) < 1.e-6:
            # Broad swathes of ground should not inherit the fine rolling mill
            # stripes of a roof. Keep the same mapping on neighboring triangles.
            uv = uv@np.array([[.21, .122], [-.122, .21]])
        self.face(k, p*100., uv*kit.SIZE[k]/REPEAT[k], np.tile(n, (len(p), 1)))

    def fill(self, k, points, z, *, bottom=None, side=None, concave=False):
        if concave:
            points = clean(points)
        top = [(x, y, z) for x, y in points]
        if concave:
            for tri in triangulate(points):
                self.surf(k, [top[i] for i in tri])
        else:
            self.surf(k, top)
        if bottom is not None:
            for i, (x, y, t) in enumerate(top):
                u, v, _ = top[i-1]
                self.surf(side or k, [(u, v, bottom), (x, y, bottom), (x, y, t), (u, v, t)])

    def pad(self, k, x, y, w, d, z, cut=0.):
        self.fill(k, rectangle(x, y, w, d, cut), z)

    def box(self, k, x, y, w, d, bottom, top, roof=None, cut=0.):
        self.fill(roof or k, rectangle(x, y, w, d, cut), top, bottom=bottom, side=k)

    def strip(self, k, points, width, z, shift=0.):
        r, l = offsets(points, width*.5)
        move = (l-r)*(shift/width)
        for a, b, c, d in zip(r+move, (r+move)[1:], (l+move)[1:], l+move):
            self.fill(k, (a, b, c, d), z)

    def dashes(self, k, points, width, z, step, fraction=.51, shift=0.):
        for x, y, length, heading in dashed(points, step, fraction):
            with self.at(x, y, heading):
                self.pad(k, 0, shift, length, width, z)

    def rail(self, k, a, b, width, depth=None):
        p, q = np.array(a), np.array(b)
        z = kit.unit(q-p)
        x = kit.unit(kit.cross(kit.Z if abs(z[2]) < .96 else kit.Y, z))
        x, y = x*width*.5, kit.cross(z, x)*(depth or width)*.5
        ends = [[c-x-y, c+x-y, c+x+y, c-x+y] for c in [p, q]]
        self.surf(k, ends[0][::-1])
        self.surf(k, ends[1])
        for j in range(4):
            self.surf(k, [ends[0][j-1], ends[0][j], ends[1][j], ends[1][j-1]])

    def drum(self, k, x, y, radius, bottom, top, tip=None, n=10, roof=None):
        a = oval(x, y, radius, radius, n)
        r = radius if tip is None else tip
        b = oval(x, y, r, r, n)
        self.fill(roof or k, b, top)
        for j in range(n):
            self.surf(k, [(*a[j-1], bottom), (*a[j], bottom), (*b[j], top), (*b[j-1], top)])

    def ring(self, k, x, y, radius, width, z, n=20, start=0., arc=tau, aspect=1.):
        def pair(t):
            return [(x+r*cos(t), y+r*aspect*sin(t)) for r in (radius, radius-width)]
        prev = pair(start)
        for i in range(1, n+1):
            cur = pair(start+arc*i/n)
            self.fill(k, (prev[0], cur[0], cur[1], prev[1]), z)
            prev = cur

    def panel(self, k, x, y, w, bottom, top):
        self.surf(k, [(x-w/2, y, bottom), (x+w/2, y, bottom),
                      (x+w/2, y, top), (x-w/2, y, top)])


def contains(poly, x, y):
    a = False
    for i, (u, v) in enumerate(poly):
        p, q = poly[i-1]
        if (v > y) != (q > y) and x < u+(p-u)*(y-v)/(q-v):
            a = not a
    return a


def banks():
    m = Layer("Banks", 2198)
    m.pad(SEA, 0, 0, EDGE*2, EDGE*2, .01)
    # A winding, darker navigation channel and little broken crests on the sea.
    river = [(-EDGE, 36), (-172, 32), (-143, 21), (-121, 14), (-101, 13),
             (-84, 17), (-64, 27), (-46, 44), (-30, 56), (-15, 64), (6, 71),
             (28, 69), (48, 75), (64, 76), (79, 72), (88, 54), (89, 35),
             (94, 23), (115, 8), (144, -17), (150, -77), (164, -129), (206, -EDGE)]
    m.strip(INK, river, 8.9, .021)
    for x, y, size, heading in dashed(river, 3.6, .44):
        with m.at(x, y, heading):
            m.pad(SEA, 0, m.rng.uniform(-3, 3), size, .18, .033)
    for _ in range(480):
        x, y = m.rng.uniform(-174, 176), m.rng.uniform(-165, 175)
        if any(contains(poly, x, y) for poly in LAND):
            continue
        with m.at(x, y, m.rng.uniform(-16, 12)):
            m.fill(m.rng.choice((METAL, METAL, BONE, INK)),
                   [(-1.8, 0), (.55, -.21), (1.8, 0), (-.1, .11)], .038)
    for poly in LAND:
        m.fill(METAL, poly, .056, bottom=.01, side=INK, concave=True)
        m.strip(MASON, poly+[poly[0]], 1.22, .072)
        m.dashes(PAVING, poly+[poly[0]], .4, .084, 5.2, .72)
    # Skinny grassy esplanades follow each bend on both sides of the Charles.
    for points in [CAMBRIDGE[1:16], BOSTON[2:16]]:
        shift = 2.1 if points[0] in CAMBRIDGE else -2.1
        m.strip(TURF, points, 2.7, .075, shift)
        m.strip(MASON, points, .56, .085, shift)
    return m


def street(m, points, width, z, *, shoulder=True, center=True):
    if shoulder:
        m.strip(MASON, points, width+1.6, z-.011)
    m.strip(PAVING, points, width, z)
    if center:
        m.dashes(GOLD, points, .23, z+.012, 3.2, .49)


def bridge(m, points, w, style):
    # Pairs of short piers and parapets. No arch rises into the camera volume.
    x, y = points[0]
    u, v = points[-1]
    length = hypot(u-x, v-y)
    with m.at((x+u)/2, (y+v)/2, degrees(atan2(v-y, u-x))):
        m.box(MASON, 0, 0, length, w+.94, .015, .164, PAVING)
        m.pad(MASON, 0, 0, length, w+.55, .176)
        m.pad(PAVING, 0, 0, length+.05, w-1, .19)
        for side in SIDES:
            m.pad(GOLD, 0, side*.25, length-.05, .18, .211)
            m.pad(BONE, 0, side*(w*.5-.8), length-.05, .18, .211)
            m.dashes(BONE, [(-length/2, 0), (length/2, 0)], .19, .211, 2.8, .55, w*.24*side)
            for j in range(5):
                dx = (j-2)*length/5
                if style == 2 and j == 2 and side == 1:
                    continue
                m.box(METAL, dx, side*w*.5, length*.186, .47, .176, .28,
                      TILE if style == 2 else BONE)
                if j in (1, 3):
                    a, b = dx, side*(w*.5+.24)
                    m.box(INK, a, b, 1.8, 1.67, .029, .355, MASON, .31)
                    if style == 0:
                        m.drum(TILE, a, b, .88, .355, .505, .38, 7, GOLD)
                    elif style == 1:
                        m.box(TILE, a, b, 1.36, 1.22, .355, .499, GOLD)
                    else:
                        m.pad(GOLD, a, b, 1.42, .81, .381)


def expressway(m):
    # The sea-green rails and ecru concrete deck turn sharply through downtown.
    # Three short collapsed spans reveal sleepers and rusty reinforcement.
    segments = [
        [(-170, -67), (-121, -69), (-86, -68), (-58, -65), (-38, -61)],
        [(-31, -59), (-20, -56), (1, -53), (18, -49), (31, -40),
         (36, -29), (36, -18), (33, -6), (31, 7), (32, 20)],
        [(34, 26), (39, 36), (49, 48), (57, 63), (57, 85), (54, 98),
         (43, 113), (33, 132), (29, 149)],
        [(47, -55), (60, -52), (75, -51), (88, -56), (98, -63)],
        [(104, -67), (112, -70), (127, -76)]]
    for points in segments:
        m.strip(INK, points, 7.4, .308, -.33)
        m.strip(MASON, points, 6.8, .329)
        m.strip(METAL, points, 4.95, .35)
        for sign in SIDES:
            m.strip(BONE, points, .23, .366, 2.35*sign)
            m.dashes(PAVING, points, .31, .369, 3.9, .83, 3.0*sign)
        m.dashes(GOLD, points, .23, .37, 2.7)
    for a, b in ((0, 1), (1, 2), (3, 4)):
        x, y = segments[a][-1]
        u, v = segments[b][0]
        with m.at((x+u)*.5, (y+v)*.5, degrees(atan2(v-y, u-x))):
            for s in SIDES:
                m.box(METAL, 3.3*s, 0, 1.2, 7.32, .065, .374, MASON)
                for j in range(5):
                    with m.at(2.36*s, (j-2)*1.19, m.rng.uniform(-19, 19)):
                        m.pad(RUST if j % 3 == 1 else TILE, 0, 0, m.rng.uniform(2, 4), .35, .383)
                for j in (-1, 1):
                    m.box(PAVING, 3.37*s, 3.21*j, 1.09, 1.24, .15, .468, GOLD)
    # Tangent ramps and a single collapsing cloverleaf by the freight terminal.
    for path in (((17, -49), (30, -49), (39, -43), (44, -36), (43, -29), (37, -23)),
                 ((35, -26), (31, -39), (30, -45), (34, -52), (42, -55), (49, -55))):
        m.strip(MASON, path, 3.9, .284)
        m.strip(METAL, path, 2.65, .294)
        m.dashes(BONE, path, .19, .302, 2.1)


def streets():
    m = Layer("Streets", 2384)
    # Irregular city grids change orientation at the shoreline and the rail cut.
    north = [
        [(-150, 33), (-105, 34), (-84, 40), (-61, 55), (-41, 74), (-23, 83), (0, 89), (53, 96)],
        [(-164, 54), (-99, 54), (-73, 61), (-50, 78), (-31, 91), (-5, 100), (64, 102)],
        [(-153, 77), (-98, 77), (-71, 83), (-39, 103), (0, 115), (82, 116)],
        [(-147, 102), (-94, 102), (-73, 105), (-42, 122), (2, 133), (72, 133)]]
    west = [
        [(-159, -6), (-119, -7), (-94, -6), (-73, 1), (-53, 11), (-38, 24), (-29, 40)],
        [(-142, -19), (-115, -20), (-93, -19), (-73, -14), (-57, -8), (-40, -1)],
        [(-137, -45), (-116, -44), (-110, -29), (-82, -24), (-55, -18), (-35, -13), (25, -13)],
        [(-153, -65), (-106, -63), (-79, -63), (-62, -52), (-44, -43), (-32, -38), (50, -38)]]
    east = [
        [(10, 42), (24, 40), (35, 42), (53, 51), (72, 53)],
        [(10, 19), (26, 18), (42, 24), (68, 38)],
        [(5, -5), (19, -4), (45, 3), (61, 14), (67, 24)],
        [(9, -23), (26, -20), (45, -17), (62, -19), (91, -23)],
        [(44, -39), (62, -39), (76, -38), (105, -43)]]
    south = [
        [(-168, -89), (-112, -91), (-64, -94), (-36, -96), (13, -96), (39, -95), (75, -90)],
        [(-156, -117), (-104, -115), (-70, -117), (-31, -120), (0, -120), (55, -119), (89, -116)],
        [(-70, -76), (-39, -74), (-21, -72), (4, -72), (27, -71), (54, -72)]]
    for path in north+west+east+south:
        street(m, path, 3.8, .098)
    cross = [
        [(-113, 124), (-114, 35), (-111, -8), (-114, -63), (-137, -124)],
        [(-87, 134), (-88, 53), (-94, 35)], [(-63, 128), (-67, 75), (-74, 50)],
        [(-36, 130), (-41, 99), (-40, 76)], [(-15, 132), (-19, 83)],
        [(27, 134), (25, 90)], [(73, 137), (71, 104)],
        [(-95, -145), (-97, -92), (-102, -64)],
        [(-66, -144), (-70, -94), (-71, -68), (-70, -29), (-81, -4)],
        [(-43, -127), (-43, -73), (-39, -44), (-41, 1), (-30, 29)],
        [(-66, 50), (-53, 33), (-46, 12), (-18, -13), (-13, -23), (-12, -38)],
        [(34, -132), (32, -96), (29, -70), (24, -50), (20, -24), (24, -9), (24, 39)],
        [(58, -146), (63, -118), (56, -98), (39, -68), (37, -54)],
        [(53, -17), (55, 6), (54, 24), (61, 55)],
        [(84, -81), (78, -60), (77, -30), (80, -15)],
        [(98, -81), (93, -55), (96, -28)]]
    for path in cross:
        street(m, path, 3.65, .115)
    for path in [[(-41, 19), (8, 19)], [(-29, 39), (-12, 43), (12, 42)],
                 [(-50, -37), (-51, -22), (-60, -9), (-71, 1)]]:
        street(m, path, 3.08, .117, center=False)
    # Start line. Keep a clear corridor 24 squares wide from the south.
    main = [(0, -157), (0, -96), (0, -72), (0, -38), (0, -13), (0, 18),
            (0, 39), (3, 49), (6, 56), (8, 87), (6, 106), (0, 140)]
    m.strip(MASON, main, 21.6, .129)
    m.strip(PAVING, main, 18.4, .14)
    for side in SIDES:
        m.strip(GOLD, main, .21, .153, .29*side)
        m.strip(BONE, main, .21, .153, 8.49*side)
        m.dashes(BONE, main, .23, .154, 4.38, .5, 4.48*side)
        m.dashes(METAL, main, .35, .153, 2.7, .19, 10.34*side)
    for y in (-96, -72, -38, -13, 19, 41):
        m.pad(PAVING, 0, y, 21.74, 3.85, .166)
        for i in range(13):
            m.pad(BONE, (i-6)*1.33, y+2.97, .69, 1.76, .172)
        for s in SIDES:
            m.pad(BONE, s*4.8, y-3.03, 7.62, .32, .173)
    for y in (-111, -79, -63, -46, -23, 3, 29):
        for side in SIDES:
            with m.at(side*6.48, y):
                m.fill(GOLD, [(-1.27, -.8), (0, .34), (1.27, -.8), (1.27, .05),
                              (0, 1.27), (-1.27, .05)], .168, concave=True)
    for a, b, w, kind in [((-112, -5), (-114, 31), 6.1, 2),
                           ((-48, 23), (-65, 52), 6.5, 0),
                           ((5.9, 54), (8, 86), 17.9, 0),
                           ((51, 54), (54, 95), 7.1, 1),
                           ((70, 49), (118, 69), 5.5, 2),
                           ((43, -39), (64, -39), 5.4, 1),
                           ((37, -18), (73, -19), 5.4, 2)]:
        bridge(m, (a, b), w, kind)
    expressway(m)
    # Concrete edge markers are visual only. The physical wall is at 122.88.
    for angle in (0, 90, 180, 270):
        with m.at(0, 0, angle):
            m.box(PAVING, 0, 123.62, 247.24, 1.38, .01, .505, MASON)
            for i in range(-30, 31):
                m.pad(INK, i*4, 123.62, 3.84, .85, .522)
                for s in SIDES:
                    with m.at(i*4+s*.9, 123.62, -31):
                        m.pad(GOLD, 0, 0, .64, .86, .541)
    return m


def canopy(m, x, y, size, tone=TURF):
    m.fill(PAVING, oval(x+.18, y-.17, size, size*.93, 6), .217)
    m.drum(tone, x, y, size, .221, .347, .43*size, 6)


def common(m):
    # The Common, water garden, paths, parade ground, and a ring of plane trees.
    lawn = [(-37, 2), (-29, -10), (-12, -10), (-12, 16), (-27, 16), (-34, 11)]
    m.fill(MASON, lawn, .145, concave=True)
    m.fill(TURF, [(-36, 2), (-28.6, -9), (-13, -9), (-13, 15), (-26, 15),
                  (-33, 10)], .157, concave=True)
    for i, points in enumerate([[(-35, 2), (-28, 4), (-21, 6), (-13, 12)],
                                [(-26, 15), (-21, 6), (-17, -1), (-14, -9)],
                                [(-29, -9), (-17, -1), (-13, 4)],
                                [(-13, -1), (-17, -1), (-22, -9)]]):
        m.strip(MASON if i % 2 else BONE, points, .71, .167+i*.006)
    m.fill(MASON, oval(-21, 6, 2.63, 2.63), .192)
    m.drum(BONE, -21, 6, 1.65, .192, .226, 1.37, 12, SEA)
    m.drum(MASON, -21, 6, .45, .226, .49, .14, 7, GOLD)
    pool = [(-32, 1), (-30, .6), (-27, 2.3), (-24, 2), (-22, .2), (-23, -1.6),
            (-26, -1.5), (-27, -3.7), (-29, -4.4), (-31, -3.6)]
    m.fill(SEA, pool, .192, concave=True)
    m.strip(MASON, [(-29, -3), (-28, -.9), (-28, 1.6)], .75, .207)
    for x, y in [(-31, 7), (-29, 10), (-26, 12), (-24, 9), (-19, 13),
                 (-15, 11), (-14, 7), (-16, 4), (-19, 2), (-25, 4), (-33, 4),
                 (-19, -5), (-17, -7), (-22, -3), (-26, -6), (-28, -6)]:
        canopy(m, x, y, m.rng.uniform(.71, 1.17), m.rng.choice((TURF, SEA, GOLD)))
    # A brick facade, Palladian portico and a shallow gilded State House dome.
    with m.at(-19.2, 26.4):
        m.pad(MASON, 0, 0, 14.4, 10.3, .151, 1.4)
        m.box(TILE, 0, .21, 12.1, 5.65, .151, .271, TILE)
        for x in (-4.72, 4.72):
            m.box(MASON, x, 0, 2.98, 7.9, .154, .288, BONE)
            m.pad(INK, x, .08, 2.5, 6, .302)
        m.box(BONE, 0, -2.7, 5.86, 2.18, .19, .3, MASON)
        for x in range(-2, 3):
            m.pad(BONE, x, -3.54, .46, 1.63, .326)
        m.drum(BONE, 0, .6, 2.64, .271, .321, 2.44, 14)
        m.drum(GOLD, 0, .6, 2.35, .321, .478, 1.26, 14)
        m.drum(BONE, 0, .6, .54, .478, .538, .35, 7, GOLD)


def fenway(m):
    with m.at(-88.7, -43.1, 14):
        # Asymmetric left wall, mismatched bleachers, drainage stripe, infield clay.
        outline = [(-18, 10), (-3, 17), (13, 13), (17, 5), (16, -5), (4, -17),
                   (-5, -18), (-15, -8)]
        m.fill(MASON, outline, .161, concave=True)
        m.fill(SEA, [(x*.93, y*.93) for x, y in outline], .172, concave=True)
        m.fill(TURF, [(-15, 9), (-3, 14), (11, 10), (13, 4), (2, -11),
                      (-2, -11), (-14, 1)], .187, concave=True)
        m.fill(GOLD, [(0, -8), (8.35, .52), (4.2, 3.4), (0, 4.5), (-4.2, 3.4),
                      (-8.35, .52)], .202)
        m.fill(TURF, [(0, -6.6), (4.45, -2.15), (0, 2.3), (-4.45, -2.15)], .22)
        m.fill(GOLD, oval(0, -2.15, 1.17, 1.17, 10), .238)
        m.pad(BONE, 0, -2.15, .87, .3, .252)
        for s in SIDES:
            m.strip(BONE, [(0, -8), (13*s, 5)], .2, .234 if s == 1 else .241)
            with m.at(5.12*s, -2.88, 45):
                m.pad(BONE, 0, 0, .91, .91, .257)
            m.pad(GOLD, 12.93*s, 4.99, .48, 1.15, .259)
        with m.at(0, 2.31, 45):
            m.pad(BONE, 0, 0, .91, .91, .253)
        m.fill(BONE, [(-.59, -8.4), (0, -8.95), (.59, -8.4), (.59, -7.72), (-.59, -7.72)], .254)
        for i, (radius, tone) in enumerate(((16.1, MASON), (15.3, TILE), (14.5, MASON),
                                            (13.7, TILE), (12.9, BONE), (12.1, PAVING),
                                            (11.6, TILE))):
            m.ring(tone, 0, 0, radius, .7 if i < 5 else .46, .341-i*.016,
                   n=19, start=pi*.985, arc=pi*1.14)
        for i in range(10):
            with m.at(0, 0, 180+i*21):
                m.pad(MASON, 13.9, 0, 4.38, .31, .358)
        with m.at(-9.5, 11.86, 25):
            m.box(SEA, 0, 0, 16.5, 2.78, .171, .472)
            m.pad(BONE, 0, 0, 13.6, 1.18, .486)
            for i in range(-5, 6):
                m.pad(INK, i*1.18, 0, .91, .83, .503)
        for x, y, a in [(-16, -4, 86), (-10, -13, 46), (1, -16, 0), (11, -11, -45), (15, 7, 70)]:
            with m.at(x, y, a):
                m.box(METAL, 0, 0, 3.24, 1.4, .173, .42, INK)
                for j in range(-1, 2):
                    m.pad(BONE, j*.93, 0, .72, .96, .438)


def rooftops(m, x, y, width, depth, heading, nx, ny, kind=0):
    # Row houses, flat commercial roofs and foundries. The roofline, curb,
    # gutter and ventilators stay readable as the ball rolls across a district.
    with m.at(x, y, heading):
        m.pad(MASON, 0, 0, width, depth, .136, min(width, depth)*.115)
        if kind == 3:
            m.pad(TURF, 0, 0, width-.83, depth-.83, .149, 1)
            for i in range(nx):
                for j in range(ny):
                    canopy(m, width*((i+.5)/nx-.5), depth*((j+.5)/ny-.5),
                           m.rng.uniform(.72, 1.22), SEA if (i+j) % 3 else TURF)
            return
        w, d = (width-1.35)/nx, (depth-1.35)/ny
        for i in range(nx):
            for j in range(ny):
                a, b = (i-(nx-1)/2)*w, (j-(ny-1)/2)*d
                if kind == 1:
                    a += m.rng.uniform(-.21, .21)
                    b += m.rng.uniform(-.32, .32)
                with m.at(a, b):
                    u = w*m.rng.uniform(.75, .91) if kind != 0 else w*.94
                    v = d*m.rng.uniform(.69, .91)
                    z = m.rng.uniform(.22, .26)
                    k = m.rng.choice((TILE, TILE, METAL, METAL, SEA, MASON))
                    m.pad(PAVING, .27, -.26, u+.56, v+.63, .155)
                    if kind == 0:
                        # Gables run along local Y, with chimney pots on one end.
                        m.box(TILE, 0, 0, u, v, .156, z-.05, METAL)
                        for direction in SIDES:
                            end = u*.5*direction
                            m.surf(k, [(0, -v*.5*direction, z+.033),
                                       (end, -v*.5*direction, z-.03),
                                       (end, v*.5*direction, z-.03),
                                       (0, v*.5*direction, z+.033)])
                        m.pad(BONE if k == METAL else PAVING, u*.27, v*.26,
                              min(u*.22, .74), min(v*.29, .92), z+.049)
                    else:
                        m.box(m.rng.choice((TILE, BONE, MASON)), 0, 0, u, v, .151, z, k)
                        m.pad(m.rng.choice((PAVING, METAL, MASON, INK)), 0, 0,
                              u*.82, v*.82, z+.014)
                        for t in range(3 if kind == 2 else 1):
                            m.pad(BONE if kind == 2 else m.rng.choice((BONE, TILE, GOLD)),
                                  u*(t-1)*.26, v*.075, u*.13, v*(.63 if kind == 2 else .32), z+.03)


def downtown(m):
    # A cluster of miniature copper towers. Offset shadows give these low
    # bas-reliefs a recognizable skyline in an overhead or chase view.
    for i, (x, y, w, d, a) in enumerate([(16.1, 2.2, 6.8, 8, -5), (17.9, 12, 7.2, 6, 8),
                                         (15.9, -14, 6.6, 9.8, -11), (27.5, 7, 4.4, 9.1, 4),
                                         (42.3, 11, 8.3, 9.9, 16), (49.1, 14.4, 5.3, 7.4, 20),
                                         (39.4, -2.6, 6.2, 7.1, 13), (46.1, -9.63, 7.3, 8.6, 16),
                                         (44.2, 28.5, 8.4, 8.4, 25), (14.4, 32.1, 6.9, 7.4, 3)]):
        with m.at(x, y, a):
            m.pad(MASON, 0, 0, w+1.16, d+1.26, .159, .62)
            m.pad(PAVING, .5, -.59, w+.12, d+.15, .181, .44)
            k = [TILE, SEA, MASON, GOLD, TILE][i % 5]
            m.box(INK, 0, 0, w, d, .182, .268, k, .37)
            if i % 3 == 0:
                m.drum(INK, 0, 0, w*.41, .268, .398, .33*w, 10, GOLD)
                m.drum(MASON, 0, 0, w*.28, .398, .481, .26*w, 10, SEA)
                m.pad(BONE, 0, 0, w*.3, d*.12, .495)
                for s in SIDES:
                    m.pad(BONE, s*w*.13, 0, w*.062, d*.263, .508)
            else:
                m.box(METAL, 0, 0, w*.83, d*.82, .268, .39, INK)
                m.box(k, 0, 0, w*.65, d*.6, .39, .434, k)
                for s in SIDES:
                    m.pad(BONE, s*w*.24, 0, w*.05, d*.475, .449)
                m.box(SEA, 0, .12*d, .29*w, .28*d, .434, .502, GOLD if i % 2 else MASON)


def blocks():
    m = Layer("Blocks", 2227)
    # x, y, frontage, depth, heading, columns, rows, roof family
    for lot in [
        # South End and the start avenue.
        (-26, -108, 25, 17, -3, 3, 2, 1), (20, -107, 15, 16, 2, 2, 2, 1),
        (44, -107, 14, 15, 1, 2, 2, 0), (74, -107, 17, 16, -8, 2, 2, 1),
        (-25, -85, 25, 15, -3, 4, 2, 1), (19, -84, 13, 15, 5, 2, 2, 0),
        (42, -84, 16, 12, 7, 2, 1, 2), (-24, -65.5, 23, 5.6, 5, 5, 1, 0),
        (18, -62, 11, 10, -1, 2, 2, 1), (-25, -48, 21, 10, -2, 3, 1, 1),
        (-25, -25, 18, 14, -4, 3, 2, 1), (15, -29, 6, 10, 0, 2, 2, 3),
        # Mills to the west, broken into warehouse courts.
        (-55, -105, 16, 14, -5, 2, 1, 2), (-84, -105, 18, 14, -3, 2, 1, 2),
        (-109, -104, 14, 15, 4, 2, 1, 2), (-55, -84, 16, 11, -5, 2, 1, 2),
        (-84, -82, 19, 14, -5, 2, 2, 1), (-109, -79, 14, 11, -3, 2, 1, 2),
        (-57, -62, 13, 6, 8, 4, 1, 0), (-121, -50, 10, 17, 5, 1, 2, 1),
        (-121, -31, 14, 12, 11, 3, 2, 0), (-58, -37, 11, 17, 8, 2, 2, 1),
        (-45, -29, 5.2, 12, -4, 1, 2, 0), (-104, -13, 14, 7, 2, 4, 1, 0),
        (-91, -12, 9, 7, 10, 3, 1, 0), (-73, -7, 12, 7, 20, 4, 1, 0),
        (-60, -.3, 11, 8, 27, 4, 1, 0), (-49, 5, 9, 7, 29, 3, 1, 0),
        (-58, -13, 8, 4, 19, 3, 1, 0), (-43, -9, 11, 4, 17, 3, 1, 0),
        # Beacon Hill, the North End, the waterfront and Bunker Hill.
        (-31, 26.3, 8.7, 8.2, -4, 3, 1, 0), (-23, 35.4, 16, 4.9, 9, 5, 1, 0),
        (-16.5, 46.2, 8, 3.6, 14, 3, 1, 0), (17.5, 49, 11, 7, -3, 3, 1, 0),
        (30, 50, 10, 8, 12, 3, 1, 0), (49, 55, 7, 6, 14, 2, 1, 0),
        (64, 45, 9, 5, 17, 3, 1, 0), (63, 29, 7, 9, 22, 2, 2, 0),
        (62.1, 19, 6.6, 5, 24, 2, 1, 1), (28, 28, 5, 10, 0, 1, 2, 1),
        (44, -25, 7, 7, -13, 1, 1, 2), (52, 111, 14, 6, 0, 4, 1, 0),
        (36, 107, 8, 5, -11, 2, 1, 0), (19, 108, 10, 8, 0, 2, 1, 1),
        (19, 93, 9, 5, -2, 2, 1, 0), (-7, 106, 11, 7, -7, 3, 1, 0),
        # Cambridge yards and university courts.
        (-102, 43, 17, 12, 3, 2, 1, 2), (-102, 65, 17, 16, 0, 3, 2, 0),
        (-102, 89, 17, 18, 0, 2, 2, 1), (-102, 114, 17, 16, 1, 3, 2, 0),
        (-77, 93, 16, 12, 10, 2, 2, 1), (-78, 113, 15, 12, 5, 2, 1, 2),
        (-54, 98, 14, 9, 25, 3, 1, 0), (-53, 81, 12, 6, 36, 3, 1, 0),
        (-27, 103, 13, 6, 22, 3, 1, 0), (-10, 92, 12, 5, 17, 3, 1, 0),
        (-52, 118, 17, 8, 12, 3, 1, 1), (-24, 119, 15, 8, 9, 3, 1, 1)]:
        rooftops(m, *lot)
    with m.at(-77, 68.2, 12):
        m.pad(MASON, 0, 0, 16, 13, .159, 1.4)
        m.pad(TURF, 0, 0, 9, 6.6, .173)
        for s in SIDES:
            m.box(TILE, 5.8*s, 0, 2.7, 9.2, .164, .282, TILE)
            m.box(METAL, 0, 4.9*s, 8, 2.42, .164, .263, BONE)
            m.strip(BONE, [(-4, -3*s), (4, 3*s)], .39, .196+.009*s)
        m.drum(GOLD, 0, 4.9, 1.74, .267, .475, .76, 8, MASON)
    fenway(m)
    common(m)
    downtown(m)
    return m


def vessel(m, x, y, heading, length, *, tall=False, square_rig=False):
    with m.at(x, y, heading):
        # A chevron wake, pointed bow, recessed gunwales and raised wheelhouse.
        s = length*.1
        z = 1.96 if tall else .186
        hull = [(-5, -1), (-4.7, -1.34), (2.7, -1.34), (4.4, -.65), (5, 0),
                (4.4, .65), (2.7, 1.34), (-4.7, 1.34), (-5, 1)]
        for d in SIDES:
            m.strip(BONE, [(3*s, .92*d*s), (-1*s, 1.88*d*s), (-6*s, 2.71*d*s)],
                    .13*s, .051)
            m.dashes(MASON, [(-1.6*s, 2.28*d*s), (-7.8*s, 3.2*d*s)], .17*s, .047, .96*s)
        for size, top, side, cap, bottom in [(1., z*.71, INK, SIGNAL, .012),
                                             (.94, z, TILE, MASON, z*.71)]:
            m.fill(cap, [(u*s*size, v*s*size) for u, v in hull], top, bottom=bottom, side=side)
        m.box(INK, -3.44*s, 0, 1.9*s, 1.97*s, z, z*1.36, BONE)
        m.box(MASON, -3.64*s, 0, .95*s, 1.61*s, z*1.36, z*1.81, SEA)
        if square_rig:
            for i, (u, h) in enumerate([(-2.43, 11), (.22, 14.5), (2.44, 10)]):
                m.rail(METAL, (s*u, 0, z), (s*u, 0, h), .19)
                for j in range(3):
                    # Folded triangular and square canvas panels face the shore.
                    a, b = h*(.91-.192*j), h*(.735-.192*j)
                    w = (.81+j*.17)*s
                    m.rail(GOLD, (s*u, -w, a), (s*u, w, a), .15)
                    canvas = [(s*u, -w*.88, a-.07), (s*u, w*.88, a-.07),
                              (s*u+.42, w, b), (s*u+.42, -w, b)]
                    m.surf(BONE if (i, j) != (1, 0) else TILE, canvas)
                    m.surf(BONE, canvas[::-1])
                for side in SIDES:
                    m.rail(INK, (s*u, 0, h*.91), (s*(u-1.43), s*side, z), .073)
            m.rail(MASON, (3.43*s, 0, z), (6.2*s, 0, z*1.46), .29)
        else:
            for i in range(3):
                for sgn in SIDES:
                    m.box(m.rng.choice((TILE, GOLD, SEA, RUST, PAVING)), (i*1.62-.99)*s, sgn*.55*s,
                          1.49*s, .96*s, z, z*m.rng.uniform(1.18, 1.51))
            if tall:
                m.drum(SIGNAL, -3.96*s, 0, .33*s, z*1.81, z*2.45, n=8, roof=INK)


def gantry(m, x, y, a, height):
    with m.at(x, y, a):
        h = height
        for d in SIDES:
            for s in SIDES:
                m.rail(TILE, (3*d, 1.2*s, .24), (1*d, .65*s, .68*h), .55)
            m.rail(INK, (3*d, -1.7, .51), (3*d, 1.7, .51), .75)
            m.rail(GOLD, (-2.7, 1.15*d, .21*h), (1.1, .71*d, .65*h), .18)
        m.rail(TILE, (-5.3, 0, .67*h), (10, 0, .67*h), .95, .54)
        m.box(SEA, -3.62, 0, 3.32, 2.72, .68*h, .86*h, BONE)
        m.rail(RUST, (-1.2, 0, .62*h), (-1.2, 0, h), .46)
        for i in range(10):
            u = -5.1+i*1.49
            m.rail(TILE, (u, 0, .67*h), (u+.74, 0, .79*h), .17)
            m.rail(TILE, (u+.74, 0, .79*h), (u+1.49, 0, .67*h), .17)
        m.rail(TILE, (-4.47, 0, .79*h), (9.05, 0, .79*h), .2)
        for u in (-4.4, 6.85, 9):
            m.rail(INK, (-1.2, 0, h), (u, 0, .79*h), .1)
        m.rail(INK, (7.88, 0, .67*h), (7.88, 0, .31*h), .1)
        m.box(GOLD, 7.88, 0, .65, .6, .28*h, .33*h)


def lighthouse(m, x, y, height):
    with m.at(x, y):
        m.drum(METAL, 0, 0, 9, .01, .82, 7.62, 11, MASON)
        m.drum(SEA, 0, 0, 7.11, .82, .95, 6.96, 11)
        for i in range(5):
            m.drum(BONE if i % 2 == 0 else TILE, 0, 0, 2.69-i*.235,
                   .95+i*height/5, .95+(i+1)*height/5, 2.455-i*.235, 12)
        m.drum(INK, 0, 0, 1.77, height+.95, height+1.5, 2.24, 12)
        m.drum(GOLD, 0, 0, 1.38, height+1.5, height+3.4, n=10)
        for i in range(8):
            x0, y0 = 1.36*cos(i*pi*.25), 1.36*sin(i*pi*.25)
            m.rail(INK, (x0, y0, height+1.45), (x0, y0, height+3.5), .19)
        m.drum(TILE, 0, 0, 1.93, height+3.4, height+4.86, .3, 12)
        m.box(BONE, -4.3, .9, 2.61, 3.35, .95, 3.2, TILE)


def waterfront():
    m = Layer("Waterfront", 125)
    # Granite finger piers off the North End, narrow cargo quays in the south.
    for x, y, a, length, w in [(69, 19, -18, 11, 3), (67, 13, -20, 10, 2.26),
                               (64, 8, -22, 8, 2.4), (70, 26, -8, 9, 3),
                               (71, 34, 14, 9.7, 2.7), (72, 41, 13, 7.2, 3),
                               (67, -17, 124, 8, 2), (85, -15, 57, 12, 3.82),
                               (94, -21, 62, 14, 4.6), (101, -35, 10, 16, 4),
                               (111, -42, -5, 10, 3.8), (104, -54, -6, 12, 3.6),
                               (105, -62, -5, 13, 4.2), (100, -73, -12, 13, 3.71)]:
        with m.at(x, y, a):
            m.box(INK, length*.5, 0, length, w, .021, .167, MASON)
            m.pad(METAL, length*.5, 0, length-.51, w*.7, .182)
            for s in SIDES:
                m.dashes(PAVING, [(.2, s*w*.426), (length, s*w*.426)], .48, .198, 1.82)
                m.pad(GOLD, length-.38, s*w*.324, .57, w*.36, .216)
    for x, y, w, d, a, nx, ny in [(86, -31, 11, 8.4, 0, 2, 1), (68, -31, 9, 9, 1, 2, 1),
                                  (67, -45, 11, 6.6, -3, 2, 1), (86, -47, 10, 6.6, -4, 2, 1),
                                  (86, -65, 8, 8, -18, 1, 1), (98, -71, 6.6, 8, -22, 1, 1),
                                  (74, -16, 7, 8, -15, 1, 1)]:
        rooftops(m, x, y, w, d, a, nx, ny, 2)
    for x, y, a, n in [(105, -43, -5, 5), (99, -52, -1, 4), (103, -63, -1, 4),
                       (69, -59, -26, 5), (88, -17, 64, 3), (59, -44, 9, 3),
                       (63, -56, -22, 3), (106, 77, -14, 5)]:
        with m.at(x, y, a):
            m.pad(MASON, 0, 0, 6.1, n*1.38, .154)
            for s in SIDES:
                for i in range(n):
                    tone = m.rng.choice((GOLD, TILE, SIGNAL, SEA, BONE, RUST))
                    m.box(METAL, 1.4*s, (i-(n-1)*.5)*1.26, 2.51, 1.03, .154,
                          m.rng.uniform(.192, .273), tone)
    for x, y, a, length in [(-91, 13, 22, 8), (-74, 23, 35, 7), (-38, 47, 42, 9),
                            (-21, 61, 9, 6), (25, 69, 10, 10), (42, 75, -161, 7),
                            (92, 77, 72, 7), (94, 44, -91, 11), (83, 26, -98, 7),
                            (102, -4, -34, 13), (116, -16, -96, 7), (120, -58, 81, 13),
                            (118, -82, 67, 9), (111, -111, -73, 15)]:
        vessel(m, x, y, a, length)
    # Low island fort with pentagonal earthworks and gold sentinel lights.
    with m.at(106, 19, -9):
        star = [(r*cos(i*pi/5), r*sin(i*pi/5)) for i in range(10)
                for r in [11 if i % 2 else 7.42]]
        m.fill(MASON, star, .176, bottom=.016, side=METAL, concave=True)
        m.fill(TURF, [(u*.87, v*.87) for u, v in star], .194, concave=True)
        m.ring(TILE, 0, 0, 5.34, 1.51, .251, n=5)
        m.drum(METAL, 0, 0, 2.91, .194, .342, 2.22, 8, SEA)
        for i in range(5):
            with m.at(0, 0, i*72+36):
                m.box(PAVING, 8.21, 0, 1.21, 1.32, .18, .41, GOLD)
    # Full-height features on the far side of the board.
    lighthouse(m, 140, -41, 14.8)
    vessel(m, 149, -78, 99, 34.6, tall=True)
    vessel(m, 141, 4, 76, 29.5, tall=True, square_rig=True)
    vessel(m, 165, -118, 48, 23.9, tall=True)
    m.box(METAL, 170, -61, 17, 77, .03, 1.1, MASON)
    for y in (-86, -65, -43):
        gantry(m, 166, y, 180, 13.5 if y == -65 else 10.7)
    for j, y in enumerate(range(-95, -22, 5)):
        for i, x in enumerate((171.1, 175.5)):
            m.box((SEA, TILE, METAL, GOLD, BONE)[(2*i+j) % 5], x, y, 4.06, 3.9,
                  1.11, 3.2+((3*i+j) % 5)*.49)
    with m.at(158, 96, 63):
        m.pad(PAVING, 0, 0, 93, 13, .165)
        for s in SIDES:
            m.pad(BONE, 0, 5.82*s, 92, .43, .18)
            for i in range(-2, 3):
                m.pad(BONE, 41.2*s, i*1.9, 6.7, .91, .18)
        m.dashes(BONE, [(-37, 0), (37, 0)], .51, .18, 6.2)
    for y in (55, 69, 84):
        m.box(MASON, 154, y, 14, 11, .08, 3.86, SEA)
        m.panel(INK, 154, y-5.6, 12, .31, 3.41)
    m.drum(MASON, 144, 97, 2.66, .067, 11.2, 1.9, 8)
    m.drum(SEA, 144, 97, 2.28, 11.2, 12.1, 4.36, 8)
    m.drum(INK, 144, 97, 4.36, 12.1, 14.36, 4.91, 8)
    m.drum(BONE, 144, 97, 5.1, 14.36, 14.75, n=8, roof=GOLD)
    m.rail(METAL, (144, 97, 14.76), (144, 97, 17.5), .22)
    return m


def facades(m, w, d, lo, hi, tone, strips, *, lit=False, vertical=False):
    for i, angle in enumerate((0, 90, 180, 270)):
        a, b = (w, d) if i % 2 == 0 else (d, w)
        with m.at(0, 0, angle):
            for j in range(strips):
                if vertical:
                    x = (.81*a)*((j+.5)/strips-.5)
                    m.panel(tone, x, -.5*b-.019, .63*a/strips,
                            lo+.045*(hi-lo), hi-.038*(hi-lo))
                    if lit and i != 2 and j % 2:
                        for t in (.31, .54, .81):
                            z = lo+(hi-lo)*t
                            m.panel(BONE if t == .31 else GOLD, x, -.5*b-.038,
                                    .61*a/strips, z, z+.023*(hi-lo))
                else:
                    z = lo+(hi-lo)*(j+.26)/strips
                    m.panel(tone, 0, -.5*b-.019, .86*a, z, z+.48*(hi-lo)/strips)
                    if lit and i != 2 and m.rng.random() < .61:
                        m.panel(m.rng.choice((BONE, GOLD)), m.rng.uniform(-.32, .32)*a,
                                -.5*b-.04, .16*a, z, z+.48*(hi-lo)/strips)


def spire(m, z0, top):
    m.drum(METAL, 0, 0, .37, z0, top-.18, .085, 6)
    m.box(SIGNAL, 0, 0, .23, .23, top-.18, top)


def tower(m, x, y, a, w, d, h, design):
    with m.at(x, y, a):
        tone = m.rng.choice((TILE, METAL, MASON, MASON, SEA, TILE))
        m.box(PAVING, 0, 0, 1.13*w, 1.1*d, .063, .56, MASON)
        if design == "deco":
            for j, (lo, hi, s) in enumerate(((.025, .32, 1.), (.32, .7, .78), (.7, .82, .58))):
                m.box(TILE if j != 1 else MASON, 0, 0, w*s, d*s, h*lo, h*hi, BONE)
                facades(m, w*s, d*s, lo*h, hi*h, INK, 5 if j == 0 else 3,
                        vertical=True, lit=True)
                m.box(METAL, 0, 0, w*s+.17, d*s+.17, h*hi-.22, h*hi+.11, GOLD)
            m.box(TILE, 0, 0, w*.42, d*.42, h*.82+.11, .89*h, GOLD)
            facades(m, w*.42, d*.42, h*.82, .89*h, INK, 2, vertical=True)
            m.drum(GOLD, 0, 0, w*.2, h*.89, .93*h, .064*w, 8)
            spire(m, h*.93, h)
        elif design == "slant":
            # Sloping penthouse and offset vertical spandrels on a glass monolith.
            m.box(INK, 0, 0, w, d, .56, h*.85, SEA)
            facades(m, w, d, .61, h*.85, SEA, 14, lit=True)
            for s in SIDES:
                for t in SIDES:
                    m.box(MASON, w*.476*s, d*.476*t, w*.064, d*.064, .54, h*(.93+.068*s), SEA)
                m.box(METAL, w*.124, d*.498*s, w*.072, d*.074, .56, .943*h)
            c = [(-w/2, -d/2, .858*h), (w/2, -d/2, h),
                 (w/2, d/2, h), (-w/2, d/2, .858*h)]
            m.surf(SEA, c)
            for j in range(4):
                m.surf(INK, [(*c[j-1][:2], .85*h), (*c[j][:2], .85*h), c[j], c[j-1]])
                m.rail(BONE, c[j-1], c[j], .19)
        elif design == "saucer":
            # Open ribbed shaft and a broad retro-futurist observation lounge.
            m.drum(SEA, 0, 0, w*.34, .53, .69*h, w*.21, 10)
            for j in range(8):
                with m.at(0, 0, 45*j):
                    m.rail(MASON, (w*.39, 0, .43), (w*.22, 0, .71*h), .59, .72)
            for k, a0, a1, r0, r1 in ((TILE, .68, .75, .27, .62), (GOLD, .75, .772, .62, .66),
                                      (INK, .772, .855, .62, .65), (BONE, .855, .878, .69, .69),
                                      (TILE, .878, .921, .68, .36)):
                m.drum(k, 0, 0, w*r0, h*a0, h*a1, w*r1, 14)
            for i in range(14):
                with m.at(0, 0, i*360/14):
                    m.rail(TILE, (.62*w, 0, .77*h), (.65*w, 0, .86*h), .21)
            spire(m, .921*h, h)
        elif design == "clock":
            m.box(MASON, 0, 0, w, d, .56, .26*h, BONE)
            facades(m, w, d, .55, .26*h, INK, 5, vertical=True)
            width = min(w, d)*.58
            m.box(BONE, 0, 0, width, width, .26*h, .695*h, MASON)
            facades(m, width, width, .26*h, .695*h, SEA, 3, vertical=True)
            m.box(TILE, 0, 0, width+.34, width+.34, .695*h, .718*h)
            m.box(MASON, 0, 0, width, width, .718*h, .83*h)
            for j in range(4):
                with m.at(0, 0, j*90):
                    r, yc, zc = min(width*.41, h*.052), -width*.5-.048, h*.773
                    m.surf(INK, [(u, yc, z) for u, z in oval(0, zc, r, r, 14)])
                    m.surf(BONE, [(u, yc-.022, z) for u, z in oval(0, zc, r*.85, r*.85, 14)])
                    m.rail(INK, (0, yc-.061, zc), (.36*r, yc-.061, zc+.57*r), .108)
                    m.rail(INK, (0, yc-.061, zc), (-.48*r, yc-.061, zc+.11*r), .111)
            m.box(BONE, 0, 0, width+.34, width+.34, .83*h, .844*h)
            m.drum(SEA, 0, 0, .67*width, .844*h, h*.961, .29, 8)
            spire(m, h*.961, h)
        elif design == "shell":
            m.box(METAL, 0, 0, w, d, .55, .61*h, PAVING)
            facades(m, w, d, .63, .608*h, INK, 6)
            for i in range(3):
                f = 1-i*.219
                m.box(TILE, w*(1-f)*.5, 0, w*f, d, (.62+.12*i)*h, (.634+.12*i)*h, MASON)
                for sign in SIDES:
                    for t in (0, 1, 2):
                        if i and not t:
                            continue
                        u = (w*.5-w*f*.47*t)-.17
                        m.rail(TILE, (u, d*.468*sign, .6*h),
                               (u+.07*t, d*.468*sign, h*(.985-.055*t)), .27)
            m.box(SEA, w*.22, 0, w*.43, d*.4, h*.61, h*.91, METAL)
            for s in SIDES:
                m.rail(RUST, (-w*.31, d*.5*s, .624*h), (w*.4, d*.5*s, h*.93), .17)
        else:
            m.box(tone, 0, 0, w, d, .56, h*.94, METAL)
            family = int(13*w+7*h) % 5
            count = 4 if family == 1 else max(3, round(h*.64))
            facades(m, w, d, .6, .94*h, INK, count, lit=True, vertical=(family == 1))
            m.box(MASON, 0, 0, w+.19, d+.19, h*.94, h*.969, PAVING)
            m.box(SEA, w*.21, -d*.08, .32*w, .51*d, h*.969, h+.27, METAL)
            if family == 2:
                m.box(TILE, -.12*w, 0, .74*w, .75*d, h*.969, h+1.24, MASON)
                m.panel(INK, -.12*w, -.375*d-.02, .58*w, h+.05, h+.96)
            elif family == 3:
                m.box(SEA, 0, -d*.5, w*1.05, .76, h*.24, h*.24+.51, GOLD)
                m.panel(BONE, 0, -d*.5-.41, w*.82, h*.24+.11, h*.24+.39)
            elif h > 9 and family == 0:
                m.drum(TILE, -w*.19, 0, 1.16, .97*h, h+1.55, n=7, roof=BONE)


def drawbridge(m):
    # A double fan of stays marks the approach from the Charles to the harbor.
    with m.at(111, 144, -6):
        m.box(METAL, 0, 0, 79, 5.9, 3.15, 4.24, PAVING)
        for s in SIDES:
            m.box(MASON, 0, 2.88*s, 79, .36, 4.24, 4.93)
            u = 17*s
            m.box(METAL, u, 0, 4.6, 8.54, .02, 3.15, MASON)
            for t in SIDES:
                m.rail(BONE, (u, 3.93*t, .72), (u, 0, 16.1), 1.32, 1.12)
                for i in range(1, 9):
                    for side in SIDES:
                        m.rail(GOLD if i % 4 == 0 else MASON, (u, .17*t, 10.2+i*1.17),
                               (u+side*(2.8+i*1.68), 2.7*t, 4.65), .104)
            m.rail(BONE, (u, 0, 11.4), (u, 0, 20.13), 1.08)
            m.box(TILE, u, 0, 1.2, 1.2, 20.13, 20.68, GOLD)
        m.dashes(GOLD, [(-39, 0), (39, 0)], .22, 4.275, 2.65)


def works(m):
    # A squat boiler hall, corrugated sawtooth roof and red-striped exhausts.
    with m.at(-57, -144, 176):
        m.box(TILE, 0, 0, 34, 11, .06, 5.8, METAL)
        facades(m, 34, 11, .6, 5.7, INK, 12, vertical=True, lit=True)
        for i in range(-2, 3):
            with m.at(i*6.6, 0):
                m.surf(METAL, [(-3.3, -5.5, 5.8), (3.3, -5.5, 7.3),
                               (3.3, 5.5, 7.3), (-3.3, 5.5, 5.8)])
                m.surf(SEA, [(3.3, -5.5, 5.8), (3.3, 5.5, 5.8),
                             (3.3, 5.5, 7.3), (3.3, -5.5, 7.3)])
                for s in SIDES:
                    m.surf(BONE, [(-3.3, s*5.5, 5.8), (3.3, s*5.5, 5.8),
                                  (3.3, s*5.5, 7.3)][::-s])
        for j, x in enumerate((-12, -5, 12)):
            h = (22, 17, 19.5)[j]
            for i in range(7):
                m.drum(TILE if i % 2 == 0 or i < 3 else BONE, x, 7.7,
                       1.91-i*.13, .08+i*h/7, .08+(i+1)*h/7, 1.78-i*.13, 9, METAL)
            m.drum(METAL, x, 7.7, 1.13, h+.08, h+.42, n=9, roof=INK)
        for x in range(-24, -41, -8):
            m.drum(MASON, x, 0, 3.72, .08, 5.6, n=12)
            m.drum(TILE, x, 0, 3.79, 3.61, 4.2, n=12)
            m.drum(SEA, x, 0, 3.74, 5.6, 6.8, 1.28, 12)
    # The abandoned western viaduct has two collapsed spans and exposed columns.
    with m.at(-137.5, -44, 84):
        for i in range(-5, 6):
            t = i*12.5
            m.box(MASON, t, 0, 2.35, 3.7, .06, 4.83, METAL)
            m.box(METAL, t, 0, 2.85, 7.32, 4.83, 5.71)
            if i in (-3, 2, 5):
                continue
            m.box(MASON, t+6.25, 0, 12.47, 6.92, 5.71, 6.41, PAVING)
            for s in SIDES:
                m.rail(TILE, (t, s*3.32, 6.91), (t+12.49, s*3.32, 6.91), .32)
                for k in range(4):
                    m.box(TILE, t+k*3.125, s*3.32, .23, .21, 6.41, 7.17)
        for i in (-3, 2):
            t = i*12.5
            m.rail(MASON, (t, 0, 6.2), (t+7.43, 0, 1.2), 6.9, .65)
            for s in SIDES:
                m.rail(TILE, (t, s*3.32, 6.91), (t+7.6, s*3.32, 1.89), .3)


def skyline():
    m = Layer("Skyline", 3515)
    drawbridge(m)
    works(m)
    # The far towers break the silhouette while short foreground blocks give
    # the horizon a second layer. Heading zero faces the start avenue.
    for args in [
        (-118, 147, -9, 10, 9, 17, "shell"), (-96, 154, 6, 11, 8, 18, "slant"),
        (-74, 148, 9, 11, 10, 21, "clock"), (-47, 156, -11, 11, 10, 19, "saucer"),
        (-34, 149, -8, 8, 8, 14, "shell"), (-21, 151, 7, 10, 9, 24.7, "deco"),
        (-6, 153, 11, 9, 7, 15, "shell"), (9, 154, -16, 9, 8, 22, "slant"),
        (24, 147, 12, 10, 8, 17, "deco"), (42, 153, 9, 10, 9, 21, "saucer"),
        (64, 145, -11, 9, 10, 19, "shell"),
        (-162, -110, 84, 10, 8, 20, "saucer"), (-157, -83, 83, 9, 8, 14, "shell"),
        (-166, -44, 103, 11, 9, 22, "slant"), (-156, -23, 87, 8, 8, 16, "deco"),
        (-152, 59, 82, 12, 9, 20, "clock"), (-159, 87, 106, 8, 9, 17, "shell"),
        (-156, 118, 79, 11, 8, 22, "saucer"),
        (-119, -153, 174, 8, 10, 18, "shell"), (-94, -148, 183, 10, 8, 15, "deco"),
        (-24, -162, 171, 9, 8, 17, "slant"), (16, -153, 196, 9, 10, 19, "shell"),
        (45, -146, 189, 8, 8, 15, "clock"), (68, -156, 175, 10, 11, 19, "saucer")]:
        tower(m, *args)
    for angle, low, high, step, setback in [(0, -131, 73, 11, 134),
                                            (90, 47, 132, 11, 134),
                                            (180, -77, 132, 11, 133),
                                            (90, -129, -10, 11, 147),
                                            (0, -139, 73, 12, 175),
                                            (90, -164, -24, 13, 180),
                                            (180, -85, 139, 12, 175)]:
        with m.at(0, 0, angle):
            for t in range(low, high, step):
                if angle == 180 and 29 <= t <= 78 and setback < 140:
                    continue
                tower(m, t, setback+m.rng.uniform(-1.52, 1.52), m.rng.uniform(-7, 7),
                      m.rng.uniform(6.62, 9.24), m.rng.uniform(6.24, 9.26),
                      m.rng.uniform(4.8, 10.1) if setback < 150 else m.rng.uniform(9.5, 15.2),
                      "office")
    return m


def make():
    """Return render-only meshes aligned to the shared origin, without writing files."""
    return [banks(), streets(), blocks(), waterfront(), skyline()]


def inspect(models):
    """Read the actual FO4 vertex and triangle buffers back from each mesh."""
    from struct import unpack_from
    meshes, report = [], {}
    for model in models:
        data = model.compile()
        f = kit.nif.Nif(data)
        assert f.write() == data and f.bs == 130 and f.uv == 12
        assert f.str[0] == kit.MOD+"_"+model.name and unpack_from("<i", f.b[0], 68)[0] == -1
        count = sum(len(p)-2 for batch in model.parts.values() for p, uv, n in batch)
        stats = {"bounds": model.bounds(), "sha256": kit.sha(data), "bytes": len(data),
                 "authored": count, "triangles": 0, "largest_batch_vertices": 0, "materials": []}
        for j in range(1, len(f.b), 3):
            b, shader, tx = f.b[j:j+3]
            k = f.str[unpack_from("<I", shader, 4)[0]].split("\\")[-1][:-5]
            assert tx == kit.textures(k) and (kit.DATA/"Materials"/kit.MOD/(k+".bgsm")).is_file()
            assert all((kit.DATA/"Textures"/path).is_file() for path in kit.maps(k))
            nt, nv, nb = unpack_from("<IHI", b, 108)
            assert 0 < nv < 65536 and nb == 28*nv+6*nt and len(b) == 118+nb
            p = np.ndarray((nv, 3), "<f4", b, 118, (28, 4)).astype(float)
            uv = np.ndarray((nv, 2), "<f2", b, 134, (28, 2)).astype(float)
            normals = np.ndarray((nv, 3), "u1", b, 138, (28, 1)).astype(float)/127.5-1.
            tri = np.ndarray((nt, 3), "<u2", b, 118+28*nv)
            assert tri.max() < nv and np.isfinite(p).all() and np.isfinite(uv).all()
            a, c, d = p[tri].transpose(1, 0, 2)
            normal = np.cross(c-a, d-a)
            assert (np.sum(normals[tri[:, 0]]*normal, axis=1) > 0).all()
            assert np.abs(np.linalg.det(uv[tri[:, 1:]]-uv[tri[:, :1]])).min() > 1.e-12
            bounded = np.maximum(np.abs(p[:, 0]), np.abs(p[:, 1])) <= 12350
            assert ((p[bounded, 2] >= .8) & (p[bounded, 2] <= 55)).all()
            assert (np.abs(p[:, :2]) <= 24500).all() and p[:, 2].max() <= 2500
            stats["triangles"] += nt
            stats["largest_batch_vertices"] = max(nv, stats["largest_batch_vertices"])
            stats["materials"].append(k)
            meshes.append((k, p/100, uv, normals, tri))
        print(model.name, stats["triangles"], "/", count, stats["largest_batch_vertices"], flush=True)
        assert stats["triangles"] == count, model.name+" lost triangles in serialization"
        report[model.name] = stats
    assert sum(item["triangles"] for item in report.values()) <= 50000
    return meshes, report


def proof(meshes, path, eye, look, size, *, extent=None, lens=1.):
    """Software z-buffer inspection of the packed triangles and actual DDS albedos.

    The exterior sky gradient is for contrast only. No ball, pickups, UI,
    collision or in-game lighting are simulated here.
    """
    from PIL import Image
    width, height = size
    eye = np.array(eye, float)
    view = kit.unit(np.array(look, float)-eye)
    right = kit.X if abs(view[2]) > .999 else kit.unit(kit.cross(view, kit.Z))
    frame = np.stack([right, kit.cross(right, view), view], axis=1)
    depth = np.full((height, width), -1.e7)
    coords = np.empty((height, width, 2))
    lighting = np.zeros((height, width))
    ids = np.full((height, width), -1, dtype="i2")
    px = np.arange(max(width, height))
    light = kit.unit(kit.V(-.37, -.49, .84))
    keys = list(dict.fromkeys(k for k, *rest in meshes))
    for k, pos, uv, normal, tri in meshes:
        key = keys.index(k)
        local = (pos-eye)@frame
        if extent is None:
            # All playfield and horizon polygons near the frame have positive
            # camera Z. Clip large floor faces crossing the eye plane below.
            pts = local[tri]
            valid = (pts[:, :, 2] > .5)
            clipped = []
            for t in tri[valid.any(1) & ~valid.all(1)]:
                verts = np.column_stack([local[t], uv[t], normal[t]])
                poly = []
                for i, q in enumerate(verts):
                    p = verts[i-1]
                    if (p[2] > .5) != (q[2] > .5):
                        poly.append(p+(q-p)*((.5-p[2])/(q[2]-p[2])))
                    if q[2] > .5:
                        poly.append(q)
                for i in range(1, len(poly)-1):
                    clipped.extend((poly[0], poly[i], poly[i+1]))
            tri = tri[valid.all(1)].astype(int)
            if clipped:
                more = np.asarray(clipped)
                tri = np.vstack([tri, np.arange(len(local), len(local)+len(more)).reshape(-1, 3)])
                local = np.vstack([local, more[:, :3]])
                uv = np.vstack([uv, more[:, 3:5]])
                normal = np.vstack([normal, more[:, 5:]])
            z = 1./np.maximum(local[:, 2], .5)
            scale = width*.5*lens*z
            uv = uv*z[:, None]
        else:
            z, scale = -local[:, 2], width/extent
        screen = np.stack([width/2+local[:, 0]*scale, height/2-local[:, 1]*scale, z], 1)[tri]
        diff = screen[:, 1:]-screen[:, :1]
        area = np.linalg.det(diff[:, :, :2])
        low = np.maximum(0, np.ceil(screen[:, :, :2].min(1))).astype(int)
        high = np.minimum((width, height), np.floor(screen[:, :, :2].max(1))+1).astype(int)
        active = np.flatnonzero((area < -.00001) & (high > low).all(1))
        lamp = .61+.49*np.maximum(0, normal@light)
        for i in active:
            x0, y0 = low[i]
            x1, y1 = high[i]
            region = np.s_[y0:y1, x0:x1]
            (ax, ay, az), (bx, by, bz) = diff[i]
            u, v, z0 = screen[i, 0]
            dx, dy = px[None, x0:x1]-u, px[y0:y1, None]-v
            a = (dx*by-dy*bx)/area[i]
            b = (dy*ax-dx*ay)/area[i]
            zz = z0+a*az+b*bz
            hit = (a >= -1.e-7) & (b >= -1.e-7) & (a+b <= 1.0000001) & (zz > depth[region])
            if not hit.any():
                continue
            q, r, s = tri[i]
            depth[region][hit] = zz[hit]
            ids[region][hit] = key
            lighting[region][hit] = lamp[q]
            tex = uv[q]+a[hit, None]*(uv[r]-uv[q])+b[hit, None]*(uv[s]-uv[q])
            if extent is None:
                tex /= zz[hit, None]
            coords[region][hit] = tex
    rgb = np.empty((height, width, 3))
    rgb[:] = np.linspace((100, 150, 160), (244, 222, 186), height)[:, None, :]
    for j, k in enumerate(keys):
        texture = Image.open(kit.DATA/"Textures"/kit.maps(k)[0]).convert("RGB")
        tex = np.asarray(texture.resize((128, 128), Image.Resampling.LANCZOS))
        mask = ids == j
        x, y = np.floor(coords[mask]*128).astype(int).T % 128
        rgb[mask] = tex[y, x]*lighting[mask, None]
    path.parent.mkdir(exist_ok=True, parents=True)
    Image.fromarray(np.clip(rgb, 0, 255).astype("uint8")).save(path)
    print(path.name, flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="Save proof renders in build/board_city.")
    args = parser.parse_args()
    scene, summary = inspect(make())
    print("Total triangles:", sum(s["triangles"] for s in summary.values()), flush=True)
    if args.preview:
        output = kit.ROOT/"build/board_city"
        kit.save(output/"mesh-check.json", summary)
        proof(scene, output/"board.png", (0, 0, 300), (0, 0, 0), (1536, 1536), extent=335)
        proof(scene, output/"start.png", (0, -122, 28.5), (0, -73, 4), (1440, 810), lens=.99)
        proof(scene, output/"skyline.png", (0, 43, 28.5), (0, 114, 9), (1440, 810), lens=1.14)
        proof(scene, output/"port.png", (61, -19, 28.5), (129, -24, 6), (1440, 810), lens=1.14)
