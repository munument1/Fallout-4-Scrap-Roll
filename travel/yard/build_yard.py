"""Build the seven collection maps and their shared sky in ScrapRollYard.esp."""
from dataclasses import dataclass
import hashlib
import json
import math
import struct
from inspect_yard import DATA, ROOT, BA2, Nif, data, number, text

OUT = ROOT / "standalone/Data/ScrapRollYard.esp"
# Keep the sky's original local ID. Lower IDs stay vacant.
SKY = 0x01000803
GROUND = 0x1798EE
BOX, XMARK, COCMARK = 0x21, 0x34, 0x32
WEATHER, IMAGE = 0x2B52A,0x17161E
PI = math.pi
P = struct.pack
U = lambda x:P("<I",x)
Z = lambda s:s.encode("ascii")+b"\0"
EXPECTED = {GROUND:"SWflat4x4_01",BOX:"CollisionMarker",XMARK:"XMarkerHeading",COCMARK:"COCMarkerHeading",
            WEATHER:"CommonwealthClear",IMAGE:"DefaultImageSpaceF4LUT"}

@dataclass(frozen=True)
class Piece:
    base: int
    x: float
    y: float
    z: float
    yaw: float = 0.
    scale: float = 1.
    dimensions: tuple = ()

def sub(k,b):
    return P("<4sH",k.encode(),len(b))+b

def record(k,uid,b,flags=0):
    return P("<4sIIIIHH",k.encode(),len(b),flags,uid,0,131,0)+b

def group(label,kind,content):
    name=label.encode() if isinstance(label,str) else U(label)
    return P("<4sI4sIII",b"GRUP",len(content)+24,name,kind,0,0)+content

def placed(uid,p,name=""):
    contents=sub("EDID", Z(name)) if name else b""
    contents+=sub("NAME",U(p.base))
    if p.dimensions:
        assert p.base==BOX and min(p.dimensions)>0
        contents+=sub("XPRM",P("<7fI",*p.dimensions,1.,.8,.1,.3,1))
    if p.scale!=1:
        contents+=sub("XSCL",P("<f",p.scale))
    contents+=sub("DATA",P("<6f",p.x,p.y,p.z,0.,0.,p.yaw%(2*PI)))
    return record("REFR",uid,contents,0x400 if name else 0)

def pieces():
    # 19 x 19, odd so the origin sits on the center of a solid slab.
    # Exact edge spacing keeps the visible surface flush. Rotation breaks up the material repeats.
    for v in range(-9,10):
        for u in range(-9,10):
            rot=((u*17) ^ (v*23) ^ (u*v*3))&3
            yield Piece(GROUND,u*1536,v*1536,0.,rot*PI/2,3.)
    # Rounded edges on the native convex hull have a thin support layer below the visual joins.
    for u in range(-2,3):
        for v in range(-2,3):
            yield Piece(BOX,5184*u,5184*v,-4.25,dimensions=(5260.,5260.,4.))
    # Split each barrier into four overlapping boxes.
    for sign in (-1,1):
        for run in (-9450,-3150,3150,9450):
            yield Piece(BOX,run,sign*12308,820.,dimensions=(6410.,32.,2048.))
            yield Piece(BOX,sign*12308,run,820.,dimensions=(32.,6410.,2048.))

def create():
    """Return the weather group used by the six non-space boards."""
    reg=record("REGN",SKY,sub("EDID",Z("ScrapRollYardSky"))+
               sub("RCLR",bytes((118,162,193,0)))+sub("RDAT",P("<IBBH",3,0,50,0))+
               sub("RDWT",P("<III",WEATHER,100,0)))
    return group("REGN",0,reg)

