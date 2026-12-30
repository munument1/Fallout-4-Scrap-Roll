"""Six original geographic miniatures for Scrap Roll.

The outlines and vertical profiles are illustrative. No geographic database or
external model is used. All geometry, including the reverse of each relief, is
visible after collection. Keep districts imports local so that either module
can be imported first while districts registers GENERATORS.
"""
from __future__ import annotations

from math import cos, pi, sin, tau
import random

import numpy as np

from kit import V


TEAL, INK, GRASS = "Enamel", "Visor", "Green"
GOLD, FOAM, RED = "Gold", "Ivory", "Flare"
ROCK, IRON, CHAR = "Concrete", "Steel", "Asphalt"


def _miniature(name, span, description):
    from districts import City
    m = City(name, span)
    m.info.update(subject=description, geography="Original illustrative relief",
                  underside="Recessed enamel field with a brass compass star")
    return m


def _oval(w, d, n=12, seed=0, rough=.12):
    rng = random.Random(seed)
    q = []
    for i in range(n):
        t = tau * i / n
        r = rng.uniform(1. - rough, 1. + rough)
        q.append((w * r * cos(t), d * r * sin(t)))
    return q


def _cap(m, k, ring, z, reverse=False):
    from districts import clean, triangulate
    q = clean(ring)
    m.begin()
    for a, b, c in triangulate(q):
        pts = [q[a], q[b], q[c]][::(-1 if reverse else 1)]
        m.face(k, [m.w((x, y, z)) for x, y in pts], pts)


def _loft(m, ring, sections, top, bottom=CHAR):
    """Closed stepped blank. Each section describes scale, Z and side below."""
    from districts import clean
    q = np.asarray(clean(ring))
    previous = None
    for scale, z, side in sections:
        coords = q * scale
        row = [(x, y, z) for x, y in coords]
        if previous is None:
            _cap(m, bottom, coords, z, True)
        else:
            for i, p in enumerate(row):
                m.polygon(side, [previous[i - 1], previous[i], p, row[i - 1]])
        previous = row
    _cap(m, top, coords, z)


def _base(m, outline, surface=TEAL, wall=INK):
    # The cutaway reads edge-on, and the reverse remains recognizable when
    # the item rotates onto the ball. The compass is the lowest face at Z=0.
    _loft(m, outline, [(.93, 3., None), (.995, 6., CHAR), (1., 10., wall),
                       (.997, 12., GOLD), (.98, 16., wall)], surface, INK)
    m.pole(GOLD, 0., 0., 1.65, 54., 1.5, 20)
    m.pole(TEAL, 0., 0., .8, 49.5, .9, 20)
    star = []
    for i in range(16):
        radius = 44. if i % 4 == 0 else 28. if i % 2 == 0 else 10.
        star.append((radius * cos(i * pi / 8.), radius * sin(i * pi / 8.)))
    m.land(star, 0., .85, GOLD, GOLD)
    return 16.


def _isle(m, x, y, z, w, d, h, seed, angle=0., top=GRASS, rock=ROCK):
    with m.at(x, y, z, angle):
        _loft(m, _oval(w, d, 13, seed),
              [(1., -.8, None), (.94, .16 * h, GOLD), (.79, .36 * h, rock),
               (.71, h * .8, rock), (.60, h, top)], top)
    return z + h


def _pine(m, x, y, z, h):
    m.pole(CHAR, x, y, z - .5, .056 * h, .41 * h, 4)
    m.pole(TEAL, x, y, z + .2 * h, .26 * h, .52 * h, 5, .018 * h)
    m.pole(TEAL, x, y, z + .47 * h, .197 * h, .53 * h, 5, .009 * h)


