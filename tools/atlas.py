"""Create stripped display references and compact shape data for an installed set.
Stock meshes stay in their owners' game archives. No Cell, WRLD or REFR overrides.
This generator uses Python's standard library, including on a machine without the SDK.
"""
from __future__ import annotations
from pathlib import Path
from collections import Counter
import argparse, hashlib, io, json, math, re, struct, zipfile
from contact import item_axis,end_distance

ROOT=Path(__file__).resolve().parents[1]
DIA=(.18,.26,.36,.50,.70,.92,1.08,1.26,1.48,1.72,2.,2.4,2.9,3.5,4.5,6.5,9.,12.)
UNIT=69.99125
KEYS=('junk','items','scenery','display')
# Some stock containers have ordinary editor IDs but a bright pink
# PlaceholderContainer material. Preserve the form-list index as a skip.
PLACEHOLDER=re.compile(r'place[\s._-]*holder',re.I)
PART=re.compile(r'(^|[\\_])fx|gore|dismember|bloodpool|mist|godray|marker|glow|phantom|trigger|muzzleflash|firejet|^water|ambient|editoronly|notplayable|wrong|unused|invisible|dummy|test|skeleton|decal|occlu|shadow|interiorcell|template|^lod|helper|\\.\\.|fallback|portal|radiation|hazard|precombined|grass|noart|staticfx|lightsource|laserbeam|fog|spray|smoke|spline|dust|spark|skybox|waterfall|screenfx|deathfx|gfx|floatplane|lensflare|reflection|particle|lightshaft|animateddoor|dynamiclight|1stperson',re.I)
STRUCTURE=re.compile(r'(^|[\\_])(?:wall|stairs|floor|ceil|ramp|pipe|support|catwalk|beam|post|railing|fence|interior|cap|roof|plat|curb|ledge|water|trim|collision|exterior|intkit|extkit|kit|lobby|hull|stair|glass|walkway|previs|signletter|screw|patch|backdrop|btobase|groundcover|foliage)|(?:wall|stair|floor|ceiling|curb|trim|fence|roof|window|carpet|corner|pillar|flooring|pavement|sidewalk|treecluster|powerline|cable|lever|curtain|shutters?|cliff|pot[h]ole|terrain|bridge|scaffold|junction|pillar|barrier)\d*([abcde]?|_.*)$',re.I)
TREE=re.compile(r'trees?[\\_]|(?:^|_)tree(?:maple|elm|oak|forest|pine|aspen|beech|dead|blasted|snag)|sapling|deadpine|timbertree',re.I)
BUILDING=re.compile(r'farmhouse|officebuilding|shack(?!wall)|ruinedhouse|rowhouse|townhouse|^house\d|housewhole|^skyscraper|^building\d|oldbarn|mobilehome|watertower|watertank|substation|busstop|caravantrailer|guardtower|traincar|radio.?tower',re.I)
PROP=re.compile(r'barrel|trash|junk|streetlamp|lamp|crate|couch|bottle|bucket|lantern|candle|pitcher|chair|bench|stool|shelf|bunk|coffin|bin|desk|cooler|cabinet|trolley|parked|newspaper|television|mailbox|dresser|kitchen|mattress|fridge|refrigerator|cashregister|terminal|carwreck|girder|rustycar|truck|busstop|shoppingcart|forklift|tricycle|cart|toolbox|wirebasket|cabinet|rockpile|sofa|stove|trashcan|garden|tires?|tyre|trailer|piano|suitcase|luggage|reel|tub|tire|manhole|generator|garden|picnic|chair|pallet|icebox|stretcher|bicycle|deskfan|fanoffice|painting|planter|pump|overpasslight|totem|matress|cannon|weld|sink|barbeque|tombstone|gravestone|graveyard|newstand|hydrant|phonebooth|radiator|vending|boxcar|cardboard|trunk|telephone|wrecked|statue|basket|clock|locker|filing|roadcone|soda|bathroom|trashbag|wagon|coach|flagpole|streetlight|statcar|parking|benches|container|safewall|floor.?safe|roadblock|firering|cupboard|carton|sculpture|factorymachine|windmill|lawnmower|signpost|tables?',re.I)
def physical(size):
    """Min estimated diameter of the grasp, in meters. A plank is easier than a cube."""
    a,b,c=sorted(size)
    return (.15*a+.35*b+.50*c)/52.4934375
def grade(shape):
    return next((n for n,m in enumerate(DIA[:-1]) if m+.00001>=physical(shape)),16)
