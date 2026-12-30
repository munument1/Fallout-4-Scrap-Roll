"""Greater Boston tabletop for Scrap Roll. Call make() and compile each model.

Source of the inner harbor and island outlines is art/boston-land.json.
MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS
https://www.mass.gov/info-details/massgis-data-municipalities

The outlying shore, cut-paper hills, rivers, local streets and structures are
illustrations. The map has no bearing on the municipal diameter calculation.
North is +Y. The table uses a separate, level collision plane supplied by the
gameplay cell. All of the geometry here is stationary scenery.
"""
from __future__ import annotations

from math import cos, degrees, dist, hypot, pi, radians, sin, tau
import json
import random

import numpy as np
from PIL import Image, ImageDraw

import kit
from districts import clean, triangulate


SHIFT = (1300, -700)
EDGE = 23600
W, E = -EDGE - SHIFT[0], EDGE - SHIFT[0]
S, N = -EDGE - SHIFT[1], EDGE - SHIFT[1]
SEA, SHELF, BEACH, LAND = 1., 2.6, 6.4, 9.5
SOURCE = kit.ROOT / 'art/boston-land.json'
OUT = kit.ROOT / 'build/board_relief'

# Small clean areas of the project's authored car door, locker, mailbox,
# meter and red enamel provide the muted secondary inks. UVs address matching
# albedo, normal and specular texels. Coordinates are in a 1280 x 640 atlas.
SWATCH = {
    'Sage':   ('District', 481.9, 232.5, 4.6, 4.6),
    'Meadow': ('Furniture', 440.6, 410.6, 4, 4),
    'Pine':   ('Furniture', 300, 111.25, 1.65, 1.65),
    'Blue':   ('Furniture', 705, 196.9, 4, 4),
    'Lake':   ('Furniture', 658.1, 90, 4, 4),
    'Tile':   ('Furniture', 217.5, 231.25, 1.65, 1.65),
    'Brick':  ('District', 1141.9, 506.3, 4, 4),
    'Bare':   ('Furniture', 343.1, 468.8, 4, 4),
    'Sand':   ('Furniture', 110.6, 180, 4, 4),
}
# Table units per full repeat. Keep the weathering at tabletop scale.
PITCH = dict(Enamel=1350, Visor=1980, Concrete=895, Steel=645, Ivory=530,
             Gold=460, Green=650, Asphalt=525, Orange=355, Rose=176,
             Flare=325, Tread=334)


def ellipse(x, y, a, b, n=16, turn=0, warp=0):
    """Continuous, nested contours for promontories and wooded ridges."""
    u, v = cos(radians(turn)), sin(radians(turn))
    out = []
    for i in range(n):
        t = tau*i/n
        r = 1 + warp*(.59*sin(3*t+.001*y) + .41*cos(5*t+.001*x))
        dx, dy = a*r*cos(t), b*r*sin(t)
        out.append((x+dx*u-dy*v, y+dx*v+dy*u))
    return out


def rect(x, y, w, h, turn=0):
    a, b = cos(radians(turn))*.5, sin(radians(turn))*.5
    u, v, s, t = a*w, b*w, -b*h, a*h
    return [(x-u-s, y-v-t), (x+u-s, y+v-t),
            (x+u+s, y+v+t), (x-u+s, y-v+t)]


def soften(points, passes=1, fraction=.19):
    pts = np.array(points, float)
    for _ in range(passes):
        d = np.diff(pts, axis=0)*fraction
        both = np.stack([pts[:-1]+d, pts[1:]-d], axis=1)
        pts = np.vstack((pts[0], both.reshape(-1, 2), pts[-1]))
    return pts.tolist()


def offsets(points, closed):
    """Unit miter offsets, limited at pointy quays and sharp inlets."""
    xy = np.asarray(points, float)
    seg = np.roll(xy, -1, axis=0)-xy
    if not closed:
        seg[-1] = seg[-2]
    n = np.stack((-seg[:, 1], seg[:, 0]), axis=1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    both = n + np.roll(n, 1, axis=0)
    if not closed:
        both[0] = 2*n[0]
    return both / np.maximum(.69, (both*n).sum(axis=1, keepdims=True))


class Sheet(kit.Model):
    """Flat-shaded faces with continuous world UVs or a registered atlas crop."""

    def __init__(self, suffix):
        super().__init__('MapRelief'+suffix)

    def skin(self, ink, points):
        p = np.asarray(points, float)
        normal = kit.unit(kit.cross(p[1]-p[0], p[2]-p[0]))
        if abs(normal[2]) > .99999:
            xy = p[:, :2]
        else:
            x = kit.unit(p[1]-p[0])
            y = kit.cross(normal, x)
            xy = (p-p[0]) @ np.stack([x, y], axis=1)
        if ink in SWATCH:
            key, x, y, w, h = SWATCH[ink]
            # Maintain a nonzero area even for the narrowest ridge facets.
            # Each facet samples within a single matching atlas rectangle.
            corner = [(-1, 1), (1, 1), (1, -1), (-1, -1)]
            if len(p) > 4:
                corner = (xy-(xy.min(0)+xy.max(0))*.5)*(2, -2)/np.ptp(xy, axis=0)
            uv = (np.asarray(corner[:len(p)])*(w, h)+(x, y))/(1280, 640)
        else:
            key = ink
            uv = xy*(1., -1.)/PITCH[key]
            uv = uv - np.rint(uv.mean(0))
            if len(p) == 3:
                # On long estuaries a one-pixel sliver can round to zero in
                # half-precision. Project those faces along the longest edge.
                q = uv.astype('f2').astype(float)
                det = np.linalg.det(q[1:]-q[0])
                if det == 0 or det*np.linalg.det(uv[1:]-uv[0]) <= 0:
                    e = np.roll(p, -1, axis=0)-p
                    j = int(np.argmax(np.sum(e*e, axis=1)))
                    u = kit.unit(e[j])
                    v = kit.cross(u, normal)
                    uv = (p-p[j])@np.stack([u, v], axis=1)/PITCH[key]
        self.parts.setdefault(key, []).append((p, uv, np.tile(normal, (len(p), 1))))

    def pad(self, ink, q, z):
        self.skin(ink, [(x, y, z) for x, y in q])

    def plate(self, ink, points, z, base=None, rim='Steel'):
        q = clean(points)
        if ink in SWATCH:
            # Register one crop over the full outline. This prevents the
            # narrow triangles of long fields from smearing individual texels.
            key, x, y, w, h = SWATCH[ink]
            extent = np.ptp(q, axis=0)
            ctr = np.min(q, axis=0)+extent*.5
            uv = ((np.asarray(q)-ctr)*(2*w, -2*h)/extent+(x, y))/(1280, 640)
        for a, b, c in triangulate(q):
            self.pad(ink, (q[a], q[b], q[c]), z)
            if ink in SWATCH:
                tri = uv[[a, b, c]].astype('f2').astype(float)
                if np.linalg.det(tri[1:]-tri[0]) < -1.e-12:
                    p, _, normals = self.parts[key][-1]
                    self.parts[key][-1] = p, tri, normals
        if base is not None:
            self.sides(rim, q, base, z)

    def sides(self, ink, ring, base, top):
        for a, b in zip(ring, ring[1:]+ring[:1]):
            self.skin(ink, [(*a, base), (*b, base), (*b, top), (*a, top)])

    def strip(self, ink, points, width, z, closed=False, shift=0):
        xy = np.asarray(points, float)
        off = offsets(xy, closed)
        left = xy + off*(shift+width/2)
        right = xy + off*(shift-width/2)
        for i in range(0 if closed else 1, len(points)):
            q = [right[i-1], right[i], left[i], left[i-1]]
            # At a tight harbor corner shorten the two miters for this face
            # rather than letting the strip turn inside out.
            d = xy[i]-xy[i-1]
            u, v, w = (c-q[0] for c in q[1:])
            if min(u[0]*v[1]-u[1]*v[0], v[0]*w[1]-v[1]*w[0]) < .02:
                n = np.array((-d[1], d[0])) / np.linalg.norm(d)
                a, b = xy[i-1]+shift*n, xy[i]+shift*n
                r = n*(width/2)
                q = [a-r, b-r, b+r, a+r]
            self.pad(ink, q, z)


class Mask:
    """Temporary land-use mask. No source or texture data is generated."""
    STEP = 12

    def __init__(self):
        dim = 2*EDGE//self.STEP + 2
        self.img = Image.new('L', (dim, dim))
        self.draw = ImageDraw.Draw(self.img)

    def pixel(self, p):
        return (round((p[0]-W)/self.STEP), round((p[1]-S)/self.STEP))

    def area(self, q, value=0):
        self.draw.polygon([self.pixel(p) for p in q], fill=value)

    def line(self, q, w):
        self.draw.line([self.pixel(p) for p in q], 0,
                       width=max(1, round(w/self.STEP)), joint='curve')

    def free(self, point, radius=0):
        x, y = self.pixel(point)
        r = round(radius/self.STEP)
        if min(x, y) < r or max(x, y)+r >= self.img.width:
            return False
        return self.img.getpixel((x, y)) != 0 and (r == 0 or all(
            self.img.getpixel((x+i*r, y+j*r))
            for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1),
                         (-1, -1), (-1, 1), (1, -1), (1, 1))))


