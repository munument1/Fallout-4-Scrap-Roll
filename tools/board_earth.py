"""The orbital atlas for Scrap Roll.

make() returns scenery in game units at the origin. X east, Y north, Z up.
The caller supplies the level collision plane, a dark sky and all pickups.
The floor, orbital model, satellites, compass and markers are original meshes.
Physical geography is derived from public-domain Natural Earth data. See
art/earth-land.json for source URLs, input hashes, units and simplification.
"""
from __future__ import annotations

import json
import random
from math import ceil, cos, hypot, pi, radians, sin, sqrt, tau

import numpy as np

from kit import Model, ROOT, SIZE, X, Y, Z, V, cross, rx, ry, rz, unit
from models import ell, flat
from districts import clean, triangulate


GEOGRAPHY = ROOT / "art/earth-land.json"
BOSTON = (-4372, 5543)
SEA, SHOAL, GREEN = "Visor", "Enamel", "Green"
SAND, ICE, ROCK = "Gold", "Ivory", "Concrete"
SIGNAL, RED, METAL = "Orange", "Flare", "Steel"


def project(lon, lat):
    """Broad central meridians keep the continents legible from a low camera."""
    x = 67. * lon * (1. - .18 * sin(radians(lat)) ** 2)
    y = 132. * lat * (1. - .056 * (lon / 180.) ** 2)
    return x, y


def _face(m, k, points, period=1920., normals=None):
    # World aligned texture coordinates for all horizontal and vertical panels.
    # Always choose a projection with a healthy determinant on slim triangles.
    p = np.asarray(points, float)
    n = cross(p[1] - p[0], p[2] - p[0])
    d = int(np.argmax(np.abs(n)))
    uv = p[:, ((d + 1) % 3, (d + 2) % 3)] * (SIZE[k] / period)
    m.face(k, p, uv, normals)


def _xy(m, k, z, points):
    _face(m, k, [(x, y, z) for x, y in points])


def _land(m, k, path, z, rim=None):
    ring = clean(path)
    for a, b, c in triangulate(ring):
        tri = (ring[a], ring[b], ring[c])
        _xy(m, k, z, tri)
    if rim:
        for (x, y), (u, v) in zip(ring, ring[1:] + ring[:1]):
            _face(m, rim, [(x, y, 1.), (u, v, 1.), (u, v, z), (x, y, z)])


def _stroke(m, k, a, b, width, z):
    x, y = a
    u, v = b
    s = .5 * width / hypot(u - x, v - y)
    dx, dy = s * (v - y), s * (x - u)
    _xy(m, k, z, [(x + dx, y + dy), (u + dx, v + dy),
                  (u - dx, v - dy), (x - dx, y - dy)])


def _path(m, k, points, width, z):
    """A continuous engraving with joined corners and square ends."""
    points = np.asarray(points, float)
    delta = np.diff(points, axis=0)
    normal = delta[:, ::-1] * V(1., -1.) / np.linalg.norm(delta, axis=1)[:, None]
    closed = np.allclose(points[0], points[-1])
    previous = None
    for i, p in enumerate(points):
        a = normal[i - 1 if i or closed else 0]
        b = normal[i if i < len(normal) else 0 if closed else -1]
        v = (a + b) * (.5 * width / max(.5, 1. + a @ b))
        edge = (p + v, p - v)
        if previous:
            _xy(m, k, z, [previous[0], edge[0], edge[1], previous[1]])
        previous = edge


def _curve(path, closed=False):
    """One pass of corner cutting, keeping endpoints on open paths."""
    q = []
    if not closed:
        q.append(path[0])
    for a, b in zip(path, path[1:] + path[:int(closed)]):
        q.extend([tuple(.75 * x + .25 * y for x, y in zip(a, b)),
                  tuple(.25 * x + .75 * y for x, y in zip(a, b))])
    if not closed:
        q.append(path[-1])
    return q


def _arc(m, k, center, r, width, z, start=0., end=360., n=48):
    x, y = center
    last = None
    for i in range(n + 1):
        t = radians(start + (end - start) * i / n)
        pair = [(x + q * cos(t), y + q * sin(t)) for q in (r - width * .5, r + width * .5)]
        if last:
            _xy(m, k, z, [*last, *pair[::-1]])
        last = pair


