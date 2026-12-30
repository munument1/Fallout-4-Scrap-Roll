"""Undercuts and small silhouettes for the carried copy of a Greater Boston lot.

All coordinates are absolute board units. The caller owns the pivot and lift.
The world model and its surveyed road, shore and building arrays stay intact.
"""
from collections import Counter
from math import cos, sin, tau
from random import Random

import numpy as np

from harbor_materials import TILES


_SOIL = {"HarborDirt", "HarborRock", "HarborSand", "HarborScrub", "HarborPines",
         "HarborRidge", "HarborCinder", "HarborSalt", "HarborBasin", "HarborWeeds",
         "HarborWaste", "HarborFlood", "HarborOutcrop"}
_WOODS = {"HarborPines", "GameLandForest", "HarborScrub", "GameLandScrub",
          "GameLandGrass", "HarborWeeds"}
_BEACH = {"HarborSalt", "HarborSand", "GameLandSand", "GameLandShore"}
_ROAD = {"HarborAsphalt", "HarborTarSeal"}
_LIMIT = 360


def _soil(key):
    return key in _SOIL or key.startswith("GameLand")


def _footprint(plan, lot):
    """Read the bottom half of each vertical rock face emitted by cut_ground."""
    if plan.stage != "Relief":
        return None
    strips = []
    for p, uv, normal in lot.chunks.get("HarborTown", ()):
        tile = np.floor(uv.mean(1)*(8,4))
        mask = np.all(tile == TILES["Rock"], axis=1) & (abs(normal[:,0,2]) < .01)
        # A wall quad has two bottom vertices in just one of its triangles.
        # Their order leaves the land on the left, including around ponds.
        low = abs(p[:,:,2]-1.24) < .001
        rows = np.flatnonzero(mask & (low.sum(1)==2))
        if len(rows):
            high = np.argmin(low[rows], axis=1)
            strips.append(p[rows[:,None],(high[:,None]+(1,2))%3])
    if not strips:
        # An isolated patch can also be supplied without a pre-existing rim.
        outside = {}
        for key, parts in lot.chunks.items():
            if not _soil(key):
                continue
            for p, _, _ in parts:
                for a,b,c in p.tolist():
                    for u,v in ((a,b),(b,c),(c,a)):
                        i,j = tuple(u),tuple(v)
                        if outside.pop((j,i),None) is None:
                            outside[i,j] = (i,j)
        if not outside:
            return None
        strips.append(np.asarray(list(outside.values()), float))
    ends = np.concatenate(strips).reshape(-1,3)
    _, ids, inverse = np.unique(ends[:,:2],axis=0,return_index=True,return_inverse=True)
    edges = [tuple(row) for row in inverse.reshape(-1,2).tolist()]
    if not 3 <= len(edges) <= 112 or len(set(edges)) != len(edges):
        return None
    if any(i==j for i,j in edges) or Counter(i for i,j in edges) != Counter(j for i,j in edges):
        return None
    return ends[ids].astype(float), edges


def has_footing(plan, lot):
    """True when the lot has a land perimeter that can support a raised top."""
    return _footprint(plan,lot) is not None


def _cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def _bottom(points, edges):
    """Advance a planar front around disconnected islands and interior holes.

    Every accepted triangle consumes at least one directed edge. Favor a wide
    opposite angle and forbid chords through shoreline corners or across water.
    Returned triangles face down, opposite the land's upward winding.
    """
    xy = points[:,:2].tolist()
    front = dict.fromkeys(edges)
    result = []
    while front:
        i,j = next(iter(front))
        a,b = xy[i],xy[j]
        candidates = []
        for k,c in enumerate(xy):
            area = _cross(a,b,c)
            if area > .0011:
                dot = (a[0]-c[0])*(b[0]-c[0]) + (a[1]-c[1])*(b[1]-c[1])
                candidates.append((dot/area,k))
        for _,k in sorted(candidates):
            c = xy[k]
            if (k,j) in front or (i,k) in front:
                continue
            if any(t not in (i,j,k) and _cross(a,b,p)>=-1.e-8 and
                   _cross(b,c,p)>=-1.e-8 and _cross(c,a,p)>=-1.e-8
                   for t,p in enumerate(xy)):
                continue
            if any(_cross(x,c,xy[u])*_cross(x,c,xy[v]) < 0 and
                   _cross(xy[u],xy[v],x)*_cross(xy[u],xy[v],c) < 0
                   for x in (a,b) for u,v in front):
                continue
            result.append((i,k,j))
            del front[i,j]
            for u,v in ((j,k),(k,i)):
                if (u,v) in front:
                    del front[u,v]
                else:
                    front[v,u] = None
            break
        else:
            raise ValueError("Open or intersecting terrain perimeter")
    return result


