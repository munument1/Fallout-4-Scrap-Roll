"""Rebuild and verify the offline Boston coastline and the minimum enclosing disk.

Normal builds only use art/boston-land.json. Optional raw input is the published
MassGIS TOWNSSURVEY shapefile archive described in docs/SCALE.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from struct import unpack_from as scan
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUTLINE = ROOT / "art/boston-land.json"
CREDIT = "MassGIS (Bureau of Geographic Information), Commonwealth of Massachusetts EOTSS"
SOURCE = "https://www.mass.gov/info-details/massgis-data-municipalities"
ARCHIVE = "https://s3.us-east-1.amazonaws.com/download.massgis.digital.mass.gov/shapefiles/state/townssurvey_shp.zip"
SHA = "fa28c827471a88698ec0bfc7ce11b6957cfbf93f4e1e15c980e8d04410a9537d"


def read_land(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA:
        raise ValueError("Different archive version. Verify its fields, CRS and coastline before updating.")
    with zipfile.ZipFile(archive) as zf:
        db,shp,shx,prj = (zf.read("TOWNSSURVEY_POLY." + ext) for ext in ("dbf","shp","shx","prj"))
    assert b"FIPS_2001" in prj and b'UNIT["Meter",1.0]' in prj
    count,first,size = scan("<IHH",db,4)
    cols = [(db[i:i+11].split(b"\0")[0].decode(),db[i+16]) for i in range(32,first-1,32)]
    land,islands,excluded = [],0,0
    for i in range(count):
        off = first+i*size
        if db[off] == 42:
            continue
        off += 1
        row = {}
        for key,n in cols:
            row[key] = db[off:off+n].strip().decode("latin1")
            off += n
        if row["TOWN"] != "BOSTON":
            continue
        assert row["TOWN_ID"] == "35" and row["COASTAL_PO"] in ("YES","NO")
        if row["COASTAL_PO"] != "NO":  # DBF truncates COASTAL_POLY to ten letters.
            excluded += 1
            continue
        islands += int(row["ISLAND"])
        offset = scan(">i",shx,100+i*8)[0]*2+8
        assert scan("<i",shp,offset)[0] == 5
        parts,total = scan("<II",shp,offset+36)
        assert parts == 1 and scan("<I",shp,offset+44)[0] == 0
        ring = [scan("<dd",shp,offset+48+16*k) for k in range(total)]
        assert ring[0] == ring[-1]
        land.append(ring[:-1])
    assert (len(land),islands,excluded) == (26,16,1)
    return land,islands,excluded


def hull(points):
    points = sorted(set(points))
    def half(seq):
        out = []
        for x, y in seq:
            while len(out) >= 2:
                a,b = out[-2]
                u,v = out[-1]
                if (u-a)*(y-b) > (v-b)*(x-a):
                    break
                out.pop()
            out.append((x,y))
        return out[:-1]
    return half(points) + half(reversed(points))


def smallest(points):
    """A minimum disk is determined by two antipodes or three support points."""
    from itertools import combinations
    from math import dist
    boundary = hull(points)
    a,b = max(combinations(boundary, 2), key=lambda pair: dist(*pair))
    middle = ((a[0]+b[0])/2, (a[1]+b[1])/2)
    def encloses(c,r):
        return all(dist(p,c) <= r+1e-6 for p in boundary)
    if encloses(middle, dist(a,b)/2):
        return middle,dist(a,b),[a,b]
    best = float("inf")
    for a,b,c in combinations(boundary, 3):
        u,v = b[0]-a[0], b[1]-a[1]
        x,y = c[0]-a[0], c[1]-a[1]
        denom = 2*(u*y-x*v)
        if abs(denom) < 1e-8:
            continue
        e,f = u*u+v*v, x*x+y*y
        centre = a[0]+(y*e-v*f)/denom, a[1]+(u*f-x*e)/denom
        r = dist(a,centre)
        if r < best and encloses(centre,r):
            result = centre,2*r,[a,b,c]
            best = r
    return result


def dev2(p,a,b):
    u,v = b[0]-a[0],b[1]-a[1]
    x,y = p[0]-a[0],p[1]-a[1]
    t = max(0,min(1,(x*u+y*v)/max(1e-16,u*u+v*v)))
    return (x-t*u)**2 + (y-t*v)**2


def simplify(ring,tolerance,anchors):
    """Retain all support points. Split closed paths before line simplification."""
    def line(pts):
        if len(pts) < 3:
            return pts[:1]
        err,k = max((dev2(pts[j],pts[0],pts[-1]),j) for j in range(1,len(pts)-1))
        if err <= tolerance*tolerance:
            return pts[:1]
        return line(pts[:k+1])+line(pts[k:])
    other = max(range(len(ring)),key=lambda j: math.dist(ring[0],ring[j]))
    cuts = sorted({0,other,len(ring)} | {i for i,p in enumerate(ring) if p in anchors})
    pts = ring+ring[:1]
    return [p for i,j in zip(cuts,cuts[1:]) for p in line(pts[i:j+1])]


def area(ring):
    return .5*sum(a*d-b*c for (a,b),(c,d) in zip(ring,ring[1:]+ring[:1]))


def crosses(ring):
    def left(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1]) > (b[1]-a[1])*(c[0]-a[0])
    edges = list(zip(ring,ring[1:]+ring[:1]))
    for i,(a,b) in enumerate(edges):
        for c,d in edges[i+2:]:
            if a != d and left(a,b,c) != left(a,b,d) and left(c,d,a) != left(c,d,b):
                return True
    return False


def build(archive):
    rings,islands,excluded = read_land(archive)
    allpts = [p for r in rings for p in r]
    centre,diameter,support = smallest(allpts)
    def relative(p):
        return [round(v-c,3) for v,c in zip(p,centre)]
    assert all(math.dist(centre,p) <= diameter/2+1e-6 for p in allpts)
    outlines = []
    for r in sorted(rings,key=lambda r: -abs(area(r))):
        tol = min(62., math.sqrt(abs(area(r)))*.035)
        for _ in range(10):
            poly = [relative(p) for p in simplify(r,tol,support)]
            if len(poly) >= 3 and not crosses(poly) and abs(area(poly)/area(r)-1)<.08:
                break
            tol *= .72
        else:
            raise RuntimeError("Invalid simplified coastline")
        outlines.append(poly)
    return dict(credit=CREDIT, source=SOURCE, version="May 2024", archive=ARCHIVE,
                sha256=SHA, layer="TOWNSSURVEY_POLY", query="TOWN = 'BOSTON' AND COASTAL_PO = 'NO'",
                crs="NAD83 Massachusetts Mainland, metres, +X east +Y north",
                polygons=len(rings), islands=islands, water_polygons_excluded=excluded,
                vertices=len(allpts), hull_vertices=len(hull(allpts)),
                centre_state_plane_m=[round(v,5) for v in centre],
                diameter_m=round(diameter,6), gate_m=math.ceil(diameter/10)*10,
                support_m=[relative(p) for p in support],
                # Approximate decorative positions only, independent of the diameter calculation.
                anchors_m={"downtown":[-2400,4020],"common":[-3000,3500],"harbor":[-1220,3760]},
                rings_m=outlines)


def verify(data):
    assert data["credit"]==CREDIT and data["sha256"]==SHA
    assert (data["polygons"],data["islands"],data["water_polygons_excluded"],data["vertices"])==(26,16,1,17971)
    rings = data["rings_m"]
    assert len(rings)==data["polygons"]
    assert all(len(r)>=3 and area(r)<0 and not crosses(r) for r in rings)
    coords = [tuple(p) for r in rings for p in r]
    assert all(tuple(p) in coords for p in data["support_m"])
    c,d,_ = smallest(coords)
    assert math.hypot(*c) < .002 and abs(d-data["diameter_m"]) < .002
    assert data["gate_m"]==math.ceil(d/10)*10 and max(math.hypot(*p) for p in coords)<=data["gate_m"]/2
    return data


def source():
    return json.loads(OUTLINE.read_text("utf8"))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--from-zip",type=Path,help="Recompute from an existing MassGIS archive")
    cli.add_argument("--check",action="store_true",help="Compare optional regeneration to the bundled file")
    cli.add_argument("--out",type=Path,default=OUTLINE)
    args = cli.parse_args()
    if args.from_zip:
        data=verify(build(args.from_zip))
        if args.check:
            assert data==json.loads(args.out.read_text("utf8"))
        else:
            args.out.parent.mkdir(parents=True,exist_ok=True)
            args.out.write_text(json.dumps(data,ensure_ascii=True,separators=(",",":"))+"\n","utf8")
    else:
        data=verify(json.loads(args.out.read_text("utf8")))
    print(f"{data['polygons']} polygons, {data['vertices']} source points, {sum(map(len,data['rings_m']))} display points, "
          f"minimum disk {data['diameter_m']:.6f} m, Boston gate {data['gate_m']} m")


if __name__=="__main__":
    main()