def shores(rings):
    """Join selected surveyed wharves to both banks of the winding Charles."""
    boston, airport = rings[:2]
    charlestown = rings[3]
    south = [
        (W, 2180), (-20100, 2300), (-18900, 2930), (-17600, 2860),
        (-16900, 2210), (-15960, 2220), (-15410, 2940), (-14740, 3130),
        (-14190, 3830), (-13380, 3970), (-12690, 3370), (-12010, 3190),
        (-11750, 3450), (-11510, 3830), (-11180, 3930), (-10730, 3760),
        (-10380, 3910), (-9960, 3940), (-9640, 4090), (-9410, 4370),
        (-8860, 4380), (-8550, 4650), (-8150, 5050), (-7970, 5080),
        (-7870, 4700), (-7590, 4450), (-7530, 3980), (-7630, 3630),
        (-7390, 3140), (-6930, 2870), (-5780, 2740), (-5090, 2810),
        (-4450, 3000), (-3940, 3170), (-3530, 3520), (-3360, 3850),
        (-3340, 4290), (-3020, 4550), (-2810, 4740), (-2450, 4740)
    ] + boston[20:148] + [
        (-1150, -5180), (-1810, -5100), (-2240, -5400), (-1950, -5710),
        (-2540, -6150), (-1870, -5930), (-1670, -5680), (-1580, -5430),
        (-840, -5580), (-380, -5120), (-420, -4260), (-190, -3770),
        (70, -3730), (80, -4190), (380, -4100), (640, -4500),
        (1430, -4720), (1770, -4540), (1820, -4360), (1020, -4240),
        (860, -3870), (410, -3820), (140, -3470), (670, -3010),
        (1380, -3050), (1810, -3490), (2220, -3460), (2560, -3000),
        (2760, -3110), (2440, -3670), (2100, -3860), (2280, -4410),
        (2080, -4780), (1490, -5030), (1080, -5770), (2080, -6780),
        (3440, -7090), (3790, -6840), (3880, -6120), (4170, -5890),
        (3850, -5270), (4060, -4980), (4610, -5160), (4630, -5600),
        (4870, -5760), (4880, -5220), (5340, -4630), (5710, -4900),
        (5860, -4530), (6380, -4450), (6640, -4770), (6470, -5550),
        (7030, -5310), (6990, -5910), (6170, -6940), (6810, -7070),
        (7360, -6490), (7470, -5890), (8010, -5550), (8460, -5840),
        (8780, -6960), (9160, -7320), (9040, -6600), (9390, -5970),
        (9290, -5620), (9690, -4400), (10520, -4290), (10650, -4780),
        (11310, -4170), (11920, -4810), (12260, -4600), (11340, -3300),
        (10790, -3330), (9740, -2340), (9480, -1640), (8990, -1660),
        (8530, -1010), (9150, -1160), (9440, -950), (10070, -1740),
        (10300, -2180), (11360, -2770), (11910, -2690), (12320, -3320),
        (13510, -4510), (14170, -4840), (13820, -5700), (14440, -6180),
        (14990, -6110), (14710, -7210), (16530, -8520), (15980, -10250),
        (16620, -11390), (18460, -12200), (19770, -13710), (19530, -15250),
        (E, -16600), (E, S), (W, S)]
    north = [
        (W, 2630), (-20010, 2730), (-18750, 3440), (-17340, 3350),
        (-16630, 2680), (-16130, 2700), (-15700, 3310), (-15140, 3520),
        (-14540, 4190), (-13310, 4360), (-12620, 3830), (-12220, 3760),
        (-11710, 4160), (-11170, 4300), (-10720, 4140), (-10150, 4310),
        (-9840, 4410), (-9470, 4760), (-8990, 4720), (-8570, 5030),
        (-8310, 5390), (-7920, 5490), (-7620, 5350), (-7490, 4840),
        (-7170, 4620), (-7070, 3860), (-7190, 3590), (-6840, 3290),
        (-5680, 3440), (-5000, 3630), (-4290, 3850), (-4050, 4140),
        (-3940, 4520), (-3520, 4920), (-3190, 5100)
    ] + charlestown[49:10:-1] + [
        (-2570, 6950), (-3460, 7090), (-4380, 7800), (-4830, 8190),
        (-5510, 8200), (-6070, 8600), (-6300, 8430), (-6000, 8900),
        (-5170, 8640), (-4290, 8670), (-3370, 7970), (-2950, 7890),
        (-3120, 7580), (-2450, 7330), (-1480, 7290), (-860, 7670),
        (110, 8180), (640, 7940), (180, 7660), (-350, 7750),
        (-1030, 7130), (-1400, 7040), (-1120, 6640)
    ] + airport[97:34:-1] + [
        (1330, 5350), (850, 5670), (620, 6320), (1310, 6180),
        (1650, 6730), (2370, 6710), (2640, 6410), (3060, 6400),
        (2990, 6960), (3510, 7060), (3670, 6580), (3450, 5920),
        (2990, 5370), (3490, 5190), (4130, 4880), (4610, 5140),
        (5050, 4800), (5190, 4040), (5610, 3850), (5340, 4480),
        (5540, 5140), (5390, 5820), (4870, 6520), (5050, 7180),
        (4800, 7710), (4980, 8410), (5610, 9810), (5800, 10520),
        (6230, 10630), (6590, 9900), (6870, 9620), (6610, 8790),
        (6850, 7950), (7670, 7890), (7230, 8690), (7760, 9230),
        (7600, 9980), (7270, 10430), (7860, 11550), (9200, 11940),
        (10210, 11710), (11700, 11410), (12240, 10630), (12940, 10710),
        (12770, 11740), (13350, 12400), (14760, 11520), (15230, 12190),
        (14920, 13530), (15920, 14900), (17450, 15480), (18920, 16840),
        (18850, 18180), (20690, 19220), (E, 18900), (E, N), (W, N)]
    # Retain the larger individual islands and the small rocky outcrops at
    # the harbor mouth. Non-coastal municipal slivers are omitted here.
    islands = [rings[i] for i in (4, 5, 6, 7, 8, 9, 10, 11, 16, 17, 25)]
    for x, y, a, b, heading in [
        (3530, -3330, 455, 290, -30), (4640, -2580, 420, 255, 70),
        (5370, -2930, 350, 219, 16), (7590, -2940, 580, 220, 40),
        (7940, -4010, 260, 175, 50), (9160, 1450, 229, 113, 64),
        (11290, 810, 295, 100, -9), (10310, 2170, 125, 85, 38),
        (10840, 7860, 446, 266, 52), (15390, 3150, 730, 325, -19)]:
        islands.append(ellipse(x, y, a, b, 11, heading, .16))
    return [south, north, *islands]


