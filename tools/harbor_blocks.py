"""Architectural footprints for the original Scrap Roll Commonwealth models.

Input is the local, numerical exterior survey and native terrain sampler.
There is no mesh, archive or texture dependency. The returned rectangles
describe individual buildings or wings, never a polygon around a whole
neighborhood. The caller owns landmark placement and high-rise geometry.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace
from math import cos, sin, radians, degrees, atan2, floor, hypot, isfinite
import re


@dataclass(frozen=True, slots=True)
class Block:
    """East/north center, local dimensions and CCW degrees in native units.

    top is the height *above* the sampled ground, not the absolute roof Z.
    seed is an integer reference ID from one of the contributing placements.
    """
    x: float
    y: float
    w: float
    d: float
    yaw: float
    top: float
    kit: str
    kind: str
    seed: int
    ground: float
    source: str
    parts: int

    @property
    def roof(self):
        return self.ground+self.top


@dataclass(slots=True, eq=False)
class _Rect:
    x: float
    y: float
    w: float
    d: float
    yaw: float
    roof: float
    seed: int
    kit: str = ""
    kind: str = ""
    source: str = ""
    parts: int = 1
    c: float = field(init=False)
    s: float = field(init=False)
    hx: float = field(init=False)
    hy: float = field(init=False)

    def __post_init__(self):
        self.c,self.s = cos(radians(self.yaw)),sin(radians(self.yaw))
        self.hx = .5*(abs(self.c)*self.w+abs(self.s)*self.d)
        self.hy = .5*(abs(self.s)*self.w+abs(self.c)*self.d)

    def local(self,x,y):
        dx,dy = x-self.x,y-self.y
        return self.c*dx+self.s*dy,self.c*dy-self.s*dx

    def world(self,x,y):
        return self.x+self.c*x-self.s*y, self.y+self.s*x+self.c*y

    def corners(self):
        a,b = self.w*.5,self.d*.5
        return [self.world(-a,-b),self.world(a,-b),self.world(a,b),self.world(-a,b)]

    def fit(self, x0,y0,x1,y1, **kw):
        x,y = self.world((x0+x1)*.5,(y0+y1)*.5)
        return replace(self,x=x,y=y,w=x1-x0,d=y1-y0,**kw)


class _Grid:
    """Small native XY hash for wall fragments, pavement and accepted roofs."""
    def __init__(self, items=(), pitch=1024.):
        self.grid = defaultdict(list)
        self.pitch = pitch
        for p in items:
            self.add(p)

    def cells(self,p,pad=0.):
        r = self.pitch
        x0,x1 = floor((p.x-p.hx-pad)/r),floor((p.x+p.hx+pad)/r)
        y0,y1 = floor((p.y-p.hy-pad)/r),floor((p.y+p.hy+pad)/r)
        for x in range(x0,x1+1):
            for y in range(y0,y1+1):
                yield x,y

    def add(self,p):
        for key in self.cells(p):
            self.grid[key].append(p)

    def near(self,p,pad=0.):
        seen = set()
        for key in self.cells(p,pad):
            for q in self.grid.get(key,()):
                if q is p or q in seen:
                    continue
                seen.add(q)
                if abs(q.x-p.x)>q.hx+p.hx+pad or abs(q.y-p.y)>q.hy+p.hy+pad:
                    continue
                yield q


def _intersection(p,q):
    """Exact convex intersection in p's frame, for angled streets and wings."""
    ring = [p.local(*xy) for xy in q.corners()]
    for axis,sign,limit in ((0,1,p.w*.5),(0,-1,p.w*.5),(1,1,p.d*.5),(1,-1,p.d*.5)):
        if not ring:
            return None
        out = []
        for a,b in zip(ring,ring[1:]+ring[:1]):
            u,v = sign*a[axis]-limit,sign*b[axis]-limit
            if u<=0:
                out.append(a)
            if u*v<0:
                f = u/(u-v)
                out.append((a[0]+f*(b[0]-a[0]),a[1]+f*(b[1]-a[1])))
        ring = out
    if len(ring)<3:
        return None
    area = .5*abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(ring,ring[1:]+ring[:1])))
    if area<1.:
        return None
    x,y = zip(*ring)
    return area,min(x),min(y),max(x),max(y)


