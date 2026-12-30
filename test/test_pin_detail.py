"""Read-only geometry tests for the attachment pass. No yard or game required."""
import os
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest

sys.dont_write_bytecode = True
os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import numpy as np

import harbor_lots
import harbor_mesh
from harbor_pin_detail import append_details
from harbor_towers import SCHEDULE
from nif import Nif


class _Board:
    def __init__(self, stage):
        self.stage = stage
        self.city = stage == "City"

    def deck(self, x, y):
        return 10. + x*.00007 - y*.00019


def _lot(*items):
    return SimpleNamespace(features=[SimpleNamespace(draw=[(mode, site, True)])
                                     for mode, site in items])


def _block(seed, kind="brick", w=584., d=706., top=889., angle=31., x=9316.):
    return dict(x=x, y=-11191., w=w, d=d, top=top, seed=seed, kind=kind, yaw=angle)


def _touch(a, b):
    """Segment-triangle intersections. Coplanar seams are checked separately."""
    pa = np.roll(a, -1, axis=1) - a
    x, y, z = b.transpose(1, 0, 2)
    u, v = (y-x)[:, None, :], (z-x)[:, None, :]
    q = a-x[:, None, :]
    p = np.cross(pa, v)
    r = np.cross(q, u)
    den = (u*p).sum(2)
    t = abs(den)
    side = np.sign(den)
    dx = side*(p*q).sum(2)
    dy = side*(r*pa).sum(2)
    h = side*(r*v).sum(2)
    eps = t*1.e-7
    return np.any((t > 1.e-8) & (dx >= -eps) & (dy >= -eps) &
                  (dx+dy <= t+eps) & (h >= -eps) & (h <= t+eps), axis=1)


def _contacts(tri, count):
    """Track every attached face back to the supplied body in 3-D."""
    lo = tri.min(axis=1)-1.e-7
    hi = tri.max(axis=1)+1.e-7
    mask = np.ones((count, len(tri)), dtype=bool)
    for k in range(3):
        mask &= (lo[-count:, k, None] <= hi[:, k]) & (hi[-count:, k, None] >= lo[:, k])
    i, j = mask.nonzero()
    i += len(tri)-count
    keep = i > j
    i, j = i[keep], j[keep]
    a, b = tri[i], tri[j]
    join = _touch(a, b) | _touch(b, a)
    # A shared vertex closes both triangles at roof ridges and atrium caps.
    join |= (a[:, :, None, :] == b[:, None, :, :]).all(3).any((1, 2))
    attached = np.arange(len(tri)) < len(tri)-count
    s, t = i[join], j[join]
    while True:
        previous = attached.copy()
        attached[s[attached[t]]] = True
        attached[t[attached[s]]] = True
        if np.array_equal(previous, attached):
            break
    return np.flatnonzero(~attached[-count:])


def _overlaps(tri, count):
    """Find genuinely overlapping coplanar triangles, ignoring shared edges."""
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None]
    i, j = np.where(abs(n[-count:] @ n.T) > .9999999999)
    i += len(tri)-count
    match = (i > j) & (abs(((tri[i, 0]-tri[j, 0])*n[i]).sum(1)) < 1.e-5)
    i, j = i[match], j[match]
    if not len(i):
        return []
    a, b = tri[i], tri[j]
    ok = np.ones(len(a), dtype=bool)
    for f in (a, b):
        axes = np.cross(f - np.roll(f, 1, axis=1), n[i, None, :])
        axes /= np.linalg.norm(axes, axis=2, keepdims=True)
        p, q = a @ axes.transpose(0,2,1), b @ axes.transpose(0,2,1)
        overlap = np.minimum(p.max(1), q.max(1))-np.maximum(p.min(1), q.min(1))
        ok &= (overlap > .0001).all(1)
    return list(zip(i[ok]-len(tri)+count, j[ok]-len(tri)+count))


