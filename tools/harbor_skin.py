"""Material assignments and stationary terrain for Scrap Roll's harbor.

Build with the same terrain and installed-name catalog for both stages.
The movable Relief pieces consume palette() directly. It returns local deck
positions and indices, then one material, three UVs, three corner normals and
a water flag per face. Set model.phase to zero before passing UVs to Model.face.
The active and stationary surfaces meet on exactly the same indexed edges.
"""
from __future__ import annotations

from collections import defaultdict
import math
from types import SimpleNamespace

import numpy as np

from commonwealth_terrain import CELL
import harbor_ground as ground
import kit


bindings = {}
_LOD = "Atlas"
_TRIS = 19000
_DRAWS = 16
_NEW = {
    # Native repeat distances and grain directions for each illustrated scan.
    "HarborOutcrop": (6144., -.19),
    "HarborRidge": (1260., .45), "HarborPines": (1260., -.36),
    "HarborCinder": (1260., .74), "HarborSalt": (1260., -.59),
    "HarborBasin": (1260., .16), "HarborWeeds": (1260., -.18),
    "HarborWaste": (1260., .33), "HarborFlood": (1260., -.45),
    **{name:(period,0.) for name,period in ground.STREET_PITCH.items()},
}
for _key in _NEW:
    kit.SIZE.setdefault(_key, 1.)


def _bind(tag, paths):
    paths = tuple(paths)
    if not tag.isalnum() or len(paths) != 3 or not all(paths):
        raise ValueError(f"Invalid terrain binding for {tag}")
    if bindings.setdefault(tag, paths) != paths:
        raise ValueError(f"Conflicting terrain sources for {tag}")
    kit.SIZE[tag] = 1.


def _seam(points, faces, source, axis, origin, pitch):
    """Cut every crossing, including neighboring non-atlas edges, once.

    Adjacent triangles share a single interpolated vertex. Treat points less
    than one deck unit from a boundary as already on it. Their positions stay
    fixed, and an edge texel absorbs the difference without a subpixel sliver.
    """
    line = points[faces, axis]
    low, high = line.min(1), line.max(1)
    if np.max(high-low) >= pitch:
        raise ValueError("Terrain samples must be finer than the LOD tile grid")
    split = origin + (np.floor((low+1.-origin)/pitch) + 1.) * pitch
    cut = high > split+1.
    if not cut.any():
        return points, faces, source
    extra, pieces, parents = [], [], []
    cache = {}

    def crossing(a, b, edge):
        if b < a:
            a, b = b, a
        if (a, b) not in cache:
            p, q = points[a], points[b]
            t = (edge-p[axis])/(q[axis]-p[axis])
            v = p + (q-p)*t
            v[axis] = edge
            cache[a, b] = len(points) + len(extra)
            extra.append(v)
        return cache[a, b]

    for i in np.flatnonzero(cut):
        tri, edge = faces[i], split[i]
        sides = line[i]-edge
        sides[abs(sides) <= 1.] = 0.
        lower, upper = [], []
        for j in range(3):
            if sides[j-1]*sides[j] < 0:
                idx = crossing(tri[j-1], tri[j], edge)
                lower.append(idx)
                upper.append(idx)
            if sides[j] <= 0:
                lower.append(tri[j])
            if sides[j] >= 0:
                upper.append(tri[j])
        for region in (lower, upper):
            for k in range(2, len(region)):
                pieces.append((region[0], region[k-1], region[k]))
                parents.append(source[i])
    return (np.concatenate((points, np.asarray(extra))),
            np.concatenate((faces[~cut], np.asarray(pieces, dtype=np.int32))),
            np.concatenate((source[~cut], np.asarray(parents, dtype=np.int32))))


def _smooth_labels(surface, labels):
    """Remove isolated color spikes, leaving banks and water entirely fixed."""
    a = surface.faces.ravel().astype(np.int64)
    b = np.roll(surface.faces, -1, axis=1).ravel()
    ids = np.minimum(a, b)*len(surface.points)+np.maximum(a, b)
    order = np.argsort(ids)
    edge = np.flatnonzero(ids[order[1:]] == ids[order[:-1]])
    i, j = order[edge]//3, order[edge+1]//3
    land = ~surface.water[i] & ~surface.water[j]
    i, j = i[land], j[land]
    keys, code = np.unique(labels, return_inverse=True)
    for _ in range(2):
        votes = np.zeros((len(labels), len(keys)), dtype=np.uint8)
        np.add.at(votes, (i, code[j]), 1)
        np.add.at(votes, (j, code[i]), 1)
        strong = np.argmax(votes, axis=1)
        replace = (votes.max(1) >= 2) & (strong != code)
        replace[j[replace[i] & replace[j]]] = False
        code[replace] = strong[replace]
    return keys[code]


