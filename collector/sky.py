# SPDX-License-Identifier: GPL-3.0-only
"""The Star Keeper. Original, transparent Scaleform offering sequence.

All art, curves, joints, colours and timing are authored here. The only
runtime payload is one vector timeline with no ActionScript, text, images,
sounds, input listeners or external references. Coordinates use a 720p stage.
"""
from math import cos, sin, hypot, pi, tau, atan2
from pathlib import Path
from random import Random
from struct import pack
from importlib.util import module_from_spec, spec_from_file_location

spec = spec_from_file_location('_sky_vectors', Path(__file__).resolve().parents[1] / 'tools/shutters.py')
sw = module_from_spec(spec)
spec.loader.exec_module(sw)
tag, u, bits, binary, rect = sw.tag, sw.u, sw.bits, sw.binary, sw.rect
disk, box, ellipse, star = sw.disk, sw.box, sw.ellipse, sw.flash
FPS = 60
END_FRAME = 253  # one-based index of the first blank frame after the gesture
DURATION = (END_FRAME - 1) / FPS
TAIL = FPS * 12

INK, NAVY, TEAL, JADE, AQUA = 0x112043, 0x162C56, 0x146376, 0x29AEAB, 0x91FFE4
VIOLET, LILAC, ICE, IVORY = 0x60549B, 0xA6A8E3, 0xC6EBFF, 0xFFF6D6
SUN, AMBER, COPPER, ROSE = 0xFFDF77, 0xFFA64A, 0xB95136, 0xED675D
UMBER, WARM, SKIN, GLOW = 0x632C4D, 0xB35449, 0xEE915E, 0xFFC888


def clamp(t):
    return max(0., min(1., t))


def ease(a, b, t):
    return sw.curve((t - a) / (b - a))


def hump(a, b, c, t):
    return ease(a, b, t) * ease(c, b, t)


def bez(start, *segments):
    """Line, quadratic and cubic Bezier segments with shared end points."""
    result = [start]
    for coords in segments:
        pts = [result[-1], *zip(coords[::2], coords[1::2])]
        assert len(coords) in (2, 4, 6)
        if len(pts) == 2:
            result.append(pts[-1])
            continue
        length = sum(hypot(x - u, y - v) for (x, y), (u, v) in zip(pts, pts[1:]))
        count = min(30, max(6, round(length ** .58)))
        for j in range(1, count + 1):
            a = j / count
            q = pts
            while len(q) > 1:
                q = [((1-a)*x+a*u, (1-a)*y+a*v) for (x, y), (u, v) in zip(q, q[1:])]
            result.append(q[0])
    if result[0] == result[-1]:
        result.pop()
    return result


def reflect(poly):
    return [(-x, y) for x, y in reversed(poly)]


def sides(poly):
    return poly, reflect(poly)


def orbit(rx, ry, radius=1.4, a=0., b=tau, n=120):
    arc = [a + (b-a)*i/n for i in range(n+1)]
    return ([(rx*cos(t), ry*sin(t)) for t in arc] +
            [((rx-radius)*cos(t), (ry-radius)*sin(t)) for t in arc[::-1]])


def point(x, y, dx, dy, roll, scale=1.):
    return x+scale*(cos(roll)*dx-sin(roll)*dy), y+scale*(sin(roll)*dx+cos(roll)*dy)


def transform(x, y, scale=1., angle=0., sy=None):
    # Independent horizontal / vertical scale in local coordinates.
    b = scale if sy is None else sy
    co, si = cos(angle)*65536, sin(angle)*65536
    sx, sy, r0, r1 = round(scale*co), round(b*co), round(scale*si), round(-b*si)
    m, n = sw.width(sx, sy), sw.width(r0, r1)
    dx, dy = round(x*20), round(y*20)
    k = sw.width(dx, dy)
    return binary('1'+bits(5, m)+bits(m, sx)+bits(m, sy)+
                  '1'+bits(5, n)+bits(n, r0)+bits(n, r1)+
                  bits(5, k)+bits(k, dx)+bits(k, dy))


def place(lane, item):
    key, x, y, scale, angle, opacity, sy = item
    a = max(0, min(256, round(256*opacity)))
    data = u(lane) + u(key) + transform(x, y, scale, angle, sy)
    if a < 256:
        # PlaceObject2, HasColorTransform. RGB is untouched.
        return tag(26, b'\x0e' + data + binary('011010'+bits(10, 256)*3+bits(10, a)))
    return tag(26, b'\x06' + data)


def rgba(color, opacity):
    return color.to_bytes(3, 'big')+bytes([round(opacity*255)])


def ramp(x, y, length, stops, *, height=None, angle=pi/2):
    """Vertical by default. With height, use an elliptical radial falloff."""
    radial = height is not None
    if radial:
        angle = 0.
    assert 2 <= len(stops) <= 8
    # Flash gradients span -16384..16384 twips before their transform.
    sx = length * (2 if radial else 1) / 1638.4
    sy = height*2/1638.4 if radial else sx
    return ((b'\x12' if radial else b'\x10') + transform(x, y, sx, angle, sy) +
            bytes([len(stops)]) + b''.join(bytes([p])+rgba(c, a) for p, c, a in stops))


class Stack:
    def __init__(self, stage):
        self.stage = stage
        self.draws = []

    def add(self, key, x=0., y=0., scale=1., angle=0., alpha=1., sy=None):
        if scale > .0001 and alpha > .001:
            self.draws.append((key, x, y, scale, angle, alpha, sy))
        return self

    def paint(self, color, *rings, alpha=1.):
        # Shape3 with an RGBA or gradient fill and only straight edges.
        key = len(self.stage)+1
        data = sw.shape(key, 0 if isinstance(color, bytes) else color, rings, round(255*alpha))
        if isinstance(color, bytes):
            assert alpha == 1.
            raw = data[6:] if data[0]&63 == 63 else data[2:]
            n = (raw[2] >> 3)
            i = 2 + (n*4+5+7)//8
            assert raw[i:i+2] == b'\x01\x00'
            data = tag(32, raw[:i+1]+color+raw[i+6:])
        self.stage.append(data)
        return self.add(key)

    def finish(self):
        key = len(self.stage)+1
        self.stage.append(tag(39, u(key)+u(1)+self.encode()+tag(1)+tag(0)))
        return key

    def encode(self):
        return b''.join(place(i+1, draw) for i, draw in enumerate(self.draws))