def check_assets():
    info={}
    files=[BA2(DATA/("Fallout4 - "+s+".ba2")) for s in ("Meshes","MeshesExtra")]
    try:
        for k,i,d in data(["STAT","WTHR","IMGS"],set(EXPECTED)):
            assert text(d,b"EDID")==EXPECTED[i] and b"VMAD" not in d
            if i==WEATHER or i==IMAGE:
                assert k==("WTHR" if i==WEATHER else "IMGS")
                info[i]=((),0)
                continue
            assert k=="STAT"
            bounds=struct.unpack("<6h",d[b"OBND"])
            if i in (BOX,XMARK,COCMARK):
                info[i]=(bounds,0)
                continue
            model="meshes\\"+text(d,b"MODL")
            archive=next(ar for ar in files if model.lower().replace("/","\\") in ar.ix)
            nif=Nif(archive.get(model))
            assert "bhkNPCollisionObject" in nif.types and "bhkPhysicsSystem" in nif.types
            tris=sum(struct.unpack_from("<I",b,108+4*number(b[4:8]))[0] for t,b in zip(nif.types,nif.b)
                     if t in ("BSTriShape","BSMeshLODTriShape"))
            assert 0<tris<50000
            if i==GROUND:
                assert bounds==(-256,-256,-16,256,256,0)
                phys=nif.b[nif.types.index("bhkPhysicsSystem")]
                assert b"hknpConvexPolytopeShape" in phys
                # The installed floor's Havok blob has a four-unit radius and eight inset corners.
                # Read the metadata in place. No collision stream is copied into the plugin.
                units=0.0142875
                radius=struct.unpack_from("<f",phys,792)[0]/units
                assert abs(radius-4.)<1.e-4
                corners={tuple(round(v/units,3) for v in struct.unpack_from("<3f",phys,852+j*16))
                         for j in range(8)}
                assert corners=={(x,y,z) for x in (-252,252) for y in (-252,252) for z in (-4,-12)}
                shape=nif.b[nif.types.index("BSTriShape")]
                nt,nv,nbytes=struct.unpack_from("<IHI",shape,108)
                stride=(nbytes-6*nt)//nv
                assert stride==20
                pts=[struct.unpack_from("<3e",shape,118+j*stride) for j in range(nv)]
                assert max(p[2] for p in pts)==0
                assert all((x,y,0.) in pts for x in (-256.,256.) for y in (-256.,256.))
                top=0.
                for j in range(nt):
                    triangle=struct.unpack_from("<3H",shape,118+nv*stride+j*6)
                    a,b,c=(pts[n] for n in triangle)
                    if a[2]==b[2]==c[2]==0.:
                        area=((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2
                        assert area>0
                        top+=area
                assert top==512*512
            info[i]=(bounds,tris)
    finally:
        for ar in files:ar.f.close()
    assert set(info)==set(EXPECTED)
    return info

def continuous(intervals,extent):
    edge=-extent
    for lo,hi in sorted(intervals):
        assert lo<=edge, (lo,edge)
        edge=max(edge,hi)
    assert edge>=extent

def verify_barriers(boxes, *, extent=12340):
    # Require full coverage even with conservative half dimensions. Use the larger
    # extents for the minimum player clearance, including at all four corners.
    supports=[]
    walls={(a,s):[] for a in (0,1) for s in (-1,1)}
    for x,y,z,w,h,d in boxes:
        assert min(w,h,d)>0
        if z<0:
            assert -3.<z+d/2 and z+d<0.
            supports.append((x-w/2,x+w/2,y-h/2,y+h/2))
        else:
            axis=0 if w<h else 1
            across,along,thick,span=(x,y,w,h) if axis==0 else (y,x,h,w)
            assert abs(across)-thick>=extent-64 and z-d/2<=0 and z+d/2>=1800
            assert abs(across)+thick<=extent
            walls[axis,1 if across>0 else -1].append((along-span/2,along+span/2))
    assert len(supports)==25
    for side in walls.values():
        assert len(side)==4
        continuous(side,extent)
    # The active strips can change only at a support edge. Check each open strip.
    stops=sorted({-extent,extent}|{x for box in supports for x in box[:2] if -extent<x<extent})
    for left,right in zip(stops,stops[1:]):
        continuous([(b,t) for l,r,b,t in supports if l<=left and r>=right],extent)

def build():
    if not __debug__:raise RuntimeError("Assertions required for the board audit")
    from scale_cells import build_maps, MAPS
    info=check_assets()
    content,maps=build_maps(create())
    assert set(maps)=={name for _,name,_,_ in MAPS}, "The Full module requires all seven boards"
    report={
        "scope":"Static board record, geometry and collision inspection. No in-game rendering.",
        "sha256":hashlib.sha256(content).hexdigest(),
        "bytes":len(content),
        "shared_region_local":f"{SKY&0xFFFFFF:06X}",
        "board_count":len(maps),
        "floor_slabs_per_board":19*19,
        "full_top_area_per_scaled_slab":1536**2,
        "convex_edge_radius_after_scaling":12,
        "triangles_per_slab_all_lods":info[GROUND][1],
        "original_world_overrides":0,
        "assets_exported":0,
        "scale_maps":maps,
    }
    OUT.parent.mkdir(exist_ok=True,parents=True)
    if not OUT.is_file() or OUT.read_bytes()!=content:
        OUT.write_bytes(content)
    (ROOT/"qa/locations-yard.json").write_text(json.dumps(report,indent=2)+"\n","utf-8")
    print(OUT.name,report["sha256"],report["bytes"],"bytes",len(maps),"collection maps")

if __name__=="__main__":
    build()
