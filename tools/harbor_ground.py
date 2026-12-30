"""Original illustrated relief for the City and Relief playfields.

Build the survey once with commonwealth_terrain.load(bounds=SURVEY_BOUNDS).
The placement helper takes native Commonwealth XY and returns local deck Z.
The shoreline is part of the same mesh as the land. There is no extra water
sheet or physical collision in these visual models.
"""
from __future__ import annotations

from bisect import bisect_right
from functools import lru_cache
import math

import numpy as np

import kit


TRANSFORM = {
    "City": (12288.0, -12288.0, .27734375),
    "Relief": (-8192.0, -12288.0, .1015625),
}
SURVEY_BOUNDS = (-188416, -192512, 172032, 167936)
EDGE, PLAY, SEA = 17800., 12300., 2.8
MATERIALS = ("HarborWater", "HarborSand", "HarborScrub",
             "HarborRock", "HarborDirt", "HarborPaving", "HarborShoal")
# Periods in the source Commonwealth, before either board transform.
# A 512-unit sidewalk is four 128-unit kit sections. Six 64-unit squares,
# a repaired stretch of road and an exposed foundation keep their dimensions
# when the player changes maps. The water and scrub follow the source briefs.
STREET_PITCH = {"HarborTarSeal":640., "HarborFlagstone":384.,
                "HarborHerringbone":96., "HarborFooting":768.}
PITCH = (1260., 1750., 1750., 1750., 1120., 512., 1260.)
ANGLE = (.17, -.58, .42, -.19, .26, 0., .17)
for _key in MATERIALS:
    kit.SIZE.setdefault(_key, 1.)


def _stage(stage):
    key = {1: "City", 2: "Relief"}.get(stage, stage)
    if key not in TRANSFORM:
        raise ValueError(f"Expected City or Relief, got {stage!r}")
    return key


def _smooth(lo, hi, v):
    t = np.clip((v - lo) / (hi - lo), 0., 1.)
    return t * t * (3. - 2. * t)


def _blur(z, radius):
    for axis in (0, 1):
        a = z.swapaxes(0, axis)
        edge = np.pad(a, ((radius, radius), (0, 0)), mode="edge")
        z = (sum(edge[i:i + len(a)] for i in range(2 * radius + 1))
             / (2 * radius + 1)).swapaxes(0, axis)
    return z


def _built_up(x, y, paving=False):
    # Broad, low terraces below the harbor districts. Paving uses a separate
    # set of footprints from coarse building-density observations in 0x3C.
    districts = ((13500, -14400, 17600, 17400), (-6800, -17900, 18700, 9300),
                 (-14800, 7600, 16400, 12300), (16700, 15200, 12900, 11800),
                 (46800, -3500, 14300, 9400), (20000, -35700, 17700, 11000),
                 (28400, -75900, 12200, 9500))
    if paving:
        districts = (
            # Downtown, Back Bay, Fenway, Cambridge and Charlestown.
            (22000, -14000, 17000, 17000), (0, -24000, 21000, 14000),
            (-20000, -26000, 10000, 13000), (-14000, 9000, 20000, 10000),
            (17000, 10000, 17000, 10000),
            # East Boston, Logan terminal, South Boston and Quincy.
            (40000, 13000, 11000, 6000), (50000, -8000, 11900, 8500),
            (31000, -44000, 15000, 12000), (25000, -84000, 11000, 9000),
            # Small outlying concentrations.
            (-32000, 37000, 10000, 10000), (-7000, -62000, 10000, 7000),
            (16000, 61000, 9000, 7000), (52000, 85000, 7000, 7000),
            (-83000, -5000, 7000, 10000),
        )
    value = np.zeros_like(x)
    bend = 1350 * np.sin(y * .00044) + 780 * np.sin((x + y) * .0011)
    for ox, oy, rx, ry in districts:
        area = 1 - ((x - ox + bend) / rx)**2 - ((y - oy) / ry)**2
        value = np.maximum(value, area)
    return _smooth(.01, .62, value)


def _axis(stage):
    # Even intervals through the playfield, gradually widening into the hills.
    count = 60 if stage == "City" else 58
    outer = 12
    pitch = PLAY / count
    p = np.arange(1, outer + 1)
    horizon = PLAY + p * pitch + (EDGE - PLAY - pitch * outer) * (p / outer)**1.55
    r = np.r_[np.linspace(0., PLAY, count + 1), horizon]
    base = np.r_[-r[:0:-1], r]
    axis = np.empty(2 * len(base) - 1)
    axis[::2], axis[1::2] = base, (base[:-1] + base[1:]) * .5
    return axis


