"""Group placed Commonwealth structures into removable, spatially coherent lots.

The yard references installed NIF paths. The companion mesh used for a moving
piece is original, collision-free geometry. The pair shares the same pivot.
"""
from collections import defaultdict, Counter
from dataclasses import asdict, dataclass, field
from math import cos, sin, radians, floor, hypot, ceil
import re
import harbor_blocks as blocks
import harbor_landmarks as civic
import harbor_towers as high
import harbor_traffic as traffic
import harbor_woods as woods
import harbor_ground as ground
from harbor_landmarks import _Draft, _rect

TITLES = {
    "diamond_city": "Diamond City", "downs": "East City Downs", "castle":"The Castle",
    "state_house":"Massachusetts State House", "swan_pond":"Swan's Pond",
    "gazebo":"Boston Common Bandstand", "bunker_hill":"Bunker Hill Monument",
    "market":"Bunker Hill Market", "old_north":"Old North Church",
    "trinity":"Trinity Church", "cit":"C.I.T. Ruins", "faneuil":"Faneuil Hall",
    "old_state":"Old State House", "custom_house":"Custom House Tower",
    "old_corner":"Old Corner Bookstore", "airport":"Boston Airport Control Tower",
    "terminal":"Boston Airport Terminal", "hangar":"Airport Hangar",
    "recon":"Recon Bunker", "vault111":"Vault 111", "red_rocket":"Red Rocket Truck Stop",
    "south_rocket":"South Boston Fuel Stop", "east_rocket":"East Boston Fuel Stop",
}
DIRECT = {
    "castle":(0x0A02F1,0x0A02F2,0x0A02F3,0x0AC64E,0x0A02F5),
    "gazebo":(0x184500,), "bunker_hill":(0x0EAB60,), "swan_pond":(0x17DB01,),
    "market":(0x0EB3E4,0x0EB3E5,0x0EB3F7,0x0EAB25),
    "old_north":(0x06B24D,), "faneuil":(0x063DF7,), "old_state":(0x114806,),
    "custom_house":(0x019BB4,0x04471A,0x044722), "airport":(0x11CEF2,),
    "hangar":(0x12AD22,), "recon":(0x0BB445,0x0BB471,0x0BB44A),
    "vault111":(0x0244EC,), "south_rocket":(0x1CBACF,), "east_rocket":(0x1E7AE6,),
}
GROUPS = {"diamond_city":"diamond_city","state_house":"state_house","trinity":"trinity_church",
          "cit":"cit","downs":"stadium","terminal":"airport"}
MASK = {"diamond_city":1., "swan_pond":.79, "castle":.92, "airport":.46,
        "terminal":.76, "cit":.82, "old_corner":.87, "downs":.9, "fusion":.68,
        "lean":.72,"pad":.8,"valenti":.83,"hospital":.98}
BLOCK_NAMES = {"brick":"Brick Row", "stone":"Stone Offices", "factory":"Mill",
               "suburban":"House", "ruin":"Roofless Shops", "shed":"Workshop", "tan":"Brownstone"}
MATS = {"brick":("Brick","Brick","Mill","Tan"),
        "stone":("Stone","Stone","Fluted","Glass"), "tan":("Tan","Stone","Tan","Brick"),
        "factory":("Factory","Mill","Factory","Smoked"),
        "suburban":("Tan","Mill","White","Brick"),
        "ruin":("Ruin","Factory","Ruin","Brick"), "shed":("Wood","Steel","Rust","Factory")}