def vignette(stage):
    sky = Stack(stage)
    sky.paint(ramp(640, 365, 770, [(0, 0x080F29, .99), (84, 0x192C60, .98),
              (167, 0x343473, .97), (218, 0x65529A, .95), (255, 0x26617B, .88)]),
              box(-1000, -600, 3120, 2000))
    sky.paint(ramp(620, 312, 810, [(0, 0x17B2BF, .72), (80, 0x257EAE, .65),
              (169, 0x185478, .16), (255, NAVY, 0)], height=585), box(-260, -345, 1760, 1290))
    sky.paint(ramp(595, 355, 920, [(0, 0x060F29, 0), (135, 0x080F28, 0),
              (219, 0x070823, .42), (255, 0x040A21, .82)], height=554), box(-400, -243, 1950, 1210))
    return sky.finish()


def nebula(stage):
    stack = Stack(stage)
    rng = Random(314159)
    for i in range(25):
        x = i*87-940
        y = sin(x/174)*53 + rng.uniform(-89, 89)
        w = rng.uniform(95, 283)
        h = rng.uniform(83, 205)
        color = (0x5DD5FB, 0xAB9DEB, 0xE68AD8, 0x767DE5, 0x649ED9)[i%5]
        stack.paint(ramp(x, y, w, [(0,color,.19), (171,color,.048), (255,color,0)],
                            height=h), ellipse(x,y,w,h,42))
    return stack.finish()


def dust(stage, seed, count, size):
    rng = Random(seed)
    stack = Stack(stage)
    for j, tone in enumerate((IVORY, 0xABDBFF, 0xF8D1FD, AQUA, 0x9AA4F4)):
        dots = []
        for _ in range(count):
            x, y = rng.uniform(-110, 1380), rng.uniform(-980, 940)
            r = rng.uniform(.52, 1.46)*size
            dots.append(disk(x, y, r, 7))
        stack.paint(tone, *dots, alpha=.8-.12*j)
    return stack.finish()


def constellation(stage):
    # The dipping spoon and a paper kite, with tiny connecting brass rods.
    art = Stack(stage)
    for vertices, links in (
            ([(76, 290), (163, 259), (236, 274), (277, 325), (234, 404),
              (132, 392), (166, 312), (188, 587), (277, 532)],
             [0, 1, 2, 3, 4, 5, 6, 3]),
            ([(1022, 133), (1114, 225), (1152, 184), (1206, 244), (1154, 327),
              (1088, 301), (1041, 363), (1091, 464), (1191, 515)],
             [0, 1, 2, 3, 1, 5, 4, 3]),
            ([(164, 95), (191, 127), (267, 99), (322, 149), (389, 122)],
             [0, 1, 2, 3, 4])):
        for i, j in zip(links, links[1:]):
            art.paint(0x79CCFF, sw.stroke(vertices[i], vertices[j], .8), alpha=.35)
        for i, (x, y) in enumerate(vertices):
            art.paint(ICE, disk(x, y, 3.6 if i % 3 == 2 else 2.4, 14))
            if i % 3 == 2:
                art.paint(AQUA, [(u+x, v+y) for u, v in orbit(8, 8, 1.1, n=32)], alpha=.66)
    return art.finish()


def sparkle(stage, tint):
    s = Stack(stage)
    s.paint(ramp(0, 0, 27, [(0, tint, .79), (100,tint,.29), (255,tint,0)],
                 height=27), disk(0,0,27,28))
    s.paint(tint, star(0, 0, 14))
    s.paint(IVORY, star(0, 0, 7))
    return s.finish()


def halo(stage):
    h = Stack(stage)
    h.paint(ramp(0, 0, 395, [(0, AQUA, .22), (123, 0x5BD8DE, .31),
            (180, 0x81F4EC, .16), (196, AQUA, .29), (208, AQUA, .08),
            (255, AQUA, 0)], height=395), disk(0,0,395,124))
    h.paint(AQUA, orbit(304,304,1.6), orbit(297,297,3.2), alpha=.49)
    h.paint(SUN, orbit(281,281,1.2), alpha=.74)
    strokes, highlights = [], []
    for n in range(96):
        t = n*tau/96
        a = 272 if n%4 else 258
        by = 277 if n%4 else 281
        strokes.append(sw.stroke((a*cos(t),a*sin(t)),(by*cos(t),by*sin(t)),1.15))
        if not n % 8:
            highlights.append(star(302*cos(t), 302*sin(t), 9))
    h.paint(IVORY, *strokes, alpha=.61)
    h.paint(IVORY, *highlights)
    return h.finish()


def ray(stage):
    s = Stack(stage)
    s.paint(ramp(0, -193, 292, [(0,AQUA,0), (171,ICE,.11), (255,AQUA,0)]),
            [(-22,-341), (23,-341), (3,-45), (-3,-45)])
    return s.finish()


