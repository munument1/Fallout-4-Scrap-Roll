"""Exercise compiled travel, door contact and the quest's F8 flow with mock engine calls."""
import json
import math
import operator
import struct

from build_routes import PEX, PSC, ROOT, Pex, clean, produce, sha, verify_pex, verify_plugin, verify_routes_pex, departure_points
from build_arcade import PLAN, OUT, PERSISTENT, verify_source
from pex import Id
from esm import recs, subs
import regions
from routes import ENTRIES
from survey import STARTS, records, key, REC, fields

SCRIPTS = ("ScrapRollTravel","ScrapRollArcade","ScrapRollRoutes")
RAW = {s:(PEX.parent/(s+".pex")).read_bytes() for s in SCRIPTS}
PROGRAM = {s.lower():Pex(raw).functions for s,raw in RAW.items()}
OPS = {"IAdd":operator.add,"FAdd":operator.add,"ISub":operator.sub,"FSub":operator.sub,
       "IMul":operator.mul,"StrCat":operator.add,
       "FMul":operator.mul,"CmpEq":operator.eq,"CmpLt":operator.lt,"CmpLte":operator.le,
       "CmpGt":operator.gt,"CmpGte":operator.ge}
GATE = 0x77A87
PLAYER = 0x14
PLUGIN = "ScrapRoll.esp"
PERMIT = 0x1200
YARD_OFFSET = 0x79E000
STARS = 0xFBA50
ROAD = (-94.0, -85.0, 8.0)
CITY = 0x1CAD7
OFFICE = 0x1EDC
PERSIST = [int(i,16) for i in PERSISTENT]
TEMP = [int(t["id"],16) for t in PLAN[8:-1]]
BLOCKERS = set(PERSIST+TEMP)
# Expected policy is independent of the generator. Exercise the former cap,
# the new town boundary and the largest supported scale on every DLC order.
TOWN_OPEN = (9., 11.999, 12., 13., 649.99)
TOWN_CLOSED = (650., 650.001, 25000.)

def f32(v):
    return struct.unpack("<f",struct.pack("<f",v))[0]

class Sim:
    program = PROGRAM

    def __init__(self, coast=9, nuka=13, slot=0x30):
        self.index = {"Fallout4":0,"ScrapRoll":slot}
        self.addons = {}
        if coast:
            self.index["DLCCoast"]=coast
        if nuka:
            self.index["DLCNukaWorld"]=nuka
        self.manifest = (slot<<24)|PERMIT
        self.known = {self.manifest,PLAYER}
        self.allow = list(PERSIST)
        self.refs = {}
        self.interiors = set()
        self.deleted = set()
        self.disabled = set()
        self.locked = {GATE}
        self.missing = set()
        self.blocked = set()
        self.open, self.loaded = False,True
        self.actions = []
        self.messages = []
        self.moves = []
        self.states = {}
        self.yaw = None
        self.waits = 0
        self.preflights = 0
        self.failed_move = False
        for file in self.index:
            if file == "ScrapRoll":
                continue
            for raw,r in records(file).items():
                actual = self.remap(file,int(raw,16))
                self.known.add(actual)
                if r["sig"] == "CELL" and r["w"] == "00000000":
                    self.interiors.add(actual)
                if r["sig"]=="REFR":
                    world,cell,base = [self.remap(file,int(r[k],16)) for k in ("w","c","base")]
                    self.refs[actual]=[base,world or None,cell,r["p"][:3]]
                    self.known.update([base,cell])
        for t in PLAN:
            i,base = int(t["id"],16),int(t["base"],16)
            self.refs[i]=[base,None,None,[0.,0.,0.]]
            self.known.update([i,base])
        self.place(STARS)

    def remap(self,file,raw):
        if raw < 0x01000000:
            return raw
        assert raw >> 24 == 1 and file != "Fallout4"
        return self.index[file]<<24 | (raw&0xFFFFFF)

    def place(self,ref,off=(0.,0.,0.)):
        base, self.world, self.cell, p = self.refs[ref]
        self.pos = [x+d for x,d in zip(p,off)]
        self.refs[PLAYER] = [7,self.world,self.cell,self.pos]

    def form(self,fid):
        return fid if fid in self.known and fid not in self.missing else None

    def invoke(self,fn,*args):
        return self.run("scraprollroutes",fn,list(args))

    def prepare(self):
        return self.run("scraprollarcade","Prepare",[])

    def prefix(self, filename):
        """Match the full filename, including dots, extension and light slots."""
        name = filename.casefold()
        if name in self.addons:
            return self.addons[name]
        for stem, slot in self.index.items():
            ext = ".esp" if stem.startswith("ScrapRoll") else ".esm"
            if name == stem.casefold()+ext:
                return slot << 24
        return None

    def static(self,cls,fn,args):
        cls = cls.lower()
        if cls in self.program:
            return self.run(cls,fn,args)
        if cls=="game":
            if fn=="GetPlayer":return PLAYER
            if fn=="IsPluginInstalled":return self.prefix(args[0]) is not None
            if fn=="GetForm":
                return self.form(args[0])
            if fn=="GetFormFromFile":
                fid,file=args
                prefix=self.prefix(file)
                if prefix is None:return None
                assert 0 < fid < 0x1000000
                if prefix>>24 == 0xFE:assert fid <= 0xFFF
                return self.form(prefix|fid)
            if fn=="IsMovementControlsEnabled":return self.states.get(fn,True)
            if fn=="IsVATSPlaybackActive":return self.states.get(fn,False)
        if cls=="debug" and fn=="Notification":
            self.messages.append(args[0])
            return None
        if cls=="utility" and fn=="Wait":
            self.waits += 1
            return None
        raise AssertionError((cls,fn,args))

    def method(self,who,fn,args):
        assert who is not None,(who,fn,args)
        if fn=="GetSize":
            assert who==self.manifest
            return len(self.allow)
        if fn=="GetAt":
            assert who==self.manifest
            return self.form(self.allow[args[0]])
        if fn=="IsDeleted":return who in self.deleted
        if fn=="IsDisabled":return who in self.disabled
        if fn=="IsLocked":return who in self.locked
        if fn=="GetBaseObject":return self.refs[who][0]
        if fn=="GetFormID":return who
        if fn=="IsInterior":return who in self.interiors
        if fn=="IsAttached":return self.states.get(fn,True)
        if fn=="Is3DLoaded":return self.loaded if who==GATE else self.states.get(fn,True)
        if fn in ("Disable","DisableNoWait"):
            assert who in BLOCKERS and args==[False]
            assert (fn=="Disable")== (who in PERSIST)
            if who not in self.blocked:
                self.actions.append((fn,who))
                self.disabled.add(who)
            return None
        if fn=="GetOpenState":
            assert who==GATE
            return 1 if self.open else 3
        if fn=="Lock":
            assert who==GATE and args==[False,False]
            self.actions.append((fn,who))
            self.locked.discard(who)
            return None
        if fn=="SetOpen":
            assert who==GATE and self.loaded and args==[True]
            self.actions.append((fn,who))
            self.open=True
            return None
        if fn.startswith("GetPosition"):
            return self.refs[who][3]["XYZ".index(fn[-1])]
        if fn=="GetWorldSpace" and who!=PLAYER:
            return self.refs[who][1]
        assert who == PLAYER,(who,fn,args)
        if fn=="GetWorldSpace":return self.world
        if fn=="GetParentCell":return self.cell
        if fn=="MoveTo":
            ref, dx,dy,dz,match = args
            assert match and ref not in BLOCKERS and ref!=GATE
            if self.refs[ref][1]==0xF94:
                assert set(PERSIST[:5]) <= self.disabled
            self.moves.append(ref)
            if not self.failed_move:
                self.place(ref,(dx,dy,dz))
            return None
        if fn=="SetAngle":
            assert args[:2]==[0.,0.]
            self.yaw=args[2]
            return None
        if fn in ("IsDead","IsBleedingOut","IsUnconscious","IsInCombat","IsInScene"):
            return self.states.get(fn,False)
        if fn=="GetSitState":return self.states.get(fn,0)
        raise AssertionError((who,fn,args))

    def frame(self,cls,values):
        return values

    def run(self,cls,fn,given):
        if cls.lower() == "scraprollarcade" and fn == "Prepare":
            self.preflights += 1
        out,params,locals_,code = self.program[cls][fn]
        assert len(given)==len(params)
        types = dict(params+locals_)
        v={k:None for k in types}
        v.update((k,f32(arg) if t.lower()=="float" else arg) for (k,t),arg in zip(params,given))
        v=self.frame(cls,v)
        def val(name):
            return v[name] if isinstance(name,Id) else name
        pc=0
        for _ in range(6000):
            if pc==len(code):
                assert out.lower()=="none"
                return None
            op,a=code[pc]
            dst=a[0]
            if op=="Return":return val(dst)
            if op in ("Jmp","JmpT","JmpF"):
                pc += a[-1] if op=="Jmp" or bool(val(dst))==(op=="JmpT") else 1
                continue
            if op=="CallMethod":
                v[a[2]]=self.method(val(a[1]),a[0],[val(x) for x in a[3:]])
            elif op=="CallStatic":
                v[a[2]]=self.static(a[0],a[1],[val(x) for x in a[3:]])
            elif op=="Not":
                v[dst]=not val(a[1])
            elif op=="Assign":
                v[dst]=val(a[1])
            elif op=="Cast":
                src=val(a[1])
                kind=types[dst].lower()
                if kind=="objectreference" and src not in self.refs:
                    src=None
                v[dst]=bool(src) if kind=="bool" else src
            elif op=="ArrayCreate":
                v[dst]=[None]*val(a[1])
            elif op=="ArrayLength":
                v[dst]=len(val(a[1]))
            elif op=="ArraySetElement":
                val(dst)[val(a[1])]=val(a[2])
            elif op=="ArrayGetElement":
                v[dst]=val(a[1])[val(a[2])]
            elif op in OPS:
                v[dst]=OPS[op](val(a[1]),val(a[2]))
                if op[0]=="F":
                    v[dst]=f32(v[dst])
            else:raise AssertionError((cls,fn,pc,op,a))
            pc+=1
        raise AssertionError(("loop",cls,fn,pc))

