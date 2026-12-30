"""Original miniature civic buildings and public grounds for Scrap Roll.

sites() reads only the caller's Commonwealth placement survey. The inputs
supply registration points, orientations and broad envelopes. All architectural
details here are hand-drafted, including the roofs, floodlights and broken bays.
emit() outputs absolute native X/Y and site-local height above a level base.
"""
from __future__ import annotations

from math import atan2, cos, degrees, hypot, pi, radians, sin, tau


def _angle(deg):
    return round((deg + 180.) % 360. - 180., 5)


def _extent(parts, yaw):
    """Project all OBND corners onto common horizontal axes, including scale."""
    a = radians(yaw)
    c, s = cos(a), sin(a)
    points = []
    for p in parts:
        b = p.bounds
        for i in (0, 3):
            for j in (1, 4):
                for k in (2, 5):
                    x, y, _ = p.transform(b[i], b[j], b[k])
                    points.append((c*x+s*y, c*y-s*x))
    u, v = zip(*points)
    x, y = (max(u)+min(u))*.5, (max(v)+min(v))*.5
    return x*c-y*s, y*c+x*s, max(u)-min(u), max(v)-min(v)


def sites(survey, terrain):
    """Return oriented envelopes. Elevation and final scaling belong to the caller."""
    rows = []

    def ref(fid):
        item = survey.get(fid)
        if item is None or item.disabled:
            raise ValueError(f"Missing exterior anchor {fid:08X} in the Commonwealth survey")
        return item

    def add(key, x, y, w, d, yaw, top):
        rows.append(dict(key=key, x=float(x), y=float(y), w=float(w), d=float(d),
                         yaw=_angle(yaw), top=float(top)))

    def single(key, fid, top=None):
        p = ref(fid)
        w, d, h = p.dimensions
        add(key, *p.center[:2], w, d, p.yaw, h if top is None else top)

    pieces = list(survey.placements(categories="landmark"))

    def assembly(key, prefix, anchor, radius, top, turn=0.):
        a = ref(anchor)
        yaw = _angle(a.yaw + turn)
        selected = [p for p in pieces if p.edid.startswith(prefix)
                    and hypot(p.x-a.x, p.y-a.y) < radius]
        add(key, *_extent(selected, yaw), yaw, top)

    # The travel marker is outside the entrance. The perimeter panels give a
    # much better center. The field lights are based on the six measured masts.
    assembly("diamond_city", "DExtBase", 0x1451DB, 15000, 2774, 90.)
    # A single envelope covers the racetrack and its western grandstand.
    rails = [ref(i) for i in (0x097810, 0x097A28, 0x097B3F, 0x097C88, 0x097CA8)]
    add("downs", *_extent(rails, 0), 0, 857)
    # All five wedge origins coincide. Their oriented footprint is taller on
    # the north side, so the center of that footprint is north of the pivot.
    fort = [ref(i) for i in (0x0A02F1, 0x0A02F2, 0x0A02F3, 0x0AC64E, 0x0A02F5)]
    add("castle", *_extent(fort, fort[0].yaw), fort[0].yaw, 2518)
    assembly("state_house", "Capitol", 0x187BF3, 3300, 2442)
    single("swan_pond", 0x17DB01, 410)
    single("gazebo", 0x184500)
    single("bunker_hill", 0x0EAB60)
    p = ref(0x0EAB25)
    add("market", *_extent([ref(i) for i in (0x0EB3E4, 0x0EB3E5, 0x0EB3F7, 0x0EAB25)],
                           p.yaw-90), p.yaw-90, 795)
    single("old_north", 0x06B24D, 2560)
    assembly("trinity", "ChurchTrin", 0x0DD78F, 2800, 2353)
    # Align the rotunda with the surviving CIT dome. Include the east and west
    # wings of the courtyard, excluding sunken debris and the detached blocks.
    dome = ref(0x139E1D)
    _, _, width, depth = _extent([ref(i) for i in (
        0x139FE0, 0x139D04, 0x1B438C, 0x13A01B, 0x139E44, 0x22FC07)], 0.)
    add("cit", dome.center[0], dome.center[1] - .318*depth, width, depth, 0, 1817)
    single("faneuil", 0x063DF7, 1860)
    single("old_state", 0x114806, 2270)
    # The source spells all three EDIDs "CustomeHouse...". They are building
    # kit pieces, outside the landmark category. The south stair projects 224
    # units beyond the square shell and the plinth extends 240 below grade.
    customs = [ref(i) for i in (0x019BB4, 0x04471A, 0x044722)]
    base, shaft, crown = customs
    assert (base.edid, shaft.edid, crown.edid) == (
        "CustomeHouse", "CustomeHouseMid", "CustomeHouseMidTop")
    add("custom_house", *_extent(customs, base.yaw), base.yaw, crown.world_bounds[5]-base.z)
    # The entrance marker abuts the west door. The connected low roof modules
    # distinguish this shop from the neighboring high-rise and its LOD proxy.
    roof = [ref(i) for i in (0x066659, 0x06665B, 0x06665D, 0x12D789, 0x12D78A)]
    add("old_corner", *_extent(roof, 0.), 0, 540)
    single("airport", 0x11CEF2, 3458)
    terminals = [p for p in pieces if p.edid.startswith("AirportTerminal")
                 and "Destroyed" not in p.edid]
    # Include the boarding galleries in the envelope. The independent paving
    # and damaged boarding slabs below them are part of the wharf model.
    galleries = [ref(i) for i in (0x05BB7E, 0x11CEFD)]
    add("terminal", *_extent(terminals+galleries, -45), -45, 1005)
    single("hangar", 0x12AD22, 1004)
    bunker = [ref(i) for i in (0x0BB445, 0x0BB471, 0x0BB44A)]
    add("recon", *_extent(bunker, 0), 0, 580)
    # The elevator bounds include the full underground shaft. Only the
    # mechanical hatch and its overhead yoke are above the landscaped base.
    single("vault111", 0x0244EC, 776)
    # The northwest truck stop lacks a single shell. Its pump island and
    # opposing curbs define the canopy axis, facing the approach from the NW.
    island = ref(0x035B80)
    a, b = (ref(i) for i in (0x021C6A, 0x021C72))
    add("red_rocket", (a.x+b.x+2*island.center[0])/4, (a.y+b.y+2*island.center[1])/4,
        1990, 1840, island.yaw+90, 1160)
    single("south_rocket", 0x1CBACF, 650)
    single("east_rocket", 0x1E7AE6, 928)
    return rows


def _polar(x, y, a, b, n, angle=0., phase=0.):
    c, s = cos(radians(angle)), sin(radians(angle))
    out = []
    for i in range(n):
        t = tau*i/n + radians(phase)
        u, v = a*cos(t), b*sin(t)
        out.append((x+u*c-v*s, y+u*s+v*c))
    return out