def clouds(stage, rear):
    """Continuous scalloped silhouettes at two depths, glowing from above."""
    pool = Stack(stage)
    rng = Random(364+rear)
    ridges = []
    x = -880.
    def h(x):
        return .00022*x*x-5+12*sin(x/171+.8)
    y = h(x)
    wave = [(x,y)]
    while x < 880:
        span = rng.uniform(79, 163)
        rise = span*rng.uniform(.29,.51)
        ny = h(x+span)+rng.uniform(-9,9)
        curve = bez((x, y), (x+span*.2,y-rise, x+span*.8,ny-rise, x+span,ny))
        ridges.append(curve)
        wave.extend(curve[1:])
        x,y = x+span,ny
    bank = wave+[(x,490),(-880,490)]
    high = 0x94F6ED if rear else 0x988BE0
    low = 0x3669A0 if rear else 0x303578
    pool.paint(ramp(0,37,271,[(0, high,.61), (146, low,.95), (255,NAVY,.57)]),bank)
    for i,curve in enumerate(ridges):
        # The scallop picks up reflected light along its upper edge.
        thick = 2.4 if rear else 1.9
        stripe = [(x,y+thick*sin(pi*k/(len(curve)-1))) for k,(x,y) in enumerate(curve)]
        pool.paint(AQUA if rear else ICE, curve + stripe[::-1], alpha=.38)
    return pool.finish()


def veil(stage):
    """Soft forward scattering, strongest at the feet of the apparition."""
    v = Stack(stage)
    v.paint(ramp(0,17,790,[(0, AQUA,.07),(171,AQUA,.03),
             (214,TEAL,.018),(255,TEAL,0)],height=431),ellipse(0,17,790,431,78))
    v.paint(ramp(0,245,655,[(0, 0x5166BD,.43),(166,0x787DD3,.18),
             (255,VIOLET,0)],height=156),ellipse(0,245,655,156,78))
    return v.finish()


def mantle(stage):
    """High-backed astronomer's coat. Origin at the base of the neck."""
    c = Stack(stage)
    outer = bez((-261, 192), (-252,95,-231,61,-140,30), (-163,-6,-156,-61),
                (-89,-86,87,-91,161,-62), (165,-27,149,33),
                (232,58,259,98,271,200), (168,241,-149,248,-261,192))
    c.paint(AQUA, sw.outline(outer,5.6), alpha=.88)
    c.paint(INK, outer)
    c.paint(VIOLET, bez((-150,-58), (-54,-86,62,-80,153,-57),
              (149,-22,130,38), (6,96), (-134,28), (-148,-9,-150,-58)))
    c.paint(0x362B65, bez((-141,-50), (-42,-71,50,-70,144,-50), (127,14),
                          (-4,121),(-138,1)))
    coat = bez((-252,184), (-239,78,-211,64,-128,35), (-70,76,46,72,136,35),
               (198,49,244,82,259,186), (185,247,-184,242,-252,184))
    c.paint(ramp(0,127,225,[(0,JADE,1), (116, TEAL,1), (255,NAVY,1)]),coat)
    c.paint(INK, bez((-108,49), (95,44), (62,227), (-91,226)))
    c.paint(NAVY, bez((-106,33), (-100,87,22,171,31,188),
               (89,70,98,46), (155,58), (139,210), (-153,211), (-140,47)))
    for sign in (-1, 1):
        side = lambda p: reflect(p) if sign < 0 else p
        c.paint(INK, side(bez((40,161), (94,124,135,61,148,-8), (176,45),
                              (129,119,56,175), (35,196))))
        c.paint(AMBER, side(bez((38,160), (96,109,125,47,148,-28),
                                (167,40), (127,106,38,175))))
        c.paint(SUN, side(bez((39,161), (105,96,134,36,148,-28),
                              (154,-1), (131,79,39,171))))
        c.paint(JADE, side(bez((162,59), (200,70,218,86,227,122),
                             (195,102,176,103,144,103))))
        c.paint(AQUA, side(bez((167,53), (202,63,230,85,238,125),
                            (220,94,202,77,161,67))))
        c.paint(INK, side(bez((156,87), (144,134,158,185), (187,210),
                             (150,155,161,83))))
        for x, y, radius in ((90,157,8), (136,142,3), (191,124,6), (176,86,4)):
            c.paint(AQUA, star(sign*x, y, radius),alpha=.96)
        for j in range(6):
            c.paint(SUN, disk(sign*(44+j*18), 179-j*(8+j*.82), 2.3, 10))
    c.paint(AMBER, orbit_shift(0,177,41,41,5))
    c.paint(COPPER, disk(0,177,34))
    c.paint(SUN, disk(0,177,29))
    c.paint(NAVY, disk(0,177,25))
    c.paint(IVORY, star(0,177,17))
    return c.finish()


def orbit_shift(x,y,w,h,line):
    return [(x+a,y+b) for a,b in orbit(w,h,line,n=64)]


def whiskers(stage):
    """The long lock of the beard swings independently during the nod."""
    w = Stack(stage)
    form = bez((-118,-19), (-137,42,-117,105,-77,113), (-80,99),
               (-44,158,47,170,99,130), (66,132,49,111), (110,105,127,39,115,-16),
               (56,-14,0,14,-64,-10))
    w.paint(INK,sw.outline(form,6.5))
    w.paint(ramp(0,55,183,[(0,0x76A0D4,1),(112,LILAC,1),(215,ICE,1),(255,AQUA,1)]), form)
    w.paint(0x6376B4, bez((-113,-16), (-86,21,-49,33,-9,34),
                        (50,28,84,11,111,-16), (103,66,83,84,51,99),
                        (50,82), (25,131,-23,140,-63,90), (-59,109),
                        (-112,77,-116,16,-113,-16)))
    w.paint(ICE, bez((-95,-14), (-96,57,-54,65,-56,77),(-70,75,-88,63),
                   (-73,101,-26,142,6,134),(-24,119,-32,99),
                   (5,136,45,134,64,133), (36,112,23,82),
                   (48,104,60,95,61,72), (84,70,100,0,95,-8)))
    w.paint(IVORY, bez((-61,35), (-55,69,-20,78,-28,64),(-47,48,-61,35)))
    w.paint(IVORY, bez((12,67), (43,72,69,53,75,30), (35,63,-1,43,-19,63),
                       (-40,94,2,119,26,111), (-3,95,-13,75,12,67)))
    w.paint(LILAC, bez((17,80), (35,111,58,124,74,130), (40,130,17,119,17,80)))
    return w.finish()