class _Detail:
    """One appended atlas batch with flat normals and an inset at every tile."""
    def __init__(self, origin):
        self.origin = np.asarray(origin,float)
        self.rng = Random(round(origin[0]*16)*73856093 ^ round(origin[1]*16)*19349663)
        self.points = []
        self.tex = []

    def face(self, tile, points):
        x,y = TILES[tile]
        if len(points)==3:
            local = ((.04,.95),(.96,.95),(.51,.05))
        else:
            local = ((.04,.95),(.96,.95),(.96,.05),(.04,.05))
        uv = [((x+u)/8,(y+v)/4) for u,v in local]
        for i in range(2,len(points)):
            self.points.append((points[0],points[i-1],points[i]))
            self.tex.append((uv[0],uv[i-1],uv[i]))

    def append(self, data):
        out = dict(data)
        if not self.points:
            return out
        p = np.asarray(self.points,float)
        q = (p-self.origin).astype("f4").astype(float)
        n = np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
        length = np.linalg.norm(n,axis=1)
        assert len(p)<=_LIMIT and length.min()>.001
        normals = np.repeat((n/length[:,None])[:,None,:],3,axis=1)
        old = data.get("HarborTown")
        if old is not None and old[2].shape[-1]==6:
            normals = np.concatenate((normals,np.ones_like(normals)),axis=2)
        tail = p,np.asarray(self.tex),normals
        if old is not None:
            tail = tuple(np.concatenate((a,b.astype(a.dtype))) for a,b in zip(old,tail))
        out["HarborTown"] = tail
        return out


def _strata(draft, rim, base, simple):
    top, edges = rim
    bottom = top.copy()
    bottom[:,2] = base
    # Work at the actual precision of the serialized lot. Adjacent sides
    # share the same indexed corners even where two islands touch at a point.
    local = (bottom-draft.origin).astype("f4").astype(float)
    cap = _bottom(local,edges)
    for i,j,k in cap:
        draft.face("Slate",(bottom[i],bottom[j],bottom[k]))
    shelves = len(edges)<=33 and not simple
    if shelves:
        i,j = np.asarray(edges).T
        a = top[i,:2]
        vec = top[j,:2]-a
        lengths = np.linalg.norm(vec,axis=1)
        direction = np.zeros_like(top[:,:2])
        inward = np.column_stack((-vec[:,1],vec[:,0]))/lengths[:,None]
        np.add.at(direction,i,inward*.5)
        np.add.at(direction,j,inward*.5)
        # Narrow necks and small inlets need a shallower fracture than
        # exposed headlands. Never pull a seam across the opposite bank.
        delta = top[:,None,:2]-a
        t = np.clip((delta*vec).sum(2)/lengths**2,0.,1.)
        gap = np.linalg.norm(delta-t[:,:,None]*vec,axis=2)
        index = np.arange(len(top))[:,None]
        gap[(index==i)|(index==j)] = np.inf
        depth = top[:,2]-base
        clearance = np.minimum(gap.min(1),depth)
        np.minimum.at(clearance,i,lengths)
        np.minimum.at(clearance,j,lengths)
        u = np.sin(.012*top[:,0]-.009*top[:,1])
        mid = top.copy()
        mid[:,:2] += direction*(clearance*(.15+.06*u))[:,None]
        mid[:,2] -= depth*(.32+.095*u)
    upper = draft.rng.choice(("Dirt","Rock","Scrub"))
    lower = "Slate" if upper=="Rock" else "Rock"
    for i,j in edges:
        shoulder = mid if shelves else top
        if shelves:
            draft.face(upper,(top[i],mid[i],mid[j],top[j]))
        draft.face(lower,(shoulder[i],bottom[i],bottom[j],shoulder[j]))


def _ring(draft, low, high, material):
    for i in range(len(low)):
        draft.face(material,(low[i-1],low[i],high[i],high[i-1]))