def _simplify(ring, threshold):
    """Iterative Douglas-Peucker simplification on the projected coastline."""
    q = list(ring)
    cut = max(range(len(q)), key=lambda i: (q[i][0] - q[0][0]) ** 2 + (q[i][1] - q[0][1]) ** 2)
    stack = [(0, cut), (cut, len(q))]
    keep = {0, cut}
    q.append(q[0])
    while stack:
        lo, hi = stack.pop()
        x, y = q[lo]
        a, b = q[hi]
        dx, dy = a - x, b - y
        n2 = dx * dx + dy * dy
        best, where = threshold ** 2, None
        for i in range(lo + 1, hi):
            u, v = q[i]
            t = min(1., max(0., ((u - x) * dx + (v - y) * dy) / max(n2, 1.e-9)))
            d2 = (u - x - t * dx) ** 2 + (v - y - t * dy) ** 2
            if d2 > best:
                best, where = d2, i
        if where is not None:
            keep.add(where)
            stack.extend(((lo, where), (where, hi)))
    return [q[i] for i in sorted(keep)] if len(keep) > 2 else ring


def _water():
    m = Model("MapEarthOcean")
    m.begin()
    edge = 12420.
    # The visible playing field extends a little past the collision boundaries.
    _xy(m, SEA, 1., [(-edge, -edge), (edge, -edge), (edge, edge), (-edge, edge)])
    # A rolled edge outside the four rails. Reuse the same corner coordinates
    # on each side to keep the distant silhouette closed at every bearing.
    for side in range(4):
        mat = rz(90 * side)
        prev = None
        for r, h in [(edge, 1.), (12600., -4.), (13900., -150.), (15600., -610.),
                     (17100., -1420.), (18400., -2630.)]:
            row = [mat @ V(x, -r, h) for x in (-r, r)]
            if prev:
                _face(m, SEA, [*row, *prev[::-1]])
            prev = row
    for degree in range(-180, 181, 15):
        path = [project(degree, lat) for lat in range(-90, 91, 6)]
        for a, b in zip(path, path[1:]):
            _stroke(m, SHOAL, a, b, 14. if degree % 30 else 21., 3.)
    for degree in range(-90, 91, 15):
        path = [project(lon, degree) for lon in range(-180, 181, 10)]
        for a, b in zip(path, path[1:]):
            _stroke(m, SHOAL, a, b, 17. if degree % 30 else 25., 3.)
    for x in range(-11900, 11901, 160):
        _stroke(m, SAND, (x - 38., 0.), (x + 38., 0.), 16., 5.)
    # A brass survey scale follows the playable perimeter. It is kept distinct
    # from the orange target, even when seen close to the edge of the board.
    for i in range(4):
        r = rz(i * 90)[:2, :2]
        for h, width, k in [(12264., 36., SAND), (12370., 52., SHOAL), (12116., 14., SHOAL)]:
            _stroke(m, k, r @ V(-h, h), r @ V(h, h), width, 23.)
        for tick in range(-49, 50):
            x = tick * 240
            a = r @ V(x, 12234.)
            b = r @ V(x, 12234. - (195. if tick % 5 == 0 else 75.))
            _stroke(m, ICE if tick % 5 == 0 else SAND, a, b, 26. if tick % 5 == 0 else 14., 25.)
    return m


def _shelf(m, q):
    """A turquoise woodcut border beneath each green or ice-covered plate."""
    coast = _simplify(q, 125.)
    # A single continuous stroke. Bevel the outside of sharp corners.
    for j, (x, y) in enumerate(coast):
        u, v = coast[j - 1]
        a, b = coast[(j + 1) % len(coast)]
        d = hypot(x - u, y - v)
        e = hypot(a - x, b - y)
        if d < .01 or e < .01:
            continue
        w = 155.
        tx, ty = (y - v) / d * w, (u - x) / d * w
        nx, ny = (b - y) / e * w, (x - a) / e * w
        _xy(m, SHOAL, 4., [(u - tx, v - ty), (u + tx, v + ty), (x + tx, y + ty), (x - tx, y - ty)])
        if tx * ny - ty * nx > 1.:
            _xy(m, SHOAL, 4., [(x, y), (x + tx, y + ty), (x + nx, y + ny)])


