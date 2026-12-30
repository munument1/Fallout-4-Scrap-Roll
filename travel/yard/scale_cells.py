"""Add the isolated Commonwealth, Earth, Island and Nuka courses to the yard."""
import hashlib
import json
import math
import re
import struct
from build_yard import (Z,U,P,sub,record,group,placed,Piece,ROOT,XMARK,COCMARK,SKY,IMAGE,
                        GROUND,BOX,pieces,lighting,verify_barriers,fields,number,CELL,create)
from inspect_yard import inspect_plugin,check_model_name,check_sources,check_enable_parent

# Local record blocks deliberately occupy separate interior groups, including
# the original 0x800 yard. Local % 10 and (local // 10) % 10 index the groups.
MAPS = (
    (0x1000, 'City', 'Boston Streets', [(0,-8500,0),(-8800,-4400,68),(8900,-5650,310)]),
    (0x1300, 'Relief', 'Greater Boston', [(0,-8500,0),(-8300,600,95),(8200,-4600,302)]),
    (0x1600, 'Earth', 'Earth', [(-4372,-8500,0)]),
    # Dry approach lanes on both scales allow room for the trailing camera.
    (0x3001, 'HarborCity', 'Far Harbor', [(7050,3575,0)]),
    (0x3301, 'HarborRelief', 'The Island', [(7050,3575,0)]),
    (0x3601, 'NukaCity', 'Nuka-Town USA', [(1200,-8100,0)]),
    (0x3901, 'NukaRelief', 'Nuka-World', [(1200,-8100,0)]),
)
CORE_MAPS=MAPS[:3]
DLC_MAPS=MAPS[3:]
DLC_STAGES=frozenset(name for _,name,_,_ in DLC_MAPS)

# Six 4096-slot ranges. REF and PIN offsets remain valid for every region.
# The original near/far wrappers only belong to Commonwealth model instances.
LOAD=0x01000000
LOT_BASE={'City':0x4000,'Relief':0x5000,'HarborCity':0x104000,'HarborRelief':0x105000,
          'NukaCity':0x204000,'NukaRelief':0x205000}
LOT_LIST={name:0x1A00+level for level,(_,name,_,_) in enumerate(MAPS,1) if name in LOT_BASE}
REF_OFFSET=0x2000
PIN_BASE={name:base+0x4000 for name,base in LOT_BASE.items()}
# Offsets below are relative to the persistent lot REFR (6000 or 7000).
# The two sibling markers have independent enable states. Neither has XESP.
LOD_LIST={'City':0x1A11,'Relief':0x1A12}
NEAR_OFFSET=0x4000
FAR_OFFSET=0x6000
NATIVE_BASE=0xA000
PAIRED_BASE=0xE000
SCENERY={name:0x2000+0x100*i for i,(_,name,_,_) in enumerate(MAPS)}
MAX_FLOAT32=3.4028234663852886e38

def active_maps(data):
    """Keep old complete manifests valid, but reject a partially generated region."""
    names=set(data['stages'])
    maps=MAPS if names.intersection(DLC_STAGES) else CORE_MAPS
    assert names=={stage for _,stage,_,_ in maps}, ("unexpected stage set",sorted(names))
    return maps

def description(maps):
    if maps==CORE_MAPS:
        return "Scrap Roll. Cargo yard, Boston Streets, Greater Boston and Earth."
    return "Scrap Roll. Cargo yard, Boston, Earth, Far Harbor, The Island, Nuka-Town USA and Nuka-World."