def _rect(x, y, w, d, angle=0.):
    c, s = cos(radians(angle))*.5, sin(radians(angle))*.5
    return [(x+i*w*c-j*d*s, y+j*d*c+i*w*s) for i, j in
            ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def _points(q, z):
    return [(x, y, z) for x, y in q]


def _offset(x, y, u, v, angle):
    c, s = cos(radians(angle)), sin(radians(angle))
    return x+u*c-v*s, y+u*s+v*c


def _shrink(q, k):
    return [(x*k, y*k) for x, y in q]


def _cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def _unit(a, h):
    scale = h/hypot(*a)
    return tuple(v*scale for v in a)


SIDES = (-1, 1)
WINDOWS = {"Brick", "Stone", "Factory", "Tan", "Fluted", "Glass"}


class _Draft:
    def __init__(self, model, site, detailed):
        self.model, self.site, self.detail = model, site, detailed
        self.x, self.y = site["x"], site["y"]
        a = radians(site["yaw"])
        self.c, self.s = cos(a), sin(a)

    def frame(self, width, depth, height):
        self.sx = self.site["w"]/width
        self.sy = self.site["d"]/depth
        self.sz = self.site["top"]/height

    def face(self, mat, vertices, uv=None):
        p = [(self.x+self.c*x*self.sx-self.s*y*self.sy,
              self.y+self.s*x*self.sx+self.c*y*self.sy,
              z*self.sz) for x, y, z in vertices]
        self.model.face(mat, p, uv)

    def plate(self, mat, q, z, reverse=False):
        a = _points(q, z)
        if reverse:
            a.reverse()
        if len(a) <= 4:
            self.face(mat, a)
        else:
            for j in range(2, len(a)):
                self.face(mat, [a[0], a[j-1], a[j]])

    def ring(self, mat, a, za, b, zb, *, indices=None, flip=False):
        """Join corresponding convex-loop edges. At equal heights draw outer first."""
        if indices is None:
            indices = range(len(a))
        for i in indices:
            j = (i+1) % len(a)
            q = [(*a[i], za), (*a[j], za), (*b[j], zb), (*b[i], zb)]
            if flip:
                q.reverse()
            uv = [(0., 1.), (1., 1.), (1., 0.), (0., 0.)] if mat in WINDOWS else None
            self.face(mat, q, uv)

    def solid(self, mat, a, z, top, cap=None, *, b=None, bottom=False):
        if b is None:
            b = a
        self.ring(mat, a, z, b, top)
        self.plate(cap or ("Concrete" if mat in WINDOWS else mat), b, top)
        if bottom:
            self.plate(cap or mat, a, z, True)

    def box(self, mat, x, y, w, d, z, top, cap=None, *, angle=0., bottom=False):
        self.solid(mat, _rect(x, y, w, d, angle), z, top, cap, bottom=bottom)

    def drum(self, mat, x, y, r, z, top, n=8, *, end=None, cap=None, bottom=False, ratio=1.):
        a = _polar(x, y, r, r*ratio, n)
        b = None if end is None else _polar(x, y, end, end*ratio, n)
        self.solid(mat, a, z, top, cap, b=b, bottom=bottom)

    def profile(self, x, y, n, levels):
        """Build one lathe. Each tuple colors the span ending at that level."""
        last, z = None, 0.
        for i, (h, r, mat) in enumerate(levels):
            q = _polar(x, y, r, r, n)
            if i:
                self.ring(mat, last, z, q, h)
            z, last = h, q
        self.plate(mat, q, z)

    def frustum(self, mat, x, y, w, d, z, top, scale, cap=None, *, bottom=False):
        self.solid(mat, _rect(x, y, w, d), z, top, cap, b=_rect(x, y, w*scale, d*scale),
                   bottom=bottom)

    def beam(self, mat, a, b, w, thick=None):
        """Square or rectangular section, including for inclined rafters."""
        d = tuple(y-x for x, y in zip(a, b))
        u = _unit((-d[1], d[0], 0.) if d[0] or d[1] else (1., 0., 0.), w*.5)
        v = _unit(_cross(d, u), (thick or w)*.5)
        def corners(p):
            return [tuple(x+i*y+j*z for x, y, z in zip(p, u, v))
                    for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        q, r = corners(a), corners(b)
        for i in range(4):
            self.face(mat, [q[i-1], q[i], r[i], r[i-1]])
        self.face(mat, q[::-1])
        self.face(mat, r)

    def strip(self, mat, a, b, w, z):
        x, y = a
        u, v = b
        t = .5*w/hypot(u-x, v-y)
        dx, dy = (v-y)*t, (x-u)*t
        self.plate(mat, [(x+dx, y+dy), (u+dx, v+dy), (u-dx, v-dy), (x-dx, y-dy)], z)

    def gable(self, roof, wall, x, y, w, d, z, top, angle=0.):
        a, b, c, e = _points(_rect(x, y, w, d, angle), z)
        south = ((a[0]+b[0])*.5, (a[1]+b[1])*.5, top)
        north = ((c[0]+e[0])*.5, (c[1]+e[1])*.5, top)
        self.face(wall, [a, b, south])
        self.face(wall, [c, e, north])
        self.face(roof, [b, c, north, south])
        self.face(roof, [e, a, south, north])
        self.face(roof, [e, c, b, a])

    def door(self, x, y, w, z, top, mat="Asphalt", angle=0.):
        """Recessed arch, front facing local minus Y."""
        r = w*.5
        left = _offset(x, y, -r, 0., angle)
        right = _offset(x, y, r, 0., angle)
        h = top-r
        self.face(mat, [(*left, z), (*right, z), (*right, h), (*left, h)])
        prev = (*right, h)
        for j in range(1, 6):
            a = j*pi/5.
            q = (*_offset(x, y, r*cos(a), 0., angle), h+r*sin(a))
            self.face(mat, [(x, y, h), prev, q])
            prev = q

    def portico(self, x, y, width, depth, z, top, count, color="White"):
        """Entry steps and a shallow entablature, south-facing."""
        height = top-z
        if self.detail:
            for i in range(3):
                self.box("Paving", x, y, width-i*width*.028, depth*(1.-.12*i),
                         z+i*height*.047, z+(i+1)*height*.047)
            r = width/(count*5.)
            for j in range(count):
                cx = x + width*.84*(j/(count-1)-.5)
                self.drum(color, cx, y, r, z+.14*height, top-.108*height, 6, end=r*.83)
                self.box("Concrete", cx, y, 2.58*r, 2.58*r, top-.174*height, top-.101*height)
        else:
            self.box("Concrete", x, y, width, depth, z, z+.16*height)
            for i in (-.39,0,.39):
                self.box(color, x+width*i, y, width*.095, depth*.54, z+.14*height, top-.10*height)
        self.box(color, x, y, width, depth*.87, top-.115*height, top, bottom=True)


def _stadium(m):
    m.frame(8834, 9892, 2774)
    # Leave a strip for the small street-facing shops and service awnings.
    outer = [(-3950, -2850), (-1660, -4540), (3010, -2840), (3970, -1990),
             (3970, 4760), (-2180, 4760), (-3950, 3110)]
    m.solid("Dirt", outer, 0, 68, "Scrub")
    # The playing field rises in stepped terraces on three sides. The fourth
    # becomes a deep painted wall with a canted score panel and amber cap.
    seat_edges = (0, 1, 2, 3, 5, 6)
    for i,p in enumerate(outer):
        q = outer[(i+1)%len(outer)]
        count = max(1,round(hypot(q[0]-p[0],q[1]-p[1])/1040)) if m.detail else 1
        for j in range(count):
            a,b = [(p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1])) for t in (j/count,(j+1)/count)]
            m.face("Brick",[(*a,68),(*b,68),(*b,790),(*a,790)])
    m.ring("Paving", outer, 790, _shrink(outer, .945), 790)
    levels = ([(.60, 70), (.60, 165), (.68, 165), (.68, 315), (.76, 315),
               (.76, 465), (.84, 465), (.84, 615), (.91, 615), (.91, 790), (.945, 790)]
              if m.detail else [(.60, 70), (.60, 160), (.945, 790)])
    for i, ((a, z), (b, h)) in enumerate(zip(levels, levels[1:])):
        mat = "Patina" if a == b or i in (3,7) else "Green"
        m.ring(mat, _shrink(outer, a), z, _shrink(outer, b), h, indices=seat_edges, flip=True)
    m.solid("Green", [(-2230, 2870), (3850, 2870), (3850, 4610), (-2230, 4610)],
            68, 1490, "Patina", b=[(-2230, 3170), (3850, 3170), (3850, 4610), (-2230, 4610)])
    m.box("Gold", 820, 3230, 6240, 235, 1480, 1565)
    # Dirt around the infield, inset turf, painted foul lines and home plate.
    home = (-1060, -1640)
    diamond = [home, (330, -910), (-400, 480), (-1790, -250)]
    origin = (-730, -580)
    def scaled(k):
        return [(origin[0]+(x-origin[0])*k, origin[1]+(y-origin[1])*k) for x, y in diamond]
    n = 12 if m.detail else 6
    grass = [home] + [_offset(*home, 3110, 0, 27.7+i*90./n) for i in range(n+1)]
    m.plate("Green", grass, 72)
    m.plate("Dirt", scaled(1.29), 75)
    m.plate("Green", scaled(.76), 83)
    for i, p in enumerate(diamond):
        m.strip("White", diamond[i-1], p, 30, 92)
        m.plate("White", _rect(*p, 114, 114, 27.7), 97)
    m.plate("Dirt", _polar(*origin, 178, 178, 8), 96)
    for end in ((-2820, 1710), (2730, 350)):
        m.strip("White", home, end, 27, 90)
    # The southwest approach has a deep gate. The upper press gallery is
    # offset to the west, away from the south-facing scoreboard.
    m.box("Brick", -2860, -3800, 2760, 718, 65, 1210, "Steel", angle=-32)
    m.box("Patina", -2860, -3800, 2910, 840, 1210, 1320, angle=-32)
    m.box("Rust", -3093, -4173, 1400, 90, 0, 940, angle=-32)
    if m.detail:
        # Recessed double doors and steel diagonal straps, facing the approach.
        for s in SIDES:
            a,b = [_offset(-3093,-4173,327*s+t*304,-56,-32) for t in SIDES]
            m.face("Steel", [(*a,16),(*b,16),(*b,848),(*a,848)])
            p,q = [_offset(-3093,-4173,t*s,-62,-32) for t in (606,60)]
            m.beam("Rust", (*p,55), (*q,809), 72,38)
        m.box("Gold", *_offset(-3093,-4173,0,-64,-32), 1490,86,884,982,angle=-32)
    m.box("Factory", -3490, -840, 1030, 2970, 700, 1740, "Rust")
    m.box("Glass", -3370, -840, 1160, 3140, 1740, 1980)
    m.box("Steel", -3340, -840, 1340, 3290, 1980, 2070)
    # Southern frontage follows the 20-degree awning row beside the main gate.
    # Keep the storefronts independent so the brickwork retains its small bays.
    frontage = [(-966+i*849, -4453+i*309, 20, 872, 436) for i in range(5)]
    if m.detail:
        frontage += [(-4117, -1830+i*1136, -90, 1105, 366) for i in range(4)]
        frontage += [(4135, -1126+i*1350, 90, 1313, 368) for i in range(3)]
    for i,(x,y,a,w,d) in enumerate(frontage):
        h = (541,687,615,484,633)[i%5]
        m.box("Brick",x,y,w,d,0,h,"Paving",angle=a)
        if m.detail:
            m.box("Concrete",x,y,w+25,d+24,h-45,h+12,"Steel",angle=a)
            px,py = _offset(x,y,0,-d/2-25,a)
            m.box(("Patina","Rust","Green")[i%3],px,py,w*.84,129,277,325,angle=a,bottom=True)
            for c in (-.235,.07,.307):
                half = w*(.137 if c<0 else .089)
                p,q = [_offset(x,y,c*w+t*half,-d/2-5,a) for t in SIDES]
                m.face("Steel" if c>0 else "Wood",
                       [(*p,19), (*q,19), (*q,276), (*p,276)])

    # A box of rusting iron carries the dark painted display. The chipped
    # lapped panels below follow the actual slope of the retaining wall.
    m.box("Rust", -160, 3050, 2610, 288, 1340, 2015)
    m.face("Green", [(-1410,2901,1415), (1090,2901,1415),
                     (1090,2901,1976), (-1410,2901,1976)])
    m.box("Steel", -160, 3050, 2720, 355, 2015, 2090)
    if m.detail:
        for i in range(5):
            x = -1390+i*615
            m.box("Rust",x,3214,63,72,1471,2022)
            m.beam("Steel" if i==3 else "Rust",(x,3217,1987),(x,3865,1499),69)
        m.box("Rust", -160,3838, 2662,142, 1485,1546)
        def panel(mat,z,h,a,b,offset):
            def point(u,v):
                return (u,2870+300*(v-68)/1422-offset,v)
            m.face(mat,[point(a,z),point(b,z),point(b,h),point(a,h)])
        for i in range(10):
            x = -2215+607*i
            panel("Patina" if i in (0,3,5,8,9) else "Green",169,1122,x,x+585,23)
            panel("Rust" if i in (2,6) else "Patina",1141,1457,x,x+579,24)
            if i%3!=1:
                panel("Rust",532+i*31,628+i*31,x+98,x+364,37)
        for i in range(8):
            for j in range(2):
                x = -1230+i*303
                m.face("Gold" if (i+j)%3 else "White",
                       [(x-80, 2891, 1600+180*j), (x+80, 2891, 1600+180*j),
                        (x+80, 2891, 1690+180*j), (x-80, 2891, 1690+180*j)])
        for i in range(11):
            x = -2226+606*i
            m.beam("Rust" if i%3==0 else "Green",(x,2833,70),(x,3133,1490),56)
        for i in seat_edges:
            j = (i+1) % len(outer)
            x, y = [(a+b)*.5 for a, b in zip(outer[i], outer[j])]
            m.beam("Concrete", (x*.58, y*.58, 185), (x*.917, y*.917, 858), 160, 96)
        for x, y, turn in ((430, -2010, 27.7), (-2190, -680, -62.3)):
            m.box("Wood", x, y, 1120, 290, 70, 175, angle=turn)
            for u in (-462, 462):
                p = _offset(x, y, u, 0, turn)
                m.box("Steel", *p, 48, 48, 173, 428, angle=turn)
            m.box("Patina", x, y, 1260, 400, 418, 465, angle=turn, bottom=True)
    for x, y, yaw, top in [(-3010, 2370, 90, 2762), (1277, -3406, 200, 2298),
                           (1811, 4645, 0, 2278), (-1785, 4463, 22, 2774),
                           (3223, -2483, -115, 2746), (3652, 2348, -90, 2278)]:
        if not m.detail:
            m.box("Steel", x, y, 117, 117, 370, top-240)
            m.box("White", x, y, 992, 173, top-302, top, angle=yaw)
            continue
        for s in SIDES:
            a, b = _offset(x, y, 295*s, 0, yaw)
            m.box("Steel", a, b, 73, 74, 365, top-250, angle=yaw)
            q = _offset(x, y, -295*s, 0, yaw)
            m.beam("Rust", (a, b, top-1035), (*q, top-354), 49)
        m.box("Steel", x, y, 1110, 165, top-402, top, angle=yaw, bottom=True)
        for i in range(5):
            for j in range(2):
                if top == 2298 and i in (2, 3):
                    continue
                u = (i-2)*208
                a, b = [_offset(x, y, u+dx, -91, yaw) for dx in (-83, 83)]
                h = top-357+j*174
                m.face("White" if (i+j)%4 else "Gold",
                       [(*a, h), (*b, h), (*b, h+135), (*a, h+135)])