def _patch(x, y, pitch, angle, seed):
    """Smooth spatial variation at the same native positions on both maps."""
    c, s = math.cos(angle)/pitch, math.sin(angle)/pitch
    u, v = x*c+y*s, y*c-x*s
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    u, v = u-i, v-j
    u, v = u*u*(3.-2.*u), v*v*(3.-2.*v)
    knots = np.random.Generator(np.random.PCG64(seed)).uniform(-1., 1., (256, 256))
    lower = knots[j%256, i%256]*(1.-u) + knots[j%256, (i+1)%256]*u
    upper = knots[(j+1)%256, i%256]*(1.-u) + knots[(j+1)%256, (i+1)%256]*u
    return lower*(1.-v) + upper*v


def _regions(surface, catalog):
    """Choose broad, continuous patches registered to the native landscape."""
    cx, cy, k = ground.TRANSFORM[surface.stage]
    xy = surface.points[surface.faces, :2].mean(1)
    x, y = (xy/k + (cx, cy)).T
    base = surface.material
    labels = np.array(ground.MATERIALS, dtype=object)[base]
    # Break the rectangular edge of each LAND quadrant with a shallow bend
    # that is shared across both scales. Register LOD pixels without this bend.
    wx = x + 245.*np.sin(y/1130.) + 108.*np.sin((x+y)/610.)
    wy = y + 210.*np.sin(x/935.) + 135.*np.cos((y-x)/790.)
    family = np.array([catalog.dominant(u, v) or "" for u, v in zip(wx, wy)], dtype=object)
    land = ~surface.water
    urban = (base == 5) | np.isin(family, ("brick", "rubble", "asphalt"))
    rock = (base == 3) | (family == "granite")
    salt = (base == 1) | np.isin(family, ("sand", "shore"))
    ash = family == "ash"
    # The four gravel basins follow the measured clusters of quarry blocks.
    basin = np.zeros(len(base), dtype=bool)
    for px, py, rx, ry in ((-44200., 82300., 7600., 6200.), (66600., 69600., 6600., 4800.),
                           (13900., -82300., 6100., 6800.), (-57500., -13400., 4600., 3800.)):
        basin |= ((wx-px)/rx)**2 + ((wy-py)/ry)**2 < 1.

    # Long weather fronts give the distant map texture room to read. Shorter
    # breaks feature the more detailed native and illustrated ground tiles.
    a = x + 3780.*_patch(x, y, 11400., .53, 31)
    b = y + 3750.*_patch(x, y, 12600., -.39, 37)
    front = (.74*_patch(a, b, 9200., .61, 283)
             + .46*_patch(a, b, 4710., -.19, 573)
             + .24*_patch(a, b, 2270., 1.26, 139))
    fleck = (.72*_patch(a, b, 4900., -.51, 263)
             + .43*_patch(a, b, 2680., .76, 101)
             + .21*_patch(a, b, 1410., 1.61, 43))
    # Long-range terrain atlases look soft at street level. Keep them in
    # the landscape beyond the edge and use full landscape layers wherever
    # the player can roll. Vary the start of the distant band with relief.
    edge = np.max(np.abs(xy), axis=1)
    apron = 560. + 500.*np.clip(front, -.8, .8)
    detail = urban & ~salt & ~rock & (edge <= ground.PLAY+apron)
    atlas = land & (edge > ground.PLAY+apron) & (front < .31 + .04*urban - .13*salt - .1*rock)
    labels[atlas] = _LOD
    local = land & ~atlas
    # High-detail strata below streets, salt pans and split ridge tops.
    fine = local & (fleck < np.where(urban,-.07,.055))
    for key in catalog.tiles:
        labels[fine & (family == key)] = "GameLand" + key.title()
    # Brick debris is generally a small overlay on a larger rubble base.
    if "brick" in catalog.tiles:
        labels[fine & urban & (family == "rubble") & (front > .44)] = "GameLandBrick"

    illustration = local & (fleck >= .12)
    labels[illustration & (base == 2)] = "HarborWeeds"
    labels[illustration & np.isin(family, ("forest", "scrub"))] = "HarborPines"
    labels[illustration & rock] = "HarborRidge"
    labels[illustration & salt] = "HarborSalt"
    labels[illustration & (family == "mud")] = "HarborFlood"
    labels[illustration & urban] = "HarborWaste"
    labels[illustration & ash] = "HarborCinder"
    # Follow the native LAND type first. Broken plots are visible beneath a
    # collected building. Brick lanes and concrete plazas read as separate
    # surfaces, with the same coordinates in City and Relief. Native patches
    # and all water borders keep their installed texture sampling.
    lots = local & detail & ~fine & ~ash & ~basin
    labels[lots & (family == "asphalt")] = "HarborTarSeal"
    labels[lots & (family == "brick")] = "HarborHerringbone"
    labels[lots & (family == "rubble")] = "HarborFooting"
    neutral = lots & (base == 5) & ~np.isin(family, ("asphalt","brick","rubble"))
    labels[neutral & (fleck < .19)] = "HarborFlagstone"
    labels[neutral & (fleck >= .19)] = "HarborFooting"
    labels[local & basin & (fleck > -.4)] = "HarborBasin"
    # Near the horizon a single view can span dozens of small rock repeats.
    # Vary the handover on both maps but keep surveyed granite and LOD tiles.
    stone = np.isin(labels, ("HarborRock","HarborRidge"))
    wide = (edge > ground.PLAY-1960.+1320.*front) | (front-.26*fleck>.27)
    labels[stone & wide] = "HarborOutcrop"
    labels = _smooth_labels(surface, labels)
    assert not np.any((labels == _LOD) & (edge <= ground.PLAY))
    return labels