def _sample_grid(stage, survey, axis):
    cx, cy, scale = TRANSFORM[stage]
    wx, wy = cx + axis / scale, cy + axis / scale
    h = np.empty((len(axis), len(axis)))
    depth = np.empty_like(h)
    west, south, east, north = survey.bounds
    # A crop ending just outside the deck can still supply a distant skyline.
    # Require actual survey samples throughout the rolling area.
    if min(cx - west, cy - south, east - cx, north - cy) * scale < PLAY:
        raise ValueError(f"Survey does not cover {stage}. Use bounds={SURVEY_BOUNDS}")
    for j, y in enumerate(np.clip(wy, south, north - .01)):
        for i, x in enumerate(np.clip(wx, west, east - .01)):
            point = survey.sample(float(x), float(y))
            if point is None:
                raise ValueError(f"Missing Commonwealth terrain at {x:g}, {y:g}")
            h[j, i] = point.height
            depth[j, i] = point.height - point.water if point.water is not None else 1000.
    return h, depth, np.meshgrid(wx, wy)


def _relief(axis, h, depth, urban, mountains=False):
    x, y = np.meshgrid(axis, axis)
    # Protect the broad, low downtown shelf and compress mountain heights.
    coast = 8.2 + .005 * np.clip(h - 450., 0., 500.)
    rise = 92. * (1. - np.exp(-np.maximum(0., h - 950.) / 7600.))
    land = coast + rise * (1 - .63 * urban)
    land = SEA + (land - SEA) * (.58 + .42 * _smooth(0., 95., depth))
    # Distant ridges follow the low frequencies of the measured elevations.
    limit = np.maximum(abs(x), abs(y))
    edge = _smooth(PLAY, EDGE, limit)
    relief = _blur(_blur(np.maximum(0., h - 520.), 3), 3)
    swell = 1 + .12 * np.sin(x / 1620 + y / 2030) + .075 * np.sin(y / 930 - x / 2450)
    hills = 1650 * (1 - np.exp(-relief / 9400)) * swell
    land += edge * hills * _smooth(0., 1700., depth)
    if mountains:
        # Keep the knuckles of the outlying ranges. The difference from the
        # broad survey average restores the measured spurs and narrow saddles.
        # Both the playable shelf and the downtown board retain their heights.
        rims = _smooth(PLAY+520., PLAY+2450., limit) * _smooth(2950., 8300., relief)
        crest = np.clip((h-520.-relief)/1740., -1., 1.)
        accent = np.maximum(-.48*edge*hills, hills*.15 + crest*245.)
        land += rims * _smooth(0., 2100., depth) * accent
    return np.where(depth < 0., SEA, land)