class AttachmentTests(unittest.TestCase):
    def check_mesh(self, stage, lot, serialize=False):
        plan = _Board(stage)
        batch = harbor_mesh.Batch("PinTest", stage)
        for feature in lot.features:
            harbor_lots.Plan.draw(plan, batch, feature)
        old = batch.rows.copy()
        batch.base = -452.  # A previous feature's height must never leak into the detail.
        count = append_details(plan, lot, batch)
        self.assertEqual(batch.base, -452.)
        self.assertEqual(old, batch.rows[:len(old)])
        self.assertEqual(len(batch.rows)-len(old), count)
        self.assertTrue(0 < count <= 400)
        groups = list(batch.seal().tris())
        self.assertEqual([g[0] for g in groups], ["HarborTown"])
        xyz, uv, normals = groups[0][1]
        for values in (xyz, uv, normals):
            self.assertTrue(np.isfinite(values).all())
        self.assertTrue(np.allclose(np.linalg.norm(normals, axis=2), 1.))
        tiles = uv[-count:].astype(np.float16).astype(float)*(8, 4)
        cells = np.floor(tiles)
        self.assertTrue(np.all(cells == cells[:, :1]))
        self.assertTrue(set(map(tuple, cells[:, 0])).issubset(harbor_mesh.TILES.values()))
        self.assertFalse(_overlaps(xyz, count))
        self.assertEqual(_contacts(xyz, count).tolist(), [])
        p = xyz.reshape(-1, 3)
        q = xyz[:-count].reshape(-1, 3)
        self.assertGreater(xyz[-count:, :, 2].min(), q[:, 2].min())
        span = np.ptp(p, axis=0)/np.ptp(q, axis=0)
        self.assertTrue(np.all(span <= (1.31, 1.31, 1.52)), span)
        if serialize:
            file = Nif(batch.compile())
            self.assertEqual(file.types.count("BSTriShape"), 1)
            self.assertIn(r"Materials\ScrapRoll\HarborTown.bgsm", file.str)
            shape = file.b[file.types.index("BSTriShape")]
            nt, nv, size = struct.unpack_from("<IHI", shape, 108)
            self.assertEqual(nt, len(xyz))
            self.assertEqual(size, nv*28 + nt*6)
            points = np.ndarray((nv, 3), "<f4", shape, 118, (28, 4))
            indices = np.frombuffer(shape, "<u2", nt*3, 118+nv*28).reshape(-1, 3)
            np.testing.assert_array_equal(points[indices], xyz.astype("<f4"))
        return xyz[-count:], uv[-count:]

    def test_houses_shops_factories_and_broken_roofs(self):
        for stage in ("City", "Relief"):
            for kind in harbor_lots.MATS:
                for seed, w, d, h, yaw in ((1264793, 817, 734, 566, 0.),
                                           (1264809, 256, 344, 564, 90.),
                                           (11829, 214, 1280, 331, 12.5),
                                           (26473, 617, 580, 887, -59.7),
                                           (11833, 710, 360, 737, 122.),
                                           (40152, 752, 622, 1821, 42.)):
                    with self.subTest(stage=stage, kind=kind, seed=seed):
                        site = _block(seed, kind, w, d, h, yaw)
                        self.check_mesh(stage, _lot(("block", site)), seed == 1264793)

    def test_tower_and_landmark_frames(self):
        for stage in ("City", "Relief"):
            for key, _, mat, _, _ in SCHEDULE.values():
                with self.subTest(stage=stage, tower=key):
                    site = dict(_block(4927, w=1789, d=1552, top=5502), key=key, mat=mat)
                    self.check_mesh(stage, _lot(("high", site)), key == "hospital")
            for key in ("state_house", "diamond_city", "old_state", "faneuil",
                        "old_north", "trinity", "old_corner", "custom_house", "airport"):
                with self.subTest(stage=stage, civic=key):
                    site = dict(_block(2104, w=1915, d=2300, top=1800), key=key)
                    self.check_mesh(stage, _lot(("civic", site)), key == "custom_house")

    def test_rank_and_secondary_wing(self):
        # Changing iteration order must leave the decorated buildings identical.
        a = ("block", _block(27, "shed", 886, 758, 378))
        b = ("block", _block(29, "suburban", 762, 731, 416, x=10666.))
        c = ("block", _block(46, "tan", 223, 180, 189, x=11581.))
        xyz, uv = self.check_mesh("City", _lot(a, b, c), True)
        other, colors = self.check_mesh("City", _lot(c, b, a))
        np.testing.assert_array_equal(xyz, other)
        np.testing.assert_array_equal(uv, colors)
        cx, _, scale = harbor_mesh.TRANSFORM["City"]
        xs = xyz[:, :, 0] / scale + cx
        self.assertLess(xs.min(), 9316.)
        self.assertGreater(xs.max(), 10666.)
        self.assertLess(xs.max(), 11250.)

    def test_attachment_only_batch_uses_the_same_coordinates(self):
        lot = _lot(("block", _block(11204, "stone")))
        for stage in ("City", "Relief"):
            # The mount copy concatenates this array to the original pin data.
            pts, uv = self.check_mesh(stage, lot)
            extra = harbor_mesh.Batch("Attachment", stage)
            self.assertEqual(append_details(_Board(stage), lot, extra), len(pts))
            actual, tex, _ = extra.seal().data
            np.testing.assert_array_equal(actual, pts)
            np.testing.assert_array_equal(tex, uv)

    def test_no_decoration_on_unrelated_pieces(self):
        m = harbor_mesh.Batch("Untouched", "Relief")
        m.base = 17.
        for lot in (_lot(), _lot(("traffic", {}), ("woods", {})),
                    _lot(("civic", {"key": "swan_pond"}))):
            self.assertEqual(append_details(_Board("Relief"), lot, m), 0)
            self.assertEqual(m.rows, [])
            self.assertEqual(m.base, 17.)


if __name__ == "__main__":
    unittest.main()