def atmosphere(space):
    rgb=lambda *v:bytes((*v,0))
    if space:
        ambient,direct,fog=(114,130,160),(182,203,227),(3,7,20)
        directional=[(117,134,157),(99,112,140),(114,134,153),(106,119,148),
                     (144,158,180),(77,94,120),(121,144,165)]
        near,far,clip,maximum=30500.,63500.,72000.,.14
    else:
        ambient,direct,fog=(102,113,127),(228,205,178),(141,166,188)
        directional=[(110,119,135),(87,99,117),(113,123,138),(97,108,126),
                     (146,156,171),(58,62,70),(105,119,136)]
        near,far,clip,maximum=5600.,21000.,53000.,.91
    b=rgb(*ambient)+rgb(*direct)+rgb(*fog)
    b+=P("<ffIIfff",near,far,315,48 if space else 65,.74,clip,1.)
    b+=b"".join(rgb(*c) for c in directional)
    b+=P("<f",1.)+rgb(*(fog if space else (150,172,192)))+P("<fffIff",maximum,near,far,0,0.,far)
    b+=rgb(*fog)+rgb(*(fog if space else (158,178,194)))+P("<7f",1.,1.,1.,1.,1.,0.,far)
    assert len(b)==len(lighting())
    return b

# Keep the third-person focus and landing point above the native architecture.
# Only the invisible support and perimeter move. The scenery, pickup origins,
# visible floor, and ball share the original world-space datum.
FOCUS = {"City": 768., "Relief": 576., "Earth": 0., **dict.fromkeys(DLC_STAGES,576.)}
CITY_LIMIT = 17640.
CITY_EXTENT = CITY_LIMIT + 160.


def city_barriers():
    """Keep the same 41 marker slots while extending the invisible deck."""
    lift=FOCUS["City"]
    # Same 76-unit overlap and below-grade thickness as the original supports.
    pitch=2.*CITY_EXTENT/5
    for i in range(-2,3):
        for j in range(-2,3):
            yield Piece(BOX,i*pitch,j*pitch,lift-4.25,dimensions=(pitch+76.,pitch+76.,4.))
    # Four overlapping strips per wall. Even treating XPRM dimensions as
    # half-sizes leaves 96 units between a clamped pilot and the nearest wall.
    span=CITY_EXTENT/2
    for sign in (-1,1):
        across=sign*(CITY_EXTENT-32.)
        for i in (-3,-1,1,3):
            run=i*span*.5
            yield Piece(BOX,run,across,2000.+lift,dimensions=(span+110.,32.,5000.))
            yield Piece(BOX,across,run,2000.+lift,dimensions=(32.,span+110.,5000.))


def city_reach(lots):
    """Prove coverage at the starting radius using the serialized XY precision."""
    def distance(x,y,limit):
        return math.hypot(max(0.,abs(x)-limit),max(0.,abs(y)-limit))
    reach=1.28*442.
    worst=0.
    beyond_old=0
    for row in lots.values():
        x,y=struct.unpack("<ff",P("<ff",*row["origin"][:2]))
        gap=distance(x,y,CITY_LIMIT)
        assert gap<reach, ("unreachable City lot", row["mesh"], x, y, gap)
        worst=max(worst,gap)
        beyond_old+=int(distance(x,y,12180.)>=reach)
    return dict(pilot_limit=CITY_LIMIT,support_extent=CITY_EXTENT,origins_checked=len(lots),
                minimum_pickup_reach=reach,max_approach_gap=round(worst,5),
                outside_previous_reach=beyond_old)


def deck(lift=0.):
    for p in pieces():
        if p.base==GROUND:
            yield p
        elif p.base==BOX and lift!=FOCUS["City"]:
            if p.z<0:
                yield Piece(p.base,p.x,p.y,p.z+lift,dimensions=p.dimensions)
            else:
                yield Piece(p.base,p.x,p.y,2000.+lift,dimensions=(*p.dimensions[:2],5000.))
    if lift==FOCUS["City"]:
        yield from city_barriers()

def check_box(box,mesh):
    assert isinstance(box,(list,tuple)) and len(box)==6, mesh
    assert all(type(v) is int and -32768<=v<=32767 for v in box), mesh
    assert all(lo<=hi for lo,hi in zip(box[:3],box[3:])), mesh

