"""A Vault workshop display for the existing Scrap Roll party hat.

The origin is on the floor. The badge and the unoccupied front of the helmet
face local +Y. The original tilted celebration cone points upward along +Z.
"""
from math import cos, pi, radians, sin

import numpy as np

from kit import Model, V, X, Y, Z
import models


# Authored helmet coordinates, before the separate HEAD bone fitting offset.
# Its drum axis passes through (0, -4.28, 0) and its radius is 13.30.
HAT_OFFSET = V(0., 4.28, 54.)
ENAMEL, STEEL, BLACK = "Enamel", "Steel", "Tread"
BRASS, CREAM, SAFETY = "Gold", "Ivory", "Orange"


def _casing(m, profile, cap):
    """Loft rounded rectangles, with continuous UVs around the pressed rim."""
    m.begin()
    previous = None
    for z, w, d, radius, k in profile:
        ring = []
        for j, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for i in range(4):
                angle = (j + i / 3.) * pi / 2.
                ring.append(V(sx * (w / 2 - radius) + radius * cos(angle),
                              sy * (d / 2 - radius) + radius * sin(angle), z))
        if previous is None:
            m.face(k, ring[::-1])
            lengths = np.linalg.norm(np.roll(ring, -1, axis=0) - ring, axis=1)
            u = np.cumsum(np.r_[0., lengths])
        else:
            for i, a in enumerate(ring):
                j = (i + 1) % len(ring)
                m.face(k, [previous[i], previous[j], ring[j], a],
                       [(u[i], previous[i][2]), (u[i + 1], previous[j][2]),
                        (u[i + 1], z), (u[i], z)])
        previous = ring
    m.face(cap, previous)


def _base(m):
    _casing(m, [(0., 41., 33., 5., BLACK),
                (.53, 43., 35., 5.5, BLACK),
                (1.91, 43., 35., 5.5, BLACK),
                (2.25, 45.2, 37.2, 6., STEEL),
                (2.78, 46., 38., 6., ENAMEL),
                (5.25, 46., 38., 6., ENAMEL),
                (5.88, 45.7, 37.7, 6., CREAM),
                (7.7, 42., 34., 5.5, ENAMEL)], ENAMEL)
    # Captive bolt heads with a brass washer and inset driver slot.
    for x in (-16., 16.):
        for y in (-11.7, 11.7):
            p = V(x, y, 7.65)
            m.rod(BRASS, p, p + Z * .45, 2.13, 12, 0.)
            m.rod(STEEL, p + Z * .41, p + Z * 1.35, 1.59, 6, 0.)
            models.flat(m, BLACK, p + Z * 1.39, (2.25, .4, .13))
    # A pair of orange identification tabs on the front and rear rolled edges.
    for side in (-1., 1.):
        for x in (-11., 11.):
            models.flat(m, SAFETY, V(x, side * 19., 4.), (6., .26, 1.67))
    m.rod(BLACK, Z * 7.6, Z * 8.82, 13.9, 24, 0.)
    m.rod(CREAM, Z * 8.79, Z * 11.63, 13.62, 24, 0., 11.74)
    m.rod(BRASS, Z * 11.59, Z * 12.31, 11.73, 24, 0.)


def _badge(m):
    """Raised cream star on a round safety-orange maker's plate."""
    p = V(0., 6.6, 21.45)
    for k, y, h, r in [(BLACK, -.15, .61, 7.19), (BRASS, .43, .53, 6.81),
                       (SAFETY, .93, .46, 5.99)]:
        m.rod(k, p + Y * y, p + Y * (y + h), r, 24, 0.)
    points = []
    for i in range(10):
        a = i * pi / 5.
        r = 5.07 if i % 2 == 0 else 2.39
        points.append(p + V(r * sin(a), 1.36, r * cos(a)))
    m.begin()
    high = [q + .36 * Y for q in points]
    peak = p + Y * 2.33
    for i in range(10):
        m.face(CREAM, [high[i - 1], high[i], peak])
        m.face(BRASS, [points[i - 1], points[i], high[i], high[i - 1]])


def _post(m):
    _casing(m, [(12.27, 18.6, 14.3, 3.9, ENAMEL),
                (13.66, 17.4, 13.2, 3.6, ENAMEL),
                (29.24, 17.4, 13.2, 3.6, ENAMEL),
                (29.79, 18.3, 14.1, 3.67, CREAM),
                (31.81, 18.3, 14.1, 3.67, SAFETY),
                (32.45, 16.9, 12.7, 3.16, CREAM)], CREAM)
    _badge(m)
    # Side access strips. The rear panel carries three dark cooling louvers.
    for side in (-1., 1.):
        models.flat(m, STEEL, V(side * 8.72, 0., 21.5), (.42, 3.8, 12.8))
        for z in (16.7, 26.3):
            p = V(side * 8.88, 0., z)
            m.rod(BRASS, p, p + X * (.56 * side), .96, 6, 0.)
    for z in (18., 21.2, 24.4):
        models.flat(m, BLACK, V(0., -6.62, z), (9.4, .34, 1.6))
        models.flat(m, STEEL, V(0., -6.95, z + .81), (9.67, .84, .39))
    m.rod(STEEL, Z * 32.38, Z * 36.44, 6.36, 20, 0.)
    m.rod(BRASS, Z * 34.84, Z * 35.93, 6.97, 20, 0.)
    m.rod(ENAMEL, Z * 36.39, Z * 39.13, 6.46, 20, 0., 8.32)


def _saddle(m):
    # Concave rubber-lined head. Follow the actual drum between the brass
    # bands at X = +/-12.57, with 0.07 units of preload to avoid a floating hat.
    previous = None
    m.begin()
    for angle in np.linspace(radians(-31.), radians(31.), 17):
        normal = V(0., sin(angle), -cos(angle))
        a, b = Z * HAT_OFFSET[2] + 13.23 * normal, Z * HAT_OFFSET[2] + 15.94 * normal
        section = [a - X * 10.4, a + X * 10.4, b + X * 10.4, b - X * 10.4]
        if previous is None:
            m.face(STEEL, section[::-1])
        else:
            for i, k in enumerate((STEEL, BLACK, STEEL, ENAMEL)):
                m.face(k, [previous[i - 1], previous[i], section[i], section[i - 1]])
        previous = section
    m.face(STEEL, previous)


def make():
    """Return a single rigid world model with no skin, actor mesh or collision."""
    m = Model("HatStand")
    # Preserve all helmet positions, normals and UVs at the wearable's native
    # scale. Only translate the static geometry onto the support.
    models.merge(m, models.GENERATORS["Helmet"](), HAT_OFFSET, 1.)
    _base(m)
    _post(m)
    _saddle(m)
    return m
