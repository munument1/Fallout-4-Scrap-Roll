"""Original miniature transport and wharf scenery driven by Commonwealth placements.

Only placement envelopes, type labels and the terrain sampler are used. Street
and viaduct sections are new parametric designs. Native units are used until
the last XY transform. Elevation is deliberately compressed for the rolling
game, and none of the geometry participates in collision.
"""
from __future__ import annotations

from collections import OrderedDict, defaultdict
from math import cos, hypot, sin

import kit
import harbor_ground as ground


ASPHALT, CONCRETE, RUST, WOOD, PAVING, STEEL, WHITE = (
    "HarborAsphalt", "HarborConcrete", "HarborRust", "HarborWood",
    "HarborPaving", "HarborSteel", "HarborWhite",
)
TAR,FLAGS,BOND,LOT = ("HarborTarSeal","HarborFlagstone","HarborHerringbone","HarborFooting")
TILE = {**ground.STREET_PITCH, ASPHALT: 935., CONCRETE: 490., RUST: 420., WOOD: 405.,
        PAVING: ground.PITCH[5], STEEL: 510., WHITE: 390.}
AMBER = "HarborTown"
kit.SIZE.setdefault(AMBER,1.)
for _key in TILE:
    kit.SIZE.setdefault(_key, 1.)

# XY intervals below use unscaled local OBND dimensions. A station contains
# the middle and the vector from middle to left edge, plus the deck height.
def _edge(section, side, rise=0.):
    x, y, dx, dy, z = section
    return x + dx * side, y + dy * side, z + rise