def deny(sim, fn, *args):
    before = (sim.preflights, len(sim.moves), len(sim.actions))
    assert not sim.invoke(fn,*args), (fn, args, sim.pos)
    assert before == (sim.preflights, len(sim.moves), len(sim.actions)), (fn, args, "preflight")


def test_sized_starts():
    # Compare fixed destinations with the compact picker index for every DLC order.
    denials = 0
    for coast,nuka in ((0,0),(10,0),(0,6),(9,13)):
        s = Sim(coast,nuka)
        for index in range(s.invoke("Count")):
            slot = s.invoke("Slot", index)
            if slot in (4,5,10,11):
                for d in TOWN_OPEN:
                    assert s.invoke("Allowed",slot,d) and s.invoke("GoAtSize",index,d), (slot,d)
                for d in TOWN_CLOSED:
                    assert not s.invoke("Allowed",slot,d)
                    deny(s,"GoAtSize",index,d)
                    assert s.messages[-1] == "Town entry requires a ball under 650 m."
                    denials += 1
                continue
            elif slot == 8:
                largest, blocked = 8.999, 9.
            elif slot == 9:
                largest, blocked = 1.30, 1.301
            elif slot == 12:
                largest, blocked = 1.60, 1.601
            else:
                # "Here" and the ordinary open-world spawn choices remain available.
                n = len(s.moves)
                assert s.invoke("GoAtSize", index, 90.)
                assert len(s.moves) == n + int(slot != 0)
                continue
            for d in (blocked, 25000.):
                deny(s,"GoAtSize",index,d)
                denials += 1
            assert s.invoke("GoAtSize", index, largest), (slot, index, largest)
        # Only the large menu start uses the camera lane. A door must
        # still deliver the pilot to the original town entrance.
        gate = 0x022627
        for d, delta in ((.18,(0.,0.,0.)), (1.399,(0.,0.,0.)),
                         (1.40,(632.,-122.,24.)), (2.90,(632.,-122.,24.))):
            assert s.invoke("GoAtSize",5,d) and s.world == 0x054BD5
            assert s.moves[-1] == gate
            assert all(abs(a-b-c)<.01 for a,b,c in zip(s.pos,s.refs[gate][3],delta))
        assert s.invoke("Jump",5,False,2.90) and s.pos==list(s.refs[gate][3])
        if coast:
            dock = s.remap("DLCCoast",0x01005C7C)
            for d, shifted in ((.18,False),(1.399,False),(1.4,True),(2.90,True),(23.99,True),(24.,False)):
                offset = (225.,224.,16.) if shifted else (0.,0.,0.)
                for call in (("GoAtSize",10),("Region",2)):
                    assert s.invoke(*call,d) and s.moves[-1] == dock
                    assert all(abs(a-b-c)<.01 for a,b,c in zip(s.pos,s.refs[dock][3],offset))
        deny(s, "GoAtSize", -1, .2)
        deny(s, "GoAtSize", s.invoke("Count"), .2)
    return denials


def town_entries():
    # World transitions originate at actual map coordinates. 111 only leaves a market.
    return [
        (104, "Diamond City", "Fallout4", CITY, [(-14317.,-28399.,1000.)]),
        (105, "Goodneighbor", "Fallout4", 0x22627, [(20410.,-11928.,615.)]),
        (110, "Far Harbor", "DLCCoast", 0x01005C7C, [p[:3] for p in departure_points("DLCCoast")]),
        (113, "Nuka-Town USA", "DLCNukaWorld", 0x01049117,
         [p[:3] for p in departure_points("DLCNukaWorld")]),
    ]

def test_town_routes():
    entries = town_entries()
    arrivals = exits = blocked = absent = 0
    for coast,nuka in ((0,0),(10,0),(0,6),(9,13)):
        s = Sim(coast,nuka)
        for code,title,file,ref,points in entries:
            for point in points:
                s.place(STARS)
                s.pos[:] = point
                if file not in s.index:
                    assert s.invoke("Nearest",9.) == 0
                    deny(s, "Route", 9.)
                    absent += 1
                    continue
                for size in TOWN_CLOSED:
                    assert s.invoke("Nearest",size) == 0 and s.invoke("RouteLabel",size) == ""
                    assert s.invoke("Candidate",size,True) == 0
                    reject_changed_route(s,code,size)
                    deny(s, "Route", size)
                    assert s.messages[-1] == "Entrances closed at 650 m. Hold F7 to escape."
                    blocked += 1
                for size in (.45, *TOWN_OPEN):
                    s.place(STARS)
                    s.pos[:] = point
                    assert s.invoke("Nearest",size) == code and s.invoke("RouteLabel",size) == title
                    assert s.invoke("FollowRoute",code,size) and s.moves[-1] == s.remap(file, ref)
                    arrivals += 1
                    s.states["IsInCombat"] = True
                    exit_size = 650. if size < 12. else 25000.
                    assert s.invoke("Nearest",exit_size) == 100
                    assert s.invoke("FollowRoute",100,exit_size) and s.moves[-1] == STARS
                    s.states.clear()
                    exits += 1
        assert s.invoke("GoAtSize",8,8.999)
        before = (s.world, s.cell, tuple(s.pos), len(s.moves))
        assert s.invoke("GoAtSize",0,12.) and before == (s.world, s.cell, tuple(s.pos), len(s.moves))
        assert s.invoke("Nearest",25000.) == 100
        assert s.invoke("FollowRoute",100,25000.) and s.moves[-1] == STARS
        assert s.invoke("GoAtSize",4,9.) and s.invoke("Escape") and s.moves[-1] == STARS
        if not nuka:
            continue
        market = s.remap("DLCNukaWorld",0x010557FE)
        town = s.remap("DLCNukaWorld",0x01049117)
        s.place(town)
        s.pos[:] = [478.,-18702.,472.]
        assert s.invoke("Nearest",1.60) == 112
        assert s.invoke("Route",1.60) and s.moves[-1] == market
        s.states["IsInCombat"] = True
        assert s.invoke("Nearest",25000.) == 111
        assert s.invoke("FollowRoute",111,25000.) and s.moves[-1] == town
        s.states.clear()
        for size in (1.601, *TOWN_OPEN, *TOWN_CLOSED):
            s.place(town)
            s.pos[:] = [478.,-18702.,472.]
            assert s.invoke("Nearest",size) == 100
            assert s.invoke("Route",size) and s.moves[-1] == STARS
        east = s.remap("DLCNukaWorld",0x01049116)
        for size in (.18,1.48,1.6,1.601,1.72,3.499):
            s.place(market)
            assert s.invoke("Nearest",size)==111
            assert s.invoke("FollowRoute",111,size) and s.moves[-1]==east
            assert math.dist(s.pos,[2194.3896,-18717.9746,478.0185])<.05
            assert abs(s.yaw - 110.)<.01 and s.invoke("Nearest",size)==(112 if size<=1.60 else 100)
        s.place(market)
        assert s.invoke("Route",3.5) and s.moves[-1]==town
        s.place(market)
        s.disabled.add(east)
        assert s.invoke("Route",.18) and s.moves[-1]==town
        s.place(market)
        s.disabled.add(town)
        assert s.invoke("Route",.18) and s.moves[-1]==STARS
        s.disabled.discard(east)
        # Even a missing parent-town anchor must not strand a player in the market.
        s.place(market)
        s.disabled.add(town)
        assert s.invoke("FollowRoute",111,650.) and s.moves[-1] == STARS
    return {"permitted_entries":arrivals,"oversized_exits":exits,
            "denied_at_or_above_650m":blocked,"absent_dlc_departures":absent,
            "town_open_m":TOWN_OPEN,"town_closed_m":TOWN_CLOSED,
            "market_limit_m":1.60,"east_exit_below_m":3.50,"market_oversized_exit":True,"institute_exclusive_m":9.}


def reject_changed_route(s, expected, size):
    before = (s.world,s.cell,tuple(s.pos),len(s.messages))
    deny(s,"FollowRoute",expected,size)
    assert before == (s.world,s.cell,tuple(s.pos),len(s.messages))