def _downs(m):
    m.frame(5150, 6723, 857)
    def oval(r):
        pieces = 12 if m.detail else 6
        return [(611+r*cos(t), side*1360+r*sin(t))
                for side, phase in ((1, 0), (-1, pi))
                for t in (phase+j*pi/pieces for j in range(pieces+1))]
    outer, inner = oval(1947), oval(1370)
    m.solid("Dirt", outer, 0, 54, "Dirt")
    m.plate("Scrub", inner, 59)
    m.ring("Green", oval(1350), 59, oval(1260), 94)
    m.ring("Green", oval(1260), 94, oval(1210), 59)
    m.ring("White", oval(1895), 63, oval(1850), 63)
    m.ring("Paving", oval(1440), 65, inner, 65)
    # Weathered grandstand beyond the western straight, with a missing bay.
    m.box("Paving", -1860, 1130, 1390, 2390, 0, 45)
    m.box("Brick", -2122, 1140, 825, 2130, 0, 315)
    if m.detail:
        for i in range(4):
            m.box("Red" if i&1 else "Wood", -1850-183*i, 1140, 181, 2020, 307, 365+i*82)
        for i in range(6):
            y = 169+i*384
            m.box("Rust", -2480, y, 43, 43, 283, 785)
            m.beam("Steel", (-2480, y, 717), (-1570, y, 828), 29, 54)
            if i not in (1, 5):
                m.beam("Patina", (-2520, y+164, 738), (-1540, y+164, 830), 345, 42)
        m.box("Steel", -2380, 990, 240, 1660, 696, 857)
        for q in (inner, outer):
            for i, p in enumerate(q):
                m.beam("White", (*q[i-1], 126), (*p, 126), 22, 30)
                if i%2 == 0:
                    m.box("Rust", *p, 29, 29, 49, 135)
    else:
        m.box("Wood", -2315, 1120, 412, 1970, 315, 680)
        m.box("Patina", -2100, 1150, 900, 2140, 716, 857)
        for x in (-2470, -1800):
            m.box("Steel", x, 1100, 78, 1600, 308, 758)
    for i in range(6 if m.detail else 2):
        x = -1300+i*(111 if m.detail else 555)
        m.box("Steel", x, -310, 25, 86, 50, 312)
    m.box("Red", -1020, -310, 623, 126, 303, 389)


def _fort(m):
    m.frame(6616, 6300, 2518)
    # Pentagon with the measured southern wall at the bottom of the page.
    def ring(r):
        return _polar(0, -324, r, r, 5, phase=-126)
    outer, inner = ring(3450), ring(2050)
    m.solid("Concrete", outer, 0, 102, "Scrub")
    edge = ring(3140)
    inner_top = ring(2220)
    for i in range(5):
        j = (i+1)%5
        def between(q, u):
            a, b = q[i], q[j]
            return (a[0]+u*(b[0]-a[0]), a[1]+u*(b[1]-a[1]))
        sections = [(0., 1.)]
        if i == 0:
            sections = [(0., .405), (.595, 1.)]
        elif i == 3:
            sections = [(0., .22), (.22, .34), (.64, .76), (.76, 1.)]
        for lo, hi in sections:
            a = [between(q, f) for q, f in ((outer, lo), (outer, hi), (inner, hi), (inner, lo))]
            b = [between(q, f) for q, f in ((edge, lo), (edge, hi), (inner_top, hi), (inner_top, lo))]
            h = 681 if i != 3 or lo == 0. or hi == 1. else 335
            m.solid("Concrete", a, 90, h, "Scrub", b=b)
            if m.detail:
                p, q = b[:2]
                m.beam("Paving", (*p, h+40), (*q, h+40), 118, 120)
                k = max(1, round((hi-lo)*9))
                for t in range(k):
                    f = (t+.5)/k
                    x, y = [u+(v-u)*f for u, v in zip(p, q)]
                    m.box("Concrete", x, y, 213, 151, h+63, h+206, angle=i*72)
    m.box("Concrete", 0, -2470, 907, 814, 515, 726, "Scrub", bottom=True)
    m.box("Steel", 0, -2850, 958, 122, 547, 747)
    if m.detail:
        for i in range(5):
            x, y = edge[i]
            m.drum("Paving", x, y, 179, 530, 802, 8)
            m.drum("Steel", x, y, 148, 800, 925, 8)
            a = radians(-126+i*72)
            m.beam("Asphalt", (x, y, 897), (x+280*cos(a), y+280*sin(a), 989), 82)
        for x, y, w, d, angle in [(-1170, -207, 490, 1430, 12),
                                  (1205, -136, 485, 1330, -18),
                                  (-228, 770, 1160, 414, 0)]:
            m.box("Brick", x, y, w, d, 96, 523, angle=angle)
            m.gable("Rust", "Wood", x, y, w+44, d+43, 523, 723, angle)
        for i in range(8):
            m.box("Paving", -2080+125*(i%3), 680+118*i, 271, 282, 66,
                  185+(i*83)%146, angle=17*i)
    # Tripod radio aerial at the surveyed clearing, slightly east of center.
    m.box("Steel", 144, -248, 381, 396, 100, 310)
    if m.detail:
        a, b = _polar(144, -248, 188, 188, 3), _polar(144, -248, 52, 52, 3)
        for i in range(3):
            m.beam("Steel", (*a[i], 290), (*b[i], 2250), 42)
        prev = a
        for i in range(6):
            low, high = 290+320*i, 610+320*i
            q = _polar(144, -248, 166-i*22, 166-i*22, 3)
            for j in range(3):
                m.beam("Red" if i&1 else "White", (*prev[j-1], low), (*q[j], high), 26)
            prev = q
    else:
        m.frustum("Rust", 144, -248, 246, 246, 290, 2230, .31)
    m.drum("Red", 144, -248, 61, 2200, 2518, 5, end=31)