def _crag(m, x, y, z, w, d, h, seed, rock=ROCK, shade=IRON, n=7):
    """Basalt with an oblique split face and broken, sloping crown."""
    rng = random.Random(seed)
    base = _oval(w, d, n, seed, .16)
    tilt = rng.uniform(-.35, .35)
    foot, cut, crest = [], [], []
    for u, v in base:
        f = rng.uniform(.62, .9)
        foot.append((x + u, y + v, z - 1.))
        cut.append((x + u * .92, y + v * .91, z + h * (.37 + .13 * v / d)))
        crest.append((x + f * u + w * tilt, y + f * v, z + h * (.8 + .17 * u / w)))
    _cap(m, shade, [p[:2] for p in foot], z - 1., True)
    apex = (x + w * tilt, y, z + h)
    for j in range(n):
        for row, other, tone in ((foot, cut, shade), (cut, crest, rock)):
            a, b, c, e = row[j - 1], row[j], other[j], other[j - 1]
            m.polygon(tone, (a, b, c))
            m.polygon(shade if j % 3 == 0 else tone, (a, c, e))
        m.polygon(rock, (crest[j - 1], crest[j], apex))


def _ribbon(m, k, points, z, width):
    # A thin, continuous ribbon for foam, beaches, masonry and road markings.
    a = np.asarray(points, float)
    delta = np.diff(a, axis=0)
    normal = delta[:, ::-1] * V(1., -1.) / np.linalg.norm(delta, axis=1)[:, None]
    row = None
    for i, p in enumerate(a):
        u, v = normal[max(0, i - 1)], normal[min(i, len(normal) - 1)]
        side = (u + v) * (.5 * width / max(.6, 1. + u @ v))
        left, right = (*tuple(p - side), z), (*tuple(p + side), z)
        if row:
            m.polygon(k, (row[0], right, left, row[1]))
        row = (right, left)


def _wave(m, x, y, z, span, angle):
    with m.at(x, y, z, angle):
        _ribbon(m, FOAM, [(-span * .5, 0.), (-span * .25, 2.), (0., 0.),
                          (span * .25, 2.), (span * .5, 0.)], .32, 1.8)


def _dock(m, x, y, z, length, angle=0.):
    with m.at(x, y, z, angle):
        m.block(ROCK, 0., 0., -.3, 13., length, 3.4)
        for i in (-1., 1.):
            for j in (-1., 1.):
                m.pole(CHAR, i * 6.5, j * (length * .5 - 3.), -.35, 1.61, 7.5, 5)


def _lighthouse(m, x, y, z):
    with m.at(x, y, z):
        _loft(m, _oval(21, 21, 14, rough=0.),
              [(1.12, -.5, None), (1.05, 7., CHAR), (.89, 8., FOAM),
               (.805, 29., FOAM), (.72, 48., RED), (.63, 68., FOAM),
               (.55, 83., RED), (.9, 88., CHAR), (.9, 91., CHAR)], CHAR)
        m.pole(GOLD, 0., 0., 91., 10.9, 17., 10)
        for i in range(8):
            a = pi * i / 4.
            m.pole(CHAR, cos(a) * 10.7, sin(a) * 10.7, 91., 1.35, 17., 4)
        m.pole(RED, 0., 0., 108., 16.5, 8.3, 12, 4.)
        m.pole(GOLD, 0., 0., 116., 2.4, 6., 6, .8)
        for angle in (0., 90., 180., 270.):
            with m.at(0., 0., 0., angle):
                for v, elev, h in [(15.92, 36., 9.), (13.74, 58., 8.)]:
                    m.block(INK, 0., v, elev, 4.7, 2., h)
        m.block(INK, 0., -18., 7., 9., 3., 17.)
        m.block(ROCK, 0., -21., 0., 15., 8., 7.)