def _continents(data):
    m = Model("MapEarthLand")
    m.begin()
    for poly in data["land"]:
        coast = [project(x, y) for x, y in poly]
        path = _simplify(coast, 23.)
        _shelf(m, path)
        lat = sum(y for x, y in poly) / len(poly)
        snow = (lat < -60 or lat > 69 or
                min(y for x, y in poly) > 59 and min(x for x, y in poly) > -75 and max(x for x, y in poly) < -10)
        _land(m, ICE if snow else GREEN, path, 15., ROCK if snow else SAND)
    for poly in data["lakes"]:
        _land(m, SEA, _simplify([project(x, y) for x, y in poly], 29.), 19.)
    return m


# Inlaid brass, with intentionally hand-cut shapes. These illustrate the desert
# belts and major mountain systems. Only the coast and lakes are sourced data.
_DESERTS = (
    [(-16, 23), (-11, 27), (-4, 31), (6, 33), (10, 29), (15, 30), (19, 28),
     (23, 30), (31, 29), (34, 23), (38, 18), (30, 17), (28, 14), (19, 15),
     (15, 17), (8, 14), (1, 14), (-4, 16), (-13, 16)],
    [(36, 29), (40, 32), (43, 28), (47, 26), (50, 23), (55, 23), (58, 20),
     (49, 16), (44, 16), (42, 21)],
    [(116, -24), (121, -21), (128, -20), (136, -23), (140, -21), (144, -25),
     (141, -31), (134, -29), (128, -30), (119, -30)],
    [(-118, 35), (-115, 39), (-111, 38), (-108, 36), (-104, 36), (-101, 31),
     (-104, 26), (-109, 28), (-111, 32)],
    [(78, 43), (88, 44), (93, 43), (102, 45), (111, 45), (114, 42),
     (108, 40), (102, 39), (92, 41), (86, 39), (80, 39)],
    [(14, -18), (20, -19), (23, -18), (25, -24), (22, -29), (17, -27)],
    [(47, 34), (53, 35), (60, 33), (63, 28), (56, 28), (49, 31)],
)

_RANGES = (
    [(-147, 63), (-139, 61), (-132, 58), (-126, 54), (-119, 51), (-116, 47), (-111, 43), (-108, 39), (-106, 35)],
    [(-78, 5), (-77, 1), (-76, -5), (-75, -10), (-72, -15), (-68, -20),
     (-68, -26), (-69, -31), (-70, -37), (-71, -42), (-70, -47)],
    [(68, 35), (74, 35), (79, 32), (84, 30), (89, 30), (93, 31), (99, 30), (103, 28)],
    [(3, 45), (7, 46), (11, 47), (15, 47), (19, 46)],
    [(36, 5), (36, 0), (35, -5), (33, -10), (32, -15)],
    [(147, -25), (149, -29), (148, -35)],
    [(57, 53), (58, 58), (60, 63), (62, 66)],
)


# Selected rivers, traced in broad illustrative bends rather than survey detail.
_RIVERS = (
    [(-74, -5), (-70, -4), (-68, -4.5), (-63, -3), (-60, -3.6), (-57, -2), (-54, -2), (-50, 0)],
    [(-65, -13), (-65, -10), (-62, -8), (-60, -3.6)],
    [(-93, 47), (-91, 44), (-91, 41), (-90, 38), (-90, 35), (-91, 32), (-89, 29)],
    [(-106, 47), (-102, 48), (-100, 44), (-96, 42), (-95, 39), (-90, 38)],
    [(31, 30.8), (31, 28), (33, 26), (32, 23), (31, 20), (34, 18), (33, 15), (31, 10),
     (29, 9), (32, 5), (31, 2), (33, 0)],
    [(29, -10), (26, -5), (26, 1), (20, 2), (18, -1), (16, -3), (12, -6)],
    [(100, 32), (102, 28), (106, 29), (111, 31), (114, 29), (118, 31), (121, 31)],
    [(31, 57), (38, 58), (45, 56), (49, 55), (50, 52), (44, 49), (48, 46)],
    [(84, 50), (82, 55), (83, 59), (73, 61), (67, 63), (66, 66)],
)


def _relief():
    m = Model("MapEarthRelief")
    m.begin()
    for plate in _DESERTS:
        _land(m, SAND, [project(*p) for p in _curve(plate, True)], 18.)
    for line in _RIVERS:
        _path(m, SHOAL, [project(*p) for p in _curve(_curve(line))], 37., 21.)
    rng = random.Random(1207)
    for chain in _RANGES:
        for lon, lat in chain:
            x, y = project(lon, lat)
            r = rng.uniform(124., 198.)
            foot = [V(x + r * cos(i * tau / 5.), y + 1.31 * r * sin(i * tau / 5.), 16.) for i in range(5)]
            peak = V(x + .1 * r, y + .46 * r, rng.uniform(55., 68.))
            for j, b in enumerate(foot):
                a = foot[j - 1]
                u, v = peak * .55 + a * .45, peak * .55 + b * .45
                _face(m, (ROCK, ROCK, SAND, METAL, ROCK)[j], [a, b, v, u])
                _face(m, ICE, [u, v, peak])
    return m