def describe(row,category):
    box=row['obnd']
    if not box or len(box)!=6:return 'missing_bounds'
    ext=[max(0,b-a)for a,b in zip(box,box[3:])]
    a,b,c=sorted(ext)
    if not row.get('modl') or c<2 or b<1:return 'degenerate_bounds'
    if max(abs(x) for x in box)>1.25*c:return 'distant_pivot'
    ed=row['edid']
    label=ed+' '+row['modl']
    if PLACEHOLDER.search(label):return 'development_placeholder'
    if PART.search(label):return 'special_effect_or_marker'
    if category=='scenery':
        if row["group"] in ("DOOR","FLOR"):return 'door_or_crop'
        tree=bool(TREE.search(label))
        house=bool(BUILDING.search(ed))
        if c<7 or b<3 or (a==0 and b>15):return 'plane'
        if not (tree or house or PROP.search(label) or (row['group'] in ('FURN','CONT') and row['has_full'])):return 'non_prop_scenery'
        if STRUCTURE.search(ed) and not (tree or house):return 'building_part'
        if "modular" in label.lower() or "workshopkit" in label.lower():return 'building_part'
        if any(z in label.lower() for z in ('button','activatesound','explosion','turrettrap','mannequin','corpse','deadbody','staticskeleton','fragment','combocollision','bridge','swinging','firedamage','pileofbodies','molotov','lasertrip','elevator','inflight','debriscloud','dismembered','portal','lowpoly','lodonly','gorebag','animatedwater','lodmodel','laserwall','powerarmorstation','precomb','waterplane','conveyorbelt','tunnel','cutout','splash','flying','chargen','collectron','ventilator','braindamage','ragdoll')):return 'unsafe_scenery'
    else:
        tree=house=False
    t=grade(ext)
    if house:t=16
    if tree:t=max(t,13)
    if c>min(1500,2.4*UNIT*DIA[t]):return 'oversize'
    if c < (3 if t<4 else 7):return 'too_small'
    # Ignore off-center sections of world kits, buried landscape, and ground effects.
    if category=='scenery' and (abs(box[0]+box[3])>c*1.36 or abs(box[1]+box[4])>c*1.36 or box[2]>c*.42 or box[5]<0):return 'scenery_pivot'
    slim=min(1.,max(0.,(c/max(1,b)-1.72)/2.15))
    kind=1 if tree else item_axis(ed,box,slim)
    tip=end_distance(box,kind)
    q=UNIT*DIA[t]*2.5/255.
    span=min(254,max(1,round(c/q)))
    depth=min(127,max(1,round(96*tip/c)))
    floor=min(255,max(0,128+round(-box[2]*112/c)))
    packed=0x800000 | span<<15 | depth<<8 | floor
    return t,kind,packed
def family(r,category):
    e=r["edid"].lower()
    if category!="scenery":
        return 0 if r["group"] in {"WEAP","ARMO"} else 1
    if TREE.search(r["edid"]+" "+r["modl"]):return 2
    # Class 3 also gives long street lights priority on the sphere.
    # A desk lamp, a clamp and a lamp base should never inherit that bonus.
    if 'clamp' in e:return 11
    if 'desklamp' in e:return 12
    if 'oillamp' in e:return 14
    if 'lamp' in e:
        if ('streetlamp' in e or 'lamppost' in e) and 'base' not in e:return 3
        return 13
    if 'cardboard' in e and 'box' in e:return 15
    if e.startswith(('cartwheeled','cartdiagnostic')) or 'shoppingcart' in e:return 16
    if 'busstop' in e:return 10
    if re.search(r"wreck|trailer|parked|truck|taxi(?!dermy)|motorcycle|^(?:car(?!d|pet|t)|bus|van(?:\d|_)|sedan)|bicycle",e):return 4
    if re.search("rubble|rockpile|concrete",e):return 5
    if r["group"]=="FURN" or re.search("table|chair|bed|sofa|desk|stool|bench|wardrobe|shelf|cabinet|dresser",e):return 6
    if 'barrel' in e:return 7
    if r["group"]=="CONT" or re.search("crate|icebox|cooler|trunk|locker|box",e):return 8
    if BUILDING.search(e):return 9
    if re.search("tower|signpost|tank|pillar|structure",e):return 10
    return 11
def u(n):return struct.pack('<I',n)
def text(x):return x.encode("utf8")+b"\0"
def sub(s,b):return s.encode('ascii')+struct.pack('<H',len(b))+b
def record(k,n,p):
    return k.encode('ascii')+struct.pack('<IIIIHH',len(p),0,n,0,131,0)+p
def group(k,body):
    return b'GRUP'+u(len(body)+24)+k.encode('ascii')+bytes(12)+body