def _triangulate(axis, z, depth, mountains=None):
    """Refine wet/dry patches and stitch all adjoining half-edges."""
    size = len(axis)
    n = size // 2
    wet = depth < 0
    sample = [wet[j:j + 2 * n:2, i:i + 2 * n:2] for j in range(3) for i in range(3)]
    refine = np.logical_or.reduce(sample) & ~np.logical_and.reduce(sample)
    if mountains is not None:
        # Reuse the shoreline stitcher so a high ridge can meet a low plain
        # without leaving an unmatched vertex down the middle of an edge.
        r = abs(axis[1::2])
        rim = np.maximum(r[:, None], r[None, :]) > PLAY+620.
        refine |= rim & (mountains[1::2, 1::2] > 3800.) & ~sample[4]
    wet = wet.ravel().tolist()
    d = depth.ravel().tolist()
    h = z.ravel().tolist()
    axis = axis.tolist()
    start = len(h)
    extra = []
    crossings = {}
    faces = []
    ranges = [0]

    def crossing(a, b):
        if a > b:
            a, b = b, a
        key = a, b
        if key not in crossings:
            # A small endpoint margin avoids long slivers at the waterline.
            t = min(.93, max(.07, d[a] / (d[a] - d[b])))
            crossings[key] = start + len(extra)
            y0, x0 = divmod(a, size)
            y1, x1 = divmod(b, size)
            extra.append((axis[x0] + t * (axis[x1] - axis[x0]),
                          axis[y0] + t * (axis[y1] - axis[y0]), SEA))
        return crossings[key]

    def tri(a, b, c):
        if wet[a] == wet[b] == wet[c]:
            faces.append((a, b, c))
            return
        # Put the one vertex on the other side of the shoreline first.
        if wet[a] == wet[b]:
            a, b, c = c, a, b
        elif wet[a] == wet[c]:
            a, b, c = b, c, a
        ab, ac = crossing(a, b), crossing(a, c)
        faces.extend(((a, ab, ac), (ab, b, c), (ab, c, ac)))

    def panel(a, step):
        b, c, e = a + step, a + step * (size + 1), a + step * size
        if wet[a] == wet[c] and wet[b] == wet[e] and wet[a] != wet[b]:
            ae = wet[a] == (d[a] + d[b] + d[c] + d[e] < 0)
        else:
            ae = abs(h[a] - h[c]) <= abs(h[b] - h[e])
        if ae:
            tri(a, b, c)
            tri(a, c, e)
        else:
            tri(a, b, e)
            tri(b, c, e)

    for j in range(n):
        for i in range(n):
            a = 2 * (j * size + i)
            if refine[j, i]:
                for v in (a, a + 1, a + size, a + size + 1):
                    panel(v, 1)
            else:
                neighbor = (j > 0 and refine[j - 1, i], i + 1 < n and refine[j, i + 1],
                            j + 1 < n and refine[j + 1, i], i > 0 and refine[j, i - 1])
                if any(neighbor):
                    ring = []
                    for v, step, split in zip((a, a + 2, a + 2 * size + 2, a + 2 * size),
                                              (1, size, -1, -size), neighbor):
                        ring.append(v)
                        if split:
                            ring.append(v + step)
                    for v, w in zip(ring, ring[1:] + ring[:1]):
                        tri(a + size + 1, v, w)
                else:
                    panel(a, 2)
            ranges.append(len(faces))
    x, y = np.meshgrid(axis, axis)
    points = np.column_stack((x.ravel(), y.ravel(), h))
    if extra:
        points = np.concatenate((points, np.asarray(extra)))
    return points, np.asarray(faces, dtype=np.int32), ranges


class _Surface:
    def __init__(self, stage, survey):
        axis = _axis(stage)
        h, d, (x, y) = _sample_grid(stage, survey, axis)
        urban = _built_up(x, y)
        self.axis = axis[::2].tolist()
        self.stage = stage
        self.raw = h, d

        def tessellate(ridges):
            z = _relief(axis, h, d, urban, ridges)
            self.points, self.faces, self.ranges = _triangulate(axis, z, d, h if ridges else None)
            self.material, self.water = _materials(self, self.points[self.faces])
            _settle_boundaries(self)

        tessellate(False)
        if stage == "Relief":
            # The color smoother breaks ties in sorted edge order. Adding
            # faraway faces can otherwise move a well-established inner edge.
            # The regular grid is shared by both passes. Extra shoreline
            # vertices are already pinned by the color smoother.
            grid = self.points[:len(axis)**2, :2]
            inside = np.flatnonzero(np.max(abs(grid), axis=1) <= PLAY)
            original = self.points[inside, :2]
            tessellate(True)
            self.points[inside, :2] = original
        del self.raw

    def _at_patch(self, i, j, n, x, y):
        begin, end = self.ranges[j * n + i:j * n + i + 2]
        for a, b, c in self.points[self.faces[begin:end]]:
            u, v = x - a[0], y - a[1]
            bx, by = b[0] - a[0], b[1] - a[1]
            cx, cy = c[0] - a[0], c[1] - a[1]
            det = bx * cy - by * cx
            s, t = (u * cy - v * cx) / det, (v * bx - u * by) / det
            if min(s, t, 1. - s - t) >= -1.e-8:
                return float(a[2] + s * (b[2] - a[2]) + t * (c[2] - a[2]))
        return None

    def at(self, x, y):
        # Locate the exact visible triangle, including the clipped sloping bank.
        n = len(self.axis) - 1
        i = max(0, min(n - 1, bisect_right(self.axis, x) - 1))
        j = max(0, min(n - 1, bisect_right(self.axis, y) - 1))
        z = self._at_patch(i, j, n, x, y)
        if z is not None:
            return z
        # Smoothing an interior color boundary can move a vertex part of the
        # way into the next patch. The original bank remains fixed.
        for b in range(max(0, j - 1), min(n, j + 2)):
            for a in range(max(0, i - 1), min(n, i + 2)):
                if a == i and b == j:
                    continue
                z = self._at_patch(a, b, n, x, y)
                if z is not None:
                    return z
        raise ValueError(f"Point outside the {self.stage} terrain, local XY {(x, y)}")