def _trim(p, blockers, road=False):
    """Keep the largest uninterrupted rectangle clear of stronger evidence."""
    whole = p.w*p.d
    for q in blockers.near(p):
        clip = _intersection(p,q)
        if not clip:
            continue
        _,u,v,r,s = clip
        w,d = p.w*.5,p.d*.5
        choices = ((-w,-d,u-5.,d),(r+5.,-d,w,d),(-w,-d,w,v-5.),(-w,s+5.,w,d))
        a,b,c,e = max(choices,key=lambda t:(t[2]-t[0])*(t[3]-t[1]))
        if min(c-a,e-b)<145. or (c-a)*(e-b)<whole*(.56 if road else .42):
            return None
        p = p.fit(a,b,c,e)
    return p


SPECIAL = re.compile(r"^airport|^diamond|^cit|^dext|^castle|^swan|^capitol|^trinity|^vault|"
                     r"custome?house|bunkerhill|^uss|^constitution|^massfusion|"
                     r"^faneuil|^concordmuseum|^oldnorth|^redrocket|skyscraper")
DECOR = re.compile(r"gutter|parapet|trim|coping|skylight|vent|railing|lip|awning|addawn|"
                   r"edgecap|edging|pipes?|balcony|capwall|rooftop|dormer|chim|"
                   r"scaff|signage|porch|stairs|fireescape|firescape|column|"
                   r"vine|boiler|shutter|grate|lattice|duct|halfwall")
KIND = {
    "buildings": "brick", "shell": "brick", "decokit": "tan",
    "shacks": "shed", "housekit": "suburban", "smalltown": "suburban",
    "church": "stone", "neoclassical": "stone", "hightech": "stone",
    "parkinggarage": "stone", "commercial": "stone", "metal": "factory",
    "warehouse": "factory", "residential": "suburban",
}
MAX_HEIGHT = 2150.


def _type(p):
    e,k = p.edid.lower(),p.kit
    if SPECIAL.search(e) or k in ("scaffold","airport","diamondcity"):
        return
    if p.category=="proxy":
        if p.dimensions[2]<=MAX_HEIGHT and max(p.dimensions[:2])<=2700.:
            return "proxy",k,"brick" if "cambridge" in e or "waterfront" in e else "tan"
        return
    if DECOR.search(e):
        return
    if k=="smalltown" or k=="collection" and re.match(r"bld0[1-9]",e):
        if re.match(r"bld0[1-9](?:free|front|angle|corner|back|mid|rear|flat)",e):
            return "house",k,"brick" if "brick" in e else "suburban"
        return
    if k=="collection":
        if e.startswith(("housekprefab","concordhouse","decohouse","concordblock")):
            return "house",k,"ruin" if "remnant" in e else "suburban"
        if e.startswith(("bldgshell","concordbldgbrick")):
            return "house",k,"brick"
        return
    if k=="unique":
        if e.startswith(("cabin","rrbldswitching")):
            return "house",k,"shed"
        return
    if k=="commercial":
        if e.startswith(("transitstation0",)):
            return "house",k,"stone"
        return
    if k=="other":
        if e.startswith(("covenanthouse","mausoleum")):
            return "house",k,"stone" if "mausoleum" in e else "suburban"
        if e.startswith("roofmid"):
            return "roof",k,"tan"
        return
    if k=="residential" and "res01" in e:
        if "roof" in e or "construction" in e:
            return "house",k,"suburban"
        if "rubble" in e and "sm" not in e:
            return "wreck",k,"ruin"
        if "carport" in e:
            return "annex",k,"shed"
        return
    if k=="housekit":
        if e.startswith(("housekgrndframe","housekupprframe")):
            return "frame",k,"suburban"
        if e.startswith(("housekgrndaddongarage","housekgrndaddonroom")):
            return "annex",k,"shed"
        if not e.startswith(("housekroof","housekitintfloor")):
            return
    if k=="buildings":
        if e.startswith("bldgbrick") and "story" in e:
            return "brick",k,"brick"
        return
    if k not in KIND:
        return
    kind = KIND[k]
    if p.subtype=="roof":
        if "cap" not in e and "wall" not in e and "peak" not in e:
            return "roof",k,kind
    if p.subtype=="floor" and "deck" not in e and "chunk" not in e:
        return "floor",k,kind
    if p.subtype=="wall" and not re.search(r"corner|cor0|corin|intwall|wallint|door|pilot|post",e):
        return "wall",k,kind


