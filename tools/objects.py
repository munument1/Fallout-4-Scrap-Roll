"""Build course rows. Native names come from the game and map labels from ScrapRollLabels."""
from pap import ROOT,DATA,S
from contact import describe,basis,MOUNTS
from esm import recs,subs
from pathlib import Path
import struct,json,math
from boston_scale import source as coastline
import street_props
BOSTON=float(coastline()["gate_m"])
DIA=(.18,.26,.36,.50,.70,.92,1.08,1.26,1.48,1.72,2.,2.4,2.9,3.5,4.5,6.5,9.,12.,
     24.,55.,110.,200.,370.,650.,1200.,2100.,3800.,6500.,10000.,16000.,BOSTON)
QUOTA=(7,8,10,10,12,10,12,12,14,12,14,14,16,18,16,18,20,16,14,13,12,11,10,10,10,10,10,10,10,10,1)
LABELS="TINY CUTLERY POCKET DESK TOOLBOX CRAWLERS KITCHEN WORKSHOP HEAVY BURROWERS FURNITURE STREET PEOPLE GROUND MACHINERY TIMBER BUILDINGS GIANTS ROWS BLOCKS RAILWAYS LANDMARKS AIRSHIPS TOWNS WATERFRONT DOWNTOWN PENINSULA BOROUGHS SKYLINE CITY BOSTON".split()
assert len(QUOTA)==len(DIA)==len(LABELS) and all(a<b for a,b in zip(DIA,DIA[1:]))
# These use the mod's own meshes. Positive IDs only supply the translated label.
EXTRAS=[
 (13,0x106d99,0x818,"Road",.12,1.0),(13,0xbafb0,0x819,"Rubble",0.,1.0),
 (14,0x54cb0,0x81d,"Car",.35,1.0),
 (22,0x76a38,0x81b,"Lift",.6,.81),
 (16,0x19d3f6,0x81e,"House",0.,1.12),(21,0x1daf7,0x81f,"Tower",.8,.78),
 (28,-12,0x81c,"Skyline",0.,.82),
 # Negative labels are translations of our original miniatures, never form lookups.
 # In the map tiers the last column is the represented span / gate diameter.
 (18,-1,0x840,"RowHouses",.24,.74),(19,-2,0x841,"CityBlock",.05,.78),
 (20,-3,0x842,"RailYard",.59,.83),(21,-4,0x843,"Ballpark",.10,.79),
 (22,-5,0x844,"HarborPier",.68,.84),(23,-6,0x845,"OldTown",.06,.77),
 (24,-7,0x846,"Waterfront",.35,.82),(25,-8,0x847,"Downtown",.09,.76),
 (26,-9,0x848,"Peninsula",.43,.80),(27,-10,0x849,"Borough",.07,.80),
 (29,-11,0x84a,"MetroCore",.12,.83),(30,-13,0x84b,"BostonLand",0.,1.0),
 (18,-14,0x880,"BrickMill",.15,.84),(19,-15,0x881,"StateDome",.12,.82),
 (20,-16,0x882,"ClockTower",.75,.90),(21,-17,0x883,"GlassSpire",.81,.87),
 (22,-18,0x884,"SkyBridge",.70,.86),(23,-19,0x885,"HarborIsles",.23,.80),
 (24,-20,0x886,"CharlesBend",.18,.84),(25,-21,0x887,"QuarryRidge",.23,.82),
 (26,-22,0x888,"CoastalCape",.34,.84),(27,-23,0x889,"BlueHills",.16,.85),
 (29,-24,0x88a,"MetroDelta",.10,.85),
 (11,0x86215,0x820,"Lamp",1.,.72),
 (13,0x4a071,0x821,"Tree",.83,.63),
 (15,0x1236b6,0x822,"Snag",1.,.86)]
# Native fixtures use the installed display mesh and name. They never enter SafeJunk.
FIXTURES=[
 (0xbc249,5,.1),  # Broken terminal
 (0x18cd4,8,.1),(0x183d03,8,.65),
 (0xe7d9a,9,.25),  # Closed stepladder
 (0x1a75ac,10,.1),(0x49da2,10,0.),(0x222cf,11,.37),(0x21e7a,11,.14),
 (0x4d20a,12,.35),(0x1ae0cd,12,.35),  # Floor jack and garage diagnostic cart
 (0x21dbc1,17,.15)]  # Truck