def ocean(m, outlines):
    # Opaque tiled deep water under the whole table including every corner.
    for i in range(8):
        for j in range(8):
            size = EDGE/4
            m.pad('Visor', rect(W+(i+.5)*size, S+(j+.5)*size, size, size), SEA)
    shelf = soften([
        (19900, N), (14800, 13800), (15300, 11600), (12800, 9510),
        (9210, 10400), (8570, 8300), (7430, 7110), (7660, 5580),
        (6810, 4270), (8090, 2800), (9690, 2540), (11220, 1110),
        (10900, -1310), (13300, -1820), (16110, -4700), (15930, -6900),
        (18710, -7900), (18150, -10910), (E, -14600)], 2)
    m.plate('Enamel', [(W, N), *shelf, (E, S), (W, S)], SHELF)
    m.strip('Lake', shelf, 55, 3.4, shift=95)
    m.strip('Enamel', shelf, 22, 3.5, shift=252)
    for j, q in enumerate(outlines):
        m.plate('Concrete' if j <= 1 else 'Meadow' if j % 3 else 'Sage',
                q, LAND, SHELF, 'Gold')
        # A continuous shallow strip under the banks. Keep the little fingers
        # at the wharves visible. The outer square already meets the sea edge.
        edge = q[:-2] if j < 2 else q
        m.strip('Ivory', edge, 39 if j < 2 else 54, BEACH, j >= 2)