def _compass(m, x, y, r):
    _arc(m, SHOAL, (x, y), .92 * r, 48., 7., n=84)
    for i in range(32):
        a = i * tau / 32.
        dx, dy = cos(a), sin(a)
        p = V(x, y)
        v = V(dx, dy) * r
        _stroke(m, SAND if i % 4 else ICE, p + v * .89, p + v * (.83 if i % 2 else .77), 19., 9.)
        if i % 4:
            continue
        tip = p + v * (1. if i % 8 == 0 else .66)
        b = V(-dy, dx) * r * .131
        for s, k in [(-1, ICE), (1, SAND)]:
            _xy(m, k, 11. if i % 8 else 13., [p, tip, p + v * .21 + s * b][::s])
    _arc(m, SEA, (x, y), .111 * r, 68., 15.)
    _arc(m, SAND, (x, y), .111 * r, 31., 17.)
    y += r * 1.22
    # Engraved N.
    for a, b in [((-68, -90), (-68, 90)), ((-68, 90), (68, -90)), ((68, -90), (68, 90))]:
        _stroke(m, ICE, (x + a[0], y + a[1]), (x + b[0], y + b[1]), 31., 12.)


def _target(m):
    x, y = BOSTON
    for angle in range(0, 360, 90):
        _arc(m, SEA, BOSTON, 878., 116., 21., angle + 10, angle + 80, 21)
        _arc(m, SAND, BOSTON, 878., 59., 25., angle + 11, angle + 79, 21)
        _arc(m, ICE, BOSTON, 963., 20., 27., angle + 11, angle + 79, 21)
        mat = rz(angle)[:2, :2]
        for dz, width, k, radius in [(22., 152., SEA, 792.), (26., 98., SIGNAL, 792.)]:
            _path(m, k, [BOSTON + mat @ V(radius + abs(s) * 202., s * 157.)
                         for s in (-1, 0, 1)], width, dz)
        for s in range(-2, 3):
            r = rz(angle + s * 5.5)[:2, :2]
            _stroke(m, SAND if s else ICE, BOSTON + r @ V(1105., 0.),
                    BOSTON + r @ V(1146. if s else 1235., 0.), 39., 27.)
    # A compact engraved wordmark off the coast, clear of the city pickup.
    lettering = {
        "B": [(0, 0), (4, 0), (5, 1), (5, 3), (4, 4),
              (5, 5), (5, 7), (4, 8), (0, 8), (0, 0)],
        "O": [(0, 1), (1, 0), (4, 0), (5, 1), (5, 7), (4, 8), (1, 8), (0, 7), (0, 1)],
        "S": [(5, 8), (1, 8), (0, 7), (0, 5), (1, 4), (4, 4), (5, 3), (5, 1), (4, 0), (0, 0)],
        "N": [(0, 0), (0, 8), (5, 0), (5, 8)],
    }
    left, base, scale = x + 1155., y - 936., 47.
    for k, z, weight in ((SEA, 23., 101.), (ICE, 26., 60.)):
        for i, letter in enumerate("BOSTON"):
            org = V(left + 8 * i * scale, base)
            lines = [[(0, 8), (6, 8)], [(3, 8), (3, 0)]] if letter == "T" else [lettering[letter]]
            if letter == "B":
                lines.append([(0, 4), (4, 4)])
            for line in lines:
                _path(m, k, [org + V(*a) * scale for a in line], weight, z)
    _stroke(m, SAND, (x + 752., y - 755.), (left - 30., base - 114.), 28., 24.)
    _stroke(m, SAND, (left - 30., base - 114.), (left + 45.7 * scale, base - 114.), 28., 24.)