def test_follow_route():
    s = Sim()
    for i,(file,title,cap,ext,inside,_) in enumerate(ENTRIES,1):
        outer = s.remap(file,ext)
        s.place(outer)
        selected = s.invoke("Nearest",cap)
        assert selected == i
        # An expired choice must not be treated as a new request or report a
        # rejected door. Direct Route() denial notices are checked in test_doors.
        reject_changed_route(s,0,cap)
        reject_changed_route(s,selected,cap+.001)
        s.locked.add(outer)
        reject_changed_route(s,selected,cap)
        s.locked.remove(outer)
        assert s.invoke("FollowRoute",selected,cap) and s.moves[-1] == s.remap(file,inside)
        out = s.invoke("Nearest",9.)
        assert out == -i
        reject_changed_route(s,selected,cap)
        s.states["IsInCombat"] = True
        assert s.invoke("FollowRoute",out,25000.) and s.moves[-1] == (0x247309 if title=="Workhouse" else outer)
        s.states.clear()
        reject_changed_route(s,out,cap)

    # The general route API offers a town exit above the room tier. It must
    # still require a new selection when the earlier door choice expires.
    s.place(0x1402)
    school = s.invoke("Nearest",.45)
    s.place(0x1642)
    office = s.invoke("Nearest",.45)
    assert school == 8 and office == 9
    reject_changed_route(s,school,.45)
    leave = s.invoke("Nearest",9.)
    assert leave == 100
    reject_changed_route(s,office,9.)
    assert s.invoke("FollowRoute",leave,12.) and s.moves[-1] == STARS

    # The Goodneighbor gate stays valid past 12 m, but closes at exactly 650 m.
    s.pos[:] = [20410.,-11928.,615.]
    gate = s.invoke("Nearest",8.999)
    assert gate == 105 and s.invoke("FollowRoute",gate,9.) and s.moves[-1] == 0x22627
    s.place(STARS)
    s.pos[:] = [20410.,-11928.,615.]
    gate = s.invoke("Nearest",649.99)
    assert gate == 105 and s.invoke("Nearest",650.) == 0
    reject_changed_route(s,gate,650.)
    return {"room_roundtrips":len(ENTRIES),"changed_door":"passed","door_to_exit":"passed",
            "locked_or_oversized":"passed","town_at_9m":"passed","town_closed_at_650m":"passed"}

def contact_state(s):
    return (s.world, s.cell, tuple(s.pos), s.yaw, s.preflights, len(s.moves),
            len(s.actions), len(s.messages), s.waits)


def check_contact(s, size, expected, blocked=None):
    """Probe both E queries independently. Neither may prepare or start travel."""
    before = contact_state(s)
    actual = (s.invoke("Contact",size,False),s.invoke("Contact",size,True))
    wanted = (expected, expected if blocked is None else blocked)
    assert actual == wanted, (s.world,s.cell,s.pos,size,actual,wanted)
    assert contact_state(s) == before


def reject_contact(s, expected, size):
    before = contact_state(s)
    deny(s,"FollowContact",expected,size)
    assert contact_state(s) == before, (expected,size,before,contact_state(s))


def follow_contact(s, expected, size, destination):
    start = len(s.moves)
    assert s.invoke("FollowContact",expected,size), (expected,size,s.pos)
    assert s.moves[start:] == [destination], (expected,size,s.moves[start:],destination)


def test_contact_doors():
    """Check E directly at both exterior positions of every supported pair."""
    s = Sim()
    trips = oversized = unavailable = 0
    for number,(file,title,cap,ext,inside,cell) in enumerate(ENTRIES,1):
        db = records(file)
        outer,inner = s.remap(file,ext),s.remap(file,inside)
        landing = db[key(inside)]["to"][:3]
        for point in (db[key(ext)]["p"][:3],landing):
            s.place(outer)
            s.pos[:] = point
            check_contact(s,cap,number)
            reject_contact(s,0,cap)
            for size in (cap+.001,8.99):
                check_contact(s,size,0,number)
                reject_contact(s,number,size)
                reject_contact(s,100,size)
                oversized += 1
            # Larger gate reach can include a real town exit. A saved room
            # choice can never turn into that exit, even at the same position.
            for size in (9.,649.99,650.):
                for report in (False,True):
                    assert s.invoke("Contact",size,report) in (0,100), (title,size,s.pos)
                reject_contact(s,number,size)
            for group in (s.locked,s.disabled,s.deleted,s.missing):
                for ref in (outer,inner):
                    group.add(ref)
                    check_contact(s,cap,0)
                    reject_contact(s,number,cap)
                    group.remove(ref)
                    unavailable += 1
            check_contact(s,cap,number)
            follow_contact(s,number,cap,inner)
            assert s.cell == s.remap(file,cell)
            assert math.dist(s.pos,db[key(ext)]["to"][:3]) < .05
            check_contact(s,cap,-number)
            check_contact(s,650.,-number)
            reject_contact(s,number,cap)
            s.states["IsInCombat"] = True
            follow_contact(s,-number,650.,0x247309 if title=="Workhouse" else outer)
            s.states.clear()
            if title != "Workhouse":
                assert math.dist(s.pos,landing) < .05
            reject_contact(s,-number,cap)
            trips += 1
    assert trips == 2*len(ENTRIES) == 26
    return {"pairs":len(ENTRIES),"roundtrips":trips,"oversize_denials":oversized,
            "unavailable_denials":unavailable}


def test_contact_focus():
    # Probe the outward side of each disk so the other disk cannot cover a
    # miss. The general proximity query still finds this isolated doorway.
    s = Sim()
    file,title,cap,outer,inner,_ = ENTRIES[0]
    assert title == "Root Cellar" and cap == .80
    db = records(file)
    frame,landing = db[key(outer)]["p"][:3],db[key(inner)]["to"][:3]
    s.place(outer)
    for size in (-1.,0.):
        check_contact(s,size,0)
        reject_contact(s,1,size)
    for point,other in ((frame,landing),(landing,frame)):
        x,y,z = point
        dx,dy,dz = (1 if a > b else -1 for a,b in zip(point,other))
        for size,radius,allowed in ((.80,216.,1),(2.,300.,0),(8.99,360.,0)):
            s.pos[:] = [x+dx*radius,y,z]
            check_contact(s,size,allowed,1)
            s.pos[:] = [x+dx*(radius+.25),y,z]
            check_contact(s,size,0)
            reject_contact(s,1,size)
            s.pos[:] = [x+dx*.8*radius,y+dy*.8*radius,z]
            check_contact(s,size,0)
        s.pos[:] = [x,y,z+dz*169.9]
        check_contact(s,cap,1)
        s.pos[:] = [x,y,z+dz*170.1]
        assert s.invoke("Nearest",cap) == 1
        check_contact(s,cap,0)
        reject_contact(s,1,cap)

    # Let focus expire by movement, a new target, or a detached source cell.
    s.place(0x1402)
    school = s.invoke("Contact",.45,False)
    assert school == 8
    s.pos[0] += 700.
    assert s.invoke("Nearest",.45) == school
    check_contact(s,.45,0)
    reject_contact(s,school,.45)
    s.place(0x1642)
    check_contact(s,.45,9)
    reject_contact(s,school,.45)
    s.states["IsAttached"] = False
    check_contact(s,.45,0)
    reject_contact(s,9,.45)
    s.states.clear()
    follow_contact(s,9,.45,OFFICE)


def test_contact_towns():
    entries = town_entries()
    trips = absent = 0
    for coast,nuka in ((0,0),(10,0),(0,6),(9,13)):
        s = Sim(coast,nuka)
        for code,title,file,ref,points in entries:
            for point in points:
                s.place(STARS)
                s.pos[:] = point
                if file not in s.index:
                    check_contact(s,9.,0)
                    reject_contact(s,code,9.)
                    absent += 1
                    continue
                for size in TOWN_CLOSED:
                    check_contact(s,size,0)
                    reject_contact(s,code,size)
                for size in (.45,9.,649.99):
                    s.place(STARS)
                    s.pos[:] = point
                    check_contact(s,size,code)
                    follow_contact(s,code,size,s.remap(file,ref))
                    check_contact(s,size,100)
                    reject_contact(s,code,size)
                    arrival = s.pos[:]
                    s.pos[:] = [90000.,91000.,arrival[2]]
                    assert s.invoke("Nearest",size) == 100, (title,size)
                    check_contact(s,size,0)
                    reject_contact(s,100,size)
                    s.pos[:] = arrival
                    follow_contact(s,100,size,STARS)
                    trips += 1

    # At Goodneighbor a small ball must touch the gate, even when the
    # broader query can offer this destination from much farther away.
    s = Sim()
    for ref,number in ((STARS,105),(0x22627,100)):
        s.place(ref)
        if number == 105:
            s.pos[:] = [20410.,-11928.,615.]
        x,y,z = s.pos
        # Probe west, away from the Third Rail's broader approach to the east.
        for sign in (-1,1):
            s.pos[:] = [x-440.,y,z+sign*279.9]
            check_contact(s,.45,number)
            s.pos[:] = [x-440.25,y,z]
            assert s.invoke("Nearest",.45) == number
            check_contact(s,.45,0)
            reject_contact(s,number,.45)
            s.pos[:] = [x,y,z+sign*280.1]
            check_contact(s,.45,0)
            reject_contact(s,number,.45)
        s.pos[:] = [x,y,z]
        check_contact(s,649.99,number)
        if number == 105:
            reject_contact(s,number,650.)
        else:
            check_contact(s,650.,100)
    # Emergency is the compiled destination routine called by holding F7.
    # It stays available in combat even where E has no nearby town exit.
    s.pos[0] += 6000.
    s.states["IsInCombat"] = True
    check_contact(s,.45,0)
    reject_contact(s,100,.45)
    start = len(s.moves)
    assert s.invoke("Emergency",.45) and s.moves[start:] == [STARS]
    return {"town_roundtrips":trips,"missing_dlc":absent,"remote_f7_return":"passed"}


