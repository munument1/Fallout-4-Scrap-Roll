"""Individually drafted Boston tower silhouettes for Scrap Roll.

The installed world records provide envelopes and construction axes. The
setbacks, trusses, colors, gaps and machinery below are miniature designs.
No distant mesh, texture or external model is read by this module.
"""
from collections import Counter, defaultdict
import math
from math import pi, cos, sin, radians

from harbor_landmarks import _Draft, _rect, _polar
from harbor_mesh import WINDOWS

# A baked proxy can include another tower, a skybridge or scattered debris.
# The last pair is the proportion reserved for this particular footprint.
SCHEDULE = {
    'dn084_massfusion': ('fusion', 'Mass Fusion', 'Red', 1.,1.),
    'backbay_ttower': ('trinity_tower', 'Trinity Tower', 'White', 1.,1.),
    'theater06': ('hub', 'Hub 360', 'White', 1.,1.),
    'financial22': ('court', '35 Court', 'Patina', .91,.94),
    'financial23': ('southcourt', 'Harbor Exchange', 'Patina', .56,.39),
    'backbay_prudential': ('dartmouth','Dartmouth Professional Building','White',.68,.70),
    'backbay17': ('lean', 'Back Bay Ruin', 'Rust', .65,.71),
    'financial26': ('pad', 'Financial District Roof','Red',1.,1.),
    'waterfront_bld18': ('valenti','Valenti Station Tower','Red',.84,.84),
    'theater25_medcenter_bld02': ('hospital','Mass Bay Medical Center','Patina',1.,1.),
    'corvega': ('works','Corvega Assembly Plant','Factory',1.,1.),
    'financial28': ('bank','Financial District','Patina',.94,.97),
    'financial31e': ('sky','East Skybridge Tower','White',1.,1.),
    'cambridgebuilding05': ('cambridge','Cambridge Tower','Patina',.87,.83),
    'theater27': ('hub_wing','Theater District Offices','Red',1.,1.),
    'waterfront_bld17': ('flutes','Waterfront Customs Offices','Fluted',.84,.83),
    'financial02': ('scaffold','Goodneighbor Skyline','Rust',.79,.67),
    'financial21': ('valenti_wing','Commonwealth Bank Annex','Patina',.77,.72),
    'financial12': ('beam','Haymarket Construction','Gold',1.,1.),
    'backbay_oldjhc': ('hancock','Old Hancock Tower','Steel',1.,1.),
    'theater03': ('beam','Office Scaffold','Red',1.,1.),
    'financial_building13': ('flutes','North End Offices','Stone',1.,1.),
    'financial31w': ('sky','West Skybridge Tower','Patina',1.,1.),
    'theater28': ('wedge','Theater Terrace','Red',.69,.70),
    'waterfront_bld40': ('hotel','Harbormaster Hotel','Patina',.66,.65),
    'theater49': ('flutes','Postal Square','Stone',1.,1.),
    'financial25': ('beam','Exchange Framework','Red',.83,.81),
    'financial27': ('wedge','Financial District Shops','Glass',1.,1.),
    'financial15': ('flutes','North End Commercial Block','Tan',1.,1.),
}


def _name(s):
    s=s.lower().removesuffix('lod').rstrip('_')
    return s.removesuffix('_bld01').removesuffix('bld01')