def harbor_isles():
    from districts import cottage, freighter
    m = _miniature("HarborIsles", 392., "Lighthouse, keeper's cottages and sailing channel")
    z = _base(m, [(-192, -30), (-166, -94), (-100, -136), (-25, -130), (46, -139),
                  (126, -108), (187, -60), (193, 25), (157, 104), (84, 129),
                  (10, 123), (-65, 140), (-144, 105), (-180, 62)])
    peak = _isle(m, -75., 36., z, 90., 72., 31., 2, 14.)
    _lighthouse(m, -87., 33., peak)
    cottage(m, -44., 43., peak, 26., 21., 15., FOAM, RED, 12.)
    for x, y, h in [(-114, 39, 34), (-108, 51, 25), (-69, 64, 28), (-53, 22, 20)]:
        _pine(m, x, y, peak, h)
    south = _isle(m, -52., -79., z, 64., 36., 17., 79, -9.)
    cottage(m, -44., -78., south, 27., 22., 17., FOAM, INK, -9.)
    _pine(m, -73., -79., south, 26.)
    _dock(m, 3., -66., z, 41., 79.)
    east = _isle(m, 111., 39., z, 56., 66., 27., 12, -19.)
    for x, y, h in [(87, 34, 38), (101, 15, 28), (113, 41, 46), (126, 23, 29), (103, 62, 20)]:
        _pine(m, x, y, east, h)
    _dock(m, 55., 6., z, 48., 78.)
    for i, (x, y, r) in enumerate([(146, -41, 13), (128, -55, 8), (-141, -38, 20), (-118, -52, 8)]):
        _crag(m, x, y, z, r, r * .8, r * 1.13, i)
    freighter(m, 65., -66., z - .5, 24., .395, True)
    freighter(m, 36., 69., z - .45, -76., .25, True)
    for x, y, l, a in [(33, -91, 38, -8), (93, -80, 27, 16), (-10, -28, 32, 12),
                        (-106, -18, 37, -15), (-7, 88, 29, 1), (54, 54, 20, 12)]:
        _wave(m, x, y, z, l, a)
    return m.finish()


def _arch_bridge(m, z):
    # Paired arched ribs, vertical suspenders and transverse bracing.
    deck = z + 6.
    for x in (-76., 76.):
        m.block(ROCK, x, 0., z - 4., 25., 37., 10.)
    m.block(CHAR, 0., 0., deck, 178., 28., 5.)
    for x in range(-80, 81, 16):
        m.pad(GOLD, x, 0., deck + 5.14, 8.5, 1.25)
    for side in (-1., 1.):
        y = side * 14.
        m.beam(CHAR, (88. * side, 0., deck + 2.77), (149. * side, 0., z - 2.), 27., 4.2)
        m.beam(GOLD, (89. * side, 0., deck + 5.), (148. * side, 0., z + .41), 1.3, .5)
        m.block(FOAM, 0., y, deck + 5., 178., 2.6, 4.)
        prev = None
        for j in range(-5, 6):
            x = j * 15.
            h = deck + 8. + 55. * (1. - (j / 5.) ** 2)
            if prev:
                m.beam(RED, prev, (x, y, h), 5.8, 6.)
            prev = (x, y, h)
            if abs(j) < 5:
                m.block(FOAM, x, y, deck + 8., 2.37, 2.37, h - deck - 8.)
            if side > 0 and abs(j) in (1, 3):
                m.block(RED, x, 0., h - 1.5, 4., 28., 3.)