def test_contact_market():
    s = Sim()
    town,market,east = (s.remap("DLCNukaWorld",r) for r in (0x01049117,0x010557FE,0x01049116))
    west = (478.,-18702.,472.)
    landing = (2194.3896,-18717.9746,478.0185)
    for point in (west,landing):
        s.place(town)
        s.pos[:] = point
        for size in (1.601,8.99):
            assert s.invoke("Nearest",size) == 100
            check_contact(s,size,0,112)
            reject_contact(s,112,size)
            reject_contact(s,100,size)
        check_contact(s,9.,0)
        reject_contact(s,112,9.)
        for size in (.18,1.60):
            s.pos[:] = point
            check_contact(s,size,112)
            follow_contact(s,112,size,market)
            check_contact(s,size,111)
            follow_contact(s,111,size,east)
            assert math.dist(s.pos,landing) < .05
            check_contact(s,size,112)
    for x,y,z in (west,(2002.3896,-18717.9746,472.)):
        s.pos[:] = [x,y+409.9,z+210.]
        check_contact(s,1.60,112)
        for dy,dz in ((410.1,0.),(0.,-210.1)):
            s.pos[:] = [x,y+dy,z+dz]
            check_contact(s,1.60,0)
            reject_contact(s,112,1.60)
    s.pos[:] = west
    follow_contact(s,112,1.60,market)
    check_contact(s,650.,111)
    follow_contact(s,111,650.,town)
    check_contact(s,650.,100)


def test_route_priority():
    # There is real overlap between the cafe's search disk and the market approach.
    s = Sim()
    s.place(s.remap("DLCNukaWorld", 0x0100C3D7))
    s.pos[0], s.pos[1] = (s.pos[0]+478.)/2, (s.pos[1]-18702.)/2
    assert s.invoke("Nearest",1.10) == 13
    assert s.invoke("Nearest",1.60) == 112
    for d in (*TOWN_OPEN, *TOWN_CLOSED):
        assert s.invoke("Nearest",d) == 100

    # Model a modded doorway overlapping Goodneighbor's approach by changing
    # only the test's displacement for that one doorway. The route code,
    # room cap, conditions, landing checks and both large-ball tiers stay real.
    class Overlay(Sim):
        def run(self, cls, fn, given):
            if cls == "scraprollroutes" and fn == "RangeSquared" and tuple(given) == self.overlap:
                given = [0., 0.]
            return super().run(cls, fn, given)

    s = Overlay()
    s.pos[:] = [20410.,-11928.,615.]
    ext = next(row[3] for row in ENTRIES if row[1] == "The Boylston Club")
    s.overlap = tuple(f32(a-f32(b)) for a,b in zip(s.pos[:2],s.refs[ext][3][:2]))
    selected = s.invoke("Nearest",.45)
    assert selected == 6
    for d in TOWN_OPEN:
        assert s.invoke("Nearest",d) == 105
        reject_changed_route(s,selected,d)
        assert s.invoke("Route",d) and s.moves[-1] == 0x22627
        s.place(STARS)
        s.pos[:] = [20410.,-11928.,615.]
    for d in TOWN_CLOSED:
        assert s.invoke("Nearest",d) == 0
        deny(s,"Route",d)


def test_menus():
    used = []
    for coast,nuka in [(0,0),(10,0),(0,6),(9,13)]:
        sim=Sim(coast,nuka)
        rows=[r for r in STARTS if r[0] in sim.index]
        rows.insert(8,("Fallout4","DC Security Office",OFFICE,0,0x1E66,0,0))
        assert sim.invoke("Count")==len(rows)+1
        assert sim.invoke("Label",0)=="Current location"
        assert sim.invoke("Go",0) and not sim.moves
        for i,r in enumerate(rows,1):
            file,title,fid,world,cell,_,_=r
            assert sim.invoke("Label",i)==title
            assert sim.invoke("Go",i),(file,title,i)
            assert sim.moves[-1]==sim.remap(file,fid)
            assert sim.world == (sim.remap(file,world) or None)
            if cell: assert sim.cell==cell
            if title == "Nuka-Town Market":
                assert math.dist(sim.pos,[1727.0165,-18716.0254,472.0185]) < .05
            elif title == "Starlight Drive-In":
                assert math.dist(sim.pos,[a+b for a,b in zip(sim.refs[STARS][3],ROAD)]) < .05
                assert abs(sim.yaw - 338.0) < .01
            elif title != "DC Security Office":
                assert math.dist(sim.pos,sim.refs[sim.moves[-1]][3]) < .05
        assert sim.invoke("Label",len(rows)+1)=="" and not sim.invoke("Go",-1)
        used.append(len(rows)+1)
    return used

def test_doors():
    s=Sim()
    for i,(file,title,cap,ext,inside,cell) in enumerate(ENTRIES,1):
        db=records(file)
        outer=s.remap(file,ext)
        inner=s.remap(file,inside)
        s.place(outer)
        assert s.invoke("Nearest",cap)==i,(title,cap,s.invoke("Nearest",cap))
        assert s.invoke("RouteLabel",cap).startswith(title)
        for too_big in (cap+.001, *TOWN_OPEN, *TOWN_CLOSED):
            deny(s, "Door", i, too_big)
            assert title in s.messages[-1]
        if s.world == 0x3C:
            assert s.invoke("Nearest",1000.)==0 and not s.invoke("RouteLabel",1000.)
            deny(s, "Route", cap+.001)
            assert title in s.messages[-1]
            deny(s, "Route", 9.)
            assert "Town entrances only" in s.messages[-1]
            deny(s, "Route", 1000.)
            assert "Entrances closed" in s.messages[-1]
        else:
            # Every hub exit takes precedence over a nearby denied doorway.
            assert s.invoke("Nearest",1000.)==100
            assert s.invoke("Route",1000.) and s.moves[-1]==STARS
            s.place(outer)
        s.locked.add(outer)
        assert s.invoke("Nearest",cap)!=i
        s.locked.clear()
        assert s.invoke("Route",cap),title
        assert s.moves[-1]==inner and s.cell==s.remap(file,cell)
        assert math.dist(s.pos,db[key(ext)]["to"][:3])<0.05
        assert abs(s.yaw-(math.degrees(db[key(ext)]["to"][5])%360))<0.01
        s.pos[:] = [90000.,91000.,92000.]
        assert s.invoke("Nearest",650.)==-i
        s.states["IsInCombat"]=True
        assert s.invoke("Route",650.),title
        s.states.clear()
        if title=="Workhouse":
            assert s.moves[-1]==0x247309
        else:
            assert s.moves[-1]==outer
            assert math.dist(s.pos,db[key(inside)]["to"][:3])<.05
    return len(ENTRIES)

def test_guards():
    s=Sim()
    s.index.pop("ScrapRoll")
    # Historical module names must never satisfy the runtime guard.
    s.addons.update({"scraprollarcade.esp":0x22000000,"scraprollyard.esp":0x23000000})
    s.known.update((0x22000800,0x23000800,0x23000801))
    assert not s.prepare() and not s.actions and not s.invoke("Go",4)
    assert s.invoke("Lookup", 0x801, 3) is None and not s.invoke("Yard")
    s=Sim()
    s.missing.add(s.manifest)
    s.known.add(s.prefix(PLUGIN)|0x800)
    assert not s.prepare() and not s.actions
    s=Sim()
    s.allow[4],s.allow[0]=s.allow[0],s.allow[4]
    assert not s.prepare() and not s.actions
    s=Sim()
    s.refs[PERSIST[-1]][0]=0x123
    assert not s.prepare() and not s.actions
    s=Sim()
    s.blocked.add(0x19FD3)
    assert not s.invoke("Go",4) and not s.moves and not s.open
    assert s.invoke("Escape") and s.moves==[STARS]
    s=Sim()
    s.missing.update(TEMP)
    s.loaded=False
    assert s.prepare() and s.disabled==set(PERSIST) and not s.open and not s.locked
    s.missing.clear()
    s.loaded=True
    assert s.prepare() and s.disabled==BLOCKERS and s.open
    count=len(s.actions)
    assert s.prepare() and len(s.actions)==count
    s=Sim()
    s.refs[TEMP[0]][0]=0x123
    s.refs[GATE][0]=0x999
    assert s.prepare() and TEMP[0] not in s.disabled and not s.open and GATE in s.locked
    s=Sim()
    s.missing.add(STARS)
    assert s.invoke("Escape") and s.moves[-1]==0x6623E
    s.disabled.add(0x6623E)
    assert s.invoke("Escape") and s.moves[-1]==0x1647E8
    s=Sim()
    s.failed_move=True
    assert not s.invoke("Go",4) and s.waits==45
    for method,value in [("IsInScene",True),("IsDead",True),("IsUnconscious",True),("IsBleedingOut",True),
                         ("IsVATSPlaybackActive",True),("GetSitState",3),("IsMovementControlsEnabled",False)]:
        s=Sim()
        s.states[method]=value
        assert not s.invoke("Go",4) and not s.invoke("Escape") and not s.moves
    s=Sim()
    s.pos[:]=[-14317.,-28399.,1000.]
    assert s.invoke("RouteLabel",9.)=="Diamond City" and s.invoke("Route",9.) and s.moves[-1]==CITY
    s.place(0x114670)
    assert s.invoke("RouteLabel",9.)=="Goodneighbor" and s.invoke("Route",9.) and s.moves[-1]==0x22627
    assert s.invoke("Go",11)
    s.pos[:]=[478.,-18702.,472.]
    assert s.invoke("Route",1.6) and s.moves[-1]==s.remap("DLCNukaWorld",0x010557FE)
    assert math.dist(s.pos,[1727.0165,-18716.0254,472.0185]) < .05
    assert s.invoke("Route",90.) and s.moves[-1]==s.remap("DLCNukaWorld",0x01049117)
    s=Sim()
    assert s.invoke("Go",9)
    s.disabled.add(0x1642)
    assert s.invoke("Route",300.) and s.moves[-1]==STARS