def _capitol(m):
    m.frame(3662, 1382, 2442)
    # Side wings step down away from the central lantern. The footprint's
    # rear offset places the dome at the measured CapitolDome pivot.
    for s in SIDES:
        x = s*1398
        m.box("Stone", x, 5, 834, 1128, 0, 875, "Patina")
        m.box("White", x, 5, 862, 1162, 862, 936, "Patina")
        if m.detail:
            for i in SIDES:
                m.box("Paving", x+i*339, -568, 69, 70, 36, 873)
            m.box("Patina", x, 12, 618, 829, 937, 972)
            m.box("Rust", x+s*182, 265, 128, 136, 962, 1142)
    m.box("Brick", 0, 66, 1986, 1168, 0, 1133)
    m.box("Paving", 0, 76, 2076, 1199, 1097, 1210, "Patina")
    m.box("Tan", 0, 128, 905, 887, 1205, 1415, "White")
    m.box("White", 0, 128, 966, 962, 1402, 1470, "Steel")
    m.portico(0, -528, 1152, 312, 0, 1085, 6)
    m.gable("Patina", "White", 0, -519, 1232, 336, 1085, 1336)
    if m.detail:
        m.face("Concrete", [(-410, -690, 1126), (410, -690, 1126), (0, -690, 1292)])
        for x in (-836,-657,657,836):
            m.door(x, -525, 106, 64, 418)
        for s in SIDES:
            m.box("White", s*936, -521, 110, 63, 0, 1111)
            m.box("Paving", s*1399, -550, 855, 70, 498, 558)
        # Eight dark ribs over faceted gold with a weathered copper collar.
        m.profile(0, 128, 16, [(1460, 420, None), (1550, 397, "White"),
            (1600, 369, "Patina"), (1722, 354, "Gold"), (1852, 317, "Gold"),
            (1958, 242, "Gold"), (2021, 151, "Gold"), (2044, 93, "Patina"),
            (2096, 111, "Gold")])
        for i in range(8):
            x, y = cos(i*pi/4), sin(i*pi/4)
            arc = [(x*r, 128+y*r, z) for z, r in [(1590,374), (1722,360),
                                                  (1852,323), (1958,248), (2026,148)]]
            for a, b in zip(arc, arc[1:]):
                m.beam("Patina", a, b, 17)
        for x, y in _polar(0, 128, 84, 84, 6):
            m.box("White", x, y, 26, 26, 2096, 2249)
        m.drum("Gold", 0, 128, 120, 2239, 2336, end=36, bottom=True)
        m.drum("Patina", 0, 128, 24, 2332, 2442, 6, end=9)
    else:
        m.profile(0, 128, 10, [(1460, 410, None), (1600, 368, "Patina"),
            (1830, 332, "Gold"), (1990, 221, "Gold"), (2056, 108, "Gold"),
            (2240, 102, "White"), (2442, 17, "Gold")])


def _institute(m):
    m.frame(7483, 6566, 1817)
    # The dome is centered on the northern transverse hall. Two long wings
    # descend the court. Gaps replace collapsed bays with open columns.
    y = 2088
    m.box("Stone", 0, y, 5630, 975, 0, 978, "Concrete")
    m.box("White", 0, y, 5610, 1056, 966, 1082, "Paving")
    for s in SIDES:
        m.box("Tan", s*2830, 1276, 1415, 2380, 0, 1148)
        m.box("Concrete", s*2830, 1276, 1460, 2410, 1139, 1241, "Patina")
        m.box("Stone", s*2601, -2074, 1496, 2378, 0, 1111)
        m.box("White", s*2601, -2094, 1546, 2378, 1098, 1209, "Patina")
        m.box("Paving", s*2790, -440, 1363, 1080, 0, 174)
        m.box("Stone", s*3234, -440, 474, 1100, 170, 819)
        if m.detail:
            for j in range(4):
                x = s*(2250+(j&1)*250)
                m.box("White", x, 12-j*236, 123, 111, 154, 1016-(j*167)%487)
            for yy in (-2905, -1937, 1250):
                m.box("Paving", s*2590, yy, 686, 566, 1209, 1360, "Patina")
            for i in range(5):
                m.box("Concrete", s*(2640+i*228), 148+i*133, 286, 844, 0, 80+i*134)
            for j in range(3):
                m.box("Concrete", s*(1850-115*j), -2224, 138, 1260, 0, 225-j*61)
            m.box("Paving", s*3480, -2475, 360, 1090, 0, 618)
    m.box("White", 0, y, 1820, 1850, 0, 1040)
    m.box("Paving", 0, y, 1880, 1920, 1023, 1148, "White")
    m.portico(0, 1000, 1760, 620, 0, 947, 8, "Concrete")
    m.gable("Paving", "White", 0, 1030, 1824, 526, 947, 1137)
    if m.detail:
        m.face("Concrete", [(-619, 761, 987), (619, 761, 987), (0, 761, 1106)])
        for i in range(3):
            m.box("Concrete", 0, 460+105*i, 1530, 140, 0, 33+28*i)
        for x in (-422, 0, 422):
            m.door(x, 1152, 223, 158, 628)
        m.profile(0, y, 16, [(1142, 826, None), (1270, 808, "Concrete"),
            (1308, 820, "Patina"), (1396, 780, "White"), (1571, 686, "Concrete"),
            (1709, 513, "Concrete"), (1780, 273, "White"), (1817, 112, "Patina")])
        for i in range(12):
            a = i*pi/6
            x, yy = cos(a), sin(a)
            m.beam("White", (804*x, y+804*yy, 1162), (796*x, y+796*yy, 1303), 51)
        for i in range(8):
            m.box("Rust" if i%3 else "Paving", -1850+508*i, 1900, 254, 141,
                  1075, 1236+(i*137)%86, angle=(i%3-1)*11)
    else:
        m.profile(0, y, 10, [(1142, 826, None), (1320, 814, "Patina"),
                            (1610, 670, "Concrete"), (1817, 131, "White")])


def _pond(m):
    m.frame(2719, 3801, 410)
    n = 35 if m.detail else 16
    def edge(r):
        points = []
        for j in range(n):
            a = tau*j/n
            k = (.884+.081*cos(3*a-.48)+.041*sin(5*a+.21)+.038*cos(7*a-.8))*r
            points.append((1320*k*cos(a)-135*k*sin(a), 1810*k*sin(a)))
        return points
    outer, water = edge(1.), edge(.93)
    m.ring("Dirt", outer, 0, outer, 58)
    m.ring("Paving", outer, 58, water, 48)
    for i in range(n):
        m.face("Water", [(0.,0.,48), (*water[i-1],48), (*water[i],48)])
    # A little weathered shelter along the western shoreline.
    m.box("Wood", -832, 234, 724, 471, 0, 109)
    m.gable("Patina", "Wood", -832, 234, 510, 756, 334, 410, 90)
    for x in (-1125,-543):
        for y in (43,425):
            m.box("Wood", x, y, 48, 48, 92, 344)
    if m.detail:
        for i in range(8):
            m.box("Wood", -447+39*i, 235, 35, 178, 42, 101)
        for i in range(13):
            a = 1.35+i*2.77
            x, y = cos(a)*728, sin(a)*1170
            for j in (0,1):
                m.strip("White", (x-86+j*29, y+32*j),
                        (x+65-j*30, y+32*j+6), 11, 55)
        for i in (2, 3, 5, 7, 9, 10, 15, 20, 21, 27, 30, 31):
            x, y = water[i]
            m.drum("Concrete", x, y, 80, 39, 112+(i%3)*25, 5, end=46)
            for j in (-1,0,1):
                m.beam("Scrub" if j else "Gold", (x-59+j*30, y+56, 38),
                       (x-49+j*52, y+68, 155+(i*47+j*19)%134), 24)


