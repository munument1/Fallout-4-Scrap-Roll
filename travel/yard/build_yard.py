"""Build an original sky-lit cargo court using references to unmodified Fallout4.esm statics."""
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
import struct
from inspect_yard import DATA, ROOT, BA2, Nif, data, fields, key, number, text

OUT = ROOT / "standalone/Data/ScrapRollYard.esp"
CELL, ARRIVAL, COC, SKY = 0x01000800, 0x01000801, 0x01000802, 0x01000803
START = 0x01000804
GROUND = 0x1798EE
BOX, XMARK, COCMARK = 0x21, 0x34, 0x32
RED, BLUE, GRAY, GREEN, ORANGE, WHITE, GOLD = 0x189828,0x18982F,0x189830,0x189831,0x189832,0x189833,0x189834
CRANE, SWING, HOIST = 0x11DA08,0x11DA09,0x12F0EB
TOWER, FURNACE, TANK = 0x1932C9,0x27F10,0x50C2C
WEATHER, IMAGE = 0x2B52A,0x17161E
PI = math.pi
P = struct.pack
U = lambda x:P("<I",x)
Z = lambda s:s.encode("ascii")+b"\0"
EXPECTED = {GROUND:"SWflat4x4_01",BOX:"CollisionMarker",XMARK:"XMarkerHeading",COCMARK:"COCMarkerHeading",
            RED:"ShippingCrate02Red",BLUE:"ShippingCrate02Blue",GRAY:"ShippingCrate02Gray",
            GREEN:"ShippingCrate02Green",ORANGE:"ShippingCrate02Orange",WHITE:"ShippingCrate02White",
            GOLD:"ShippingCrate02Yellow",CRANE:"Crane_01",SWING:"Crane_02",HOIST:"Crane03",
            TOWER:"WaterTowerGeneric01",FURNACE:"BlastFurnace01",TANK:"RRWaterTower01",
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

def lighting():
    # Custom warm sun, cool open shade, long pale haze, no black void at short interior fog distances.
    rgb=lambda *v:bytes((*v,0))
    b=rgb(73,83,98)+rgb(211,183,136)+rgb(115,148,173)
    b+=P("<ffIIfff",5500.,28800.,305,52,.78,44000.,1.0)
    b+=b"".join(rgb(*c) for c in [(91,103,118),(64,78,99),(84,97,116),(77,83,99),
                                    (103,117,132),(52,58,62),(92,102,117)])
    b+=P("<f",1.)+rgb(165,182,189)+P("<fffIff",.85,7500.,15000.,0,0.,15000.)
    b+=rgb(109,147,183)+rgb(177,194,204)+P("<7f",1.,1.,1.,1.,1.,0.,15000.)
    assert len(b)==136
    return b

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
    # Split each barrier into four overlapping boxes, independent of cargo model openings.
    for sign in (-1,1):
        for run in (-9450,-3150,3150,9450):
            yield Piece(BOX,run,sign*12308,820.,dimensions=(6410.,32.,2048.))
            yield Piece(BOX,sign*12308,run,820.,dimensions=(32.,6410.,2048.))
    # Four ports have distinct color rhythms, with a low center line for each skyline.
    palettes=[(RED,ORANGE,RED,WHITE,BLUE,GOLD,RED),(BLUE,GRAY,GREEN,BLUE,WHITE,ORANGE),
              (GOLD,RED,GOLD,GRAY,GREEN,BLUE),(GREEN,GRAY,BLUE,ORANGE,GREEN,WHITE)]
    for side,palette in enumerate(palettes):
        for n in range(22):
            run=(n-10.5)*1120.
            x,y,angle=[(run,12550,PI/2),(12550,-run,0.),(-run,-12550,PI*1.5),(-12550,run,PI)][side]
            height=1+(n in (0,1,2,5,6,15,18,19,20,21))+(n in ((1,19) if side%2==0 else (2,20)))
            for level in range(height):
                color=palette[(n//2+3*level+side)%len(palette)]
                if level==0 and n in (9,12):color=WHITE
                yield Piece(color,x,y,level*440,angle+(PI if (n+side+level)%2 else 0.),2.5)
    # North gantries frame a tall tank. The west and south edges carry foundry silhouettes.
    yield Piece(TOWER,0,13850,0,0.,1.72)
    yield Piece(CRANE,-3650,13400,0,PI,3.60)
    yield Piece(CRANE,3650,13400,0,0.,3.60)
    yield Piece(FURNACE,-13650,-5500,0,PI*1.5,1.85)
    yield Piece(FURNACE,6450,-13600,0,PI,1.78)
    yield Piece(SWING,-5650,-13450,0,PI,2.80)
    yield Piece(HOIST,13550,4500,0,PI/2,2.75)
    yield Piece(HOIST,13550,1000,0,PI/2,2.25)
    yield Piece(TOWER,13720,-6750,0,PI,1.48)
    for x,y,angle in [(13340,13340,PI),(-13340,13340,PI/2),(13340,-13340,PI*1.5),(-13340,-13340,0)]:
        yield Piece(TANK,x,y,0,angle,2.0)

def create():
    layout=list(pieces())
    # A private weather-only region with no map polygon or parent world.
    reg=record("REGN",SKY,sub("EDID",Z("ScrapRollYardSky"))+
               sub("RCLR",bytes((118,162,193,0)))+sub("RDAT",P("<IBBH",3,0,50,0))+
               sub("RDWT",P("<III",WEATHER,100,0)))
    body=sub("EDID",Z("ScrapRollYard01"))+sub("FULL",Z("Scrap Yard"))+sub("DATA",P("<H",0x1181))
    body+=sub("XCLL",lighting())+sub("XCLW",P("<f",0.))+sub("XCIM",U(IMAGE))+sub("XCCM",U(SKY))
    cell=record("CELL",CELL,body)
    persistent=placed(ARRIVAL,Piece(XMARK,0,0,8),"ScrapRollYardEntry")
    persistent+=placed(COC,Piece(COCMARK,0,0,8),"ScrapRollYardCOC")
    temp=b"".join(placed(START+i,p) for i,p in enumerate(layout))
    children=group(CELL,6,group(CELL,8,persistent)+group(CELL,9,temp))
    local=CELL&0xFFFFFF
    interiors=group("CELL",0,group(local%10,2,group((local//10)%10,3,cell+children)))
    records=group("REGN",0,reg)+interiors
    # One weather region, one cell, two persistent markers and seven groups.
    header=sub("HEDR",P("<fII",1.,len(layout)+11,(START&0xFFFFFF)+len(layout)))
    header+=sub("CNAM",Z("Party1Noodle"))+sub("SNAM",Z("Scrap Roll Arcade. Standalone cargo yard and clear sky."))
    header+=sub("MAST",Z("Fallout4.esm"))+sub("DATA",bytes(8))
    return record("TES4",0,header)+records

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

def verify(raw,info):
    # Independent walk of all record/group lengths and the parent paths.
    seen={}
    groups=[]
    def walk(start,end,path=()):
        while start<end:
            tag,n,flags,uid=struct.unpack_from("<4sIII",raw,start)
            if tag==b"GRUP":
                assert 24<=n<=end-start
                groups.append((uid,flags))
                walk(start+24,start+n,path+((uid,flags),))
                start+=n
                continue
            assert start+24+n<=end and uid not in seen
            assert uid==0 or uid>>24==1
            d=dict(fields(raw[start+24:start+24+n]))
            seen[uid]=(tag,flags,path,d)
            start+=24+n
        assert start==end
    walk(0,len(raw))
    header=seen[0][3]
    assert header[b"MAST"]==b"Fallout4.esm\0"
    version,total,nxt=struct.unpack("<fII",header[b"HEDR"])
    assert version==1. and total==len(groups)+len(seen)-1 and nxt==(max(seen)&0xFFFFFF)+1
    assert len(groups)==7 and seen[CELL][2][1:]==((2,8),(3,4))
    assert seen[CELL][3][b"EDID"]==b"ScrapRollYard01\0" and len(seen[CELL][3][b"XCLL"])==136
    assert number(seen[CELL][3][b"XCCM"])==SKY and number(seen[SKY][3][b"RDWT"][:4])==WEATHER
    counts=Counter()
    squares=set()
    boxes=[]
    nearest=1e10
    for uid,(tag,fl,path,d) in seen.items():
        if uid in (0,CELL,SKY):continue
        assert tag==b"REFR" and b"VMAD" not in d
        assert path[-2]==(6,CELL) and path[-1]==(8 if uid in (COC,ARRIVAL) else 9,CELL)
        base=number(d[b"NAME"])
        assert base in EXPECTED
        x,y,z,pitch,roll,angle=struct.unpack("<6f",d[b"DATA"])
        scale=struct.unpack("<f",d.get(b"XSCL",P("<f",1.)))[0]
        assert all(math.isfinite(v) for v in (x,y,z,angle,scale)) and 0<scale<=4
        assert pitch==roll==0 and abs(math.sin(2*angle))<1.e-5
        if uid in (COC,ARRIVAL):
            assert (x,y,z)==(0,0,8) and fl==0x400 and base==(XMARK if uid==ARRIVAL else COCMARK)
            continue
        counts[base]+=1
        if base==GROUND:
            assert scale==3 and z==0
            squares.add((x,y))
        elif base==BOX:
            assert len(d[b"XPRM"])==32 and number(d[b"XPRM"][-4:])==1
            assert angle==0. and scale==1.
            boxes.append((x,y,z,*struct.unpack_from("<3f",d[b"XPRM"])))
        else:
            bounds=info[base][0]
            c,s=math.cos(angle),math.sin(angle)
            pts=[(x+scale*(i*c+j*s),y+scale*(j*c-i*s)) for i in (bounds[0],bounds[3]) for j in (bounds[1],bounds[4])]
            gap=max(min(px for px,py in pts),-max(px for px,py in pts),min(py for px,py in pts),-max(py for px,py in pts))
            nearest=min(nearest,gap)
            assert gap>12300,(uid,base,gap)
    assert squares=={(u*1536,v*1536) for u in range(-9,10) for v in range(-9,10)}
    assert counts[GROUND]==len(squares) and counts[BOX]==41
    verify_barriers(boxes)
    report={"scope":"Static ESP walk, installed STAT/NIF geometry and collision inspection. No in-game rendering.",
            "sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"coc":"ScrapRollYard01",
            "cell_local":"000800","landing_local":"000801","xyz":[0,0,8],"deck_width":29184,
            "outer_prop_clearance":round(nearest),"perimeter_guard_distance":12276,
            "seam_support_coverage_width":24680,"perimeter_sides_checked":4,
            "full_top_area_per_scaled_slab":1536**2,"convex_edge_radius_after_scaling":12,
            "visible_static_references":sum(counts.values())-counts[BOX],"stock_collision_volumes":counts[BOX],
            "upper_bound_triangles_all_mesh_lods":sum(n*info[b][1] for b,n in counts.items()),
            "original_world_overrides":0,"assets_exported":0,
            "used":{key(k):dict(name=EXPECTED[k],count=n,all_lod_triangles=info[k][1]) for k,n in counts.items()}}
    return report

def build():
    if not __debug__:raise RuntimeError("Assertions required for the yard audit")
    info=check_assets()
    content=create()
    report=verify(content,info)
    from scale_cells import build_maps
    content,report['scale_maps']=build_maps(content)
    report['yard_alone_sha256']=report['sha256']
    report['sha256']=hashlib.sha256(content).hexdigest()
    report['bytes']=len(content)
    OUT.parent.mkdir(exist_ok=True,parents=True)
    if not OUT.is_file() or OUT.read_bytes()!=content:
        OUT.write_bytes(content)
    (ROOT/"qa/locations-yard.json").write_text(json.dumps(report,indent=2)+"\n","utf-8")
    print(OUT.name,report["sha256"],report["bytes"],"bytes",report["visible_static_references"],"visuals",report["outer_prop_clearance"],"clear")
if __name__=="__main__":
    build()