@lru_cache(maxsize=2)
def _surface(stage, survey):
    return _Surface(stage, survey)


def height(stage, survey, x, y):
    """Return the drawn surface Z at native Commonwealth XY within the deck."""
    stage = _stage(stage)
    cx, cy, scale = TRANSFORM[stage]
    return _surface(stage, survey).at((x - cx) * scale, (y - cy) * scale)


def _materials(surface, points):
    cx, cy, scale = TRANSFORM[surface.stage]
    axis = _axis(surface.stage)
    elevations, depths = surface.raw
    grad = np.gradient(elevations, axis / scale, axis / scale)
    slope = _blur(np.hypot(*grad), 1)
    centres = points.mean(axis=1)
    x, y = centres[:, 0], centres[:, 1]
    gx = np.interp(x, axis, np.arange(len(axis)))
    gy = np.interp(y, axis, np.arange(len(axis)))
    i, j = gx.astype(int), gy.astype(int)
    u, v = gx - i, gy - j

    def middle(grid):
        return ((1 - v) * ((1 - u) * grid[j, i] + u * grid[j, i + 1])
                + v * ((1 - u) * grid[j + 1, i] + u * grid[j + 1, i + 1]))

    h, d, grade = middle(elevations), middle(depths), middle(slope)
    wx, wy = cx + x / scale, cy + y / scale
    urban = _built_up(wx, wy, paving=True)
    # Weathering follows broad contours with a shorter broken fringe along
    # flood flats. Use the same native pattern on the two adjoining scales.
    grain = (.40 * np.sin(wx / 3380 + np.sin(wy / 2270))
             + .32 * np.cos((wy - .34 * wx) / 2180)
             + .19 * np.sin((wy + .27 * wx) / 860)
             + .09 * np.cos((wy + wx) / 470))
    water = np.max(points[:, :, 2], axis=1) == SEA
    rock = (grade > .275 + .09 * grain) | (h > 8400. + 2950. * grain)
    hard = (urban > .38 + grain * .32) & (grade < .36) & (h < 4750.)
    sand = (d < 105. + 48. * grain) & (grade < .265) & (urban < .42) & (h < 2650.)
    scrub = (grain + np.clip((h - 1500.) / 4950., -.25, .4) > -.10) & (urban < .32)
    code = np.full(len(points), 4, dtype=np.int8)
    code[scrub] = 2
    code[rock] = 3
    code[hard] = 5
    code[sand] = 1
    code[water] = 0
    code[water & (d > -178. + 63. * grain)] = 6
    return code, water


