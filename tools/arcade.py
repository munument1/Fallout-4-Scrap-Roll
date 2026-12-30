"""Build the game data and the Papyrus vehicle controller."""
from objects import info,emit
import street_props
from contact import SKINS,pins
import pile
from pap import ROOT,OUT,compile_all,DATA
from pathlib import Path
from nif import Nif
from release import TRACKS
import json, struct, shutil, math
from collections import defaultdict
from esm import recs,subs
P=struct.pack
def U(i):return P("<I",i)
def Z(t):return t.encode("utf-8")+b"\0"
def W(t):return P("<H",len(t.encode("utf-8")))+t.encode("utf-8")
def K(k,b):return k.encode("ascii")+P("<H",len(b))+b
def fields(**k):return b"".join(K(t,b) for t,b in k.items())
def record(t,id,b,flags=0):return t.encode("ascii")+P("<IIIIHH",len(b),flags,id,0,131,0)+b
def group(t,rows):
    body=b"".join(rows)
    return b"GRUP"+P("<I4sIII",24+len(body),t.encode("ascii"),0,0,0)+body
def addscript(name):return P("<HHH",6,2,1)+W(name)+P("<BH",0,0)
def copy(a,b):
    b.parent.mkdir(exist_ok=True,parents=True)
    if not b.exists() or (a.stat().st_size,a.stat().st_mtime_ns)!=(b.stat().st_size,b.stat().st_mtime_ns):shutil.copy2(a,b)
def add_pins(origin,target,base_radius=None):
    n=Nif(origin.read_bytes())
    assert n.types[0]=="NiNode"
    b=n.b[0]
    pos=struct.calcsize("<IIiI3f9ffi")
    count=struct.unpack_from("<I",b,pos)[0]
    assert len(b)==pos+4+count*4
    kids=b[pos+4:]
    # A point and orthonormal basis for each of the 20 retained props. The last
    # node is required by the game's PlaceAtNode attachment convention.
    transforms=list(pins(SKINS[origin.stem] if base_radius is None else base_radius))
    transforms.append(("REF_ATTACH_NODE",(0,0,0),(1,0,0,0,1,0,0,0,1)))
    for name,(x,y,z),m in transforms:
        n.str.append(name)
        kids+=U(len(n.b))
        n.types.append("NiNode")
        n.b.append(P("<IIiI3f9ffiI",len(n.str)-1,0,-1,14,x,y,z,*m,1,-1,0))
    n.b[0]=b[:pos]+U(count+len(transforms))+kids
    target.parent.mkdir(exist_ok=True,parents=True)
    target.write_bytes(n.write())
    assert Nif(target.read_bytes()).write()==target.read_bytes()