def charles_bend():
    from districts import cottage, motor
    m = _miniature("CharlesBend", 384., "Meander, low green banks and twin red bowstring arches")
    z = _base(m, [(-192, -59), (-171, -123), (-112, -148), (93, -148), (145, -129),
                  (187, -74), (193, 57), (168, 113), (114, 148), (-106, 148),
                  (-156, 116), (-191, 67)])
    center = [(31, -142), (17, -112), (-21, -89), (-42, -61), (-34, -36),
              (-6, -14), (0, 0), (10, 16), (36, 41), (37, 73), (15, 94),
              (-25, 116), (-46, 142)]
    zbank = z + 18.
    for side in (-1, 1):
        edge = [(x + side * (37. + 3. * cos(i * 3.)), y) for i, (x, y) in enumerate(center)]
        bank = edge + [(91. * side, 142.), (136. * side, 111.), (165. * side, 70.),
                       (177. * side, -58.), (148. * side, -109.), (98. * side, -140.)]
        with m.at(106. * side, 0., z):
            _loft(m, [(x - 106. * side, y) for x, y in bank],
                  [(1., -.5, None), (.991, 4., GOLD), (.975, 10., ROCK), (.94, 18., GRASS)], GRASS)
        _ribbon(m, FOAM, [(x - side * 4.9, y) for x, y in edge], z + .52, 1.6)
    _arch_bridge(m, zbank)
    motor(m, -20., -6.5, zbank + 11.1, GOLD, .74)
    for x, y, w, d, h, seed in [(-97, 66, 58, 52, 29, 12), (109, -66, 53, 42, 24, 26)]:
        with m.at(x, y, zbank):
            _loft(m, _oval(w, d, 12, seed),
                  [(1., -.15, None), (.76, h * .63, GRASS), (.53, h, GRASS)], GRASS)
        for u, v, height in [(-14, 2, 35), (-4, -11, 27), (9, 9, 39), (14, -5, 23)]:
            _pine(m, x + u, y + v, zbank + h, height)
    cottage(m, -124., -65., zbank, 34., 28., 25., FOAM, RED, 17.)
    cottage(m, 92., 84., zbank, 39., 25., 26., FOAM, CHAR, -19.)
    for x, y, h in [(-140, -38, 29), (-99, -46, 26), (135, 66, 37), (123, 88, 29)]:
        _pine(m, x, y, zbank, h)
    for x, y, a in [(-21, -71, 73), (36, 56, 135), (4, -119, -29)]:
        _wave(m, x, y, z, 28., a)
    return m.finish()


def _derrick(m, x, y, z, angle):
    # Timber-and-brass quarry derrick with an open lattice mast.
    with m.at(x, y, z, angle):
        m.block(IRON, -5., 0., -21., 46., 34., 21.)
        m.block(CHAR, 0., 0., 0., 30., 29., 7.)
        for side in (-1., 1.):
            y0 = side * 9.
            m.beam(GOLD, (-9., y0, 6.), (0., y0, 91.), 5.)
            m.beam(GOLD, (9., y0, 6.), (0., y0, 91.), 5.)
            for i in range(5):
                a, b = 8.4 - i * 1.5, 8.4 - (i + 1) * 1.5
                m.beam(CHAR, ((-1) ** i * a, y0, 9. + i * 15.),
                       ((-1) ** (i + 1) * b, y0, 24. + i * 15.), 2.7)
            m.beam(GOLD, (4., y0, 10.), (99., y0 * .18, 63.), 5.)
            m.beam(CHAR, (0., y0, 88.), (99., y0 * .18, 64.), 1.7)
            m.beam(IRON, (-23., y0, 3.), (0., y0, 88.), 2.)
        m.block(GOLD, 0., 0., 87., 8., 24., 6.)
        m.block(RED, -17., 0., 6., 20., 25., 17.)
        m.block(CHAR, -17., 0., 23., 21., 26., 3.)
        m.block(CHAR, 98., 0., 12., 1.9, 1.9, 51.)
        m.block(ROCK, 98., 0., 3., 17., 16., 10.)