def head(stage):
    h = Stack(stage)
    # Silver swept side tufts. A slight asymmetry follows the cocked brim.
    side_lock = bez((76,-86), (138,-92,147,-32,136,-13), (143,-14,156,-23),
                    (159,19,147,41,128,45), (141,46,157,42),
                    (148,86,106,105,83,87), (79,26,73,0,76,-86))
    for p in sides(side_lock):
        h.paint(AQUA,sw.outline(p,8))
        h.paint(INK,sw.outline(p,5))
        h.paint(LILAC,p)
    h.paint(ICE,*sides(bez((88,-60), (116,-65,137,-38,125,-5),
                        (143,2,146,-6),(140,41,103,16,102,41),
                        (129,57,143,53),(132,75,115,80,100,82))))
    h.paint(IVORY,*sides(bez((89,22),(103,56,132,64,144,55),(133,75,123,72,97,78))))
    for x in (-111,111):
        h.paint(UMBER,ellipse(x,35,28,35,38))
        h.paint(SKIN,ellipse(x,35,22,29,38))
        h.paint(WARM,ellipse(x,38,14,19,36))
        h.paint(GLOW,ellipse(x,55,13,10,22))
        h.paint(SUN, disk(x,67,8))
        h.paint(AMBER, orbit_shift(x,67,9,9,3))
        h.paint(IVORY, star(x-2,64,3))
    mask = bez((-104,-43), (-94,-121,69,-114,99,-50),
               (111,-32,106,0,105,19), (134,57,98,88,73,108),
               (56,136,-53,146,-79,107), (-119,71,-120,56,-106,21),
               (-106,-1,-112,-22,-104,-43))
    h.paint(INK, sw.outline(mask,5))
    h.paint(ramp(0,2,194,[(0,UMBER,1),(91,WARM,1),(171,SKIN,1),(255,WARM,1)]), mask)
    h.paint(ramp(-20,11,128,[(0,GLOW,1),(183,SKIN,1),(255,SKIN,.04)],height=125),
            ellipse(-3,1,102,96,72))
    # Laugh lines on the upper cheeks and temples.
    for sign in (-1,1):
        x = 73*sign
        h.paint(ROSE,ellipse(x,50,25,15,30),alpha=.76)
        for i in range(2):
            h.paint(GLOW,sw.stroke((x-10*sign+i*10*sign,49),
                                    (x-7*sign+i*10*sign,44),1.95))
        h.paint(WARM, bez((40*sign,-41),(25*sign,-36,16*sign,-42),
                            (41*sign,-46)))
    # Smile with a narrow warm outline, upper teeth and tongue.
    h.paint(UMBER,bez((-54,71), (-37,88,-38,130,1,129),
                 (38,129,47,93,54,72), (21,60,-12,55,-54,71)))
    h.paint(IVORY,bez((-46,80), (-15,82,23,81,46,78),
                   (28,108,-28,104,-46,80)))
    h.paint(ROSE,bez((-23,117),(-14,103,12,104,25,115),
                     (14,127,-9,128,-23,117)))
    h.paint(0xFFAD91,bez((-13,115),(-7,111,6,111,9,117),(-7,115)))
    return h.finish()


def mustache(stage):
    h=Stack(stage)
    plume=bez((-7,20),(-13,7,-14,-17,6,-20),(37,-28,71,7,95,-13),
              (110,-24,116,-36), (119,-6,102,35,69,36), (73,42,83,41),
              (59,61,22,38,4,19))
    for s in (-1,1):
        side = lambda p: reflect(p) if s<0 else p
        h.paint(UMBER, side(sw.outline(plume,4)))
        h.paint(LILAC, side(plume))
        h.paint(ICE,side(bez((0,5),(-3,-30,28,-29,61,-5),(89,6,103,-4,115,-29),
                      (113,10,89,29,59,20),(74,31,80,29),
                      (59,46,37,30,14,16))))
        h.paint(IVORY,side(bez((5,-3),(13,-31,44,-14,62,-6),(87,4,98,3,109,-12),
                        (94,17,68,17,45,9),(26,3,16,-7,5,-3))))
    # V-shaped parting joins the two plumes beneath the nose.
    h.paint(ICE,bez((-16,-6),(15,-8),(17,13),(7,12,0,21),(-4,10,-14,9)))
    h.paint(LILAC,bez((-11,4),(0,14,12,3),(10,16,0,21),(-5,13,-11,4)))
    h.paint(UMBER,bez((-32,-13),(-29,-39,-18,-47,0,-46),(16,-47,30,-39,32,-14),
                       (27,8,-26,11,-32,-13)))
    h.paint(ROSE,ellipse(0,-21,28,22,42))
    h.paint(GLOW,ellipse(-6,-28,19,12,38))
    h.paint(IVORY,ellipse(-12,-31,7,4,24))
    h.paint(WARM,*sides(bez((12,-6),(13,-13,21,-17,26,-12),(25,-9,18,-6,12,-6))))
    return h.finish()


def eye(stage):
    e=Stack(stage)
    e.paint(UMBER,ellipse(0,0,26,23,50))
    e.paint(IVORY,ellipse(0,1,23,19,50))
    e.paint(TEAL,disk(0,3,16,42))
    e.paint(INK,disk(0,3,14,42))
    e.paint(IVORY,disk(-5,-1,5.5,26),disk(6,6,2.5,14))
    return e.finish()


def squint(stage):
    e = Stack(stage)
    e.paint(WARM, bez((-25,13),(-27,5,-22,-14,1,-13),
                       (18,-13,28,-1,25,13), (16,3,-19,6,-25,13)))
    e.paint(UMBER, bez((-24,9),(-23,-13,18,-24,25,8),
                       (27,14,20,15,16,9), (4,-5,-9,-2,-17,10),
                       (-20,15,-24,15,-24,9)))
    e.paint(GLOW, bez((-18,16),(-8,5,8,6,18,15),(6,11,-6,11,-18,16)))
    return e.finish()