def _lod_key(tile, normal):
    level, x, y = tile
    return (f"GameLandL{level}{'E' if x >= 0 else 'W'}{abs(x)}"
            f"{'N' if y >= 0 else 'S'}{abs(y)}{normal[6]}")


def _atlas(surface, catalog, points, faces, source, tags, uv, level):
    cx, cy, k = ground.TRANSFORM[surface.stage]
    bins = defaultdict(list)
    base = surface.material[source]
    material = np.array(ground.MATERIALS, dtype=object)
    indices = np.flatnonzero(tags == _LOD)
    centres = points[faces[indices], :2].mean(1)/k + (cx, cy)
    for i, (x, y) in zip(indices, centres):
        tile = catalog.lod_at(x, y, min_level=level)
        if tile is None:
            tags[i] = material[base[i]]
        else:
            bins[tile].append(i)
    for tile, rows in bins.items():
        ids = np.array(rows)
        size, ix, iy = tile
        span = CELL*size
        native = points[faces[ids], :2]/k + (cx, cy)
        tex = (native-(ix*CELL, iy*CELL))/span
        tex[:, :, 1] = 1.-tex[:, :, 1]
        # Leave a filter margin at the tile edge. If a very thin wedge loses
        # its UV area in half precision, use its local repeat material instead.
        tex = np.clip(tex, 1./2048., 1.-1./2048.)
        half = tex.astype(np.float16).astype(float)
        good = np.linalg.det(half[:, 1:]-half[:, :1]) < -1.e-12
        tags[ids[~good]] = material[base[ids[~good]]]
        if not good.any():
            continue
        ids = ids[good]
        # Terrain atlas normals are model-space. One commissioned tangent-
        # space pair per tile keeps the draw count independent of land paint.
        n = np.bincount(base[ids], minlength=len(material))
        normal = ("HarborPaving" if n[5]*3 > n.sum() else
                  "HarborRock" if n[3]*3 > n.sum() else "HarborDirt")
        name = _lod_key(tile, normal)
        _bind(name, (catalog.lod[tile][0], f"{kit.MOD}/{normal}_n.dds", f"{kit.MOD}/{normal}_s.dds"))
        tags[ids] = name
        uv[ids] = tex[good]*(1., -1.)


def grain(coords):
    """Bend geological strata in native XY using two area-preserving shears.

    Each displacement depends only on the other axis. Both shears have
    determinant one. The same location gets the same phase on both boards.
    """
    u,v = np.moveaxis(coords,-1,0)
    x = u + 2040.*np.sin(v/5580.+.73) + 304.*np.sin(v/1430.-.45)
    y = v + 1740.*np.sin(x/4940.-1.42) + 270.*np.sin(x/1220.+1.30)
    return np.stack((x,y),axis=-1)