def sites(survey, terrain, bounds):
    """Find high-rise envelopes and match each one to its local wall grid."""
    props=list(survey.placements(bounds,categories="proxy",subtypes="district_shell"))
    shells={_name(p.edid):p for p in props}
    # Explicitly use actual kit panels where a proxy is baked at zero yaw.
    blocks=defaultdict(list)
    for p in survey.placements((-40000,-37000,37500,36000),categories="architecture",
                               kits=("hightech","neoclassical","decokit","metal")):
        if p.center[2]>1300 and abs(p.rx)<.1 and abs(p.ry)<.1:
            x,y,z=p.center
            blocks[int(x//2048),int(y//2048)].append((x,y,z,p.yaw))
    rows=[]
    for key,(style,title,mat,fw,fd) in SCHEDULE.items():
        p=shells.get(key)
        if p is None:
            continue
        x,y,z=p.center
        w,d,h=p.dimensions
        surface=terrain.sample(x,y)
        if not surface:
            continue
        top=p.world_bounds[5]-surface.surface
        axes=Counter()
        for ix in range(math.floor((x-w*.52)/2048),math.floor((x+w*.52)/2048)+1):
            for iy in range(math.floor((y-d*.52)/2048),math.floor((y+d*.52)/2048)+1):
                for a,b,c,yaw in blocks.get((ix,iy),()):
                    if abs(a-x)<w*.52 and abs(b-y)<d*.52 and c>z-400:
                        axes[round((yaw+45)%90-45,1)]+=1
        yaw=axes.most_common(1)[0][0] if axes else (p.yaw+45)%90-45
        if style=='southcourt':
            # The complete shell includes the north drum. The upper support
            # envelope locates the independent southern drum precisely.
            structure=next(r for r in props if r.edid.lower()=="financial23_bld01structurelod")
            x,y,_=structure.center
            top=structure.world_bounds[5]-terrain.sample(x,y).surface
        elif style=='court':
            x+=74
        elif style=='lean':
            x-=295
            y-=224
        elif style=='works':
            yaw=(p.yaw+45)%90-45
        rows.append(dict(x=x,y=y,w=w*fw,d=d*fd,yaw=yaw,top=top,key=style,
                         seed=p.ref,title=title,mat=mat,panels=sum(axes.values())))
    return rows


def _corners(x,y,w,d,r,n):
    """CCW plan with rolled corners and straight facades."""
    r=min(r,min(w,d)*.48)
    if r<.001:
        return _rect(x,y,w,d)
    result=[]
    for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        cx,cy=x+a*(w*.5-r),y+b*(d*.5-r)
        for j in range(n+1):
            t=(i+j/n)*pi*.5
            result.append((cx+cos(t)*r,cy+sin(t)*r))
    return result


class Tower(_Draft):
    def __init__(self,model,site,detailed):
        super().__init__(model,site,detailed)
        self.frame(1000.,1000.,4000.)
        self.color=site['mat']
        self.seed=site['seed']
        self.n=3 if detailed else 1

    def rolled(self,mat,x,y,w,d,r,z,top,roof="Roof",bottom=False):
        self.solid(mat,_corners(x,y,w,d,r,self.n),z,top,cap=roof,bottom=bottom)

    def piers(self,mat,x,y,w,d,u,z,top):
        for a,b in _rect(x,y,w,d):
            self.box(mat,a,b,u,u,z,top,cap="Steel")

    def cage(self,x,y,w,d,z,top,stories,mat="Rust",braces=True):
        q=_rect(x,y,w,d)
        foot=31 if self.detail else 46
        self.piers(mat,x,y,w,d,foot,z,top)
        for j in range(stories):
            start=z+(top-z)*j/stories
            end=z+(top-z)*(j+1)/stories
            for i in range(4):
                a,b=q[i-1],q[i]
                self.beam(mat,(*a,end-25),(*b,end-25),29,41)
                if braces and (j+i)%2==0 and (self.detail or i%2==0):
                    self.beam(mat,(*a,start+15),(*b,end-30),18,20)
                    if self.detail:
                        self.beam(mat,(*b,start+15),(*a,end-30),18,20)

    def pad(self,x,y,w,d,z,top,paint='Red'):
        h=top-z
        self.rolled(paint,x,y,w*.9,d*.92,w*.26,z,z+h*.4,"Steel",True)
        self.rolled("Steel",x,y,w,d,w*.29,z+h*.38,z+h*.82,"Roof",True)
        self.rolled("Concrete",x,y,w*.97,d*.98,w*.27,z+h*.82,z+h*.95,"Roof")
        self.rolled("Paving",x,y,w*.51,d*.54,w*.085,z+h*.95,top,"Concrete")
        if self.detail:
            for direction in (-1,1):
                self.box("White",x+w*.15*direction,y,w*.037,d*.32,top,top+2)
            self.box("White",x,y,w*.273,d*.052,top,top+2)

    def slots(self,x,y,w,d,bottom,top,count):
        if not self.detail:
            return
        for i in range(count):
            z=bottom+(top-bottom)*(i+.5)/count
            for s in (-1,1):
                for t in (-1,1):
                    self.box("Asphalt",x+s*w*.24,y+t*d*.5,w*.21,12,z-15,z+15)

    def fusion(self):
        # Recessed lower trusses, red narrowing stem, wider upper outriggers.
        self.rolled("Steel",0,0,995,582,82,0,468)
        self.box("Ruin",0,0,488,338,450,2050)
        self.piers("Vermilion",0,0,762,432,117,16,1335)
        self.cage(0,0,765,450,456,1160,2 if self.detail else 1,"Rust")
        for side in (-1,1):
            self.beam("Vermilion",(side*402,0,422),(side*268,0,1510),141,265)
        self.rolled("Vermilion",0,0,926,588,98,1104,1630,"Steel",True)
        self.rolled("Vermilion",0,0,782,509,93,1615,2508,"Steel")
        self.rolled("Vermilion",0,0,658,441,84,2493,2930,"Steel")
        self.box("Steel",0,0,315,248,2915,3570)
        self.slots(0,0,782,509,1625,2500,4)
        for side in (-1,1):
            self.box("Vermilion",side*373,0,68,315,1615,2760)
            self.beam("Vermilion",(side*229,0,2710),(side*402,0,3530),153,95)
            self.beam("Vermilion",(0,side*155,2680),(0,side*399,3520),97,127)
        self.cage(0,0,551,424,2887,3529,2 if self.detail else 1,"Rust")
        self.rolled("Vermilion",0,0,884,865,209,3450,3612,"Steel",True)
        self.rolled("Smoked",0,0,930,913,234,3612,3786,"Roof",True)
        if self.detail:
            for i in range(-2,3):
                for sign in (-1,1):
                    self.box("Steel",i*122,sign*456,29,28,3600,3800)
                    self.box("Steel",sign*462,i*122,28,29,3600,3800)
        self.pad(0,0,997,998,3786,3998,"Steel")

    def trinity_tower(self):
        self.rolled("Concrete",0,0,973,994,61,0,456)
        self.rolled("Amber",0,0,1000,984,65,442,751,"Roof",True)
        self.rolled("Ruin",117,98,421,488,95,717,3961)
        self.cage(113,53,553,679,731,3890,6 if self.detail else 3,"Rust")
        for z,h in ((716,1112),(1427,2193),(2335,3085),(3280,3684)):
            q=_corners(95,53,748,834,201,self.n)
            self.solid("White",q,z,h,cap="Roof",bottom=True)
            if z==716 or z==2335:
                self.box("Ruin",239,-363,236,17,z,z+((h-z)*.61),"Rust")
            self.slots(95,53,748,834,z,h,max(2,(h-z)//182))
            for side in (-1,1):
                self.box("Amber",95,53+side*413,152,30,z,h,"Rust")
                self.box("Steel",95+side*365,73,25,68,z,h,"Rust")
            if self.detail:
                for i in range(z+71,h-28,65):
                    self.box("Rust",95,-382,53,21,i,i+9)
        for side in (-1,1):
            self.beam("Amber",(92,-383,1115),(92+side*147,-400,1380),48)
        self.rolled("Rust",89,55,729,809,146,3660,3797)
        self.rolled("Glass",89,55,676,751,138,3797,3920)
        self.rolled("Steel",89,55,714,791,147,3920,3968)
        self.box("Patina",162,116,338,338,3968,4000)

    def court(self):
        n=16 if self.detail else 9
        south=self.site['key']=='southcourt'
        self.drum("Concrete",0,0,499,0,213,n,end=458)
        self.drum("Ruin",0,0,306,213,3490,n)
        self.cage(0,0,495,488,270,3930,5 if self.detail else 2,"Rust",False)
        for j in range(5):
            a=218+j*676
            b=a+628
            mat=("Mint","Patina","Mint","Patina","Vermilion" if not south else "Patina")[j]
            outer=_polar(0,0,452,452,n)
            missing=(j*3+self.seed)%n
            indices=[i for i in range(n) if (i-missing)%n > (2 if j in (1,3,4) else 0)]
            self.ring(mat,outer,a,outer,b,indices=indices)
            self.drum("Rust" if j in (1,3) else "Steel",0,0,465,a-10,a+17,n)
            self.drum("Asphalt",0,0,425,b-10,b+32,n)
        for j in range(5 if self.detail else 3):
            a=2*pi*j/(5 if self.detail else 3)+.16
            self.drum("Mint" if j%2==0 else "Steel",449*cos(a),449*sin(a),39,78,3543,5)
        self.drum("Steel",0,0,440,3540,3588,n)
        for j in range(n):
            a,b=2*pi*j/n,2*pi*(j+1)/n
            t=3999 if j%5<3 else 3866
            self.box("Red",417*cos(a),417*sin(a),32,32,3540,t)
            if j%5<3:
                self.beam("Rust",(417*cos(a),417*sin(a),3900),(417*cos(b),417*sin(b),3900),22)
        if south:
            self.drum("Red",0,0,432,3678,3755,n)
            self.drum("Asphalt",0,0,419,3755,3778,n)

    def southcourt(self):
        self.court()

    def pad_tower(self):
        self.rolled("Steel",0,0,862,952,164,0,853)
        self.rolled("Vermilion",0,0,755,857,142,839,1900,"Steel")
        self.box("Ruin",33,0,412,579,1895,3700)
        self.cage(0,0,516,628,1855,3671,4 if self.detail else 2)
        for z,h in ((2240,2564),(2820,3130),(3259,3421)):
            self.rolled("Vermilion",0,0,691,756,121,z,h,"Roof",True)
        self.pad(0,0,996,981,3635,3998)

    def dartmouth(self):
        # Split the pale cladding with a deep vertical window well.
        self.rolled("Concrete",0,0,965,981,211,0,650)
        self.rolled("Smoked",0,0,898,949,235,645,3820)
        for side in (-1,1):
            for i in range(3):
                z=462+i*1112
                self.rolled("White" if i!=1 else "Concrete",side*286,0,
                            409,961,167,z,z+1082,"Roof")
            self.box("Asphalt",0,side*469,145,32,762,3930)
            self.box("Steel",-97,side*468,24,32,755,3770)
        self.rolled("Rust",0,0,992,994,221,3689,3792,"Roof",True)
        self.rolled("White",0,0,991,993,223,3792,3958,"Concrete")
        self.rolled("Concrete",0,0,922,924,186,3958,4000,"Paving")

    def lean(self):
        # A sloped companion tower collapses toward Dartmouth.
        self.rolled("Concrete",-164,0,657,942,68,0,943)
        q0=_rect(-180,0,609,824)
        q1=_rect(-42,0,597,775)
        self.solid("Steel",q0,708,1851,"Roof",b=q1)
        floor=1851
        q=q1
        for i in range(4):
            height=floor+447
            r=_rect(31+i*82,0,574,712)
            for j in range(4):
                self.beam("Rust",(*q[j],floor-10),(*r[j],height),41)
                self.beam("Red",(*r[j-1],height-22),(*r[j],height-22),31)
                if (j+i)%3==1:
                    self.ring("Steel" if i==0 else "Rust",q,floor,r,height,indices=[j])
                elif self.detail:
                    self.beam("Rust",(*q[j-1],floor),(*r[j],height),22)
            q,floor=r,height
        self.drum("Rust",252,0,228,3628,3742,9)
        for i in range(8):
            a=i*pi*.25
            self.box("Red",252+211*cos(a),211*sin(a),23,25,3742,4000 if i%2 else 3937)

    def hospital(self):
        # The elevated road passes 320 units east of the building center.
        slot=320./4.352
        for s in (-1,1):
            edge=slot+s*1135./4.352
            w=497.-s*edge
            cx=edge+s*w*.5
            self.rolled("Mint",cx,0,w,843,73,0,2667)
            self.box("Steel",edge+s*31,-423,39,44,0,2797)
            self.box("Glass",cx+s*28,-427,w*.35,24,287,2350)
        self.rolled("Concrete",0,0,998,968,97,2294,2458,"Roof",True)
        self.rolled("Mint",0,0,994,964,97,2458,3391)
        self.rolled("Concrete",0,0,994,964,97,3391,3455)
        self.box("Glass",-248,-484,246,20,2687,2920)
        self.box("Asphalt",145,-487,279,23,3026,3272)
        # A simple clinic cross over the highway entrance.
        self.box("White",-186,-487,57,26,3085,3315)
        self.box("White",-186,-493,132,25,3152,3252)
        self.cage(-286,150,294,462,3443,3984,2 if self.detail else 1)
        self.rolled("Steel",240,86,347,534,55,3453,3680)
        self.box("Rust",130,103,62,101,3660,4000)
        if self.detail:
            for i in range(5):
                self.box("Mint",i*103-90,-490,74,38,2475,2949)

    def hancock(self):
        self.box("Steel",0,0,654,654,0,3272)
        self.box("Fluted",0,0,864,864,1763,2285,"Steel",bottom=True)
        self.box("Roof",0,0,908,908,2285,3384,"Concrete",bottom=True)
        self.piers("Concrete",0,0,874,874,68,107,3405)
        for side in (-1,1):
            for i in range(-2,3):
                self.box("Steel",i*139,side*455,38,53,2237,3370)
                self.box("Steel",side*455,i*139,53,38,2237,3370)
        self.frustum("White",0,0,998,998,3384,3590,.74,"Paving",bottom=True)
        self.drum("Steel",0,0,152,3590,3826,8,end=83)
        self.drum("Concrete",0,0,53,3826,4000,6,end=12)

    def hub(self):
        self.rolled("Rust",0,49,962,870,176,0,576)
        self.rolled("Smoked",0,25,838,816,158,565,1782)
        self.rolled("Vermilion",0,33,981,899,144,1695,2073,"Roof",True)
        self.rolled("White",0,33,996,915,151,2073,2129)
        self.rolled("Red",131,209,254,262,73,2125,2481)
        self.box("Ruin",-137,-144,331,316,2126,3886)
        self.cage(-156,-147,483,529,2119,3978,3 if self.detail else 2,"Rust")
        for j,mat in enumerate(("White","Patina","White")):
            x,y=-155+j*18,-153
            z=2166+559*j
            self.rolled(mat,x,y,534,601,87,z,z+371,"Roof",True)
            self.box("Glass",x,-461,295,32,z+28,z+233)
        self.box("White",-121,-157,491,514,3895,4000,"Roof",bottom=True)

    def valenti(self):
        self.cage(0,0,691,681,13,3996,5 if self.detail else 3)
        self.box("Steel",0,0,276,359,0,3500)
        self.rolled("Patina",0,93,907,795,92,1341,2321,"Roof",True)
        self.rolled("Vermilion",0,0,960,946,161,2262,2843,"Roof",True)
        self.rolled("Asphalt",0,0,914,902,164,2843,2985)
        self.rolled("Vermilion",0,0,961,947,161,2985,3561,"Roof",True)
        self.rolled("Vermilion",175,-401,154,180,61,2171,4000,"Roof",True)
        self.slots(0,0,960,946,2400,2820,2)

    def flutes(self):
        self.box("Concrete",0,0,997,998,0,387)
        self.box(self.color,0,0,932,931,387,1625)
        self.box("Concrete",0,0,941,941,1625,1769)
        self.box(self.color,0,0,914,916,1769,3065)
        self.piers("Concrete",0,0,861,862,101,320,3104)
        self.box("Concrete",0,0,979,980,3050,3148,"Paving",bottom=True)
        self.box("Fluted",0,0,771,765,3148,3672)
        self.box("White",0,0,794,787,3672,3737,"Roof")
        self.box("Steel",116,-146,285,222,3736,3928)
        self.drum("Concrete",-262,142,67,3736,4000,6)

    def sky(self):
        self.box("Concrete",0,0,990,997,0,823)
        self.box("Fluted",0,0,873,901,816,2250)
        self.box(self.color,0,0,980,962,2170,2840,"Roof",bottom=True)
        self.box("Glass",0,0,925,914,2840,3325)
        self.box(self.color,0,0,951,932,3316,3714)
        self.cage(-87,73,608,626,3710,4000,1,"Rust",False)
        for sign in (-1,1):
            self.box("Steel",sign*268,-481,65,43,1311,3621)
        if self.site['mat']=="White":
            # The suspended remains are part of the east tower, avoiding a
            # floating ring of concrete after the support has been collected.
            self.box("Rust",-789,18,690,315,2725,2844,bottom=True)
            self.box("Patina",-732,18,514,298,2844,3081)
            self.box("Steel",-732,18,515,302,3081,3120)
            self.beam("Rust",(-1137,-109,2760),(-500,-109,2364),46)

    def scaffold(self):
        self.rolled("Concrete",0,0,994,974,94,0,456)
        self.rolled("Ruin",0,0,899,919,82,404,1195)
        self.cage(0,0,731,782,1187,3977,4 if self.detail else 2,"Rust")
        self.piers("Red",0,0,737,780,41,1307,4000)
        self.box("Steel",112,87,446,412,1191,2104)
        self.box(self.color,-14,0,843,857,2073,2423,"Roof",bottom=True)
        for i in (0,1):
            self.box("Concrete" if i==0 else self.color,165-i*326,382-i*762,
                     434,52,2454+i*504,2915+i*561,"Steel",bottom=True)

    def works(self):
        self.box("Factory",0,0,998,996,0,931,"Roof")
        self.box("Factory",116,117,748,701,928,1739,"Concrete")
        self.box("Steel",117,133,532,452,1734,2019)
        for i in (-1,0,1):
            x=i*268
            self.drum("Rust",x,-311,57,925,3530,9,end=37)
            self.drum("White",x,-311,38,3523,3738,9,end=36)
            self.drum("Rust",x,-311,36,3738,4000,9)
        self.drum("Concrete",-343,138,111,930,2396,9)
        self.drum("Patina",-343,138,116,2396,2667,9,end=41)

    def wing(self):
        self.rolled("Concrete",0,0,993,997,93,0,623)
        self.rolled(self.color,0,0,968,976,137,616,2017)
        self.rolled("Glass",0,0,927,927,126,2008,2588)
        self.rolled(self.color,0,0,962,966,145,2588,2915,"Roof",True)
        drift=-1 if self.seed%2 else 1
        self.rolled("Smoked" if self.seed%3 else "Ruin",91*drift,41,658,698,96,2912,3784)
        self.rolled(self.color,91*drift,41,723,777,108,3778,3928,"Roof",True)
        self.piers("Steel",0,0,792,797,53,15,2839)
        self.box("Patina",77*drift,89,443,231,3924,4000)

    def hotel(self):
        for i in (-1,1):
            self.rolled("Glass",i*309,0,371,833,113,0,3021)
            self.rolled("Patina",i*309,0,388,853,116,3021,3387)
        self.rolled("Port",0,0,989,647,131,799,2462)
        self.box("Steel",0,0,413,427,2460,2961)
        self.cage(-109,-121,503,239,2961,3698,1,"Rust",False)
        self.box("Red",-117,-232,491,41,3198,3538,"Steel")
        self.drum("Patina",304,152,109,3380,4000,9)


def emit(model, site, detailed=True):
    draft=Tower(model,site,detailed)
    method={"beam":"scaffold", "pad":"pad_tower", "bank":"wing",
            "cambridge":"wing","wedge":"wing", "valenti_wing":"wing",
            "hub_wing":"wing"}.get(site["key"],site["key"])
    getattr(draft,method)()
