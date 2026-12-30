"""Shared topography for the two stages of each expansion board.

The playable border sets a common XY transform. The land, inland lakes and
ocean meet on the same indexed edges. Height queries use these exact faces,
including clipped shore triangles, so a moving parcel stays seated until it
is collected. The geometry uses Scrap Roll's existing original materials.
"""
from __future__ import annotations

from functools import lru_cache
import math

import numpy as np

import dlc_terrain
import harbor_ground as ground
import harbor_skin as skin
import kit


PLAY, EDGE, SEA = ground.PLAY, ground.EDGE, ground.SEA

# Approximate occupied footprints, in native XY and radii. Paving is restricted
# to mild grades so cliffs keep their geology even inside a town.
_PADS = {
    "Harbor": (
        (55300,34100,3300,3300), (16200,-24400,4300,4300),
        (-21200,4800,2800,2800), (13800,34800,2700,2700),
        (7200,-31000,3200,3200), (32400,35000,3400,3400),
        (42100,-23900,3400,3400), (38200,2600,2100,2100),
        (-6800,21200,3600,3600), (9200,43600,2100,2100),
        (-1000,-8400,2000,2000),
    ),
    "Nuka": (
        (2300,-11300,6900,9800), (10600,10300,5400,5600),
        (-16700,-2200,6100,7300), (-12600,17400,8300,6300),
        (-1800,35400,4100,5700), (-33800,-18900,4200,4600),
        (4000,-37400,4300,5700),
    ),
}
_TILES = {
    "Harbor": ("HarborWater","HarborSalt","HarborPines","HarborRidge",
               "HarborFlood","HarborPaving","HarborShoal"),
    "Nuka": ("HarborWater","HarborSand","HarborWeeds","HarborRock",
             "HarborBasin","HarborPaving","HarborShoal"),
}
_GRAIN = {key: (ground.PITCH[i],ground.ANGLE[i])
          for i,key in enumerate(ground.MATERIALS)}
_GRAIN.update(skin._NEW)


def _sample(terrain, axis):
    """Return native ground and water levels, including the far ocean horizon."""
    cx, cy = terrain.center
    delta = axis / terrain.scale
    h = np.empty((len(axis),len(axis)))
    water = np.empty_like(h)
    for j,y in enumerate(cy+delta):
        for i,x in enumerate(cx+delta):
            point = terrain.sample(float(x),float(y))
            if point is None:
                # The island master ends offshore, before the scenic edge.
                if max(abs(axis[i]),abs(axis[j])) <= dlc_terrain.HALF_SPAN:
                    raise ValueError("Survey does not cover the playable board. Load the full region.")
                h[j,i],water[j,i] = terrain.default_land,terrain.default_water
            else:
                h[j,i] = point.height
                water[j,i] = point.water if point.water is not None else np.nan
    depth = np.where(np.isfinite(water),h-water,1000.)
    return h,water,depth


def _elevation(level,datum,scale):
    # Keep the transferred elevations legible without lifting the player over
    # roofs. Only the outer, unplayable ridges can exceed the rolling shelf.
    return -153.*np.expm1(-np.maximum(0.,level-datum)*scale/1230.)


def _water_heights(points,faces,water,levels):
    """Raise pond surfaces and pin interpolated shore vertices to their level."""
    size = levels.size
    wet = points[:size,2] == SEA
    points[:size,2][wet] = levels.ravel()[wet]
    if len(points)==size:
        return
    # Every newly cut vertex belongs to at least one wet triangle containing
    # an original sample. A lake crossing two cell heights keeps a shared edge.
    ids = faces[water]
    ids = ids[(ids>=size).any(1)]
    old = ids<size
    values = np.where(old,points[ids,2],0.).sum(1)/old.sum(1)
    row,corner = np.where(~old)
    extra = ids[row,corner]-size
    count = np.bincount(extra,minlength=len(points)-size)
    if (count==0).any():
        raise ValueError("Disconnected shoreline vertex")
    points[size:,2] = np.bincount(extra,weights=values[row])/count


def _cover(region,terrain,axis,h,depth,centres,water):
    """Classify native slopes, coastal shallows and the town terraces."""
    u,v = np.interp(centres[:,:2],axis,np.arange(len(axis))).T
    i,j = u.astype(int),v.astype(int)
    u,v = u-i,v-j

    def at(a):
        return ((1.-v)*((1.-u)*a[j,i]+u*a[j,i+1])
                +v*((1.-u)*a[j+1,i]+u*a[j+1,i+1]))

    pitch = axis/terrain.scale
    slope = at(ground._blur(np.hypot(*np.gradient(h,pitch,pitch)),1))
    elevation,bank = at(h)-terrain.default_water,at(depth)
    x,y = (centres[:,:2]/terrain.scale+terrain.center).T
    grain = (.49*np.sin(x/2480.+np.cos(y/1400.))+.29*np.cos((x-y)/1630.)
             +.22*np.sin((.46*x+y)/640.))
    town = np.zeros(len(x),bool)
    for a,b,w,d in _PADS[region]:
        town |= ((x-a)/w)**2+((y-b)/d)**2 < .88+.22*grain
    cover = np.full(len(x),4,dtype=np.int8)
    if region=="Harbor":
        cover[(elevation>125.+120.*grain)|(grain>.37)] = 2
        cover[(slope>.285+.076*grain)|(elevation>3900.+600.*grain)] = 3
    else:
        cover[(grain>.09)&(elevation<4800.)] = 2
        cover[(slope>.34+.08*grain)|(elevation>5750.+720.*grain)] = 3
    cover[(bank<135.+42.*grain)&(slope<.24)] = 1
    cover[town&(slope<.295)&(bank>37.)] = 5
    cover[water] = 0
    cover[water&(bank> -192.+45.*grain)] = 6
    return cover