def _gazebo(m):
    m.frame(592, 714, 646)
    m.drum("Concrete", 0, 36, 284, 0, 91, cap="Paving")
    m.drum("White", 0, 36, 266, 91, 114, cap="Wood")
    pts = _polar(0, 36, 220, 220, 8, phase=22.5)
    for i, (x, y) in enumerate(pts):
        m.box("White", x, y, 32, 32, 110, 394)
        if m.detail:
            m.box("Paving", x, y, 53, 53, 107, 183)
            m.box("Concrete", x, y, 49, 49, 344, 395)
            if i != 6:
                m.beam("White", (*pts[i-1], 218), (x, y, 218), 20)
                for u in (.25, .5, .75):
                    a, b = pts[i-1]
                    m.box("White", x+u*(a-x), y+u*(b-y), 12, 12, 114, 218)
    m.drum("White", 0, 36, 273, 378, 404, bottom=True)
    m.profile(0, 36, 8, [(404, 289, None), (435, 281, "Patina"), (556, 67, "Patina"),
                         (576, 53, "Gold"), (618, 44, "Concrete"), (646, 9, "Gold")])
    for i in range(4 if m.detail else 1):
        m.box("Paving", 0, -330+35*i, 183, 45 if m.detail else 51, 0, 29+27*i)
    if not m.detail:
        m.box("Concrete", 0, -278, 183, 98, 0, 83)


def _obelisk(m):
    m.frame(524, 512, 3264)
    m.box("Concrete", 0, 0, 524, 512, 0, 82)
    m.box("Paving", 0, 0, 473, 468, 81, 177)
    m.box("White", 0, 0, 429, 417, 169, 224)
    m.frustum("Concrete", 0, 0, 368, 368, 222, 2992, .573)
    m.frustum("White", 0, 0, 214, 214, 2989, 3264, .045)
    if m.detail:
        for i in range(4):
            a = i*90.
            for offset in (-67, 0, 67):
                x, y = _offset(0, 0, offset, -176, a)
                m.box("Gold", x, y, 40, 24, 571, 618, angle=a)
        for level in (353, 427, 645, 1200, 1745, 2290, 2835, 2975):
            w = 376-(level-222)*.05673
            m.box("Paving", 0, 0, w, w, level, level+17)
        for j in range(4):
            angle = j*90
            x, y = _offset(0, 0, 0, -112, angle)
            m.box("Asphalt", x, y, 65, 16, 2774, 2820, angle=angle)
            x, y = _offset(0, 0, 0, -184, angle)
            m.box("Paving", x, y, 134, 35, 224, 553, angle=angle)
            x, y = _offset(0, 0, 0, -202, angle)
            m.door(x, y, 98, 223, 512, angle=angle)
        for i in range(4):
            for s in SIDES:
                x = 239*s
                y = -201+134*i
                for a, b in ((x, y), (y, x)):
                    m.box("Paving", a, b, 29, 29, 81, 163)
                    m.drum("Gold", a, b, 17, 158, 182, 5, end=8)


def _market(m):
    m.frame(1340, 1572, 795)
    # Open market hall with exposed timbers and a collapsed northwest bay.
    m.box("Paving", 0, 0, 1320, 1550, 0, 64)
    m.box("Brick", -510, 0, 232, 1356, 62, 570)
    m.box("Brick", 0, 690, 1098, 145, 60, 608)
    for s in SIDES:
        for i in range(5):
            m.box("Wood", s*504, -664+321*i, 80, 82, 64, 599)
    if not m.detail:
        m.gable("Rust", "Brick", 0, 0, 1225, 1438, 595, 795)
        return
    for i in range(5):
        y = -664+321*i
        for s in SIDES:
            m.beam("Wood", (0, y, 757), (s*600, y, 569), 47, 51)
            if i != 4 and not (s == -1 and i == 2):
                m.beam("Patina" if i%2 else "Rust", (0, y+156, 782),
                       (s*652, y+156, 595), 309, 25)
        m.beam("Wood", (-513, y, 563), (513, y, 563), 57)
    m.box("Rust", 0, 0, 91, 1499, 746, 795)
    for x in (-252, 294):
        for y in (-450, -24, 402):
            m.box("Wood", x, y, 273, 249, 64, 223)
            m.box("Red", x, y, 285, 265, 219, 243)
            for i in SIDES:
                m.box("Wood", x+78*i, y-8, 75, 117, 240, 302)
            m.box("Gold", x, y+71, 255, 32, 241, 279)


def _belfry(m, x, y, width, z, peak, copper, spire=.55):
    h = peak-z
    r = width*.5
    lead = z+(1.-spire)*h
    m.box("White", x, y, width, width, z, z+.09*h)
    m.drum("Concrete", x, y, .91*r, z+.087*h, lead, 8 if m.detail else 6)
    m.drum("White", x, y, 1.07*r, lead-.022*h, lead+.025*h, 8, end=r)
    cap = "Patina" if copper else "Paving"
    m.drum(cap, x, y, 1.1*r, lead+.021*h, peak-.055*h, 8, end=.085*r)
    if m.detail:
        for i in range(8):
            a = 45*i+22.5
            cx, cy = _offset(x, y, 0, -.856*r, a)
            m.box("Asphalt", cx, cy, .35*r, .058*r, z+.138*h, lead-.061*h, angle=a)
            a -= 22.5
            cx, cy = _offset(x, y, 0, -.90*r, a)
            m.box("White", cx, cy, .137*r, .114*r, z+.074*h, lead, angle=a)
        m.drum("Gold", x, y, .18*r, peak-.069*h, peak, 6, end=.05*r)
    else:
        m.box("Gold", x, y, .155*r, .155*r, peak-.07*h, peak)


def _rose(m, x, y, z, r):
    """South-facing oculus. The annular frame and spokes cast separate colors."""
    def points(rad, dy):
        return [(a, y+dy, b) for a, b in _polar(x, z, rad, rad, 12)]
    edge, inset = points(r, 0.), points(r*.77, -1.)
    for i in range(12):
        m.face("White", [edge[i-1], edge[i], inset[i], inset[i-1]])
        m.face("Asphalt" if i%2 else "Patina", [(x,y-1.,z), inset[i-1], inset[i]])
    for a, b in _polar(x, z, r*.8, r*.8, 6):
        m.beam("Gold", (x, y-4, z), (a, y-4, b), r*.09)


def _old_north(m):
    m.frame(788, 2177, 2560)
    m.box("Paving", 0, 147, 762, 1830, 0, 88)
    m.box("Brick", 0, 148, 726, 1806, 88, 968)
    m.box("White", 0, 146, 753, 1840, 927, 991)
    m.gable("Paving", "Red", 0, 145, 783, 1883, 991, 1302)
    m.box("Brick", 0, -802, 425, 470, 0, 1405)
    m.box("Concrete", 0, -802, 453, 489, 1244, 1326)
    m.box("Paving", 0, -802, 408, 421, 1395, 1540)
    _belfry(m, 0, -802, 358, 1538, 2560, False, .58)
    if not m.detail:
        return
    for s in SIDES:
        for i in range(6):
            y = -584+285*i
            m.box("Rust", s*362, y, 43, 66, 88, 952)
            m.door(s*365, y+123, 105, 232, 792, angle=s*90)
        m.box("White", s*162, -1035, 50, 58, 0, 595)
        m.box("White", s*217, -784, 36, 450, 1299, 1339)
    m.box("White", 0, -1048, 417, 66, 522, 576)
    m.gable("Paving", "White", 0, -1045, 447, 78, 576, 735)
    m.door(0, -1040, 198, 0, 471, "Wood")
    _rose(m, 0, -1045, 1070, 142)
    m.box("Patina", 0, 122, 36, 1906, 1285, 1328)


def _trinity(m):
    m.frame(1702, 2366, 2353)
    m.box("Brick", 0, 0, 839, 2130, 0, 913)
    m.gable("Red", "Rust", 0, 0, 943, 2190, 910, 1246)
    m.box("Brick", 0, 276, 1396, 809, 0, 870)
    m.gable("Red", "Concrete", 0, 276, 857, 1447, 868, 1258, 90)
    m.box("Stone", 0, 284, 808, 808, 782, 1673)
    m.box("Concrete", 0, 284, 850, 850, 1566, 1652)
    m.frustum("Red", 0, 284, 883, 883, 1651, 2238, .124)
    m.drum("Gold", 0, 284, 52, 2237, 2353, 6, end=18)
    for s in SIDES:
        x = s*639
        m.box("Brick", x, -725, 357, 352, 0, 1198)
        m.box("White", x, -725, 381, 391, 1163, 1223)
        m.drum("Red", x, -725, 208, 1222, 1646, 8, end=24)
        m.box("Brick", x, -968, 331, 231, 0, 533)
        m.box("Concrete", x, -957, 351, 302, 521, 571, "Rust")
        if m.detail:
            for y in (-59, 587):
                m.drum("Paving", s*328, y, 88, 1580, 1836)
                m.drum("Rust", s*328, y, 104, 1830, 2040, end=17)
            for j in (-1, 0, 1):
                m.door(x+j*97, -908, 69, 794, 1123)
                m.door(s*490, j*96-701, 76, 756, 1101, angle=-s*90)
            for j in range(4):
                m.box("Concrete", s*419, 825+105*j, 42, 64, 8, 904)
    m.box("Concrete", 0, -1074, 948, 171, 0, 606, "Paving")
    m.gable("Rust", "Concrete", 0, -1073, 925, 168, 607, 898)
    if m.detail:
        for j in range(-2,3):
            m.door(j*176, -1162, 133, 14, 523)
        _rose(m, 0, -1160, 737, 99)
        for i in range(4):
            a = i*90
            for j in (-1,0,1):
                x, y = _offset(0, 284, j*211, -409, a)
                m.door(x, y, 142, 1299, 1529, angle=a)
            m.box("White", 0, 284, 853-i*15, 853-i*15, 1180+i*23, 1200+i*23)