def _deck(draft, data, free, floating):
    """Use a real panel of the road ribbon, including its grade and crossfall."""
    candidates = []
    for key in sorted(_ROAD.intersection(data)):
        p,_,n = data[key]
        # The writer splits one four-corner ribbon into ABC and ACD.
        quad = (np.all(p[:-1,0]==p[1:,0],1) & np.all(p[:-1,2]==p[1:,1],1)
                & (n[:-1,0,2]>.92) & (n[1:,0,2]>.92))
        for i in np.flatnonzero(quad):
            a,b,c = p[i]
            d = p[i+1,2]
            ab,ad = b-a,d-a
            length,width = np.linalg.norm([ab[:2],ad[:2]],axis=1)
            if width<10 or length<.67*width or abs(ab[:2]@ad[:2])>.26*length*width:
                continue
            if np.linalg.norm((a+c-b-d)[:2])>.31*width or abs(a[2]+c[2]-b[2]-d[2])>.46:
                continue
            if _cross(a,b,d)<=0 or _cross(b,c,d)<=0:
                continue
            candidates.append((length*width*(1.42 if key=="HarborAsphalt" else 1.),a,b,c,d,width))
    if not candidates:
        return
    # Skip the existing paint, barriers and traffic on busy viaducts.
    occupied = [a[0] for k,a in data.items() if k in ("HarborTown","HarborWhite","HarborConcrete")]
    markers = np.concatenate(occupied).mean(1) if occupied else np.empty((0,3))
    for _,a,b,c,d,width in sorted(candidates,key=lambda x:-x[0])[:10]:
        frame = np.array([(b-a)[:2],(d-a)[:2]])
        coords = (markers[:,:2]-a[:2])@np.linalg.inv(frame)
        level = a[2]+coords@(b[2]-a[2],d[2]-a[2])
        used = ((coords[:,0]>0.) & (coords[:,0]<1.) & (coords[:,1]>-.05)
                & (coords[:,1]<1.05) & (markers[:,2]>level+.05))
        sides = coords[used,1]
        margins = [v for v in (.11,.89) if np.all(abs(sides-v)>.18)]
        if not margins:
            continue

        def at(t,v,rise):
            corner = a+t*(b-a)+v*(c-b) if t>=v else a+v*(d-a)+t*(c-d)
            return corner+(0,0,rise)

        def strip(u,v,s,t,h):
            return [at(u,s,h),at(v,s,h),at(v,t,h),at(u,t,h)]

        if floating and free>=24:
            floor = np.asarray((a,b,c,d))-(0,0,width*.14)
            _ring(draft,floor,(a,b,c,d),"Rust")
            draft.face("Slate",floor[::-1])
            free -= 10
        if free>=14:
            # A weathered tapered parapet with a pale concrete coping.
            v = draft.rng.choice(margins)
            foot = strip(.04,.96,v-.072,v+.072,-.42)
            top = strip(.09,.91,v-.046,v+.046,width*draft.rng.uniform(.18,.27))
            _ring(draft,foot,top,draft.rng.choice(("Steel","Concrete","Rust")))
            draft.face("White",top)
            free -= 10
        if free>=4 and np.all(abs(sides-.5)>.15):
            paint = draft.rng.choice(("Amber","White"))
            for u in (.06,.56):
                draft.face(paint,strip(u,u+.33,.464,.536,.55))
        return


def _anchor(draft, data, rim, span):
    """Choose a point on an exposed soil triangle away from roads and buildings."""
    top, edges = rim
    i,j = np.asarray(edges).T
    a = top[i,:2]
    vec = top[j,:2]-a
    lengths = (vec*vec).sum(1)
    blockers = [arr[0] for k,arr in data.items() if not _soil(k)]
    boxes = np.concatenate(blockers) if blockers else np.empty((0,3,3))
    lo,hi = boxes.min(1),boxes.max(1)
    options = []
    for key in sorted(data):
        if not _soil(key):
            continue
        p = data[key][0]
        norm = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
        usable = norm[:,2]>np.maximum(1.,np.linalg.norm(norm[:,:2],axis=1)*2.)
        pos = p[usable].mean(1)
        offset = pos[:,None,:2]-a
        t = np.clip((offset*vec).sum(2)/lengths,0.,1.)
        safe = np.linalg.norm(offset-t[:,:,None]*vec,axis=2).min(1)
        for at,normal,gap in zip(pos,norm[usable],safe):
            space = min(gap*.84,span*.158)
            if space < span*.034:
                continue
            rank = space*draft.rng.uniform(.62,1.19)
            options.append((rank,at,space,key,-normal[:2]/normal[2]))
    for _,at,space,key,slope in sorted(options,key=lambda x:-x[0]):
        delta = np.maximum(lo[:,:2]-at[:2],at[:2]-hi[:,:2])
        obstacles = (hi[:,2]>at[2]-.4) & (delta.max(1)<space*.86)
        if not obstacles.any():
            yield at,space,key,slope


def _crag(draft, root, scale, slope, ash):
    """Chisel an inclined ledge with a broken crest and a darker foot."""
    rng = draft.rng
    phase = rng.random()*tau
    u = np.array((cos(phase),sin(phase)))
    v = np.array((-u[1],u[0]))
    height = scale*rng.uniform(.78,1.38)
    foot, shoulder = [],[]
    for i in range(5):
        t = i*tau/5+rng.uniform(-.16,.16)
        offset = scale*(u*cos(t)*.89+v*sin(t)*.58)
        foot.append(root+(*offset,max(-.12*scale,offset@slope-.078*scale)))
        xy = offset*rng.uniform(.50,.84)+u*(.12*scale)
        shoulder.append(root+(*xy,height*(.74+.12*cos(t)+rng.uniform(-.06,.06))))
    tip = root+(*(.31*scale*u),height)
    _ring(draft,foot,shoulder,"Slate" if ash else "Rock")
    for i in range(5):
        draft.face("Rock" if ash else "Concrete",(shoulder[i-1],shoulder[i],tip))
        if 1<i:
            draft.face("Dirt",(foot[0],foot[i],foot[i-1]))