def _details():
    m = Model("MapEarthCompass")
    m.begin()
    _compass(m, -9550., -2800., 1240.)
    _target(m)
    # Widely separated dashes suggest airmail routes over the open ocean.
    for a, b, c, count in [
        ((-3280, 5900), (-2100, 7430), (-195, 6620), 15),
        ((-3720, 4580), (-1760, 2900), (-2820, -1600), 26),
        ((-7530, 3900), (-9680, 5550), (-11520, 1990), 19),
        ((2600, -3760), (4240, -7050), (8230, -4220), 23),
        ((-1640, -950), (-1010, -4640), (1480, -4290), 16),
        ((9260, 4960), (10580, 2950), (10400, -395), 18),
    ]:
        def curve(t):
            return (1. - t) ** 2 * V(*a) + 2. * t * (1. - t) * V(*b) + t * t * V(*c)
        for j in range(count):
            _stroke(m, SAND, curve(j / count), curve((j + .47) / count), 34., 7.)
    # Pairs of narrow wave crests give a speed cue even far out at sea.
    rng = random.Random(907)
    for _ in range(255):
        x, y = rng.uniform(-11780, 11780), rng.uniform(-9950, 10100)
        if hypot(x + 9550, y + 2800) < 1500 or hypot(x - BOSTON[0], y - BOSTON[1]) < 1150:
            continue
        s = rng.uniform(.66, 1.46)
        for off in (0., 68.):
            for j in (-1, 1):
                _stroke(m, SHOAL, (x + off + 5. * j, y), (x + off + j * 34. * s, y - 25. * s), 20., 5.)
    return m


_GLOBE = V(2510., 18400., 1520.)
_RADIUS = 4060.
_TILT = rz(-13.) @ ry(-13.) @ rx(19.)


def _normal(lon, lat):
    a, b = radians(lon + 56.), radians(lat)
    return _TILT @ V(sin(a) * cos(b), -cos(a) * cos(b), sin(b))