def quarry_ridge():
    m = _miniature("QuarryRidge", 378., "Flooded granite cut, stepped benches and working derrick")
    shape = [(-184, -51), (-141, -117), (-82, -124), (-22, -145), (55, -134),
             (154, -98), (190, -17), (173, 56), (123, 99), (58, 124),
             (-54, 119), (-136, 91), (-178, 34)]
    z = _base(m, shape, ROCK, IRON)
    # A single connected quarry lining. Step inward from the grassy shelf to
    # the water. The open southern notch lets a low camera see the pit.
    rings = []
    for scale, elevation, drop, material in [
        (.953, -.3, 0., ROCK), (.93, 16., 9., CHAR), (.90, 27., 16., ROCK),
        (.86, 44., 28., IRON), (.823, 48., 31., GRASS), (.695, 48., 31., GRASS),
        (.68, 37., 24., IRON), (.58, 37., 24., ROCK), (.568, 26., 17., CHAR),
        (.472, 26., 17., ROCK), (.45, 15., 10., IRON), (.35, 15., 10., ROCK),
        (.334, 3., 0., CHAR),
    ]:
        row = []
        for x, y in shape:
            f = max(0., min(1., (-y - 12.) / 86.))
            row.append((x * scale, y * scale - 22. * (1. - scale), z + elevation - drop * f))
        if rings:
            prev = rings[-1]
            for i in range(len(row)):
                m.polygon(material, [prev[i - 1], prev[i], row[i]])
                m.polygon(material, [prev[i - 1], row[i], row[i - 1]])
        rings.append(row)
    _cap(m, TEAL, [p[:2] for p in rings[-1]], z + 3.)
    _wave(m, 7., -18., z + 3., 34., 3.)
    for i, (x, y, w, d, h) in enumerate([
        (-125, 45, 35, 27, 76), (-87, 70, 41, 32, 105), (-48, 88, 39, 28, 113),
        (-14, 88, 24, 23, 88), (15, 80, 26, 22, 73), (123, 49, 29, 25, 68),
        (143, 10, 27, 29, 92), (143, -27, 19, 21, 57), (-138, 3, 18, 17, 52)]):
        _crag(m, x, y, z, w, d, h, i + 43, ROCK if i % 3 else IRON, CHAR)
    _derrick(m, 69., 68., z + 48., -129.)
    for j in range(5):
        a = -25. + j * 12.
        m.block(ROCK if j % 2 else IRON, a, -103. + 1.4 * j, z + 16., 11., 13., 9. + 3. * (j % 3), 5.)
    # Level loading pads tie all four wheels to the uneven quarry shelves.
    for x, y, angle, ledge in [(-123, -45, 66, 32.), (93, -59, -57, 20.5)]:
        with m.at(x, y, z + ledge, angle):
            m.block(IRON, 0., 0., -15., 39., 24., 15.)
            m.block(GOLD, 0., 0., 2., 33., 18., 7.)
            m.block(GOLD, 10., 0., 9., 11., 16., 10.)
            m.block(INK, 10., 0., 13., 11.3, 16.4, 4.5)
            m.block(GOLD, -7., 0., 8., 21., 19., 7.)
            m.block(IRON, -7., 0., 15., 17., 15., 1.6)
            for dx in (-10., 10.):
                m.rod(CHAR, m.w((dx, -10.4, 4.)), m.w((dx, 10.4, 4.)), 4.65, 7, 0.)
    return m.finish()


def _arch_rock(m, x, y, z, angle):
    from districts import clean, triangulate
    outline = clean([(-43, -.4), (-20, -.4), (-17, 26), (-10, 39), (3, 43), (15, 33),
                     (20, 16), (24, -.4), (42, -.4), (38, 41), (24, 62), (3, 71),
                     (-15, 69), (-36, 54)])
    with m.at(x, y, z, angle):
        front = [(u, -14., h) for u, h in outline]
        back = [(u, 14., h) for u, h in outline]
        for a, b, c in triangulate(outline):
            m.polygon(ROCK, [front[a], front[b], front[c]])
            m.polygon(ROCK, [back[c], back[b], back[a]])
        for i in range(len(front)):
            m.polygon(IRON, [front[i], front[i - 1], back[i - 1], back[i]])