def glasses(stage):
    g=Stack(stage)
    # Blue-tinted articulated brass spectacles with a high arched bridge.
    g.paint(UMBER, bez((-23,-1),(-16,-23,14,-23,23,-1),(20,4),
                         (11,-12,-11,-12,-20,4)))
    g.paint(SUN, bez((-21,-3),(-15,-20,14,-20,22,-3),(20,1),
                      (11,-16,-12,-16,-20,1)))
    for x in (-54,54):
        g.paint(INK, orbit_shift(x,1,40,39,7))
        g.paint(SUN, orbit_shift(x,0,39,38,4))
        g.paint(ICE, disk(x,0,34), alpha=.12)
        g.paint(IVORY, bez((x-30,-1),(x-30,-21,x-22,-27,x-11,-28),
                          (x-20,-19,x-26,-13,x-30,-1)),alpha=.8)
        g.paint(IVORY,sw.stroke((x+19,24),(x+26,17),2.3),alpha=.68)
        g.paint(AMBER, disk(x*1.72,1,6,20))
    return g.finish()


def brow(stage):
    b=Stack(stage)
    arch=bez((-33,4),(-42,-14,-12,-24,7,-18),
                (21,-16,27,-17,29,-23), (37,-17,36,-9,30,-4),
                (37,-5,40,-8),(35,10,16,13,-1,7),
                (-19,0,-26,18,-33,4))
    b.paint(UMBER,sw.outline(arch,3.8))
    b.paint(ICE,arch)
    b.paint(IVORY,bez((-29,-3),(-20,-22,13,-7,29,-18),
                      (22,-8,14,-5,6,-7),(-7,-9,-15,-11,-29,-3)))
    return b.finish()


def cap(stage):
    """A tilted observatory dome, exposed brass ribs and a spinning orrery."""
    c = Stack(stage)
    dome = bez((-123,0),(-121,-176,117,-171,124,0),
               (99,28,-107,34,-123,0))
    c.paint(AQUA,sw.outline(dome,8))
    c.paint(INK,sw.outline(dome,5))
    c.paint(ramp(-35,-90,174,[(0,JADE,1),(119,TEAL,1),(234,NAVY,1),
                             (255,INK,1)],height=161),dome)
    c.paint(0x228997,bez((-115,-22),(-113,-57,-94,-100,-47,-114),
                          (-77,-90,-88,-42,-89,-20)))
    c.paint(AQUA,bez((-86,-79),(-72,-97,-49,-112,-20,-116),
                      (-48,-104,-60,-91,-75,-71)),alpha=.83)
    for sign in (-1,1):
        c.paint(SUN, bez((sign*7,-126),(sign*48,-103,sign*75,-60,sign*75,-9),
                         (sign*69,-9),(sign*67,-62,sign*44,-96,sign*7,-126)))
    c.paint(AMBER,box(-2,-118,4,103))
    for i,(x,y) in enumerate(((37,-50),(-40,-52),(82,-64),(-92,-44),(-16,-98),
                              (20,-88),(-22,-33),(102,-32))):
        c.paint(IVORY,star(x,y,(5,8,6,3)[i%4]))
    c.paint(INK, sw.rounded(-13,-143,26,22,8))
    c.paint(SUN, sw.rounded(-9,-139,18,15,7))
    # Sweeping, curved brass brim.
    brim=bez((-137,-19), (-95,-1,95,-1,137,-19), (155,7,145,32,117,28),
             (77,36,-77,36,-117,28),(-145,32,-155,7,-137,-19))
    c.paint(INK,sw.outline(brim,5))
    c.paint(ramp(0,8,56,[(0,IVORY,1),(78,SUN,1),(144,AMBER,1),(255,COPPER,1)]),brim)
    c.paint(INK,bez((-127,-4),(-64,9,63,9,128,-4),
                (124,15),(91,26,-94,25,-124,15)))
    c.paint(VIOLET,bez((-124,-1),(-63,10,63,10,125,-1),
                (120,8),(68,17,-70,18,-120,9)))
    for i in (-5,-4,-3,-2,2,3,4,5):
        c.paint(SUN,disk(i*22,13-(i*i)*.3,3.2,20))
    c.paint(INK,disk(0,8,38))
    c.paint(AMBER,disk(0,8,34))
    c.paint(IVORY,orbit_shift(0,8,34,34,3.6))
    c.paint(TEAL,disk(0,8,27))
    c.paint(INK,disk(0,8,22))
    c.paint(AQUA,star(0,8,17))
    c.paint(IVORY,disk(0,8,4.5,20))
    return c.finish()


def band(stage,front):
    r=Stack(stage)
    a,b=(0.,pi) if front else (pi,tau)
    r.paint(INK,orbit(184,44,10,a,b))
    r.paint(AMBER,orbit(182,42,6,a,b))
    r.paint(IVORY,orbit(182,42,2.4,a,b))
    return r.finish()


def planet(stage):
    p=Stack(stage)
    p.paint(INK,disk(0,0,20))
    p.paint(ramp(-7,-9,27,[(0,IVORY,1),(87,SUN,1),(177,AMBER,1),
                                  (255,COPPER,1)],height=27),disk(0,0,16))
    p.paint(IVORY,ellipse(-6,-7,4.5,3.8))
    return p.finish()