def test_emergency(s, point):
    """Run the manual F7 exit from a verified yard fixture."""
    def expect(destination, diameter=.18):
        start = len(s.moves)
        assert s.invoke("Emergency",diameter)
        assert s.moves[start:] == [destination], (destination, s.moves[start:])
        assert s.invoke("InYard") == (destination == point)
        if destination == STARS:
            assert math.dist(s.pos,[a+b for a,b in zip(s.refs[STARS][3],ROAD)]) < .05
            assert abs(s.yaw - 338.0) < .01

    # Check radial distance, both signed height boundaries and the corner
    # where horizontal and vertical distance simultaneously reach their caps.
    s.states["IsInCombat"] = True
    for offset in ((0.,0.,0.),(350.,0.,180.),(0.,-350.,-180.),(-210.,280.,75.)):
        s.place(STARS, [a+b for a,b in zip(ROAD,offset)])
        expect(point)
        expect(STARS)
    for offset in ((350.1,0.,0.),(300.,200.,0.),(0.,0.,180.1),(0.,0.,-180.1)):
        s.place(STARS, [a+b for a,b in zip(ROAD,offset)])
        expect(STARS)

    # A different world or room can use the same coordinates. Both should
    # take the standard outdoor escape, even with the yard records loaded.
    for source in (CITY, OFFICE, point):
        s.place(source)
        s.pos[:] = s.refs[STARS][3]
        expect(STARS)
    s.place(STARS)
    assert s.invoke("Escape") and s.moves[-1] == STARS
    s.place(STARS)
    assert not s.invoke("Nearest",12.)
    deny(s,"Route",12.)

    # Large balls bypass the outdoor parking area and its obstructed view.
    # The yard's own exit and ordinary travel destinations remain unchanged.
    for origin in (0x6623E, CITY, OFFICE):
        s.place(origin)
        expect(STARS, 8.999)
        for d in (*TOWN_OPEN, *TOWN_CLOSED):
            s.place(origin)
            expect(point,d)
            expect(STARS,d)
    s.place(0x6623E)
    s.missing.add(point)
    expect(STARS,12.)
    s.missing.clear()
    s.place(STARS)
    # Ordinary marker fallback and the guarded transfer rules still apply.
    s.missing.add(STARS)
    expect(0x6623E)
    s.missing.clear()
    s.place(STARS)
    s.missing.add(point)
    deny(s,"Emergency",.18)
    s.missing.clear()
    for method,value in (("IsInScene",True), ("IsMovementControlsEnabled",False),
                         ("IsVATSPlaybackActive",True), ("GetSitState",3),
                         ("IsDead",True), ("IsUnconscious",True), ("IsBleedingOut",True)):
        s.states[method] = value
        deny(s,"Emergency",.18)
        deny(s,"Emergency",12.)
        del s.states[method]
    s.failed_move = True
    before = s.waits
    assert not s.invoke("Emergency",.18) and s.waits-before == 45 and s.moves[-1] == point
    s.failed_move = False
    for method in ("IsAttached","Is3DLoaded"):
        s.states[method] = False
        before = s.waits
        assert not s.invoke("Emergency",.18) and s.waits-before == 45 and s.moves[-1] == STARS
        del s.states[method]
    s.states.clear()

MAPS = {
    1: (0x1000, "City", "Boston Streets", 3),
    2: (0x1300, "Relief", "Greater Boston", 3),
    3: (0x1600, "Earth", "Earth", 1),
    4: (0x3001, "HarborCity", "Far Harbor", 1),
    5: (0x3301, "HarborRelief", "The Island", 1),
    6: (0x3601, "NukaCity", "Nuka-Town USA", 1),
    7: (0x3901, "NukaRelief", "Nuka-World", 1),
}


def yard_records(raw):
    refs={}
    wanted={0x800,0x801}
    owners={0x801:0x800}
    for cell,_,_,count in MAPS.values():
        wanted.update(range(cell,cell+count+1))
        owners.update(dict.fromkeys(range(cell+1,cell+count+1),cell))
    def visit(pos,end,group=None):
        while pos<end:
            sig,size,fl,uid=REC.unpack_from(raw,pos)
            if sig==b"GRUP":
                assert pos+24<=pos+size<=end
                visit(pos+24,pos+size,(uid,fl))
                pos+=size
            else:
                local=uid-0x01000000
                if local in wanted:
                    assert local not in refs
                    if sig==b"REFR":
                        assert group==(8,0x01000000+owners[local])
                    refs[local]=(sig,fl,dict(fields(raw[pos+24:pos+24+size])))
                pos+=24+size
        assert pos==end
    visit(0,len(raw))
    assert set(refs)==wanted
    return refs


def test_yard():
    raw=(OUT/"ScrapRollYard.esp").read_bytes()
    refs=yard_records(raw)
    tag,fl,d=refs[0x800]
    assert tag==b"CELL" and d[b"EDID"]==b"ScrapRollYard01\0" and int.from_bytes(d[b"DATA"],"little")&1
    tag,fl,d=refs[0x801]
    assert tag==b"REFR" and fl&0x400
    pos=list(struct.unpack("<6f",d[b"DATA"])[:3])
    base=int.from_bytes(d[b"NAME"],"little")
    assert base==0x34 and pos==[0.,0.,8.]
    s=Sim(slot=0x3A)
    n=s.invoke("Count")
    assert not s.invoke("InYard") and not s.invoke("Yard") and not s.moves
    # The local landing is absent while the main plugin and permit are present.
    s.place(0x6623E)
    assert s.invoke("Emergency",.18) and s.moves==[STARS]
    cell,point=0x3A79E800,0x3A79E801
    s.known.update((cell,point))
    s.interiors.add(cell)
    s.refs[point]=[base,None,cell,pos]
    assert s.invoke("Count")==n and s.invoke("Yard") and s.invoke("InYard")
    assert s.cell==cell and s.pos==pos and s.invoke("RouteLabel",100.)=="Exit to Starlight"
    s.states["IsInCombat"]=True
    s.pos[:]=[4000.,0.,-650.]
    assert s.invoke("Yard") and s.pos==pos
    assert s.invoke("Nearest",25000.) == 100
    assert s.invoke("FollowRoute",100,25000.) and not s.invoke("InYard") and s.moves[-1]==STARS
    s.states.clear()
    assert s.invoke("Yard") and s.invoke("Escape") and s.moves[-1]==STARS
    test_emergency(s,point)
    return sha(raw)


def load_boards(s, refs):
    """Relocate the real landing records from the unlinked Yard input."""
    base=s.prefix(PLUGIN)+YARD_OFFSET
    for cell,name,title,count in [(0x800,"Yard","",1),*MAPS.values()]:
        kind,_,data=refs[cell]
        assert kind==b"CELL" and int.from_bytes(data[b"DATA"],"little")&1
        assert data[b"EDID"]==("ScrapRoll"+name+"01\0").encode()
        if title:
            assert data[b"FULL"]==(title+"\0").encode()
        s.known.add(base+cell)
        s.interiors.add(base+cell)
        for i in range(count):
            local=cell+1+i
            kind,flags,data=refs[local]
            assert kind==b"REFR" and flags==0x400 and int.from_bytes(data[b"NAME"],"little")==0x34
            if title:
                assert data[b"EDID"]==(f"ScrapRoll{name}Entry{i}\0").encode()
            pos=list(struct.unpack("<6f",data[b"DATA"])[:3])
            # Arrival is eight units above the local support. The camera
            # uses the raised decks even though the ball tracks the terrain.
            floor={"Yard":0., "City":768., "Earth":0.}.get(name,576.)
            assert pos[2]==floor+8. and all(math.isfinite(a) for a in pos), (name, i, pos)
            if cell>=0x3001:
                xy=(7050.,3575.) if cell<0x3601 else (1200.,-8100.)
                assert struct.unpack("<6f",data[b"DATA"])==(*xy,584.,0.,0.,0.)
            s.known.add(base+local)
            s.refs[base+local]=[0x34,None,base+cell,pos]
    return base