def _spike(draft, p, q, radius, material):
    axis = q-p
    axis /= np.linalg.norm(axis)
    u = np.cross(axis,(1.,0.,0.))
    u /= np.linalg.norm(u)
    v = np.cross(axis,u)
    ring = [p+radius*(u*cos(i*tau/3)+v*sin(i*tau/3)) for i in range(3)]
    for i in range(3):
        draft.face(material,(ring[i-1],ring[i],q))
    draft.face(material,ring[::-1])


def _tree(draft, at, height, pine):
    """A bent fork or an uneven, wind-shaped evergreen at silhouette scale."""
    rng = draft.rng
    angle = rng.random()*tau

    def tip(azimuth,reach,z):
        return at+height*np.array((cos(azimuth)*reach,sin(azimuth)*reach,z))

    foot = tip(0.,0.,-.028)
    leader = tip(angle,.105,1.)
    bark = rng.choice(("Wood","Concrete","Slate"))
    _spike(draft,foot,leader,.072*height,bark)
    if pine:
        for j in range(3):
            t = .26+.215*j
            center = foot+t*(leader-foot)
            ring = [center+height*np.array((cos(phi)*r,sin(phi)*r,rng.uniform(-.08,.025)))
                    for phi,r in ((angle+i*tau/5+j,(.245-j*.048)*rng.uniform(.78,1.10))
                                  for i in range(5))]
            peak = foot+min(1.,t+.43)*(leader-foot)
            for i in range(5):
                draft.face("Patina" if j else "Scrub",(ring[i-1],ring[i],peak))
                if i>1:
                    draft.face("Slate",(ring[0],ring[i],ring[i-1]))
    else:
        for i in range(3):
            turn = angle+2.4*i
            joint = foot+(.31+.123*i)*(leader-foot)
            elbow = tip(turn,.16,.55+.11*i)
            end = tip(turn+.28,rng.uniform(.21,.31),.83+.045*i)
            _spike(draft,joint,elbow,.037*height,bark)
            _spike(draft,elbow,end,.026*height,bark)
            _spike(draft,elbow,tip(turn-.72,.247,.72+.10*i),.019*height,bark)


def add_relief(plan, lot, data, origin, *, base_z=None):
    """Return a new attachment dictionary before the caller centers and lifts it.

    Pass the unlifted socket Z as base_z. A lot without land gets no earth
    underneath it. The optional default is a shallow lip for a tangent seat.
    """
    if plan.stage!="Relief" or not lot.chunks:
        return dict(data)
    draft = _Detail(origin)
    rim = _footprint(plan,lot)
    built = any(f.unique or f.instances or f.cluster==0 for f in lot.features)
    if rim is not None:
        span = np.ptp(rim[0][:,:2],axis=0).max()
        if base_z is None:
            base_z = origin[2]-.047*span
        if not np.isfinite(base_z) or base_z>=rim[0][:,2].min():
            raise ValueError("The terrain base must lie below the cut wall")
        _strata(draft,rim,base_z,built)
    if not built:
        budget = min(_LIMIT,200)
        if len(draft.points)+4<=budget:
            _deck(draft,data,budget-len(draft.points),rim is None)
        if rim is not None and len(draft.points)+18<=budget:
            sites = _anchor(draft,data,rim,span)
            anchor = next(sites,None)
            if anchor is not None:
                point,space,key,slope = anchor
                wooded = key in _WOODS
                tree = wooded or (key in {"HarborFlood","GameLandMud","GameLandDirt"}
                                  and draft.rng.random()<.5)
                if tree and len(draft.points)+40<=budget:
                    pine = key in {"HarborPines","GameLandForest"} and draft.rng.random()<.62
                    height = min(space*2.45,span*draft.rng.uniform(.245,.35))
                    _tree(draft,point,height,pine)
                else:
                    scale = space*(.65 if key in _BEACH else 1.)
                    _crag(draft,point,scale,slope,key in {"GameLandAsh","HarborCinder"})
                # A smaller neighboring ledge breaks up empty plains. Keep
                # it on a second measured triangle with its own local slope.
                if not lot.features and len(draft.points)+18<=budget and draft.rng.random()<.74:
                    for other,gap,kind,grade in sites:
                        distance = np.linalg.norm(other[:2]-point[:2])
                        if space+.5*gap < distance < .40*span:
                            _crag(draft,other,gap*draft.rng.uniform(.42,.63),grade,
                                  kind in {"GameLandAsh","HarborCinder"})
                            break
    return draft.append(data)