def sleeve(stage):
    """Elbow to wrist. The control point follows the animated forearm."""
    s=Stack(stage)
    path=bez((-68,7),(-79,-51,-12,-64,13,-63),
             (128,-43), (138,52), (6,67),(-33,69,-64,50,-68,7))
    s.paint(AQUA,sw.outline(path,7))
    s.paint(INK,sw.outline(path,4))
    s.paint(ramp(0,0,127,[(0,AQUA,1),(56,JADE,1),(137,TEAL,1),(255,NAVY,1)]),path)
    s.paint(NAVY,bez((-13,-55),(29,-38,42,-25,45,12), (49,-44)))
    s.paint(INK,bez((34,39),(32,-4,97,-38),(60,-19,34,60)))
    s.paint(SUN,star(5,-5,15))
    s.paint(AQUA,star(-32,7,7))
    return s.finish()


def cuff(stage):
    s=Stack(stage)
    s.paint(INK,sw.rounded(-26,-61,55,122,14))
    s.paint(AMBER,sw.rounded(-21,-57,45,113,13))
    s.paint(ramp(0,0,107,[(0,ROSE,1),(114,0xCF504B,1),(255,UMBER,1)]),
                  sw.rounded(-15,-56,31,112,7))
    s.paint(IVORY,sw.rounded(-21,-45,5,58,2))
    s.paint(SUN,disk(1,2,13,24))
    s.paint(COPPER,disk(1,2,9.2,24))
    s.paint(IVORY,star(1,2,6))
    return s.finish()


def palm(stage):
    # Left palm faces the observer. The four flexed fingertips curl inward
    # from screen right. The thumb pad runs along the thenar eminence.
    p=Stack(stage)
    form = bez((-73,56),(-98,24,-85,3,-86,-13),
               (-86,-49,-65,-71,-38,-88), (3,-83,58,-75,77,-49),
               (92,-28,81,37,67,54),(61,77,51,81,16,86),
               (-3,91,-35,90,-48,86),(-72,94),(-90,66))
    p.paint(AQUA,sw.outline(form,8))
    p.paint(INK,sw.outline(form,5))
    p.paint(ramp(-65,-30,163,[(0,GLOW,1),(108,SKIN,1),(216,WARM,1),(255,UMBER,1)],height=142),form)
    p.paint(WARM,bez((-76,-23),(-86,56,-33,53,-27,76),
                      (-54,88,-79,69,-81,34)))
    p.paint(UMBER,bez((43,-69),(-8,-58,-29,-18,-15,21),
                       (-2,49,40,60,26,84),(60,83,71,47,70,-19)))
    p.paint(GLOW,bez((-67,-38),(-75,-25,-65,5,-56,14),(-62,-11,-53,-37)))
    return p.finish()


def thumb_base(stage):
    p=Stack(stage)
    path=bez((-25,16),(-32,-11,-29,-39,-22,-63),(23,-63),
             (24,-46,41,-18,29,-2),(15,12,-11,22,-25,16))
    # Open ends tuck into the palm and distal joint. Only the side edges
    # carry an ink outline so there is no dark seam across the knuckle.
    ink = bez((-29,17),(-37,-12,-35,-39,-26,-63),(27,-63),
              (31,-42,45,-16,34,-2),(17,8,-13,17,-29,17))
    p.paint(INK,ink)
    p.paint(ramp(0,-21,60,[(0,GLOW,1),(118,SKIN,1),(255,WARM,1)],angle=0),path)
    p.paint(IVORY,bez((-24,10),(-27,-6,-28,-28,-18,-57),(-21,7)),alpha=.61)
    return p.finish()


def thumb_tip(stage):
    p=Stack(stage)
    path=bez((-23,5),(-28,-24,-19,-58,-3,-64),
             (15,-68,25,-56,24,-39),(22,-19,26,4),
             (12,8,-14,8,-23,5))
    p.paint(AQUA,sw.outline(path,6.6))
    p.paint(INK,sw.outline(path,4.6))
    p.paint(ramp(-9,-39,55,[(0,GLOW,1),(121,SKIN,1),(255,WARM,1)],height=52),path)
    p.paint(0xFFD399,bez((-18,-29),(-16,-52,-6,-60,3,-60),
                         (14,-59,16,-49,14,-38), (11,-29,-6,-26,-18,-29)))
    p.paint(IVORY,bez((-14,-33),(-10,-54,-3,-56,3,-55),
                       (-3,-51,-7,-46,-8,-35)))
    return p.finish()


def thumb_mount(stage):
    p=Stack(stage)
    p.paint(ramp(-2,6,35,[(0,SKIN,1),(143,SKIN,.96),(255,SKIN,0)],height=35),
                ellipse(-2,6,35,35,42))
    p.paint(WARM,bez((30,-22),(19,-22,9,-15,5,-7),(16,-15,20,-16,28,-16)))
    p.paint(WARM,bez((-18,-56),(-10,-63,4,-64,10,-60),
                      (3,-59,-6,-61,-18,-56)),alpha=.76)
    p.paint(WARM,bez((-14,-49),(-8,-53,3,-55,8,-52),
                      (2,-51,-6,-51,-14,-49)),alpha=.72)
    return p.finish()


def folded(stage):
    p=Stack(stage)
    path=bez((-48,-10),(-44,-22,-26,-24,-6,-25),(36,-23,48,-20,48,-1),
             (52,16,40,21,22,21),(-6,19,-16,17,-27,14),(-45,12,-52,3,-48,-10))
    p.paint(UMBER,sw.outline(path,4.7))
    p.paint(ramp(0,-3,44,[(0,GLOW,1),(87,SKIN,1),(218,WARM,1),(255,0x8D3949,1)]),path)
    p.paint(0xFFCAA1,bez((-41,-9),(-34,-16,-25,-16,-15,-14),
                          (-12,-5,-15,5),(-26,7,-46,4,-41,-9)))
    p.paint(IVORY,bez((-39,-10),(-32,-15,-23,-14,-18,-13),
                       (-18,-10),(-31,-10,-39,-8)),alpha=.75)
    p.paint(WARM,bez((11,-19),(9,-10,8,0,15,6),(13,-9,15,-18)))
    p.paint(GLOW,bez((15,-16),(24,-21,38,-16,42,-10),(41,-8),(28,-14,20,-10)))
    return p.finish()