def horizon(m, terrain, rng):
    """Continuous triangle bands outside the cell walls with a low inner lip.

    The close relief stays below the camera even when backing into a corner.
    Wind gaps to seaward give way to two distant rocky islands.
    """
    bands = [12370, 13500, 14400, 15300, 16500, 18000, 19700, 21200, 22500, EDGE]
    n = 54
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    rows = []
    for j, radius in enumerate(bands):
        row = []
        for side, (u, v) in enumerate(corners):
            du, dv = corners[(side+1) % 4]
            for i in range(n):
                t = (i + (rng.uniform(-.26, .26) if i else 0))/n
                if j == 0:
                    r = radius + rng.uniform(0, 738)
                else:
                    r = radius if j == len(bands)-1 else radius+rng.uniform(-184, 184)
                x = r*(u+(du-u)*t)-SHIFT[0]
                y = r*(v+(dv-v)*t)-SHIFT[1]
                hills = .58+.14*sin(x/1900+y/2310)+.19*cos(x/3130-y/1300)
                hills += .11*sin(x/452+y/704)+.10*rng.uniform(-1, 1)
                h = (-3, 195, 465, 790, 960, 1580, 2180, 3100, 3350, 1760)[j]
                z = max(0, hills)*h if j else -3
                if not terrain.free((x, y)):
                    island = max((1-hypot((x-cx)/a, (y-cy)/b)
                                  for cx, cy, a, b in [(18000, 3300, 2440, 1390),
                                                       (20700, -6200, 1950, 2860),
                                                       (20200, 8450, 1510, 3020)]))
                    z = min(1180, z*island) if island > 0 else -32
                row.append((x, y, min(z, 2980)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(len(a)):
            # Shared vertices give a sealed ridge even at the four corners.
            if i % 2:
                faces = [(a[i-1], b[i-1], b[i]), (a[i-1], b[i], a[i])]
            else:
                faces = [(a[i-1], b[i-1], a[i]), (a[i], b[i-1], b[i])]
            for tri in faces:
                if max(p[2] for p in tri) < SEA:
                    continue
                z = sum(p[2] for p in tri)/3
                if z < 205:
                    colors = ['Meadow', 'Sage', 'Sage', 'Pine']
                elif z < 740:
                    colors = ['Pine', 'Pine', 'Enamel', 'Sage', 'Blue']
                elif z < 1390:
                    colors = ['Blue', 'Pine', 'Blue', 'Lake', 'Steel']
                elif z < 2050:
                    colors = ['Steel', 'Sage', 'Bare', 'Lake']
                else:
                    colors = ['Concrete', 'Sand', 'Ivory']
                m.skin(rng.choice(colors), tri)


def column(m, center, z, height, radius, wall, top=None, n=8, tip=1):
    x, y = center
    a = ellipse(x, y, radius, radius, n)
    b = ellipse(x, y, radius*tip, radius*tip, n)
    for i in range(n):
        m.skin(wall, [(*a[i-1], z), (*a[i], z), (*b[i], z+height), (*b[i-1], z+height)])
    if top:
        m.pad(top, b, z+height)


def harbor(m, mask, rng):
    # A brass wind rose and subdivided limb out in Massachusetts Bay.
    x, y = 9490, 5830
    for r, width in [(910, 22), (1010, 12), (495, 10)]:
        m.strip('Gold', ellipse(x, y, r, r, 48), width, 4.1, True)
    for i in range(48):
        t = i*tau/48
        r = 965
        m.pad('Ivory', rect(x+r*cos(t), y+r*sin(t),
                           85 if i % 3 == 0 else 38, 17, degrees(t)), 5.)
    for i in range(8):
        t = i*tau/8
        r = 1280 if i == 2 else 1170 if i % 2 == 0 else 722
        tip = (x+r*cos(t), y+r*sin(t))
        a, b = [(x+252*cos(t+s*pi/8), y+252*sin(t+s*pi/8)) for s in (-1, 1)]
        m.pad('Ivory', [(x, y), a, tip], 6.)
        m.pad('Gold' if i != 2 else 'Flare', [(x, y), tip, b], 6.)
    column(m, (x, y), 5, 13, 132, 'Gold', 'Visor', 12)
    column(m, (x, y), 18, 5, 77, 'Steel', 'Ivory', 12)
    # Dashed chart line through the deepwater channel, then around Deer Island.
    course = soften([(-940, 3960), (-350, 3530), (1640, 2280),
                     (3210, 2020), (4790, 1680), (5550, 1670),
                     (6490, 2100), (8570, 3090), (11310, 3300),
                     (14500, 2620)], 2)
    for a, b in zip(course, course[1:]):
        count = max(1, round(dist(a, b)/278))
        d = (np.array(b)-a)/count
        for i in range(count):
            m.strip('Gold', [a+d*(i+.15), a+d*(i+.70)], 24, 5.)
    # Restrained, slightly staggered sea hatch marks for a sense of movement.
    for _ in range(232):
        x, y = rng.uniform(300, 15700), rng.uniform(-7480, 12330)
        if mask.free((x, y)) or hypot(x-9490, y-5830) < 1520:
            continue
        for i in range(rng.choice((1, 2, 3))):
            w = rng.uniform(70, 284)
            m.pad('Lake' if rng.random() < .74 else 'Ivory',
                  rect(x+rng.uniform(-91, 91), y-i*54, w, rng.uniform(8, 19), -7), 4.4)
    # Geometric toy sloops. Two differently toned sides keep each sail visible
    # from either heading. The widening wakes sit below the waterline of the hull.
    for x, y, t, scale in [(3740, 1100, 18, .8), (7200, 3000, 39, 1.1),
                            (8380, 3560, -130, .64), (6470, 6380, -45, 1.1),
                            (3600, -1610, -7, .72), (3220, -4870, -102, .82),
                            (2180, -5710, 48, .66), (4760, 3630, 90, .72),
                            (7670, -1160, -134, .91), (12700, 1350, -150, 1.3),
                            (10380, 8890, -21, .84), (360, -2270, 108, .81)]:
        u = np.array([cos(radians(t)), sin(radians(t))])*scale
        v = np.array([-u[1], u[0]])

        def at(a, b):
            return tuple((x, y)+a*u+b*v)

        q = [at(a, b) for a, b in [(-116, -45), (31, -43), (154, 0),
                                     (31, 43), (-116, 45), (-142, 0)]]
        m.sides('Tile', q, 2, 18)
        m.pad('Ivory', q, 18)
        for sign in (-1, 1):
            m.strip('Ivory', [at(-22, sign*31), at(-302, sign*119)], 11, 4.9)
        for a, b, k in [(-103, -14, 'Ivory'), (107, 3, 'Gold')]:
            sail = [(*at(a, 0), 24), (*at(b, 0), 24), (*at(b, 0), 78)]
            m.skin(k, sail)
            m.skin(k, sail[::-1])
    for p in [(3520, -3340), (8440, 620), (10320, 2170), (5380, -2900),
              (5180, 4490), (7530, 8190), (9340, -1470)]:
        column(m, p, 2, 23, 57, 'Ivory', None, 7, .81)
        column(m, p, 25, 19, 47, 'Flare', None, 7, .78)
        column(m, p, 44, 19, 37, 'Ivory', None, 7, .88)
        column(m, p, 63, 8, 42, 'Gold', 'Gold', 7)
        column(m, p, 71, 9, 45, 'Tile', 'Tile', 7, .25)


# Principal roads are designed around the collector's approach from Quincy.
# The northern expressway crosses the river between the two bridge pylons.
TRUNKS = (
    [(-4980, -16200), (-3690, -13650), (-3700, -11800), (-2390, -9330),
     (-1300, -8350), (-1300, -7100), (-2570, -5980), (-2320, -4990),
     (-1670, -3800), (-2290, -2650), (-2120, -1340), (-1970, -500),
     (-2780, 1350), (-2700, 2480), (-2140, 3480), (-2210, 4400),
     (-2510, 4740), (-2660, 5410), (-3000, 6880), (-4010, 8780),
     (-3910, 10400), (-5000, 12100), (-4700, 15700)],
    [(-18200, 1000), (-15900, 1900), (-14400, 1920), (-12200, 1640),
     (-11000, 2520), (-9510, 3000), (-7920, 2670), (-7060, 2250),
     (-5980, 2270), (-4820, 1870), (-3680, 2220), (-2710, 2280),
     (-1430, 1900), (-1180, 1530), (-260, 1400), (1030, 1710)],
    [(-14400, -10880), (-11900, -10880), (-9140, -11470), (-7170, -11600),
     (-5420, -10800), (-3800, -10440), (-1420, -10600), (1340, -9850),
     (2940, -8890), (4760, -9180), (6550, -10500), (10500, -11070),
     (13620, -11920)],
    [(-17700, -6910), (-14000, -5100), (-12900, -3870), (-12750, -1680),
     (-13900, 1560), (-14600, 3250), (-13900, 4860), (-12400, 5730),
     (-11000, 8530), (-8450, 10830), (-5770, 11470), (-3360, 11600),
     (-960, 10940), (650, 9230), (3100, 9150), (4200, 11200), (6200, 15300)],
)
AVENUES = (
    [(-12700, -14700), (-9740, -10300), (-8710, -6310), (-5730, -3700),
     (-5300, -1180), (-4210, 530), (-2710, 2250)],
    [(-6830, -13950), (-7130, -9740), (-6630, -7710), (-4530, -4380),
     (-3350, -980), (-2790, 1770)],
    [(-17900, -3440), (-11300, -4380), (-8400, -3380),
     (-7130, -1380), (-5850, 840), (-5080, 2500), (-5410, 3820),
     (-7020, 5750), (-8300, 7080), (-11500, 8100), (-14510, 10400)],
    [(-16900, -450), (-14100, -1270), (-11360, -1380), (-9650, -610),
     (-7240, 730), (-4940, 1650), (-3430, 2580), (-2990, 3730)],
    [(-9600, 3180), (-8950, 5100), (-9040, 7560), (-7930, 9970),
     (-8140, 12100), (-9040, 14600)],
    [(-14000, 7110), (-11200, 6730), (-8700, 7020), (-7650, 6600),
     (-6630, 6570), (-4800, 5090), (-3120, 3840)],
    [(-7440, 2420), (-6730, 4660), (-5860, 6920), (-6510, 8300),
     (-5420, 9810), (-2920, 10560), (-1330, 9550), (670, 9600)],
    [(-12120, 13150), (-9750, 11200), (-7500, 10320), (-4110, 10170),
     (-1860, 12130), (-510, 14700)],
    [(-7070, 14630), (-5500, 11750), (-3800, 11150), (-1450, 10990),
     (-270, 9980), (1530, 9940), (3840, 11600), (6200, 12400),
     (8740, 13770), (12510, 14500)],
    [(-3380, 6180), (-1890, 5670), (-650, 5230), (430, 5610),
     (760, 7400), (1620, 8380), (3020, 9120)],
    [(2520, 6740), (2280, 8130), (3340, 8750), (4400, 8080), (3970, 6160)],
    [(-7120, -8550), (-4730, -6980), (-3310, -6490), (-1100, -7220),
     (360, -7200), (2710, -8570), (4500, -8200), (6160, -8950)],
    [(-13860, -7930), (-11900, -7070), (-9330, -7120), (-7590, -5760),
     (-5920, -5560), (-4530, -4380), (-3350, -4030), (-1840, -3630)],
    [(-2070, -13530), (-90, -10100), (820, -8460), (110, -6370), (120, -4800)],
    [(1410, -14400), (3050, -11400), (2890, -8380), (4030, -7110),
     (4660, -6560), (5510, -5400)],
    [(5370, -14600), (6340, -11500), (7670, -9310), (8890, -8490),
     (10560, -8770), (11900, -7190), (13010, -5910)],
    [(8620, -13950), (8960, -11100), (8570, -9710), (8940, -8280), (10580, -5250)],
    [(-11800, -6020), (-9470, -3230), (-9710, -490), (-8690, 1160),
     (-8410, 2970), (-7840, 4010), (-7590, 6750), (-4980, 7550), (-4310, 7110)],
    [(-14200, 10300), (-11370, 11020), (-9010, 10130), (-7400, 9140),
     (-5930, 8810), (-4730, 7610), (-4170, 5570), (-2570, 5330)],
)


def streets(m, mask):
    for i, path in enumerate(AVENUES):
        q = soften(path)
        mask.line(q, 112)
        m.strip('Steel', q, 66, 13.7+i*.039)
        m.strip('Ivory', q, 34, 15.15+i*.041)
    for i, path in enumerate(TRUNKS):
        q = soften(path, 2)
        mask.line(q, 202)
        m.strip('Asphalt', q, 155, 16.6+i*.14)
        m.strip('Ivory', q, 118, 17.6+i*.14)
        m.strip('Gold', q, 74, 18.6+i*.14)
    # Quarter cloverleaf ramps and a little brass hub at major interchanges.
    for x, y, east, north in [(-2708, 2242, -8, 81), (-3007, -10493, -4, 62),
                              (-4635, 11531, 3, 123), (-14031, 1867, -6, 112)]:
        for side in (-1, 1):
            u = np.array((cos(radians(east)), sin(radians(east))))*side
            v = np.array((cos(radians(north)), sin(radians(north))))*side
            q = [(x, y)+210*(u*(1+cos(t))+v*(1+sin(t)))
                 for t in np.linspace(-pi/2, pi, 15)]
            m.strip('Steel', q, 76, 19.6)
            m.strip('Ivory', q, 42, 20.6)
            mask.line(q, 119)
        column(m, (x, y), 13, 10, 118, 'Steel', 'Gold', 10)
        column(m, (x, y), 23, 3, 66, 'Ivory', 'Ivory', 10)
    # Hand-fitted decks on the Charles, the inner harbor channels, the
    # Mystic and Neponset. The very low towers stay below rolling pickups.
    for x, y, angle, length, width in [
        (-2540, 4930, 106, 654, 187), (-3650, 4234, 143, 934, 105),
        (-5220, 3180, 104, 1160, 115), (-7180, 3200, 72, 930, 107),
        (-9135, 4551, 71, 665, 102), (-1409, 5499, -20, 712, 116),
        (-3414, 7638, 117, 1510, 190), (-7748, 5014, 85, 923, 112),
        (-5692, 8495, -38, 1134, 99), (-14304, 3888, 69, 932, 186)]:
        t = radians(angle)
        u, v = np.array((cos(t), sin(t))), np.array((-sin(t), cos(t)))
        deck = rect(x, y, length, width, angle)
        mask.area(deck)
        m.sides('Blue', deck, 2, 23)
        m.pad('Ivory', deck, 23)
        m.pad('Gold' if width > 150 else 'Steel',
              rect(x, y, length, width*.55, angle), 25)
        for s in (-1, 1):
            a = (x, y)+s*u*length*.26
            for j in (-1, 1):
                p = a+j*v*width*.46
                column(m, p, 15, 52, width*.114, 'Ivory', 'Gold', 4, .66)
                for k in (-1, 1):
                    b = p+k*u*length*.19
                    q = [(*p, 65), (*b, 28), (*b, 35), (*p, 75)]
                    m.skin('Gold', q)
                    m.skin('Gold', q[::-1])


# The broad painted fields descend right beneath the roads. The raised ridges
# and tree groups are individually fitted into open areas between them.
FIELDS = [
    (-13100, 12300, 3300, 1660, -33), (-10200, 9750, 2640, 1450, 34),
    (-6000, 13350, 2770, 1800, 31), (-4100, 10700, 2890, 1150, 16),
    (220, 13100, 3880, 1710, -22), (3940, 11240, 2280, 1060, 66),
    (7080, 13530, 3430, 1740, 22), (10500, 13900, 2640, 1450, 21),
    (-14030, 6580, 2130, 1510, -17), (-9110, 6710, 1480, 940, -28),
    (-6790, 7280, 1790, 800, -36), (-2660, 9570, 1370, 718, -6),
    (3340, 8790, 1500, 740, -17), (-14020, 340, 2610, 1480, -22),
    (-11600, -350, 1670, 980, -42), (-8900, 100, 2190, 840, -27),
    (-7320, -1920, 2820, 1140, 41), (-5040, -2170, 1620, 840, 55),
    (-11440, -4140, 3010, 1640, -40), (-13400, -7230, 2340, 1560, 14),
    (-9620, -7970, 2170, 1200, -40), (-5910, -6880, 2420, 980, -27),
    (-4020, -9190, 2400, 1180, 13), (-7420, -11000, 3430, 1970, 21),
    (-12400, -11420, 3030, 1530, 24), (-820, -11590, 2600, 1190, -17),
    (2700, -11130, 3000, 1020, 14), (6130, -10020, 2900, 1520, -39),
    (9770, -10030, 2220, 2090, 30), (8180, -7020, 1520, 770, -12),
    (11220, -6230, 1730, 1120, -35), (-3100, -3390, 860, 1540, -22),
    (-1100, -4150, 406, 630, -14), (420, -7640, 1430, 710, -38),
    (-2170, -7090, 790, 470, 29), (-8070, 2360, 710, 335, -8),
    (5130, -6060, 1090, 730, 23), (-7100, 4110, 455, 190, 21)]


def fit(mask, x, y, a, b, tilt, count=18, radius=0, warp=.24):
    if not mask.free((x, y), radius):
        return []
    q = np.asarray(ellipse(x, y, a, b, count, tilt, warp))-(x, y)
    for size in (1, .87, .72, .56, .41):
        pts = q*size+(x, y)
        if all(mask.free(p, radius) for p in pts) and all(
                mask.free(p, radius) for p in q*(size*.6)+(x, y)):
            return pts.tolist()
    return []


def fields(m, land):
    levels = []
    for i, (x, y, a, b, t) in enumerate(FIELDS):
        q = fit(land, x, y, a, b, t, 22, 40)
        if not q:
            continue
        # Separate any draped fields that share a bounding circle.
        used = {layer for cx, cy, r, layer in levels if hypot(x-cx, y-cy) < r+max(a, b)}
        layer = next(j for j in range(len(levels)+1) if j not in used)
        levels.append((x, y, max(a, b), layer))
        z = 10.18 + layer*.41
        m.plate('Sage' if i % 4 else 'Meadow', q, z)


def waterways(m, mask):
    for points, w in [
        ([(-15800, -10210), (-12850, -9540), (-11700, -8760),
          (-10100, -8660), (-9000, -9110), (-7640, -8290), (-6900, -7380),
          (-5550, -6620), (-4410, -6130), (-3670, -5990), (-3040, -6170),
          (-2350, -5960)], 167),
        ([(-12400, 14700), (-11660, 12100), (-9240, 12000), (-8650, 10900),
          (-7560, 10750), (-7000, 9450), (-6310, 9270), (-6050, 8710)], 130),
        ([(-6870, -7460), (-7010, -5640), (-5660, -4910), (-5290, -3230),
          (-6330, -890), (-5850, 600), (-4910, 1530), (-4700, 3010)], 79)]:
        q = soften(points, 2)
        mask.line(q, w+115)
        m.strip('Ivory', q, w+54, 12.45)
        m.strip('Enamel', q, w, 13.07)
    for x, y, a, b, t in [
        (-9740, 5990, 820, 603, 24), (-8600, 10080, 1380, 519, 49),
        (-8120, 11720, 930, 311, 32), (-4310, 12540, 590, 294, 33),
        (1120, 12110, 650, 401, -25), (-12100, 8690, 415, 316, 21),
        (-10310, 780, 894, 442, 28), (-8020, -740, 750, 370, 7),
        (-7070, -2490, 419, 622, -38), (-4690, -2560, 356, 691, -67),
        (-11200, -4960, 480, 370, -57), (-11700, -6290, 620, 370, -47),
        (-6100, -9810, 850, 290, 15), (-2540, -7950, 514, 320, -41),
        (1540, -9110, 630, 410, -72), (7800, -9150, 671, 297, -61),
        (10130, -7040, 360, 330, -16), (-11420, -11240, 430, 470, 45)]:
        q = fit(mask, x, y, a, b, t, 16, 45)
        if not q:
            continue
        m.plate('Enamel', q, 12.87)
        m.strip('Ivory', q, 28, 13.49, True)
        mask.area(q)
        mask.line(q+q[:1], 135)


def tree(m, x, y, z, size, rng):
    angle = rng.random()*90
    n = rng.choice((4, 5, 6))
    ring = ellipse(x, y, size, size*.93, n, angle)
    ink = rng.choice(('Pine', 'Pine', 'Pine', 'Enamel', 'Blue', 'Sage'))
    cap = (x+size*.14, y, min(79., z+size*rng.uniform(.86, 1.46)))
    for i in range(n):
        m.skin(ink if i else 'Meadow', [(*ring[i-1], z), (*ring[i], z), cap])


def woods(m, mask, rng):
    # Relief is concentrated in the glacial park belts. Three linked contour
    # lines and a faceted summit make even the smallest relief read in plan.
    for x, y, a, b, t in FIELDS:
        for attempt in range(3):
            cx = x + rng.uniform(-a*.44, a*.44)
            cy = y + rng.uniform(-b*.44, b*.44)
            q = fit(mask, cx, cy, min(a*.61, 1270), min(b*.61, 814),
                    t, 14, 60, .21)
            if not q:
                continue
            span = max(np.ptp(q, axis=0))
            if span < 420:
                continue
            peak = rng.uniform(44, 77)
            low = np.asarray(q)
            top = (cx+span*.08, cy+span*.014)
            m.strip('Ivory', q, 15, 13.6, True)
            for scale, width, color in [(.79, 19, 'Pine'), (.59, 13, 'Pine')]:
                m.strip(color, (low-top)*scale+top, width, 13.6, True)
            base = (low-top)*.47+top
            shoulder = (low-top)*.27+top
            for i in range(len(base)):
                m.skin('Meadow' if i % 4 else 'Sage',
                       [(*base[i-1], 11), (*base[i], 11), (*shoulder[i], peak*.64),
                        (*shoulder[i-1], peak*.64)])
                m.skin('Sage' if i % 3 else 'Pine',
                       [(*shoulder[i-1], peak*.64), (*shoulder[i], peak*.64), (*top, peak)])
            for i in range(len(q)):
                if rng.random() > .45:
                    p = top+(low[i]-top)*rng.uniform(.65, .96)
                    tree(m, *p, 9.1, min(span*.061, rng.uniform(42, 82)), rng)
            mask.area(q)
            break
    # Irregular little copses fill gaps between ridges and planted streets.
    for x, y, a, b, t in FIELDS:
        for _ in range(8):
            cx = x + rng.uniform(-a*.85, a*.85)
            cy = y + rng.uniform(-b*.85, b*.85)
            if not mask.free((cx, cy), 124):
                continue
            for j in range(rng.randint(3, 6)):
                p = (cx+rng.uniform(-184, 184), cy+rng.uniform(-144, 144))
                if mask.free(p, 64):
                    tree(m, *p, 9., rng.uniform(38, 83), rng)
                    mask.area(rect(*p, 115, 115))


def house(m, x, y, w, d, t, top, wall, roof, gable=False):
    """A small folded roof, open at the bottom where it enters the terrain."""
    q = rect(x, y, w, d, t)
    m.sides(wall, q, 9., top)
    if not gable:
        m.pad(roof, q, top)
        return
    a, b = (np.array(q[0])+q[3])/2, (np.array(q[1])+q[2])/2
    crest = min(79., top+min(w, d)*.21)
    m.skin(roof, [(*q[0], top), (*q[1], top), (*b, crest), (*a, crest)])
    m.skin(roof, [(*q[2], top), (*q[3], top), (*a, crest), (*b, crest)])
    m.skin(wall, [(*q[1], top), (*q[2], top), (*b, crest)])
    m.skin(wall, [(*q[3], top), (*q[0], top), (*a, crest)])


def airport(m, mask):
    # Logan's projecting runways, airside service roads and terminal fingers.
    runways = [
        (1730, 3920, 2560, 170, -9), (1170, 4310, 2000, 170, 62),
        (1270, 3600, 1810, 142, -34)]
    for j, (x, y, w, d, t) in enumerate(runways):
        u = np.array([cos(radians(t)), sin(radians(t))])
        v = np.array([-u[1], u[0]])
        z = 13.1+2.65*j
        m.pad('Steel', rect(x, y, w, d, t), z)
        m.pad('Asphalt', rect(x, y, w*.974, d*.85, t), z+.74)
        for i in range(13):
            p = (x, y) + u*w*((i-6)/16)
            m.pad('Ivory', rect(*p, w*.035, 12, t), z+1.5)
        for s in (-1, 1):
            for i in range(-2, 3):
                p = (x, y) + s*u*w*.434+i*v*d*.153
                m.pad('Ivory', rect(*p, w*.064, d*.075, t), z+1.5)
        mask.area(rect(x, y, w+105, d+152, t))
    m.pad('Bare', rect(759, 4870, 938, 676, 17), 12.1)
    for x, y in [(520, 4720), (765, 4800), (1010, 4880)]:
        house(m, x, y, 101, 338, 17, 28, 'Steel', 'Sand')
    house(m, 710, 5010, 864, 151, 17, 42, 'Steel', 'Ivory')
    column(m, (1070, 5160), 11, 41, 39, 'Ivory', None, 7, .7)
    column(m, (1070, 5160), 52, 18, 61, 'Blue', 'Gold', 7)
    mask.area(rect(759, 4870, 1155, 843, 17))
    for x, y, t in [(2350, 4050, -9), (665, 4670, 109), (882, 4736, 109)]:
        u = np.array([cos(radians(t)), sin(radians(t))])
        v = np.array([-u[1], u[0]])
        outline = [(x, y)+u*a+v*b for a, b in [
            (149, 0), (131, 13), (58, 14), (-36, 135), (-62, 133),
            (3, 13), (-88, 10), (-124, 48), (-144, 47), (-125, 0),
            (-144, -47), (-124, -48), (-88, -10), (3, -13), (-62, -133),
            (-36, -135), (58, -14), (131, -13)]]
        m.plate('Ivory', outline, 23)
        m.pad('Tile', rect(*((x, y)-u*91), 39, 19, t), 26)


def center(m, mask):
    # Stepped, gilt roof pins around the railway terminal and financial core.
    # Small highlights keep the city legible without competing with pickups.
    for i, (x, y, w, d, h, t) in enumerate([
        (-2630, 3990, 193, 217, 78, 21), (-2830, 4100, 115, 140, 62, 21),
        (-2600, 4260, 168, 133, 68, 17), (-2470, 3500, 156, 208, 70, -13),
        (-2640, 3280, 131, 170, 74, -12), (-2480, 3770, 189, 140, 53, 21),
        (-1920, 3800, 160, 176, 58, -8), (-1950, 4080, 145, 213, 67, -8),
        (-1950, 4350, 142, 169, 62, -8), (-2810, 4480, 150, 164, 48, 27),
        (-2060, 4700, 159, 193, 53, 22), (-3250, 2560, 160, 193, 65, 20),
        (-3570, 2630, 176, 179, 77, 20), (-4000, 2520, 179, 160, 69, 21),
        (-4250, 2440, 137, 160, 74, 21), (-4650, 2440, 171, 158, 58, 21),
        (-1410, 2310, 229, 177, 50, 17), (-1150, 2530, 160, 131, 55, 27),
        (-920, 2430, 144, 184, 61, 27), (-3090, 5630, 193, 168, 70, -5)]):
        if not mask.free((x, y), 68):
            continue
        key = ['Ivory', 'Tile', 'Sand', 'Blue'][i % 4]
        house(m, x, y, w, d, t, h*.68, key, 'Steel')
        crown = rect(x, y, w*.70, d*.72, t)
        m.sides('Ivory' if i % 3 else 'Blue', crown, h*.68, h)
        m.pad('Gold' if i % 3 == 0 else 'Ivory', crown, h)
        m.pad('Tile' if i % 3 else 'Sand', rect(x, y, w*.44, d*.32, t), h+1.7)
        mask.area(rect(x, y, w+45, d+50, t))
    # Garden paths, Common and a miniature Fenway diamond.
    common = [(-3390, 3410), (-3210, 3070), (-2780, 3030), (-2720, 3420),
              (-2910, 3770), (-3090, 3640)]
    m.plate('Meadow', common, 14)
    m.strip('Ivory', common, 25, 16, True)
    for i, p in enumerate(common):
        m.strip('Sand', [p, (-3020, 3360)], 28, 17+i*.26)
    column(m, (-3020, 3360), 14, 10, 79, 'Steel', 'Enamel', 10)
    mask.area(common)
    x, y = -5560, 1400
    field = ellipse(x, y, 419, 337, 24, 15)
    mask.area(field)
    m.plate('Meadow', field, 17, 8)
    m.strip('Pine', field, 89, 20, True)
    m.strip('Ivory', field, 21, 23, True)
    m.pad('Gold', rect(x, y, 220, 220, 37), 20.5)
    m.pad('Meadow', rect(x, y, 143, 143, 37), 22.3)
    for p in rect(x, y, 201, 201, 37):
        m.pad('Ivory', rect(*p, 34, 34, 37), 23.8)
    house(m, x+74, y-271, 443, 54, 15, 48, 'Enamel', 'Gold')
    # Broad wharf roofs echo the fan of wooden piers in the land outline.
    for i, (x, y) in enumerate([(-1090, 3055), (-917, 2963), (-549, 2616), (-226, 2734)]):
        house(m, x, y, 74, 236, -27, 33, 'Steel', 'Tile' if i % 2 else 'Ivory', True)
        mask.area(rect(x, y, 108, 305, -27))
    # A crenellated pentagonal battery and the terminal rotary at Castle Island.
    x, y = 1320, 1778
    ring = [(x+r*cos(t), y+r*sin(t))
            for i in range(10) for t, r in [(i*pi/5+.14, 169 if i % 2 == 0 else 118)]]
    mask.area(ellipse(x, y, 314, 263))
    m.plate('Meadow', ring, 25, 9, 'Steel')
    m.strip('Tile', ring, 64, 28, True)
    m.strip('Sand', ring, 17, 30, True)
    for j in range(0, 10, 2):
        column(m, ring[j], 12, 31, 36, 'Tile', 'Sand', 5)
    column(m, (1030, 1710), 11, 12, 122, 'Steel', 'Ivory', 12)
    column(m, (1030, 1710), 23, 3, 93, 'Gold', 'Gold', 12)
    column(m, (1030, 1710), 26, 5, 49, 'Pine', 'Meadow', 12)
    # A shallow rail fan and cargo sidings at the eastern end of the docks.
    for j in range(3):
        y = 2445-j*82
        m.strip('Steel', [(-364, 2340), (-120, y), (171, y)], 27, 14+j*.6)
        for i in range(3):
            x = -76+i*89
            m.pad(('Blue', 'Tile', 'Gold')[(i+j) % 3], rect(x, y, 76, 47), 17)
    mask.area(rect(-10, 2372, 488, 229))


# Neighborhood frames in local east/north coordinates. Grid direction and
# density change across the harbor, industrial shore and outer town centers.
TOWNS = [
    (-2690, 3710, 8, 9, 16, 202), (-4140, 2690, 8, 4, 18, 221),
    (-1460, 1500, 9, 6, -11, 240), (-3510, 1150, 8, 6, 38, 272),
    (-2840, 5970, 9, 5, -10, 239), (-5270, 4830, 10, 5, -26, 280),
    (-7370, 5860, 9, 6, 30, 330), (-720, 5530, 6, 4, 21, 277),
    (890, 7400, 5, 4, -33, 364), (4150, 5900, 6, 5, -18, 264),
    (-3300, -910, 7, 7, 27, 295), (-2060, -2980, 6, 4, 17, 302),
    (-6100, 1050, 6, 5, -20, 366), (-8210, 1820, 7, 5, -8, 334),
    (-11000, 2430, 6, 4, 21, 390), (-11610, 5380, 7, 4, -17, 365),
    (-10060, 7690, 6, 4, 22, 425), (-5980, 9530, 6, 5, -32, 370),
    (-2120, 8970, 7, 4, -14, 351), (780, 8840, 5, 5, 22, 347),
    (4300, 9660, 5, 3, 32, 371), (8680, 12600, 6, 5, 19, 392),
    (-8540, 12160, 6, 5, 14, 371), (-12400, 11180, 7, 5, 23, 473),
    (-12600, -2250, 7, 6, -10, 393), (-9380, -2060, 6, 6, 17, 444),
    (-6810, -3690, 6, 5, -17, 362), (-9190, -5660, 8, 4, 23, 432),
    (-5470, -5340, 6, 5, -12, 325), (-2280, -5060, 6, 4, 21, 293),
    (-820, -6610, 6, 5, 11, 317), (-1940, -8100, 6, 5, -25, 346),
    (360, -8380, 6, 5, 21, 368), (350, -10200, 8, 5, -18, 412),
    (-5190, -8050, 6, 4, -28, 407), (-7940, -9240, 5, 4, 37, 346),
    (-11750, -9450, 6, 6, 23, 389), (3610, -7880, 7, 4, -11, 405),
    (5480, -7140, 5, 4, -31, 358), (6860, -8500, 7, 4, 21, 379),
    (9370, -9400, 6, 6, -19, 425), (10840, -6070, 4, 5, 31, 330),
    (5700, -11120, 8, 4, 13, 426), (1040, -3550, 4, 2, -14, 282)]


def neighborhoods(m, mask, rng):
    for cx, cy, nx, ny, angle, step in TOWNS:
        t = radians(angle)
        u = np.array([cos(t), sin(t)])*step
        v = np.array([-u[1], u[0]])*.82
        plots = {}
        for i in range(nx):
            for j in range(ny):
                x, y = (cx, cy) + (i-(nx-1)*.5)*u + (j-(ny-1)*.5)*v
                if not mask.free((x, y), step*.31):
                    continue
                plots[i, j] = (x, y)
        for (i, j), (x, y) in plots.items():
            dense = step < 300
            # Only connect two adjacent developed plots. This keeps roads
            # out of water, on their banks and off the park contours.
            if (i+1, j) in plots:
                m.strip('Ivory', [(x, y)-.45*u-.5*v, (x, y)+.55*u-.5*v], 19, 12.66)
            if (i, j+1) in plots:
                m.strip('Bare', [(x, y)-.5*u-.45*v, (x, y)-.5*u+.55*v], 17, 12.31)
            if rng.random() < (.052 if dense else .14):
                color = rng.choice(('Pine', 'Sage', 'Meadow'))
                m.pad(color, rect(x, y, step*.78, step*.62, angle), 12.05)
                for k in (-1, 1):
                    p = (x, y)+u*.17*k
                    tree(m, *p, 11, rng.uniform(29, 62), rng)
            else:
                m.pad(rng.choice(('Sand', 'Sage', 'Sage', 'Bare', 'Meadow')),
                      rect(x, y, step*.81, step*.66, angle), 12.05)
                w = step*rng.uniform(.45, .68)
                d = step*rng.uniform(.29, .50)
                wall = rng.choice(('Sand', 'Ivory', 'Tile', 'Bare', 'Steel'))
                roof = rng.choice(('Blue', 'Ivory', 'Tile', 'Tile', 'Brick', 'Steel', 'Pine'))
                height = rng.uniform(30, 61) if dense else rng.uniform(24, 40)
                if dense and rng.random() < .28:
                    house(m, x, y, w, d, angle, height, wall, roof)
                    m.pad('Sand', rect(x, y, w*.57, d*.45, angle), height+1.4)
                else:
                    house(m, x, y, w, d, angle, height, wall, roof, True)
            mask.area(rect(x, y, step*.91, step*.76, angle))


def frontage(m, mask, rng):
    """Follow the street tangents with short, attached rows of shops."""
    paths = [
        [(-7170, 1680), (-5740, 1780), (-3990, 2200), (-2960, 2800)],
        [(-7190, 2050), (-5620, 2510), (-3990, 2770), (-2920, 3090)],
        [(-6900, 3700), (-4560, 4070), (-3730, 4890), (-3310, 5650)],
        [(-8270, 5830), (-7230, 5250), (-6050, 4750), (-5160, 4250)],
        [(-7390, 6930), (-6020, 7030), (-4400, 6350), (-2240, 5900)],
        [(-3960, 220), (-3100, 50), (-1710, 850), (140, 1200)],
        [(-6230, -1040), (-4130, -610), (-2780, -90), (-2000, 960)],
        [(-2780, 1030), (-3650, -1420), (-3570, -3200), (-2460, -5480)],
        [(-2130, 2020), (-1190, 2350), (260, 2350)],
        [(-2380, 2100), (-4000, 1510), (-5000, 590), (-5650, -600)],
        [(-2060, -9320), (-1980, -8200), (-570, -7950), (210, -7200)],
        [(-1590, -5200), (-2900, -4300), (-4400, -3880), (-5100, -2770)],
        [(-720, -7110), (-240, -8400), (160, -8960), (1860, -9560)],
        [(-1450, 9400), (1350, 10230), (3550, 10850)],
    ]
    tracks = [soften(path) for path in paths]
    for index, path in enumerate(tracks):
        for a, b in zip(path, path[1:]):
            count = max(1, round(dist(a, b)/232))
            gap = (np.asarray(b)-a)/count
            for j in range(count):
                # Skip segments that would paint over a park or an existing lot.
                p, q = a+gap*j, a+gap*(j+1)
                if all(mask.free(c, 22) for c in (p, (p+q)*.5, q)):
                    m.strip('Sand', [p, q], 29, 12.63+index*.03)
    candidates = []
    for path, setback in ([(p, 104) for p in tracks] +
                          [(soften(p), 160) for p in AVENUES] +
                          [(soften(p, 2), 226) for p in TRUNKS]):
        for a, b in zip(path, path[1:]):
            t = np.asarray(b)-a
            length = np.linalg.norm(t)
            if length < 134:
                continue
            tangent = t/length
            left = np.array((-tangent[1], tangent[0]))
            step = 240 if length > 1300 else 190
            for j in range(round(length/step)):
                for sign in (-1, 1):
                    x, y = a + tangent*((j+.5)*step) + sign*left*setback
                    downtown = hypot((x+2440)*.90, y-3120)
                    if downtown > 6210 and rng.random() < .69:
                        continue
                    w, d = rng.uniform(106, 176), rng.uniform(79, 123)
                    candidates.append((downtown+rng.uniform(-1950, 1950),
                                       x, y, w, d, degrees(np.arctan2(t[1], t[0]))))
    made = 0
    for _, x, y, w, d, angle in sorted(candidates):
        if not mask.free((x, y), 79):
            continue
        q = rect(x, y, w+40, d+44, angle)
        if not all(mask.free(p) for p in q):
            continue
        h = rng.uniform(26, 50)
        roof = rng.choice(('Bare', 'Tile', 'Ivory', 'Sand', 'Blue', 'Brick'))
        house(m, x, y, w, d, angle, h, 'Steel', roof)
        if rng.random() < .62:
            m.pad('Sand' if roof != 'Sand' else 'Steel',
                  rect(x, y, w*.51, d*.42, angle), h+1.8)
        mask.area(q)
        made += 1
        if made == 491:
            break


def outcrops(m, mask, rng):
    """Drumlin crests, inset rims and minute tree silhouettes on the islands."""
    for x, y, a, b, angle in [
        (5320, -525, 780, 236, 57), (1690, -1070, 622, 282, 42),
        (5950, 2970, 634, 233, -55), (3550, 112, 315, 201, 68),
        (8440, 570, 376, 132, -54), (7440, 292, 176, 128, -18),
        (3500, -3300, 347, 218, -31), (4640, -2580, 346, 187, 61),
        (7520, -2950, 356, 136, 40), (10840, 7860, 342, 196, 52),
        (9160, 1450, 118, 68, 64), (6750, 9170, 486, 207, 76),
        (1190, -3540, 510, 246, -10), (9300, -1960, 360, 165, -43),
        (4270, 5380, 454, 213, 23), (5710, -4930, 310, 175, 26)]:
        q = fit(mask, x, y, a, b, angle, 12, 8, .18)
        if not q:
            continue
        m.plate('Sage', q, 22, 9, 'Sand')
        m.strip('Ivory', q, 19, 23, True)
        high = ((np.asarray(q)-(x, y))*.67+(x, y)).tolist()
        m.plate('Meadow', high, 36, 22, 'Pine')
        mask.area(q)
        for _ in range(min(8, round(a/71))):
            t = rng.uniform(-.68, .68)
            edge = np.array(high[0 if t >= 0 else 6])
            p = (x, y) + abs(t)*(edge-(x, y))
            tree(m, *p, 34, rng.uniform(23, 53), rng)
    for x, y, a, b, t in FIELDS:
        for _ in range(4):
            px = x+rng.uniform(-.66, .66)*a
            py = y+rng.uniform(-.68, .68)*b
            if not mask.free((px, py), 74):
                continue
            for j in range(6):
                angle = radians(t) + rng.uniform(-.35, .35)
                p = px+104*j*cos(angle), py+104*j*sin(angle)
                if mask.free(p, 62):
                    tree(m, *p, 9., rng.uniform(40, 84), rng)
                    mask.area(rect(*p, 105, 105))


def shipping(m):
    """Short freighters, pilot houses and painted container loads."""
    for x, y, t, scale in [(2830, 2250, -15, .75), (6820, 1890, 26, .85),
                            (9660, 3470, -152, .9), (1000, -130, 3, .83),
                            (3300, -6400, -41, .66), (7930, 6000, -49, .9)]:
        u = np.array([cos(radians(t)), sin(radians(t))])*scale
        v = np.array([-u[1], u[0]])

        def at(a, b):
            return tuple((x, y)+a*u+b*v)

        q = [at(a, b) for a, b in [(-293, -62), (-242, -83), (174, -83),
                                     (239, -55), (301, 0), (239, 55),
                                     (174, 83), (-242, 83), (-293, 62)]]
        m.sides('Brick', q, 1.4, 16)
        m.pad('Sand', q, 16)
        house(m, *at(-190, 0), 97*scale, 143*scale, t, 43, 'Ivory', 'Ivory')
        m.pad('Blue', rect(*at(-190, 0), 48*scale, 93*scale, t), 44.8)
        for j in range(4):
            for i in (-1, 1):
                key = ('Blue', 'Tile', 'Pine', 'Gold')[(j+i) % 4]
                m.pad(key, rect(*at(-68+j*73, 36*i), 67*scale, 59*scale, t), 17.5)
        for i in (-1, 1):
            m.strip('Ivory', [at(129, i*68), at(-294, i*111), at(-484, i*159)], 14, 5.3)


def make():
    """Return scenery at the cell origin. There are no writes or game calls."""
    source = json.loads(SOURCE.read_text(encoding='utf8'))
    outlines = shores(source['rings_m'])
    mask = Mask()
    for q in outlines:
        mask.area(q, 1)
    board = Sheet('Boston')
    ocean(board, outlines)
    horizon(board, mask, random.Random(1614))
    harbor(board, mask, random.Random(1773))
    fields(board, mask)
    streets(board, mask)
    waterways(board, mask)
    airport(board, mask)
    center(board, mask)
    woods(board, mask, random.Random(1893))
    neighborhoods(board, mask, random.Random(1901))
    frontage(board, mask, random.Random(1742))
    outcrops(board, mask, random.Random(1946))
    shipping(board)
    for parts in board.parts.values():
        for p, _, _ in parts:
            p[:, :2] += SHIFT
    return [board]