def make(side):
    # Row IDs are local to this plugin. The upper byte is supplied by the game.
    # Seven mounting profiles x 17 tiers. Lookup is O(1) for either a world
    # item by list index or a randomly selected course model by form ID.
    prefix=2<<24
    rows=[];metrics=[];kinds=[];effects=bytearray();pool=[[] for _ in range(17)]
    valid_by=Counter();seen=set();counts=Counter();excluded=Counter()
    examples={};actors=bytearray();marker=prefix+0x80E
    for cat in KEYS:
        for r in side.get(cat,[]):
            idx=len(rows)
            if idx>=65536:raise ValueError("Use the category caps to fit 65,536 catalog rows.")
            kinds.append(prefix+0x880+family(r,cat))
            details=describe(r,cat)
            if isinstance(details,str):
                rows.append(marker);metrics.append(marker)
                excluded[details]+=1
                continue
            t,kind,code=details
            local=((t*7+kind+1)<<16)+idx
            assert (0x10000<=local<0x800000 and 0x800000<=code<0xfff000)
            fid=prefix+local
            p=sub("EDID",text(f"SRVisual_{idx:05d}"))+sub("OBND",struct.pack("<6h",*r["obnd"]))
            p+=sub("MODL",text(r["modl"]))+sub("MODT",struct.pack("<5I",4,0,0,0,0))
            actor_id=prefix+0x780000+idx
            p+=sub("DNAM",u(1))
            actors+=record("ARTO",actor_id,p)
            effects+=record("RFCT",fid,sub('EDID',text(f"SREffect_{idx:05d}"))+sub("DATA",struct.pack("<3I",actor_id,0,4)))
            rows.append(fid)
            metrics.append(prefix+code)
            valid_by[cat]+=1;counts[r['group']]+=1
            key=r["modl"].casefold()
            if key not in seen:
                pool[t].append(fid)
                seen.add(key)
                examples.setdefault(str(t),[]).append((idx,r["edid"]))
    ids=sorted(set(metrics+kinds+[marker]))
    words=b''.join(record('KYWD',i,sub('EDID',text(f"SRSupport_{i&0xffffff:06X}")))for i in ids)
    lists={0x810:("Visual",rows),0x811:("Geometry",metrics),0x812:("Category",kinds)}
    for i,p in enumerate(pool):
        lists[0x820+i]=("Tier"+str(i),p)
    contents=b''
    for fid,(k,li) in lists.items():
        p=sub('EDID',text("SRAtlas"+k))+b''.join(sub("LNAM",u(x))for x in li)
        contents+=record("FLST",prefix+fid,p)
    masters=['Fallout4.esm','ScrapRollExtras.esp']
    total=len(ids)+2*sum(valid_by.values())+len(lists)+4
    head=sub("HEDR",struct.pack("<fII",1.0,total,(max(ids)&0xffffff)+1))
    head+=sub("CNAM",text("Party1Noodle"))+sub("SNAM",text("Scrap Roll catalog. Display objects only."))
    for name in masters:
        head+=sub("MAST",text(name))+sub("DATA",bytes(8))
    binary=record("TES4",0,head)+group("KYWD",words)+group("FLST",contents)+group("RFCT",effects)+group("ARTO",actors)
    report=dict(rows=len(rows),mapped=sum(valid_by.values()),unique_geometries=len(set(metrics)-{marker}),active_by_category=dict(valid_by),
        active_by_type=dict(counts),excluded=dict(excluded),choices=[len(x) for x in pool],
        examples={k:v[:5] for k,v in examples.items()},sha256=hashlib.sha256(binary).hexdigest(),matching_catalog=side['esp_sha256'])
    return binary,report
def bundle(source,out):
    source=Path(source).resolve();out=Path(out).resolve()
    side=json.loads((source/"ScrapRollExtras.json").read_text("utf8"))
    assert side['schema'] in (1,2,3)
    with zipfile.ZipFile(source/"ScrapRollExtras.zip") as z:base=z.read("ScrapRollExtras.esp")
    if hashlib.sha256(base).hexdigest()!=side['esp_sha256']:raise ValueError("Stale catalog. Regenerate both files together.")
    binary,report=make(side)
    out.mkdir(exist_ok=True,parents=True)
    for name,b in (('ScrapRollAtlas.esp',binary),('ScrapRollExtras.esp',base)):
        path=out/name
        if path.is_symlink() or (path.is_file() and path.stat().st_nlink!=1):raise ValueError("Invalid plugin destination")
        path.write_bytes(b)
    (source/'atlas-summary.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,default=ROOT/'extensions/out')
    ap.add_argument('--output',type=Path,default=ROOT/'build/Expanded')
    opts=ap.parse_args()
    print(json.dumps({k:v for k,v in bundle(opts.source,opts.output).items() if k!='examples'},indent=2))