def test_boards():
    refs=yard_records((OUT/"ScrapRollYard.esp").read_bytes())
    s=Sim()
    for level in MAPS:
        assert not s.invoke("InMap",level)
        deny(s,"ToMap",level,0)
    successes=0
    for slot,coast,nuka in ((7,3,6),(0x4A,9,13)):
        s=Sim(coast,nuka,slot)
        base=load_boards(s,refs)
        assert s.manifest==(slot<<24)|0x1200 and s.prepare()
        # Both addresses exist in this fixture. Only the Yard address space
        # moves, including entries whose addition carries into the next byte.
        for addon,owner in enumerate((0,coast,nuka,slot)):
            for old,linked in ((0x800,0x79E800),(0x3902,0x7A1902)):
                s.known.update(((owner<<24)|old,(owner<<24)|linked))
                assert s.invoke("Lookup",old,addon)==((owner<<24)|(linked if addon==3 else old))
        s.states["IsInCombat"]=True
        for level,(cell,_,_,count) in MAPS.items():
            assert s.invoke("MapCell",level)==cell
            for entry in range(count):
                target=base+cell+entry+1
                before=len(s.moves)
                assert s.invoke("ToMap",level,entry)
                assert s.moves[before:]==[target] and s.pos==s.refs[target][3]
                assert s.cell==base+cell and s.world is None and s.yaw is None
                assert [i for i in MAPS if s.invoke("InMap",i)]==[level]
                assert not s.invoke("InYard")
                successes+=1
            for entry in (-1,count,3,999):
                deny(s,"ToMap",level,entry)
        for level in (-1,0,8,99):
            assert s.invoke("MapCell",level)==0 and not s.invoke("InMap",level)
            deny(s,"ToMap",level,0)
        assert not s.waits
    cell=base+0x1300
    marker=cell+1
    s.place(STARS)
    for group,target in ((s.missing,cell),(s.missing,marker),(s.disabled,marker),(s.deleted,marker)):
        group.add(target)
        deny(s,"ToMap",2,0)
        group.remove(target)
    s.refs[marker][0]=0x10
    deny(s,"ToMap",2,0)
    s.refs[marker][0]=0x34
    for fn,state in (("IsDead",True),("IsInScene",True),("IsMovementControlsEnabled",False),
                     ("IsVATSPlaybackActive",True),("GetSitState",2)):
        s.states[fn]=state
        deny(s,"ToMap",2,0)
        del s.states[fn]
    # Stand at the destination XYZ in the wrong cell. Compensate for the
    # difference in deck height to catch any position-only arrival check.
    origin=base+0x1001
    offset=tuple(b-a for a,b in zip(s.refs[origin][3],s.refs[marker][3],strict=True))
    for failure in ("wrong cell","IsAttached","Is3DLoaded","exterior"):
        s.place(origin,offset)
        assert s.pos==s.refs[marker][3] and s.cell!=cell
        s.failed_move=failure=="wrong cell"
        if failure=="exterior":
            s.interiors.remove(cell)
        elif failure.startswith("Is"):
            s.states[failure]=False
        attempts=len(s.moves)
        waits=s.waits
        assert not s.invoke("ToMap",2,0)
        assert s.moves[attempts:]==[marker] and s.waits-waits==45
        s.interiors.add(cell)
        s.states.clear()
    entries=sum(row[3] for row in MAPS.values())
    assert successes==2*entries
    return {"map_entries":entries,"load_orders":2,"landings":successes,
            "timeouts":4,"invalid_targets_and_guard_denials":"passed"}


class QuestFrame(dict):
    """Keep quest variables shared between nested, real PEX function calls."""
    def __init__(self, locals_, quest):
        super().__init__(locals_)
        self.quest=quest

    def __missing__(self, name):
        return self.quest[name]

    def __setitem__(self, name, value):
        if name not in self and name in self.quest:
            self.quest[name]=value
        else:
            super().__setitem__(name,value)


class F8(Sim):
    """Run key handling, dialog navigation, routing and board state changes.

    Mock menu responses, clock, visual effects, worker lifecycle and field
    creation. The destination choice, route guards and transfer are bytecode.
    """
    def __init__(self, quest, routes, buttons, coast=9, nuka=13):
        super().__init__(coast,nuka)
        self.program={**PROGRAM,"scraprollrun":quest.functions,"scraprollroutes":routes.functions}
        defaults={"bool":False,"string":"","int":0,"float":0.}
        self.quest={k:value if value is not None else defaults.get(t.lower())
                    for k,(t,value) in quest.variables.items()}
        self.quest.update(phase=6,diameter=9.,collected=27,elapsed=51.,volume=729.,site="Start")
        self.quest["self"]=self
        self.buttons=buttons
        self.registered=[]
        self.shown=[]
        self.answers=[]
        self.after_show={}
        self.clock=123.
        self.timers={}
        self.timer_events=[]
        self.probe=None
        self.effects=[]
        self.known.update(self.prefix(PLUGIN)|key for key in buttons)

    def frame(self,cls,values):
        return QuestFrame(values,self.quest) if cls=="scraprollrun" else values

    def quest_call(self,fn,*args):
        return self.run("scraprollrun",fn,args)

    def expire_choice(self):
        """Deliver one scheduled event. Papyrus decides whether to rearm it."""
        ticket=self.quest["pendingChoice"]
        self.clock+=self.timers.pop(ticket)
        self.timer_events.append(("fire",ticket))
        self.quest_call("OnTimer",ticket)
        return ticket

    def static(self,cls,fn,args):
        if self.probe is not None:
            if cls.lower()=="scraprollroutes" and fn=="RegionalLanding":
                self.probe.append((fn,args))
            if cls.lower()=="game" and fn=="IsPluginInstalled":
                self.probe.append((fn,args))
                return False
        if cls.lower()=="utility":
            if fn=="IsInMenuMode":
                return self.states.get(fn,False)
            if fn=="GetCurrentRealTime":
                return self.clock
        if cls.lower()=="ui" and fn=="IsMenuOpen":
            assert args==["MessageBoxMenu"]
            return self.states.get("MessageBoxMenu",False)
        return super().static(cls,fn,args)

    def method(self,who,fn,args):
        if fn=="Show":
            assert who>>24==self.index["ScrapRoll"] and args==[0.]*9
            key=who&0xFFFFFF
            self.shown.append(key)
            assert self.answers, ("Unexpected message",hex(key))
            answer=self.answers.pop(0)
            # A latent Show() can yield to OnTimer before the answer arrives.
            if callable(answer):
                answer=answer(self)
            assert 0<=answer<len(self.buttons[key]), (hex(key),answer,self.buttons[key])
            self.quest.update(self.after_show)
            self.after_show.clear()
            return answer
        if who is self:
            if fn=="RegisterForKey":
                self.registered.append(args[0])
            elif fn=="StartTimer":
                seconds,ticket=args
                assert ticket==self.quest["pendingChoice"]==5000+self.quest["choiceSerial"]
                assert ticket>5000 and not self.timers and self.quest["busy"] and self.quest["confirmExit"]
                self.timers[ticket]=seconds
                self.timer_events.append(("start",ticket,seconds))
            elif fn=="CancelTimer":
                ticket,=args
                assert ticket in self.timers and self.quest["pendingChoice"]==0
                del self.timers[ticket]
                self.timer_events.append(("cancel",ticket))
            elif fn in ("PickRegion","RegionMenu","TravelRegion","Ask","LocalForm",
                        "ScaleMap","CourseMap","BoardID","BoardLabel","Cleared","ReachMap",
                        "MapTitle","ReleasePedals","WatchChoice","AnswerChoice","CheckChoice"):
                return self.quest_call(fn,*args)
            elif fn in ("PauseWorkers","HideDisplay","BeginCover","ClearField","LoadDisplay",
                        "ReadyField","Hint","EndCover","StartRolling","StopAll"):
                self.effects.append((fn,args))
                if fn=="ReadyField":
                    return True
                if fn=="StartRolling":
                    self.quest.update(phase=6,busy=False)
            else:
                raise AssertionError(("Unexpected quest method",fn,args))
            return None
        return super().method(who,fn,args)

    def choose(self,*answers):
        self.shown.clear()
        self.effects.clear()
        self.answers=list(answers)
        def progress():
            return tuple(self.quest[k] for k in ("diameter","volume","elapsed","collected"))
        before=progress()
        serial=self.quest["choiceSerial"]
        event=len(self.timer_events)
        assert not self.timers and self.quest["pendingChoice"]==0
        # Run the compiled ReleasePedals as part of the menu path. Simulate
        # a held key and moving wheel without resetting the stored heading.
        steering=[38.,1.]+[1.]*7+[0.]*22
        self.quest["steering"]=steering
        self.quest_call("OnKeyDown",119)
        if self.shown:
            assert steering[:2]==[38.,1.] and steering[2:9]==[0.]*7, steering
            assert self.quest["choiceSerial"]==serial+1
            if not any(map(callable,answers)):
                # All pages of one dialog share a single consumed ticket.
                ticket=5000+serial+1
                assert self.timer_events[event:]==[("start",ticket,7.5),("cancel",ticket)]
        else:
            assert self.quest["choiceSerial"]==serial and len(self.timer_events)==event
        assert not self.timers and self.quest["pendingChoice"]==0
        assert not self.answers and progress()==before
        assert self.quest["phase"]==6 and not self.quest["busy"] and not self.quest["confirmExit"]
        return self.shown

    def check_unavailable(self):
        assert ("ReadyField",[False]) in self.effects
        assert ("Hint",["Unavailable. F8 to choose again."]) in self.effects