def check_vector(values,mesh):
    assert isinstance(values,(list,tuple)) and len(values)==3, mesh
    assert all(type(v) in (int,float) and abs(v)<=MAX_FLOAT32 for v in values), mesh

def check_map_data(data):
    """Use the legacy layout only if all stages fit eight meshes and have no lots."""
    if not __debug__:
        raise RuntimeError("Assertions required for the yard audit")
    active_maps(data)
    names=set()
    plates=set()
    native=set()
    expanded=False
    for stage,details in data['stages'].items():
        meshes=details['names']
        assert isinstance(meshes,(list,tuple)) and meshes, stage
        lots=set()
        for mesh in meshes:
            assert isinstance(mesh,str) and re.fullmatch('Map'+stage+r'[A-Za-z0-9_]*',mesh), mesh
            assert mesh.lower() not in names and mesh in data['models'], mesh
            names.add(mesh.lower())
            row=data['models'][mesh]
            check_box(row['box'],mesh)
            check_vector(row.get('origin',(0,0,0)),mesh)
            if 'pickup' not in row:
                assert not {"plate","plate_sha256","instances","mounted"}.intersection(row), mesh
                continue
            lot=row['pickup']
            assert stage in LOT_BASE and isinstance(lot,dict), mesh
            idx,title=lot.get('index'),lot.get('title')
            assert type(idx) is int and 0<=idx<4096 and idx not in lots, (mesh,idx)
            assert (isinstance(title,str) and title.isascii() and title.isprintable()
                    and title.strip() and len(title)<65535), mesh
            lots.add(idx)
            if "mounted" in row:
                art=row["mounted"]
                assert isinstance(art,dict) and art.get("name")==mesh+"Pin",mesh
                marker=art["name"]
                assert len(marker)+len("ScrapRoll\\.nif")<260 and marker.lower() not in plates
                plates.add(marker.lower())
                check_box(art.get("box"),marker)
                assert re.fullmatch("[0-9a-f]{64}",art.get("sha256","")),marker
                assert 1<=art["draws"]<=32 and art["triangles"]>0,marker
            children=row.get("instances",[])
            assert isinstance(children,list), mesh
            assert not children or stage in LOD_LIST, (mesh,"unexpected installed model")
            if "plate" not in row:
                assert not children and "plate_sha256" not in row, mesh
                continue
            plate=row["plate"]
            assert isinstance(plate,str) and re.fullmatch('Map'+stage+r'[A-Za-z0-9_]+',plate), mesh
            assert plate.lower() not in plates and len(plate)+len("ScrapRoll\\.nif")<260, plate
            plates.add(plate.lower())
            if "plate_sha256" in row:
                digest=row["plate_sha256"]
                assert isinstance(digest,str) and re.fullmatch("[0-9a-f]{64}",digest), plate
            for item in children:
                assert isinstance(item,dict), mesh
                for model in instance_models(item):
                    assert isinstance(model,str), mesh
                    if model not in native:
                        check_model_name(model)
                        native.add(model)
                if "near" in item:
                    assert item["near"].casefold()!=item["model"].casefold(), (mesh,"duplicate LOD")
                source=item.get("source")
                assert type(source) is int and 0<source<=0xFFFFFF, mesh
                check_box(item.get("box"),mesh)
                check_vector(item.get("xyz"),mesh)
                check_vector(item.get("angles"),mesh)
                scale=item.get("scale")
                assert type(scale) in (int,float) and 0<scale<=MAX_FLOAT32 and P("<f",scale)!=bytes(4), mesh
        assert len(meshes)-len(lots)<=32, stage
        expanded |= bool(lots) or len(meshes)>8
    assert len(names)==len(data['models']) and names.isdisjoint(plates)
    assert len(native)==len({name.casefold() for name in native})
    return expanded

