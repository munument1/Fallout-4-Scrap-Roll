"""Original miniatures at measured expansion-world locations.

No placement table ships with this module. Read the user's local masters once
per region. Cluster kit walls, roof panels and interior shells into buildings.
The two map distances share the same sites, board transform and terrain.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from math import atan2, ceil, cos, degrees, floor, hypot, isfinite, radians, sin, tau
import re
from struct import unpack_from

import numpy as np

import commonwealth_survey as esm
import dlc_terrain
import harbor_mesh
import kit
from harbor_landmarks import _Draft, _rect


@dataclass(frozen=True)
class Survey:
    region: str
    buildings: tuple
    modules: tuple
    roads: tuple
    markers: tuple


# Patterns only select identifiers. All positions and sizes come from the
# installed edition, including local overrides of a master static.
_SINGLE = (
    (r"ObservatoryExt01$", "observatory"),
    (r"Lighthouse01$", "light"),
    (r"WindTurbine01$|CastleRadioTowerGeneric01$", "turbine"),
    (r"BldChurch01Open$", "church"),
    (r"RedRExtAll01$", "station"),
    (r"DriveinScreen01$", "screen"),
    (r"DriveinProjector01$", "diner"),
    (r"CoastHouse|HouseKPreFab|WorkshopDecoBaseHouse|DecoHouse", "house"),
    (r"Barn_Barn|Echobarnbuilding|NParkBuilding", "mill"),
    (r"Bld0\d(?:Corner|Angle|Free|Front|LShape)", "shop"),
    (r"FishFarmGuardTower|FarHarborWallShellTower", "watch"),
    (r"Boat(?:Fishing0[1-7]_|Tug01$)|LargeSailboat01$", "boat"),
    (r"Machine_WaterTower|IndSilo\d+Top", "silo"),
    (r"MountNuka$", "mount"),
    (r"RideFerrisWheel01anim$", "wheel"),
    (r"RideTeacupsStatic01$|HandyWhirl_Base", "cups"),
    (r"SpaceNeedle01$", "needle"),
    (r"SpaceTop01$|UFORideExt01$", "saucer"),
    (r"SpaceBullet0", "rocket"),
    (r"SpaceDome01$|PowerSphere01$", "dome"),
    (r"ZooTreeHouse01$", "treehouse"),
    (r"NukaBottleLarge", "bottle"),
    (r"WW_Bld", "frontier"),
    (r"KK_Building", "candy"),
    (r"Gamestand(?:SC)?\d", "stall"),
    (r"Amphitheater$", "stands"),
)
_MODULE = (
    (r"ObservatoryExtDome", "sky"),
    (r"Hotel(?:Ext|Lobby|Rest)", "hotel"),
    (r"KK_Castle", "castle"),
    (r"NukaTown_MarketPlaza", "market"),
    (r"NukaBorderMainWallCap", "entry"),
    (r"TramPlatform", "tram"),
    (r"ZooCage0", "zoo"),
    (r"SubBaseBun", "bunker"),
    (r"ResNCA(?:Tower|1FLWall|TopCap)", "manor"),
    (r"Church(?:Roof|Main)", "chapel"),
    (r"(?:Barn(?:Main|Wing)|WrhsMain)(?:Wall|Roof|Loft|Floor)", "barn"),
    (r"IndBldShellOut(?:Mid|Wall|Corner|CutWall)", "works"),
    (r"PGarage(?:InRoof|Out1x2Wall)", "garage"),
    (r"GalFacade(?:Roof|WallTop|WallMid)", "orbit"),
    (r"HitExt(?:Ext.*Roof|Lobby.*Full)", "pavilion"),
    (r"(?:Deco(?:Roof|Main.*(?:Wall|Cor|Win))|HouseKGrndFrame)", "town"),
)
_ROUTE = (
    (r"(?:Road(?:[134]Way|Alley|Curve|Str|Ramp|End|Shift|Cross|Y|Trans|Round|Raised)|RuralRoad|DirtRoad)", "street"),
    (r"Pier(?:Str|Mid|Crn|Beach(?:Str|End)|Wood(?:Mid|Sm|Support)|CoastPylon0\d$)|FishFarmBridge", "pier"),
    (r"MonoRailSupport", "monorail"),
    (r"RC_Rail", "coaster"),
    (r"Bridge01(?:Mid|End|Drawbridge)", "bridge"),
)
_MATCH = tuple((re.compile(rx, re.I), cat, key) for cat, rules in (
    ("buildings", _SINGLE), ("modules", _MODULE), ("roads", _ROUTE)) for rx, key in rules)
_FIELDS = frozenset((b"EDID", b"NAME", b"DATA", b"XSCL"))
_PREFIX = re.compile(r"^DLC0[34]_?", re.I)


def _catalog(f, directory, bases):
    for kind in sorted({b"STAT", b"SCOL", b"ACTI", b"MSTT"} & directory.keys()):
        start, end = directory[kind]
        f.seek(start)
        while f.tell() < end:
            tag, size, flags, fid, stop = esm._span(f, end)
            if tag != kind or flags & esm.DELETED:
                f.seek(stop)
                continue
            item = esm._fields(esm._payload(f, size, flags), (b"EDID", b"OBND"))
            name = esm._text(item.get(b"EDID", b""))
            if not name or len(item.get(b"OBND", b"")) != 12:
                continue
            short = _PREFIX.sub("", name)
            for pattern, category, key in _MATCH:
                if pattern.match(short):
                    bounds = esm.BOX.unpack(item[b"OBND"])
                    bases[fid] = (name, kind.decode(), category, key, bounds)
                    break


def _children(f, directory, world):
    start, end = directory[b"WRLD"]
    f.seek(start)
    while f.tell() < end:
        tag, _, label, level, stop = esm._span(f, end)
        if tag == b"GRUP" and level == 1 and label == world:
            return stop
        f.seek(stop)
    raise ValueError(f"No exterior for world {world:08x}")


def load(region, data=None):
    """Survey ESM metadata in memory. No game files are extracted or modified."""
    source = dlc_terrain.REGIONS[region]
    master = esm.resolve_source(data)
    bases, groups, markers = {}, defaultdict(list), []
    with master.open("rb") as f:
        _catalog(f, esm._directory(f), bases)
    with (master.parent/source.plugin).open("rb", buffering=262144) as f:
        directory = esm._directory(f)
        _catalog(f, directory, bases)
        end = _children(f, directory, source.world)
        for tag, ref, flags, payload, cell, group in esm._exteriors(f, end):
            if tag != b"REFR" or flags & esm.DISABLED:
                continue
            if group != 8 and payload.startswith(b"NAME\x04\x00") and esm._word(payload, 6) not in bases:
                continue
            fields = esm._fields(payload, _FIELDS)
            if len(fields.get(b"DATA", b"")) != 24 or len(fields.get(b"NAME", b"")) != 4:
                continue
            tr = esm.TRANSFORM.unpack(fields[b"DATA"])
            scale = unpack_from("<f", fields[b"XSCL"])[0] if b"XSCL" in fields else 1.
            if not (isfinite(scale) and scale > 0 and all(map(isfinite, tr))):
                continue
            if b"EDID" in fields:
                markers.append((esm._text(fields[b"EDID"]), ref, *tr[:3]))
            base = esm._word(fields[b"NAME"])
            if base not in bases:
                continue
            edid, kind, category, key, box = bases[base]
            bounds = esm._aabb(box, tr, scale)
            groups[category].append(esm.Placement(ref, base, cell, flags, 0, *tr, scale,
                                                   bounds, edid, kind, category, key, "", box))
    return Survey(region, *(tuple(sorted(groups[k], key=lambda p: p.ref))
                            for k in ("buildings", "modules", "roads")), tuple(markers))


_TITLES = {
    "observatory": "Acadia Observatory", "light": "Island Lighthouse",
    "turbine": "Wind Turbine", "antenna": "Radio Mast", "church": "Island Church",
    "station": "Service Station", "screen": "Eden Meadows Screen", "diner": "Drive-in Diner",
    "house": "Coastal Cottage", "mill": "Lumber Mill", "shop": "Main Street Store",
    "watch": "Harbor Lookout", "boat": "Moored Trawler", "silo": "Water Tower",
    "mount": "Fizztop Mountain", "wheel": "Ferris Wheel", "cups": "Spinning Cups",
    "needle": "Starport Tower", "saucer": "Flying Saucer", "rocket": "Retro Rocket",
    "dome": "Orbital Dome", "treehouse": "Safari Treehouse", "bottle": "Bottle Tower",
    "frontier": "Frontier Store", "candy": "Candy Cottage", "stall": "Carnival Stand",
    "stands": "Amphitheater", "hotel": "Cliff's Edge Hotel", "castle": "Hilltop Castle",
    "market": "Market Pavilion", "tram": "Monorail Terminal", "zoo": "Safari Enclosure",
    "bunker": "The Nucleus", "manor": "Victorian House", "chapel": "Parish Hall",
    "gate": "Nuka Town Entrance", "wing": "Cliff's Edge Suites",
    "barn": "Timber Barn", "works": "Factory", "garage": "Car Park",
    "orbit": "Galactic Pavilion", "pavilion": "Park Pavilion", "town": "Shopfront",
    "arena": "Cola Cars Arena", "resort": "Harbor Grand Hotel", "theatre": "Starlight Theater",
}
# Named compound sites only reserve contiguous, nearby kit parts. Marker
# locations are search hints rather than the final building positions.
_CAMPUS = {
    "Harbor": (
        ("HarborGrandHotelMapMarker", "resort", ("town", "chapel"), 2430, 1375, None),
        ("VimPopHQMapMarker", "works", ("works",), 3300, 1480, "Vim Factory"),
        ("NationalParkHQMapMarker", "barn", ("barn",), 2130, 730, "National Park Lodge"),
    ),
    "Nuka": (
        ("NukaWorldPowerPlantMapMarker", "works", ("works",), 3920, 2320, "Power Plant"),
        ("BottlingPlantMapMarkerRef", "works", ("works",), 4190, 1800, "Bottling Plant"),
        ("ColaCarsMapMarkerRef", "arena", ("town", "pavilion"), 2240, 1060, None),
        ("GrandchesterDoorRef", "manor", ("manor", "town", "chapel"), 2640, 1640, "Grandchester Mansion"),
        ("StarlightTheaterMapMarkerRef", "theatre", ("orbit",), 1660, 1090, None),
        ("NukaGalaxyMapMarkerRef", "orbit", ("orbit",), 1790, 1470, "Galaxy Hall"),
        ("RobcoBattlezoneMapMarkerRef", "arena", ("orbit",), 1470, 1380, "Robot Arena"),
    ),
}


def _one(key, ref, x, y, w, d, yaw, top, title=None):
    return dict(key=key, title=title or _TITLES[key], ref=ref, x=x, y=y,
                w=w, d=d, yaw=yaw % 360., top=top)


def _outline(parts, key, min_height, title=None, yaw=None):
    """Bound all surveyed kit parts in a stable, local architectural frame."""
    dominant = max(parts, key=lambda p: p.dimensions[0]*p.dimensions[1])
    yaw = dominant.yaw if yaw is None else yaw
    c, s = cos(radians(yaw)), sin(radians(yaw))
    xx, yy = [], []
    for p in parts:
        x, y, _ = p.center
        a = radians(p.yaw-yaw)
        w, d, _ = p.dimensions
        dx = (abs(cos(a))*w+abs(sin(a))*d)*.5
        dy = (abs(cos(a))*d+abs(sin(a))*w)*.5
        xx.extend((x*c+y*s-dx, x*c+y*s+dx))
        yy.extend((y*c-x*s-dy, y*c-x*s+dy))
    u = (max(xx)+min(xx))*.5
    v = (max(yy)+min(yy))*.5
    h = max(p.world_bounds[5] for p in parts)-min(p.world_bounds[2] for p in parts)
    return _one(key, dominant.ref, c*u-s*v, s*u+c*v, max(xx)-min(xx), max(yy)-min(yy),
                yaw, max(h, min_height), title)


def _clusters(records):
    """Join adjacent modules in native XY without merging a whole street."""
    radius = 476.
    bins = defaultdict(list)
    for p in records:
        x, y, _ = p.center
        bins[floor(x/radius), floor(y/radius)].append(p)
    seen = set()
    for seed in records:
        if seed.ref in seen:
            continue
        seen.add(seed.ref)
        group = [seed]
        x0, y0, _ = seed.center
        for p in group:
            x, y, _ = p.center
            a, b = floor(x/radius), floor(y/radius)
            for j in range(b-1, b+2):
                for i in range(a-1, a+2):
                    for q in bins.get((i, j), ()):
                        if q.ref in seen:
                            continue
                        u, v, _ = q.center
                        if (u-x)**2+(v-y)**2 <= radius**2 and (u-x0)**2+(v-y0)**2 <= 1490**2:
                            seen.add(q.ref)
                            group.append(q)
        yield group


def _conflict(a, b):
    """Reject substantial footprint intersections, allowing eaves to touch."""
    dx, dy = b["x"]-a["x"], b["y"]-a["y"]
    if dx*dx+dy*dy > (.6*(a["w"]+a["d"]+b["w"]+b["d"]))**2:
        return False
    for p, q in ((a, b), (b, a)):
        r = radians(p["yaw"])
        c, s = cos(r), sin(r)
        t = radians(p["yaw"]-q["yaw"])
        f, g = abs(cos(t)), abs(sin(t))
        if abs(dx*c+dy*s) >= .429*(p["w"]+q["w"]*f+q["d"]*g):
            return False
        if abs(dy*c-dx*s) >= .429*(p["d"]+q["d"]*f+q["w"]*g):
            return False
    return True


def _inside(terrain, x, y):
    return terrain.contains(x, y) and terrain.height(x, y) is not None


def _dock(p, survey, terrain):
    """Use intact original moorings over water, never scatter craft at sea."""
    x, y, z = p.center
    if not terrain.wet(x, y) or abs(p.rx) > .18 or abs(p.ry) > .18:
        return False
    w, d, _ = p.dimensions
    if not 770 <= w <= 3000 or d < 285:
        return False
    if "Wreck" in p.edid or abs(z-terrain.sample(x, y).water) > 950:
        return False
    for pier in survey.roads:
        if pier.subtype != "pier":
            continue
        a, b, _ = pier.center
        dx, dy = a-x, b-y
        if dx*dx+dy*dy > (.59*w+230)**2:
            continue
        t = radians(p.yaw)
        across = abs(dx*sin(t)-dy*cos(t))
        if .42*d < across < .62*d+330:
            return True
    return False


def _singles(survey, terrain):
    for p in survey.buildings:
        key = p.subtype
        x, y, _ = p.center
        if not _inside(terrain, x, y):
            continue
        w, d, h = p.dimensions
        if min(w, d, h) < 32:
            continue
        title = None
        if key == "observatory":
            dome = next((q for q in survey.modules if q.subtype == "sky"), None)
            if dome:
                h = dome.world_bounds[5]-p.world_bounds[2]
        elif key == "boat":
            if not _dock(p, survey, terrain):
                continue
            h = min(h, w*.607)
        elif key == "turbine" and "Radio" in p.edid:
            key = "antenna"
        elif key == "station":
            h = min(939., h)
        elif key == "mount":
            h *= .84
        elif key == "bottle" and abs(p.rx)+abs(p.ry) > .7:
            continue
        elif key == "silo":
            h = max(h, min(1350, 2.55*w))
        elif key == "house":
            if survey.region == "Nuka":
                title = "Bradberton House"
            w, d = .952*w, .952*d
        elif key == "frontier":
            w *= .938
        if key in {"shop", "house", "mill", "frontier", "candy"}:
            # Basement foundations can make a two-storey shell twice as tall.
            h = min(h, max(494., h*.84))
        if key not in {"boat", "watch", "bottle", "station", "shop", "house", "mill"} and terrain.wet(x, y):
            level = terrain.sample(x, y)
            if level.water-level.height > 480:
                continue
        yield _one(key, p.ref, x, y, w, d, p.yaw, h, title)


def _assemblies(survey, terrain):
    pool = defaultdict(list)
    for p in survey.modules:
        if _inside(terrain, *p.center[:2]):
            pool[p.subtype].append(p)
    claimed = set()
    for name, key, families, r, h, title in _CAMPUS[survey.region]:
        anchor = next((row for row in survey.markers if row[0].endswith(name)), None)
        if not anchor:
            continue
        x, y = anchor[2:4]
        parts = [p for fam in families for p in pool[fam]
                 if p.ref not in claimed and hypot(p.center[0]-x, p.center[1]-y) <= r]
        if not parts:
            continue
        q = _outline(parts, key, h, title)
        # Preserve narrow courtyards around the masonry groups.
        q["w"] *= .91
        q["d"] *= .91
        q["top"] = min(q["top"], 1.55*h)
        claimed.update(p.ref for p in parts)
        yield q
    # Two detached room wings on opposite slopes of the headland have their
    # own foundations. A single extent would fill the garden between them.
    hotel = pool["hotel"]
    lobby = next((p for p in hotel if p.edid == "HotelLobbyFloorCustomB"), None)
    if lobby:
        y = lobby.center[1]
        # The angled entrance pavements are large flat pieces outside the
        # building. Measure its central rotunda from the floors instead.
        central = [p for p in hotel if p.edid.startswith(("HotelLobbyFloor", "HotelRestFloor"))]
        q = _outline(central, "hotel", 2170, yaw=lobby.yaw+45)
        q["d"] = min(q["d"], lobby.dimensions[1])
        yield q
        for key, group in (
            ("wing", [p for p in hotel if p.center[1] < y-1380]),
            ("wing", [p for p in hotel if p.center[1] > y+1940]),
        ):
            if group:
                q = _outline(group, key, 1230, yaw=lobby.yaw+45)
                q["w"] *= .88
                q["d"] *= .88
                q["top"] = min(q["top"], 1840)
                yield q
    for key, h in (("castle", 3550), ("market", 1110), ("tram", 1050)):
        if pool[key]:
            yield _outline(pool[key], key, h, yaw=0. if key in ("castle", "tram") else None)
    entry = next((p for p in survey.markers if p[0].endswith("NukaTownUSAMapMarkerRef")), None)
    if entry and pool["entry"]:
        _, ref, x, y, _ = entry
        post = min(pool["entry"], key=lambda p:hypot(x-p.center[0], y-p.center[1]))
        width = min(2370., max(1470., abs(x-post.center[0])*2))
        yield _one("gate", ref, x, y, width, 502, 0., post.dimensions[2]*1.32)
    for p in pool["bunker"]:
        yield _one("bunker", p.ref, *p.center[:2], 1420, 1170, p.yaw, 740)
    for key in ("works", "garage", "chapel", "manor", "zoo", "barn", "pavilion", "orbit", "town"):
        for parts in _clusters([p for p in pool[key] if p.ref not in claimed]):
            if len(parts) < (1 if key == "zoo" else 3):
                continue
            q = _outline(parts, key, 424)
            if min(q["w"], q["d"]) < 209 or max(q["w"], q["d"]) < 394:
                continue
            if key == "zoo" and min(q["w"], q["d"]) < 350:
                continue
            if key == "town" and survey.region == "Harbor":
                q.update(key="house", title="Weathered Cottage")
            q["w"] *= .922
            q["d"] *= .922
            q["top"] = min(q["top"], 1630, max(532, min(q["w"], q["d"])*1.8))
            yield q


def sites(survey, terrain, region, detailed=True):
    """Return registered native building envelopes, identical at both distances."""
    if survey.region != region or terrain.region != region:
        raise ValueError("Mismatched regional survey")
    primary = {"hotel", "wing", "castle", "tram", "market", "gate", "wheel", "observatory", "light",
               "needle", "mount", "treehouse", "resort", "bunker", "church", "station"}
    items = [*_singles(survey, terrain), *_assemblies(survey, terrain)]
    def rank(q):
        major = q["key"] in primary or q["title"] != _TITLES[q["key"]]
        return (not major, q["key"] == "boat", -q["w"]*q["d"], q["ref"])
    kept = []
    for q in sorted(items, key=rank):
        if not _inside(terrain, q["x"], q["y"]):
            continue
        if not any(_conflict(q, prev) for prev in kept):
            kept.append(q)
    if len(kept) > 1100:
        raise ValueError("Expansion lot budget exceeded")
    for q in kept:
        q["base"] = terrain.height(q["x"], q["y"])
    return sorted(kept, key=lambda m:m["ref"])


# Local construction frames below use a 1000-unit bounding envelope. The draft
# scales each axis back to the measured size, then turns the entire building.
_BOTH = (-1, 1)


def _windows(m, y, z, n, width, height, paint="Water"):
    for i in range(n):
        x = (i-(n-1)*.5)*width/n
        w = .33*width/n
        m.face(paint, [(x-w, y, z), (x+w, y, z), (x+w, y, z+height), (x-w, y, z+height)])


def _cottage(m):
    s = m.site["ref"] % 7
    key = m.site["key"]
    barn = key in {"mill", "barn"}
    church = key in {"church", "chapel"}
    candy = key == "candy"
    wall = ("White", "Patina", "Port", "Mint", "Wood", "White", "Sand")[s]
    roof = ("Green", "Red", "Steel", "Rust", "Slate", "Water", "Patina")[s]
    if barn:
        wall, roof = ("Red" if s % 2 else "Wood"), "Rust"
    elif church:
        wall, roof = "White", "Slate"
    elif candy:
        wall, roof = "Mint", "Vermilion"
    eave = 435 if church else 602
    ridge = 648 if church else 892
    m.box(wall, 0, 35, 786, 783, 0, eave, bottom=True)
    m.gable(roof, wall, 0, 35, 903, 877, eave-7, ridge)
    m.box("Paving", 0, -398, 689, 156, 0, 83)
    if church:
        m.box("Concrete", 0, -309, 252, 290, 0, 561)
        m.box("White", 0, -309, 284, 313, 547, 595)
        m.box("Smoked", 0, -309, 207, 227, 595, 715)
        for sign in _BOTH:
            m.box("White", sign*91, -419, 30, 27, 586, 718)
        m.frustum("Green", 0, -309, 272, 276, 712, 1000, .045)
        m.door(0, -457, 146, 74, 343, "Rust")
    elif barn:
        m.box("Rust", 0, -361, 504, 31, 40, 505)
        m.box("Wood", 0, 225, 192, 160, 766, 971)
        m.gable("Steel", "White", 0, 225, 234, 202, 955, 1000)
        if m.detail:
            for s in _BOTH:
                m.beam("Sand", (-211, -383, 273-s*175), (211, -383, 273+s*175), 31)
            m.box("White", 0, -397, 585, 111, 484, 515)
    else:
        m.box("Rust", -235, 223, 113, 118, 646, 979, "White")
        m.box("Red" if s % 2 else "Water", 0, -365, 143, 31, 60, 354)
        m.box(roof, 0, -394, 674, 203, 355, 397, bottom=True)
        for sign in _BOTH:
            m.box("White", sign*265, -459, 33, 34, 78, 367)
            m.box("Water", sign*238, -368, 128, 37, 147, 303)
        if m.detail:
            _windows(m, -361, 429, 3, 661, 121)
        if candy:
            for sign in _BOTH:
                m.profile(sign*357, -319, 8, [(0, 92, ""), (615, 92, "White"),
                          (670, 121, "Amber"), (853, 13, "Vermilion")])
    if m.detail:
        for sign in _BOTH:
            for j in (-179, 52, 288):
                m.box("Water" if not church else "Glass", sign*393, j, 23, 109,
                      eave*.26, eave*.77)
            m.box("White", sign*381, 42, 31, 820, eave-26, eave+19)


def _store(m):
    key, index = m.site["key"], m.site["ref"]
    wall = ("Brick", "Stone", "Factory", "Tan", "Ruin")[index % 5]
    trim = ("Amber", "Red", "Shoal", "White", "Mint", "Vermilion")[index % 6]
    frontier = key == "frontier"
    if frontier:
        wall = ("Wood", "Red", "Green", "Patina")[index % 4]
        trim = ("White", "Sand", "Amber")[index % 3]
    m.box(wall, 0, 52, 924, 781, 0, 835, "Slate", bottom=True)
    m.box(trim, 0, -343, 962, 65, 803, 922)
    m.box(wall, 0, -349, 658, 76, 882, 981, trim)
    m.box("Steel", 0, -344, 807, 34, 94, 377)
    for u in (-264, 264):
        m.box("Water", u, -365, 209, 32, 135, 342)
    m.box("Rust", 0, -371, 133, 26, 41, 355)
    m.box(trim, 0, -396, 961, 195, 370, 430, bottom=True)
    if frontier:
        m.box("Wood", 0, -405, 953, 180, 0, 65)
        for s in _BOTH:
            m.box("Wood", s*406, -468, 42, 38, 47, 402)
        _windows(m, -344, 512, 3, 747, 192, "Smoked")
    if m.detail:
        m.box("Concrete", 203, 221, 247, 207, 831, 912, "Steel")
        m.box("Rust", -293, 299, 127, 114, 826, 1000)
        for u in (-435, -147, 143, 433):
            m.box("Concrete", u, -364, 38, 42, 0, 388)
        if not frontier:
            for x in range(-4, 5, 2):
                m.box("White", x*104, -396, 89, 201, 375, 437)


def _observatory(m):
    n = 20 if m.detail else 10
    m.box("Fluted", 0, -173, 862, 593, 0, 295, "Concrete", bottom=True)
    m.box("White", 0, -169, 921, 620, 277, 319)
    m.profile(56, 186, n, [(0, 399, ""), (273, 399, "Stone"), (302, 447, "White"),
              (437, 447, "Fluted"), (476, 461, "Steel"), (566, 459, "Patina"),
              (744, 398, "Patina"), (887, 291, "Patina"), (967, 147, "Green"),
              (987, 44, "Green")])
    # A projecting equatorial slit and the two movable copper shutters.
    for x, color, width in ((56, "Slate", 145), (-23, "White", 19), (135, "White", 19)):
        pts = [(x, -263, 514), (x, -250, 627), (x, -168, 817), (x, -31, 935),
               (x, 111, 987), (x, 232, 990)]
        for a, b in zip(pts, pts[1:]):
            m.beam(color, a, b, width, 22)
    m.portico(-76, -436, 432, 122, 0, 209, 5)
    if m.detail:
        m.box("Steel", -273, -204, 179, 156, 295, 361)
        for a in range(0, 360, 30):
            t = radians(a)
            m.beam("Green", (56+457*cos(t), 186+457*sin(t), 509),
                   (56+394*cos(t), 186+394*sin(t), 743), 14)


def _light(m):
    n = 12 if m.detail else 8
    m.profile(0, 0, n, [(0, 457, ""), (97, 432, "Concrete"), (363, 337, "White"),
              (528, 294, "Red"), (722, 242, "White"), (757, 348, "Concrete"),
              (777, 348, "Steel"), (789, 202, "Steel"), (902, 202, "Amber"),
              (911, 261, "White"), (985, 58, "Red"), (1000, 23, "Rust")])
    m.box("Rust", 0, -406, 139, 70, 0, 128)
    if m.detail:
        for i in range(8):
            t = tau*i/8
            m.box("Steel", 202*cos(t), 202*sin(t), 31, 31, 772, 912)
            m.box("Steel", 325*cos(t), 325*sin(t), 18, 18, 774, 827)
            s = tau*(i+1)/8
            m.beam("Steel", (325*cos(t), 325*sin(t), 827), (325*cos(s), 325*sin(s), 827), 14)


def _tower(m):
    key = m.site["key"]
    if key == "turbine":
        m.drum("Concrete", 0, 88, 116, 0, 622, 8, end=55, bottom=True)
        m.box("Steel", 0, 13, 158, 382, 555, 655)
        for i in range(3):
            a = tau*i/3+.22
            m.beam("White", (0, -116, 609), (464*cos(a), -116, 609+381*sin(a)), 68, 34)
        m.box("Red", 0, -159, 153, 112, 564, 654)
        return
    if key == "silo":
        for x in _BOTH:
            for y in _BOTH:
                m.beam("Rust", (x*289,y*289,0), (x*183,y*183,451), 68)
        m.profile(0, 0, 10, [(339, 95, ""), (458, 452, "Rust"),
                  (814, 452, "Patina"), (847, 482, "Steel"), (1000, 21, "Rust")])
        return
    watch = key == "watch"
    foot = 312 if watch else 56
    for x in _BOTH:
        for y in _BOTH:
            m.beam("Wood" if watch else "Steel", (x*399,y*399,0),
                   (x*foot, y*foot, 721), 89 if watch else 44)
        if m.detail:
            for j in range(3):
                a = 399+(foot-399)*j/3
                b = 399+(foot-399)*(j+1)/3
                m.beam("Rust", (x*a,-a,240*j), (x*b,b,240*(j+1)), 41)
    if watch:
        m.box("Wood", 0, 0, 813, 844, 619, 767, bottom=True)
        m.box("Water", 0, 0, 678, 685, 767, 885)
        m.gable("Green", "White", 0, 0, 938, 945, 871, 1000)
    else:
        m.box("Red", 0, 0, 123, 122, 663, 1000)
        for h in (712, 844, 963):
            m.box("White", 0, 0, 395, 91, h, h+25)


def _hotel(m):
    if m.site["key"] == "wing":
        m.box("Tan", 0, 71, 873, 741, 0, 916, "Patina", bottom=True)
        for s in _BOTH:
            m.drum("Glass", 269*s, -150, 211, 0, 875, 10 if m.detail else 6)
            m.drum("White", 269*s, -150, 231, 866, 938, 10 if m.detail else 6, cap="Green")
        for z in (272, 529, 784):
            m.box("White", 0,-314,976,173,z,z+35)
        m.box("Concrete", 0,157,325,311,901,1000)
        return
    if m.site["key"] == "resort":
        m.box("Stone", 0, 0, 913, 527, 0, 642, "Concrete", bottom=True)
        m.gable("Slate", "White", 0, 0, 573, 970, 626, 813, 90.)
        for s in _BOTH:
            m.box("Tan", s*317, -152, 307, 554, 0, 753, bottom=True)
            m.gable("Rust", "White", s*317, -152, 344, 611, 739, 958)
            m.box("Brick", s*342, 96, 56, 84, 767, 1000)
        m.portico(0, -276, 343, 146, 0, 314, 4)
        return
    # A curved hotel atrium with stacked terraces and two glazed wings.
    for sign in _BOTH:
        m.box("Fluted", sign*267, 162, 394, 508, 0, 733, "White", bottom=True)
        m.box("Glass", sign*267, 162, 351, 459, 719, 845, "Patina")
        for z in (262, 483, 708):
            m.box("White", sign*267, 143, 431, 599, z, z+29)
    n = 16 if m.detail else 8
    m.profile(0, -176, n, [(0, 275, ""), (207, 275, "Concrete"), (223, 319, "White"),
              (308, 305, "Glass"), (348, 322, "Patina"), (414, 217, "Concrete"),
              (881, 217, "Glass"), (914, 236, "White"), (960, 189, "Patina"), (997, 65, "Green")])
    m.portico(0, -432, 292, 131, 0, 201, 4)
    if m.detail:
        for z in (494, 633, 770):
            m.drum("White", 0, -176, 232, z, z+24, n)
        for x in (-396, 396):
            m.box("Steel", x, 201, 65, 74, 804, 970)


def _works(m):
    garage = m.site["key"] == "garage"
    if garage:
        m.box("Smoked", 0, 0, 861, 826, 0, 942, bottom=True)
        for z in (71, 294, 519, 743, 938):
            m.box("Concrete", 0, 0, 945, 896, z, z+58, "Asphalt")
        if m.detail:
            for x in (-397, -116, 116, 397):
                m.box("Concrete", x, -432, 47, 41, 0, 972)
        return
    m.box("Factory", 0, 83, 945, 787, 0, 523, "Steel", bottom=True)
    m.box("Brick", 172, -283, 515, 354, 0, 698, "Roof", bottom=True)
    m.box("Concrete", 172, -283, 529, 370, 681, 728)
    if m.site["title"] == "Bottling Plant":
        for x, y, paint in ((307, 257, "Water"), (341, -216, "Red")):
            foot = 519 if y > 0 else 715
            unit = (1000-foot)/8
            m.profile(x, y, 10, [(foot, 67, ""), (foot+2*unit, 60, paint),
                      (foot+4*unit, 54, "White"), (foot+5*unit, 59, paint),
                      (foot+6*unit, 28, paint), (foot+7.6*unit, 25, paint),
                      (1000, 32, "Vermilion")])
    elif m.site["title"] == "Power Plant":
        for x in (74, 304):
            m.profile(x, 257, 10, [(511, 112, ""), (744, 74, "Concrete"),
                      (887, 92, "Paving"), (898, 99, "Red"), (899, 89, "Slate")])
    for x in (-315, -124):
        m.profile(x, 241, 10 if m.detail else 6, [(473, 74, ""), (647, 61, "Rust"),
                  (818, 47, "Red"), (866, 46, "White"), (939, 44, "Red"),
                  (978, 46, "White"), (998, 51, "Steel")])
        m.box("Rust", x, -347, 149, 168, 0, 282)
    if m.detail:
        for j in range(2 if m.site["title"] in ("Power Plant", "Bottling Plant") else 4):
            m.gable("Patina", "Glass", 44+107*j, 118, 93, 593, 517, 626)
        for x in (-405, -227, -58):
            m.beam("Steel", (x, 94, 537), (x, -309, 537), 39)
            m.beam("Steel", (x, -309, 537), (x, -309, 224), 39)
        m.box("Paving", 194, -460, 411, 75, 0, 64)


def _boat(m):
    q = [(-490,-171),(-340,-377),(224,-410),(481,-94),
         (481,94),(224,410),(-340,377),(-490,171)]
    m.solid("Rust", [(x*.94,y*.77) for x,y in q], 0, 239, "Wood", b=q, bottom=True)
    m.box("White", -46, 0, 381, 522, 226, 489)
    m.box("Water", -46, 0, 354, 491, 484, 589)
    m.box("Red", -46, 0, 413, 588, 583, 635)
    m.box("Steel", -166, 0, 24, 42, 626, 1000)
    m.box("Steel", -166, 0, 34, 417, 856, 885)
    if m.detail:
        for s in _BOTH:
            m.beam("White", (-166, s*191, 867), (-321, s*282, 229), 17)
            m.box("Rust", 273, s*166, 127, 172, 215, 336)


def _screen(m):
    for x in (-371, -124, 124, 371):
        m.box("Steel", x, -203, 38, 122, 0, 921)
        m.beam("Rust", (x, 438, 0), (x, -216, 789), 44, 89)
    m.box("Rust", 0, -277, 981, 132, 299, 989, bottom=True)
    m.box("White", 0, -351, 925, 33, 362, 935)
    m.box("Steel", 0, 204, 394, 417, 0, 175)


def _utility(m):
    key = m.site["key"]
    if key == "bunker":
        m.frustum("Concrete", 0, 89, 994, 817, 0, 802, .827, "Steel", bottom=True)
        m.box("Steel", 0, -238, 759, 418, 0, 715, "Rust")
        m.door(0, -451, 503, 8, 589, "Smoked")
        for x in (-321, 321):
            m.drum("Rust", x, 176, 66, 792, 1000, 8)
    elif key == "station":
        m.box("Brick", 0, 224, 862, 423, 0, 522, "Concrete", bottom=True)
        m.box("Red", 0, 138, 957, 663, 490, 578)
        for x in (-318, 318):
            m.box("White", x, -109, 52, 46, 0, 510)
            m.box("Red", x, -294, 87, 74, 0, 207)
        m.box("Steel", -93, 65, 42, 43, 556, 757)
        m.beam("Vermilion", (-304, 279, 643), (183, -313, 924), 156, 147)
        m.beam("White", (127, -243, 895), (282, -406, 989), 73)
        for side in _BOTH:
            m.beam("Red", (-141, 91, 715), (-259+153*side, 243+84*side, 582), 59)
    else:
        m.box("Brick", 0, 0, 906, 798, 0, 522, bottom=True)
        m.box("Glass", 0, 0, 845, 756, 510, 825)
        m.box("Red", 0, 0, 984, 890, 806, 937, "White", bottom=True)
        if m.detail:
            m.box("Steel", 215, 140, 213, 191, 927, 1000)
            m.portico(0, -415, 426, 142, 0, 449, 3)


def _wheel(m):
    # Surveyed wheel axis is local X. Keep the negative space between spokes.
    n = 24 if m.detail else 14
    def rim(t, x):
        return x, 461*cos(t), 527+444*sin(t)
    for x in _BOTH:
        for y in _BOTH:
            m.beam("Red", (406*x,356*y,0), (137*x,0,527), 46, 71)
        m.box("Concrete", x*366, 0, 154, 827, 0, 39)
    m.beam("Amber", (-271,0,527), (271,0,527), 128)
    for i in range(n):
        a, b = tau*i/n, tau*(i+1)/n
        for x in ((-124, 124) if m.detail else (0,)):
            m.beam("White", rim(a, x), rim(b, x), 21 if m.detail else 34)
        if i % 2 == 0:
            m.beam("Red", (0,0,527), rim(a, 0), 16 if m.detail else 23)
            m.beam("Amber", rim(a,-154), rim(a,154), 25)
            _, y, z = rim(a, 0)
            paint = ("Amber", "Vermilion", "Shoal", "Mint")[i//2 % 4]
            m.box(paint, 0, y, 261, 66, z-66, z-15, bottom=True)
            if m.detail:
                m.box("Water", 0, y, 212, 50, z-33, z+9)
                m.box("White", 0, y, 246, 60, z+5, z+19)


def _castle(m):
    m.box("Tan", 0, 0, 788, 790, 0, 321, "Concrete", bottom=True)
    m.box("White", 0, 0, 524, 479, 298, 556)
    m.gable("Patina", "White", 0, 0, 583, 514, 542, 723)
    m.door(0, -401, 192, 5, 248, "Smoked")
    for i, (x,y) in enumerate(((-349,-328),(349,-328),(369,339),(-369,339),(0,112))):
        k = (744, 669, 863, 813, 1000)[i]
        paint = "Red" if i % 2 else "Water"
        m.profile(x, y, 10 if m.detail else 6, [(0, 107, ""), (.54*k, 107, "White"),
                  (.59*k, 135, "Amber"), (.71*k, 128, "Fluted"), (.74*k, 148, "White"),
                  (.94*k, 21, paint), (k, 8, "Gold")])
        if m.detail:
            m.box("Vermilion", x+42, y, 94, 17, k*.938, k)
    if m.detail:
        _windows(m, -247, 371, 3, 443, 118)
        for x in range(-225, 226, 90):
            m.box("White", x, -369, 55, 69, 313, 368)


def _space(m):
    key = m.site["key"]
    n = 16 if m.detail else 8
    if key == "needle":
        m.profile(0,0,n,[(0,321,""),(84,277,"Glass"),(147,99,"White"),
                  (534,72,"Fluted"),(575,123,"Steel"),(649,411,"Patina"),
                  (675,449,"White"),(749,326,"Glass"),(782,191,"White"),
                  (791,68,"Amber"),(960,23,"Red"),(1000,9,"White")])
        for a in (0., tau/3, 2*tau/3):
            m.beam("White", (438*cos(a),438*sin(a),0),
                   (93*cos(a),93*sin(a),611), 48, 69)
        if m.detail:
            for i in range(12):
                a = i*tau/12
                m.beam("Steel", (448*cos(a),448*sin(a),678),
                       (319*cos(a),319*sin(a),752), 23)
    elif key == "rocket":
        m.profile(0,0,n,[(0,223,""),(123,188,"Rust"),(181,271,"Vermilion"),
                  (749,271,"White"),(838,232,"Amber"),(927,138,"Vermilion"),(1000,8,"Red")])
        for a in (0., tau/3., 2*tau/3.):
            m.beam("Red", (426*cos(a),426*sin(a),34),
                   (196*cos(a),196*sin(a),346), 116, 93)
        if m.detail:
            m.box("Water", 0,-259,153,44,592,694)
    elif key == "bottle":
        color = ("Water", "Red", "Green", "Amber")[m.site["ref"] % 4]
        m.profile(0,0,n,[(0,403,""),(49,463,color),(186,465,color),
                  (243,417,"White"),(484,374,"White"),(615,429,color),
                  (738,222,color),(896,177,color),(937,221,"White"),(991,216,"Vermilion")])
        for s in _BOTH:
            m.beam("Steel", (471*s,0,16), (378*s,0,238), 67)
    elif key == "dome":
        m.profile(0,0,n,[(0,389,""),(217,459,"Fluted"),(305,474,"Steel"),
                  (535,480,"Patina"),(728,401,"Mint"),(909,281,"Mint"),(1000,72,"White")])
    else:
        m.profile(0,0,n,[(0,247,""),(174,119,"Steel"),(343,212,"Water"),
                  (476,495,"Patina"),(554,495,"Amber"),(684,303,"White"),
                  (724,249,"Patina"),(873,187,"Glass"),(963,84,"Shoal"),(1000,43,"Mint")])
        for s in _BOTH:
            m.beam("Steel", (339*s,272,0), (244*s,196,424), 39)


def _mount(m):
    # An irregular oxidised mesa, stepped terraces and a glass lookout.
    count = 15 if m.detail else 9
    ridge = [(cos(tau*i/count)*k, sin(tau*i/count)*k)
             for i in range(count) for k in (.81+.19*((i*43+5)%17)/16,)]
    previous = None
    for z, r, dx, color in ((0,489,0,""), (117,495,0,"Rust"), (443,399,68,"Rock"),
                             (529,408,68,"Sand"), (674,284,53,"Rust"), (829,228,16,"Rock")):
        ring = [(dx+r*x,r*y) for x,y in ridge]
        if previous:
            m.ring(color, previous, low, ring, z)
        previous, low = ring, z
    for i, p in enumerate(previous):
        m.face("Paving", [(16,0,829),(*previous[i-1],829),(*p,829)])
    m.drum("White", -45, -145, 192, 738, 801, 14)
    m.drum("Glass", -45, -145, 157, 781, 891, 14)
    m.drum("Red", -45, -145, 203, 888, 937, 14, end=129, cap="White")
    m.box("Steel", 40, -34, 16, 16, 910, 1000)
    if m.detail:
        for i in range(5):
            m.beam("Steel", (-190, -447+i*48, 113+i*117),
                   (26, -397+i*48, 228+i*117), 16)
            m.beam("White", (26,-397+i*48,228+i*117),
                   (-190,-399+i*48,230+i*117), 17)


def _treehouse(m):
    m.profile(0,0,9,[(0,201,""),(291,112,"Wood"),(535,98,"Wood"),(872,43,"Rust")])
    for i in range(6):
        a = i*tau/6.
        x, y = 307*cos(a), 307*sin(a)
        m.beam("Wood", (0,0,344+i*36), (x,y,659+i*42), 61)
        m.drum("Green", x,y,167,618+i*42,728+i*42,7,end=121,cap="Patina")
    m.drum("Patina", 0, 0, 328, 842, 1000, 9, end=106, cap="Green")
    m.drum("Wood", 0, -100, 336, 452, 496, 10, bottom=True)
    m.box("Sand", 0,-211,361,312,482,631)
    m.gable("Red", "Wood", 0,-211,456,355,621,718)
    m.box("Rust", 0,-371,99,34,496,610)
    if m.detail:
        for i in range(14):
            a = i*.364
            m.box("Wood", 173*cos(a), 173*sin(a), 100, 88, 37*i, 37*i+21, angle=degrees(a))


def _manor(m):
    m.box("Tan", 0, 34, 847, 701, 0, 567, "Concrete", bottom=True)
    m.frustum("Slate", 0, 34, 892, 752, 556, 767, .63, "Steel")
    m.portico(-46, -312, 511, 248, 0, 313, 5)
    m.gable("Green", "White", -54, -305, 354, 288, 478, 835)
    m.box("White", -54, -303, 295, 251, 304, 511)
    m.door(-53, -433, 107, 332, 496, "Water")
    for s in _BOTH:
        x, y = s*329, -283 if s > 0 else 219
        m.drum("Fluted", x, y, 157, 0, 646, 8, cap="White")
        m.drum("White", x, y, 174, 624, 668, 8)
        m.drum("Green", x, y, 178, 662, 1000 if s > 0 else 869, 8, end=12)
    if m.detail:
        for s in _BOTH:
            m.box("Brick", s*207, 154, 69, 77, 636, 917)
            m.box("Concrete", s*207, 154, 86, 94, 902, 929)


def _venue(m):
    key = m.site["key"]
    if key == "gate":
        for s in _BOTH:
            m.box("Vermilion", s*382, 0, 159, 812, 0, 844, bottom=True)
            m.box("White", s*382, 0, 187, 928, 647, 702)
            m.frustum("Amber", s*382, 0, 193, 943, 829, 988, .47)
            m.box("Water", s*382, -408, 107, 52, 147, 511)
        m.box("Red", 0, 0, 814, 644, 601, 781, "White", bottom=True)
        m.box("White", 0, -327, 569, 42, 641, 727)
        m.box("Red", 0, -56, 249, 645, 737, 919)
        m.box("Amber", 0, -376, 189, 47, 815, 876)
        return
    if key == "stands":
        for i in range(6 if m.detail else 3):
            step = 1 if m.detail else 2
            m.box("Red" if i%2 else "Wood", 0, -430+149*i*step, 918, step*150,
                  0, 119+115*i*step, bottom=True)
        for s in _BOTH:
            m.box("Steel", s*416, 392, 43, 55, 0, 949)
        m.box("Green", 0, 178, 989, 598, 937, 994, bottom=True)
        return
    if key == "theatre":
        m.box("Brick", 0, 51, 978, 861, 0, 645, "Slate", bottom=True)
        m.box("Water", 0, -365, 838, 154, 0, 333)
        m.box("Red", 0, -392, 896, 211, 314, 451, "White", bottom=True)
        m.box("Amber", 0, -495, 806, 23, 353, 415)
        for x in (-112, 0, 112):
            m.box("White", x, -324, 103, 221, 419, 1000-1.09*abs(x))
            m.box("Vermilion", x, -442, 51, 21, 458, 958-1.09*abs(x))
        return
    # Cantilevered space-age pavilions and a saucer-shaped rooftop skylight.
    m.frustum("Smoked", 0, 0, 789, 728, 0, 525, 1.158, "White", bottom=True)
    m.box("White", 0, 0, 971, 921, 492, 587, "Steel", bottom=True)
    m.profile(0, 29, 12 if m.detail else 7, [(559, 335, ""), (631, 371, "Patina"),
              (747, 329, "Glass"), (889, 252, "Shoal"), (976, 75, "White")])
    for s in _BOTH:
        m.beam("White", (s*211,-427,21), (s*421,-427,536), 59)
    if m.detail:
        m.door(0,-412,185,0,321,"Slate")
        m.box("Amber", 0,-456,897,34,527,560)


def _park(m):
    key = m.site["key"]
    if key == "zoo":
        m.box("Concrete", 0, 0, 991, 935, 0, 169, "Scrub", bottom=True)
        for s in _BOTH:
            m.box("Steel", s*445, 0, 61, 887, 161, 987)
            m.box("Steel", 0, s*412, 904, 65, 927, 986)
        for x in (range(-376, 377, 94) if m.detail else (-318, 0, 318)):
            m.box("Steel", x, -414, 34, 32, 156, 966)
        m.box("Wood", 0, 277, 861, 284, 166, 682)
    elif key == "cups":
        count = 6 if m.detail else 3
        m.drum("Shoal", 0,0,484,0,119,16,cap="White",bottom=True)
        m.profile(0,0,8, [(112,87,""),(714,39,"Vermilion"),(805,163,"Amber"),
                           (924,93,"White"),(1000,17,"Red")])
        for i in range(count):
            color = ("Amber", "Mint", "Vermilion")[i%3]
            t = tau*i/count
            x, y = 322*cos(t),322*sin(t)
            m.drum(color, x, y, 79, 113, 358, 8, end=137, cap="Water")
            if m.detail:
                m.drum("White", x,y,142,341,379,8,cap="Water")
    elif key in ("stall", "market"):
        m.box("Wood", 0,0,830,733,0,279, "Sand", bottom=True)
        for s in _BOTH:
            for t in _BOTH:
                m.box("White", s*359, t*313, 59,60,244,669)
        m.box("Amber", 0,0,973,893,626,738,bottom=True)
        m.frustum("Red", 0,0,984,914,722,983,.23,"White")
        if m.detail:
            for x in range(-413, 414, 207):
                m.box("Vermilion", x, -419, 105, 83, 577, 737)
    elif key == "tram":
        m.box("Concrete", 0,0,986,950,0,468,"Paving",bottom=True)
        for y in (-309,309):
            for x in (-426,-193,0,193,426):
                m.box("White", x,y,32,104,424,919)
        m.box("Patina", 0,0,992,994,871,990,bottom=True)
        m.box("Slate", 0,0,995,221,458,512)
    else:
        n = 18 if m.detail else 10
        m.drum("Brick", 0,0,462,0,503,n,cap="Steel",bottom=True)
        m.drum("Glass", 0,0,423,493,816,n,cap="Slate")
        m.drum("Vermilion", 0,0,483,794,882,n,cap="Concrete")
        m.drum("White", 0,0,391,867,994,n,end=206,cap="Roof")
        m.portico(0,-373,491,217,0,339,4)
        if m.detail:
            for i in range(n):
                a = tau*i/n
                m.beam("Concrete", (441*cos(a),441*sin(a),474),
                       (412*cos(a),412*sin(a),803), 28)


class _SeatedDraft(_Draft):
    def face(self, mat, vertices, uv=None):
        # Square beam ends on inclined legs can project below the footing.
        if any(p[2] < 0. for p in vertices):
            vertices = [(x, y, max(0., z)) for x, y, z in vertices]
        super().face(mat, vertices, uv)


def emit(model, site, detailed=True):
    """Emit one registered miniature via model.face in native XY, local Z."""
    m = _SeatedDraft(model, site, detailed)
    m.frame(1000., 1000., 1000.)
    key = site["key"]
    if key in ("house", "mill", "barn", "chapel", "church", "candy"):
        _cottage(m)
    elif key in ("town", "shop", "frontier"):
        _store(m)
    elif key in ("works", "garage"):
        _works(m)
    elif key in ("hotel", "resort", "wing"):
        _hotel(m)
    elif key in ("watch", "turbine", "antenna", "silo"):
        _tower(m)
    elif key in ("bunker", "station", "diner"):
        _utility(m)
    elif key in ("rocket", "needle", "dome", "saucer", "bottle"):
        _space(m)
    elif key == "castle":
        _castle(m)
    elif key == "manor":
        _manor(m)
    elif key in ("gate", "stands", "theatre", "orbit", "pavilion"):
        _venue(m)
    elif key == "observatory":
        _observatory(m)
    elif key == "light":
        _light(m)
    elif key == "treehouse":
        _treehouse(m)
    elif key == "mount":
        _mount(m)
    elif key == "wheel":
        _wheel(m)
    elif key == "boat":
        _boat(m)
    elif key == "screen":
        _screen(m)
    else:
        _park(m)


class _Town(harbor_mesh.Batch):
    """Reuse the Commonwealth atlas packing with an independent transform."""
    def __init__(self, name, center, scale, base):
        kit.Model.__init__(self, name)
        self.cx, self.cy = center
        self.scale, self.base = scale, base
        self.pickup, self.rows = None, []
        self.origin = (0., 0., 0.)


def _context(region, terrain, survey, data, center, scale, height):
    if survey is None:
        survey = load(region, data)
    if region != survey.region or region != terrain.region:
        raise ValueError("Mismatched DLC region")
    if height is None:
        import dlc_ground
        def height(x, y):
            return dlc_ground.height(region, terrain, x, y)
    return survey, terrain.center if center is None else center, terrain.scale if scale is None else scale, height


def architecture(region, terrain, *, detailed=True, data=None, survey=None,
                 center=None, scale=None, height=None):
    """Yield one independent HarborTown XYZ/UV/normal triple per pickup.

    x, y, z and every vertex use absolute board units. Optional height accepts
    two native coordinates and returns an elevation in board units.
    """
    survey, center, scale, height = _context(region, terrain, survey, data, center, scale, height)
    for site in sites(survey, terrain, region, detailed):
        x, y, w, d = (site[k] for k in ("x", "y", "w", "d"))
        z = height(x, y)
        key = site["key"]
        foundation = None
        if key != "boat":
            corners = _rect(x, y, .787*w, .786*d, site["yaw"])
            feet = [height(*point) for point in corners]
            if terrain.wet(x, y) and key in {"house", "shop", "watch"}:
                z += 5.3
            z = max(z, max(feet)-.091*site["top"]*scale)
            if z-min(feet) > .28:
                foundation = (min(feet)-z-1)/scale
        else:
            z -= min(1.18,.026*site["top"]*scale)
        model = _Town(site["title"], center, scale, z)
        if foundation is not None:
            frame = _Draft(model, site, False)
            frame.frame(w, d, site["top"])
            frame.box("Rust" if key == "watch" else "Concrete", 0, 0,
                      .74*w, .745*d, foundation, .003*site["top"], bottom=True)
        emit(model, site, detailed)
        yield {"key": key, "title": site["title"], "ref": site["ref"],
               "x": (x-center[0])*scale, "y": (y-center[1])*scale, "z": z,
               "data": model.seal().data}


def _route_frame(model, detail, x=0., y=0., yaw=0.):
    site = dict(x=x, y=y, yaw=yaw, w=1., d=1., top=1.)
    frame = _Draft(model, site, detail)
    frame.frame(1, 1, 1)
    return frame


def _ribbon(m, a, b, tone, lift=0.):
    """Drape each half of the road independently across the triangulated land."""
    for i in range(len(a)-1):
        q = (a[i], b[i], b[i+1], a[i+1])
        if lift:
            q = [(x, y, z+lift) for x, y, z in q]
        for u, v, w in ((q[0],q[1],q[2]), (q[0],q[2],q[3])):
            if (v[0]-u[0])*(w[1]-u[1])-(w[0]-u[0])*(v[1]-u[1]) > 1.:
                m.face(tone, [u, v, w])


def _streets(m, segments, terrain, height):
    from harbor_roads import _street_path
    scale = m.model.scale
    for p in segments:
        name = _PREFIX.sub("", p.edid).lower()
        w, d, _ = p.dimensions
        if not _inside(terrain, *p.center[:2]) or w < 140 or d < 160:
            continue
        if abs(p.rx) > .55 or abs(p.ry) > .55:
            continue
        path, half = _street_path(name, p.bounds)
        path = list(path)
        if len(path) < 2:
            continue
        dirt = "dirt" in name
        striped = m.detail and not dirt and ("road1way" in name or "ruralroad" in name)
        half = min(half*p.scale, d*.49) * (.82 if dirt else .914)
        offset = (.57+.047*(p.ref % 7))/scale
        row = None
        for j in range(1, len(path)):
            a, b = path[j-1], path[j]
            steps = max(1, ceil(hypot(b[0]-a[0], b[1]-a[1])*p.scale/(247 if m.detail else 339)))
            for step in range(0 if j == 1 else 1, steps+1):
                u, v, dx, dy = (q+(r-q)*step/steps for q,r in zip(a,b))
                x, y, _ = p.transform(u, v, 0.)
                sample = terrain.sample(x, y)
                if not sample or (sample.wet and sample.water-sample.height > 65):
                    row = None
                    continue
                angle = radians(p.yaw)+atan2(dy, dx)
                lon, lat = -sin(angle)*half, cos(angle)*half
                section = [(x+t*lon, y+t*lat, height(x+t*lon,y+t*lat)/scale+offset)
                           for t in (-1, 0, 1)]
                if row:
                    _ribbon(m, row, section, "Dirt" if dirt else "Slate")
                    if striped and step % 2:
                        def dash(q):
                            return [tuple(a+(b-a)*.033 for a,b in zip(q[1], q[t])) for t in (0, 2)]
                        _ribbon(m, dash(row), dash(section), "Amber", .24/scale)
                row = section


def _piers(model, segments, terrain, height, detail):
    scale = model.scale
    seen = set()
    for p in segments:
        x, y, _ = p.center
        if not _inside(terrain, x, y) or abs(p.rx)+abs(p.ry) > .54:
            continue
        cell = (round(x/96), round(y/96))
        if cell in seen:
            continue
        seen.add(cell)
        w, d, _ = p.dimensions
        support = "Support" in p.edid or "Pylon" in p.edid
        if support:
            w = max(w, 260)
            d = 371 if "Pylon" in p.edid else 496
        if min(w,d) < 68.:
            continue
        bridge = p.subtype == "bridge"
        if bridge:
            w, d = max(w, d), min(999., w, d)
        # Native pier supports extend far below the water. Seat their new
        # posts on the rendered water line and keep the deck above them.
        land = [height(*q) for q in _rect(x, y, .771*w, .762*d, p.yaw)]
        base = height(x,y)
        z = (base+(13.4 if bridge else 5.18)+.076*(p.ref % 5))/scale
        z = max(z, max(land)/scale+4.)
        low = min([base]+land)/scale-.7
        m = _route_frame(model, detail, x, y, p.yaw)
        m.box("Concrete" if bridge else "Wood", 0,0,w,d,z-21,z, bottom=True)
        if bridge:
            for s in _BOTH:
                m.box("Steel", 0, s*d*.461, w, 44, z-8, z+79)
                m.box("Concrete", w*s*.302, 0, w*.112, d*.811, low, z-13)
        elif detail or support:
            for s in _BOTH:
                m.box("Rust", s*.36*w, s*.34*d, 37, 36, low, z+(61 if support else -11))


def _connect_coaster(parts):
    """Pair rail stations by axis and 3D proximity, including stacked turns."""
    choices = []
    for i, a in enumerate(parts):
        x, y, z = a.center
        for j in range(i+1, len(parts)):
            b = parts[j]
            u, v, h = b.center
            dx, dy, dz = u-x, v-y, h-z
            distance = hypot(dx, dy)
            if not 260. <= distance <= 1560. or abs(dz)>716:
                continue
            t = atan2(dy,dx)
            angle_a, angle_b = cos(t-radians(a.yaw)), cos(t-radians(b.yaw))
            if min(abs(angle_a),abs(angle_b)) < .615:
                continue
            score = distance+.51*abs(dz)+923*(2.-abs(angle_a)-abs(angle_b))
            choices.append((score, i, j, angle_a>0, angle_b<0))
    used = set()
    for _,i,j,e,f in sorted(choices):
        if (i,e) not in used and (j,f) not in used:
            used.update(((i,e),(j,f)))
            yield i,j


def _rail(m, segments, terrain, height, monorail, terminal):
    scale = m.model.scale
    parts = [p for p in segments if _inside(terrain, *p.center[:2])]
    if not parts:
        return
    if monorail:
        # Follow the measured pylon chain out from the platform. There is a
        # longer gap over the southern road where a support is absent.
        if terminal:
            x = terminal["x"]+.456*terminal["w"]
            y = terminal["y"]
        else:
            x, y = min((p.center[:2] for p in parts), key=lambda p:p[1])
        ordered = []
        while parts:
            p = min(parts, key=lambda q:hypot(q.center[0]-x, q.center[1]-y))
            parts.remove(p)
            ordered.append(p)
            x, y = p.center[:2]
        parts = ordered
        links = [(i-1,i) for i in range(1,len(parts))]
    else:
        links = list(_connect_coaster(parts))
    points = []
    for p in parts:
        x, y, z = p.center
        grade = height(x, y)/scale
        rise = 768. if monorail else min(2670., max(166., z-terrain.height(x, y)))
        points.append((x,y,grade+rise))
    if monorail and terminal:
        x, y = terminal["x"]+.456*terminal["w"], terminal["y"]
        points.append((x,y,height(x,y)/scale+.55*terminal["top"]))
        links.insert(0,(len(parts),0))
    connected = set()
    for i,j in links:
        a, b = points[i], points[j]
        if hypot(a[0]-b[0],a[1]-b[1]) > 3724.:
            continue
        connected.update((i,j))
        m.beam("Steel", a,b, 267 if monorail else 105, 122 if monorail else 51)
        rise = 64 if monorail else 26
        c, d = [(x,y,z+rise) for x,y,z in (a,b)]
        m.beam("White" if monorail else "Amber", c,d, 113 if monorail else 128, 36)
        if m.detail and not monorail:
            dx, dy = b[0]-a[0], b[1]-a[1]
            k = 91./hypot(dx,dy)
            for t in (.22, .53, .83):
                x,y,z = (u+(v-u)*t for u,v in zip(a,b))
                m.beam("Red", (x+k*dy,y-k*dx,z), (x-k*dy,y+k*dx,z), 35)
        if monorail and i == 3:
            # A single two-tone commuter car sits above the beam. It uses
            # the same slope as the track and no separate game references.
            ea, eb = [[u+(v-u)*t for u,v in zip(a,b)] for t in (.09,.91)]
            for z,w,h,mat in ((144,335,143,"Red"),(278,308,145,"Glass"),(363,340,54,"White")):
                m.beam(mat, (*ea[:2],ea[2]+z), (*eb[:2],eb[2]+z),w,h)
    for i in sorted(connected):
        if i >= len(parts):
            continue
        x,y,z = points[i]
        low = height(x,y)/scale-2
        yaw = parts[i].yaw
        if monorail:
            m.box("Concrete", x,y,151,223,low,z-105, angle=yaw)
            m.box("Paving", x,y,164,542,z-147,z-48, angle=yaw)
        else:
            m.box("Rust", x,y,56,61,low,z, angle=yaw)


def roads(region, terrain, *, detailed=True, data=None, survey=None,
          center=None, scale=None, height=None):
    """Yield absolute-board kit models for static routes, not pickup meshes."""
    survey, center, scale, height = _context(region, terrain, survey, data, center, scale, height)
    platforms = [p for p in survey.modules if p.subtype == "tram" and _inside(terrain, *p.center[:2])]
    terminal = _outline(platforms, "tram", 1050, yaw=0.) if platforms else None
    for suffix, kinds in (("Roads", ("street",)), ("Docks", ("pier", "bridge")),
                          ("Monorail", ("monorail",)), ("Coaster", ("coaster",))):
        segments = [p for p in survey.roads if p.subtype in kinds]
        if not segments:
            continue
        name = "Map"+region+("" if detailed else "Far")+suffix
        model = _Town(name, center, scale, 0.)
        frame = _route_frame(model, detailed)
        if suffix == "Roads":
            _streets(frame, segments, terrain, height)
        elif suffix == "Docks":
            _piers(model, segments, terrain, height, detailed)
        else:
            _rail(frame, segments, terrain, height, suffix == "Monorail", terminal)
        if model.rows:
            yield model.seal()