def read_travel_menu(plugin, rows):
    buttons={}
    for tag,fid,_,_,payload in recs(plugin,{"MESG"}):
        local=fid&0xFFFFFF
        if local not in (0x83B,0x83C) and not 0x870<=local<0x880:
            continue
        assert tag=="MESG" and local not in buttons
        buttons[local]=[raw[:-1].decode("utf8") for key,raw in subs(payload) if key=="ITXT"]
    pages=(len(rows)+5)//6
    assert set(buttons)=={0x83B,0x83C,*range(0x870,0x870+pages)}
    for key,final in ((0x83B,"Scrap Yard"),(0x83C,"Resume map")):
        base=["Keep rolling","Commonwealth","Far Harbor","Nuka-World",final]
        assert buttons[key]==base+(["More regions"] if rows else [])
    for i in range(pages):
        labels=[r["label"] for r in rows[6*i:6*i+6]]
        assert buttons[0x870+i]==["Back",*labels]+(["Next"] if i+1<pages else [])
    return buttons


def exercise_addons(s, rows):
    """Drive a real menu selection for every synthetic and example destination."""
    installed={}
    for i,r in enumerate(rows):
        filename=r["plugin"].casefold()
        if filename=="fallout4.esm":
            assert r["marker"]==0x1647E8 and r["world"]==0x3C
            continue
        if filename not in installed:
            number=len(installed)+1
            installed[filename]=(0xFE000000 | number<<12 if filename.endswith(".esl")
                                 else (0x50+number)<<24)
        prefix=installed[filename]
        mark=prefix|r["marker"]
        world=prefix|r["world"]
        cell=prefix|0x81C
        assert mark not in s.refs
        s.refs[mark]=[0x34,world,cell,[1200.+i*50,-7300.+i*171,180.]]
        s.known.update((mark,world,cell))
    s.addons.update(installed)
    s.quest["diameter"]=16000.
    s.states["IsInCombat"]=True
    for i,r in enumerate(rows):
        page,slot=divmod(i,6)
        mark=s.prefix(r["plugin"])|r["marker"]
        world=s.prefix(r["plugin"])|r["world"]
        assert s.invoke("Lookup",r["marker"],i+4)==mark
        assert s.invoke("Lookup",r["world"],i+4)==world
        n=len(s.moves)
        before=s.quest["regionVisits"]
        s.yaw=None
        assert s.choose(5,*([7]*page),slot+1)==[0x83C,*range(0x870,0x871+page)]
        assert s.moves[n:]==[mark] and s.world==world
        assert s.quest["site"]==r["label"] and s.quest["regionVisits"]==before+1
        assert s.quest["mapLevel"]==0 and s.quest["visitedMap"]==1
        dx,dy,dz,yaw=[f32(round(x,4)) for x in r["vector"]]
        assert math.dist(s.pos,[a+b for a,b in zip(s.refs[mark][3],(dx,dy,dz))])<.001
        assert s.yaw==(None if yaw==-1 else yaw)

    # Exercise lookup before any call to the guarded warp. The last record is
    # a synthetic destination in all three sets, never a real game reference.
    row=rows[-1]
    name=row["plugin"].casefold()
    prefix=s.addons.pop(name)
    mark,world=prefix|row["marker"],prefix|row["world"]
    number=len(rows)+4
    s.place(STARS)
    deny(s,"Region",number,9.)
    assert s.invoke("Lookup",row["marker"],number-1) is None
    old=(len(s.moves),s.quest["regionVisits"])
    page,slot=divmod(len(rows)-1,6)
    s.choose(5,*([7]*page),slot+1)
    assert (len(s.moves),s.quest["regionVisits"])==old
    s.check_unavailable()
    assert s.quest["mapLevel"]==0
    s.addons[name]=prefix
    for group,target in ((s.missing,mark),(s.missing,world),(s.deleted,mark),(s.disabled,mark)):
        group.add(target)
        deny(s,"Region",number,650.)
        group.remove(target)
    for index,bad in ((0,0x10),(1,0x3C),(1,None)):
        old=s.refs[mark][index]
        s.refs[mark][index]=bad
        deny(s,"Region",number,650.)
        s.refs[mark][index]=old
    for addon in (-1,0,1,2,3,number,999):
        deny(s,"RegionalLanding",row["marker"],row["world"],addon,0.,0.,0.,-1.)
    s.failed_move=True
    before=s.waits
    assert not s.invoke("Region",number,650.) and s.waits-before==45
    s.failed_move=False
    s.states.clear()


def check_choice_timer(quest,routes,buttons):
    """Exercise the compiled watchdog while the engine dialog is suspended."""
    s=F8(quest,routes,buttons)
    s.place(0x6623E)
    def visible(menu):
        ticket=menu.quest["pendingChoice"]
        assert ticket==5001 and menu.timers=={ticket:7.5}
        # Either engine observation can outlast a prompt's initial timeout.
        for flag in ("IsInMenuMode","MessageBoxMenu"):
            menu.states[flag]=True
            assert menu.expire_choice()==ticket
            del menu.states[flag]
            assert menu.timers=={ticket:2.} and menu.quest["pendingChoice"]==ticket
            assert menu.quest["busy"] and menu.quest["confirmExit"]
            assert not menu.messages and not menu.quest["choiceRetries"]
        return 0
    assert s.choose(visible)==[0x83B]
    assert s.timer_events[-1]==("cancel",5001) and s.quest["stamp"]==s.clock
    assert not s.quest_call("AnswerChoice",5001)  # already consumed

    lost=[]
    def dropped(menu):
        ticket=menu.expire_choice()
        lost.append(ticket)
        assert not menu.timers and menu.quest["pendingChoice"]==0
        assert not menu.quest["busy"] and not menu.quest["confirmExit"]
        assert menu.quest["stamp"]==menu.clock and menu.quest["choiceRetries"]==len(lost)
        # A late More or Back must not open another page after the timeout.
        return 0 if menu.shown[-1]>=0x870 else (5 if 0x870 in buttons else 1)
    waits=s.waits
    assert s.choose(dropped)==[0x83B]
    if 0x870 in buttons:
        assert s.choose(5,dropped)==[0x83B,0x870]
    assert len(s.messages)==len(lost) and s.waits==waits
    assert not s.moves and not s.effects and not s.quest["regionVisits"]

    def retry(menu):
        current=menu.quest["pendingChoice"]
        assert current>lost[-1]
        # A queued old event and an old response cannot consume the new timer.
        for old in [5001,*lost]:
            menu.quest_call("OnTimer",old)
            assert not menu.quest_call("AnswerChoice",old)
            assert menu.quest["pendingChoice"]==current and menu.timers=={current:7.5}
            assert menu.quest["busy"] and menu.quest["confirmExit"]
        return 1
    assert s.choose(retry)==[0x83B] and s.moves==[STARS]
    assert s.timer_events[-1]==("cancel",lost[-1]+1)
    assert s.quest["regionVisits"]==1 and s.quest["choiceRetries"]==len(lost)
    assert len(s.messages)==len(lost)
    return {"rearms":2,"timeouts":len(lost),"stale_pairs":1+len(lost),"retry_landings":1}