def _repeats(stage, catalog, points, faces, tags, uv):
    defaults = SimpleNamespace(points=points, stage=stage)
    for name in np.unique(tags):
        if name.startswith("GameLandL"):
            continue
        ids = np.flatnonzero(tags == name)
        if name in ground.MATERIALS:
            tex = ground._uv(defaults, ground.MATERIALS.index(name))[faces[ids]]
            if name in ("HarborRock", "HarborScrub", "HarborDirt", "HarborSand"):
                pitch = ground.PITCH[ground.MATERIALS.index(name)]
                tex = grain(tex*(pitch/kit.SIZE[name]))*(kit.SIZE[name]/pitch)
        else:
            if name in _NEW:
                pitch, angle = _NEW[name]
            else:
                key = name.removeprefix("GameLand").lower()
                _bind(name, catalog.tiles[key])
                pitch = 512. if key in ("rubble", "brick", "asphalt") else 1024.
                angle = 0. if key == "asphalt" else .49
            c, s = math.cos(angle), math.sin(angle)
            xy = ground.native_xy(stage, points[faces[ids], :2])
            if name in _NEW and name not in ground.STREET_PITCH:
                xy = grain(xy)
            tex = xy @ ((c, -s), (s, c)) * (kit.SIZE[name]/pitch)
        # Model.face wraps at the triangle centroid. Check the same values
        # that reach the NIF writer, including any long thin coastal triangles.
        size = kit.SIZE[name]
        game = tex*(1., -1.)/size
        game -= np.floor(game.mean(1))[:, None, :]
        half = game.astype(np.float16).astype(float)
        bad = np.linalg.det(half[:, 1:]-half[:, :1]) >= -1.e-12
        if bad.any():
            mid = tex[bad].mean(1)[:, None, :]
            tex[bad] = mid + np.asarray(((-1., -1.), (1., -1.), (0., 1.)))*(size/1024.)
        uv[ids] = tex


def palette(stage, terrain, catalog):
    """Return points, faces, material keys, Model.face UVs, normals and water."""
    stage = ground._stage(stage)
    surface = ground._surface(stage, terrain)
    labels = _regions(surface, catalog)
    points, faces = surface.points, surface.faces
    source = np.arange(len(faces), dtype=np.int32)
    level = 4 if stage == "City" else 8
    cx, cy, k = ground.TRANSFORM[stage]
    for axis, centre in enumerate((cx, cy)):
        points, faces, source = _seam(points, faces, source, axis, -centre*k, level*CELL*k)
    tags = labels[source]
    uv = np.empty((len(faces), 3, 2))
    water = surface.water[source]
    _atlas(surface, catalog, points, faces, source, tags, uv, level)
    _repeats(stage, catalog, points, faces, tags, uv)
    mesh = SimpleNamespace(points=points, faces=faces)
    normals = ground._normals(mesh, points[faces], water)
    return points, faces, tags, uv, normals, water


def make(stage, terrain, catalog, *, prepared=None):
    """Build the City deck or just the immovable water and rim of Relief."""
    stage = ground._stage(stage)
    points, faces, tags, uv, normals, water = (prepared if prepared is not None else
                                               palette(stage, terrain, catalog))
    fixed = np.ones(len(tags), dtype=bool)
    if stage == "Relief":
        centres = points[faces, :2].mean(1)
        fixed = water | (np.max(abs(centres), axis=1) > ground.PLAY)
    draws = []
    for tag in np.unique(tags[fixed]):
        ids = np.flatnonzero(fixed & (tags == tag))
        for chunk in np.array_split(ids, math.ceil(len(ids)/_TRIS)):
            draws.append((tag, chunk))
    draws.sort(key=lambda row: -len(row[1]))
    count = max(math.ceil(len(draws)/_DRAWS), math.ceil(fixed.sum()/_TRIS))
    models, totals = [], []
    stem = f"Map{stage}Coast"

    def add_model():
        model = kit.Model(stem + (str(len(models)+1) if models else ""))
        model.begin()
        model.phase[:] = 0.
        models.append(model)
        totals.append(0)

    for _ in range(count):
        add_model()
    for tag, ids in draws:
        candidates = [i for i, model in enumerate(models)
                      if len(model.parts) < _DRAWS and tag not in model.parts]
        if not candidates:
            add_model()
            candidates = [len(models)-1]
        i = min(candidates, key=totals.__getitem__)
        model = models[i]
        for j in ids:
            model.face(tag, points[faces[j]], uv[j], normals[j])
        totals[i] += len(ids)
    return [model for model in models if model.parts]