def coastal_cape():
    from districts import cottage
    m = _miniature("CoastalCape", 398., "Wave-cut headland with shingle cottages and a sea arch")
    z = _base(m, [(-190, -56), (-151, -121), (-91, -140), (14, -128), (89, -142),
                  (147, -117), (198, -42), (188, 42), (153, 88), (83, 123),
                  (22, 139), (-99, 133), (-156, 99), (-194, 39)])
    cape = [(-165, 17), (-151, -53), (-124, -79), (-78, -62), (-59, -15), (-27, 2),
            (10, -11), (33, -2), (67, -15), (95, 7), (123, 14), (139, 45),
            (96, 71), (43, 68), (-8, 100), (-86, 113), (-135, 88)]
    with m.at(-32., 29., z):
        _loft(m, [(x + 32., y - 29.) for x, y in cape],
              [(1., -.6, None), (.99, 6., GOLD), (.95, 13., IRON), (.90, 42., ROCK),
               (.88, 49., IRON), (.83, 62., ROCK), (.78, 66., GRASS)], GRASS)
    for i, (x, y, w, h) in enumerate([(-137, -57, 19, 58), (-104, -55, 21, 51),
                                       (-82, -34, 15, 65), (-60, -9, 13, 55), (-9, 3, 15, 46),
                                       (12, -2, 20, 69), (45, 8, 21, 60), (78, 6, 19, 52),
                                       (104, 25, 22, 47), (151, 25, 15, 35), (155, -21, 10, 25)]):
        _crag(m, x, y, z, w, w * .87, h, 101 + i, ROCK, IRON)
    cottage(m, -77., 47., z + 66., 39., 30., 23., FOAM, RED, 13.)
    cottage(m, -28., 40., z + 66., 32., 27., 20., FOAM, CHAR, -12.)
    for x, y, h in [(-120, 37, 35), (-110, 11, 31), (-105, 52, 37), (-60, 65, 33),
                     (17, 34, 30), (36, 42, 26), (55, 30, 24)]:
        _pine(m, x, y, z + 66., h)
    _arch_rock(m, 71., -62., z, 14.)
    for i, (x, y, r) in enumerate([(28, -77, 14), (109, -50, 16), (122, -66, 9),
                                    (-36, -66, 14), (-14, -75, 10), (-23, -88, 8)]):
        _crag(m, x, y, z, r, r * .8, 1.87 * r, 82 + i)
    for j in range(2):
        _ribbon(m, FOAM, [(x, y - j * 8) for x, y in
                [(-72, -68), (-64, -54), (-52, -28), (-36, -19), (-13, -15),
                 (12, -23), (33, -20), (62, -23), (82, -17), (111, -6)]], z + .4, 2.8 - j)
    for x, y, l, a in [(-109, -99, 42, -9), (-80, -109, 34, -5), (-25, -109, 41, 10),
                        (44, -104, 36, 18), (79, -95, 36, 3), (121, -87, 34, 24),
                        (149, -53, 31, 62), (152, 56, 23, 73)]:
        _wave(m, x, y, z, l, a)
    return m.finish()


def _surface(m):
    """Height query on the authored triangles, frozen before placing props."""
    tris = np.concatenate([p for k, (p, _, _) in m.tris()])
    a = tris[:, 0]
    b = tris[:, 1] - a
    c = tris[:, 2] - a
    area = b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0]
    valid = area > 1.e-5
    a, b, c, area = a[valid], b[valid], c[valid], area[valid]

    def height(x, y):
        dx, dy = x - a[:, 0], y - a[:, 1]
        u = (dx * c[:, 1] - dy * c[:, 0]) / area
        v = (b[:, 0] * dy - b[:, 1] * dx) / area
        inside = (u >= -1.e-6) & (v >= -1.e-6) & (u + v <= 1.000001)
        if not np.any(inside):
            raise ValueError(f"Outside {m.name} at {(x, y)}")
        return float(np.max((a[:, 2] + u * b[:, 2] + v * c[:, 2])[inside]))

    return height


def _watchtower(m, x, y, z):
    with m.at(x, y, z, 18.):
        m.block(ROCK, 0., 0., -.8, 29., 29., 5.)
        m.block(ROCK, 0., 0., 4., 22., 22., 24.)
        for angle in range(0, 360, 90):
            with m.at(0., 0., 0., angle):
                m.panel(INK, 0., 11.15, 15., 6., 12.)
                m.block(FOAM, 11., 11., 4., 3., 3., 24.)
        m.block(CHAR, 0., 0., 28., 31., 31., 3.)
        m.block(INK, 0., 0., 31., 25., 25., 13.)
        for u in (-12.5, 12.5):
            for v in (-12.5, 12.5):
                m.block(FOAM, u, v, 31., 3., 3., 13.)
        with m.at(0., 0., 0., 45.):
            m.pole(RED, 0., 0., 44., 24., 10., 4, 2.)
        m.pole(FOAM, 0., 0., 53., 1., 15., 5)
        m.block(RED, 6., 0., 60., 12., 1.5, 7.)