def info():
    loose=json.loads((ROOT/"qa/catalog.json").read_text("utf8"))['items']
    requests={int(r["form"],16):(r["tier"],r["long"]) for r in loose}
    requests.update({fid:(grade,long) for fid,grade,long in FIXTURES})
    entries=[]
    for sig,num,flags,ver,b in recs(DATA/"Fallout4.esm",{"MISC","CONT","FURN","STAT"}):
        if num not in requests:continue
        d=dict(subs(b))
        assert all(x in d for x in ('FULL','MODL','OBND'))
        assert sig!='MISC' or ('VMAD' not in d and 'CVPA' in d)
        tier,long=requests[num]
        box=struct.unpack("<6h",d["OBND"])
        span=max(b-a for a,b in zip(box,box[3:]))
        entries.append(dict(tier=tier,name=num,model=0,kind=sig,edid=d["EDID"][:-1].decode("ascii"),
                path=d["MODL"][:-1].decode('ascii'),box=box,slim=long,floor=-box[2],span=span,scale=1.))
    assert len(entries)==len(requests)
    # Bounds are broad phase only. Physical collision is deliberately not baked into course props.
    data=json.loads((ROOT/"qa/models.json").read_text("utf8"))['models']
    data.update(json.loads((ROOT/"qa/trees.json").read_text("utf8"))["models"])
    data.update(json.loads((ROOT/"qa/districts.json").read_text("utf8"))["models"])
    for g,n,i,k,l,a in EXTRAS:
        if g>=17:
            # Geographic distance stays logical until a prop is placed or mounted.
            # The Boston model's XY bounding box is narrower than its enclosing disk.
            width=max(data[k]['dimensions'])
            if k=="BostonLand":
                geo=coastline()
                pts=[p for r in geo["rings_m"] for p in r]
                width_m=max(max(axis)-min(axis) for axis in zip(*pts))
                a=width_m/DIA[g]
            a=a*DIA[g]*69.99125/width
        box=[math.floor(q) for q in data[k]['bounds'][0]]+[math.ceil(q) for q in data[k]['bounds'][1]]
        entries.append(dict(tier=g,name=n,model=i,kind="ART",edid=k,path="ScrapRoll\\"+k+".nif",
            box=box,slim=l,floor=-box[2],span=max(data[k]['dimensions']),scale=a))
    entries.sort(key=lambda d:(d['tier'],d['name']))
    assert len(set(e["name"] for e in entries))==len(entries)<=256
    for i,r in enumerate(entries):
        if not r["model"]:r["model"]=0x900+i
        describe(r)
    assert {d['tier'] for d in entries}==set(range(len(DIA)))
    return entries
def number(x):
    if isinstance(x,str):return '"'+x+'"'
    if isinstance(x,int):return str(x)
    return format(x,'.9f').rstrip('0').rstrip('.')+('.0' if x==int(x) else '')
def emit(rows):
    lines=['Scriptname ScrapRollData Hidden','; Generated by tools/objects.py against the local Fallout4.esm.','']
    def array(name,t,vals):
        vals=list(vals)
        if len(vals)>128:
            array(name,t,vals[:128])
            array(name+"B",t,vals[128:])
            return
        lines.extend([f'{t}[] Function {name}() Global',f'    {t}[] a = new {t}[{len(vals)}]'])
        for i,x in enumerate(vals):
            if x!=0:lines.append(f'    a[{i}] = {number(x)}')
        lines.extend(['    Return a','EndFunction',''])
    array('Diameters','Float',DIA)
    array('Scores','Float',((b**3-a**3)/q for a,b,q in zip(DIA,DIA[1:]+(DIA[-1]*1.035,),QUOTA)))
    array('Names','String',LABELS)
    array('Start','Int',[next(i for i,r in enumerate(rows)if r['tier']==k)for k in range(len(DIA))]+[len(rows)])
    array('Tiers','Int',(r['tier']for r in rows))
    array('Tags','Int',(r['name']for r in rows))
    array('Slender','Float',(r['slim']for r in rows))
    array('Floors','Float',(r['floor']*r['scale']for r in rows))
    array('Spans','Float',(r['span']*r['scale']for r in rows))
    array('Sizes','Float',(r['scale'] for r in rows))
    for k,c in enumerate("XYZ"):
        array("Socket"+c,"Float",(basis(j)[2][k] for j in range(20)))
    array("Pivot","Float",(a[1] for a in MOUNTS))
    array("Limits","Float",(a[2] for a in MOUNTS))
    array("Mounts","Int",(r["mount"] for r in rows))
    array("Tips","Float",(r["end"] for r in rows))
    focus={8:"Broom01",11:"Lamp",13:"Tree",15:"Snag",17:"Truck_Cheap01",21:"Tower",22:"Lift"}
    array("Highlights","Int",(next((i for i,r in enumerate(rows) if r["edid"]==focus.get(g)),-1) for g in range(len(DIA))))
    lines.append(street_props.lookup())
    (S/"ScrapRollData.psc").write_text("\n".join(lines),"utf8")
    (ROOT/"qa/arcade-catalog.json").write_text(json.dumps(rows,indent=1),"utf8")
    return rows
if __name__=="__main__":emit(info())