def emit_block(model, site, detailed):
    d=_Draft(model,site,detailed)
    w,l,h=site["w"],site["d"],site["top"]
    kind=site["kind"]
    key=site["seed"]*2654435761 % 4294967296
    material=MATS[kind][(key>>11)%4]
    if site.get("fragment"):
        material="Ruin" if kind=="ruin" else material
    roof=("Roof","Concrete","Slate","Roof","Steel","Roof","Paving")[(key>>15)%7]
    d.frame(w,l,h)
    style=key%17
    tall=kind in ("brick","stone","tan")
    gable=kind=="suburban" or (style in (1,7,9) and tall and w<970 and l<1240)
    mansard=not gable and style in (4,6,8,10,11) and tall and h>540.
    rise=min(h*.31,min(w,l)*.32) if gable else min(h*.19,164.) if mansard else 0.
    eave=h-rise
    # Split very tall facades on a floor seam.
    for i in range(2 if detailed and eave>1080. else 1):
        bot=eave*.50 if i else 0
        top=eave*.50 if i==0 and detailed and eave>1080. else eave
        q=_rect(0,0,w,l)
        d.ring(material,q,bot,q,top)
    if gable:
        d.gable("Slate" if key%3 else "Steel", "Concrete" if kind=="stone" else "Wood",
                0,0,w,l,eave,h)
    elif mansard:
        d.frustum("Slate",0,0,w,l,eave,h,.68,roof)
    else:
        d.plate(roof,_rect(0,0,w,l),h)
    if not detailed:
        return
    if style in (2,4,7,15) and min(w,l)>247 and h>310:
        d.box("Brick" if kind in ("brick","tan") else "Rust",
              -.24*w,-.16*l,38,64,h-rise*.82-4,h+66,"Concrete")
    if not (gable or mansard) and style%3==0 and min(w,l)>276:
        d.box("Concrete",.12*w,.12*l,min(191,w*.31),min(224,l*.39),h-2,h+64,"Steel")
    if tall and h>555 and style%4 in (0,2):
        d.box("Concrete" if style!=2 else "Patina",0,0,w+8,l+8,eave-25,eave+2,roof)
    if style in (3,11,13) and l>380 and w>360 and h>300:
        d.box(("Green","Red","Mint")[style%3],0,-l*.5-.5,w*.63,35,141,162,"Steel",bottom=True)


@dataclass
class Feature:
    key:str
    title:str
    x:float
    y:float
    width:float
    draw:list=field(default_factory=list)
    instances:list=field(default_factory=list)
    unique:bool=False
    cluster:int=0
    seed:int=0


def district(x,y):
    if x>36500:
        if y<-29000:return "Castle Coast"
        if y<8500:return "East Boston"
        if y>42000:return "North Shore"
        return "Harbor Islands"
    if y>43000:
        if x<-56000:return "Concord Hills"
        return "Northern Towns"
    if y<-68000:
        return "Glowing Sea" if x<-47000 else "South Shore"
    if x<-48000:return "Western Hills"
    if y>15000:return "Charlestown" if x>9000 else "Cambridge"
    if y>1900:return "North End" if x>15400 else "Cambridge"
    if y<-31600:return "South Boston"
    if x<-8700:return "The Fens"
    if x<7300:return "Back Bay"
    if x>25700:return "Waterfront"
    if y<-17900:return "Theater District"
    return "Financial District"


def bbox(stage,r):
    cx,cy,s=ground.TRANSFORM[stage]
    return cx-r/s,cy-r/s,cx+r/s,cy+r/s


def stamp(site,k=1.):
    return blocks._Rect(site['x'],site['y'],site['w']*k,site['d']*k,
                        site['yaw'],site['top'],site.get('seed',0))


def shape(p):
    x,y,z=p.center
    w,d,h=p.dimensions
    return dict(x=x,y=y,w=w,d=d,top=h,seed=p.ref,yaw=p.yaw)