def _rect(p,source,kit,kind):
    w,d,h = p.dimensions
    x,y,_ = p.center
    # Project the rotated local box on its own yaw axes. An angled roof
    # must not gain the diagonal of its world-aligned bounding rectangle.
    sx,sy = abs(sin(p.rx)),abs(sin(p.ry))
    cx,cy = abs(cos(p.rx)),abs(cos(p.ry))
    w,d = w*cy+d*sy*sx+h*sy*cx,d*cx+h*sx
    yaw = (p.yaw+180.)%360.-180.
    if source=="wall":
        if w<175 or h<165 or d>155 or sx+sy>.23:
            return
        # The majority of facade modules face out along local -Y.
        if kit=="warehouse":
            yaw = (yaw%360.)-180.
        d = 24.
    elif source=="brick":
        if min(w,d)<118 or h<190:
            return
    elif min(w,d)<164. or max(w,d)>3620.:
        return
    elif source in ("house","annex","wreck","frame"):
        if h<135 or w*d<62000:
            return
    elif source=="proxy" and w*d>4000000.:
        return
    return _Rect(x,y,w,d,yaw,p.world_bounds[5],p.ref,kit,kind,source)


def _merge(a,b,wall=False):
    """One union only if the input panels almost cover their bounding box."""
    if a.kit!=b.kit or a.source!=b.source:
        return
    if abs(a.roof-b.roof)>(110 if a.source=="brick" else 92 if wall else 70):
        return
    angle = abs((b.yaw-a.yaw+180.)%360.-180.)
    if (wall and angle>2.0) or abs((angle+45.)%90.-45.)>2.0:
        return
    x,y = a.local(b.x,b.y)
    w,d = (b.d,b.w) if 45.<angle<135. else (b.w,b.d)
    x0 = min(-a.w*.5,x-w*.5)
    y0 = min(-a.d*.5,y-d*.5)
    x1 = max(a.w*.5,x+w*.5)
    y1 = max(a.d*.5,y+d*.5)
    # A strong shared edge rejects diagonal contact and keeps courtyards open.
    dx,dy = (a.w+w)*.5-abs(x),(a.d+d)*.5-abs(y)
    gap = 18. if a.kit in ("residential","housekit","shacks") else 35.
    if min(dx,dy)<-gap:
        return
    if wall:
        if abs(y)>16.:
            return
        y0,y1 = -12.,12.
    else:
        if max(min(dx/min(a.w,w),1.),min(dy/min(a.d,d),1.))<.76:
            return
        intersection = max(0.,min(a.w,w,dx))*max(0.,min(a.d,d,dy))
        coverage = (a.w*a.d+w*d-intersection)/((x1-x0)*(y1-y0))
        if coverage<.89:
            return
    limit = (2450 if wall else 1320 if a.source=="brick" else
             1290 if a.kit in ("shacks","housekit","residential") else 2350)
    if max(x1-x0,y1-y0)>limit:
        return
    r = a.fit(x0,y0,x1,y1,roof=max(a.roof,b.roof),seed=min(a.seed,b.seed),parts=a.parts+b.parts)
    return r


def _coalesce(patches,wall=False):
    """Merge aligned neighbors in deterministic order, without a convex hull."""
    for _ in range(4):
        bins = _Grid(patches,512.)
        used = set()
        result = []
        for p in sorted(patches,key=lambda r:(-r.w*r.d,r.seed)):
            if p in used:
                continue
            used.add(p)
            a = p
            for _ in range(16):
                best = None
                for b in bins.near(a,36.):
                    if b in used:
                        continue
                    r = _merge(a,b,wall)
                    if r is None:
                        continue
                    rank = (r.w*r.d-a.w*a.d-b.w*b.d, -max(r.w,r.d), b.seed)
                    if best is None or rank<best[0]:
                        best = rank,r,b
                if best is None:
                    break
                _,a,b = best
                used.add(b)
            result.append(a)
        if len(result)==len(patches):
            break
        patches = result
    return patches


