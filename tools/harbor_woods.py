"""Leafless street trees, broken snags and granite for Scrap Roll's harbor.

One site represents one measured upright tree or one exposed rock formation.
The native XY pivot is the root for trees and the footprint center for stone.
The caller sets the recorder's base separately at each pivot. All bark, forks,
fracture planes and small companion stones are original miniature geometry.
"""
from __future__ import annotations

from collections import defaultdict
from math import atan2, cos, floor, hypot, sin, tau
from random import Random

import harbor_ground as ground
from harbor_blocks import _Grid, _Rect, _intersection, _pavement
from harbor_landmarks import _Draft


def _candidate(p, terrain, bounds, city):
    e = p.edid.lower()
    wood = p.subtype == "tree"
    if wood:
        # The tree catalog also contains logs, root piles and ground cover.
        if p.kit != "standing" or not e.startswith(("treemaple", "treeelmforest",
                "treeelmtree", "treeblasted", "treehero", "treegs")):
            return
        if any(k in e for k in ("branch", "fungal", "cluster", "pile", "fallen", "stump")):
            return
        x, y = p.x, p.y
    elif e.startswith(("rock", "terrainshelfrock")):
        x, y = p.center[:2]
    else:
        return
    if not (bounds[0] <= x < bounds[2] and bounds[1] <= y < bounds[3]):
        return
    point = terrain.sample(x, y)
    if point is None:
        return
    top = p.world_bounds[5] - point.surface
    w, d, h = p.dimensions
    if wood:
        if point.wet or not -380 < p.z-point.height < 460 or cos(p.rx)*cos(p.ry) < .72:
            return
        top = min(top, p.world_bounds[5]-p.z, h)
        if top < (325 if city else 495):
            return
        snag = "blasted" in e or "burnt" in e or e.startswith("treegs")
        key = "snag" if snag else "tree"
        title = "Charred snag" if snag else "Bare elm" if "elm" in e else "Silver maple"
        # Keep the angular spread of the measured crown. Compress exceptional
        # heights so even the broadest park elm stays below the street skyline.
        scale = min(1., (1080. if city else 1350.)/top)
        top *= scale
        w, d = (max(top*.19, min(top*1.06, v*scale)) for v in (w, d))
    else:
        # Project pitched slabs onto their original yaw axes. A sea stack has
        # only its exposed height, never the full height of the submerged box.
        if point.wet:
            # A tipped corner of a submerged bounding box alone is insufficient
            # evidence of a reef. Keep ledges attached to the shallow banks.
            top = min(top, p.center[2]+.48*h-point.surface)
            if point.surface-point.height > 535.:
                return
        if top < (96 if city else 155) or p.world_bounds[2] > point.surface+45:
            return
        w = abs(cos(p.ry))*w + abs(sin(p.ry))*(d*abs(sin(p.rx)) + h*abs(cos(p.rx)))
        d = d*abs(cos(p.rx)) + h*abs(sin(p.rx))
        if min(w, d) < (175 if city else 285):
            return
        cliff = p.subtype == "cliff"
        key = "granite" if cliff else "boulder"
        title = "Granite ledge" if cliff else "Boulder pile"
        scale = min(1., (2500. if cliff else 1160.)/max(w, d))
        w, d = w*scale, d*scale
        top = min(top, min(w, d)*.74, (445. if city else 615.) if cliff else 315.)
    # Permute the master reference numbers so adjacent records vary in shape.
    seed = (p.ref*2654435761) & 0x7fffffff
    return dict(x=x, y=y, w=w, d=d, top=top, yaw=(p.yaw+180.) % 360.-180.,
                key=key, seed=seed, title=title)


def _rank(row, frame):
    # Keep the Common and the surviving lines of trees along the east wharves
    # legible at both scales. The score never moves a tree to fill a gap.
    x, y = row["x"], row["y"]
    score = row["seed"]/2**31 + .26*min(1., row["top"]/1100.)
    cx, cy, k = frame
    margin = max(abs(x-cx), abs(y-cy))*k-ground.PLAY
    if margin > 0.:
        score -= min(.94, .21+margin/4650.)
    if row["key"] in ("tree", "snag"):
        if hypot(x-11800., y+17500.) < 3550.:
            score += 1.4
        elif 24000. < x < 35600. and -25400. < y < 4100.:
            score += .32
    return -score, row["seed"]


def _groups(rows, stage):
    """Sample short measured stands at the smaller scale, including gaps."""
    frame = ground.TRANSFORM[stage]
    rows.sort(key=lambda r: _rank(r, frame))
    if stage == "City":
        yield from rows
        return
    pitch = 1800.
    bins = defaultdict(list)
    for p in rows:
        bins[floor(p["x"]/pitch), floor(p["y"]/pitch)].append(p)
    seen = set()
    for p in rows:
        if p["seed"] in seen:
            continue
        seen.add(p["seed"])
        yield p
        count = p["seed"] % 4
        if not count:
            continue
        x, y = p["x"], p["y"]
        i, j = floor(x/pitch), floor(y/pitch)
        neighbors = []
        for u in range(i-1, i+2):
            for v in range(j-1, j+2):
                for q in bins.get((u, v), ()):
                    dist = hypot(q["x"]-x, q["y"]-y)
                    if 140 < dist < pitch and q["seed"] not in seen:
                        neighbors.append((dist, q["seed"], q))
        for _, seed, q in sorted(neighbors)[:count]:
            seen.add(seed)
            yield q