def stage():
    src=ROOT/"build/Data"
    from plain import make
    import hatstand
    from kit import put
    put(src/"Meshes/ScrapRoll/HatStand.nif",hatstand.make().compile())
    shells=ROOT/"qa/shells.json"
    if (not shells.is_file() or
        any((ROOT/"tools"/(stem+".py")).stat().st_mtime_ns>shells.stat().st_mtime_ns
            for stem in ("pile","shell_objects","shell_streets","geometry","kit")) or
        any(not (src/"Meshes/ScrapRoll"/(pile.label(i)+".nif")).is_file() for i in range(len(pile.GATES)))):
        pile.build()
    spheres=ROOT/"build/Spheres"
    if any(not (spheres/(k+".nif")).exists() or (ROOT/("tools/"+t+".py")).stat().st_mtime_ns>(spheres/(k+".nif")).stat().st_mtime_ns for t in ("plain","polar") for k in SKINS):make()
    # Unskinned prototypes and discarded wardrobe options must never ship.
    excluded={"Helmet","Pack","PushLow","PushMid","PushHigh","PushGO",
              "Worker","WorkerB","Mole","Roach","Walker"}
    # A collected lot can have a more legible model. Only omit its baseline
    # proxy when an independent floor also exists for the stationary scene.
    board=json.loads((ROOT/"qa/boards.json").read_text(encoding="utf8"))
    omitted={key for key,row in board["models"].items() if "plate" in row and "mounted" in row}
    for variant in (False,True):
        for key in excluded:
            if variant and key=="Helmet":continue
            old=OUT/"Meshes/ScrapRoll"/("Wear" if variant else "")/(key+".nif")
            if old.is_file() and not old.is_symlink() and old.resolve().is_relative_to(OUT.resolve()):
                old.unlink()
    for pattern in ("Meshes/ScrapRoll/Map*.nif","Materials/ScrapRoll/GameLand*.bgsm"):
        for old in OUT.glob(pattern):
            rel=old.relative_to(OUT)
            if not (src/rel).exists() or old.stem in omitted:
                assert old.is_file() and not old.is_symlink() and old.resolve().is_relative_to(OUT.resolve())
                old.unlink()
    for name in ("Meshes","Materials","Textures"):
        for orig in (src/name/"ScrapRoll").rglob("*"):
            if name=="Meshes" and (orig.stem in SKINS or orig.stem in excluded or orig.stem in omitted):continue
            if orig.is_file():copy(orig,OUT/orig.relative_to(src))
    for name in ("RowHouses","CityBlock","RailYard","Ballpark","HarborPier","OldTown","Waterfront",
                 "Downtown","Peninsula","Borough","MetroCore","BostonLand",
                 "BrickMill","StateDome","ClockTower","GlassSpire","SkyBridge","HarborIsles",
                 "CharlesBend","QuarryRidge","CoastalCape","BlueHills","MetroDelta"):
        mesh=Path("Meshes/ScrapRoll")/(name+".nif")
        copy(ROOT/"build/Districts"/mesh,OUT/mesh)
    retired=OUT/"Interface/ScrapRollHud.swf"
    if retired.is_file() and not retired.is_symlink() and retired.resolve().is_relative_to(OUT.resolve()):retired.unlink()
    for path in (ROOT/"standalone/Data").rglob("*"):
        if path.suffix.lower()==".swf" or path.name=="ScrapRollHud.pex":continue
        if path.suffix==".nif" and path.stem in excluded and path.stem!="Helmet":continue
        if path.is_file():copy(path,OUT/path.relative_to(ROOT/"standalone/Data"))
    for tree in (ROOT/"pose/Data",ROOT/"pose/OptionalTall/Data"):
        for entry in tree.rglob("*.hkx"):
            assert entry.name == "PoseA_Idle1.hkx"
            copy(entry,OUT/entry.relative_to(tree))
    copy(ROOT/"standalone/ScrapRollQuiet.esl",OUT/"ScrapRollQuiet.esl")
    for title,_ in TRACKS:
        copy(ROOT/f"audio/{title}.wav",OUT/f"Music/ScrapRoll/{title}.wav")
    # A pin is a tiny, collision-free carrier for a model-only effect.
    # Only its root transform and tiny renderable shape are needed. The
    # visible effect is supplied separately by the local game archive.
    from kit import Model
    from models import ell
    carrier=Model("Carrier")
    ell(carrier,"Orange",(0,0,0),(16.,16.,16.),4,2)
    assert sum(len(faces) for _,(faces,_,_) in carrier.tris())==8
    pin=Nif(carrier.compile())
    pin.str[0]="ScrapRollCarrier"
    shape=bytearray(pin.b[1])
    struct.pack_into('<f',shape,64,0.003125)
    pin.b[1]=bytes(shape)
    (OUT/"Meshes/ScrapRoll/Pin.nif").write_bytes(pin.write())
    # The stationary pivot is one tiny carrier with the precomputed socket bases.
    add_pins(OUT/"Meshes/ScrapRoll/Pin.nif",OUT/"Meshes/ScrapRoll/Pivot.nif",64.)
    for style in SKINS:
        add_pins(spheres/f"{style}.nif",OUT/f"Meshes/ScrapRoll/{style}.nif")
        old=OUT/f"Meshes/ScrapRoll/{style}Pins.nif"
        if old.is_file() and not old.is_symlink() and "REF_ATTACH_NODE" in Nif(old.read_bytes()).str:old.unlink()