def _pavement(survey,bounds):
    # Use the same parametric guide lines as the visible transport layer.
    # Reserve the travelled way, including raised lanes. Compressing native
    # Z for the board removes the original underpass clearance.
    from harbor_roads import _street_path, _freeway_path
    roads = _Grid()
    for p in survey.placements(bounds,("road","highway","rail","bridge")):
        if p.subtype in ("fragment","support","skybridge","car"):
            continue
        x0,y0,_,x1,y1,_ = p.bounds
        e = p.edid.lower()
        if min(x1-x0,y1-y0)<105.:
            continue
        x,y = (x0+x1)*.5,(y0+y1)*.5
        if p.category=="highway":
            if re.search(r"rw|vine|chunk|column|partition|rampcol",e):
                continue
            half = 290 if "onramp" in e else 765 if "double" in e else 572
            path = _freeway_path(e,p.bounds)
        elif p.category=="bridge":
            if "stairs" in e or "rubble" in e:
                continue
            half = min((y1-y0)*.5,705)
            path = ((x0,y),(x1,y))
            if e=="northbridge":
                path = ((x,y0),(x,y1))
                half = 570
        elif p.category=="rail":
            path,half = ((x,y0),(x,y1)),180
        elif p.subtype=="junction" or "round" in e or "yfree" in e:
            path,half = ((x0,y),(x1,y)),(y1-y0)*.45
        elif "rubble" in e or "stairs" in e or e.startswith(("roadsc","sancroadblock")):
            continue
        else:
            path,half = _street_path(e,p.bounds)
        points = [p.transform(t[0],t[1],0.) for t in path]
        for a,b in zip(points,points[1:]):
            dx,dy = b[0]-a[0],b[1]-a[1]
            length = hypot(dx,dy)
            if length>45:
                roads.add(_Rect((a[0]+b[0])*.5,(a[1]+b[1])*.5,length,
                                half*p.scale*1.73,degrees(atan2(dy,dx)),min(a[2],b[2]),p.ref))
    # Include the short lanes restored between corresponding measured curbs.
    bins = defaultdict(list)
    for p in survey.placements(bounds,"foundation",subtypes="sidewalk"):
        if not p.edid.startswith("SWCurb") or "Str" not in p.edid or p.dimensions[0]<170.:
            continue
        i,j = floor(p.x/1024.),floor(p.y/1024.)
        c,s = cos(p.rz)/p.scale,sin(p.rz)/p.scale
        for u in range(i-1,i+2):
            for v in range(j-1,j+2):
                for q in bins.get((u,v),()):
                    if abs((p.yaw-q.yaw)%360-180)>10. or abs(q.z-p.z)>83:
                        continue
                    dx,dy = q.x-p.x,q.y-p.y
                    across = s*dx+c*dy
                    if not -857.<across<-420.:
                        continue
                    along = c*dx-s*dy
                    lo = max(p.bounds[0],along-q.bounds[3]*q.scale/p.scale)
                    hi = min(p.bounds[3],along-q.bounds[0]*q.scale/p.scale)
                    if hi-lo>=104.:
                        x,y,z = p.transform((lo+hi)*.5,across*.5,0.)
                        roads.add(_Rect(x,y,(hi-lo)*p.scale,(-across-126.)*p.scale,p.yaw,z,p.ref))
        bins[i,j].append(p)
    return roads


def _walls(panels):
    # Collapse vertical repeats, retaining the highest surviving wall at each
    # projected edge. Storey modules usually share exactly the same XY.
    caps = {}
    for p in panels:
        key = p.kit,round(p.x/32.),round(p.y/32.),round(p.yaw/4.),round(p.w/32.)
        q = caps.get(key)
        if q is None or p.roof>q.roof:
            caps[key] = p
    return _coalesce(list(caps.values()),True)


def _wings(walls,index):
    """A missing roof may be inferred between two matching opposite facades."""
    for p in walls:
        if p.w<285.:
            continue
        candidates = []
        across = 1200. if p.kit in ("housekit","shacks","residential") else 1840.
        for q in index.near(p,across):
            if p.kit!=q.kit or abs(p.roof-q.roof)>138.:
                continue
            if abs((p.yaw-q.yaw)%360.-180.)>3.:
                continue
            x,y = p.local(q.x,q.y)
            if y<210. or y>across:
                continue
            u,v = max(-p.w*.5,x-q.w*.5),min(p.w*.5,x+q.w*.5)
            if v-u<max(226.,.56*min(p.w,q.w)) or v-u<y*.24:
                continue
            candidates.append((y,q.seed,u,v,q))
        if candidates:
            # A nearer return wall closes the wing before the next building.
            # Only one direction emits a footprint for a pair.
            y,_,u,v,q = min(candidates)
            if q.seed>p.seed:
                yield p.fit(u,0.,v,y,roof=max(p.roof,q.roof),
                            source="facade",parts=p.parts+q.parts)


