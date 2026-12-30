"""Hand-drafted transport miniatures registered to Commonwealth envelopes.

All dimensions and rotations come from the local placement survey or a
measured footprint at its anchor. sites() returns native east/north centers,
CCW yaw, native extents, and "base" in the final map's vertical units.
Assign model.base = site["base"] before emit(). All faces have absolute
native XY and local native Z. No world assets or generated scatter are used.
"""
from __future__ import annotations

from collections import defaultdict
from math import cos, sin, radians, hypot, isfinite, pi, tau
import re

import harbor_ground as ground
from harbor_blocks import _Grid, _Rect, _intersection
from harbor_landmarks import _Draft, _rect, _polar, _shrink, _angle


TITLES = {
    "frigate":"Stranded three-masted frigate", "tug":"Harbor tug",
    "trawler":"Fishing trawler", "cutter":"Cabin cruiser",
    "wreck":"Stranded hull", "freighter":"Broken cargo ship",
    "barge":"Container barge", "container":"Shipping containers",
    "engine":"Freight locomotive", "boxcar":"Rail wagon",
    "bus":"Oxidized city bus", "truck":"Hauler", "van":"Delivery van",
    "sedan":"Roadside coupe",
}
LIMITS = {
    "City": dict(frigate=1, tug=6, trawler=14, cutter=10, wreck=10,
                 freighter=1, barge=8, container=23, engine=3, boxcar=4,
                 bus=29, truck=32, van=15, sedan=43),
    "Relief": dict(frigate=1, tug=12, trawler=20, cutter=14, wreck=13,
                   freighter=2, barge=15, container=23, engine=3, boxcar=6,
                   bus=31, truck=39, van=15, sedan=51),
}
SEA_KEYS = {"tug","trawler","cutter","wreck","freighter","barge"}
MOTOR = {"bus","truck","van","sedan"}
PAINT = {"gray":"Steel", "green":"Green", "orange":"Rust", "white":"White",
         "yellow":"Gold", "blue":"Patina", "red":"Red"}


def _paint(p):
    name = p.edid.lower()
    return next((mat for suffix,mat in PAINT.items() if name.endswith(suffix)),"Rust")


def _record(p,key,x,y,w,d,yaw,top,base,water=False,**kw):
    return dict(x=float(x), y=float(y), w=float(w), d=float(d), top=float(top),
                yaw=_angle(yaw), key=key, seed=p.ref, title=TITLES[key],
                base=float(base), water=bool(water), **kw)


def _near(point,other):
    return hypot(point[0]-other[0],point[1]-other[1])


def _local(site,x,y):
    a = radians(site["yaw"])
    u,v = x-site["x"],y-site["y"]
    return cos(a)*u+sin(a)*v,cos(a)*v-sin(a)*u


def _inside(bounds,x,y):
    return bounds[0]<=x<bounds[2] and bounds[1]<=y<bounds[3]


def _frigate(survey,bounds,height):
    # The quest has separate starting and ending references. The long OBND
    # spans its entire trip, so use the pivot closest to the starting marker.
    initial = next((a for a in survey.landmarks()
                    if a.name.casefold()=="ussconstitutionmapmarker" and not a.disabled),None)
    if initial is None:
        return
    anchors = [p for p in (survey.get(0x16CA3F),survey.get(0x0B1809))
               if p and p.edid=="Constitution01" and not p.disabled]
    if not anchors:
        anchors = [p for p in survey.placements(categories="architecture",kits="other")
                   if p.edid=="Constitution01"]
    if not anchors:
        return
    p = min(anchors,key=lambda q:_near(q.origin,(initial.x,initial.y)))
    if _near(p.origin,(initial.x,initial.y))>1750. or not _inside(bounds,p.x,p.y):
        return
    return _record(p,"frigate",p.x,p.y,4100.,1530.,p.yaw,2720.,height(p.x,p.y),
                   marker=initial.ref)


HULL = re.compile(r"BoatFishing0[1-7]_(Red|Black|White)|BoatTug0[12]|"
                  r"BoatTug01Wrecked0[12]|Barge_01_(Small|Large)|ShipWrecked01")


def _moorings(survey,bounds):
    west,south,east,north = bounds
    region = west-6500,south-6500,east+6500,north+6500
    index = _Grid()
    for p in survey.placements(region,("foundation","dock"),subtypes=("pier","waterfront")):
        if "Shack" in p.edid or "Supports" in p.edid:
            continue
        index.add(_Rect(*p.center[:2],*p.dimensions[:2],p.yaw,p.z,p.ref))
    return index