class Plan:
    def __init__(self,stage,survey,terrain,inventory):
        self.stage=stage
        self.city=stage=="City"
        self.survey=survey
        self.ter=terrain
        self.inv=inventory
        self.cx,self.cy,self.s=ground.TRANSFORM[stage]
        self.bound=bbox(stage,ground.EDGE-24.)
        self.play=bbox(stage,ground.PLAY)
        self.features=[]
        self.masks=blocks._Grid()
        self.used=set()
        self.counts=Counter()
        self.landmarks=list(survey.placements(self.bound,categories="landmark"))
        self.proxies=list(survey.placements(self.bound,categories="proxy",subtypes="district_shell"))
        self.byname={p.edid.lower():p for p in self.proxies}
        self.shells=blocks._Grid()
        self.shell_data={}

    def xy(self,x,y):
        return (x-self.cx)*self.s,(y-self.cy)*self.s

    def playable(self,x,y):
        return max(map(abs,self.xy(x,y)))<=ground.PLAY

    def inside(self,x,y):
        return max(map(abs,self.xy(x,y)))<ground.EDGE-4

    def deck(self,x,y):
        return ground.height(self.stage,self.ter,x,y)

    def place(self,obj,parts,*,base_z=None,prefer_lod=False):
        """Keep an entire assembly on the same vertical datum.

        Pivot offsets, scale and all three original rotations are retained.
        The new STAT record only references the path and bounds. It has no
        quests, scripts, alternate enable parents or original reference IDs.
        """
        parts=[p for p in parts if p and not p.disabled and p.ref not in self.used and
               p.base in self.inv and self.inv[p.base].model and
               not self.inv[p.base].model.casefold().startswith("sky/")]
        if not parts or not self.inside(obj.x,obj.y):
            return
        if base_z is None:
            base_z=self.ter.sample(obj.x,obj.y).surface
            foundation=min(p.world_bounds[2] for p in parts)
            if foundation>base_z+20:
                base_z=foundation
        pz=self.deck(obj.x,obj.y)
        for p in parts:
            if p.ref in self.used:
                continue
            ent=self.inv[p.base]
            # A shell is already its own distant model. Never pair an
            # incomplete, out-of-order set of adjacent MNAM slots.
            distant=bool(ent.lod) and not ent.shell and ent.lod[-1].casefold()!=ent.model.casefold()
            model=ent.lod[-1] if distant else ent.model
            x,y=self.xy(p.x,p.y)
            row=dict(model=model,xyz=[x,y,pz+(p.z-base_z)*self.s],
                     angles=[p.rx,p.ry,p.rz],scale=p.scale*self.s,box=list(ent.bounds),source=p.base)
            if distant and not prefer_lod and self.playable(obj.x,obj.y):
                row["near"]=ent.model
            obj.instances.append(row)
            self.used.add(p.ref)
            self.counts["installed_shells" if ent.shell else "installed_lod" if distant
                        else "installed_full"]+=1

    def standalone(self,site,module,parts=(),*,mask=True,retained=False):
        x,y=site["x"],site["y"]
        if not self.inside(x,y):
            return None
        key=site["key"]
        obj=Feature(key,site["title"],x,y,max(site["w"],site["d"]),unique=True,
                    seed=site.get("seed",0))
        self.place(obj,parts)
        # A measured miniature remains for the pin and for asset-free previews.
        obj.draw.append((module,site,bool(obj.instances) and not retained))
        if mask:
            self.masks.add(stamp(site,MASK.get(key,.91)))
        self.features.append(obj)
        return obj

    def specials(self):
        for s in civic.sites(self.survey,self.ter):
            key=s["key"]
            s["title"]=TITLES[key]
            if key in DIRECT:
                ids=DIRECT[key]
                if key=="custom_house" and not self.city and self.inv[self.survey.get(ids[0]).base].lod:
                    ids=ids[:1]
                parts=[self.survey.get(i) for i in ids]
            elif key in GROUPS:
                parts=[r for r in self.landmarks if r.subtype==GROUPS[key] and
                       hypot(r.center[0]-s["x"],r.center[1]-s["y"]) <
                       .81*hypot(s["w"],s["d"])+245.]
                if key=="terminal":
                    parts=[p for p in parts if p.edid.startswith("AirportTerminal") and
                           "Destroyed" not in p.edid]
                elif key=="cit":
                    parts=[p for p in parts if p.world_bounds[5]>self.ter.sample(s["x"],s["y"]).surface]
            elif key=="old_corner":
                parts=[self.survey.get(i) for i in (0x066659,0x06665B,0x06665D,0x12D789,0x12D78A)]
            elif key=="red_rocket":
                parts=[self.survey.get(0x035B80)]
            else:
                parts=[]
            self.standalone(s,"civic",parts,retained=key in ("old_corner","red_rocket"))
        for s in high.sites(self.survey,self.ter,self.bound):
            pivot=self.survey.get(s["seed"])
            parts=[pivot]
            buddy=self.byname.get(pivot.edid.lower().replace("lod","structurelod"))
            if buddy and buddy.ref!=pivot.ref:
                parts.append(buddy)
            self.standalone(s,"high",parts)
        for p in self.proxies:
            if (p.ref in self.used or "structure" in p.edid.lower() or
                    p.edid.lower().startswith("thicket") or not self.inside(*p.center[:2])):
                continue
            if p.ref in {f.seed for f in self.features if f.key in ("court","southcourt")}:
                continue
            s=shape(p)
            if min(s["w"],s["d"])<90 or s["top"]<104:
                continue
            r=stamp(s)
            # Avoid a second whole shell over a registered landmark.
            if any(over and over[0]>.64*min(r.w*r.d,other.w*other.d)
                   for other in self.masks.near(r) if (over:=blocks._intersection(r,other))):
                continue
            p2=self.byname.get(p.edid.lower().replace("lod","structurelod"))
            obj=Feature("shell",district(r.x,r.y)+" Block",r.x,r.y,max(r.w,r.d),seed=p.ref)
            self.place(obj,[p,p2])
            if obj.instances:
                self.shells.add(r)
                self.shell_data[p.ref]=obj
                self.features.append(obj)

    def block_owner(self,p):
        r=stamp(asdict(p))
        size=r.w*r.d
        best=None
        best_score=.39
        for other in self.shells.near(r):
            overlap=blocks._intersection(r,other)
            if overlap:
                score=overlap[0]/size
                if score>best_score:
                    best=self.shell_data[other.seed]
                    best_score=score
        return best

    def traffic(self):
        for site in traffic.sites(self.survey,self.ter,self.bound,self.stage):
            if site["key"]=="frigate":
                self.standalone(site,"traffic")
            elif self.inside(site["x"],site["y"]):
                x,y=site["x"],site["y"]
                obj=Feature(site["key"],site["title"],x,y,max(site["w"],site["d"]),
                            [("traffic",site,False)],unique=site["w"]>2000,
                            seed=site["seed"],cluster=1)
                self.features.append(obj)

    def _parts(self):
        """Index actual outside walls, roofs and whole preassembled buildings."""
        grid=defaultdict(list)
        want=("building","wall","roof","floor","module")
        for p in self.survey.placements(self.bound,"architecture",subtypes=want):
            if p.base not in self.inv or p.ref in self.used:
                continue
            label=p.edid.lower()
            if blocks.SPECIAL.search(label) or blocks.DECOR.search(label):
                continue
            if re.search("intwall|wallint|interior|ceiling",label):
                continue
            w,l,h=p.dimensions
            if max(w,l)<142. or max(w,l)>3940. or max(w,l)*max(min(w,l),h)<25600:
                continue
            x,y,_=p.center
            grid[floor(x/1024),floor(y/1024)].append(p)
        return grid

    def _pieces(self,b,rect,grid):
        """Find outer bays on the correct level, without collecting an interior."""
        complete=b.source in ("house","annex","brick","wreck","proxy")
        if complete and b.parts==1:
            return [self.survey.get(b.seed)],True
        wanted=[]
        top=b.ground+b.top
        for i in range(floor((rect.x-rect.hx-96)/1024),floor((rect.x+rect.hx+96)/1024)+1):
            for j in range(floor((rect.y-rect.hy-96)/1024),floor((rect.y+rect.hy+96)/1024)+1):
                for p in grid.get((i,j),()):
                    if p.ref in self.used or p.ref in self.reserved or p.kit!=b.kit:
                        continue
                    x,y,z=p.center
                    u,v=rect.local(x,y)
                    gapx,gapy=rect.w*.5-abs(u),rect.d*.5-abs(v)
                    if min(gapx,gapy)<-83. or p.world_bounds[5]<b.ground+60 or z>top+117:
                        continue
                    w,d,h=p.dimensions
                    if complete:
                        if abs(p.world_bounds[5]-top)>135 or not p.edid.lower().startswith("bldgbrick"):
                            continue
                        group=0
                    elif p.subtype=="wall":
                        if min(gapx,gapy)>167 or h<128 or max(w,d)>max(rect.d,rect.w)+236:
                            continue
                        group=(1 if u>0 else 2) if gapx<gapy else (3 if v>0 else 4)
                    elif p.subtype=="roof":
                        if z<top-310 or max(w,d)>max(rect.d,rect.w)+210:
                            continue
                        group=0
                    elif p.subtype=="building" and h>285 and min(gapx,gapy)>0:
                        group=5
                    else:
                        continue
                    # Select separate facade directions before repeating a bay.
                    cost=(abs(z-(top if group==0 else top-.5*b.top))*.28+
                          abs(min(gapx,gapy))*.40-.018*max(w,d)-.045*h)
                    wanted.append((group,cost,p.ref,p))
        candidates=[]
        seen=Counter()
        for g,cost,ref,p in sorted(wanted):
            if ref==b.seed:
                continue
            candidates.append((seen[g],cost,ref,p))
            seen[g]+=1
        n=min(18,b.parts) if complete else 4 if self.city else 2
        return [self.survey.get(b.seed)]+[a[-1] for a in sorted(candidates)[:n]],complete

    def houses(self):
        data=blocks.blocks(self.survey,self.ter,self.bound)
        self.reserved={b.seed for b in data}
        index=self._parts()
        for b in data:
            site=asdict(b)
            rect=blocks._trim(stamp(site),self.masks)
            if rect is None or not self.inside(rect.x,rect.y):
                continue
            site.update(x=rect.x,y=rect.y,w=rect.w,d=rect.d)
            owner=self.block_owner(b)
            self.counts["wings"]+=1
            if owner:
                owner.draw.append(("block",site,True))
                self.counts["shell_wings"]+=1
                continue
            name=BLOCK_NAMES[b.kind]
            obj=Feature("block",district(rect.x,rect.y)+" "+name,rect.x,rect.y,
                        max(rect.w,rect.d),seed=b.seed)
            parts,whole=self._pieces(b,rect,index)
            self.place(obj,parts,base_z=b.ground,prefer_lod=not self.playable(rect.x,rect.y))
            if obj.instances:
                self.counts["whole_wings" if whole else "kit_wings"]+=1
            else:
                self.counts["unresolved_wings"]+=1
            site["fragment"]=not whole
            if site["fragment"] and obj.instances:
                site.update(w=site["w"]*.92,d=site["d"]*.92,top=max(114.,site["top"]-47.))
            obj.draw.append(("block",site,whole and bool(obj.instances)))
            self.features.append(obj)
        for seed,obj in self.shell_data.items():
            if not obj.draw:
                s=shape(self.survey.get(seed))
                s.update(kind="stone" if s["top"]>1720 else "brick")
                obj.draw.append(("block",s,True))

    def vegetation(self):
        for s in woods.sites(self.survey,self.ter,self.play,self.stage):
            obj=Feature(s["key"],s["title"],s["x"],s["y"],max(s["w"],s["d"]),
                        [("woods",s,False)],seed=s["seed"],cluster=2)
            self.features.append(obj)

    def arrange(self):
        import harbor_accents
        self.specials()
        harbor_accents.register(self)
        self.houses()
        self.traffic()
        self.vegetation()
        self.counts["features"]=len(self.features)
        self.counts["detailed_pairs"]=sum("near" in i for f in self.features for i in f.instances)
        return self

    def draw(self,batch,feature):
        start=len(batch.rows)
        hidden=[]
        for mode,site,skip in feature.draw:
            batch.base=(site["base"] if mode=="traffic" and "base" in site
                        else self.deck(site["x"],site["y"]))
            first=len(batch.rows)
            draw={"traffic":traffic.emit,"high":high.emit,"civic":civic.emit,
                  "block":emit_block,"woods":woods.emit}[mode]
            draw(batch,site,self.city)
            if skip:
                hidden.append((first,len(batch.rows)))
        if len(batch.rows)==start:
            raise ValueError(f"Empty feature: {feature.key} {feature.seed:08x}")
        return hidden
