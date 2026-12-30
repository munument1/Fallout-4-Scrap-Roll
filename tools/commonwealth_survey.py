"""Commonwealth placement survey for original Scrap Roll geometry.

Only Fallout4.esm is opened. No external asset files or archives are read.
Provide a Data directory with --data or FALLOUT4_DATA. The resulting SQLite
cache and diagnostics belong to the local build, never the game package.

    import commonwealth_survey as cs
    s = cs.load()
    for p in s.placements((6000, -22000, 33000, -2000), {"landmark", "bridge"}):
        print(p.edid, p.center, p.dimensions, p.yaw)
    for a in s.landmarks():
        print(a.name, a.x, a.y, a.z)

Coordinates and lengths are native game units. Placements are approximate
world-oriented boxes derived from OBND. A map marker is an interaction point,
not necessarily the center or elevation of the corresponding structure.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
from struct import Struct, unpack_from
import time
from typing import Iterator
import zlib

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/"build/survey"
VERSION = 2
DB = OUT/f"commonwealth-v{VERSION}.sqlite3"
COMMONWEALTH = 0x3C
CELL_SIZE = 4096
DEFAULT_DATA = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data")
BASE_GROUPS = {b"STAT", b"SCOL", b"MSTT", b"ACTI", b"TREE", b"FLOR", b"DOOR", b"PWAT"}
HEADER = Struct("<4s3I8x")
SUB = Struct("<4sH")
BOX = Struct("<6h")
TRANSFORM = Struct("<6f")
COMPRESSED = 0x40000
DISABLED = 0x800
DELETED = 0x20
WATER_SENTINEL = 1.e8


def resolve_source(data=None):
    path = Path(data or os.environ.get("FALLOUT4_DATA") or DEFAULT_DATA).expanduser()
    if path.is_dir():
        path = path/"Fallout4.esm"
    if not path.is_file() or path.name.casefold() != "fallout4.esm":
        raise FileNotFoundError("Pass --data or FALLOUT4_DATA pointing to Fallout 4's Data directory.")
    return path.resolve()


def _word(blob, pos=0):
    return unpack_from("<I", blob, pos)[0]


def _text(blob):
    return blob.rstrip(b"\0").decode("utf8", "replace")


def _fields(payload, wanted):
    """Select small fields, including the extended-length subrecord format."""
    i = 0
    found = {}
    extended = None
    while i < len(payload):
        key, size = SUB.unpack_from(payload, i)
        i += SUB.size
        if key == b"XXXX":
            extended = _word(payload, i)
            i += size
            continue
        if extended is not None:
            size, extended = extended, None
        if i+size > len(payload):
            raise ValueError("Truncated "+repr(key))
        if key in wanted:
            found[key] = payload[i:i+size]
        i += size
    return found


def _span(f, limit):
    start = f.tell()
    signature, size, field, kind = HEADER.unpack(f.read(HEADER.size))
    end = start+size+(0 if signature == b"GRUP" else HEADER.size)
    if not f.tell() <= end <= limit:
        raise ValueError(f"Bad ESM extent near {start:#x}")
    return signature, size, field, kind, end


def _payload(f, size, flags):
    blob = f.read(size)
    if flags & COMPRESSED:
        expected = _word(blob)
        blob = zlib.decompress(blob[4:])
        if len(blob) != expected:
            raise ValueError("Invalid compressed record")
    return blob


def _directory(f):
    size = os.fstat(f.fileno()).st_size
    kind, n, flags, _, end = _span(f, size)
    if kind != b"TES4":
        raise ValueError("Fallout4.esm has no TES4 file header")
    f.seek(end)
    spans = {}
    while f.tell() < size:
        kind, n, label, level, end = _span(f, size)
        if kind != b"GRUP" or level != 0:
            raise ValueError("Unexpected top-level record")
        spans[label.to_bytes(4, "little")] = (f.tell(), end)
        f.seek(end)
    return spans


def _world(f, directory):
    start, stop = directory[b"WRLD"]
    f.seek(start)
    stats = None
    while f.tell() < stop:
        sig, size, flags, fid, end = _span(f, stop)
        if sig == b"WRLD" and fid == COMMONWEALTH:
            d = _fields(_payload(f, size, flags), {b"EDID", b"DNAM"})
            if _text(d[b"EDID"]) != "Commonwealth":
                raise ValueError("Worldspace 0x3C is not the Commonwealth")
            land, water = unpack_from("<2f", d[b"DNAM"])
            stats = {"world": COMMONWEALTH, "default_land": land, "default_water": water}
        # Only a type-1 world-children group with the exact WRLD label is eligible.
        if sig == b"GRUP" and fid == 1 and flags == COMMONWEALTH and stats:
            return stats, f.tell(), end
        f.seek(end)
    raise ValueError("No Commonwealth exterior children found")


def _exteriors(f, stop, parent=0, group=1):
    while f.tell() < stop:
        sig, n, flags, fid, end = _span(f, stop)
        if sig == b"GRUP":
            if fid in (4, 5, 6, 8, 9, 10):
                owner = flags if fid in (6, 8, 9, 10) else parent
                yield from _exteriors(f, end, owner, fid)
            else:
                f.seek(end)
        elif sig in (b"CELL", b"REFR") and not flags & DELETED:
            yield sig, fid, flags, _payload(f, n, flags), parent, group
        else:
            f.seek(end)


FILTER = re.compile(r"pre[_ -]?war|chargen|mq101|dummy|unused|placeholder|editoronly|"
                    r"(?<![a-z])test(?:[0-9_]|$)|testcell|workshopborder|"
                    r"collisiononly|invisible|occlud|clipvolume|lodonly|"
                    r"loadscreen|^ls_|^delete|shadowcaster|navmesh|"
                    r"bloodsplatter|postermarker|^(?:fx|vfx)|dummyobject", re.I)
SMALL = re.compile(r"railing|grate|poster|decals?|stains?|skirtpiece|hangingvine|"
                   r"gutter|wires?|powercloth|cabling|walllamp|shadow|^sign|^trafficlight")
LANDMARKS = (
    ("bunker_hill", r"bunkerhillmonument"),
    ("old_north", r"^oldnorthchurch"),
    ("faneuil_hall", r"faneuilhall"),
    ("mass_fusion", r"massfusion|hitextelevatormf"),
    ("state_house", r"capitol|statehouse"),
    ("trinity_church", r"churchtrin|trinitychurch"),
    ("custom_house", r"customhouse"),
    ("trinity_tower", r"trinitytower"),
    ("boston_common", r"bostoncommon|^swan(?:roof|boat|pond)"),
    ("diamond_city", r"^dext|^diamond(?:stand|stadium|city|wall|power0|score)"),
    ("constitution", r"usscons(?:t|it)|constitution(?:hull|mast|deck|life)"),
    ("cit", r"^cit(?:buil|buld|buid|rotund|roof|2x|walkway|ruin)"),
    ("airport", r"^airport(?:tower|terminal|hangar|runway|jetway)"),
    ("castle", r"^castle(?:wall|radio|armory)"),
    ("red_rocket", r"^redrocket(?:fill|station|glowing)"),
    ("vault", r"vlt.*elevatorext|vault111(?:door|ext)"),
    ("stadium", r"^ecdstands|^fenway"),
    ("monument", r"lighthouse|water?tower|watertower|hancock|prydwenext|statueof|memorialstatue")
)
LANDMARK_PATTERNS = [(k, re.compile(p)) for k,p in LANDMARKS]


def classify(edid, model, kind, bounds):
    """Use labels and coarse extents only. Do not resolve a MODL file."""
    e = edid.casefold()
    path = model.casefold().replace("\\", "/")
    width, depth, height = (b-a for a,b in zip(bounds, bounds[3:]))
    span = max(width, depth)
    if not e or min(width, depth, height) < 0 or max(span, height) < 116:
        return None
    if FILTER.search(e) or FILTER.search(path) or path.startswith(("effects/", "markers/")):
        return None
    if path.startswith("lod/") or e.startswith("lod_") or re.search(r"(?<!no)(?<!has)lod[0-9]*$", e):
        # Bound-only proxies are a separate opt-in diagnostic for modular blocks.
        if span >= 480 and height >= 360:
            return "proxy", "district_shell", "distant"
        return None
    if path.startswith("water/") or re.match(r"water(?:256|512|1024|2048|4096)", e):
        if span >= 180 and height < 230:
            return "water", "river" if "river" in e else "lake" if "lake" in e else "plane", "water"
        return None
    if path.startswith("interiors/") and not e.startswith(("vlt", "redrocket")):
        return None
    if "skybridge" in e or "skybridge" in path:
        return "bridge", "skybridge", "aerial"
    if "/rrtracks/" in path or e.startswith(("rrtrack", "railtrack", "traintrack")):
        return "rail", "bridge" if "bridge" in e else "curve" if "curve" in e else "track", "railway"
    if e.startswith(("traincar", "boxcar", "trainengine", "subwaycar")):
        return "rail", "car", "railway"
    if "/roads/highway" in path or re.match(r"^hw(?:double|single|surface|onramp|offramp|glowing|pillar|support|ramp|pier)", e):
        role = ("support" if re.search("support|pillar|column|pier",e) else
                "ramp" if re.search("ramp|exit|trans",e) else "curve" if "curve" in e else
                "broken" if re.search("dmg|chunk|broken|damaged|endcap",e) else "deck")
        return "highway", role, "double" if "double" in e else "single"
    if "/roads/bridge/" in path or re.search(r"^(?:bridge|road.*bridge|tempbridge|culvertbridge|woodbridge|drawbridge|stonebridge|sanctuarybridge|northbridge|dn076drawbridge)", e):
        role = "support" if "support" in e else "broken" if re.search("rubble|damaged|broken",e) else "deck"
        return "bridge", role, "culvert" if "culvert" in e else "crossing"
    if (path.startswith("landscape/roads/") or
        re.match(r"^(?:ruralroad|sancroad|concordroad|rroad|road(?:[1-4]|str|alley|ramp|int|raised|s[ct]|cross|curve|end|shift|round|div|yfree|trans))",e)):
        if "junkwall" in e:
            return None
        family = next((v for v in ("alley","sanctuary","river","country","dirt","raised")
                       if "/"+v+"/" in path), "alley" if "alley" in e else "city")
        role = ("junction" if re.search("3way|4way|inty|intt|crossroad|junction",e) else
                "curve" if "curve" in e else "ramp" if "ramp" in e else
                "crosswalk" if "crosswalk" in e else "fragment" if "chunk" in e else "street")
        return "road", role, family
    if "/sidewalks/" in path or e.startswith(("swpark","swcurb","swfull","swcollege")):
        return "foundation", "sidewalk", "park" if "park" in e else "street"
    if "/retainingwall/" in path or "foundation" in e or e.startswith(("rwriv", "rwstone", "rwres")):
        return "foundation", "waterfront" if "river" in path or "rwriv" in e else "base", "retaining"
    if "/riverbeds/" in path or "/embankments/" in path:
        return "landscape", "riverbank", "terrain"
    if e.startswith("pierbeach"):
        return "dock", "pier", "quay"
    if path.startswith("landscape/trees/") or e.startswith(("tree_", "treeblasted", "treemaple", "treeforest")):
        return "landscape", "tree", "fallen" if re.search("fallen|stump",e) else "standing"
    if path.startswith("landscape/") and re.search("cliff|rock|mound|beach|dune|slope|crater|forest",path):
        return "landscape", "cliff" if "cliff" in path else "rock" if "rock" in path else "terrain", "terrain"
    if path.startswith("architecture/quarry/"):
        return "landscape", "quarry", "terrain"
    if SMALL.search(e) or "signs/" in path or "stains/" in path:
        return None
    for landmark, pattern in LANDMARK_PATTERNS:
        if pattern.search(e):
            return "landmark", landmark, "assembly" if kind == "SCOL" else "component"
    if "/pier/" in path or re.search("^(?:pier|dock|harbor|harbour|boardwalk|wharf|parkpier)",e):
        return "dock", "pier", "quay"
    if "/boats/" in path or re.search("^boat|^ship(?:hull|wreck|large)|^tugboat|^freighter|^barge|^fishingboat|^sailboat|^dn76ship",e):
        return "dock", "vessel", "ship"
    if e.startswith(("crane", "harborcrane", "portcrane", "shippingcrate", "shippingcontainer")):
        return "dock", "crane" if "crane" in e else "cargo", "port"
    if path.startswith("vehicles/automotive/") and span>211:
        return "vehicle", "bus" if "bus" in e else "truck" if "truck" in e else "car", "traffic"
    if kind == "SCOL" and re.match(r"^(?:concord(?:shell|house|block|museum)|housekprefab|bigbldg|bigbilding)", e):
        return "architecture", "building", "collection"
    if path.startswith("architecture/") or re.match(
            r"^(?:bld|building|church|financiald_|concordbldg|hitext|deco|wareh|hight(?:ech|ower)|wrhs|"
            r"theaterdistrict|waterfrontbuild|machine_(?:windmill|storage)|dam(?:sc|lock)|shack|housekit|res0|covenanthouse)", e):
        kit = next((v for v in ("hightech", "decokit", "shell", "neoclassical", "church", "smalltown",
                                  "residential","housekit","commercial","warehouse","parkinggarage","shacks",
                                  "metal","airport","scaffold","unique","diamondcity","buildings")
                    if "/"+v+"/" in path), "collection" if kind=="SCOL" else "other")
        if "interior/" in path or "dmgwall" in e and span<96:
            return None
        if kind=="SCOL" or ("story" in e and not re.search(r"win|wall|door", e)):
            role="building"
        elif re.search("roof|spire|parapet|coping|skylight", e):
            role="roof"
        elif re.search("floor|ceiling|deck",e):
            role="floor"
        elif re.search("column|pillar|beam|girder|structure|struture",e):
            role="support"
        elif re.search("wall|cor(?:ner|0[0-9])|win|panel|front|door|arch|facade",e):
            role="wall"
        elif max(width,depth)>470 and height>340:
            role="building"
        else:
            role="module"
        return "architecture",role,kit
    if kind == "SCOL" and span >= 380 and height >= 380:
        # Expose ambiguous collections without turning a machine or a cluster
        # of trees into an occupied city block by default.
        if not re.search(r"^tree|^dirtslope|^loading|^highwaysign|^craterrim|^ls|_test|^temp", e):
            return "assembly", "unassigned", "collection"
    return None


def _rotation(rx, ry, rz):
    # Fallout stores clockwise angles in radians. The columns of this matrix
    # are the local X, Y and Z axes expressed in the east / north / up frame.
    a, b, c = math.cos(rx), math.cos(ry), math.cos(rz)
    i, j, k = -math.sin(rx), -math.sin(ry), -math.sin(rz)
    return ((b*c, c*j*i-k*a, c*j*a+k*i),
            (b*k, k*j*i+c*a, k*j*a-c*i),
            (-j, b*i, b*a))


def _aabb(bounds, transform, scale):
    x, y, z, rx, ry, rz = transform
    xx, yy, zz, ux, uy, uz = bounds
    cx, cy, cz = (xx+ux)*.5*scale, (yy+uy)*.5*scale, (zz+uz)*.5*scale
    ex, ey, ez = (ux-xx)*.5*scale, (uy-yy)*.5*scale, (uz-zz)*.5*scale
    low, high = [], []
    for (a,b,c), t in zip(_rotation(rx, ry, rz), (x,y,z)):
        mid = a*cx+b*cy+c*cz+t
        ext = abs(a)*ex+abs(b)*ey+abs(c)*ez
        low.append(mid-ext)
        high.append(mid+ext)
    return (*low,*high)


@dataclass(frozen=True, slots=True)
class Placement:
    ref: int
    base: int
    cell: int
    flags: int
    enable_parent: int
    x: float
    y: float
    z: float
    rx: float
    ry: float
    rz: float
    scale: float
    world_bounds: tuple
    edid: str
    kind: str
    category: str
    subtype: str
    kit: str
    bounds: tuple

    @property
    def origin(self):
        return self.x, self.y, self.z

    @property
    def center(self):
        b = self.world_bounds
        return (b[0]+b[3])*.5, (b[1]+b[4])*.5, (b[2]+b[5])*.5

    @property
    def dimensions(self):
        """Scaled local dimensions. Apply yaw once to a box of these sizes."""
        b = self.bounds
        return (b[3]-b[0])*self.scale, (b[4]-b[1])*self.scale, (b[5]-b[2])*self.scale

    @property
    def yaw(self):
        return -math.degrees(self.rz)

    @property
    def disabled(self):
        return bool(self.flags & DISABLED)

    def transform(self, x, y, z):
        """Transform unscaled local coordinates, including any off-center pivot."""
        return tuple(t+self.scale*(a*x+b*y+c*z)
                     for (a,b,c), t in zip(_rotation(self.rx,self.ry,self.rz), self.origin))


@dataclass(frozen=True, slots=True)
class Landmark:
    ref: int
    name: str
    x: float
    y: float
    z: float
    icon: int
    flags: int
    source: str

    @property
    def disabled(self):
        return bool(self.flags & DISABLED)


@dataclass(frozen=True, slots=True)
class Cell:
    ref: int
    grid_x: int
    grid_y: int
    name: str
    location: str
    water: float | None
    flags: int


class Survey:
    def __init__(self, path):
        self.path = Path(path)
        self.db = sqlite3.connect(self.path.resolve().as_uri()+"?mode=ro", uri=True)
        self.db.execute("PRAGMA cache_size=-4096")
        self.meta = json.loads(self.db.execute("SELECT data FROM summary").fetchone()[0])
        self.bases = {r[0]: (*r[1:6],r[6:]) for r in self.db.execute("SELECT * FROM bases")}

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def placements(self, bounds=None, categories=None, *, include_disabled=False,
                   subtypes=None, kits=None) -> Iterator[Placement]:
        """Stream world boxes intersecting (xmin,ymin,xmax,ymax), edges included.

        Explicitly select 'proxy' to inspect distant building envelopes. The
        ordinary stream omits proxies and initially disabled references. A
        nonzero enable_parent indicates quest-dependent visibility.
        """
        where, args = [], []
        if not include_disabled:
            where.append("(r.flags & 2048)=0")
        if categories is None:
            where.append("b.category!='proxy'")
        if bounds is not None:
            x0, y0, x1, y1 = bounds
            if x1<x0 or y1<y0:
                raise ValueError("Use (xmin,ymin,xmax,ymax) bounds")
            where.append("r.xmax>=? AND r.ymax>=? AND r.xmin<=? AND r.ymin<=?")
            args.extend((float(x0),float(y0),float(x1),float(y1)))
        for field, seq in (("category",categories), ("subtype",subtypes), ("kit",kits)):
            if seq is None:
                continue
            values = (seq,) if isinstance(seq,str) else tuple(sorted(seq))
            if not values:
                return
            where.append(f"b.{field} IN ({','.join('?' for _ in values)})")
            args.extend(values)
        sql = "SELECT r.* FROM placements r JOIN bases b ON b.base=r.base"
        if where:
            sql += " WHERE "+" AND ".join(where)
        for row in self.db.execute(sql+" ORDER BY r.ref", args):
            yield Placement(*row[:12], row[12:18], *self.bases[row[1]])

    def get(self, ref):
        row = self.db.execute("SELECT * FROM placements WHERE ref=?", (int(ref),)).fetchone()
        if row:
            return Placement(*row[:12], row[12:18], *self.bases[row[1]])
        return None

    def landmarks(self, bounds=None, *, include_disabled=True, anchors=True) -> Iterator[Landmark]:
        """Map-marker records plus specifically identified exterior anchors."""
        for row in self.db.execute("SELECT * FROM landmarks ORDER BY ref"):
            a = Landmark(*row)
            if not include_disabled and a.disabled:
                continue
            if not anchors and a.source == "anchor":
                continue
            if bounds is None or (bounds[0]<=a.x<=bounds[2] and bounds[1]<=a.y<=bounds[3]):
                yield a

    def cells(self) -> Iterator[Cell]:
        for row in self.db.execute("SELECT * FROM cells ORDER BY grid_y,grid_x"):
            yield Cell(*row)


def _schema(c):
    c.executescript("""
    PRAGMA synchronous = OFF;
    PRAGMA journal_mode = OFF;
    PRAGMA temp_store = FILE;
    PRAGMA cache_size = -4096;
    CREATE TABLE summary(data TEXT);
    CREATE TABLE bases(base INTEGER PRIMARY KEY, edid TEXT, kind TEXT, category TEXT,
        subtype TEXT, kit TEXT, xmin INTEGER, ymin INTEGER, zmin INTEGER,
        xmax INTEGER, ymax INTEGER, zmax INTEGER);
    CREATE TABLE placements(ref INTEGER PRIMARY KEY, base INTEGER, cell INTEGER, flags INTEGER,
        enable_parent INTEGER, x REAL, y REAL, z REAL, rx REAL, ry REAL, rz REAL, scale REAL,
        xmin REAL, ymin REAL, zmin REAL, xmax REAL, ymax REAL, zmax REAL);
    CREATE TABLE landmarks(ref INTEGER PRIMARY KEY, name TEXT, x REAL, y REAL, z REAL,
        icon INTEGER, flags INTEGER, source TEXT);
    CREATE TABLE cells(ref INTEGER PRIMARY KEY, grid_x INTEGER, grid_y INTEGER,
        name TEXT, location TEXT, water REAL, flags INTEGER);
    """)


def _catalog(f, directory, db, counts):
    bases, locations, labels = {}, {}, {}
    for kind in sorted((BASE_GROUPS | {b"LCTN"}) & directory.keys()):
        start, stop = directory[kind]
        f.seek(start)
        while f.tell()<stop:
            sig, size, flags, fid, end = _span(f, stop)
            if sig!=kind or flags & DELETED:
                f.seek(end)
                continue
            d = _fields(_payload(f, size, flags), {b"EDID", b"FULL", b"MODL", b"OBND"})
            ed = _text(d.get(b"EDID",b""))
            if kind == b"LCTN":
                locations[fid] = ed
                if b"FULL" in d and ed:
                    labels[d[b"FULL"]] = ed
                continue
            counts["base_forms_examined"] += 1
            if len(d.get(b"OBND",b"")) != BOX.size:
                continue
            model = _text(d.get(b"MODL",b""))
            if not model:
                continue
            if FILTER.search(ed) or FILTER.search(model):
                counts["filtered_prewar_helpers_and_nonvisual"] += 1
                continue
            b = BOX.unpack(d[b"OBND"])
            family = classify(ed, model, kind.decode(), b)
            if family:
                bases[fid] = b
                db.execute("INSERT INTO bases VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                           (fid, ed, kind.decode(), *family, *b))
    counts["classified_bases"] = len(bases)
    return bases, locations, labels


ANCHOR = re.compile(r"diamondcityworldlocationmarker|diamondcityextentranceload|"
                    r"goodneighborcommonwealthexit|massfusion(?:buildingroof|z1marker)|"
                    r"faneuil.*(?:door|exit)|bostoncommonvertibird|statehouse.*(?:door|marker)|"
                    r"vault111.*(?:exit|entrance|worldlocation)|^DN131_SwanRotationHeadingMarker|"
                    r"^MQ102DiamondCityMarker|instituteendgamemassfusionmarker|"
                    r"^trinitytower.*(?:marker|door)|^oldnorthchurch.*door",re.I)
REF_FIELDS = {b"NAME", b"DATA", b"XSCL", b"XESP", b"EDID", b"XMRK", b"TNAM", b"FULL", b"XLKR"}
CELL_FIELDS = {b"EDID", b"XCLC", b"XCLW", b"DATA", b"XLCN"}


def _collect(f, stop, db, bases, locations, labels, counts):
    markers, names, batch = [], {}, []
    put = "INSERT INTO placements VALUES ("+",".join("?"*18)+")"
    for sig, ref, flags, blob, cell, group in _exteriors(f, stop):
        if sig == b"CELL":
            if flags & 0x400:
                continue
            d = _fields(blob, CELL_FIELDS)
            if b"XCLC" not in d:
                continue
            gx,gy = unpack_from("<2i", d[b"XCLC"])
            name = _text(d.get(b"EDID", b""))
            data = int.from_bytes(d.get(b"DATA",b""), "little")
            loc = locations.get(_word(d[b"XLCN"]) if b"XLCN" in d else 0, "")
            water = unpack_from("<f",d[b"XCLW"])[0] if b"XCLW" in d else None
            if water is not None and (not math.isfinite(water) or abs(water)>WATER_SENTINEL):
                water = None
            db.execute("INSERT INTO cells VALUES (?,?,?,?,?,?,?)", (ref,gx,gy,name,loc,water,data))
            counts["exterior_cells"] += 1
            continue
        counts["references_examined"] += 1
        # The common unnamed temporary REFR starts with NAME. Skip unrelated
        # bases before allocating any field dictionary or coordinate tuples.
        if group != 8 and blob.startswith(b"NAME\x04\x00") and _word(blob,6) not in bases:
            if b"XMRK" not in blob:
                continue
        d = _fields(blob, REF_FIELDS)
        if len(d.get(b"NAME",b""))!=4 or len(d.get(b"DATA",b""))!=TRANSFORM.size:
            continue
        base = _word(d[b"NAME"])
        ed = _text(d.get(b"EDID", b""))
        if ed and group==8:
            names[ref] = ed
        if b"XMRK" in d:
            xyz = unpack_from("<3f", d[b"DATA"])
            icon = int.from_bytes(d.get(b"TNAM",b""), "little")
            linked = d.get(b"XLKR",b"")
            linked = _word(linked,len(linked)-4) if len(linked)>=4 else 0
            markers.append((ref, ed, xyz, icon, flags, d.get(b"FULL"), linked))
        elif ed and ANCHOR.search(ed) and not FILTER.search(ed):
            db.execute("INSERT INTO landmarks VALUES (?,?,?,?,?,?,?,?)",
                       (ref, ed, *unpack_from("<3f", d[b"DATA"]), -1, flags, "anchor"))
            counts["supplemental_anchors"] += 1
        b = bases.get(base)
        if b is None or (ed and FILTER.search(ed)):
            continue
        tr = TRANSFORM.unpack(d[b"DATA"])
        scale = unpack_from("<f", d[b"XSCL"])[0] if b"XSCL" in d else 1.
        if not (math.isfinite(scale) and scale>0 and all(map(math.isfinite,tr))):
            counts["invalid_transforms"] += 1
            continue
        ep = _word(d[b"XESP"]) if b"XESP" in d else 0
        batch.append((ref,base,cell,flags,ep,*tr,scale,*_aabb(b,tr,scale)))
        if len(batch)>=1536:
            db.executemany(put, batch)
            batch.clear()
    if batch:
        db.executemany(put, batch)
    for ref, ed, xyz, icon, flags, title, link in markers:
        if ed:
            name, origin = ed, "map_marker"
        elif link and link in names:
            name, origin = names[link], "linked_heading"
        elif title and title in labels:
            name, origin = labels[title], "location_title_id"
        else:
            name, origin = f"MapMarker_{ref:08X}", "unnamed"
        db.execute("INSERT INTO landmarks VALUES (?,?,?,?,?,?,?,?)",
                   (ref, name, *xyz, icon, flags, origin))
        counts["map_markers"] += 1
        if origin=="unnamed":
            counts["unnamed_markers"] += 1



def _stamp(path):
    stat = path.stat()
    return [stat.st_size, stat.st_mtime_ns, VERSION]


def build(data=None):
    """Stream the installed ESM into a local cache. One writer, immutable inputs."""
    source = resolve_source(data)
    stamp = _stamp(source)
    OUT.mkdir(exist_ok=True, parents=True)
    temp = OUT/f".survey-{os.getpid()}-{time.time_ns()}.sqlite3"
    db = sqlite3.connect(temp)
    stats = Counter()
    try:
        _schema(db)
        with source.open("rb",buffering=1024*1024) as f:
            digest = hashlib.file_digest(f,"sha256").hexdigest()
            f.seek(0)
            directory = _directory(f)
            bases, locations, labels = _catalog(f, directory, db, stats)
            meta, start, end = _world(f, directory)
            f.seek(start)
            _collect(f, end, db, bases, locations, labels, stats)
        db.execute("CREATE INDEX by_base ON placements(base)")
        db.execute("CREATE INDEX by_category ON bases(category,subtype)")
        db.execute("CREATE INDEX by_xmax ON placements(xmax)")
        stats["surveyed_placements"] = db.execute("SELECT count(*) FROM placements").fetchone()[0]
        stats["initially_disabled"] = db.execute("SELECT count(*) FROM placements WHERE flags & 2048").fetchone()[0]
        stats["linked_enable"] = db.execute("SELECT count(*) FROM placements WHERE enable_parent<>0").fetchone()[0]
        categories = dict(db.execute("""
            SELECT b.category,count(*) FROM placements r JOIN bases b USING(base)
            WHERE (r.flags & 2048)=0 GROUP BY b.category ORDER BY b.category
        """))
        cells = db.execute("SELECT min(grid_x),min(grid_y),max(grid_x),max(grid_y) FROM cells").fetchone()
        meta.update(source="Fallout4.esm", stamp=stamp, sha256=digest, counts=dict(stats),
                    enabled_categories=categories, cell_bounds_inclusive=list(cells),
                    notes=["Commonwealth WRLD 0x0000003C only. Coordinates are native game units.",
                           "OBND dimensions are coarse estimates, including foundations below ground.",
                           "Clockwise angles in radians. Yaw returned in counterclockwise degrees.",
                           "Disabled references and visual proxies are excluded from placements by default.",
                           "Enable-parent and quest states vary with play. This survey does not simulate quests.",
                           "Cell water is the explicit XCLW override. World default is stored separately.",
                           "Markers describe visits or interactions. They are not exact building pivots."])
        if not stats["surveyed_placements"] or not stats["map_markers"] or not stats["exterior_cells"]:
            raise ValueError("Incomplete world survey")
        db.execute("INSERT INTO summary VALUES (?)", (json.dumps(meta),))
        db.commit()
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok" or _stamp(source)!=stamp:
            raise ValueError("Source changed or incomplete cache")
    except BaseException:
        db.close()
        temp.unlink(missing_ok=True)
        raise
    db.close()
    temp.replace(DB)
    return Survey(DB)


def load(data=None, *, rebuild=False):
    """Return a low-memory read-only view. Reuse only an up-to-date local cache."""
    path = resolve_source(data)
    if not rebuild and DB.is_file():
        cache = Survey(DB)
        if cache.meta["stamp"]==_stamp(path):
            return cache
        cache.close()
    return build(path)


def reports(s):
    (OUT/"summary.json").write_text(json.dumps(s.meta, indent=2)+"\n", encoding="utf8")
    with (OUT/"landmarks.csv").open("w", newline="", encoding="utf8") as file:
        w = csv.writer(file)
        w.writerow(["ref","name","x","y","z","icon","disabled","source"])
        for a in s.landmarks():
            w.writerow([f"{a.ref:08X}", a.name, *(round(v,3) for v in (a.x,a.y,a.z)),
                        a.icon,int(a.disabled),a.source])
    with (OUT/"bases.csv").open("w", newline="", encoding="utf8") as file:
        writer = csv.writer(file)
        writer.writerow(["base","edid","kind","category","subtype","kit","xmin","ymin","zmin",
                         "xmax","ymax","zmax","references"])
        for row in s.db.execute("""
            SELECT b.*,count(*) FROM bases b JOIN placements r USING(base)
            WHERE (r.flags & 2048)=0 GROUP BY b.base ORDER BY 13 DESC,b.base
        """):
            writer.writerow([f"{row[0]:08X}",*row[1:]])
    with (OUT/"structures.csv").open("w", newline="", encoding="utf8") as file:
        writer = csv.writer(file)
        writer.writerow(["ref","edid","subtype","x","y","z","width","depth","height",
                         "yaw_ccw","xmin","ymin","zmin","xmax","ymax","zmax"])
        for p in s.placements(categories={"landmark","proxy"}):
            writer.writerow([f"{p.ref:08X}",p.edid,p.subtype,
                             *(round(v,3)for v in (*p.center,*p.dimensions,p.yaw,*p.world_bounds))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,help="Fallout 4 Data directory or Fallout4.esm")
    parser.add_argument("--rebuild",action="store_true")
    args = parser.parse_args()
    with load(args.data,rebuild=args.rebuild) as survey:
        reports(survey)
        print(json.dumps(survey.meta,indent=2),flush=True)


if __name__=="__main__":
    main()