def _meeting_hall(m):
    public = m.site["key"] == "faneuil"
    w, d, h = (1234,1810,1860) if public else (960,2464,2270)
    m.frame(w,d,h)
    m.box("Paving", 0, 0, .983*w, .965*d, 0, .078*h)
    m.box("Brick", 0, 0, .931*w, .938*d, .071*h, .523*h)
    m.box("White", 0, 0, .97*w, .966*d, .499*h, .543*h)
    m.gable("Patina" if public else "Paving", "Brick", 0, 0, w, .982*d, .54*h, .712*h)
    # Faneuil's lantern is over the east end. The old council house has a
    # taller stepped copper spire, twin chimneys and a projecting balcony.
    y = -.335*d
    r = 161 if public else 148
    m.box("White", 0, y, r*2, r*2, .568*h, .76*h)
    if public:
        m.drum("White", 0, y, r, .744*h, .904*h, 8)
        m.profile(0, y, 8, [(.90*h, r*1.26, None), (.937*h, r, "Patina"),
                            (.97*h, .46*r, "Patina"), (h, .1*r, "Gold")])
        if m.detail:
            for j in range(8):
                a = j*45+22.5
                x1,y1 = _offset(0, y, 0, -.935*r, a)
                m.box("Asphalt", x1, y1, .46*r, 18, .79*h, .89*h, angle=a)
    else:
        _belfry(m, 0, y, 293, .729*h, h, True, .39)
        for s in SIDES:
            m.box("Red", s*306, .32*d, 117, 174, .521*h, .792*h)
            m.box("White", s*306, .32*d, 137, 203, .785*h, .821*h)
    if not m.detail:
        return
    for s in SIDES:
        for j in range(7):
            p = (j-3)*.126*d
            m.door(s*.469*w, p, .091*d, .075*h, .279*h, angle=s*90)
            m.box("Concrete", s*.469*w, p+.059*d, 39, 42, .075*h, .515*h)
        m.box("White", 0, s*.463*d, .942*w, 76, .282*h, .31*h)
        for j in (-1, 0, 1):
            m.door(.31*w*j, s*.471*d, .18*w, .077*h, .27*h,
                   mat="Wood", angle=180 if s==1 else 0)
    m.box("Paving", 0, 0, w*.989, .967*d, .281*h, .298*h)
    _rose(m, 0, -.495*d, h*.598, .074*w)
    if public:
        for i in range(-2,3):
            x = i*222
            m.box("White", x, d*.434, 53, 75, .477*h, .549*h)
            m.box("White", x, -d*.434, 53, 75, .477*h, .549*h)
    else:
        for j in range(7):
            m.box("White", (j-3)*98, -1220, 19, 19, .304*h, .366*h)
        m.box("White", 0, -1216, 637, 31, .357*h, .371*h)


def _clock(m, turn):
    """Raised bronze bezel, dark dial and four-sided cream minute marks."""
    def p(x, z, depth):
        return (*_offset(0, 112, x, -depth, turn), 3234+z)

    n = 20 if m.detail else 8
    points = _polar(0, 0, 1, 1, n)
    for i, (x, z) in enumerate(points):
        u, v = points[i-1]
        # Sample the shadowed recess of the limestone bay for the dial.
        m.face("Stone", [p(0,0,287), p(u*192,v*192,287), p(x*192,z*192,287)],
               [(.61,.49), (.61+.152*u,.49-.21*v), (.61+.152*x,.49-.21*z)])
        if m.detail:
            m.face("Gold", [p(u*225,v*225,282), p(x*225,z*225,282),
                            p(x*190,z*190,296), p(u*190,v*190,296)])

    def mark(a, lo, hi, width, depth):
        q = [_offset(0, 0, u, v, a) for u, v in (
            (lo,-width), (hi,-width), (hi,width), (lo,width))]
        m.face("White", [p(x,z,depth) for x,z in q])

    if m.detail:
        for j in range(12):
            big = j%3 == 0
            mark(j*30, 129 if big else 147, 177, 11 if big else 7, 292)
    mark(151, -18, 106, 12, 296)
    mark(36, -32, 144, 9, 299)
    if m.detail:
        m.face("Gold", [p(x,z,303) for x,z in _polar(0,0,24,24,4)])


def _custom_house(m):
    m.frame(1814,2038,4304)
    # The upper storeys retain the common kit pivot, 112 units north of the
    # plan center. The lower colonnade overlooks the southern stair.
    m.box("Paving", 0, 101, 1798, 1712, 0, 144)
    m.box("Stone", 0, 112, 1684, 1468, 134, 566)
    m.box("Concrete", 0, 112, 1768, 1552, 555, 615)
    m.frustum("Paving", 0, 112, 1790, 1574, 614, 822, .56)
    m.portico(0, -801, 1200, 414, 0, 610, 6, "Concrete")
    m.gable("Paving", "Concrete", 0, -792, 1250, 436, 610, 823)
    if m.detail:
        m.face("Paving", [(-490,-1013,636), (490,-1013,636), (0,-1013,795)])
        m.box("White", 0, -973, 1242, 80, 592, 615)
        for x in (-325,0,325):
            m.door(x,-625,189,68,513, "Wood")
        for s in SIDES:
            for i in range(6):
                y = 112+(i-2.5)*249
                m.box("Paving", s*846, y, 54, 60, 137, 575)
            m.box("Concrete", s*769, -651, 164, 94, 135, 605)
            m.box("Concrete", s*769, 860, 164, 94, 135, 605)
        m.box("Paving", 0, 922, 1030, 173, 0, 112)
        for x in (-430,-258,-86,86,258,430):
            m.drum("Concrete", x, 953, 47, 108, 544, 6, end=41)
        m.box("Concrete", 0, 922, 1062, 182, 539, 574, bottom=True)
        m.gable("Paving", "Concrete", 0, 899, 1070, 227, 574, 783)
        m.face("Paving", [(410,1016,607), (-410,1016,607), (0,1016,732)])

    # The shaft is split at the original kit joins. Pilasters project from
    # the main shaft, with a deeper setback under the four clocks.
    m.box("Concrete", 0, 112, 704, 704, 801, 853)
    for z, h, w, mat, trim in ((848,2324,580,"Stone","Paving"),
                                (2320,2947,550,"Fluted","Concrete")):
        m.box(mat, 0, 112, w-98, w-98, z, h)
        m.box(trim, 0, 112, w+36, w+36, h-80, h)
        for s in SIDES:
            for t in SIDES:
                m.box(trim, s*(w/2-42), 112+t*(w/2-42), 84, 84, z, h-66)
        if m.detail:
            for a in range(0,360,90):
                for j in (-1,0,1):
                    x,y = _offset(0,112, j*114, -w*.5+35, a)
                    m.box(trim if z<1000 else "White", x,y, 32, 56, z, h-65,angle=a)
                x,y = _offset(0,112,0,-w*.5+25,a)
                m.box("Concrete", x,y, w-133, 72, z+37, z+90,angle=a)
    m.box("Concrete", 0,112, 564,564, 2945,3511)
    m.box("Paving", 0,112, 628,628, 3488,3556)
    for angle in range(0,360,90):
        _clock(m, angle)
        if m.detail:
            x,y = _offset(0,112,257,-257,angle)
            m.box("Paving", x,y, 82,82, 2945,3492)
            m.frustum("Gold", x,y, 93,93, 3554,3716,.23)
    m.frustum("Steel", 0,112, 567,567, 3555,4092,.126)
    if m.detail:
        for i in range(4):
            a = i*90.
            m.beam("Gold", (*_offset(0,112,275,-275,a),3562),
                   (*_offset(0,112,33,-33,a),4088), 29)
            x,y = _offset(0,112,0,-244,a)
            m.box("Gold", x,y, 99,68, 3598,3716,angle=a)
        m.drum("Gold", 0,112, 69,4088,4140, 8,end=43)
    m.box("Steel", 0,112, 25,25, 4076,4304)


def _bookshop(m):
    m.frame(1024,512,540)
    m.box("Tan", 0, 0, 990, 471, 0, 495, "Concrete")
    m.box("Paving", 0, 0, 1024, 512, 456, 540, "Steel")
    m.box("Patina", 0, 0, 1024, 508, 236, 268)
    m.box("Wood", -496, 0, 28, 128, 0, 215)
    m.box("White", -492, 0, 39, 168, 211, 241)
    if m.detail:
        for s in SIDES:
            for i in range(5):
                x = -386+191*i
                m.box("Asphalt", x, s*236, 158, 20, 46, 201)
                m.box("Gold", x, s*246, 11, 12, 51, 196)
                m.box("White", x, s*238, 166, 33, 207, 224)
                m.box("Rust", x, s*237, 167, 29, 29, 51)
                m.box("White", x+89, s*238, 20, 26, 8, 460)
            m.box("Patina", -488, 147*s, 36, 96, 45, 195)
        for i in range(8):
            m.box("Red" if i%2 else "White", -485, -194+i*55, 49, 53, 225, 246)
        for x in (-278, 68, 398):
            m.box("Rust", x, 0, 92, 468, 443, 504)
        # Small relief panels conceal the transition to the adjoining block.
        for i in range(3):
            m.box("Concrete", 0, 0, 1020-i*9, 498-i*7, 409+13*i, 420+13*i)