class _Count:
    """Count actual triangles, including the variable number of side forks."""
    triangles = 0

    def face(self, key, vertices, uv=None):
        self.triangles += len(vertices)-2


def sites(survey, terrain, bounds, stage):
    """Return registered native sites within a west, south, east, north crop."""
    stage = {1: "City", 2: "Relief"}.get(stage, stage)
    if stage not in ("City", "Relief") or bounds[0] >= bounds[2] or bounds[1] >= bounds[3]:
        raise ValueError("Expected City or Relief and a nonempty native XY crop")
    city = stage == "City"
    cx, cy, k = ground.TRANSFORM[stage]
    west, south, east, north = terrain.bounds
    full = min(cx-west, cy-south, east-cx, north-cy)*k >= ground.PLAY
    candidates = defaultdict(list)
    for p in survey.placements(bounds, "landscape", subtypes=("tree", "rock", "cliff")):
        row = _candidate(p, terrain, bounds, city)
        if row:
            kind = "tree" if row["key"] == "snag" else row["key"]
            candidates[kind].append(row)
    lanes = _pavement(survey, bounds)
    occupied = _Grid()
    output = []
    used = 0
    # Unused ledge and boulder allowances pass to the trees.
    limits = (("granite", 6000 if city else 8800),
              ("boulder", 11700 if city else 13100), ("tree", 44600))
    for kind, limit in limits:
        for row in _groups(candidates[kind], stage):
            w, d = row["w"], row["d"]
            if kind == "tree":
                # A dry native bank can disappear in the final simplified bay.
                x, y = row["x"], row["y"]
                if full and max(abs(x-cx), abs(y-cy))*k <= ground.EDGE:
                    if ground.height(stage, terrain, x, y) <= ground.SEA+.01:
                        continue
                # Reserve the trunk and room for a second stem, not the crown.
                w = d = max(76., .145*row["top"], .20*max(w, d))
            else:
                w, d = .84*w, .84*d
            base = _Rect(row["x"], row["y"], w, d, row["yaw"], 0., row["seed"])
            if any(_intersection(base, q) for grid in (lanes, occupied) for q in grid.near(base)):
                continue
            count = _Count()
            emit(count, row)
            if used + count.triangles > limit:
                break
            used += count.triangles
            occupied.add(base)
            output.append(row)
    return sorted(output, key=lambda row: row["seed"])


def _limb(m, path, radii, bark, grain, *, root=False):
    """One continuous triangular taper with a bent spine and a closed tip."""
    x, y, z = (b-a for a, b in zip(path[0], path[-1]))
    azimuth, elevation = atan2(y, x), atan2(z, hypot(x, y))
    c, s = cos(azimuth), sin(azimuth)
    u = (-s, c, 0.)
    v = (-c*sin(elevation), -s*sin(elevation), cos(elevation))
    radial = [tuple(a*cos(t)+b*sin(t) for a, b in zip(u, v))
              for t in (0., tau/3, 2*tau/3)]
    rings = [[tuple(t+r*d for t, d in zip(point, axis)) for axis in radial]
             for point, r in zip(path, radii)]
    if root or len(rings) > 1:
        m.face("Wood", rings[0][::-1], [(0., 0.), (1., 0.), (.3, 1.)])
    for i, a in enumerate(rings):
        y0 = .96 - .89*i/len(rings)
        y1 = .96 - .89*(i+1)/len(rings)
        for j in range(3):
            x0 = grain+.061*j
            x1 = x0+.061
            if i+1 < len(rings):
                b = rings[i+1]
                pts = [a[j-1], a[j], b[j], b[j-1]]
                uv = [(x0,y0), (x1,y0), (x1,y1), (x0,y1)]
            else:
                pts = [a[j-1], a[j], path[-1]]
                uv = [(x0,y0), (x1,y0), ((x0+x1)*.5,y1)]
            mat = bark[j]
            if mat == "Wood":
                uv = [(v, 1.-u) for u, v in uv]
            m.face(mat, pts, uv)