def _between(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def _raised(a, dz):
    return *a[:4], a[4]+dz


def _smooth(a, c, b, t):
    return _between(_between(a, c, t), _between(c, b, t), t)


def _path(a, b, steps=1, control=None):
    """Centerline and local unit tangent at each station."""
    for j in range(steps+1):
        t = j/steps
        if control:
            x, y = _smooth(a, control, b, t)
            q, r = _between(a, control, t), _between(control, b, t)
        else:
            x, y = _between(a, b, t)
            q, r = a, b
        dx, dy = r[0]-q[0], r[1]-q[1]
        length = hypot(dx, dy)
        if length > .001:
            yield x, y, dx/length, dy/length


class _Deck:
    def __init__(self, stage, terrain):
        self.stage = stage
        self.terrain = terrain
        self.cx, self.cy, self.scale = ground.TRANSFORM[stage]
        half = (ground.EDGE-.5)/self.scale
        self.bounds = self.cx-half, self.cy-half, self.cx+half, self.cy+half
        self.fine = stage == "City"
        self.models = OrderedDict()
        self.counts = {}
        self.stubs = []
        self.streets = defaultdict(list)
        self.bearings = set()

    def choose(self, name):
        self.name = name
        if name not in self.models:
            self._new(name)
        self.mesh = self.models[name]

    def _new(self, name):
        m = kit.Model("Map"+self.stage+name)
        m.phase = kit.V(0., 0.)
        self.models[name] = m
        self.counts[name] = {}
        return m

    def bind(self, p):
        self.p = p
        self.e = p.edid.lower()
        # Native XY basis for the placement. Retain pitch/roll in the
        # projected footprint, especially on ramps and fallen slabs.
        ax, ay, az = p.transform(1., 0., 0.)
        bx, by, bz = p.transform(0., 1., 0.)
        self.ox = (p.x-self.cx)*self.scale
        self.oy = (p.y-self.cy)*self.scale
        self.u = (ax-p.x)*self.scale, (ay-p.y)*self.scale, az-p.z
        self.v = (bx-p.x)*self.scale, (by-p.y)*self.scale, bz-p.z
        self.unit = p.scale*self.scale
        self.salt = ((p.ref * 2654435761) & 65535)/65536.
        return self.u[0]*self.v[1]-self.u[1]*self.v[0] > .55*self.unit**2

    def xy(self, x, y):
        return (self.ox+x*self.u[0]+y*self.v[0],
                self.oy+x*self.u[1]+y*self.v[1])

    def height(self, x, y):
        if max(abs(x), abs(y)) >= ground.EDGE:
            x = max(-ground.EDGE+.01, min(ground.EDGE-.01, x))
            y = max(-ground.EDGE+.01, min(ground.EDGE-.01, y))
        return ground.height(self.stage, self.terrain, self.cx+x/self.scale, self.cy+y/self.scale)

    def index(self, x, y):
        return int(x//(1024*self.scale)),int(y//(1024*self.scale))

    def record(self, a, b):
        x,y,dx,dy,_ = _between(a,b,.5)
        length = hypot(b[0]-a[0],b[1]-a[1])
        if length < .5:
            return
        ax,ay = (b[0]-a[0])/length,(b[1]-a[1])/length
        self.streets[self.index(x,y)].append((x,y,ax,ay,length*.52,hypot(dx,dy)*.94))

    def paved(self, x, y):
        i,j = self.index(x,y)
        for u in range(i-1,i+2):
            for v in range(j-1,j+2):
                for px,py,ax,ay,l,w in self.streets.get((u,v),()):
                    dx,dy = x-px,y-py
                    if abs(ax*dx+ay*dy)<l and abs(ax*dy-ay*dx)<w:
                        return True
        return False

    def section(self, frame, half, level, crossfall=False):
        x, y, tx, ty = frame
        px, py = self.xy(x, y)
        dx = half*(tx*self.v[0]-ty*self.u[0])
        dy = half*(tx*self.v[1]-ty*self.u[1])
        h = self.height(px, py)
        if crossfall:
            h = max(h, self.height(px-dx, py-dy), self.height(px+dx, py+dy))
        if callable(level):
            h = level(h, self.p.z+x*self.u[2]+y*self.v[2])
        else:
            h += level
        return px, py, dx, dy, h

    def face(self, mat, pts, *, wall=False, underside=False):
        if any(max(abs(x), abs(y)) > ground.EDGE for x, y, _ in pts):
            # Outside the separate floor mesh. Clip the few crossing slabs
            # exactly instead of flattening their outer vertices.
            for axis in (0, 1):
                for sign in (-1., 1.):
                    out = []
                    for a, b in zip(pts, pts[1:]+pts[:1]):
                        u = sign*a[axis]-ground.EDGE
                        v = sign*b[axis]-ground.EDGE
                        if u <= 0:
                            out.append(a)
                        if u*v < 0:
                            out.append(_between(a, b, u/(u-v)))
                    pts = out
                    if len(pts)<3:
                        return
        a, b, c = pts[:3]
        x, y, z = (b[j]-a[j] for j in range(3))
        u, v, w = (c[j]-a[j] for j in range(3))
        nx, ny, nz = y*w-z*v, z*u-x*w, x*v-y*u
        if nx*nx+ny*ny+nz*nz < .001:
            return
        if not wall:
            if abs(nz)<.02:
                return
            cols = (0, 1)
        else:
            cols = (1 if abs(nx)>abs(ny) else 0, 2)
        # Robuster than leaving a bent quad for the NIF triangulator.
        if len(pts) > 3:
            last = pts[-1]
            d = sum((last[i]-a[i])*n for i, n in enumerate((nx, ny, nz)))
            if len(pts)>4 or abs(d) > .2*(abs(nx)+abs(ny)+abs(nz)):
                for i in range(1,len(pts)-1):
                    self.face(mat, [pts[0], pts[i], pts[i+1]], wall=wall, underside=underside)
                return
        if not wall and (nz < 0) != underside:
            pts = pts[::-1]
        if mat==AMBER:
            from harbor_mesh import _tile
            uv = [(s,-t) for s,t in _tile("Amber",pts,None)]
        else:
            pitch = kit.SIZE[mat]/(TILE[mat]*self.scale)
            if not wall:
                # Surveyed roads and terrain share a source-space texture origin.
                uv = [((p[0]+self.cx*self.scale)*pitch,
                       (p[1]+self.cy*self.scale)*pitch) for p in pts]
            else:
                uv = [(p[cols[0]]*pitch, p[cols[1]]*pitch) for p in pts]
        name, model = self.name, self.mesh
        n = len(pts)-2
        # Also enforces the smaller vertex limit when every corner splits.
        if self.counts[name].get(mat, 0)+n>19200:
            name += "2" if name=="Expressway" else "Detail"
            model = self.models.get(name) or self._new(name)
        self.counts[name][mat] = self.counts[name].get(mat, 0)+n
        model.face(mat, pts, uv)

    def ribbon(self, mat, a, b, left=-1., right=1., rise=0.):
        self.face(mat, [_edge(a,left,rise), _edge(b,left,rise),
                        _edge(b,right,rise), _edge(a,right,rise)])

    def side(self, mat, a, b, depth, top=0., both=False):
        aa = a[0], a[1], a[2]+top
        bb = b[0], b[1], b[2]+top
        c = b[0], b[1], b[2]+top-depth
        d = a[0], a[1], a[2]+top-depth
        self.face(mat, [aa, d, c, bb], wall=True)
        if both:
            self.face(mat, [bb, c, d, aa], wall=True)

    def slab(self, a, b, top, side, depth, ends=False):
        self.ribbon(top, a, b)
        self.side(side, _edge(a,-1), _edge(b,-1), depth)
        self.side(side, _edge(b,1), _edge(a,1), depth)
        if ends:
            self.side(side, _edge(a,1), _edge(a,-1), depth)
            self.side(side, _edge(b,-1), _edge(b,1), depth)

    def post(self, section, side, across, along, top, bottom, mat, cap=None):
        x, y, z = _edge(section, side, top)
        dx, dy = section[2:4]
        f = hypot(dx,dy)
        if f<.01 or z-bottom<.12:
            return
        dx, dy = dx/f, dy/f
        corners = [(x+u*dy+v*dx, y-u*dx+v*dy, z)
                   for u,v in ((-along,-across),(along,-across),(along,across),(-along,across))]
        if cap:
            self.face(cap, corners)
        for a,b in zip(corners, corners[1:]+corners[:1]):
            self.side(mat, a, b, z-bottom)


def _street_path(e, box):
    x0, y0, _, x1, y1, _ = box
    w, h = x1-x0, y1-y0
    y = (y0+y1)*.5
    x = (x0+x1)*.5
    alley = "alley" in e
    width = 246 if alley else 371
    if e.startswith("ruralroadcurve") and x0>=-1:
        sign = -1 if "r0" in e else 1
        dy = sign*(190 if e.endswith("02") else 390)
        return _path((0,0), (1440,dy), 2, (771,0)), 371
    if e.startswith("dirtroadcurve"):
        dy = -640 if "right" in e else 640
        return _path((x0,0), (1310,dy), 3, (555,0)), 355
    if "curve0" in e and ("free" not in e or w>2000):
        # One anchored end, followed by a gentle transition to the next
        # section. Both halves of the S bend occur in the measured streets.
        dy = -218 if "curve01" in e else 218
        if w>2000:
            return _path((x0,dy), (x1,dy), 3, (0,-dy)), width
        if x1<2:
            return _path((x0+57,dy), (0,0), 2, (x0*.51,0)), width
        if x0>=-2:
            return _path((0,0), (x1-57,dy), 2, (x1*.51,0)), width
        if "sw" in e and y1<=1:
            return _path((0,y0+66),(192,0),2,(0,y*.8)), width
    if "shift" in e and "rroad" not in e:
        delta = (-1 if "shiftr" in e else 1)*(256 if w>1900 else 128)
        return _path((x0, 0), (x1, delta)), width
    if e.startswith("rroad") or "transalley" in e and h>w:
        return _path((x,y0),(x,y1)), min(w*.49,445)
    if e.startswith("roadraised"):
        return _path((x0,y),(x1,y)), min(h*.49,325)
    if e.startswith(("sanc","old","concrete","roadsc")) or h<400:
        return _path((x0,y),(x1,y)), h*.485
    return _path((x0,y),(x1,y)), min(h*.5,width)


def _street(d):
    p, e = d.p, d.e
    x0,y0,_,x1,y1,_ = p.bounds
    w, h = x1-x0, y1-y0
    if min(w,h)<30 or "stairs" in e:
        return
    broken = p.subtype=="fragment" or "rubble" in e or e.startswith(("roadscmed","roadscsmall"))
    junction = p.subtype=="junction" or "round" in e or "yfree" in e
    if broken:
        x,y = (x0+x1)/2,(y0+y1)/2
        level = d.height(*d.xy(x,y))
        if level<=ground.SEA+.01:
            return
        z = level+2.9+d.salt*.8
        # Retain the surveyed scattering of broken tarmac without full
        # cuboids or copied rubble geometry.
        pts = [(x0+w*.23,y0), (x1,y0+h*d.salt*.41),
               (x1-w*.14,y1), (x0,y1-h*.27)]
        d.face(LOT if d.salt<.29 else TAR,
               [(*d.xy(u,v),z) for u,v in pts])
        return
    if junction:
        path, half = _path((x0,(y0+y1)*.5), (x1,(y0+y1)*.5)), h*.491
    else:
        path, half = _street_path(e,p.bounds)
    raised = "raised" in e
    cross = p.subtype=="crosswalk"
    compact = "alley" in e or "driveway" in e or half<265
    mat = PAVING if p.kit=="dirt" or "sidewalk" in e or "driveway" in e else ASPHALT
    if "curb" in e:
        mat = CONCRETE
    lift = 1.24+d.salt*.55 + (1.1 if junction else 1.6 if cross else 4. if raised else 0.)
    level = lambda h, z: max(7.1, h)+lift
    sections = [d.section(f, half, level, True) for f in path]
    if not sections:
        return
    # Narrow alleys can straddle a peak between stations, especially outside
    # the center. Raise only the affected panel and its two end profiles.
    for i in range(len(sections)-1):
        a,b = sections[i:i+2]
        mid = _between(a,b,.5)
        high = max(d.height(*_edge(mid,s)[:2]) for s in (-.7,0.,.7))
        dz = high+.97-mid[4]
        if dz > 0.:
            sections[i:i+2] = _raised(a,dz), _raised(b,dz)
    if (not junction and not raised and not cross and mat==ASPHALT and
            half>180 and w>=400 and "end" not in e and "int" not in e):
        for side,section in ((-1,sections[0]),(1,sections[-1])):
            x,y,dx,dy,z = section
            d.stubs.append((p.ref,(x,y,dx*side,dy*side,z)))
    for a,b in zip(sections,sections[1:]):
        d.record(a,b)
        if raised and "curb" not in e:
            d.slab(a,b,ASPHALT,CONCRETE,5.5)
        else:
            surface = mat
            if mat == ASPHALT and (compact or junction or d.salt < .58):
                surface = TAR
            elif mat == PAVING:
                surface = LOT if p.kit=="dirt" else FLAGS
            d.ribbon(surface,a,b)
        if cross:
            for j in range(7):
                d.ribbon(WHITE,a,b,-.85+j*.25,-.74+j*.25,.64)
        elif not junction and mat==ASPHALT:
            if "sw" in e or (_same_detail(d,p) and not compact and "rural" not in e and w>405):
                for lo,hi in ((-1.13,-.978),(.978,1.13)):
                    d.ribbon(FLAGS,a,b,lo,hi,.38)
            if not compact and w>=610 and d.salt>.13 and "end" not in e:
                # Faded, interrupted center lines leave broken junctions clear.
                d.ribbon(WHITE,_between(a,b,.09),_between(a,b,.71),-.026,.026,.78)
            elif _same_detail(d,p) and compact and w>745 and d.salt<.36:
                d.ribbon(STEEL,a,b,-.91,-.82,.62)


def _links(d):
    """Join nearby facing street ends while retaining intentional dead ends."""
    by_cell = defaultdict(list)
    for i,(_,s) in enumerate(d.stubs):
        by_cell[d.index(*s[:2])].append(i)
    used = set()
    for i,(ref,a) in enumerate(d.stubs):
        if i in used:
            continue
        x,y,nx,ny,z = a
        w = hypot(nx,ny)
        ii,jj = d.index(x,y)
        candidates = []
        for u in range(ii-1,ii+2):
            for v in range(jj-1,jj+2):
                for j in by_cell.get((u,v),()):
                    k,b = d.stubs[j]
                    if k==ref or j in used:
                        continue
                    q,r,mx,my,h = b
                    dx,dy = q-x,r-y
                    gap = hypot(dx,dy)
                    width = hypot(mx,my)
                    if gap<18*d.scale or gap>min(1024*d.scale,3.*w) or abs(z-h)>6.:
                        continue
                    if min(w,width)<.60*max(w,width):
                        continue
                    dot_a = (dx*ny-dy*nx)/(gap*w)
                    dot_b = (dy*mx-dx*my)/(gap*width)
                    if min(dot_a,dot_b)<.77:
                        continue
                    # Free-end kits can leave a gap just under a 1,024-unit
                    # block. Only span it for matching lanes facing each other.
                    if gap>890*d.scale and (min(dot_a,dot_b)<.92 or
                            min(w,width)<.90*max(w,width)):
                        continue
                    candidates.append((gap,j))
        for gap,j in sorted(candidates):
            _,b = d.stubs[j]
            x,y,nx,ny,z = b
            b = x,y,-nx,-ny,z
            m = _between(a,b,.5)
            if d.paved(*m[:2]) or min(d.height(*_edge(m,side)[:2]) for side in (-.8,0.,.8))<5.:
                continue
            # Narrow gaps on an inside corner may have crossing edges.
            bend = hypot(b[2]-a[2],b[3]-a[3])
            if bend>gap*.80:
                continue
            rise = max(0.,d.height(*m[:2])+.95-m[4])
            a,b = _raised(a,rise),_raised(b,rise)
            d.ribbon(ASPHALT,a,b)
            d.record(a,b)
            used.update((i,j))
            break
    return used


def _approaches(d,survey,joined):
    """End a missing lane at a surveyed group of parked vehicles.

    The city's curb kit leaves short intervals with no drivable panel. Limit
    each repair to the measured width and tangent of an existing open end.
    Never extend a named dead end, a bridge or a road across the shoreline.
    """
    candidates=defaultdict(list)
    for j,(_,a) in enumerate(d.stubs):
        if j not in joined:
            candidates[d.index(*a[:2])].append(j)
    ends={}
    for p in survey.placements(d.bounds,"vehicle"):
        if p.disabled or p.subtype not in ("car","bus","truck","van"):
            continue
        if not p.edid.lower().startswith(("truck","pickup","carcoupe","carsedan","carstation",
                                           "sedan","stationwagon","sports","bus","van")):
            continue
        x,y,_=p.center
        px,py=(x-d.cx)*d.scale,(y-d.cy)*d.scale
        if max(abs(px),abs(py))>ground.EDGE-190. or d.paved(px,py):
            continue
        sample=d.terrain.sample(x,y)
        if not sample or sample.wet or abs(p.world_bounds[2]-sample.height)>192.:
            continue
        i,k=d.index(px,py)
        options=[]
        for u in range(i-1,i+2):
            for v in range(k-1,k+2):
                for j in candidates.get((u,v),()):
                    ax,ay,nx,ny,az=d.stubs[j][1]
                    width=hypot(nx,ny)
                    dx,dy=px-ax,py-ay
                    forward=(dx*ny-dy*nx)/width
                    across=abs(dx*nx+dy*ny)/width
                    if (forward<9.*d.scale or forward>670.*d.scale or across>width*.995
                            or abs(az-d.height(px,py))>6.):
                        continue
                    options.append((forward+across*.68,j,forward))
        if options:
            _,j,distance=min(options)
            # Include the bumpers, but do not project through a full block.
            run=min(distance+.51*p.dimensions[0]*d.scale,960.*d.scale)
            ends[j]=max(ends.get(j,0.),run)
    for j,distance in sorted(ends.items()):
        a=d.stubs[j][1]
        x,y,nx,ny,z=a
        width=hypot(nx,ny)
        ex,ey=x+distance*ny/width,y-distance*nx/width
        b=ex,ey,nx,ny,z
        mid=_between(a,b,.5)
        if d.paved(*mid[:2]):
            continue
        levels=[d.height(*_edge(p,t)[:2]) for p in (mid,b) for t in (-1.,0.,1.)]
        if min(levels)<5.25 or max(levels)-min(levels)>5.0:
            continue
        end=ex,ey,nx,ny,max(max(levels[3:])+1.24,2.*(max(levels[:3])+.95)-z)
        if abs(end[-1]-z)>6.:
            continue
        d.ribbon(TAR,a,end)
        d.record(a,end)


def _same_detail(d,p):
    # Keep the sidewalk treatment of the shared town center when the
    # miniature shrinks. The outlying regional edges can drop small trim.
    cx,cy,k=ground.TRANSFORM["City"]
    return d.fine or max(abs(p.x-cx),abs(p.y-cy))*k<=ground.PLAY


def _walks(d,survey):
    """Narrow pathways, park edges and curb pairs from the sidewalk survey."""
    d.choose("Curbs")
    bins = defaultdict(list)
    for p in survey.placements(d.bounds,"foundation",subtypes="sidewalk"):
        if not d.bind(p):
            continue
        e = d.e
        x0,y0,_,x1,y1,_ = p.bounds
        w,h = x1-x0,y1-y0
        curb = e.startswith("swcurb")
        park = "park" in e
        if min(w,h)<12 or max(w,h)>1720 or "stairs" in e:
            continue
        detailed = _same_detail(d,p)
        if "flat" in e and (not detailed or w>365 and h>304):
            continue
        if not detailed and (w<178 or e.startswith("swendcap")):
            continue
        x,y = (x0+x1)*.5,(y0+y1)*.5
        z = d.height(*d.xy(x,y))
        if z<4.9:
            continue
        path = _path((x0,y),(x1,y))
        lift = (2.48 if park else 2.90)+d.salt*.74
        a,b = [d.section(f,h*.461,lift) for f in path]
        bump = max(0.,z+1.8-(a[4]+b[4])*.5)
        a,b = _raised(a,bump),_raised(b,bump)
        mat = CONCRETE if curb else FLAGS
        if "brick" in e or "college" in e or (park and "cor" not in e):
            mat = BOND
        d.ribbon(mat,a,b)
        if detailed and (curb or park) and w>=335:
            d.ribbon(STEEL if curb else PAVING,a,b,-1.,-.72,.55)
        if not curb or "str" not in e or w<170:
            continue
        # Opposite curb origins in the city tend to lie 512 or 768 native
        # units apart. Fill only their shared interval on otherwise bare land.
        i,j = d.index(d.ox,d.oy)
        c,s = cos(p.rz)/p.scale,sin(p.rz)/p.scale
        for u in range(i-1,i+2):
            for v in range(j-1,j+2):
                for q in bins.get((u,v),()):
                    if abs((p.yaw-q.yaw)%360-180)>10. or abs(q.z-p.z)>83:
                        continue
                    dx,dy = q.x-p.x,q.y-p.y
                    across = s*dx+c*dy
                    if not -857<across<-420:
                        continue
                    along = c*dx-s*dy
                    start = max(x0,along-q.bounds[3]*q.scale/p.scale)
                    end = min(x1,along-q.bounds[0]*q.scale/p.scale)
                    if end-start<104:
                        continue
                    xy = d.xy((start+end)*.5,across*.5)
                    if d.paved(*xy) or d.height(*xy)<5.5:
                        continue
                    frames = _path((start,across*.5),(end,across*.5))
                    a,b = [d.section(f,-across*.5-52.,1.35,True) for f in frames]
                    d.ribbon(ASPHALT,a,b)
                    d.record(a,b)
        bins[i,j].append(p)


def _freeway_path(e, box):
    x0,y0,_,x1,y1,_ = box
    # End tangencies follow oriented neighboring spans in the placement
    # survey. These quadratic arcs are deliberately simplified.
    if "doublecurvel" in e:
        return _path((-1940,-2130),(3072,0),5,(620,0))
    if "doublecurver02" in e:
        return _path((-2470,1075),(1024,0),4,(-880,0))
    if "doublecurver01a" in e:
        return _path((-3072,0),(1900,-1850),5,(40,0))
    if "doublecurver" in e or "doublerampcurve" in e:
        return _path((-2170,1930),(3072,0),5,(-330,0))
    if "surfacesinglecurve" in e:
        return _path((-2990,795),(3072,0),4,(-60,0))
    if "singlecurver" in e:
        return _path((-2420,1270),(3870,-500),5,(-180,0))
    if "singlecurvel" in e:
        return _path((-2420,-640),(3220,-382),5,(-150,438))
    if "onrampcurvel" in e or "onrampcurver" in e:
        return _path((-3060,-1160 if "curvel" in e else 1160),(0,0),4,(-1040,0))
    if "endcapcurve" in e:
        return _path((-1024,0),(1380,1170 if "curvel" in e else -1170),3,(590,0))
    if "shift" in e:
        return _path((x0,0),(x1,-530 if "shiftr" in e else 530),3,(0,0))
    return _path((x0,0),(x1,0),max(1,round((x1-x0)/2100)))


class _Span:
    """One measured viaduct placement with end bearings and native deck Z."""
    def __init__(self,d,p):
        self.p = p
        e = p.edid.lower()
        self.e = e
        self.ramp = "onramp" in e
        self.double = "double" in e or "exittran" in e
        self.surface = "surface" in e
        self.curve = "curve" in e or "shift" in e
        self.kind = 2 if self.double else 1 if self.ramp else 0
        self.broken = "endcap" in e or "damaged" in e
        left = "endcapl" in e or "singleendcap01" in e
        self.cut = (0 if left else -1) if "endcap" in e else None
        self.joined = set()
        self.pitch = [1.,1.]
        half = 298 if self.ramp else 783 if self.double else 719 if self.surface else 585
        self.width = min(half,(p.bounds[4]-p.bounds[1])*.5)*p.scale*d.scale
        self.sockets = []
        frames = list(_freeway_path(e,p.bounds))
        cr,sr = cos(p.rz),sin(p.rz)
        # Pitch is measured on the world's horizontal axes. For example the
        # north-running hospital exit climbs along Y at about 1 in 10.
        for j,f in enumerate((frames[0],frames[-1])):
            x,y,tx,ty = f
            a,b = (cr*x+sr*y)*p.scale,(cr*y-sr*x)*p.scale
            u,v = cr*tx+sr*ty,cr*ty-sr*tx
            px = p.x+a*cos(p.ry)
            py = p.y+b*cos(p.rx)+a*sin(p.rx)*sin(p.ry)
            z = p.z+a*sin(p.ry)*cos(p.rx)-b*sin(p.rx)
            # Relative levels use the matching straight segments and the
            # surveyed vehicle underside, independent of the column bounds.
            rise = 0.
            if "doubleramp01free" in e:
                rise = 256.-512.*j
            elif "doublerampcurve" in e:
                rise = -512.*(1.-j)
            elif "doubletransrampdown" in e:
                rise = 208.*j
            elif "singlerampup" in e:
                rise = 256.-512.*j
            elif "singlerampdown" in e:
                rise = 512.*j-256.
            elif "surfacesingleramp" in e:
                rise = 512.*(1.-j)
            elif "onrampcurve" in e and "end" in e:
                rise = 640.*(1.-j)
            elif "onrampendcaprampdown" in e:
                rise = -195.*j
            elif "tranmidramp" in e:
                rise = 768.*j
            z += (rise+(112. if self.surface else 48.))*p.scale
            self.sockets.append(((px-d.cx)*d.scale,(py-d.cy)*d.scale,u,v,z))
        self.steps = max(len(frames)-1,2 if self.curve or self.double and "exit" in e else 1)

    def bake(self,d,ground_at):
        # Hermite interpolation gives matching directions on either side of
        # the joint, including the long turn out of the medical center.
        x,y,ux,uy,za = self.sockets[0]
        X,Y,vx,vy,zb = self.sockets[-1]
        dist = hypot(X-x,Y-y)*(1.+.16*(1.-ux*vx-uy*vy))
        self.sections = []
        self.native = []
        self.lower = []
        for i in range(self.steps+1):
            t = i/self.steps
            a,b,c = t*t*(3.-2.*t), t*(t-1.)**2, t*t*(t-1.)
            da,db,dc = 6.*t*(1.-t), 3.*t*t-4.*t+1., 3.*t*t-2.*t
            px = x+(X-x)*a+dist*(b*ux+c*vx)
            py = y+(Y-y)*a+dist*(b*uy+c*vy)
            tx = (X-x)*da+dist*(db*ux+dc*vx)
            ty = (Y-y)*da+dist*(db*uy+dc*vy)
            z = za+(zb-za)*(a+b*self.pitch[0]+c*self.pitch[1])
            f = self.width/hypot(tx,ty)
            g,bed = ground_at(px,py)
            # A lowland reference keeps both sides of a river span level.
            # Higher ridges use a filtered terrain datum so a mountain road
            # follows the compressed landscape instead of hovering above it.
            height = max(g+3.7,g+d.vertical*(z-bed))
            v = (px,py,-ty*f,tx*f,height)
            self.sections.append(v)
            self.native.append(z)
            if self.double:
                self.lower.append((px,py,-ty*f*.944,tx*f*.944,
                                   max(g+2.1,height-512.*d.vertical)))
        if self.cut is not None:
            j = self.cut
            for deck in (self.sections,self.lower):
                if not deck:
                    continue
                end,near = deck[j],deck[1 if j==0 else -2]
                cut = list(_between(end,near,.117))
                cut[2] += (near[0]-end[0])*.054
                cut[3] += (near[1]-end[1])*.054
                cut[4] -= min(65.*d.vertical,max(0.,cut[4]-d.height(*cut[:2])-2.))
                deck[j] = tuple(cut)


def _snap(d,spans):
    """Pair only nearby compatible intact ends. Never bridge a damaged gap."""
    ends = []
    links = []
    for p in spans.values():
        for i in (0,1):
            if p.cut==(0 if not i else -1):
                continue
            a = p.sockets[i]
            direction = 2*i-1
            for q,j in ends:
                if q.kind!=p.kind or q is p:
                    continue
                b = q.sockets[j]
                if abs(a[4]-b[4])>295.:
                    continue
                distance = hypot(a[0]-b[0],a[1]-b[1])/d.scale
                if distance>(403. if p.ramp else 785. if p.curve or q.curve else 410.):
                    continue
                dot = (a[2]*b[2]+a[3]*b[3])*direction*(2*j-1)
                if dot>-.72:
                    continue
                score = distance+.85*abs(a[4]-b[4])+320*(1.+dot)
                links.append((score,p.p.ref,i,q.p.ref,j))
            ends.append((p,i))
    joints = []
    for _,p,i,q,j in sorted(links):
        p,q = spans[p],spans[q]
        if i in p.joined or j in q.joined:
            continue
        a,b = p.sockets[i],q.sockets[j]
        sign = 1 if i!=j else -1
        # At a bend the straight neighbor supplies the tangent and the
        # undistorted station. Two curved ends meet at their midpoint.
        t = 1. if p.curve and not q.curve else 0. if q.curve and not p.curve else .5
        x,y = a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t
        u,v = a[2]*(1.-t)+sign*b[2]*t,a[3]*(1.-t)+sign*b[3]*t
        norm = hypot(u,v)
        z = (a[4]+b[4])*.5
        p.sockets[i] = x,y,u/norm,v/norm,z
        q.sockets[j] = x,y,sign*u/norm,sign*v/norm,z
        p.joined.add(i)
        q.joined.add(j)
        joints.append((p,i,q,j,sign))

    # Round the summit of an ascent into a flat run. The harmonic mean
    # preserves the registered end heights and avoids overshoot at a crest.
    def slope(span):
        a,b = span.sockets
        length = hypot(a[0]-b[0],a[1]-b[1])/d.scale
        return (b[4]-a[4])/max(1.,length)
    for p,i,q,j,sign in joints:
        u,v = slope(p),sign*slope(q)
        if max(abs(u),abs(v))<.05 or min(abs(u),abs(v))>.016:
            continue
        shared = 2.*u*v/(u+v) if u*v>0 else 0.
        for span,end,grade in ((p,i,u),(q,j,v)):
            if abs(grade)>.0001:
                span.pitch[end] = shared/grade
            if span.double and abs(grade)>.055 and span.cut is None:
                span.steps = max(span.steps,5 if d.fine else 3)


def _placement_key(p):
    return p.base,*(round(v,2) for v in (*p.origin,p.rx,p.ry,p.rz,p.scale))


def _viaducts(d,survey):
    d.vertical = .225 if d.fine else .084
    spans = {}
    seen = set()
    for p in survey.placements(d.bounds,"highway"):
        e = p.edid.lower()
        if any(v in e for v in ("vine","chunk","partition","column","rampcol","rw")):
            continue
        if min(p.dimensions[:2])<110.:
            continue
        key = _placement_key(p)
        if key in seen:
            continue
        seen.add(key)
        spans[p.ref] = _Span(d,p)
    _snap(d,spans)
    cache = {}
    def ground_at(x,y):
        key = round(x,3),round(y,3)
        if key not in cache:
            wx,wy = d.cx+x/d.scale,d.cy+y/d.scale
            samples = []
            for u,v in ((0,0),(1280,0),(-1280,0),(0,1280),(0,-1280),(0,2400),(0,-2400)):
                t = d.terrain.sample(wx+u,wy+v)
                if t is not None:
                    samples.append(max(t.height,t.water or 450.))
            median = sorted(samples)[len(samples)//2] if samples else 610.
            datum = 610.+max(0.,median-850.)*.982
            g = d.height(x,y)
            cache[key] = g,datum
        return cache[key]
    for p in spans.values():
        p.bake(d,ground_at)
    return spans


def _hospital(d,a):
    x,y = d.cx+a[0]/d.scale,d.cy+a[1]/d.scale
    return abs(x-20416.)<2240. and abs(y+25728.)<2200.


def _line(d,mat,a,b,radius):
    # Low-poly square-section brace or lamp arm. Only small elements use
    # intrinsic edge UVs. The long paving strips retain world-space UVs.
    x,y,z = b[0]-a[0],b[1]-a[1],b[2]-a[2]
    run = hypot(x,y)
    length = hypot(run,z)
    if length<.25 or radius<.05:
        return
    u,v = (-y/run,x/run) if run>.001 else (1.,0.)
    ox,oy,oz = -z*v/length,z*u/length,(x*v-y*u)/length
    def corners(p):
        return [(p[0]+radius*(u*i+ox*j),p[1]+radius*(v*i+oy*j),p[2]+radius*oz*j)
                for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    A,B = corners(a),corners(b)
    for points in [[A[i-1],A[i],B[i],B[i-1]] for i in range(4)]+[B,A[::-1]]:
        x,y,z = (points[1][k]-points[0][k] for k in range(3))
        l,m,n = (points[2][k]-points[0][k] for k in range(3))
        nx,ny,nz = y*n-z*m,z*l-x*n,x*m-y*l
        d.face(mat,points,wall=abs(nz)<max(abs(nx),abs(ny)),underside=nz<0.)


def _decks(d,survey):
    """Index deck stations once per generation, including the second storey."""
    d.spans = _viaducts(d,survey)
    d.grid = defaultdict(list)
    d.pitch = d.scale*2048.
    for p in d.spans.values():
        if p.lower and min(a[4]-b[4] for a,b in zip(p.sections,p.lower))<251.*d.vertical:
            p.lower = []
        for layer,deck in enumerate((p.sections,p.lower)):
            for j,(a,b) in enumerate(zip(deck,deck[1:])):
                margin = p.width*1.4
                x0 = int((min(a[0],b[0])-margin)//d.pitch)
                x1 = int((max(a[0],b[0])+margin)//d.pitch)
                y0 = int((min(a[1],b[1])-margin)//d.pitch)
                y1 = int((max(a[1],b[1])+margin)//d.pitch)
                for x in range(x0,x1+1):
                    for y in range(y0,y1+1):
                        d.grid[x,y].append((p,layer,j,a,b))


def _nearest(d,x,y,z,mode):
    best = None
    for p,layer,j,a,b in d.grid.get((int(x//d.pitch),int(y//d.pitch)),()):
        if mode=="partition" and (layer or not p.lower):
            continue
        if mode=="pillar" and not p.ramp:
            continue
        u,v = b[0]-a[0],b[1]-a[1]
        t = max(0., min(1., ((x-a[0])*u+(y-a[1])*v)/(u*u+v*v)))
        q = _between(a,b,t)
        px,py,nx,ny,_ = q
        w = hypot(nx,ny)
        side = ((x-px)*nx+(y-py)*ny)/(w*w)
        error = abs((x-px)*ny-(y-py)*nx)/w
        if abs(side)>1.48 or error>365.*d.scale:
            continue
        native = p.native[j]*(1.-t)+p.native[j+1]*t-512.*layer
        score = (error+max(0.,abs(side)-1.)*w)/d.scale+abs(native-z)
        if best is None or score<best[0]:
            best = score,p,layer,j,a,b,q,native,side
    return best


def _plane(a,b,x,y):
    """Z and slope of the same triangles submitted to the NIF writer."""
    A,B,C,D = _edge(a,-1),_edge(b,-1),_edge(b,1),_edge(a,1)
    for q,r in ((B,C),(C,D)):
        u,v,h = (m-n for m,n in zip(q,A))
        w,t,k = (m-n for m,n in zip(r,A))
        den = u*t-v*w
        if abs(den)<.01:
            continue
        s = ((x-A[0])*t-(y-A[1])*w)/den
        f = (u*(y-A[1])-v*(x-A[0]))/den
        if min(s,f,1.-s-f)>=-1.e-5:
            return A[2]+s*h+f*k,(h*t-k*v)/den,(k*u-h*w)/den


def traffic_seats(stage,survey,terrain,bounds):
    """Registered vehicles with an exact local deck plane for their wheels."""
    d = _Deck(stage,terrain)
    _decks(d,survey)
    choices = []
    for p in survey.placements(bounds,"vehicle"):
        if not p.edid.lower().startswith(("truck","pickup","carcoupe","carsedan","sedan","stationwagon","sports")):
            continue
        if cos(p.rx)<.92 or abs(p.ry)>.31:
            continue
        x,y,_ = p.center
        x,y = (x-d.cx)*d.scale,(y-d.cy)*d.scale
        if max(abs(x),abs(y))>ground.PLAY:
            continue
        r = _nearest(d,x,y,p.z,"car")
        if not r:
            continue
        _,span,level,j,a,b,mid,native,side = r
        if abs(p.z-native)>105. or abs(side)>.63 or span.ramp or span.surface:
            continue
        seat = _plane(a,b,x,y)
        if seat is None or seat[0]<d.height(x,y)+42.:
            continue
        if hypot(seat[1],seat[2])>.197:
            continue
        # A vehicle can straddle two joined ramps. Verify the four contact
        # points against the actual triangle planes on either side.
        w,breadth,_ = p.dimensions
        c,s = cos(p.rz)*d.scale,sin(p.rz)*d.scale
        def supported(u,v):
            dx,dy = c*u+s*v,c*v-s*u
            h = seat[0]+seat[1]*dx+seat[2]*dy
            cell = int((x+dx)//d.pitch),int((y+dy)//d.pitch)
            for other,layer,_,aa,bb in d.grid.get(cell,()):
                if layer==level:
                    hit = _plane(aa,bb,x+dx,y+dy)
                    if hit is not None and abs(hit[0]-h)<.48:
                        return True
            return False
        if any(not supported(u,v) for u in (-w*.324,w*.324)
               for v in (-breadth*.495,breadth*.495)):
            continue
        rank = (p.ref!=0x125A79,level,abs(p.z-native),p.ref)
        choices.append((rank,x,y,p.ref,seat,span.p.ref,level))
    result,placed = {},[]
    for _,x,y,key,seat,ref,level in sorted(choices):
        if any(hypot(x-u,y-v)<1800.*d.scale and level==l for u,v,l in placed):
            continue
        result[key] = seat,ref,level
        placed.append((x,y,level))
        if len(result)>=(14 if d.fine else 21):
            break
    return result


def _pylon(d,c,top,bridge=False,owner=None):
    foot = d.height(*c[:2])
    if top-foot<155.*d.vertical or _hospital(d,c):
        return
    if max(abs(c[0]),abs(c[1]))<ground.EDGE:
        d.bearings.add(owner if owner is not None else d.p.ref)
    w = hypot(c[2],c[3])
    shaft = .28 if bridge else .38
    d.post(c,0.,w*shaft,w*.135,top-c[4],min(foot-.5,ground.SEA),CONCRETE)
    d.post(c,0.,w*.812,w*.162,top-c[4],top-109.*d.vertical,STEEL)
    if d.fine and top-foot>400.*d.vertical:
        d.post(c,0.,w*.44,w*.199,foot-c[4]+95.*d.vertical,foot-1.,PAVING,CONCRETE)
        d.post(c,0.,w*.391,w*.168,top-c[4]-78.*d.vertical,top-193.*d.vertical,RUST)
        for side in (-1,1):
            a,b = _edge(c,side*.261),_edge(c,side*.723)
            _line(d,CONCRETE,(*a[:2],top-312.*d.vertical),(*b[:2],top-79.*d.vertical),.068*w)


def _lamp(d,c,side):
    if _hospital(d,c):
        return
    f,h = d.scale,d.vertical
    a = _edge(c,.963*side,53.*h)
    b = _edge(c,.963*side,341.*h)
    e = _edge(c,.742*side,402.*h)
    r = _edge(c,.568*side,402.*h)
    _line(d,RUST,a,b,9.*f)
    _line(d,RUST,b,e,8.*f)
    _line(d,STEEL,e,r,14.*f)
    _line(d,WHITE,(e[0],e[1],e[2]-14.*f),(r[0],r[1],r[2]-14.*f),7.*f)


def _fracture(d,a,b,reverse):
    h = d.vertical
    first,last = (1.,-1.) if reverse else (-1.,1.)
    d.side(RUST,_edge(a,first),_edge(a,last),85.*h)
    for j,side in enumerate((-.86,-.51,-.14,.39,.73)):
        tip = _between(a,b,-(.093+.036*(j%3)))
        if d.fine:
            _line(d,RUST,_edge(a,side,-29.*h),_edge(tip,side+.051,-(43.+j*17.)*h),11.*d.scale)
        elif a[4]-36.*h>d.height(*a[:2]):
            d.ribbon(RUST,a,tip,side,side+.048,-36.*h)
    if d.fine:
        r = _between(a,b,.168)
        for part in (-1.,1.):
            j = _between(a,b,-.048+.027*part)
            d.face(PAVING,[_edge(a,part,.7),_edge(j,.68*part,-22.*h),_edge(r,.463*part,1.)])
            _line(d,STEEL,_edge(a,part*.880,-52.*h),
                  _edge(_between(a,b,-.157),part*.811,-139.*h),24.*d.scale)


def _elevated(d,span):
    h = d.vertical
    for layer,deck in enumerate((span.sections,span.lower)):
        if not deck:
            continue
        depth = h*(68. if span.ramp else 93.)
        for i,(a,b) in enumerate(zip(deck,deck[1:])):
            mid = _between(a,b,.5)
            d.slab(a,b,CONCRETE if not layer else PAVING,STEEL,depth)
            d.face(PAVING,[_edge(a,-1,-depth),_edge(b,-1,-depth),
                           _edge(b,1,-depth),_edge(a,1,-depth)],underside=True)
            if not layer or d.fine:
                for side in (-1,1):
                    lo,hi = sorted((side*.914,side*1.023))
                    u,v = (a,b) if side<0 else (b,a)
                    d.ribbon(CONCRETE,u,v,lo,hi,69.*h)
                    d.side(PAVING,_edge(v,.914*side),_edge(u,.914*side),69.*h,69.*h)
                    d.side(RUST,_edge(u,1.023*side),_edge(v,1.023*side),86.*h,69.*h)
                    if d.fine and not layer:
                        lo,hi = sorted((.821*side,.843*side))
                        d.ribbon(WHITE,a,b,lo,hi,.97)
                        lo,hi = sorted((side,side*1.055))
                        d.ribbon(STEEL,a,b,lo,hi,-12.*h)
                        d.side(RUST,_edge(u,1.055*side),_edge(v,1.055*side),27.*h,-12.*h)
                        if mid[4]-d.height(*mid[:2])>110.*h:
                            _line(d,STEEL,_edge(a,side*.65,-105.*h),_edge(b,side*.65,-105.*h),19.*d.scale)
            if not span.ramp:
                d.ribbon(AMBER,a,b,-.017,.017,.78)
            if not layer or d.fine:
                for lane in ((-.447,.447) if span.double else (0.,) if span.ramp else (-.46,.46)):
                    d.ribbon(WHITE,_between(a,b,.19),_between(a,b,.64),lane-.014,lane+.014,.83)
            if (not layer and not span.ramp and not span.surface and
                    (i==0 or i%3==0) and (d.fine or span.p.ref%7==0)):
                _lamp(d,mid,1 if (i+span.p.ref)%2 else -1)
        if span.cut is not None:
            c = span.cut
            _fracture(d,deck[c],deck[1 if c==0 else -2],c==0)
        for j in (0,1):
            if j in span.joined or span.cut==(0 if j==0 else -1):
                continue
            s = deck[0 if j==0 else -1]
            d.side(RUST,_edge(s,1 if j==0 else -1),_edge(s,-1 if j==0 else 1),depth)
    # Through decks have one shared hammerhead pier at each main bearing.
    if span.ramp or span.surface:
        return
    deck = span.sections
    if len(deck)>4:
        stations = (1,len(deck)-2)
    else:
        stations = (len(deck)//2,)
    for i in stations:
        def station(path):
            return path[i] if len(path)>2 else _between(path[0],path[1],.5)
        c = station(deck)
        if _hospital(d,c):
            continue
        low = station(span.lower) if span.lower else c
        _pylon(d,low,low[4]-76.*h,span.double)
        if span.lower:
            w = hypot(c[2],c[3])
            for side in (-1,1):
                d.post(c,side*.912,w*.058,w*.081,-77.*h,low[4]-38.*h,CONCRETE)
            if d.fine:
                d.post(c,0.,w*.986,w*.115,-46.*h,c[4]-133.*h,RUST)
                d.post(c,0.,w*.949,w*.094,-99.*h,c[4]-151.*h,STEEL)


def _freeway(d):
    p,e = d.p,d.e
    x0,y0,_,x1,y1,_ = p.bounds
    w,h = x1-x0,y1-y0
    if p.ref in d.spans:
        _elevated(d,d.spans[p.ref])
        return
    if "vine" in e or min(w,h)<60:
        return
    if "partition" in e:
        # Actual retaining panels flank the upper and lower through-decks.
        x,y = d.xy((x0+x1)*.5,(y0+y1)*.5)
        r = _nearest(d,x,y,p.z+248.,"partition")
        if not r or r[0]>294.:
            return
        _,span,_,_,a,b,c,_,side = r
        if abs(side)<.62 or _hospital(d,c):
            return
        side = .998 if side>0. else -.998
        length = hypot(a[0]-b[0],a[1]-b[1])
        t = hypot(c[0]-a[0],c[1]-a[1])/length
        reach = .439*w*d.unit/length
        aa,bb = _between(a,b,t-reach),_between(a,b,t+reach)
        d.side(STEEL,_edge(aa,side),_edge(bb,side),425.*d.vertical,-76.*d.vertical,True)
        if d.fine:
            _line(d,RUST,_edge(aa,side,-80.*d.vertical),_edge(bb,side,-472.*d.vertical),16.*d.scale)
        return
    if "chunk" in e:
        x,y = (x0+x1)*.5, (y0+y1)*.5
        z = d.height(*d.xy(x,y))+3.1+d.salt*2.3
        pts = [(*d.xy(u,v),z+dz) for u,v,dz in (
            (x0,y0+h*.25,0.), (x1-w*.25,y0,1.), (x1,y1-h*.19,2.),
            (x0+w*.27,y1,1.))]
        d.face(CONCRETE if d.salt<.75 else PAVING,pts)
        if w>1080:
            d.side(RUST,pts[0],pts[1],5.)
            d.side(STEEL,pts[1],pts[2],5.)
        return
    if "column" in e or "rampcol" in e:
        r = _nearest(d,d.ox,d.oy,p.world_bounds[5],"pillar")
        if r and r[0]<=385.:
            c = r[6]
            _pylon(d,c,c[4]-45.*d.vertical,owner=r[1].p.ref)
        else:
            # A broken remnant ends at its surveyed height, below the deck.
            foot = d.height(d.ox,d.oy)
            t = d.terrain.height(p.x,p.y)
            if t is None:
                return
            rise = max(0.,min(1160.,p.world_bounds[5]-max(450.,t)))
            if rise<=95.:
                return
            z = foot+rise*d.vertical
            c = d.ox,d.oy,d.v[0]*w,d.v[1]*w,z
            d.post(c,0,w*.28*d.unit,h*.28*d.unit,0.,foot-.5,CONCRETE,RUST)
        return
    if "surface" in e and "rw" in e:
        # The paired wall strips have the same pivot as the actual roadway.
        # Keep the surviving footings, without a second pavement layer.
        if h > 900 or "stairs" in e:
            return
        frames = _path((x0,(y0+y1)*.5),(x1,(y0+y1)*.5))
        a,b = [d.section(f, min(150,h*.47),3.42,True) for f in frames]
        d.slab(a,b,CONCRETE,STEEL,4.1)
        return


def _below(d,span,x,y,z):
    """Nearest actual deck under this point, if there is a lower crossing."""
    cell = int(x//d.pitch),int(y//d.pitch)
    nearest = None
    for other,_,_,a,b in d.grid.get(cell,()):
        if other is span:
            continue
        hit = _plane(a,b,x,y)
        if hit and hit[0]<z-54.*d.vertical and (nearest is None or hit[0]>nearest[0]):
            nearest = hit[0],a,b
    return nearest


def _ramp_seat(d,span,deck,depth):
    """Prefer a clear central footing. Never pierce a lower traffic lane."""
    choices = []
    for fraction in (.5,.38,.62,.26,.74,.15,.85,.06,.94):
        u = fraction*(len(deck)-1)
        j = int(u)
        a,b = deck[j:j+2]
        c = _between(a,b,u-j)
        x,y,_,_,z = c
        if max(abs(x),abs(y))>=ground.EDGE-30*d.scale or _hospital(d,c):
            continue
        seat = _plane(a,b,x,y)
        if not seat:
            continue
        c = (*c[:4],seat[0])
        clearance = seat[0]-depth-d.height(x,y)
        if clearance<42.*d.vertical:
            continue
        cross = _below(d,span,x,y,seat[0])
        # Reserve a pier-width clearance even when the axis narrowly misses
        # another roadway. This also avoids landing inside street junctions.
        overlap = any(_below(d,span,*_edge(c,t)) for t in (-.23,.23))
        score = (bool(cross),overlap,d.paved(x,y),clearance<155.*d.vertical,abs(fraction-.5))
        choices.append((score,c,cross,a,b))
    if choices:
        return min(choices,key=lambda v:v[0])


def _ramp_column(d,c,height,bottom,*,edge=False):
    """A small tapered concrete stem with a flared bearing at the slab."""
    w = min(hypot(*c[2:4]),382.*d.scale)
    arm = .085 if edge else .23
    leg = .11 if edge else .145
    top = height+14.*d.vertical
    if top-bottom<.2:
        return
    d.post(c,0.,arm*w,leg*w,top-c[4],bottom,CONCRETE)
    if d.fine and not edge:
        d.post(c,0.,.87*w,.16*w,top-c[4],max(bottom,height-53.*d.vertical),STEEL)
        # Two rust-stained corbels brace the wider hammerhead.
        for side in (-1,1):
            a,b = _edge(c,side*.18),_edge(c,side*.69)
            _line(d,RUST,(*a[:2],max(bottom,height-169.*d.vertical)),
                  (*b[:2],height-31.*d.vertical),.045*w)


def _brace_gaps(d):
    """Complete isolated elevated fragments after all surveyed columns have run.

    Existing ramps, joins, slope, traffic planes and broken ends are immutable.
    Paired ramps receive short bearings at their outer rails. Free-standing
    ones get a ground pier. The medical center itself spans its approach.
    """
    for ref,span in d.spans.items():
        if ref in d.bearings:
            continue
        deck = span.lower or span.sections
        if _hospital(d,_between(deck[0],deck[-1],.5)):
            continue
        depth = d.vertical*(68. if span.ramp else 93.)
        pick = _ramp_seat(d,span,deck,depth)
        if not pick:
            continue
        _,c,cross,a,b = pick
        if cross is None:
            bed = min(ground.SEA,d.height(*c[:2])-.4)
            _ramp_column(d,c,c[4]-depth,bed)
        else:
            # A support dropping through the centerline of the lower level
            # would block it. Test the surveyed edges of the two profiles.
            for side in (-.944,.944):
                x,y,_ = _edge(c,side)
                hit = _plane(a,b,x,y)
                if not hit:
                    continue
                low = _below(d,span,x,y,hit[0])
                bed = low[0] if low else min(ground.SEA,d.height(x,y))
                c1 = x,y,c[2],c[3],hit[0]
                _ramp_column(d,c1,hit[0]-depth,bed-1.,edge=True)
        d.bearings.add(ref)


def _truss(d, a, b, tall):
    """Narrow weathered Warren trusses flanking a surviving draw span."""
    lift = 40. if tall else 18.
    thickness = 3.8 if tall else 2.8
    for side in (-.95,.95):
        top = []
        panels = 8 if tall else 3
        for j in range(panels+1):
            t = j/panels
            s = _between(a,b,t)
            above = lift if 0<j<panels else lift*.33
            c = _raised(s,above)
            top.append(c)
            if j==0:
                continue
            prev = _between(a,b,(j-1)/panels)
            p, q = top[j-1], top[j]
            d.side(RUST,_edge(p,side),_edge(q,side),thickness,0.,True)
            if j%2:
                d.side(STEEL,_edge(prev,side,1.8),_edge(q,side),thickness,0.,True)
            else:
                d.side(STEEL,_edge(p,side),_edge(s,side,1.8),thickness,0.,True)
            if tall:
                d.ribbon(RUST,p,q,side-.037,side+.037)
                if side>0 and j%2==0 and j<panels:
                    rr = _raised(_between(prev,s,.91),above)
                    d.ribbon(STEEL,rr,c,-.96,.96)
        if tall:
            for j in (1,panels-1):
                c = top[j]
                width = hypot(c[2],c[3])*.093
                d.post(c,side,width,width,4.,a[4]-9.,CONCRETE,WHITE)
                d.post(c,side,width*1.21,width*1.21,6.,c[4]+.8,STEEL,CONCRETE)


def _crossing(d):
    p, e = d.p, d.e
    x0,y0,_,x1,y1,_ = p.bounds
    if "stairs" in e or "rubblecap" in e or "supportbase" in e:
        return
    if p.subtype=="support":
        z = max(d.height(d.ox,d.oy)+4.,min(55.,12.+.04*(p.world_bounds[5]-450.)))
        c = d.ox,d.oy,d.v[0],d.v[1],z
        d.post(c,0,(y1-y0)*.47*d.unit,(x1-x0)*.47*d.unit,0.,ground.SEA,CONCRETE,STEEL)
        return
    north = e=="northbridge"
    major = e.startswith("bridge01")
    draw = "drawbridge" in e
    if north:
        frames = _path((0,y0),(0,y1),4)
        width = 582
    else:
        frames = _path((x0-1.,0),(x1+1.,0),2 if draw else 1)
        width = 709 if major else 380 if p.kit=="culvert" else min((y1-y0)*.5,351)
    def level(h,z):
        if north:
            return h+16.
        if major:
            return max(h+3.,min(75.,13.+.050*(z-70.)))
        return max(h+3.7,min(69.,11.+.028*(z-450.)))
    stations = [d.section(f,width,level,True) for f in frames]
    if len(stations)<2:
        return
    if "midenddb" in e:
        # A submerged, collapsed approach. Preserve the measured lean.
        stations[0] = _raised(stations[0],-5.)
    for j,(a,b) in enumerate(zip(stations,stations[1:])):
        d.slab(a,b,WOOD if north else PAVING if major else ASPHALT,
               STEEL if major else RUST,8.1 if major else 4.2,ends=True)
        if not north:
            d.ribbon(WHITE,_between(a,b,.09),_between(a,b,.72),-.023,.023,.73)
        for side in (-1,1):
            lo,hi = sorted((side,side*(.73 if major else .87)))
            d.ribbon(CONCRETE,a,b,lo,hi,1.44)
            d.side(RUST,_edge(a,side),_edge(b,side),2.8,3.5,True)
            if major and "rr" in e:
                ll,hh = sorted((side*.49,side*.53))
                d.ribbon(STEEL,a,b,ll,hh,.78)
        if major or north or "end" not in e:
            c = _between(a,b,.5)
            hw = hypot(c[2],c[3])
            d.post(c,0,hw*.75,hw*.21,-2.,ground.SEA-.1,CONCRETE)
    if draw:
        _truss(d,stations[0],stations[-1],True)
    elif north:
        for a,b in zip(stations,stations[1:]):
            _truss(d,a,b,False)
    elif major and "mid" in e and "end" not in e:
        _truss(d,stations[0],stations[-1],False)
    elif major and "end" in e and "mid" not in e:
        c = _between(stations[0],stations[-1],.5)
        h = hypot(c[2],c[3])*.121
        for side in (-.872,.872):
            d.post(c,side,h,h,34.,ground.SEA,CONCRETE)
            d.post(c,side,h*1.21,h*1.21,38.,c[4]+31.,STEEL,WHITE)
            d.post(c,side,h*.86,h*.86,44.,c[4]+37.,RUST,CONCRETE)


def _rail(d):
    p,e = d.p,d.e
    if p.subtype=="car":
        return
    x0,y0,_,x1,y1,_ = p.bounds
    bridge = "bridge" in e
    sign = -1 if "l0" in e else 1
    if "curve" in e:
        path = _path((0,-1024),(sign*(510 if e.endswith("01") else 258),1024),
                     3,(0,0))
    elif "bend" in e or "split" in e:
        path = _path((-sign*256,-2048),(sign*256,2048),3,(0,0))
    else:
        path = _path((0,y0),(0,y1),max(1,round((y1-y0)/1024)))
    def level(h,z):
        if bridge:
            return max(h+8.,min(86.,15.+.016*(z-450.)))
        return h+3.26+d.salt*.39
    sections = [d.section(f,178 if bridge else 206,level,True) for f in path]
    for a,b in zip(sections,sections[1:]):
        if bridge:
            d.slab(a,b,STEEL,RUST,6.)
            if "02" in e or "end" in e:
                c = _between(a,b,.5)
                d.post(c,0,144*d.unit,42*d.unit,-1.,ground.SEA,CONCRETE)
        else:
            d.ribbon(PAVING,a,b)
        n = 5 if d.fine else 3
        for j in range(n):
            d.ribbon(WOOD,_between(a,b,(j+.06)/n),_between(a,b,(j+.45)/n),-.84,.84,.43)
        for s in (-.53,.53):
            d.ribbon(RUST if bridge else STEEL,a,b,s-.065,s+.065,1.21)


def _pier(d):
    p,e = d.p,d.e
    if "shack" in e or "support" in e:
        return
    x0,y0,_,x1,y1,z1 = p.bounds
    w,h = x1-x0,y1-y0
    if min(w,h)<44:
        return
    stone = "wharf" in e or "beach" in e or "park" in e
    if e.startswith("pierstr") and w<400:
        x1 = x0+256
    if "parkpierstr" in e:
        x0,x1 = -25,79
    if "pierwoodsm" in e and w>160:
        x0,x1 = -91,70
    x = (x0+x1)*.5
    path = _path((x,y0),(x,y1))
    def level(g,z):
        target = 11.2+min(7.,max(-1.,(z+min(z1,260)-590.)*.014))
        return max(g+2.,target)+d.salt*.57
    a,b = [d.section(f,(x1-x0)*.5,level,True) for f in path]
    mat = CONCRETE if stone else WOOD
    if not stone and "woodmid" in e:
        d.ribbon(WOOD,a,b)
    elif "crn" in e or "cor" in e:
        d.ribbon(mat,a,b)
        d.side(RUST,_edge(a,-1),_edge(b,-1),6.8)
    else:
        d.slab(a,b,mat,PAVING if stone else STEEL,7.6)
    if "gangplank" in e:
        for j in range(3):
            d.ribbon(STEEL,_between(a,b,(j+.1)/3),_between(a,b,(j+.27)/3),-1,1,.64)
    elif d.fine and (stone or "pierstr" in e):
        d.ribbon(RUST if not stone else STEEL,a,b,-1.,-.79,.52)
        if "noposts" not in e and "nosupports" not in e and d.salt<.45:
            r = min(w*.17,22.)*d.unit
            d.post(_between(a,b,.16),-.92,r,r,4.1,ground.SEA,RUST,CONCRETE)
    elif d.salt<.29:
        d.ribbon(STEEL,a,b,-.87,-.71,.66)


def _airport(d, pieces):
    # Keep the broken runway only within the measured apron envelope.
    # The terminal and control tower belong to the separate buildings layer.
    blocks = [p for p in pieces if "runway" in p.edid.lower()]
    if not blocks:
        return
    anchor = min(blocks,key=lambda p:(not p.edid.startswith("AirportRunwayBlock0"),p.ref))
    d.bind(anchor)
    c,s = cos(anchor.rz),sin(anchor.rz)
    points = []
    for p in blocks:
        x,y = p.x-anchor.x,p.y-anchor.y
        points.append(((x*c-y*s)/anchor.scale,(x*s+y*c)/anchor.scale))
    u,v = zip(*points)
    x0,x1 = min(u)-154.,max(u)+154.
    y0,y1 = min(v)-142.,max(v)+142.
    # Rubble also lies outside the surviving pavement. Only the central
    # ribbon is intact, with a wider flare at the gates. Give it a common
    # bearing and grade to avoid a lifted corner at the waterline.
    axis = (x0+x1)*.5
    half = min((x1-x0)*.25,(y1-y0)*.205)
    path = _path((axis,y0),(axis,y1),7)
    sections = [d.section(f,half*factor,lambda h,z:max(10.2,h+1.8),True)
                for f,factor in zip(path,(.85,.92,1.,1.,1.,1.08,1.15,1.15))]
    top = max(s[4] for s in sections)
    sections = [(*s[:4],top) for s in sections]
    for j,(a,b) in enumerate(zip(sections,sections[1:])):
        d.slab(a,b,ASPHALT,STEEL,max(5.5,top-ground.SEA+.1))
        for side in (-.89,.89):
            d.ribbon(WHITE,a,b,side-.013,side+.013,.61)
        if j in (0,6):
            for i in (-7,-5,-3,-1,1,3,5,7):
                d.ribbon(WHITE,_between(a,b,.2),_between(a,b,.89),i*.1-.041,i*.1+.041,.65)
        else:
            d.ribbon(WHITE,_between(a,b,.17),_between(a,b,.73),-.019,.019,.72)
    for p in pieces:
        if not d.bind(p):
            continue
        x0,y0,_,x1,y1,_ = p.bounds
        if "runway" in d.e:
            x,y = d.xy((x0+x1)*.5,(y0+y1)*.5)
            z = max(top+1.2,d.height(x,y)+3.7)+d.salt*.91
            d.face(CONCRETE if d.salt<.5 else PAVING,
                   [(*d.xy(x,y),z) for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1*.78))])
        elif "jetway" in d.e and "endbase" not in d.e:
            a,b = [d.section(f,(x1-x0)*.45,lambda h,z:max(h+3.2,12.+(z-540.)*.014),True)
                   for f in _path(((x0+x1)*.5,y0),((x0+x1)*.5,y1))]
            d.slab(a,b,CONCRETE,RUST,6.,True)


def make(stage, survey, terrain):
    """Return independent origin-aligned kit.Models, without writing anything."""
    stage = {1:"City",2:"Relief"}.get(stage,stage)
    if stage not in ground.TRANSFORM:
        raise ValueError("Expected City or Relief")
    d = _Deck(stage,terrain)
    _decks(d,survey)
    jobs = {
        "road": ("Roads",_street),
        "highway": ("Expressway",_freeway),
        "bridge": ("Bridges",_crossing),
        "rail": ("Rail",_rail),
        "dock": ("Wharf",_pier),
    }
    airport = []
    seen = set()
    for p in survey.placements(d.bounds, {*jobs,"landmark"}):
        if p.category=="landmark":
            if p.subtype=="airport" and p.edid.startswith(("AirportRunway","AirportJetway")):
                airport.append(p)
            continue
        if p.subtype=="skybridge" or (p.category=="dock" and p.subtype!="pier"):
            continue
        if p.category in ("bridge","highway","dock"):
            key = _placement_key(p)
            if key in seen:
                continue
            seen.add(key)
        if d.bind(p):
            name,callback = jobs[p.category]
            d.choose(name)
            callback(d)
    if airport:
        d.choose("Wharf")
        _airport(d,airport)
    d.choose("Expressway")
    _brace_gaps(d)
    d.choose("Roads")
    _approaches(d,survey,_links(d))
    _walks(d,survey)
    return [m for m in d.models.values() if m.parts]