def _berth(p,surface,z,terrain,quays,locations):
    x,y,_ = p.center
    w,d,_ = p.dimensions
    location = locations.get((int(x//4096),int(y//4096)),"")
    dock = None
    for reach in (0.,96.,180.):
        hull = _Rect(x,y,w+2*reach,d+2*reach,p.yaw,p.z,p.ref)
        dock = next((q for q in quays.near(hull) if _intersection(hull,q)),None)
        if dock:
            break
    ashore = not surface.wet or z>ground.SEA+.33
    if not ashore:
        for u in (-.48,-.32,-.16,0.,.16,.32,.48):
            for v in (-.42,0.,.42):
                t = terrain.sample(*hull.world(w*u,d*v))
                if t and not t.wet:
                    ashore = True
                    break
            if ashore:
                break
    # Settlement flotillas are part of a named site. At the Charles River
    # wreck marker, retain the actual stacked cargo on the adjacent pontoon.
    named = location in ("LibertaliaLocation","CutlerBendLocation",
                         "WreckOfTheFMSNorthernStarLocation")
    if p.ref==0x1C41D5:
        named,location = True,"USSRiptideLocation"
    level = surface.water if surface.wet and surface.water is not None else surface.height
    if p.world_bounds[5]-level<27.:
        place = "submerged"
    elif named:
        place = "named_site"
    elif dock:
        place = "dock"
    elif ashore:
        place = "shore"
    else:
        place = "open_water"
    return dict(ref=p.ref,edid=p.edid,x=x,y=y,yaw=_angle(p.yaw),location=location,
                quay=dock.seed if dock else None,berth_margin=reach if dock else None,
                source_water=surface.water,source_bed=surface.height,
                source_bottom=p.world_bounds[2],source_top=p.world_bounds[5],
                surface_z=z,shore_contact=ashore,category=place)


def _ship(p,surface,z,row):
    e = p.edid
    if e in ("BoatTug01","BoatTug02"):
        key = "tug"
    elif re.fullmatch(r"BoatFishing0[1-7]_(Red|Black|White)",e):
        key = "cutter" if e.endswith("White") else "trawler"
        if e.startswith(("BoatFishing04","BoatFishing07")):
            key = "wreck"
    elif e.startswith("BoatTug01Wrecked"):
        key = "wreck"
    elif e=="ShipWrecked01":
        key = "freighter"
    elif e in ("Barge_01_Small","Barge_01_Large"):
        key = "barge"
    else:
        return
    x,y,_ = p.center
    w,d,h = p.dimensions
    if row["category"] in ("open_water","submerged"):
        return
    afloat = surface.wet and z<=ground.SEA+.33
    water = surface.water if surface.wet else surface.height
    exposure = p.world_bounds[5]-water
    if exposure<27.:
        return
    # The wreck below the western drawbridge is underneath the real span.
    # Omitting it preserves the deck once game heights have been compressed.
    if _near((x,y),(-19632.,-10440.))<1600.:
        return
    if key in ("trawler","cutter","tug") and (
            not afloat or cos(p.rx)<.63 or abs(p.ry)>.49 or exposure<.32*h):
        key = "wreck"
    if key=="barge":
        if cos(p.rx)<.84 or abs(p.ry)>.46:
            return
        top = max(39.,min(136.,exposure))
    elif key=="wreck":
        top = min(.32*w,max(103.,exposure*.71))
    elif key=="freighter":
        top = min(.215*w,max(545.,exposure*.73))
    elif key=="tug":
        top = min(.636*w,max(.422*w,exposure))
    elif key=="cutter":
        top = min(.544*w,max(.364*w,exposure*.88))
    else:
        top = min(.595*w,max(.335*w,exposure))
    # The waterline cuts the lower plating. A stranded keel intersects the
    # surveyed bed instead. Both avoid a tangent gap at the contact surface.
    base = ground.SEA-1.38 if afloat else z-1.5
    return _record(p,key,x,y,w,d,p.yaw,top,base,afloat,
                   tone="Red" if "Red" in e else "Steel",water_z=water,
                   berth=row["category"],surface_z=z,location=row["location"])


def _load_barges(barges,crates):
    """Retain measured crate offsets and bearings, including the canted stacks."""
    used = set()
    for site in barges:
        deck = site["top"]
        site["deck"] = deck
        cargo = []
        for p in crates:
            if p.ref in used:
                continue
            x,y,_ = p.center
            u,v = _local(site,x,y)
            if abs(u)>site["w"]*.469 or abs(v)>site["d"]*.46:
                continue
            if p.world_bounds[5]<site["water_z"]+32. or p.world_bounds[2]>site["water_z"]+865:
                continue
            if cos(p.rx)<.8 or abs(p.ry)>.61:
                continue
            w,d,h = p.dimensions
            level = max(0,min(2,round((p.world_bounds[2]-site["water_z"]-deck)/h)))
            cargo.append((level,p.ref,u,v,w,d,h,_angle(p.yaw-site["yaw"]),_paint(p)))
            used.add(p.ref)
        boxes = []
        for level,ref,u,v,w,d,h,yaw,paint in sorted(cargo):
            # A partly submerged lower course may be absent. Seat a surviving
            # container on its nearest supported level rather than float it.
            top = max((b[7] for b in boxes if hypot(b[0]-u,b[1]-v)<min(w,d)*.66),default=deck)
            if top>deck+level*h+.65*h:
                continue
            boxes.append((u,v,w,d,yaw,paint,top,top+h,ref))
            site["top"] = max(site["top"],top+h)
        site["cargo"] = boxes
        site["top"] = max(site["top"],deck+29.)
    return used


def _machines(p,sample,z,seat=None):
    if sample is None or (seat is None and (sample.wet or z<=ground.SEA+.35)):
        return
    e = p.edid.lower()
    if p.subtype=="bus":
        key = "bus"
    elif e.startswith(("pickup","truck")):
        key = "truck"
    elif "van" in e:
        key = "van"
    elif e.startswith(("sedan","carcoupe","carsedan","carstation","sports","stationwagon")):
        key = "sedan"
    else:
        return
    x,y,_ = p.center
    w,d,h = p.dimensions
    if w<310. or h<70. or cos(p.rx)<.8 or abs(p.ry)>.35:
        return
    if seat is None and not -108.<p.world_bounds[2]-sample.height<236.:
        return
    data = _record(p,key,x,y,w,d,p.yaw,h,z+1.14,
                   tone=_paint(p),broken="broken" in e or "hulk" in e)
    if seat is not None:
        (base,u,v),ref,level = seat
        data.update(base=base,grade=(u,v),expressway=ref,level=level)
    return data


def _train(p,rails,height):
    x,y,_ = p.center
    w,d,h = p.dimensions
    near = sorted(rails,key=lambda q:_near((x,y),q.center))
    g = height(x,y)
    if not near or _near((x,y),near[0].center)>2060.:
        return []
    base = g+4.36
    if near[0].subtype=="bridge":
        base = max(g+8.,min(86.,15.+.016*(near[0].z-450.)))+1.21
    loco = _record(p,"engine",x,y,d,w,p.yaw+90.,h,base)
    result = [loco]
    # A few attached freight cars use actual adjoining straight rail segments.
    for track in near:
        a,b,_ = track.center
        u,v = _local(loco,a,b)
        if 1220.<abs(u)<2920. and abs(v)<90. and track.edid.startswith("RRTrackStr0"):
            if abs((p.yaw-track.yaw+90.)%180.-90.)>6.:
                continue
            if any(_near((a,b),(s["x"],s["y"]))<1000. for s in result[1:]):
                continue
            result.append(_record(track,"boxcar",a,b,958.,261.,track.yaw+90.,344.,height(a,b)+4.4))
    return result


def _representative(items,stage):
    """Thin highly repetitive placements, never perturb an accepted position."""
    center = ground.TRANSFORM[stage]
    def rank(p):
        x,y = p["x"],p["y"]
        r = max(abs(x-center[0]),abs(y-center[1]))*center[2]
        return (r>ground.PLAY, p.get("berth")!="dock", -len(p.get("cargo",())),
                (p["seed"]*2654435761)&0xffffffff, p["seed"])
    groups = defaultdict(list)
    for p in items:
        groups[p["key"]].append(p)
    used = set()
    accepted = []
    for k,limit in LIMITS[stage].items():
        queue = sorted(groups[k],key=rank)
        count = 0
        pitch = (2850. if stage=="City" else 5900.) if k in MOTOR else 1460.
        for pass_id in range(2):
            cells = set()
            for p in queue:
                if count>=limit:
                    break
                if p["seed"] in used:
                    continue
                x,y,w = p["x"],p["y"],p["w"]
                cell = x//pitch,y//pitch
                if pass_id==0 and cell in cells:
                    continue
                if k in MOTOR and any(q["key"] in MOTOR and
                        hypot(q["x"]-x,q["y"]-y)<max((q["w"]+w)*.5,pitch*.27)
                        for q in accepted):
                    continue
                if k in SEA_KEYS and any(q["key"] in SEA_KEYS and
                        hypot(q["x"]-x,q["y"]-y)<.32*(q["w"]+w)
                        for q in accepted):
                    continue
                if k=="container" and any(q["key"]=="container" and
                        hypot(q["x"]-x,q["y"]-y)<424. for q in accepted):
                    continue
                cells.add(cell)
                used.add(p["seed"])
                accepted.append(p)
                count += 1
    return accepted


def sites(survey,terrain,bounds,stage,*,evidence=None):
    """Subset of physical sites with a final-map vertical base for each."""
    stage = {1:"City",2:"Relief"}.get(stage,stage)
    cx,cy,scale = ground.TRANSFORM[stage]
    radius = (ground.EDGE-1.)/scale
    bounds = (max(bounds[0],cx-radius),max(bounds[1],cy-radius),
              min(bounds[2],cx+radius),min(bounds[3],cy+radius))
    if bounds[0]>=bounds[2] or bounds[1]>=bounds[3]:
        return []
    def height(x,y):
        return ground.height(stage,terrain,x,y)
    ship = _frigate(survey,bounds,height)
    items = [ship] if ship else []
    from harbor_roads import traffic_seats
    seats = traffic_seats(stage,survey,terrain,bounds)
    freeway = []
    crates,rails,engines,barges = [],[],[],[]
    quays = _moorings(survey,bounds)
    locations = {(c.grid_x,c.grid_y):c.location for c in survey.cells() if c.location}
    for p in survey.placements(bounds,("dock","rail","vehicle")):
        x,y,_ = p.center
        if not _inside(bounds,x,y):
            continue
        if p.category=="rail":
            (engines if p.subtype=="car" else rails).append(p)
        elif p.subtype=="cargo":
            crates.append(p)
        elif p.subtype=="vessel" and HULL.fullmatch(p.edid) or p.category=="vehicle":
            sample = terrain.sample(x,y)
            if sample is None:
                continue
            if p.category=="vehicle":
                site = _machines(p,sample,height(x,y),seats.get(p.ref))
                if site and "grade" in site:
                    freeway.append(site)
                    continue
            else:
                z = height(x,y)
                row = _berth(p,sample,z,terrain,quays,locations)
                site = _ship(p,sample,z,row)
                if evidence is not None:
                    row["eligible"] = site is not None
                    evidence.append(row)
            if site:
                if site["key"]=="barge":
                    barges.append(site)
                items.append(site)
    used = _load_barges(barges,crates)
    for p in crates:
        if p.ref in used or abs(p.ry)+abs(p.rx)>.31:
            continue
        x,y,_ = p.center
        sample = terrain.sample(x,y)
        if sample is None or sample.wet or abs(p.world_bounds[2]-sample.height)>188.:
            continue
        w,d,h = p.dimensions
        items.append(_record(p,"container",x,y,w,d,p.yaw,h,height(x,y)+.55,tone=_paint(p)))
    for p in engines:
        items.extend(_train(p,rails,height))
    result = _representative(items,stage)+freeway
    if evidence is not None:
        selected = {p["seed"] for p in result}
        for row in evidence:
            row["selected"] = row["ref"] in selected
    return result


# All boats are drawn with the bow on +X. Arrays wind counterclockwise
# viewed from above. At the waterline a narrower keel meets the sea plane.
def _hull_loop(x,w,d):
    return [(x+u*w,v*d) for u,v in (
        (-.5,-.31),(-.39,-.48),(.21,-.50),(.41,-.31),(.5,0.),
        (.41,.31),(.21,.50),(-.39,.48),(-.5,.31))]


def _hull(m,x,w,d,z,rail,paint,deck="Wood",stripe="White"):
    lower = _hull_loop(x,w*.88,d*.77)
    upper = _hull_loop(x,w,d)
    h = rail-z
    if m.detail:
        mid = _hull_loop(x,w*.948,d*.917)
        m.ring("Rust",lower,z,mid,z+h*.37)
        m.ring(paint,mid,z+h*.37,upper,z+h*.78)
    else:
        m.ring(paint,lower,z,upper,z+h*.78)
    m.ring(stripe,upper,z+h*.78,upper,z+h*.89)
    inner = _hull_loop(x,w*.96,d*.90)
    m.ring(paint,upper,z+h*.89,inner,rail)
    m.plate(deck,inner,rail)
    if m.detail:
        m.plate("Asphalt",lower,z,True)


def _tire(m,x,y,z,r,side):
    # Suspended open rubber fenders. The hull shows through each center.
    outer = [(x+r*cos(tau*j/7),side*y,z+r*sin(tau*j/7)) for j in range(7)]
    inner = [(x+.52*r*cos(tau*j/7),side*y,z+.52*r*sin(tau*j/7)) for j in range(7)]
    for j in range(7):
        q = [outer[j-1],outer[j],inner[j],inner[j-1]]
        m.face("Asphalt",q if side<0 else q[::-1])


def _banner(m,x,z,length,mat):
    for j in (-1,1):
        q = [(x,1.8*j,z),(x-length,1.8*j,z-length*.22),(x,1.8*j,z-length*.38)]
        m.face(mat,q if j<0 else q[::-1])


def _house(m,x,y,w,d,z,h,color="White",cap="Green"):
    m.frustum(color,x,y,w,d,z,z+h*.48,.96)
    m.solid("Asphalt",_rect(x,y,w*.96,d*.96),z+h*.48,z+h*.89,
            b=_rect(x+.032*w,y,w*.89,d*.89))
    m.box(cap,x,y,w*1.06,d*1.08,z+h*.89,z+h)
    if m.detail:
        for s in (-1,1):
            for u in (-.28,.045,.32):
                m.beam(color,(x+w*u,y+s*d*.489,z+h*.47),
                       (x+w*(.032+u*.92),y+s*d*.453,z+h*.9),w*.029)


def _tug(m):
    m.frame(1000,390,626)
    _hull(m,0,1000,365,0,154,"Green",stripe="White")
    m.box("White",8,0,501,226,153,223,"Patina")
    m.box("Green",8,0,539,252,221,241)
    _house(m,82,0,290,206,241,124,"White","Green")
    m.drum("Rust",-181,0,49,240,364,7,end=44)
    m.drum("White",-181,0,44,364,389,7)
    m.drum("Asphalt",-181,0,50,389,408,7)
    m.box("Steel",34,0,16,16,365,626)
    m.box("White",34,0,17,141,517,529)
    if m.detail:
        for s in (-1,1):
            m.beam("White",(35,0,510),(148,s*75,366),6)
            m.box("Gold",34,s*64,18,21,526,544)
            for x in (-238,-29,145):
                _tire(m,x,191,106,43,s)
            for x in (-322,317):
                m.drum("Steel",x,89*s,22,154,195,6)
                m.drum("Rust",x,89*s,28,194,201,6)
            m.beam("Rust",(-367,s*121,176),(-223,s*149,190),8)
        m.drum("Paving",-338,0,59,154,180,7)
        m.drum("Steel",330,0,53,154,181,7)
        _banner(m,34,606,96,"Red")


def _fishing(m,cutter):
    m.frame(1000,390,543)
    paint = "White" if cutter else m.site["tone"]
    _hull(m,0,1000,365,0,127,paint,"Wood","Patina" if cutter else "White")
    if cutter:
        m.solid("White",_rect(20,0,568,268),126,199,"White",
                b=_rect(-19,0,442,236))
        m.solid("Asphalt",_rect(-19,0,441,234),199,275,"Patina",
                b=_rect(-103,0,297,198))
        m.box("White",-100,0,335,221,272,291)
        m.beam("Steel",(-140,0,291),(-190,0,537),15)
        m.box("Gold",-190,0,23,41,529,543)
        if m.detail:
            m.box("White",-301,0,123,224,126,162)
            for side in (-1,1):
                m.beam("White",(-50,side*120,197),(-98,side*100,276),12)
                m.beam("Steel",(239,side*146,148),(421,side*44,172),7)
                _tire(m,-186,189,99,33,side)
    else:
        _house(m,97,0,345,236,127,137,"White","Patina")
        m.box("Rust",-174,0,17,17,127,543)
        m.beam("Steel",(-174,0,430),(-416,0,349),14)
        m.box("Wood",-305,0,181,209,127,173,"Rust")
        if m.detail:
            for side in (-1,1):
                m.beam("Steel",(-180,side*7,512),(-306,side*110,170),6)
                _tire(m,-227,189,83,35,side)
            m.beam("Steel",(-406,0,353),(-406,0,225),7)
            m.box("Paving",-181,0,28,126,463,475)
            m.drum("Rust",330,0,37,127,156,6)
            _banner(m,-174,530,109,"Gold")


def _wreck(m,big=False):
    m.frame(1000,380,337)
    _hull(m,0,1000,365,0,108,"Rust","Asphalt","Steel")
    m.solid("Rust",_rect(-287,28,248,211),107,227,"Paving",
            b=_rect(-311,49,199,165,-9))
    m.beam("Rust",(-70,44,108),(112,38,331),12)
    m.beam("Steel",(16,46,225),(-25,95,117),17)
    for x in (72,248):
        m.box("Steel",x,-23,116,163,108,129,"Asphalt",angle=-5.)
    if m.detail or big:
        m.beam("Steel",(-408,113,212),(-333,-58,325),24)
        m.box("Rust",-304,41,165,129,227,263,"Roof",angle=-12.)
        for s in (-1,1):
            for x in (-85,69,224):
                m.beam("Rust",(x,s*143,105),(x+53,s*160,179),13)
            m.beam("Steel",(-32,s*153,180),(273,s*158,171),12)
    m.box("Gold",111,38,15,17,325,337)


def _crate(m,x,y,w,d,yaw,color,z,top,full):
    m.box(color,x,y,w,d,z,top-1.5 if full else top,angle=yaw)
    if not full:
        return
    # Ribbing, corners and the top rail run in the measured crate frame.
    a = radians(yaw)
    c,s = cos(a),sin(a)
    for r in (-.414,.414):
        m.plate("Steel",_rect(x-s*d*r,y+c*d*r,w*.95,d*.056,yaw),top)
    for r in (-.27,-.135,0.,.135,.27):
        m.plate("Paving",_rect(x-s*d*r,y+c*d*r,w*.82,d*.023,yaw),top)


def _barge(m):
    s = m.site
    w,d,deck = s["w"],s["d"],s["deck"]
    m.frame(w,d,s["top"])
    m.solid("Rust",_rect(0,0,w*.90,d*.95),0.,deck,"Steel",b=_rect(0,0,w,d))
    for side in (-1,1):
        m.box("Rust",0,side*d*.481,w,d*.038,deck,deck+29.)
    if not s["cargo"]:
        m.box("Paving",0,0,w*.735,d*.635,deck,deck+18.,"Asphalt")
        for j in (-1,0,1):
            m.plate("Steel",_rect(j*.22*w,0,w*.03,d*.625),deck+22.)
    for u,v,width,depth,angle,paint,z,top,_ in s["cargo"]:
        _crate(m,u,v,width,depth,angle,paint,z,top,m.detail)
    if m.detail:
        for i in (-1,1):
            for j in (-1,1):
                m.drum("Paving",i*w*.457,j*d*.409,26.,deck,deck+27.,6)


def _canvas(m,x,z,width,drop,fill):
    # Three curved horizontal battens give the two-sided sail a rounded
    # belly. The lower hem curls ahead of the mast and narrows at the clews.
    rows = []
    for radius,dz,forward in ((.5,0.,8.),(.472,.59,99.),(.405,1.,61.)):
        rows.append([(x+forward*(1.-.38*abs(t)),width*radius*t,
                      z-drop*dz+abs(t)*dz*24.) for t in (-1.,0.,1.)])
    for a,b in zip(rows,rows[1:]):
        for i in (0,1):
            q = [a[i],b[i],b[i+1],a[i+1]]
            m.face(fill,q)
            m.face(fill,q[::-1])


def _frigate_model(m):
    m.frame(4100,1530,2720)
    # A low warehouse along the original pre-flight wharf. A short ledge
    # and two timbers support the narrow keel above its masonry roof.
    m.box("Factory",-149,0,2450,1336,0,469,"Roof")
    m.box("Stone",-149,0,2529,1411,467,530,"Paving")
    # Load-bearing cradle positively intersects both the roof and the keel.
    m.box("Rust",-149,0,2688,896,492,650,"Wood")
    m.box("Steel",-149,0,2528,980,534,566,"Wood")
    for side in (-1,1):
        m.beam("Wood",(-1334,side*592,518),(-1260,side*273,775),39)
        m.beam("Wood",(844,side*595,518),(893,side*255,776),39)
        if m.detail:
            for x in (-1165,-676,-188,300,788):
                m.box("Concrete",x,side*667,62,78,0,456)
                m.box("Rust",x,side*684,79,90,412,460)
            m.box("Brick",-1073,side*541,399,298,530,701,"Roof")
    _hull(m,-125,3390,1018,612,1061,"Wood","Wood","White")
    m.box("Wood",-1405,0,504,703,1060,1214,"Roof")
    m.box("Steel",-1424,0,479,687,1202,1269,"Wood")
    m.box("Gold",-1427,0,520,721,1263,1298,"Wood")
    m.box("Wood",936,0,417,464,1059,1143,"Paving")
    # Quarterdeck lanterns, painted gun ports and hold gratings.
    for side in (-1,1):
        if m.detail:
            for j in range(13):
                x = -1340+156*j
                y = 460.+max(0.,min(32.,(x+1320)*.018))
                m.box("Asphalt",x,side*y,83,68,960,1002)
            m.drum("Gold",-1557,side*314,46,1297,1376,6)
            m.drum("White",-1557,side*314,32,1376,1430,6)
            m.beam("Wood",(-1240,side*441,1117),(534,side*463,1117),25)
        m.beam("Wood",(-1250,side*429,1057),(-1250,side*429,1122),25)
    for x in (-621,407):
        m.box("Rust",x,0,250,345,1061,1106,"Asphalt")
        if m.detail:
            for t in (-.3,0.,.3):
                m.box("Wood",x+224*t,0,20,323,1106,1118)
    # Unequal mast lengths, crossyards, shrouds, stays and small pennants.
    for i,(x,high,span) in enumerate(((-1030,2290,1090),(-110,2720,1440),(847,2435,1210))):
        m.drum("Wood",x,0,46,1056,high-52,7 if m.detail else 5,end=21.)
        m.drum("Gold",x,0,24,high-56,high,6)
        m.drum("Wood",x,0,75,high-449,high-364,6,end=116,cap="Rust")
        _banner(m,x,high-44,321 if i==1 else 221,"Red" if i!=2 else "Patina")
        for j,level in enumerate((high-232,high-654)):
            width = span*(.72 if j==0 else 1.)
            m.box("Wood",x,0,32,width,level-15,level+15)
            if m.detail or i==1:
                _canvas(m,x+18,level-16,width*.95,310. if j==0 else 348.,
                        "White" if i!=0 or j else "Sand")
            else:
                m.box("White",x+13,0,58,width*.88,level-70,level-6)
        for side in (-1,1):
            m.beam("Steel",(x-172,side*397,1074),(x,0,high-413),11)
            if m.detail:
                m.beam("Steel",(x+198,side*397,1074),(x,0,high-413),10)
                m.beam("Steel",(x,side*span*.482,high-656),(x,4,high-170),9)
    m.beam("Wood",(1030,0,1115),(2031,0,1482),36)
    for a,b in (((-1692,0,1274),(-1030,0,2200)),((-1030,0,2200),(-110,0,2588)),
                ((-110,0,2588),(847,0,2352)),((847,0,2352),(2030,0,1480))):
        m.beam("Steel",a,b,12)
    if m.detail:
        q = [(1052,0,2105),(1141,0,1348),(1860,0,1513)]
        m.face("White",q)
        m.face("White",q[::-1])


# Native wheel locations in the same drafting space used by _Draft.
# Each side has a front and rear tire. Leave rail cars on the rail grade.
_WHEELS = {
    "sedan": ((-302.,305.),180.,366.,66.),
    "truck": ((-315.,309.),201.,412.,84.),
    "van": ((-315.,309.),201.,412.,84.),
    "bus": ((-325.,336.),155.,315.,61.),
}


def tire_positions(site):
    """Return native XY in the same side/axle order as the emitted tires."""
    axles,half,depth,_ = _WHEELS[site["key"]]
    angle = radians(site["yaw"])
    c,s = cos(angle),sin(angle)
    for side in (-1.,1.):
        v = side*site["d"]*half/depth
        for axle in axles:
            u = axle*site["w"]/1000.
            yield (site["x"]+c*u-s*v, site["y"]+s*u+c*v)


def settle(plan, models):
    """Fit parked vehicles to their rendered surfaces at build time.

    A curb can support just one tire. Fit a rigid plane to the chassis and
    let the suspension take up the remaining twist. The expressway survey
    already resolves a specific road level including stacked interchanges.
    """
    sites = [site for feature in plan.features for mode,site,_ in feature.draw
             if mode=="traffic" and site["key"] in MOTOR and "expressway" not in site]
    if not sites:
        return
    pitch = 570.*plan.s
    def key(x,y):
        return int(x//pitch),int(y//pitch)
    points = {p["seed"]:[plan.xy(*xy) for xy in tire_positions(p)] for p in sites}
    bins = {key(*xy):[] for coords in points.values() for xy in coords}
    for model in models:
        if not model.name.startswith(("Map"+plan.stage+"Roads","Map"+plan.stage+"Curbs")):
            continue
        for surfaces in model.parts.values():
            for vertices,_,normals in surfaces:
                if normals[0,2] < .70:
                    continue
                fan = vertices.tolist()
                x,y,z = fan[0]
                for a,b in zip(fan[1:-1],fan[2:]):
                    u,v,h = a[0]-x,a[1]-y,a[2]-z
                    w,t,k = b[0]-x,b[1]-y,b[2]-z
                    det = u*t-v*w
                    if abs(det)<.0001:
                        continue
                    triangle = x,y,z,u,v,h,w,t,k,1./det
                    x0,y0 = key(min(x,a[0],b[0]), min(y,a[1],b[1]))
                    x1,y1 = key(max(x,a[0],b[0]), max(y,a[1],b[1]))
                    for i in range(x0,x1+1):
                        for j in range(y0,y1+1):
                            cell = bins.get((i,j))
                            if cell is not None:
                                cell.append(triangle)

    def level(x,y):
        origin = plan.deck(plan.cx+x/plan.s,plan.cy+y/plan.s)
        top = origin
        for a,b,z,u,v,h,w,t,k,inv in bins[key(x,y)]:
            r = ((x-a)*t-(y-b)*w)*inv
            q = (u*(y-b)-v*(x-a))*inv
            if min(r,q,1.-r-q) < -.000001:
                continue
            here = z+r*h+q*k
            # Do not pull a car onto an unrelated raised viaduct.
            if top < here < origin+10.:
                top = here
        return top

    peak = 0.
    for p in sites:
        xy = points[p["seed"]]
        z = [level(*pt) for pt in xy]
        ux,uy = xy[1][0]-xy[0][0],xy[1][1]-xy[0][1]
        vx,vy = xy[2][0]-xy[0][0],xy[2][1]-xy[0][1]
        a = ((z[1]-z[0])+(z[3]-z[2]))*.5
        b = ((z[2]-z[0])+(z[3]-z[1]))*.5
        det = ux*vy-uy*vx
        gx,gy = (a*vy-b*uy)/det,(b*ux-a*vx)/det
        x,y = plan.xy(p["x"],p["y"])
        base = sum(h-(i-x)*gx-(j-y)*gy for (i,j),h in zip(xy,z))*.25
        rise = [(h-base-(i-x)*gx-(j-y)*gy)/plan.s for (i,j),h in zip(xy,z)]
        if not all(map(isfinite, [base,gx,gy,*rise])):
            raise ValueError("Nonfinite tire heights")
        p.update(base=base,grade=(gx,gy),suspension=rise)
        peak=max(peak,max(map(abs,rise)))
    plan.counts["parked_tires"]=len(sites)*4
    plan.counts["suspension_peak_native"]=round(peak,4)


def _wheels(m,axles,half,r):
    travel = iter(m.site.get("suspension",[0.]*(2*len(axles))))
    for side in (-1,1):
        for x in axles:
            dz = next(travel)/m.sz
            for mat,rad,off,n in (("Asphalt",r,0.,8 if m.detail else 5),("Steel",r*.48,2.,5)):
                if not m.detail and off:
                    continue
                q = [(x+rad*sin(tau*j/n),side*(half+off),dz+r-rad*cos(tau*j/n)) for j in range(n)]
                m.face(mat,q if side<0 else q[::-1])


def _coupe(m):
    m.frame(1000,366,249)
    hue = ("Red","Rust","Patina","Steel","White","Green")[m.site["seed"]%6]
    m.solid(hue,_rect(0,0,903,289),28.,136.,"Rust",
            b=_rect(0,0,989,349))
    m.solid("Asphalt",_rect(-49,0,560,312),136.,236.,"White",
            b=_rect(-77,0,365,266))
    m.box("White",-77,0,390,289,231.,249.)
    _wheels(m,(-302,305),180,66)
    if m.detail:
        for s in (-1,1):
            m.beam("White",(-72,s*154,136),(-70,s*136,241),12)
            m.box("Gold",488,s*121,24,46,77,115)
            m.beam(hue,(-473,s*148,165),(-274,s*148,123),29,42)
            m.box("Red",-483,s*147,25,22,116,161)
        m.box("Steel",492,0,16,337,45,69)
        m.box("Asphalt",492,0,12,146,79,116)


def _truck(m,van):
    m.frame(1000,412,383)
    paint = m.site["tone"]
    m.box("Steel",0,0,975,327,55.,126.)
    m.box(paint,241,0,502,393,126,226)
    m.solid("Asphalt",_rect(189,0,387,374),226,339,paint,b=_rect(151,0,271,329))
    m.box(paint,154,0,321,354,332,366)
    if van:
        m.box("White",-248,0,501,380,126.,383.,"Patina")
    else:
        m.box("Rust",-249,0,502,386,126.,208.,"Asphalt")
        m.box("Paving",-36,0,55,384,208.,383.)
    _wheels(m,(-315,309),201,84.)
    if m.detail:
        for side in (-1,1):
            if van:
                m.box("Green",-246,side*191,470,13,238,280)
            else:
                m.box(paint,-263,side*184,448,21,205,257)
            m.box("White",491,side*133,18,72,148,188)
            m.box("Rust",42,side*174,32,42,190,342)
        m.box("Steel",492,0,16,399,76,119)
        m.box("Asphalt",494,0,11,134,139,217)
        if not van:
            m.drum("Steel",-85,-153,18,180,383,6)


def _bus(m):
    m.frame(1000,315,305)
    curve = [(-497,-108),(-449,-151),(432,-151),(497,-101),
             (497,101),(432,151),(-449,151),(-497,108)]
    if not m.detail:
        curve = _rect(0,0,989,295)
    m.solid("Patina",_shrink(curve,.96),35,153,"Green",b=curve)
    m.ring("Asphalt",curve,153,_shrink(curve,.956),259)
    m.solid("Rust" if m.site["broken"] else "White",
            _shrink(curve,.956),259,304 if m.detail else 305,"Patina",b=_shrink(curve,.873))
    _wheels(m,(-325,336),155,61.)
    if m.detail:
        for side in (-1,1):
            for i in range(9):
                x = -410.+i*102.
                q = [(x-8.,151.7*side,152.),(x+8.,151.7*side,152.),
                     (x*.956+8.,145.2*side,260.),(x*.956-8.,145.2*side,260.)]
                m.face("White" if i%3 else "Rust",q if side<0 else q[::-1])
            m.box("White",0,side*150,851,9,127,153)
            m.box("Gold",494,side*72,11,30,94,118)
            if m.site["broken"]:
                m.beam("Rust",(-237,side*154,155),(-86,side*154,254),14)
        m.box("Asphalt",492,0,14,159,182,246)
        m.box("Paving",492,0,15,192,61,80)
        m.plate("Steel",_rect(-200,0,211,149),305.)


def _train_model(m,wagon):
    m.frame(1000,213,352)
    m.box("Steel",0,0,986,189,47,98)
    _wheels(m,(-383,-285,295,391),103,42.)
    if wagon:
        m.box("Rust",0,0,953,199,98,328)
        m.box("Steel",0,0,972,210,326,352)
        if m.detail:
            for side in (-1,1):
                m.box("Patina",4,side*98,279,13,116,308)
                for i in (-405,-305,-207,207,305,405):
                    m.box("Steel",i,side*99,14,11,96,332)
        return
    m.box("Patina",-193,0,563,167,98,268)
    m.box("Red",202,0,262,192,98,226)
    m.solid("Asphalt",_rect(202,0,261,189),226,321,"White",
            b=_rect(182,0,216,163))
    m.box("White",186,0,251,194,314,352)
    m.solid("Red",_rect(397,0,180,166),98,205,"Steel",
            b=_rect(370,0,122,160))
    if m.detail:
        for s in (-1,1):
            m.box("Gold",-180,s*83,524,11,143,166)
            m.beam("White",(197,s*96,215),(165,s*83,331),11)
            m.box("Gold",465,s*48,19,14,155,175)
            for i in range(7):
                m.box("Steel",-426+43*i,s*84,21,11,177,245)
        for x in (-341,-159):
            m.drum("Steel",x,0,48,268,298,7,end=41,cap="Asphalt")
        m.box("Rust",55,-46,34,34,262,342)
        m.box("Steel",491,0,17,183,44,91)


class _Grade:
    def __init__(self,model,site):
        self.model = model
        self.x,self.y = site["x"],site["y"]
        self.gx,self.gy = site["grade"]

    def face(self,key,vertices,uv=None):
        self.model.face(key,[(x,y,z+(x-self.x)*self.gx+(y-self.y)*self.gy)
                             for x,y,z in vertices],uv)


def emit(model,site,detailed=True):
    """Append one site. The caller sets model.base to site['base'] first."""
    m = _Draft(_Grade(model,site) if "grade" in site else model,site,detailed)
    key = site["key"]
    if key=="frigate":
        _frigate_model(m)
    elif key=="tug":
        _tug(m)
    elif key in ("trawler","cutter"):
        _fishing(m,key=="cutter")
    elif key in ("wreck","freighter"):
        _wreck(m,key=="freighter")
    elif key=="barge":
        _barge(m)
    elif key=="container":
        w,d,h = site["w"],site["d"],site["top"]
        m.frame(w,d,h)
        _crate(m,0.,0.,w,d,0.,site["tone"],0.,h,detailed)
    elif key in ("engine","boxcar"):
        _train_model(m,key=="boxcar")
    elif key=="bus":
        _bus(m)
    elif key in ("truck","van"):
        _truck(m,key=="van")
    elif key=="sedan":
        # Preserve the registered bumper, headlamps and wheel hub extents
        # at the second scale. The two body shells share the same survey.
        m.detail = True
        _coupe(m)
    else:
        raise ValueError(f"Unknown traffic site {key!r}")