def blue_hills():
    m = _miniature("BlueHills", 391., "Layered hill contours, pine groves, trail and lookout")
    z = _base(m, [(-192, -32), (-168, -91), (-129, -126), (-76, -129), (-19, -150),
                  (56, -129), (103, -131), (169, -80), (191, -17), (178, 63),
                  (136, 112), (54, 133), (-9, 128), (-78, 147), (-151, 110), (-187, 53)],
              GRASS, IRON)
    for x, y, w, d, h, seed in [(-45, 33, 114, 98, 81, 32), (-124, -30, 53, 67, 45, 19),
                                (83, 30, 86, 92, 63, 81), (38, -61, 83, 59, 36, 14)]:
        with m.at(x, y, z):
            _loft(m, _oval(w, d, 12, seed, .106),
                  [(1., -.5, None), (.81, h * .24, GRASS), (.79, h * .29, TEAL),
                   (.74, h * .29, GRASS), (.59, h * .57, GRASS), (.53, h * .57, GRASS),
                   (.39, h * .84, GRASS), (.37, h * .88, TEAL), (.28, h, GRASS)], GRASS)
    height = _surface(m)
    _watchtower(m, -45., 33., height(-45., 33.))
    path = [(-82., -110.), (-74., -72.), (-61., -58.), (-24., -42.), (-11., -31.),
            (-21., -22.), (-64., -16.), (-71., -10.), (-64., 1.), (-45., 14.)]
    stations = [(1. - t) * V(*a) + t * V(*b) for a, b in zip(path, path[1:])
                for t in np.linspace(0., 1., 16, endpoint=False)] + [V(*path[-1])]
    previous = None
    for i, station in enumerate(stations):
        dx, dy = stations[min(i + 1, len(stations) - 1)] - stations[max(i - 1, 0)]
        v = V(dy, -dx) * (2.35 / np.hypot(dx, dy))
        edges = [(x, y, height(x, y) + .72) for x, y in (station + v, station - v)]
        if previous:
            m.polygon(GOLD, [previous[0], edges[0], edges[1]])
            m.polygon(GOLD, [previous[0], edges[1], previous[1]])
        previous = edges
    groves = [(-145, 51), (-111, 68), (-85, 56), (-120, 22), (-97, 16), (-145, -32),
              (-129, -55), (-112, -34), (-37, -88), (-15, -65), (25, -68), (59, -75),
              (58, -41), (87, -50), (108, -85), (130, -23), (93, 23), (73, 45),
              (115, 55), (33, 77), (12, 37), (-9, 73), (-52, 90), (-63, 101)]
    for i, (x, y) in enumerate(groves):
        _pine(m, x, y, height(x, y) - 1., 27. + (i * 13) % 21)
    return m.finish()


def _parasol(m, x, y, z, phase):
    m.pole(CHAR, x, y, z, 1.25, 14., 5)
    ring = [(x + 9. * cos(i * pi / 4.), y + 9. * sin(i * pi / 4.), z + 12.) for i in range(8)]
    for j, p in enumerate(ring):
        m.polygon(FOAM if j % 2 else RED if phase else GOLD, (ring[j - 1], p, (x, y, z + 16.)))
        m.polygon(FOAM, (p, ring[j - 1], (x, y, z + 11.)))