def build(catalog):
    rows=defaultdict(list)
    seen=set()
    def add(sig,i,d,flags=0):
        assert i not in seen
        seen.add(i);rows[sig].append(record(sig,0x1000000+i,d,flags))
    def actor(i,name,path,bounds=(-18,-18,-18,18,18,18),text=None):
        props=fields(EDID=Z("SR"+name))
        if i in (0x810,0x813,0x814,0x815,0x823):props+=K("VMAD",addscript("ScrapRollDrive"))
        props+=fields(OBND=P("<6h",*bounds))
        if text:props+=K("FULL",Z(text))
        props+=fields(MODL=Z(path),MODT=P("<5I",4,0,0,0,0),PNAM=U(0x334ccc),FNAM=P("<H",0))
        add("ACTI",i,props)
    def msg(i,name,text,choices):
        data=fields(EDID=Z("SR"+name),DESC=Z(text),INAM=U(0),DNAM=U(1))
        for c in choices:data+=K("ITXT",Z(c))
        add("MESG",i,data)
    add("QUST",0x800,fields(EDID=Z("ScrapRollMain"),VMAD=addscript("ScrapRollRun"),
                    DNAM=bytes.fromhex("110100000000000000000000"),NEXT=b"",ANAM=U(0)))
    # Keep the original form IDs. Slots 811, 812, 816, 817 and 81A are retired.
    for i,name in ((0x810,"Core"),(0x813,"Salvage"),(0x814,"Furniture"),(0x815,"District"),
                   (0x818,"Road"),(0x819,"Rubble"),(0x81b,"Lift"),(0x81c,"Skyline")):
        actor(i,name,"ScrapRoll\\"+name+".nif")
    for j in range(len(pile.GATES)):
        key=pile.label(j)
        actor(pile.FIRST+j,key,"ScrapRoll\\"+key+".nif",(-82,-82,-82,82,82,82))
    actor(0x823,"CoreLarge",r"ScrapRoll\CoreLarge.nif")
    actor(0x824,"Pin",r"ScrapRoll\Pin.nif",(-1,-1,-1,1,1,1))
    actor(0x825,"Pivot",r"ScrapRoll\Pivot.nif",(-1,-1,-1,1,1,1))
    actor(0x826,"VaultPartyHat",r"ScrapRoll\HatStand.nif",(-24,-20,0,24,20,85),"Scrap Roll Party Hat")
    for j,r in enumerate(catalog):
        add("ARTO",0xc00+j,fields(EDID=Z("SRArt"+str(j)),OBND=P("<6h",*r["box"]),MODL=Z(r["path"]),
             MODT=P("<5I",4,0,0,0,0),DNAM=U(1)))
        add("RFCT",0xd00+j,fields(EDID=Z("SRFX"+str(j)),DATA=P("<3I",0x1000c00+j,0,4)))
        if r['kind']=="ART" and r["model"]<0x81d:continue
        actor(r['model'],"Prop"+str(r['model']),r['path'],r['box'])
    def group_of(i,name,ids):
        add("FLST",i,fields(EDID=Z("SR"+name))+b"".join(K("LNAM",U(local)) for local in ids))
    group_of(0x860,"SafeJunk",[r['name'] for r in catalog if r["kind"]=="MISC"])
    # Race and NPC keywords from the base game. Use a single area query,
    # then sample untagged actors separately. This is not a race allow-list.
    group_of(0x863,"ActorTypes",[0x13794,0x13795,0x13798,0x2CB72,0x2CB73,0x2866C,
        0xB2BF3,0x179C60,0x14F6A5,0x136253,0x1157E8,0x10D529,0x10C3CE,0x108178,
        0xF9899,0xEAFB7,0xE58C7,0xB3D83,0x90E55,0x64C63,0x76A08,0x6E5A5,0x6D7B6,
        0x6B4F2,0x636DE,0x21AD0,0x2CB97,0x2CB71,0x2CB70,0x294BC,0x317AA])
    group_of(0x864,"ActorLedger",[])
    group_of(0x865,"ExtraActorBases",[])
    group_of(0x866,"LooseLedger",[])
    group_of(0x867,"StreetBases",street_props.bases())
    group_of(0x862,"DisplayEffects",[0x1000d00+j for j in range(len(catalog))])
    group_of(0x861,"DisplayModels",[0x1000000+r['model'] for r in catalog])
    msg(0x830,"ChooseMode","SCRAP ROLL      1 / 3\n\nChoose a mode.\nTime Attack lasts 3 minutes. Scavenge transfers loose junk to your inventory.",
        ["Free Play","Time Attack","Scavenge","Main Menu"])
    msg(0x831,"ChooseSize","SCRAP ROLL      2 / 3\n\nChoose your starting diameter.\nAt 2.90 m you can pick up people.",
        ["0.18 m   Tiny","0.50 m   Desktop","0.92 m   Crawlers","1.48 m   Long tools","1.72 m   Burrowers","2.40 m   Street","2.90 m   People","Back"])
    msg(0x833,"ChooseStart","SCRAP ROLL      3 / 3\n\nChoose a starting area.\nHere starts in your current location. Scrap Yard is for practice.",
        ["Here","Scrap Yard","Sanctuary Hills","Red Rocket","Starlight Drive-In","Diamond City","Goodneighbor","More places","Back"])
    msg(0x834,"MoreStarts","SCRAP ROLL      3 / 3\n\nChoose a starting area.\nDLC locations need the matching expansion.",
        ["Concord","Boston Common","The Institute","DC Security Office","Far Harbor","Nuka-Town USA","Nuka-Town Market","Back"])
    import regions
    regions.menus(msg,regions.read())
    msg(0x836,"LeaveRound","SCRAP ROLL\n\nEnd this round and return to the main menu?\nYou can review your results before leaving.",
        ["No, keep playing","Yes, end round"])
    msg(0x837,"LeaveSetup","SCRAP ROLL\n\nReturn to the main menu?",
        ["No, go back","Yes, main menu"])
    # Let MusicManager cycle the four tracks. The old 100-play loop on
    # the first selection would prevent the rest of the playlist starting.
    add("MUSC",0x850,fields(EDID=Z("SRScrapRollScore"),FNAM=U(0x2e),PNAM=P("<HH",1,10000),WNAM=P("<f",.55),
                            TNAM=b"".join(U(0x01000851+i) for i in range(len(TRACKS)))))
    for i,(title,seconds) in enumerate(TRACKS):
        add("MUST",0x851+i,fields(EDID=Z("SR"+title+"Track"),CNAM=U(0x6ed7e048),
                                  FLTV=P("<f",seconds),DNAM=P("<f",.10),ANAM=Z(fr"Data\Music\ScrapRoll\{title}.wav")))
    order="ACTI QUST FLST RFCT MESG MUST MUSC ARTO".split()
    assert not set(rows)-set(order)
    head=fields(HEDR=P("<fII",1.,len(seen)+len(rows),max(seen)+1),CNAM=Z("Party1Noodle"),
                SNAM=Z("Scrap Roll. Use a new dedicated profile."),MAST=Z("Fallout4.esm"),DATA=bytes(8))
    data=record("TES4",0,head)+b"".join(group(k,rows[k])for k in order if k in rows)
    (OUT/"ScrapRoll.esp").write_bytes(data)
    print(len(data),"bytes",len(seen),"new forms only")

if __name__=="__main__":
    from lot_titles import generate
    generate()
    stage()
    catalog=emit(info())
    compile_all(("ScrapRollRun","ScrapRollData","ScrapRollDrive","ScrapRollMotion","ScrapRollHud","ScrapRollLabels","ScrapRollLod","ScrapRollLots"))
    build(catalog)