def _evidence(p,walls):
    """Count matching wall edges and estimate the roof over a surveyed floor."""
    levels = []
    for q in walls.near(p,106.):
        if q.kit!=p.kit or abs((q.yaw-p.yaw+45.)%90.-45.)>5.:
            continue
        x,y = q.local(p.x,p.y)
        if y< -36. or abs(x)>q.w*.5+max(p.w,p.d)*.5:
            continue
        if p.source=="floor":
            if not p.roof-88. < q.roof < p.roof+1140.:
                continue
        elif abs(p.roof-q.roof)>460.:
            continue
        levels.append(q.roof)
    return levels


def _collect(survey,terrain,bounds):
    complete,panels,facades = [],[],[]
    types = {}
    for p in survey.placements(bounds,("architecture","proxy"),
                               subtypes=("building","roof","wall","floor","module","district_shell")):
        if p.category=="proxy":
            tag = _type(p)
        else:
            if p.base not in types:
                types[p.base] = _type(p)
            tag = types[p.base]
        if tag is None:
            continue
        a = _rect(p,*tag)
        if a is None:
            continue
        g = terrain.height(a.x,a.y)
        if g is None:
            continue
        delta = a.roof-g
        if delta>MAX_HEIGHT+128. or delta<(-190. if a.source=="floor" else 105.):
            continue
        if a.source=="wall":
            facades.append(a)
        elif a.source in ("house","annex","wreck","proxy"):
            complete.append(a)
        else:
            panels.append(a)
    walls = _walls(facades)
    del facades
    index = _Grid(walls)
    for p in _coalesce(panels):
        if p.source=="floor":
            levels = _evidence(p,index)
            if not levels or len(levels)==1 and p.parts<3:
                continue
            p.roof = max(p.roof,sorted(levels)[len(levels)//2])
            p.parts += len(levels)
        elif p.source=="roof" and p.parts==1 and p.w*p.d<96000:
            if not _evidence(p,index):
                continue
        complete.append(p)
    complete.extend(_wings(walls,index))
    return complete


ORDER = {k:i for i,k in enumerate(("house","roof","brick","frame","facade",
                                    "floor","annex","wreck","proxy"))}


def blocks(survey, terrain, bounds):
    """Return sorted Block records centered in native (west,south,east,north).

    Work in a small halo to keep alignment of wings along the crop boundary.
    Callers can additionally remove overlaps with their own landmark models.
    """
    west,south,east,north = bounds
    if west>=east or south>=north:
        raise ValueError("Expected (west, south, east, north) in Commonwealth units")
    a,b,c,d = terrain.bounds
    window = (max(a,west-2500.),max(b,south-2500.),min(c,east+2500.),min(d,north+2500.))
    if window[0]>=window[2] or window[1]>=window[3]:
        return []
    shells = _collect(survey,terrain,window)
    roads = _pavement(survey,window)
    occupied = _Grid()
    result = []
    for p in sorted(shells,key=lambda r:(ORDER[r.source],-r.roof,-r.w*r.d,r.seed)):
        if min(p.w,p.d)<150. or p.w*p.d<48200.:
            continue
        if p.source=="proxy" and any(_intersection(p,q) for q in occupied.near(p)):
            continue
        p = _trim(p,roads,True)
        if p is None:
            continue
        p = _trim(p,occupied)
        if p is None or p.w*p.d<42500. or max(p.w,p.d)>min(p.w,p.d)*6.4:
            continue
        if not (west<=p.x<east and south<=p.y<north):
            continue
        sample = terrain.sample(p.x,p.y)
        if sample is None or not isfinite(sample.height):
            continue
        if sample.water is not None and sample.water-sample.height>92.:
            continue
        top = p.roof-sample.height
        if not 128.<=top<=MAX_HEIGHT:
            continue
        occupied.add(p)
        result.append(Block(p.x,p.y,p.w,p.d,p.yaw,top,p.kit,p.kind,p.seed,
                            sample.height,p.source,p.parts))
    return sorted(result,key=lambda p:p.seed)