def coin(stage):
    p=Stack(stage)
    p.paint(INK,disk(0,0,62))
    p.paint(COPPER,disk(0,0,57))
    p.paint(ramp(0,-4,104,[(0,IVORY,1),(62,SUN,1),(148,AMBER,1),(225,SUN,1),(255,AMBER,1)],
                angle=1.06),disk(0,-4,54))
    p.paint(IVORY,orbit_shift(0,-4,53,53,2.1))
    p.paint(COPPER,orbit_shift(0,-4,44,44,4.4))
    p.paint(SUN,disk(0,-5,39))
    for n in range(16):
        a=tau*n/16
        p.paint(0xD97A39,disk(48*cos(a),48*sin(a)-4,2,12))
    p.paint(AMBER,orbit_shift(0,-4,35,35,1.3))
    p.paint(0xA74539,star(0,-2,31))
    p.paint(IVORY,star(0,-7,28))
    p.paint(SUN,star(0,-8,20))
    p.paint(AMBER,disk(0,-8,8,22))
    return p.finish()


def comet(stage):
    c=Stack(stage)
    c.paint(ramp(-117,0,235,[(0,ICE,0),(182,AQUA,.46),(255,IVORY,.95)],angle=0),
            [(-243,-.7),(0,-4),(0,4)])
    c.paint(IVORY,star(0,0,10))
    return c.finish()


def library(stage):
    layers = (vignette, nebula, constellation, halo, ray, mantle, whiskers, head,
              mustache, eye, squint, glasses, brow, cap, planet, sleeve, cuff, palm,
              thumb_base, thumb_tip, thumb_mount, folded, coin, comet, veil)
    art = {fn.__name__: fn(stage) for fn in layers}
    art.update(far=dust(stage, 720, 144, .94), near=dust(stage, 12, 48, 1.42),
               mint=sparkle(stage, AQUA), gold=sparkle(stage, SUN),
               rear=band(stage, False), front=band(stage, True),
               high=clouds(stage, True), low=clouds(stage, False))
    art['left'] = Stack(stage).add(art['brow'], angle=pi, sy=-1).finish()
    return art


def heavens(layer, art, t):
    # A camera climbing into the sky sends nearby stars down faster.
    fade = ease(0, .57, t) * ease(DURATION, 3.52, t)
    flow = ease(.94, 0, t)-ease(3.35, DURATION, t)
    layer.add(art['vignette'], 0, -162*flow, alpha=fade)
    layer.add(art['nebula'], 587+28*t, 320-305*flow, 1., -.26, fade)
    layer.add(art['far'], 3*t, 4*t-530*flow, alpha=fade)
    layer.add(art['constellation'], 5*t-10, 5*t-10-635*flow, alpha=fade*.76)
    layer.add(art['near'], 11*t, 17*t-835*flow, alpha=fade)
    for j, (x,y) in enumerate(((117,222), (337,632), (98,478), (287,355),
                                (943,125), (1019,445), (1179,110), (1128,575),
                                (706,49), (445,92), (481,623), (263,157))):
        p = t*3.7+j*5
        layer.add(art['mint' if j%3 else 'gold'], x+t*9, y+t*9-747*flow,
                  .57+.31*sin(p), sin(p*.43)*.21, fade)
    for x, y, when in ((1170,146,.15), (514,78,.34), (1153,323,2.8)):
        f = (t-when)/.75
        if 0 < f < 1:
            layer.add(art['comet'], x-384*f, y+165*f-510*flow, 1., pi-.41, fade*sin(pi*f))


def gesture(layer, art, t, bx, by, scale, alpha):
    lift = ease(1.17, 1.83, t)
    extend = ease(1.55, 1.89, t)
    hit = hump(1.57, 1.88, 2.22, t)
    opacity = alpha*ease(1.14, 1.5, t)
    if opacity < .001:
        return
    px = bx+scale*(199+118*lift+13*hit+35*sin(lift*pi))
    py = by+scale*(254-257*lift-22*hit+4*sin(t*6))
    wrist = -.49*(1-lift)+.065-.14*hit+.033*sin(t*7)
    size = scale*(.69+.31*lift+.09*hit)
    # Hand is rigged to the elbow, wrist, proximal and distal thumb joints.
    ex, ey = bx+scale*(160+40*lift), by+scale*(199-61*lift)
    wx, wy = point(px, py, -63, 62, wrist, size)
    turn = atan2(wy-ey, wx-ex)
    layer.add(art['sleeve'], ex, ey, hypot(wx-ex, wy-ey)/106, turn, opacity, size)
    cx, cy = point(wx, wy, -29*lift, 0, turn, size)
    layer.add(art['cuff'], cx, cy, size, turn, opacity)
    layer.add(art['palm'], px, py, size, wrist, opacity)
    tx, ty = point(px, py, -38, -45, wrist, size)
    a = wrist+1.14*(1-extend)-.09-.11*hit
    b = a+.97*(1-extend)+.09
    dx, dy = point(tx, ty, 0, -54, a, size)
    layer.add(art['thumb_tip'], dx, dy, size, b, opacity)
    layer.add(art['thumb_base'], tx, ty, size, a, opacity)
    layer.add(art['thumb_mount'], tx, ty, size, a, opacity)
    for j,(x,y,f) in enumerate(((42,-52,1.), (41,-16,.98), (36,19,.92), (31,52,.78))):
        x,y = point(px, py, x, y, wrist, size)
        layer.add(art['folded'], x, y, size*f, wrist-.09+j*.047, opacity)
    tipx, tipy = point(dx, dy, 0, -61, b, size)
    twinkle = hump(1.78,1.97,2.39,t)
    layer.add(art['gold'], tipx+18, tipy+4, 1.86*twinkle, .3*(t-2), opacity)
    for j in range(5):
        a = pi+.76*j
        r = 55+45*ease(1.85,2.4,t)
        layer.add(art['gold'], tipx+cos(a)*r, tipy+sin(a)*r,
                  .72*twinkle, .34*sin(t*6+j), opacity)


