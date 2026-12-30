"""Run python -B test/test_shell_objects.py. No build or game data required."""
from __future__ import annotations

import os
from pathlib import Path
import struct
import sys

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import geometry
from harbor_materials import TILES
from shell_objects import make


# The span is the longer horizontal dimension of the actual, tipped mesh.
BUDGETS = {
    "junk": (.35, 1.20, 170),
    "furniture": (1.20, 2.50, 170),
    "vehicles": (3.80, 8., 250),
}
ATLAS = frozenset(TILES.values())


def _round_trip(xyz, uv, normals):
    """Catch a small triangle quietly dropped by the production NIF packer."""
    raw = geometry.loops(xyz, uv, normals, name=1, shader=2, full=True)
    count, vertices, size = struct.unpack_from("<IHI", raw, 108)
    assert count == len(xyz)
    assert 0 < vertices <= count*3
    assert size == 28*vertices+6*count == len(raw)-118
    tri = np.ndarray((count, 3), "<u2", raw, 118+28*vertices)
    point = np.ndarray((vertices, 3), "<f4", raw, 118, (28, 4))
    tex = np.ndarray((vertices, 2), "<f2", raw, 134, (28, 2))
    normal = np.ndarray((vertices, 3), "u1", raw, 138, (28, 1))
    assert np.array_equal(point[tri], xyz.astype("<f4"))
    assert np.array_equal(tex[tri], uv.astype("<f2"))
    dot = np.sum((normal[tri]/127.5-1)*normals, axis=-1)
    assert dot.min() > .99


def _inspect(kind, seed):
    minimum, maximum, budget = BUDGETS[kind]
    xyz, uv = make(kind, seed)
    assert 60 <= len(xyz) <= budget
    assert xyz.shape == (len(xyz), 3, 3) and uv.shape == (len(xyz), 3, 2)
    for array in (xyz, uv):
        assert array.dtype == np.float64 and array.flags.c_contiguous
        assert np.isfinite(array).all()
    lo, hi = xyz.min((0, 1)), xyz.max((0, 1))
    assert np.allclose(lo[:2]+hi[:2], 0., atol=1e-12)
    assert lo[2] == 0.
    span = max(hi[:2]-lo[:2])
    assert minimum <= span <= maximum
    assert .20*span < hi[2] < 2.1*span

    cross = np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0])
    area2 = np.linalg.norm(cross, axis=1)
    assert area2.min() > 1.e-3
    # The aggregate of the outward faces encloses positive signed volume.
    assert np.sum(xyz[:, 0]*cross) > 0.
    normals = np.repeat((cross/area2[:, None])[:, None, :], 3, axis=1)
    quant = uv.astype("<f2").astype(float)
    determinant = np.abs(np.linalg.det(quant[:, 1:]-quant[:, :1]))
    assert determinant.min() > 1.e-12
    assert 0 < quant.min() and quant.max() < 1.
    tiles = quant*(8, 4)
    base = np.floor(tiles).astype(int)
    assert (base == base[:, :1]).all()
    assert np.min(np.abs(tiles-np.round(tiles))) > .035
    colors = set(map(tuple, base[:, 0]))
    assert colors <= ATLAS and len(colors) >= 3
    _round_trip(xyz, uv, normals)

    # Callers rotate and translate arrays in place. Never share those arrays.
    second = make(kind, seed)
    for a, b in zip((xyz, uv), second):
        assert np.array_equal(a, b) and not np.shares_memory(a, b)
    return (len(xyz), span, hi[2]), xyz.tobytes()


def test_templates():
    for kind in BUDGETS:
        stats, shapes = [], set()
        for seed in range(16):
            try:
                row, identity = _inspect(kind, seed)
            except AssertionError as error:
                raise AssertionError((kind, seed)) from error
            stats.append(row)
            shapes.add(identity)
        assert len(shapes) == 16
        low, high = np.min(stats, 0), np.max(stats, 0)
        print(f"{kind}: 16 designs, {int(low[0])}-{int(high[0])} triangles, "
              f"{low[1]:.3f}-{high[1]:.3f} m long, {low[2]:.3f}-{high[2]:.3f} m high")


def test_invalid_parameters():
    for kind, seed in (("car", 1), ("junk", -1), ("vehicles", 16), ("furniture", .5)):
        try:
            make(kind, seed)
        except ValueError:
            continue
        raise AssertionError((kind, seed))


if __name__ == "__main__":
    test_templates()
    test_invalid_parameters()