def read_map_data():
    data=json.loads((ROOT/'qa/boards.json').read_text('utf8'))
    check_map_data(data)
    folder=(ROOT/'build/Data/Meshes/ScrapRoll').resolve()
    def verify_file(name,digest):
        path=folder/(name+'.nif')
        assert path.resolve().parent==folder
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest, name
    for name,row in data['models'].items():
        verify_file(name,row['sha256'])
        if "mounted" in row:
            verify_file(row["mounted"]["name"],row["mounted"]["sha256"])
        if "plate" in row:
            verify_file(row["plate"],row["plate_sha256"])
    check_sources(data["models"])
    return data

def scenery_id(stage,cell,index,expanded):
    # Keep the existing Earth forms and every form on the legacy three maps.
    if not expanded or (stage=='Earth' and index<8):
        return cell+8+index
    return LOAD+SCENERY[stage]+index

def lot_name(stage,index):
    return f"ScrapRoll{stage}Lot{index:04X}"

def instance_models(item):
    yield item.get("model")
    if "near" in item:
        yield item["near"]

def native_start(data):
    # Preserve existing IDs for an older board with no paired instances.
    paired=any("near" in item for row in data["models"].values() for item in row.get("instances",()))
    return PAIRED_BASE if paired else NATIVE_BASE

def native_models(data):
    """Share one local STAT per filename across both maps.

    Distinct vanilla base forms sometimes point to the same LOD NIF with
    different OBND. Preserve a conservative box spanning all source bounds.
    """
    bounds={}
    count=0
    for row in data["models"].values():
        for item in row.get("instances",()):
            box=item["box"]
            for path in instance_models(item):
                b=bounds.get(path)
                if b is None:
                    bounds[path]=tuple(box)
                elif tuple(box)!=b:
                    bounds[path]=tuple((min if i<3 else max)(a,v) for i,(a,v) in enumerate(zip(b,box)))
                count+=1
    start=native_start(data)
    # Leave room for each sparse high-ID lot block even on a densely decorated city.
    limit=min(LOT_BASE[name] for name in DLC_STAGES) if active_maps(data)==MAPS else 0xFFFFFF
    assert start+len(bounds)+count<=limit, "installed model range overlaps lot records"
    return {path:(LOAD+start+i,bounds[path]) for i,path in enumerate(sorted(bounds,key=str.casefold))}

def visual_stat(fid,edid,box,path,title=None):
    """Author a new base with the selected model only. No scripts or inherited links."""
    body=sub("EDID",Z(edid))+sub("OBND",P("<6h",*box))
    body+=sub("MODL",Z(path.replace("/","\\")))+sub("MODT",P("<5I",4,0,0,0,0))
    # The non-localized ESP stores FULL after the model fields on a named STAT.
    if title is not None:
        body+=sub("FULL",Z(title))
    return record("STAT",fid,body+sub("DNAM",P("<fIff",90.,0,1.,0.)))

def native_ref(uid,base,parent,item):
    body=sub("NAME",U(base))+sub("XESP",P("<II",parent,0))
    if item["scale"]!=1.:
        body+=sub("XSCL",P("<f",item["scale"]))
    # Unlike the yard deck, surveyed models can have nonzero pitch and roll.
    body+=sub("DATA",P("<6f",*item["xyz"],*item["angles"]))
    return record("REFR",uid,body)

def lod_marker(uid,edid,xyz,disabled):
    body=sub("EDID",Z(edid))+sub("NAME",U(XMARK))+sub("DATA",P("<6f",*xyz,0.,0.,0.))
    return record("REFR",uid,body,0xC00 if disabled else 0x400)