def metro_delta():
    from districts import blockhouse, bridge, freighter, tower
    m = _miniature("MetroDelta", 418., "Bay skyline, beaches, sand spit, marina and crossing")
    z = _base(m, [(-204, -68), (-162, -121), (-95, -155), (-1, -146), (71, -160),
                  (143, -125), (192, -77), (206, -8), (191, 82), (142, 126),
                  (55, 154), (-72, 151), (-145, 123), (-196, 66)])
    upper = [(-183, 49), (-114, 45), (-45, 76), (14, 71), (55, 53), (92, 64),
             (130, 39), (143, -8), (171, -26), (183, 36), (159, 80), (126, 108),
             (61, 135), (-39, 130), (-124, 109)]
    city = [(-185, -51), (-163, -89), (-120, -112), (-93, -78), (-40, -74),
            (-24, -53), (6, -54), (1, -22), (26, -4), (17, 35), (-28, 40),
            (-53, 32), (-116, 13), (-182, 25)]
    spit = [(-56, -130), (23, -86), (70, -81), (92, -48), (123, -38),
            (143, -69), (100, -104), (69, -134), (45, -141), (-11, -129)]
    h = z + 10.
    m.land(city, z - .4, 10.4, ROCK, CHAR)
    m.land(upper, z - .4, 7.4, GOLD, ROCK)
    m.land(spit, z - .4, 6.4, GOLD, ROCK)
    m.land([(-133, 65), (-104, 62), (-45, 86), (15, 83), (65, 66), (91, 78),
            (123, 62), (143, 31), (151, 2), (164, 9), (149, 67), (112, 96),
            (53, 126), (-35, 119), (-113, 96)], z + 6.8, 3.2, GRASS, GRASS)
    m.land([(-4, -115), (26, -96), (70, -94), (100, -59), (121, -58),
            (119, -71), (81, -102), (56, -123), (29, -120)], z + 5.7, 3.3, GRASS, GRASS)
    for y in (-51., -6.):
        m.pad(CHAR, -91., y, h + .2, 162., 7.)
    for x in (-146., -94., -46.):
        m.pad(CHAR, x, -20., h + .13, 7., 65.)
        for j in range(4):
            m.pad(GOLD, x, -45. + j * 16., h + .31, .92, 7.)
    for x, y, w, d, height, style in [
        (-125, -27, 24, 27, 86, 1), (-70, -28, 29, 32, 131, 0),
        (-19, -27, 30, 29, 77, 3), (-69, 11, 25, 20, 96, 2),
        (-20, 16, 31, 28, 116, 1), (-122, 5, 22, 14, 51, 3)]:
        tower(m, x, y, h, w, d, height, style, True)
    for i, (x, y, w, d, height) in enumerate([
        (-164, -29, 18, 27, 47), (-166, 8, 18, 17, 38), (-135, -67, 24, 19, 36),
        (-106, -65, 23, 16, 51), (-78, -65, 22, 14, 40), (-49, -64, 21, 13, 25),
        (-95, 85, 24, 19, 31), (-64, 96, 25, 17, 37), (-31, 103, 26, 20, 25),
        (3, 99, 23, 20, 44), (31, 94, 20, 21, 27), (61, 88, 22, 19, 36)]):
        blockhouse(m, x, y, h, w, d, height, (FOAM, ROCK, TEAL)[i % 3], INK, 2, RED if i % 4 == 0 else CHAR, 0)
    m.block(ROCK, -144., 61., z + 5., 15., 25., 5.3)
    bridge(m, -145., 38., h + .22, 64., 10., 88., False)
    for i in range(4):
        m.block(ROCK, 29., -8. + i * 13., z - .2, 27., 6., 6.4)
        m.pole(FOAM, 41., -8. + i * 13., z + 5., 1.5, 4., 5)
    for i, (x, y) in enumerate([(144, 14), (156, -3), (104, 55), (41, -88), (71, -88), (113, -51)]):
        _parasol(m, x, y, z + (7. if i < 3 else 6.), i % 2)
    for x, y in [(115, 78), (132, 62), (145, 49), (23, -109), (43, -111), (68, -104)]:
        _pine(m, x, y, z + (10. if y > 0 else 9.), 21.)
    freighter(m, 87., 12., z - .1, 36., .298, True)
    freighter(m, 34., -46., z - .1, -33., .25)
    for x, y, a in [(66., 39., -16.), (111., -11., 32.), (58., -13., 9.), (11., -69., -9.)]:
        _wave(m, x, y, z, 26., a)
    return m.finish()


GENERATORS = {
    "HarborIsles": harbor_isles,
    "CharlesBend": charles_bend,
    "QuarryRidge": quarry_ridge,
    "CoastalCape": coastal_cape,
    "BlueHills": blue_hills,
    "MetroDelta": metro_delta,
}