def _airport(m):
    m.frame(1846,1846,3458)
    n = 20 if m.detail else 8
    # Slim elevator core. Six freestanding ribs turn gradually inward as they
    # approach the underside of the observation gallery. The west foot joins
    # the terminal lobby in this tower's own frame.
    m.drum("Paving", 0,0, 428, 0, 184, n, end=377)
    m.drum("Tan", 0,0, 360, 182, 540, n, end=322)
    m.drum("White", 0,0, 264, 536, 2270, n, end=190)
    if m.detail:
        m.drum("Concrete", 0,0, 382, 509, 589, 16, end=361)
        m.box("Concrete", -604,0, 631,485, 0,490, "Steel")
        m.box("Paving", -600,0, 643,522, 487,558)
        for i in range(6):
            a = i*60+30
            m.beam("Paving", (*_offset(0,0,253,0,a),584),
                   (*_offset(0,0,181,0,a),2230), 66,44)
    ribs = [(0,846,142,184), (236,842,131,155), (766,808,109,121),
            (1320,755,94,103), (1710,697,86,97), (2002,629,80,96),
            (2180,550,82,114), (2273,481,95,127), (2361,407,140,146)]
    if not m.detail:
        ribs = [ribs[i] for i in (0,3,5,8)]
    for i in range(6):
        a = 60*i
        last = None
        for z,r,w,d in ribs:
            q = _rect(*_offset(0,0,r,0,a), w,d,a)
            if last is not None:
                m.ring("Paving" if z==236 else "Concrete", last,h,q,z)
            last,h = q,z

    # Outward-canted panes under the wide metal eave. The glass band is a
    # single course of small recessed lights between bronze mullions.
    levels = [(2190,182,None), (2328,470,"Paving"), (2370,497,"Steel"),
              (2428,379,"Gold"), (2630,464,"Glass"), (2660,532,"Gold"),
              (2717,522,"Steel"), (2786,373,"Paving"), (2834,124,"Steel")]
    m.profile(0,0,n,levels)
    if not m.detail:
        m.box("Steel", 0,0, 66,66, 2830,3458)
        return
    for i in range(n):
        a = i*360/n
        m.beam("Gold" if i%5 else "White", (*_offset(0,0,381,0,a),2416),
               (*_offset(0,0,465,0,a),2634), 21,26)
    # An instrument pedestal and restrained aerial array leave the saucer clear.
    m.drum("Steel", 0,0, 124, 2832,2894, 10, end=92)
    m.drum("Concrete", 0,0, 65, 2891,3020, 8)
    m.drum("Steel", 0,0, 29, 3012,3458, 6, end=10)
    m.box("Gold", 0,0, 386,64, 3048,3090, bottom=True)
    for s in SIDES:
        m.box("Steel", 160*s,0, 15,21, 2976,3190)
    m.box("White", 0,0, 122,54, 3300,3330, bottom=True)
    m.box("Red", 0,0, 34,34, 3418,3457)


def _terminal(m):
    # All drafting coordinates use the original terminal center. The two
    # passenger galleries enlarge only the north side of the site envelope.
    m.frame(8688,m.site["d"],1005)
    m.x,m.y = _offset(m.x,m.y,0,1528-m.site["d"]*.5,m.site["yaw"])

    def concourse(x,w,d):
        n = 3 if m.detail else 1
        def outline(pad):
            r = 380+pad
            u,v = w/2-380,d/2-380
            return [(x+sx*u+r*cos(a), 8+sy*v+r*sin(a))
                    for i,(sx,sy) in enumerate(((1,-1),(1,1),(-1,1),(-1,-1)))
                    for a in ((i-1+j/n)*pi*.5 for j in range(n+1))]
        body,rim = outline(-89),outline(0)
        if m.detail:
            m.ring("Paving", outline(-47),0,body,119)
            for i,p in enumerate(body):
                q = body[(i+1)%len(body)]
                bays = max(1,round(hypot(q[0]-p[0],q[1]-p[1])/688))
                for j in range(bays):
                    a,b = [(p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1]))
                           for t in (j/bays,(j+1)/bays)]
                    for mat,z,h in (("Tan",119,369),("Glass",369,579)):
                        m.face(mat,[(*a,z),(*b,z),(*b,h),(*a,h)])
            m.ring("Steel",body,579,rim,604)
            m.ring("White",rim,604,rim,677)
            m.ring("Concrete",rim,677,body,663)
            m.plate("Paving", body,663)
        else:
            m.ring("Tan",body,0,body,366)
            m.ring("Glass",body,366,body,579)
            m.ring("Concrete",body,579,rim,664)
            m.plate("Paving",rim,664)

    # Two low, rounded ticket halls joined across the narrow part of the site.
    concourse(-3576,1512,2310)
    concourse(1544,5520,2412)
    m.box("Factory", -2010,8, 1834,731, 0,424,"Steel")
    m.box("Paving", -2010,8, 1840,814, 423,472)
    # The tower center projects to (1544,-2296) in this frame.
    m.box("Tan", 1544,-1261, 1154,507, 0,542,"Steel")
    m.box("Concrete", 1544,-1271, 1180,503, 535,586,"Paving")
    if m.detail:
        for x in (-3576, -160, 1544, 3248):
            y = -1112 if x==-3576 else -1178
            m.box("Steel",x,y+115, 530,132, 52,343)
            m.box("White",x,y, 786,442, 331,386,"Steel",bottom=True)
            for side in SIDES:
                m.box("Paving",x+side*321,y-150, 51,51, 0,344)
        for x,y in [(-3681,486),(-3450,486),(-3560,715), (871,-874),
                    (1180,-874),(1510,-874),(2434,669),(2726,669)]:
            m.box("Steel",x,y, 213,158, 660,758,"Concrete")
            m.drum("Steel",x,y, 58,756,771,6)

    # Silver vaults and narrow standing seams behind the flat roof parapet.
    for x in (131,3215):
        count = 8 if m.detail else 4
        y0,y1 = -175,947
        p = (x-671,726)
        m.box("Steel",x,(y0+y1)*.5, 1342,y1-y0, 654,726)
        for j in range(1,count+1):
            a = pi*j/count
            q = (x-671*cos(a),726+(273 if m.detail else 279)*sin(a))
            def span(y,z,h):
                return [(p[0],y,p[1]+h), (q[0],y,q[1]+h),
                        (q[0],z,q[1]+h), (p[0],z,p[1]+h)]
            m.face("Concrete" if j%4==0 else "White",span(y0,y1,0))
            for y in (y0,y1):
                ends = [(x,y,726),(q[0],y,q[1]),(p[0],y,p[1])]
                m.face("Paving", ends if y==y0 else ends[::-1])
            if m.detail:
                for k in range(3):
                    y = y0+11+k*538
                    m.face("Steel",span(y,y+26,6))
            p = q
        if m.detail:
            m.box("Glass",x,y0, 882,36, 716,894)
            m.box("Steel",x,y0, 930,54, 888,924)

    # The wharf model supplies the surviving low slabs. Above their roots
    # two covered, articulated galleries bend towards the boarding positions.
    for a,b,c in [((700,1050,467),(913,1910,457),(783,2500,414)),
                  ((1536,1050,488),(1536,2701,469),(1320,3251,430))]:
        for p,q in ((a,b),(b,c)):
            m.beam("Steel",p,q, 279,237)
            if m.detail:
                m.beam("Glass",p,q, 284,116)
                m.beam("Concrete",(*p[:2],p[2]+110),(*q[:2],q[2]+110), 304,49)
        if m.detail:
            for x,y,h in (b,c):
                m.drum("Steel",x,y, 191,h-146,h+141,8,cap="Paving",bottom=True)
                m.drum("White",x,y, 196,h+127,h+166,8,end=181)
            for s in SIDES:
                m.box("Paving",b[0]+s*204,b[1], 47,82, 0,b[2]-99)
            m.box("Steel",*b[:2], 452,118, b[2]-168,b[2]-121,bottom=True)