def build_maps(standalone,data=None):
    # Merge only the already validated original yard block with the course
    # cells. Keeping a single top-level group per type matters for the loader.
    if data is None:data=read_map_data()
    expanded=check_map_data(data)
    maps=active_maps(data)
    p=24+struct.unpack_from('<I',standalone,4)[0]
    n=struct.unpack_from('<I',standalone,p+4)[0]
    region=standalone[p:p+n]
    assert region[8:12]==b"REGN" and standalone[p+n+8:p+n+12]==b"CELL"
    interiors={(CELL&0xffffff)%10:standalone[p+n+24:]}
    base_count=struct.unpack_from('<I',dict(fields(standalone[24:p]))[b'HEDR'],4)[0]
    total=base_count+1  # STAT group
    forms=[]
    lists=[]
    high=0
    native=native_models(data)
    start=native_start(data)
    next_child=LOAD+start+len(native)
    for path,(fid,bounds) in native.items():
        forms.append(visual_stat(fid,f"ScrapRollModel{fid-LOAD:06X}",bounds,path))
    for local,name,title,entries in maps:
        cell=LOAD+local
        space=name=='Earth'
        lift=FOCUS[name]
        body=sub("EDID",Z("ScrapRoll"+name+"01"))+sub("FULL",Z(title))
        # Keep the open sky but light the models using the course itself.
        body+=sub("DATA",P("<H",0x0001 if space else 0x0081))
        body+=sub("XCLL",atmosphere(space))+sub("XCLW",P("<f",0.))+sub("XCIM",U(IMAGE))
        if not space:body+=sub("XCCM",U(SKY))
        persistent=[]
        for i,(x,y,angle) in enumerate(entries):
            persistent.append(placed(cell+i+1,Piece(XMARK,x,y,8+lift,math.radians(angle)),"ScrapRoll"+name+"Entry"+str(i)))
        persistent.append(placed(cell+4,Piece(COCMARK,*entries[0][:2],8+lift),"ScrapRoll"+name+"COC"))
        layout=list(deck(lift))
        scenery=0
        lots={}
        paired={}
        children=[]
        for mesh in data["stages"][name]["names"]:
            row=data['models'][mesh]
            origin=row.get("origin",(0,0,0))
            title=None
            if "pickup" in row:
                lot=row["pickup"]
                index=lot["index"]
                fid=LOAD+LOT_BASE[name]+index
                lots[index]=fid
                title=lot["title"]
                pin=LOAD+PIN_BASE[name]+index
                moving=row.get("mounted",row)
                forms.append(visual_stat(pin,f"ScrapRoll{name}Pin{index:04X}",moving["box"],
                                         "ScrapRoll/"+moving.get("name",mesh)+".nif",title))
                ref=fid+REF_OFFSET
                persistent.append(placed(ref,Piece(fid,*origin),lot_name(name,index)))
                high=max(high,pin-LOAD+1)
                instances=row.get("instances",())
                if any("near" in item for item in instances):
                    paired[index]=fid
                    edid=lot_name(name,index)
                    persistent.append(lod_marker(ref+NEAR_OFFSET,edid+"Near",origin,True))
                    persistent.append(lod_marker(ref+FAR_OFFSET,edid+"Far",origin,False))
                for item in instances:
                    for path in instance_models(item):
                        parent=ref
                        if "near" in item:
                            parent+=NEAR_OFFSET if path==item["near"] else FAR_OFFSET
                        children.append(native_ref(next_child,native[path][0],parent,item))
                        next_child+=1
            else:
                fid=scenery_id(name,cell,scenery,expanded)
                layout.append(Piece(fid,*origin))
                scenery+=1
                high=max(high,fid-LOAD+1)
            art=row.get("plate",mesh)
            forms.append(visual_stat(fid,"SR"+mesh,row["box"],"ScrapRoll/"+art+".nif",title))
        if expanded and name in LOT_LIST:
            members=sub("EDID",Z("ScrapRoll"+name+"Lots"))
            members+=b"".join(sub("LNAM",U(lots[i])) for i in sorted(lots))
            lists.append(record("FLST",LOAD+LOT_LIST[name],members))
            high=max(high,LOT_LIST[name]+1)
            if start==PAIRED_BASE and name in LOD_LIST:
                members=sub("EDID",Z("ScrapRoll"+name+"LodLots"))
                members+=b"".join(sub("LNAM",U(paired[i])) for i in sorted(paired))
                lists.append(record("FLST",LOAD+LOD_LIST[name],members))
                high=max(high,LOD_LIST[name]+1)
        temp=b"".join(placed(cell+16+i,p) for i,p in enumerate(layout))
        temp+=b"".join(children)
        assert 16+len(layout)<=0x300
        high=max(high,local+16+len(layout))
        cell_groups=group(cell,6,group(cell,8,b"".join(persistent))+group(cell,9,temp))
        assert local%10 not in interiors
        interiors[local%10]=group(local%10,2,group((local//10)%10,3,record("CELL",cell,body)+cell_groups))
        total+=5+1+len(persistent)+len(layout)+len(children)
    if native:high=max(high,next_child-LOAD)
    if lists:total+=1+len(lists)
    header=sub("HEDR",P("<fII",1.,total+len(forms),high))+sub("CNAM",Z("Party1Noodle"))
    header+=sub("SNAM",Z(description(maps)))
    header+=sub("MAST",Z("Fallout4.esm"))+sub("DATA",bytes(8))
    content=record("TES4",0,header)+group("STAT",0,b"".join(forms))+region
    content+=group("CELL",0,b"".join(interiors[i] for i in sorted(interiors)))
    if lists:content+=group("FLST",0,b"".join(lists))
    report=verify_maps(content,data)
    return content,report

def verify_maps(content,data=None):
    """Independently walk the emitted groups and account for every record exactly once."""
    if data is None:data=read_map_data()
    expanded=check_map_data(data)
    maps=active_maps(data)
    seen,groups=inspect_plugin(content)
    def expect(uid,tag,path,items,flags=0):
        assert uid in seen, ("missing",tag,hex(uid))
        assert seen.pop(uid)==(tag,flags,path,tuple(items)), ("invalid",tag,hex(uid))

    # Require one top-level group per type, one block and sub-block per
    # interior, and exactly two children (persistent / temporary) in each.
    stat,region,cells,flst=(((0,number(t)),) for t in (b"STAT",b"REGN",b"CELL",b"FLST"))
    want_groups=[stat,region,cells]
    locals_=[CELL-LOAD]+[local for local,_,_,_ in maps]
    for local in sorted(locals_,key=lambda n:n%10):
        block=cells+((2,local%10),)
        subblock=block+((3,(local//10)%10),)
        children=subblock+((6,LOAD+local),)
        want_groups.extend([block,subblock,children,children+((8,LOAD+local),),children+((9,LOAD+local),)])
    if expanded:want_groups.append(flst)
    assert groups==want_groups
    count=len(groups)+len(seen)-1
    next_id=max(seen)-LOAD+1
    expect(0,b"TES4",(),[
        (b"HEDR",P("<fII",1.,count,next_id)),(b"CNAM",Z("Party1Noodle")),
        (b"SNAM",Z(description(maps))),
        (b"MAST",Z("Fallout4.esm")),(b"DATA",bytes(8))])
    # Existing cargo court, weather, persistent markers and every piece must
    # survive merging intact, with their original IDs and parent groups.
    yard,_=inspect_plugin(create())
    for uid,record_data in yard.items():
        if uid:
            assert seen.pop(uid,None)==record_data, ("original yard",hex(uid))

    def expect_stat(uid,edid,box,model,title=None):
        items=[(b"EDID",Z(edid)),(b"OBND",P("<6h",*box)),
               (b"MODL",Z(model)),(b"MODT",P("<5I",4,0,0,0,0))]
        if title is not None:items.append((b"FULL",Z(title)))
        items.append((b"DNAM",P("<fIff",90.,0,1.,0.)))
        expect(uid,b"STAT",stat,items)

    native=native_models(data)
    has_pairs=any("near" in p for row in data["models"].values() for p in row.get("instances",()))
    next_child=LOAD+(0xE000 if has_pairs else 0xA000)+len(native)
    for path,(fid,box) in native.items():
        expect_stat(fid,f"ScrapRollModel{fid-LOAD:06X}",box,path.replace("/","\\"))
    result={}
    for local,name,title,entries in maps:
        cid=LOAD+local
        path=cells+((2,local%10),(3,(local//10)%10))
        persistent=path+((6,cid),(8,cid))
        temporary=path+((6,cid),(9,cid))
        space=name=='Earth'
        lift=FOCUS[name]
        coc="ScrapRoll"+name+"01"
        lighting_data=atmosphere(space)
        assert len(lighting_data)==136
        details=[(b"EDID",Z(coc)),(b"FULL",Z(title)),(b"DATA",P("<H",1 if space else 0x0081)),
                 (b"XCLL",lighting_data),(b"XCLW",P("<f",0.)),(b"XCIM",U(IMAGE))]
        if not space:details.append((b"XCCM",U(SKY)))
        expect(cid,b"CELL",path,details)
        for i,(x,y,degrees) in enumerate(entries):
            assert max(abs(x),abs(y))<=9500
            expect(cid+1+i,b"REFR",persistent,[
                (b"EDID",Z("ScrapRoll"+name+"Entry"+str(i))),(b"NAME",U(XMARK)),
                (b"DATA",P("<6f",x,y,8+lift,0.,0.,math.radians(degrees)%math.tau))],0x400)
        expect(cid+4,b"REFR",persistent,[
            (b"EDID",Z("ScrapRoll"+name+"COC")),(b"NAME",U(COCMARK)),
            (b"DATA",P("<6f",*entries[0][:2],8+lift,0.,0.,0.))],0x400)

        # Floors and support / perimeter boxes always retain their temp slots.
        floors=set()
        boxes=[]
        deck_pieces=list(deck(lift))
        for i,p in enumerate(deck_pieces):
            parts=[(b"NAME",U(p.base))]
            if p.base==GROUND:
                assert p.scale==3 and p.z==0
                parts.append((b"XSCL",P("<f",3.)))
                floors.add((p.x,p.y))
            else:
                assert p.base==BOX and p.scale==1 and p.yaw==0
                parts.append((b"XPRM",P("<7fI",*p.dimensions,1.,.8,.1,.3,1)))
                boxes.append((p.x,p.y,p.z-lift,*p.dimensions))
            parts.append((b"DATA",P("<6f",p.x,p.y,p.z,0.,0.,p.yaw)))
            expect(cid+16+i,b"REFR",temporary,parts)
        assert len(deck_pieces)==402 and len(boxes)==41
        assert floors=={(x*1536,y*1536) for x in range(-9,10) for y in range(-9,10)}
        if name=="City":
            verify_barriers(boxes,extent=CITY_EXTENT)
        else:
            verify_barriers(boxes)

        # Only lot bases and their separate unplaced pins have titles.
        # A native child follows either the lot or one of its two markers.
        meshes=data["stages"][name]["names"]
        lots={}
        paired={}
        pair_count=0
        scenery=0
        first_child=next_child
        used=set()
        for mesh in meshes:
            row=data["models"][mesh]
            xyz=row.get("origin",(0,0,0))
            placement=[]
            label=None
            if "pickup" in row:
                lot=row["pickup"]
                index=lot["index"]
                fid=LOAD+LOT_BASE[name]+index
                rid=fid+0x2000
                pin=fid+0x4000
                assert rid-fid==8192 and pin==LOAD+PIN_BASE[name]+index
                label=lot["title"]
                moving=row.get("mounted",row)
                expect_stat(pin,f"ScrapRoll{name}Pin{index:04X}",moving["box"],
                            "ScrapRoll\\"+moving.get("name",mesh)+".nif",label)
                placement.append((b"EDID",Z(lot_name(name,index))))
                parent,flags=persistent,0x400
                children=row.get("instances",())
                lots[index]=dict(index=index,mesh=mesh,title=label,origin=list(xyz),
                                 stat=f"{fid-LOAD:06X}",ref=f"{rid-LOAD:06X}",pin=f"{pin-LOAD:06X}",
                                 plate=row.get("plate"),instances=len(children))
                pairs=sum("near" in item for item in children)
                if pairs:
                    pair_count+=pairs
                    paired[index]=fid
                    lots[index].update(near=f"{rid-LOAD+0x4000:06X}",far=f"{rid-LOAD+0x6000:06X}",
                                       paired_instances=pairs)
                    for suffix,offset,state in (("Near",0x4000,0xC00),("Far",0x6000,0x400)):
                        expect(rid+offset,b"REFR",persistent,[
                            (b"EDID",Z(lot_name(name,index)+suffix)),(b"NAME",U(XMARK)),
                            (b"DATA",P("<6f",*xyz,0.,0.,0.))],state)
                for item in children:
                    targets=[("model",rid)] if "near" not in item else [
                        ("model",rid+0x6000),("near",rid+0x4000)]
                    for channel,target in targets:
                        path=item[channel]
                        base,bounds=native[path]
                        used.add(path)
                        assert all(bounds[j]<=item["box"][j] and bounds[j+3]>=item["box"][j+3]
                                   for j in range(3)), (mesh,path)
                        assert next_child in seen, ("missing child",hex(next_child))
                        link=check_enable_parent(seen[next_child][3],target,wrapper=target!=rid)
                        parts=[(b"NAME",U(base)),link]
                        if item["scale"]!=1:
                            parts.append((b"XSCL",P("<f",item["scale"])))
                        parts.append((b"DATA",P("<6f",*item["xyz"],*item["angles"])))
                        expect(next_child,b"REFR",temporary,parts)
                        next_child+=1
            else:
                fid=scenery_id(name,cid,scenery,expanded)
                rid=cid+16+len(deck_pieces)+scenery
                parent,flags=temporary,0
                scenery+=1
            art=row.get("plate",mesh)
            expect_stat(fid,"SR"+mesh,row["box"],"ScrapRoll\\"+art+".nif",label)
            placement.extend([(b"NAME",U(fid)),(b"DATA",P("<6f",*xyz,0.,0.,0.))])
            expect(rid,b"REFR",parent,placement,flags)
        result[name]=dict(cell=f"{local:06X}",coc=coc,entries=entries,original_meshes=meshes,
                          units_per_slab=1536,collision_markers=len(boxes),focus_height=lift,
                          entrance_gates_m=data["stages"][name]["diameter_m"])
        if expanded and name in LOT_LIST:
            indices=sorted(lots)
            members=[(b"EDID",Z("ScrapRoll"+name+"Lots"))]
            members.extend((b"LNAM",U(LOAD+LOT_BASE[name]+i)) for i in indices)
            expect(LOAD+LOT_LIST[name],b"FLST",flst,members)
            result[name].update(pickup_flist=f"{LOT_LIST[name]:06X}",pickup_count=len(lots),
                                pickups=[lots[i] for i in indices],native_model_count=len(used),
                                native_ref_count=next_child-first_child)
            if name=="City":
                result[name]["reach"]=city_reach(lots)
            if has_pairs and name in LOD_LIST:
                list_id=0x1A11 if name=="City" else 0x1A12
                members=[(b"EDID",Z("ScrapRoll"+name+"LodLots"))]
                members.extend((b"LNAM",U(paired[i])) for i in sorted(paired))
                expect(LOAD+list_id,b"FLST",flst,members)
                result[name].update(lod_flist=f"{list_id:06X}",lod_lot_count=len(paired),
                                    lod_pair_count=pair_count,lod_parent_count=2*len(paired))
    if native:assert next_child<=LOAD+next_id
    assert not seen, ("unexpected form",hex(next(iter(seen))))
    return result