def test_f8(quest_bytes,route_bytes,plugin,rows,fixtures=False):
    quest,routes=Pex(quest_bytes),Pex(route_bytes)
    assert quest.name=="ScrapRollRun" and routes.name=="ScrapRollRoutes"
    buttons=read_travel_menu(plugin,rows)
    watchdog=check_choice_timer(quest,routes,buttons)
    s=F8(quest,routes,buttons)
    s.quest_call("Bind")
    assert s.registered.count(119)==1 and s.invoke("ExtraCount")==len(rows)
    assert s.choose(0)==[0x83B] and not s.effects and not s.moves
    assert s.quest["stamp"]==123.
    for field,value in (("busy",True),("phase",1),("abort",True),("closing",True),
                        ("finishQueued",True),("cityQueued",True),("confirmExit",True)):
        before=s.quest[field]
        s.quest[field]=value
        s.shown.clear()
        s.quest_call("OnKeyDown",119)
        assert not s.shown and not s.effects and not s.moves
        s.quest[field]=before
    s.states["IsInMenuMode"]=True
    assert not s.choose() and not s.moves
    s.states.clear()
    # A pending score or scale transition can arrive while the dialog is open.
    for flag in ("finishQueued","cityQueued"):
        s.after_show[flag]=True
        assert s.choose(1)==[0x83B] and not s.moves and not s.effects
        s.quest[flag]=False
    stale=F8(quest,routes,buttons)
    stale.after_show["generation"]=stale.quest["generation"]+1
    stale.answers=[1]
    stale.quest_call("OnKeyDown",119)
    assert stale.shown==[0x83B] and not stale.moves and not stale.effects
    assert not stale.quest["confirmExit"] and not stale.timers and not stale.quest["pendingChoice"]
    if rows:
        assert s.choose(5,0,0)==[0x83B,0x870,0x83B] and not s.effects
        if len(rows)>6:
            assert s.choose(5,7,0,0,0)==[0x83B,0x870,0x871,0x870,0x83B] and not s.effects
    for i,r in enumerate(rows):
        page,slot=divmod(i,6)
        s.answers=[5,*([7]*page),slot+1]
        s.shown.clear()
        assert s.quest_call("PickRegion")==i+5 and not s.answers
        assert s.shown==[0x83B,*range(0x870,0x871+page)]
        assert s.invoke("RegionName",i+5)==r["label"]
        # Verify the installed build's route arguments even for plugins we
        # cannot load. A stale PEX can have matching labels but old FormIDs.
        s.probe=[]
        deny(s,"Region",i+5,9.)
        vector=[f32(round(x,4)) for x in r["vector"]]
        assert s.probe[0]==("RegionalLanding",[r["marker"],r["world"],i+4,*vector])
        assert s.probe[1:]==[("IsPluginInstalled",[r["plugin"]])]*2
        s.probe=None
    assert not s.moves
    for code in (-1,0,4,len(rows)+5,999):
        assert s.invoke("RegionName",code)==""
        deny(s,"Region",code,650.)
    for size in (-.1,0.):
        for code in (1,2,3,*([5] if rows else [])):
            deny(s,"Region",code,size)
    if fixtures:
        exercise_addons(s,rows)

    # Fixed F8 numbers differ from the compact start picker. The DLC buttons
    # keep their slots even when the relevant expansion is unavailable.
    accepted=refused=0
    for coast,nuka in ((0,0),(10,0),(0,6),(9,13)):
        s=F8(quest,routes,buttons,coast,nuka)
        for number,title,file,target in (
                (1,"Commonwealth","Fallout4",STARS),
                (2,"Far Harbor","DLCCoast",0x01005C7C),
                (3,"Nuka-World","DLCNukaWorld",0x01049117)):
            assert s.invoke("RegionName",number)==title
            # Only sub-city rolls go directly to the exterior via F8.
            # The underlying Region call still accepts a requested exit at
            # any positive diameter for callers that need the world landing.
            for size in (650.,16000.):
                s.place(0x6623E)
                n=len(s.moves)
                if file in s.index:
                    assert s.invoke("Region",number,size)
                    assert s.moves[n:]==[s.remap(file,target)]
                else:
                    deny(s,"Region",number,size)
            for size in (.18,9.,23.999):
                s.quest["diameter"]=size
                s.place(0x6623E)
                n=len(s.moves)
                visits=s.quest["regionVisits"]
                assert s.choose(number)==[0x83B]
                if file in s.index:
                    assert s.moves[n:]==[s.remap(file,target)] and s.quest["site"]==title
                    assert s.quest["regionVisits"]==visits+1 and ("ReadyField",[True]) in s.effects
                    accepted+=1
                else:
                    assert len(s.moves)==n and s.quest["regionVisits"]==visits
                    s.check_unavailable()
                    refused+=1

    s=F8(quest,routes,buttons,0,0)
    # Missing board records must release the menu at every scale. Retrying
    # the same button after restoring the records must be possible.
    for size in (9.,24.,650.,16000.):
        s.quest["diameter"]=size
        assert s.choose(4)==[0x83B if size<24 else 0x83C]
        assert not s.moves and s.quest["mapLevel"]==0 and s.quest["regionVisits"]==0
        s.check_unavailable()
    refs=yard_records((OUT/"ScrapRollYard.esp").read_bytes())
    base=load_boards(s,refs)
    # Fresh progress cannot unlock the next board simply by changing size.
    # The standalone route simulation exercises every physical map directly.
    for size in (23.999,24.,649.999,650.,15999.99,16000.,28120.):
        level=int(size>=24.)
        s.quest["diameter"]=size
        assert s.choose(4)==[0x83C if level else 0x83B]
        target=MAPS[level][0]+1 if level else 0x801
        assert s.moves[-1]==base+target and s.quest["mapLevel"]==level
        assert s.quest["site"]==(MAPS[level][2] if level else "Scrap Yard")
        assert s.quest["regionVisits"]==0
    before=(len(s.moves),s.quest["regionVisits"])
    assert s.choose(2)==[0x83C] and s.invoke("InMap",1)
    s.check_unavailable()
    assert before==(len(s.moves),s.quest["regionVisits"]) and s.quest["mapLevel"]==1
    # Menu entries 1 and 4 both return to the unlocked Commonwealth board.
    s.choose(1)
    assert s.invoke("InMap",1) and s.quest["mapLevel"]==1
    s.choose(4)
    assert s.invoke("InMap",1) and s.quest["mapLevel"]==1
    # Logical tiers repeat across the three regions. Resolve each through
    # the real route bytecode and require the persistent marker of that cell.
    s=F8(quest,routes,buttons)
    base=load_boards(s,refs)
    s.quest.update(diameter=16000.,boardGoals=[0,1,1,0,1,1,1,1],boardTaken=[0]*8)
    for region,levels in ((1,(1,2,3)),(2,(4,5)),(3,(6,7))):
        for tier,board in enumerate(levels,1):
            cell,_,title,_=MAPS[board]
            n=len(s.moves)
            assert s.choose(region)==[0x83C] and s.moves[n:]==[base+cell+1]
            assert s.invoke("InMap",board) and s.quest["courseRegion"]==region
            assert s.quest["mapLevel"]==tier and s.quest["site"]==title
            s.quest["boardTaken"][board]=1
    return {"key":119,"choice_timer":watchdog,"compiled_destinations":len(rows),"extra_pages":(len(rows)+5)//6,
            "dlc_matrix_success":accepted,"dlc_matrix_missing":refused,"resume_checks":7,
            "regional_board_landings":len(MAPS),
            "missing_board_checks":4,
            "synthetic_landings":len(rows) if fixtures else 0}


def main():
    if not __debug__:raise RuntimeError("Run with verification assertions enabled")
    assert produce()==PSC.read_text("utf-8")
    assert clean(RAW["ScrapRollTravel"])==RAW["ScrapRollTravel"]
    verify_source()
    verify_plugin((OUT/"ScrapRollArcade.esp").read_bytes())
    verify_pex(RAW["ScrapRollArcade"])
    verify_routes_pex(RAW["ScrapRollRoutes"],regions.read())
    counts=test_menus()
    n=test_doors()
    test_guards()
    result={"scope":"Compiled Papyrus simulation with mock engine calls. No game or live save.",
            "menu_counts_none_coast_nuka_both":counts,"room_roundtrips":n,
            "oversized_entry_denials":n,"oversized_combat_exits":n,
            "profile_manifest_checks":"passed","gate_state_checks":"passed","zone_transfers":"passed",
            "hashes":{name+".pex":sha(data) for name,data in RAW.items()}}
    result["blocked_picker_entries_before_prepare"]=test_sized_starts()
    result["town_routes"]=test_town_routes()
    result["route_recheck"]=test_follow_route()
    result["contact"]=test_contact_doors()
    result["contact"].update(test_contact_towns())
    test_contact_focus()
    test_contact_market()
    result["contact"].update(focus_recheck="passed",market_approaches=2)
    test_route_priority()
    result["route_priority"]={"cafe_market_overlap":"passed", "synthetic_door_town_overlap":"passed",
                              "here_at_12m_no_move":"passed"}
    result["link_inputs"]={"ScrapRollArcade.esp":sha((OUT/"ScrapRollArcade.esp").read_bytes()),
                           "ScrapRollYard.esp":test_yard()}
    result["runtime_lookup"]={"plugin":PLUGIN,"permit":PERMIT,"yard_offset":YARD_OFFSET}
    result["boards"]=test_boards()
    staged=ROOT/"build/Arcade"
    for name,raw in RAW.items():
        assert (staged/"Scripts"/(name+".pex")).read_bytes()==raw
    for name, digest in result["link_inputs"].items():
        assert sha((staged/name).read_bytes())==digest
    quest=(staged/"Scripts/ScrapRollRun.pex").read_bytes()
    result["hashes"]["ScrapRollRun.pex"]=sha(quest)
    result["f8"]=test_f8(quest,RAW["ScrapRollRoutes"],staged/"ScrapRoll.esp",regions.read())
    result["yard_entry_recovery_f7"]="passed"
    result["manual_emergency"]={"direct_yard_at_m":9,"starlight_radius":350,"vertical_limit":180,
                                "combat_return":True,"world_cell_and_landing_guards":"passed"}
    (ROOT/"qa/locations-papyrus.json").write_text(json.dumps(result,indent=2)+"\n","utf-8")
    print("PASS",counts,n,"rooms, profile checks, city blockers, emergency travel and missing references.")
    print("Picker denials",result["blocked_picker_entries_before_prepare"],result["town_routes"])
    print("Door contact",result["contact"])
    print("F8",result["f8"],"Map entries",result["boards"])
if __name__=="__main__":
    main()