def _hangar(m):
    m.frame(3608,2470,1004)
    m.box("Paving", 0, 0, 3545, 2444, 0, 95)
    m.box("Factory", -1425, 0, 693, 2320, 90, 694, "Steel")
    m.box("Concrete", -98, 1080, 2156, 158, 88, 670)
    m.box("Rust", 835, 1099, 597, 141, 90, 420)
    m.box("Concrete", 1441, 1105, 572, 157, 88, 366)
    m.box("Concrete", -35, -1121, 2300, 147, 86, 336)
    m.box("Concrete", -792, -1122, 646, 163, 301, 683)
    m.box("Steel", -1520, -368, 565, 704, 568, 896, "Concrete")
    m.box("Patina", -1520, -368, 547, 688, 879, 1004)
    def arc(x, j, n):
        t = pi*j/n
        return x, -1189*cos(t), 558+420*sin(t)
    segments, bays = (8,6) if m.detail else (5,4)
    for i in range(bays):
        left = -1080+i*(2832/bays)
        for j in range(segments):
            a, b = arc(left,j,segments), arc(left,j+1,segments)
            broken = ((i==bays-1 and j<segments-2) or
                      (i==bays-2 and 1<=j<=segments//2) or
                      (i==bays-3 and j==segments//2))
            if m.detail and (not broken or j>1):
                m.beam("Rust", a, b, 41)
            if not broken:
                right = left+2832/bays
                v = [a,arc(right,j,segments),arc(right,j+1,segments),b]
                m.face(("Concrete","White","Concrete","Paving","Concrete","Steel")[i],v)
                # Distinct interior lining with a slight inward offset.
                m.face("Steel", [(x, y*.982, z-11) for x,y,z in reversed(v)])
    for j in range(6 if m.detail else 3):
        m.box("Rust", -860+443*j, -1123, 69, 76, 135, 620-j*32)
    for x in (495, 1488):
        m.box("Rust", x, 1131, 62, 71, 221, 604)
        m.beam("Steel", (x, 1149, 564), (x, 236, 894), 61)
    if m.detail:
        for i in range(15):
            x = 384+i*433%1190
            y = -826+i*324%1631
            m.box(("Concrete","Rust","Steel")[i%3], x, y, 246, 188, 86,
                  165+73*(i%3), angle=(i*25)%63)
        m.beam("Red", (-752,-1157,725), (1356,-1180,214), 80)
        m.beam("Rust", (1570,1112,375), (1210,296,182), 80)
        m.box("Glass", -1483, -1183, 417, 34, 286, 562)


def _recon(m):
    m.frame(850,1098,580)
    m.frustum("Concrete", 0, 45, 846, 989, 0, 334, .83, "Paving")
    m.box("Steel", 0, -443, 424, 193, 0, 359)
    m.box("Asphalt", 0, -540, 278, 14, 23, 294)
    m.box("Rust", 0, -545, 221, 7, 32, 270)
    m.box("Paving", 0, 36, 740, 899, 327, 381)
    m.drum("Steel", 116, 172, 121, 374, 434, end=108)
    m.drum("Rust", 116, 172, 56, 429, 556)
    m.drum("Paving", 116, 172, 89, 542, 580, end=64)
    if not m.detail:
        return
    for s in SIDES:
        for j in range(5):
            y = -316+j*181
            m.beam("Paving", (384*s, y, 11), (326*s, y, 364), 63, 53)
        m.box("Gold", 152*s, -537, 40, 24, 52, 259)
        for j in range(3):
            m.box("Steel", 218*s, -238+j*82, 172, 56, 377, 431)
            for k in range(3):
                m.box("Asphalt", 218*s+44*(k-1), -238+j*82, 24, 41, 429, 438)
    for j in range(5):
        m.box("Steel", -128, 182+j*31, 155, 21, 374, 422)
    m.box("White", 0, -524, 110, 43, 307, 333)
    for s in SIDES:
        for i in range(4):
            m.box("Paving", s*306, 216+i*64, 101, 54, 373, 444)
        m.drum("Steel", s*306, -367, 39, 371, 475, 6)
        m.drum("Gold", s*306, -367, 42, 465, 516, 6, end=26)


def _lift(m):
    m.frame(1235,1468,776)
    n = 16 if m.detail else 8
    m.drum("Concrete", 0, 57, 612, 0, 81, n)
    m.drum("Steel", 0, 57, 543, 75, 131, n, cap="Asphalt")
    m.drum("Paving", 0, 57, 413, 128, 149, n, cap="Steel")
    m.drum("Gold", 0, 57, 127, 148, 163, n, cap="Patina")
    if m.detail:
        m.drum("Gold", 0, 57, 89, 161, 182, 8, end=59)
        for i in range(16):
            a = i*22.5
            x,y = _offset(0,57,0,-476,a)
            m.box("Gold" if i%2 else "Asphalt", x, y, 153, 81, 129, 150, angle=a)
            x,y = _offset(0,57,0,-286,a)
            m.plate("Paving", _rect(x,y,17,219,a),153)
    for s in SIDES:
        m.box("Steel", 494*s, 249, 160, 235, 57, 660)
        m.box("Gold", 494*s, 249, 207, 248, 648, 721)
        if m.detail:
            m.box("Patina", 494*s, 146, 108, 56, 178, 576)
            m.drum("Steel", s*423, -40, 41, 132, 568, 6)
            m.beam("Rust", (s*421,-45,542),(s*496,254,677), 73)
            for i in range(4):
                m.box("Gold", s*493, 140, 140, 33, 174+i*101, 197+i*101)
    m.box("Rust", 0, 235, 1122, 149, 684, 776, bottom=True)
    m.box("Steel", 0, 235, 284, 172, 539, 717, bottom=True)
    for i in range(4):
        m.box("Steel" if i%2 else "Paving", 0, -686+63*i, 460, 84, 0, 32+31*i)
    if m.detail:
        for s in SIDES:
            m.beam("Gold",(239*s,-704,141),(239*s,-469,256),28)
            for j in range(3):
                m.box("Steel", 239*s, -684+j*105, 26, 26, 24, 152+j*48)
        for i in range(3):
            m.box("White", -120+i*120, 142, 64, 25, 609, 662)


def _station(m):
    m.frame(1990,1840,1160)
    # Exaggerated swept canopy, glazed service bay and an unlettered finial.
    m.box("Concrete", 0, 513, 1826, 735, 0, 115)
    m.box("White", 0, 513, 1738, 649, 102, 472)
    m.box("Red", 0, 513, 1844, 756, 471, 543, "Paving")
    m.box("Steel", -390, 170, 766, 81, 54, 419)
    m.box("Glass", 408, 179, 696, 88, 158, 400)
    m.frustum("Red", 0, -208, 1957, 1105, 480, 567, .949, "White", bottom=True)
    m.box("Gold", 0, -754, 1887, 32, 479, 519)
    for s in SIDES:
        m.box("White", s*511, -378, 119, 126, 0, 504)
        m.box("Concrete", s*518, -523, 258, 683, 0, 56)
        m.box("Red", s*518, -668, 161, 163, 54, 273, "White")
        if m.detail:
            m.box("Asphalt", s*518, -750, 87, 23, 164, 226)
            m.box("Gold", s*518, -755, 103, 33, 134, 154)
            m.box("White", s*518, -668, 183, 176, 243, 295)
            m.box("Rust", s*398, -656, 27, 49, 101, 227)
            m.beam("Asphalt", (s*393, -681, 225), (s*449, -668, 243), 23)
            m.beam("Asphalt", (s*393, -681, 116), (s*457, -668, 105), 21)
            m.beam("Paving", (s*517,-344,224), (s*716,-554,488), 78)
    if m.detail:
        for i in range(5):
            m.box("Paving", -390, 128, 737, 16, 106+i*63, 118+i*63)
            m.box("Concrete", 117+i*146, 125, 28, 33, 123, 442)
        for x in (-839, 0, 839):
            m.box("Red", x, 142, 70, 86, 47, 462)
        for x in (-589, -319, -51):
            m.box("Steel", x, 562, 174, 174, 534, 628)
            m.drum("Asphalt", x, 562, 57, 624, 649, 6)
    # A stylized upright enamel ornament with three silver fins and a gold band.
    cx, cy = 461, 405
    m.profile(cx, cy, 10 if m.detail else 6, [
        (538, 124, None), (627, 105, "Steel"), (709, 80, "White"),
        (885, 162, "Red"), (915, 162, "Gold"), (982, 144, "Red"),
        (1085, 84, "Red"), (1160, 7, "White")])
    for j in range(3):
        a = 120*j
        m.beam("White", (*_offset(cx,cy,82,0,a),833),
               (*_offset(cx,cy,226,0,a),598), 42, 74)
    if m.detail:
        m.box("Gold", cx, cy-144, 97, 43, 887, 966)
        m.box("Asphalt", cx, cy-169, 61, 21, 898, 951)
        for s in SIDES:
            m.box("Gold", s*820, -89, 135, 69, 477, 558)


_DRAW = {
    "diamond_city": _stadium, "downs": _downs, "castle": _fort,
    "state_house": _capitol, "swan_pond": _pond, "gazebo": _gazebo,
    "bunker_hill": _obelisk, "market": _market, "old_north": _old_north,
    "trinity": _trinity, "cit": _institute, "faneuil": _meeting_hall,
    "old_state": _meeting_hall, "custom_house": _custom_house,
    "old_corner": _bookshop, "airport": _airport,
    "terminal": _terminal, "hangar": _hangar, "recon": _recon, "vault111": _lift,
    "red_rocket": _station, "south_rocket": _station, "east_rocket": _station,
}


def emit(model, site, detailed=True):
    """Append one registered site to a caller-supplied face recorder."""
    _DRAW[site["key"]](_Draft(model, site, detailed))