def _tree(m, rng):
    w, d, h = m.site["w"], m.site["d"], m.site["top"]
    snag = m.site["key"] == "snag"
    rnd = rng.uniform
    if snag:
        bark = rng.choice((("Roof", "Asphalt", "Wood"), ("Asphalt", "Roof", "Roof")))
    else:
        bark = rng.choice((("Concrete", "White", "Concrete"), ("Wood", "Concrete", "Rock"),
                           ("White", "Concrete", "White"), ("Concrete", "Rock", "Concrete")))
    grain = rnd(.05, .72)
    r = min(h*rnd(.037, .054), min(w, d)*.138)

    def point(angle, spread, z):
        return w*cos(angle)*spread, d*sin(angle)*spread, h*z

    # A crooked leader, flared foot and two crotches. Trees are deliberately
    # asymmetric, with the lower fork reaching toward the longer crown axis.
    phase = rnd(-.58, .58) + rng.choice((0., tau*.5))
    root = (0., 0., -.036*h)
    low = point(phase, rnd(.02, .085), rnd(.29, .45))
    high = point(phase-2.3, rnd(.02, .115), rnd(.58, .72))
    top = point(phase+rnd(1.7, 3.6), rnd(.08, .26), 1.)
    if m.detail:
        foot = point(phase+1.1, .014, .11)
        _limb(m, (root, foot, low, high, top), (1.46*r, r, .79*r, .55*r), bark, grain, root=True)
    else:
        _limb(m, (root, low, high, top), (1.28*r, .77*r, .53*r), bark, grain, root=True)
    count = 2 if snag else 3
    for i in range(count):
        angle = phase + 2.36*i + rnd(-.22, .22)
        start = high if i == count-1 else low
        z = start[2]/h
        finish = min(.965, z+rnd(.21, .43))
        elbow = point(angle, rnd(.19, .31), .56*z+.44*finish)
        end = point(angle+rnd(-.4, .4), rnd(.34, .48), finish)
        radius = (.325 if start is high else .49)*r
        if m.detail or i == 0:
            _limb(m, (start, elbow, end), (radius, radius*.55), bark, grain)
        else:
            _limb(m, (start, end), (radius,), bark, grain)
        if m.detail and (not snag or i == 0):
            turn = rng.choice((-1., 1.))*rnd(.55, 1.05)
            tip = point(angle+turn, rnd(.26, .45), min(.98, finish+rnd(-.05, .18)))
            _limb(m, (elbow, tip), (.29*radius,), bark, grain)
    if m.detail:
        for i in range(rng.randint(1, 3)):
            start = low if i == 1 else high
            tip = point(phase-1.13+i*1.55, rnd(.17, .35), start[2]/h+rnd(.07, .23))
            _limb(m, (start, tip), (.22*r,), bark, grain)


def _stone(m, rng):
    """Chipped slabs and piles with inclined shoulders and offset summits."""
    rnd = rng.uniform
    ledge = m.site["key"] == "granite"
    along = m.site["w"] >= m.site["d"]
    side = rng.choice((-1., 1.))

    def chunk(x, y, a, b, h, n):
        def pos(u, v, z):
            return (u, v, z) if along else (-v, u, z)

        phase = rnd(-.35, .35)
        lower, upper, uv = [], [], []
        for i in range(n):
            angle = phase+i*tau/n+rnd(-.085, .085)
            u, v = cos(angle), sin(angle)
            k = rnd(.67, .88) if ledge else rnd(.52, .77)
            lower.append(pos(x+a*u, y+b*v, -.23*h))
            upper.append(pos(x+a*u*k, y+b*v*k, h*(rnd(.55, .77)+.13*u*side)))
            uv.append((.5+.46*u*k, .5-.46*v*k))
        # A ledge has a long fracture crest. The smaller boulders have a
        # single worn summit that shifts toward either shoulder.
        if ledge and n >= 6:
            tilt = rnd(-.12, .12)
            tips = [(pos(x+a*t*.31, y+b*t*tilt, h*(1. if t==side else rnd(.79, .96))),
                     (.5+.31*.46*t, .5-.46*t*tilt)) for t in (-1., 1.)]
            crown = [tips[int(uv[i][0]+uv[i-1][0] > 1.)] for i in range(n)]
        else:
            summit = pos(x+side*.18*a, y+rnd(-.19, .19)*b, h)
            crown = [(summit, (.5, .5))]*n
        for i in range(n):
            u0, u1 = i/n, (i+1)/n
            m.face("Rock", [lower[i-1], lower[i], upper[i], upper[i-1]],
                   [(u0,.98), (u1,.98), (u1,.17), (u0,.17)])
            tip, tex = crown[i]
            m.face("Rock", [upper[i-1], upper[i], tip], [uv[i-1], uv[i], tex])
            if crown[i-1] != crown[i]:
                m.face("Rock", [crown[i-1][0], upper[i-1], tip], [crown[i-1][1], uv[i-1], tex])
        m.face("Dirt", lower[::-1], uv[::-1])

    chunk(-.072*side, 0., .426, .47, 1., rng.choice((6, 7)) if ledge else rng.choice((4, 5, 6)))
    if m.detail:
        chunk(.285*side, rnd(-.15, .15), .21, rnd(.21, .34), rnd(.37, .72), 4)


def emit(model, site, detailed=True):
    """Append one site in absolute native XY at the recorder's current base."""
    m = _Draft(model, site, detailed)
    rng = Random(site["seed"])
    if site["key"] in ("tree", "snag"):
        m.frame(site["w"], site["d"], site["top"])
        _tree(m, rng)
    else:
        m.frame(1., 1., 1.)
        _stone(m, rng)