class _Surface(ground._Surface):
    """Reuse the existing indexed shoreline stitcher and exact point locator."""

    def __init__(self, region, terrain):
        if region not in _TILES or terrain.region != region:
            raise ValueError("The requested region and terrain survey must match")
        self.stage = region
        axis = ground._axis("Relief")
        self.axis = axis[::2].tolist()
        h,water,depth = _sample(terrain,axis)
        datum,k = terrain.default_water,terrain.scale
        rise = _elevation(h,datum,k)
        radius = np.maximum(abs(axis[:,None]),abs(axis))
        outer = ground._smooth(PLAY,EDGE,radius)
        dry = (8.+rise)*(1.+1.65*outer)
        wet = SEA+_elevation(water,datum,k)+np.clip((water-datum)*.01,-.65,0.)
        z = np.where(depth<0.,SEA,dry)
        self.points,self.faces,self.ranges = ground._triangulate(axis,z,depth,h-datum)
        self.water = (self.points[self.faces,2]==SEA).all(1)
        _water_heights(self.points,self.faces,self.water,wet)
        self.material = _cover(region,terrain,axis,h,depth,
                               self.points[self.faces].mean(1),self.water)
        ground._settle_boundaries(self)


@lru_cache(maxsize=2)
def _surface(region,terrain):
    return _Surface(region,terrain)


def height(region,terrain,x,y):
    """Drawn board Z at a native XY location on either stage."""
    cx,cy = terrain.center
    return _surface(region,terrain).at((x-cx)*terrain.scale,(y-cy)*terrain.scale)


def palette(region,terrain):
    """Return the six shared harbor_city.cut_ground inputs in Model.face space."""
    surface = _surface(region,terrain)
    points,faces,water = surface.points,surface.faces,surface.water
    labels = np.asarray(_TILES[region])[surface.material]
    uv = np.empty((len(faces),3,2))
    for label in np.unique(labels):
        selected = labels==label
        xy = points[faces[selected],:2]/terrain.scale+terrain.center
        pitch,angle = _GRAIN[str(label)]
        c,s = math.cos(angle),math.sin(angle)
        uv[selected] = xy@np.array(((c,-s),(s,c)))*(kit.SIZE[label]/pitch)
    normals = ground._normals(surface,points[faces],water)
    return points,faces,labels,uv,normals,water


def _shore_skirts(region,terrain,prepared):
    """Close the underwater edge revealed by a collected bank.

    Only shared water/removable-land edges get a wall. Their feet lean a short
    distance into the lake, away from the matching straight wall of each lot.
    Adjacent edges use the same submerged vertex, including at a sharp bend.
    """
    from harbor_city import BED

    points,faces,_,_,_,water = prepared
    active = ~water & (np.max(abs(points[faces,:2].mean(1)),axis=1)<=PLAY)
    a,b = faces.ravel().astype(np.int64),np.roll(faces,-1,axis=1).ravel()
    key = np.minimum(a,b)*len(points)+np.maximum(a,b)
    order = np.argsort(key)
    match = np.flatnonzero(key[order[:-1]]==key[order[1:]])
    i,j = order[match],order[match+1]
    shore = np.r_[i[water[i//3]&active[j//3]], j[water[j//3]&active[i//3]]]
    if not len(shore):
        return
    left,right = a[shore],b[shore]
    sides = points[right,:2]-points[left,:2]
    lengths = np.linalg.norm(sides,axis=1)
    inward = sides[:,::-1]*(-1.,1.)/lengths[:,None]
    delta = np.zeros_like(points[:,:2])
    margin = np.full(len(points),1.25)
    for ids in (left,right):
        np.add.at(delta,ids,inward)
        np.minimum.at(margin,ids,.085*lengths)
    foot = points.copy()
    foot[:,2] = BED
    foot[:,:2] += ground._unit(delta)*margin[:,None]
    period = _GRAIN["HarborShoal"][0]*terrain.scale
    for part,offset in enumerate(range(0,len(shore),8500),1):
        side = kit.Model(f"Map{region}ReliefBanks{part}")
        side.begin()
        side.phase[:] = 0.
        for j in range(offset,min(offset+8500,len(shore))):
            p,q = left[j],right[j]
            start,end = points[p],points[q]
            u = lengths[j]/period
            side.face("HarborShoal",(start,foot[p],foot[q],end),
                      ((0.,(start[2]-BED)/period),(0.,0.),(u,0.),(u,(end[2]-BED)/period)))
        yield side


def make(region,stage,terrain,*,prepared=None):
    """Return all stationary surfaces, leaving Relief land to the lot cutter."""
    if region not in _TILES or terrain.region != region:
        raise ValueError("The requested region and terrain survey must match")
    stage = ground._stage(stage)
    if prepared is None:
        prepared = palette(region,terrain)
    models = skin.make(stage,terrain,None,prepared=prepared)
    for i,model in enumerate(models,1):
        model.name = f"Map{region}{stage}Coast{i}"
    if stage=="Relief":
        models.extend(_shore_skirts(region,terrain,prepared))
    return models