def _settle_boundaries(surface):
    """Smooth the edges of the sand, rock and soil bands without moving coasts."""
    pts, faces, code, water = surface.points, surface.faces, surface.material, surface.water
    xy = pts[:, :2]
    a = faces.reshape(-1).astype(np.int64)
    b = np.roll(faces, -1, axis=1).reshape(-1)
    key = np.minimum(a, b) * len(pts) + np.maximum(a, b)
    order = np.argsort(key)
    shared = np.flatnonzero(key[order[:-1]] == key[order[1:]])
    match = order[shared]
    left, right = match // 3, order[shared + 1] // 3
    coast = water[left] != water[right]
    fixed = np.any((abs(xy) == EDGE) | (abs(xy) == PLAY), axis=1)
    fixed[a[match[coast]]] = True
    fixed[b[match[coast]]] = True
    left, right, match = left[~coast], right[~coast], match[~coast]

    # Clip off isolated color spikes. A triangle cannot vote across a bank.
    for _ in range(2):
        votes = np.zeros((len(code), len(MATERIALS)), dtype=np.uint8)
        np.add.at(votes, (left, code[right]), 1)
        np.add.at(votes, (right, code[left]), 1)
        strongest = np.argmax(votes, axis=1)
        change = (votes.max(axis=1) >= 2) & (strongest != code)
        # Avoid swapping colors back and forth on the same edge.
        change[right[change[left] & change[right]]] = False
        code[change] = strongest[change]

    boundary = match[code[left] != code[right]]
    p, q = a[boundary], b[boundary]
    ids = np.r_[p, q]
    others = np.r_[q, p]
    movable = (np.bincount(ids, minlength=len(pts)) == 2) & ~fixed
    if not movable.any():
        return
    # Keep each displacement under half the shortest local edge. Avoid any
    # flip or thin triangle when several bands come close to each other.
    limit = np.full(len(pts), np.inf)
    lengths = np.linalg.norm(xy[a] - xy[b], axis=1)
    np.minimum.at(limit, a, lengths)
    np.minimum.at(limit, b, lengths)
    original = xy.copy()

    def area():
        p, q, r = (xy[index] for index in faces.T)
        u, v = q - p, r - p
        return u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]

    minimum = .38 * area()
    for _ in range(3):
        total = np.zeros_like(xy)
        np.add.at(total, ids, xy[others])
        delta = .34 * xy[movable] + .33 * total[movable] - original[movable]
        length = np.maximum(np.linalg.norm(delta, axis=1), 1.e-9)
        delta *= np.minimum(1., .48 * limit[movable] / length)[:, None]
        xy[movable] = original[movable] + delta
    while True:
        failed = area() < minimum
        if not failed.any():
            break
        bad = faces[failed].ravel()
        xy[bad] = original[bad]


def _unit(v):
    return v / np.maximum(1.e-12, np.linalg.norm(v, axis=-1, keepdims=True))


def _normals(surface, points, water):
    """Shade the rolling banks continuously. The bay has its own water normal."""
    flat = _unit(np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]))
    pooled = np.zeros_like(surface.points)
    land = ~water
    for i in range(3):
        np.add.at(pooled, surface.faces[land, i], flat[land])
    norm = _unit(pooled)[surface.faces]
    # Limit interpolation over steep banks and sharply turning headlands.
    bad = np.einsum("ijk,ik->ij", norm, flat) < .55
    if np.any(bad):
        norm[bad] = _unit(norm[bad] * .4 + flat[np.where(bad)[0]])
    x, y = points[water, :, 0], points[water, :, 1]
    nx = .012 * np.sin((x + y) / 295.) + .008 * np.cos(y / 155.)
    ny = .017 * np.cos(y / 210. + x / 460.)
    norm[water] = _unit(np.stack((nx, ny, np.ones_like(nx)), axis=-1))
    return norm


def native_xy(stage, xy):
    cx, cy, k = TRANSFORM[stage]
    return np.asarray(xy, dtype=float)/k + (cx, cy)


def _uv(surface, k):
    # Measure the grain in the same world as the car and street survey.
    # Anchor at the Commonwealth origin, not each course's southwest corner.
    x, y = native_xy(surface.stage, surface.points[:, :2]).T
    c, s = math.cos(ANGLE[k]), math.sin(ANGLE[k])
    u, v = c * x + s * y, -s * x + c * y
    if k not in (0,5,6):
        u += 74. * np.sin(y / 2290.) + 51. * np.sin((x + y) / 1690.)
        v += 94. * np.cos(x / 2780.)
    return np.column_stack((u, v)) * (kit.SIZE[MATERIALS[k]] / PITCH[k])


def make(stage, survey):
    """Build stationary textured terrain with no overlapping water sheets."""
    stage = _stage(stage)
    surface = _surface(stage, survey)
    points = surface.points[surface.faces]
    material, water = surface.material, surface.water
    normals = _normals(surface, points, water)
    batches = [np.flatnonzero(material == k) for k in range(len(MATERIALS))]
    count = math.ceil(max(map(len, batches)) / 19000)
    if count > 4:
        raise ValueError("Terrain material exceeds the four-model budget")
    stem = "Map" + stage + "Coast"
    models = [kit.Model(stem + (str(i + 1) if i else "")) for i in range(count)]
    for model in models:
        model.begin()
    for k, batch in enumerate(batches):
        uv = _uv(surface, k)
        for model, chunk in zip(models, np.array_split(batch, count)):
            for i in chunk:
                model.face(MATERIALS[k], points[i], uv[surface.faces[i]], normals[i])
    return models
