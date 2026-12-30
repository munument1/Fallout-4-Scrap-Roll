"""Batch the movable Relief coast without changing its triangles or pivots."""
from collections import defaultdict
import re
from types import SimpleNamespace

import numpy as np

from commonwealth_terrain import CELL
import harbor_ground as ground
from harbor_materials import TILES
import harbor_skin as skin


_SHORE = {"HarborSand", "HarborSalt", "GameLandSand", "GameLandShore"}
_TILE = re.compile(r"GameLandL(\d+)([EW])(\d+)([NS])(\d+)[PRD]")


def _patches(points, faces, tags):
    """Join triangles of matching paint on shared edges across pickup lots."""
    a = faces.astype(np.int64).ravel()
    b = np.roll(faces, -1, axis=1).ravel()
    edge = np.minimum(a, b)*len(points) + np.maximum(a, b)
    order = np.argsort(edge)
    pair = np.flatnonzero(edge[order[:-1]] == edge[order[1:]])
    i, j = order[pair]//3, order[pair+1]//3
    same = tags[i] == tags[j]
    p, q = i[same], j[same]
    root = np.arange(len(faces))
    while True:
        x, y = root[p], root[q]
        if np.array_equal(x, y):
            break
        np.minimum.at(root, np.maximum(x, y), np.minimum(x, y))
        root = root[root]
    seam = order[pair[~same]]
    length = np.linalg.norm(points[a[seam], :2]-points[b[seam], :2], axis=1)
    borders = defaultdict(lambda: defaultdict(float))
    for x, y, span in zip(root[i[~same]], root[j[~same]], length):
        borders[x][y] += span
        borders[y][x] += span
    return root, borders


def _project(tag, xyz):
    """Extend only the actual neighboring LOD tile, within its native bounds."""
    match = _TILE.fullmatch(tag)
    if not match:
        return None
    level, east, x, north, y = match.groups()
    anchor = (int(x) if east == "E" else -int(x), int(y) if north == "N" else -int(y))
    cx, cy, scale = ground.TRANSFORM["Relief"]
    native = xyz[:, :, :2]/scale + (cx, cy)
    span = CELL * int(level)
    tex = (native - np.asarray(anchor)*CELL)/span
    # harbor_skin._seam snaps positions within one local unit of a border.
    margin = 1./(scale*span)
    if tex.min() < -margin or tex.max() > 1.+margin:
        return None
    tex[:, :, 1] = 1.-tex[:, :, 1]
    tex = np.clip(tex, 1./2048., 1.-1./2048.)
    half = tex.astype(np.float16).astype(float)
    if np.any(np.linalg.det(half[:, 1:]-half[:, :1]) >= -1.e-12):
        return None
    return tex*(1., -1.)


def land(points, faces, tags, uv, working, pitch):
    """Grow native tiles and the larger soil patches into tiny inland flecks.

    Work before cutting sectors so the square grid cannot become a color
    boundary. Keep all original LOD, beach and salt shapes, and at least the
    largest connected example of each repeat. Water and the fixed rim use
    the input palette unchanged.
    """
    if not len(working):
        return tags, uv
    tri = faces[working]
    paint = tags[working].astype(object)
    root, borders = _patches(points, tri, paint)
    xy = points[tri, :2]
    area = np.bincount(root, weights=.5*np.linalg.det(xy[:, 1:]-xy[:, :1]))
    patches = np.flatnonzero(area)
    # Start with the largest patches so a merged neighbor already has its
    # final paint. A newly colored patch must share a real edge with it.
    patches = patches[np.argsort(-area[patches], kind="stable")]
    retained = set()
    choices = {}
    result = tags.astype(object)
    tex = uv.copy()
    repeated = []
    order = np.argsort(root, kind="stable")
    starts = np.r_[0, np.bincount(root).cumsum()]
    for p in patches:
        tag = paint[p]
        if tag in _SHORE:
            continue
        choices[p] = tag
        if tag.startswith("GameLandL") or tag not in retained or area[p] >= .065*pitch*pitch:
            retained.add(tag)
            continue
        rows = working[order[starts[p]:starts[p+1]]]
        neighbors = borders[p]
        for q in sorted(neighbors, key=neighbors.get, reverse=True):
            if q not in choices:
                continue
            candidate = choices[q]
            if candidate.startswith("GameLandL"):
                projected = _project(candidate, points[faces[rows]])
                if projected is None:
                    continue
                tex[rows] = projected
            elif candidate != tag:
                repeated.extend(rows)
            choices[p] = candidate
            result[rows] = candidate
            break
    if repeated:
        # Reuse the original pitch, world-space warp and half-precision UV
        # checks. No new materials are introduced by the connected patches.
        tiles = {k.removeprefix("GameLand").lower(): v for k, v in skin.bindings.items()
                 if k.startswith("GameLand") and not k.startswith("GameLandL")}
        changed = np.empty((len(repeated), 3, 2))
        skin._repeats("Relief", SimpleNamespace(tiles=tiles), points,
                      faces[repeated], result[repeated], changed)
        tex[repeated] = changed
    return result, tex


def keep_repeat(model, key, uv, normals):
    """Retain world-locked pavement down an entire visible highway deck.

    A sector that already needs this material can keep it on the other
    faces of that deck as well. Long span beams also need more than one
    repeat for the intended detail to read.
    """
    if key == "HarborTown":
        return False
    deck = (model.startswith("MapReliefExpressway") and
            key in ("HarborPaving", "HarborConcrete") and
            np.any(normals[:, 0, 2] > .6))
    return deck or np.ptp(uv, axis=1).max() > 5.


def town(key, uv, counts):
    """Map each road polygon or cut-wall quad onto its matching Town tile.

    A face wider than one repeat is fitted as a unit. Both triangles keep
    exactly the same scale and origin at the diagonal. The inset matches
    the original repeat crop and leaves room for mip filtering.
    """
    if key == "HarborTown":
        return uv
    tile = np.asarray(TILES[key.removeprefix("Harbor")])
    first = np.cumsum(counts)-counts
    low = np.minimum.reduceat(uv.min(1), first, axis=0)
    high = np.maximum.reduceat(uv.max(1), first, axis=0)
    mid = (low+high)*.5
    span = np.maximum((high-low).max(1, keepdims=True), 1.)
    half_extent = .5*(high-low)/span
    offset = np.clip(mid, half_extent, 1.-half_extent) - mid/span
    local = uv/np.repeat(span, counts, axis=0)[:, None] + np.repeat(offset, counts, axis=0)[:, None]
    tex = (tile + .024 + .952*local)/(8., 4.)
    # Small oblique wall ends can collapse under the NIF's 16-bit UVs.
    half = tex.astype(np.float16).astype(float)
    bad = np.linalg.det(half[:, 1:]-half[:, :1])*np.sign(np.linalg.det(uv[:, 1:]-uv[:, :1])) <= 1.e-12
    if bad.any():
        # Open up both faces of a slender quad together so they continue
        # to share both endpoints of their diagonal after quantization.
        fix = np.repeat(np.logical_or.reduceat(bad, first), counts)
        width = np.maximum(high-low, 1.e-12)
        unit = ((uv[fix]-np.repeat(low, counts, axis=0)[fix, None]) /
                np.repeat(width, counts, axis=0)[fix, None])
        tex[fix] = (tile + .024 + .952*unit)/(8., 4.)
    return tex