def astronomer(layer, art, t):
    reveal = ease(.38, 1.22, t)
    bow = hump(1.40, 1.66, 2.04, t)
    settle = hump(.78, 1.13, 1.55, t)
    nod = hump(2.77, 3.02, 3.28, t)
    depart = ease(3.24, 4.02, t)
    alpha = .971*ease(.41, .97, t)*ease(3.84,3.32,t)
    if alpha < .001:
        return
    bx = 611-55*ease(.98, 1.81, t)+3*sin(4*t)
    by = 425+399*(1-reveal)-13*settle+6*sin(t*3)-245*depart
    z = .69+.31*reveal+.019*settle-.23*depart
    hx = bx+z*(sin(4*t)*5-7*bow)
    hy = by+z*(-116+20*bow+12*nod-5*settle+4*sin(t*3.7))
    tilt = .037*sin(t*3.65)-.073*bow-.15*(1-reveal)+.04*nod
    for j in range(18):
        layer.add(art['ray'], bx, by-82*z, 1.12*z, j*tau/18+t*.14, alpha)
    layer.add(art['halo'], bx, by-82*z, z, -t*.112, alpha)
    layer.add(art['high'], bx+46+8*t, by+145*z, z, 0., alpha*.9)
    layer.add(art['mantle'], bx, by, z, .007*sin(3*t), alpha)

    def face(name, dx, dy, a=0., sy=1.):
        x, y = point(hx, hy, dx, dy, tilt, z)
        layer.add(art[name], x, y, z, tilt+a, alpha, sy*z)

    face('whiskers',0,73,.06*sin(t*5)-.05*bow)
    face('head',0,0)
    close = max(hump(.93,1.,1.09,t), hump(1.57,1.66,1.78,t),
                ease(1.89,2.03,t)*ease(2.44,2.31,t), hump(2.94,3.015,3.11,t))
    for sign in (-1,1):
        if close < .69:
            face('eye',54*sign,2+close*2,0.,1-close)
        else:
            face('squint',54*sign,0,0.,.55+.45*close)
    face('glasses',0,0)
    raise_brow = hump(1.67,1.92,2.44,t)
    face('brow',54,-40-5*raise_brow+bow*5,.022)
    face('left',-54,-40-3*raise_brow+bow*5,-.036)
    face('mustache',0,59+sin(7*t)*2,.02*cos(5*t))
    rx, ry = point(hx,hy,-6,-153,tilt,z)
    rotation = tilt-.23+.07*sin(t*3)
    theta = 2.37*t-3.61
    ox, oy = point(rx,ry,179*cos(theta),39*sin(theta),rotation,z)
    layer.add(art['rear'],rx,ry,z,rotation,alpha)
    if sin(theta)<0:
        layer.add(art['planet'],ox,oy,z,rotation,alpha)
    face('cap',0,-86,-.052)
    layer.add(art['front'],rx,ry,z,rotation,alpha)
    if sin(theta)>=0:
        layer.add(art['planet'],ox,oy,z,rotation,alpha)
    sx, sy = point(hx,hy,-8,-228,tilt,z)
    layer.add(art['gold'],sx,sy,z*(1.1+.23*sin(t*5)),t*.43,alpha)
    gesture(layer, art, t, bx, by, z, alpha)
    layer.add(art['low'], bx+15-9*t, by+214*z, z*1.06, .02, alpha)
    layer.add(art['veil'], bx+38, by, z, 0., alpha)
    for j in range(13):
        x = (j*127 % 739)-292
        y = 204+sin(j*7)*61-(t*46+9*j)%91
        layer.add(art['mint'], bx+x*z, by+y*z, z*(.33+.28*sin(j*17+t*6)), t, alpha*.7)

    # The clasp turns into the token. Its spin slows and settles face-on.
    phase = ease(2.29, 3.13, t)
    release = ease(3.35, 3.87, t)
    visible = ease(2.25,2.48,t)*ease(3.92,3.54,t)
    x = (bx+31*sin(phase*pi))*(1-phase)+640*phase
    y = (by+177*z)*(1-phase)+557*phase-59*sin(phase*pi)+288*release
    r = (.35+.95*phase+.09*hump(2.87,3.13,3.39,t))*(1-.53*release)
    for j in range(8):
        a = tau*j/8+t*.55
        d = r*(83+25*phase)
        layer.add(art['gold'], x+d*cos(a), y+d*sin(a), .76*hump(2.79,3.14,3.46,t), a, visible)
    layer.add(art['coin'], x, y, r*(.12+.88*abs(cos(tau*phase))), .35*(1-phase), visible, r)
    layer.add(art['gold'], x+.63*r*62, y-.7*r*62, 1.8*hump(2.95,3.19,3.56,t), t*.56, visible)


def movie():
    """Compile an uncompressed Flash 15 timeline. No scripts or input."""
    stage, frames = [], []
    art = library(stage)
    previous = 0
    for frame in range(END_FRAME-1):
        layer = Stack(stage)
        t = frame/FPS
        heavens(layer, art, t)
        astronomer(layer, art, t)
        frames.append(b''.join(sw.off(j+1) for j in range(previous))+layer.encode()+tag(1))
        previous = len(layer.draws)
    frames.append(b''.join(sw.off(j+1) for j in range(previous))+tag(1)*(1+TAIL))
    header = rect(0,1280,0,720)+pack('<HH',FPS*256,END_FRAME+TAIL)
    raw = header+tag(69,pack('<I',8))+tag(9,bytes(3))+b''.join(stage)+b''.join(frames)+tag(0)
    return b'FWS\x0f'+pack('<I',len(raw)+8)+raw