def _samples(data, step):
    """Average area coverage around each spherical grid point by scanline.
    This mask is for triangulation alone. No texture is generated or loaded.
    """
    f = 4
    width, height = 360 * f, 180 * f
    mask = np.zeros((height, width), np.uint8)
    for kind, value in [("land", 1), ("lakes", 0)]:
        for ring in data[kind]:
            lines = {}
            for (x, y), (u, v) in zip(ring, ring[1:] + ring[:1]):
                if y > v:
                    x, y, u, v = u, v, x, y
                for j in range(ceil(y * f - .5), ceil(v * f - .5)):
                    lon = x + (u - x) * ((j + .5) / f - y) / (v - y)
                    lines.setdefault(j, []).append(ceil(lon * f - .5) + width // 2)
            for j, cuts in lines.items():
                cuts.sort()
                for lo, hi in zip(cuts[::2], cuts[1::2]):
                    mask[j + height // 2, lo:hi] = value
    n = f * step
    mask = np.pad(mask, ((0, 0), (n // 2, n // 2)), mode="wrap")
    mask = np.pad(mask, ((n // 2, n // 2), (0, 0)), mode="edge")
    return mask.reshape(180 // step + 1, n, 360 // step + 1, n).mean((1, 3))


def _globe_tiles(m, data):
    # Use 2-degree samples toward the board and 4 degrees over the far Pacific.
    # Preserve the isthmus of Panama and the narrow Florida peninsula as the
    # coverage filter would otherwise erode them below one grid point.
    coverage = _samples(data, 2)
    for x, y in [(-82, 8), (-80, 8), (-80, 26), (-82, 22), (-76, 20), (-72, 18)]:
        coverage[(90 + y) // 2, (180 + x) // 2] = .68
    xs = [*range(-180, -136, 4), *range(-136, 24, 2), *range(24, 181, 4)]
    ys = [*range(-90, -42, 4), *range(-42, 66, 2), *range(66, 91, 4)]
    def tile(land, nodes):
        lon, lat = sum(u for u, *_ in nodes) / len(nodes), sum(v for _, v, *_ in nodes) / len(nodes)
        if land:
            k = GREEN
            if lat < -60. or lat > 68. or (-62. < lon < -15. and lat > 60.):
                k = ICE
        else:
            k = SHOAL
        normals = np.array([n for u, v, d, n in nodes])
        p = _GLOBE + normals * _RADIUS
        uv = np.array([(u, v) for u, v, *_ in nodes]) * SIZE[k] / 33.
        m.face(k, p, uv, normals)

    def triangle(q):
        # Cut each mixed triangle once along a shared contour. Interpolate on
        # the chord so both materials share exactly the same silhouette.
        flags = [a[2] > .48 for a in q]
        if all(flags) or not any(flags):
            tile(flags[0], q)
            return
        first = next(j for j in range(3) if flags[j] != flags[j - 1] and flags[j] != flags[(j + 1) % 3])
        a, b, c = q[first], q[(first + 1) % 3], q[first - 1]
        def split(u):
            t = min(.92, max(.08, (.48 - a[2]) / (u[2] - a[2])))
            return tuple(x * (1. - t) + y * t for x, y in zip(a, u))
        ab, ac = split(b), split(c)
        tile(flags[first], (a, ab, ac))
        tile(not flags[first], (ab, b, c, ac))

    prev = None
    for j, lat in enumerate(ys):
        row = [(lon, lat, coverage[(90 + lat) // 2, (180 + lon) // 2], _normal(lon, lat)) for lon in xs]
        if prev:
            for i in range(len(row) - 1):
                a, b, c, d = prev[i], prev[i + 1], row[i + 1], row[i]
                if d[2] > .48 and b[2] > .48 and a[2] < .48 and c[2] < .48:
                    triangle((a, b, d))
                    triangle((b, c, d))
                    continue
                if j > 1:
                    triangle((a, b, c))
                if lat < 90:
                    triangle((a, c, d))
        prev = row

    def inlay(a, b, c):
        # Subdivide long chords before wrapping the brass desert plates.
        q = (a, b, c)
        sizes = [hypot(x[0] - y[0], x[1] - y[1]) for x, y in ((a, b), (b, c), (c, a))]
        if max(sizes) > .155:
            i = sizes.index(max(sizes))
            a, b, c = q[i], q[(i + 1) % 3], q[i - 1]
            mid = (.5 * (a[0] + b[0]), .5 * (a[1] + b[1]))
            inlay(a, mid, c)
            inlay(mid, b, c)
        else:
            n = np.array([unit(pole + x * east + y * north) for x, y in q])
            # Very narrow tips project as nearly vertical facets on the ball.
            # Blend their normals toward the actual face for a bevel highlight.
            face = unit(cross(n[1] - n[0], n[2] - n[0]))
            shading = n if np.min(n @ face) > .5 else (n + face) * .5
            m.face(SAND, _GLOBE + n * (_RADIUS + 24.), np.array(q) * SIZE[SAND] * 2., shading)
    for path in _DESERTS:
        # A tangent-plane projection preserves great-circle edges, including
        # thin coastal facets that would turn over in longitude and latitude.
        normals = np.array([_normal(*p) for p in _curve(path, True)])
        pole = unit(normals.mean(axis=0))
        east = unit(cross(_TILT @ Z, pole))
        north = cross(pole, east)
        outline = clean([(n @ east * _RADIUS / (n @ pole), n @ north * _RADIUS / (n @ pole)) for n in normals])
        local = np.array(outline) / _RADIUS
        for a, b, c in triangulate(outline):
            inlay(local[a], local[b], local[c])


def _cloud(m, lon, lat, length, width, turn, h):
    # Thin sculpted ribbons above the sea, with pointy, wind-swept ends.
    steps = max(6, ceil(length / 3))
    left, right = [], []
    for i in range(steps + 1):
        t = i / steps
        x = lon + length * t
        y = lat + turn * (.8 * t + .55 * sin(pi * t))
        half = .045 + width * sin(pi * t) ** .46 * (1.25 + .37 * cos(19 * t) - .21 * sin(11 * t))
        left.append(_normal(x, y - half))
        right.append(_normal(x, y + half))
        if i:
            n = np.array([left[-2], left[-1], right[-1], right[-2]])
            _face(m, ICE, _GLOBE + n * (_RADIUS + h), normals=n)


def _globe(data):
    m = Model("MapEarthOrbit")
    m.begin()
    _globe_tiles(m, data)
    for lon, lat, length, width, turn in [
        (-65, 14, 35, 1.6, 6), (-59, 11, 26, .75, 6), (-42, 38, 21, 1.3, 4.5),
        (-38, 35, 35, .71, 4.1), (-133, 17, 29, 1.6, -6), (-130, 20, 19, 1., -5),
        (-118, -37, 35, 1.3, 10), (-105, -37, 20, .6, 6), (-50, -41, 42, 1.9, 4),
        (-43, -45, 35, .82, 5), (7, -41, 40, 1.7, 6), (29, 53, 19, 1.1, -2),
        (59, -14, 32, 2.1, -4), (123, -4, 25, 1.5, 1), (165, 39, 18, 2.1, 3),
    ]:
        _cloud(m, lon, lat, length, width, turn, 38.)
    # Nested rivets match the Boston target on the playable surface.
    n = _normal(-71.0589, 42.3601)
    for height, r, k in [(30., 339., SEA), (50., 296., ICE), (75., 245., RED),
                         (95., 172., SIGNAL), (120., 93., ICE)]:
        m.rod(k, _GLOBE + (height - 27. + _RADIUS) * n,
              _GLOBE + (height + _RADIUS) * n, r, 22, 0.)
    return m


def _satellite(m, center, mat, scale):
    def p(x, y, z):
        return center + scale * mat @ V(x, y, z)
    def box(k, xyz, dims):
        flat(m, k, p(*xyz), V(*dims) * scale, mat)
    def shaft(k, a, b, r, r2=None, n=8):
        m.rod(k, p(*a), p(*b), r * scale, n, 0., r2 * scale if r2 else None)

    # Brass bus with thermal collars and a forward-facing lens.
    shaft(SAND, (0, 0, -255), (0, 0, 240), 280, n=12)
    for z in (-244, 166):
        shaft(ICE, (0, 0, z), (0, 0, z + 90), 294, n=12)
    shaft(SIGNAL, (0, -244, -10), (0, -341, -10), 172, n=12)
    shaft(SEA, (0, -339, -10), (0, -361, -10), 119, n=12)
    shaft(SHOAL, (0, -361, -10), (0, -372, -10), 87, n=12)
    shaft(METAL, (0, 0, 245), (0, 0, 422), 64)
    shaft(ICE, (0, 0, 351), (0, 0, 531), 78, 302, 12)
    shaft(SAND, (0, 0, 528), (0, 0, 536), 280, n=12)
    shaft(ICE, (0, 0, 533), (0, 0, 705), 20)
    ell(m, RED, p(0, 0, 715), 66 * scale, 8, 4)
    for side in (-1, 1):
        shaft(ROCK, (247 * side, 0, 0), (510 * side, 0, 0), 66)
        box(ICE, (988 * side, 0, 0), (1040, 60, 636))
        box(SEA, (988 * side, -36, 0), (979, 27, 577))
        for col in range(4):
            for row in (-1, 1):
                x, y, z = (629 + 239 * col) * side, -55, row * 141
                # The front panel faces the board.
                _face(m, SHOAL, [p(x - 108, y, z - 122), p(x + 108, y, z - 122),
                                 p(x + 108, y, z + 122), p(x - 108, y, z + 122)])
        box(SAND, (988 * side, -62, 0), (21, 22, 598))
        shaft(ICE, (130 * side, 0, -215), (348 * side, 0, -659), 17, n=6)


def _orbiters():
    m = Model("MapEarthRelay")
    m.begin()
    mat = rz(-13.) @ ry(22.) @ rx(5.)
    def orbit(t, r=5190.):
        return _GLOBE + mat @ V(cos(t) * r, sin(t) * r, 0.)
    # Solid square-section band. A second dashed tracer is visibly separate.
    last = None
    for i in range(145):
        a = tau * i / 144.
        n = mat @ Z
        def bar(r, h):
            return orbit(a, r) + n * h
        section = [bar(5167, -22), bar(5213, -22), bar(5213, 22), bar(5167, 22)]
        if last:
            for j, k in enumerate((SAND, SAND, ICE, SAND)):
                _face(m, k, [last[j - 1], section[j - 1], section[j], last[j]])
        last = section
        if i < 144 and i % 2 == 0:
            p = orbit(a, 5365)
            q = orbit(a + tau / 144., 5365)
            m.rod(ICE, p, q, 14., 4, 0.)
    _satellite(m, orbit(radians(212.)), rz(-9.) @ ry(-23.) @ rx(10.), .95)
    _satellite(m, V(18800., 2380., 2090.), rz(-84.) @ ry(28.) @ rx(-17.), 1.53)
    _satellite(m, V(-20200., -8380., 2060.), rz(113.) @ ry(-18.) @ rx(14.), 1.08)
    return m


def _moon(m):
    center = V(-16070., 18260., 2010.)
    radius = 1410.
    ell(m, ICE, center, radius, 36, 20)
    for lon, lat, r in [(-4, 31, 321), (42, -18, 368), (-11, -31, 240), (61, 37, 167),
                        (13, 4, 137), (17, 49, 121), (-31, -3, 196), (32, -53, 122),
                        (80, -11, 274), (39, 13, 160), (124, 15, 220), (141, -21, 329)]:
        mat = rz(lon) @ rx(-lat)
        def circle(ring, height):
            return [center + mat @ V(ring * cos(i * tau / 14.), -sqrt(radius ** 2 - ring ** 2) - height,
                                     ring * sin(i * tau / 14.)) for i in range(14)]
        floor0 = circle(.73 * r, 22.)
        rim = circle(r, 47.)
        rim2 = circle(1.14 * r, -15.)
        for j in range(len(rim)):
            _face(m, ROCK, [center - mat @ Y * (radius + 4.), floor0[j - 1], floor0[j]])
            _face(m, METAL, [floor0[j - 1], rim[j - 1], rim[j], floor0[j]])
            _face(m, ROCK, [rim[j - 1], rim2[j - 1], rim2[j], rim[j]])


def _rocket(m):
    """A turned enamel rocket on the far side of the course."""
    center = V(-750., -18920., 1850.)
    mat = rz(180.) @ ry(-53.)
    def p(x, y, z):
        return center + mat @ V(x, y, z)
    # The hull profile includes the exhaust bell, two bands and the nose.
    rings = [
        (-1980, 11, ICE), (-1350, 167, SAND), (-1160, 215, SIGNAL), (-993, 205, ICE),
        (-986, 227, METAL), (-733, 175, METAL), (-697, 261, SIGNAL),
        (-475, 376, RED), (-376, 410, SAND), (192, 445, ICE),
        (572, 373, ICE), (724, 328, SIGNAL), (793, 303, SAND),
        (959, 227, SIGNAL), (1270, 6, RED),
    ]
    prev = None
    for z, r, k in rings:
        ring = [p(r * cos(tau * i / 20.), r * sin(tau * i / 20.), z) for i in range(20)]
        if prev:
            for j in range(20):
                _face(m, k, [prev[j - 1], prev[j], ring[j], ring[j - 1]])
        prev = ring
    for radius, y, k in [(226., -445., SAND), (173., -470., SEA), (139., -487., SHOAL)]:
        m.rod(k, p(0., y + 94., 169.), p(0., y, 169.), radius, 16, 0.)
    for angle in (0., 90., 180., 270.):
        section = [(246, -696), (855, -1106), (784, -530), (382, -62)]
        fins = [[center + mat @ rz(angle) @ V(x, s * 45., z) for x, z in section] for s in (-1, 1)]
        _face(m, RED, fins[0])
        _face(m, RED, fins[1][::-1])
        for j in range(4):
            _face(m, SIGNAL, [fins[0][j], fins[0][j - 1], fins[1][j - 1], fins[1][j]])
    rng = random.Random(680)
    for i in range(19):
        x, y = rng.uniform(-236., 236.), rng.uniform(-137., 137.)
        z = rng.uniform(-3840., -1430.)
        m.rod(SAND if i % 3 else ICE, p(x, y, z - 146), p(x, y, z), 8., 4, 0., 27.)


def _sky():
    m = Model("MapEarthNight")
    m.begin()
    rng = random.Random(6385)
    for i in range(1100):
        t = rng.random() * tau
        u, v = V(cos(t), sin(t), 0.), V(sin(t), -cos(t), 0.)
        c = u * rng.uniform(21200., 23700.) + Z * rng.uniform(-1050., 12700.)
        r = (rng.random() ** 2 * 40. + 14.) * (1.6 if i % 11 == 0 else 1.)
        k = ICE if i % 4 else SAND if i % 12 else ROCK
        if i % 17:
            _face(m, k, [c + v * r, c + Z * r, c - v * r, c - Z * r])
        else:
            for j in range(4):
                def point(t, s):
                    return c + (v * cos(t) + Z * (1.42 * sin(t))) * s * r
                a = j * pi * .5
                _face(m, k, [c, point(a, 2.6), point(a + pi * .25, .61), point(a + pi * .5, 2.6)])
    _moon(m)
    _rocket(m)
    return m


def make():
    data = json.loads(GEOGRAPHY.read_text(encoding="utf-8"))
    assert tuple(round(x) for x in project(-71.0589, 42.3601)) == BOSTON
    return [_water(), _continents(data), _relief(), _details(), _globe(data), _orbiters(), _sky()]
