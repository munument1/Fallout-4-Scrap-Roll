"""Build original late-stage city miniatures for Scrap Roll.

Run python tools/districts.py from the project root. The optional --render
argument adds software previews. Dependencies are Python, NumPy, Pillow and
the local geometry helpers. Geometry is procedural and uses the existing
Scrap Roll authored material set. No game process or game asset is needed.
"""
import sys
sys.dont_write_bytecode=True
from kit import *
from models import flat
import argparse, random
from contextlib import contextmanager
OUT=ROOT/'build/Districts'
MESH=OUT/'Meshes'/MOD
STONE='Concrete'
ROAD='Asphalt'
DARK='Visor'
TEAL='Enamel'
CREAM='Ivory'
SUN='Gold'
LIME='Green'
RED='Flare'
STEEL='Steel'
RUST='Orange'

def area2(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def poly_area(q):
    return sum(x[0]*y[1]-x[1]*y[0]for x,y in zip(q,q[1:]+q[:1]))*.5

def clean(poly):
    q=[]
    for x,y in poly:
        if not q or math.dist(q[-1],(x,y))>.0001:q.append((float(x),float(y)))
    if len(q)>2 and math.dist(q[0],q[-1])<.0001:q.pop()
    while len(q)>3:
        bad=next((i for i in range(len(q)) if abs(area2(q[i-2],q[i-1],q[i]))<.00001),None)
        if bad is None:break
        q.pop(bad-1)
    if len(q)<3 or abs(poly_area(q))<.001:raise ValueError('degenerate outline')
    return q if poly_area(q)>0 else q[::-1]

def triangulate(q):
    """Ear clipping in XY. No runtime triangulation dependencies."""
    pending=list(range(len(q)))
    while len(pending)>3:
        for i,b in enumerate(pending):
            a,c=pending[i-1],pending[(i+1)%len(pending)]
            va,vb,vc=q[a],q[b],q[c]
            if area2(va,vb,vc)<=.0011:continue
            if any(area2(va,vb,q[j])>=-1.e-7 and area2(vb,vc,q[j])>=-1.e-7 and
                   area2(vc,va,q[j])>=-1.e-7 for j in pending if j not in (a,b,c)):continue
            yield a,b,c
            pending.pop(i)
            break
        else:raise ValueError('Unresolved outline at '+str(len(pending))+' vertices')
    yield tuple(pending)

def chamfer(x,y,w,d,r=7.):
    a=x-w*.5;b=x+w*.5;c=y-d*.5;e=y+d*.5
    r=min(r,w*.3,d*.3)
    return [(a+r,c),(b-r,c),(b,c+r),(b,e-r),(b-r,e),(a+r,e),(a,e-r),(a,c+r)]

def loop(x,y,a,b,n=16):
    return [(x+cos(i*math.tau/n)*a,y+sin(i*math.tau/n)*b)for i in range(n)]

class City(Model):
    def __init__(self,name,span):
        super().__init__(name)
        self.center=V(0.,0.,0.)
        self.rot=I
        self.span=span
        self.info={}

    @contextmanager
    def at(self,x,y,z=0.,heading=0.):
        p,m=self.center,self.rot
        self.center=p+m@V(x,y,z)
        self.rot=m@rz(heading)
        try:yield
        finally:self.center,self.rot=p,m

    def w(self,p):
        return self.center+self.rot@np.asarray(p,dtype=float)

    def block(self,k,x,y,z,w,d,h,heading=0.):
        assert min(w,d,h)>0.,(self.name,w,d,h)
        flat(self,k,self.w((x,y,z+h*.5)),V(w,d,h),self.rot if not heading else self.rot@rz(heading))

    def beam(self,k,a,b,w,d=None):
        a,b=self.w(a),self.w(b)
        v=b-a
        t=unit(v)
        u=unit(cross(Z if abs(t[2])<.95 else Y,t))
        flat(self,k,(a+b)*.5,(w,d or w,np.linalg.norm(v)),np.column_stack((u,cross(t,u),t)))

    def pole(self,k,x,y,z,r,h,n=8,tip=None):
        p=self.w((x,y,z))
        self.rod(k,p,p+Z*h,r,n,0.,tip)

    def polygon(self,k,pts):
        self.begin()
        self.face(k,[self.w(p)for p in pts])

    def pad(self,k,x,y,z,w,d,a=0.):
        u=V(w*cos(radians(a)),w*sin(radians(a)),0.)*.5
        v=V(-d*sin(radians(a)),d*cos(radians(a)),0.)*.5
        p=V(x,y,z)
        self.polygon(k,[p-u-v,p+u-v,p+u+v,p-u+v])

    def panel(self,k,x,y,z,w,h,side=1,axis=1):
        # Flush facade details on a single plane cost two triangles per window.
        u=(X if axis==1 else Y)*w*.5
        v=Z*h*.5
        p=V(x,y,z)
        a=[p-u-v,p+u-v,p+u+v,p-u+v]
        if (axis==1 and side>0)or(axis==0 and side<0):a.reverse()
        self.polygon(k,a)

    def land(self,poly,z,t,top=STONE,rim=ROAD,underside=None):
        q=clean(poly)
        bottom=[self.w((x,y,z))for x,y in q]
        upper=[v+t*Z for v in bottom]
        self.begin()
        faces=list(triangulate(q))
        uv=q
        if max(np.ptp(q,axis=0))<20.:
            # Keep tiny outlying islands local in UV space to retain precision
            # through the half-float conversion used by the FO4 vertex layout.
            uv=np.array(q)-V(min(x for x,y in q),max(y for x,y in q))
            self.phase=V(.001,.001)
        for a,b,c in faces:
            self.face(top,[upper[a],upper[b],upper[c]],[uv[a],uv[b],uv[c]])
            self.face(underside or rim,[bottom[c],bottom[b],bottom[a]],[uv[c],uv[b],uv[a]])
        steps=0.
        for j in range(len(q)):
            nxt=(j+1)%len(q)
            stop=steps+math.dist(q[j],q[nxt])
            self.face(rim,[bottom[j],bottom[nxt],upper[nxt],upper[j]],[(steps,0),(stop,0),(stop,t),(steps,t)])
            steps=stop

    def gable(self,k,x,y,z,w,d,h,end=None):
        # Ridge along local Y, exposed triangular ends at both gables.
        lo=x-w*.5;hi=x+w*.5
        a=y-d*.5;b=y+d*.5
        p=[(lo,a,z),(hi,a,z),(x,a,z+h)]
        q=[(lo,b,z),(hi,b,z),(x,b,z+h)]
        self.polygon(end or k,p)
        self.polygon(end or k,q[::-1])
        for i in range(3):self.polygon(k,[p[i-1],q[i-1],q[i],p[i]])

    def finish(self):
        xyz=np.vstack([p for vals in self.parts.values()for p,_,_ in vals])
        low=xyz.min(0); high=xyz.max(0)
        center=(low+high)*.5
        center[2]=low[2]
        sc=self.span/max(high[:2]-low[:2])
        for batch in self.parts.values():
            for p,uv,n in batch:
                p-=center
                p*=sc
        self.info.update(author_scale=round(sc,7),origin='Horizontal bounds center, lowest Z at zero')
        return self

def trees(m,x,y,z,h=24.,evergreen=False):
    m.pole(ROAD,x,y,z,.075*h,h*.54,5)
    if evergreen:
        m.pole(TEAL,x,y,z+.26*h,.33*h,.52*h,6,.08*h)
        m.pole(LIME,x,y,z+.5*h,.242*h,.5*h,6,.017*h)
    else:
        m.pole(LIME,x,y,z+h*.35,.23*h,h*.32,6,.37*h)
        m.pole(LIME,x,y,z+h*.67,.37*h,h*.33,6,.11*h)

def park(m,x,y,z,w,d,rows=3):
    m.block(LIME,x,y,z,w,d,1.8)
    m.pad(CREAM,x,y,z+1.94,w*.96,d*.082)
    m.pad(CREAM,x,y,z+2.02,w*.065,d*.98)
    for i in range(rows):
        u=x+w*((i+.5)/rows-.5)
        if abs(u-x)<.08*w:u+=w*.12
        for s in SIDES:
            trees(m,u,y+s*d*.30,z+1.76,min(24.,d*.29,w/(1.7*rows))*(1.-.13*((i+s)%3)),(i+s)%3==1)

def lane(m,x,y,z,w,d,along_x=True):
    m.pad(ROAD,x,y,z,w,d)
    length=w if along_x else d
    count=max(3,round(length/18))
    for i in range(count):
        a=length*((i+.5)/count-.5)
        m.pad(SUN,x+(a if along_x else 0),y+(0 if along_x else a),z+.12,
              length*.53/count if along_x else 1.25,1.25 if along_x else length*.53/count)

def motor(m,x,y,z,k=RED,size=1.,angle=0.):
    with m.at(x,y,z,angle):
        r=size
        m.block(k,0.,0.,0.,20*r,9*r,4*r)
        m.block(DARK,-r,0.,4*r,11*r,8.4*r,3.2*r)
        m.block(k,-r,0.,7.2*r,11.8*r,8.8*r,.62*r)
        for s in SIDES:
            m.panel(CREAM,10.1*r,2.8*s*r,2.3*r,2.55*r,1.55*r,1,0)
            for d in SIDES:m.panel(ROAD,s*6.2*r,d*4.56*r,1.45*r,3.9*r,2.8*r,d)

def platform(m,w,d,z=12.,r=10.,tone=STONE):
    m.land(chamfer(0.,0.,w-5,d-5,r),0.,z*.62,ROAD,ROAD)
    m.land(chamfer(0.,0.,w,d,r),z*.62,z*.38,tone,STONE)
    return z

def cottage(m,x,y,z,w,d,h,k=CREAM,roof=TEAL,angle=0.,detail=True):
    with m.at(x,y,z,angle):
        m.block(k,0.,0.,0.,w,d,h)
        m.gable(roof,0.,0.,h,w*1.12,d*1.1,w*.39,k)
        m.block(STONE,w*.25,-d*.18,h+.03*w,w*.145,w*.164,w*.44)
        if detail:
            for s in SIDES:
                for i in (-1,1):m.panel(DARK,i*w*.27,s*(d*.5+.15),h*.62,w*.16,h*.37,s)
                m.panel(roof,0.,s*(d*.5+.16),h*.30,w*.22,h*.6,s)
                m.panel(DARK,s*(w*.5+.15),0.,h*.59,d*.55,h*.29,s,0)

def blockhouse(m,x,y,z,w,d,h,k=CREAM,windows=DARK,bands=3,cap=ROAD,det=1):
    with m.at(x,y,z):
        m.block(k,0.,0.,0.,w,d,h)
        rh=min(2.8,h*.087)
        m.block(cap,0.,0.,h,w*1.07,d*1.07,rh)
        if det>0:
            m.block(STONE if cap!=STONE else ROAD,w*.18,-d*.15,h+rh,w*.36,d*.38,min(6.,h*.21))
        for i in range(bands):
            elev=h*(.21+.72*(i+.33)/bands)
            height=h*.405/bands
            for s in SIDES:
                for axis in range(2):
                    width= w if axis else d
                    for j in range(det+1):
                        v=width*.8*((j+.5)/(det+1)-.5)
                        u=s*((d if axis else w)*.5+.13)
                        m.panel(windows,v if axis else u,u if axis else v,elev,width*.64/(det+1),height,s,axis)
        if det:
            for s in SIDES:m.panel(windows,0.,s*(d*.5+.155),h*.093,w*.27,h*.185,s)


def row_houses():
    m=City('RowHouses',378.)
    z=platform(m,377,144,12,11)
    lane(m,0,48,z+.14,368,31)
    for j in range(6):
        x=(j-2.5)*54.
        k=(STONE,CREAM,TEAL,CREAM,STONE,TEAL)[j]
        roof=(ROAD,TEAL,ROAD,TEAL,ROAD,ROAD)[j]
        h=[75.,84.,71.,77.,84.,73.][j]
        y=-18.
        with m.at(x,y,z):
            m.block(k,0,0,0,53.75,75,h)
            m.block(roof,0,0,h-.72,55.,79.,3.)
            m.gable(roof,0,0,h+2.28,54.,79.,23.,k)
            m.block(STONE,-14.,-19.,h+4.,8.5,10.,23.)
            m.block(ROAD,-14.,-19.,h+27.,10.6,11.2,2.)
            for side in SIDES:
                m.panel(DARK,0.,side*39.66,h+10.,8.,7.,side)
                m.block(CREAM,0.,side*37.7,h-5,54.,1.8,1.6)
                for story in (1,2):
                    for xx in (-15.,0.,15.):
                        m.panel(DARK,xx,side*37.67,h*(story+.30)/3,9.,h*.184,side)
                        m.panel(SUN,xx+1.2,side*37.89,h*(story+.30)/3,1.2,h*.18,side)
                m.panel(DARK,-14.,side*37.66,11.,11.,22.,side)
                m.panel(DARK,10.,side*37.66,14.,19.,13.,side)
            # A projecting polygonal bay below the upper windows.
            m.land([(1.,36.),(23.,36.),(23.,42.),(18.,47.),(6.,47.),(1.,42.)],2.,24.,roof,k)
            m.panel(DARK,12.,47.1,14.,9.7,15.,1)
            m.block(roof,-14.,40.5,23.,17.,7.,3.)
            for step in range(3):m.block(STONE,-14.,39.+step*3.,0.,16.,3.,6.-2.*step)
            if j in (0,5):
                sign=-1 if j==0 else 1
                for yy in (-24.,0.,24.):
                    for zz in (18.,43.,64.):m.panel(DARK,sign*27.,yy,zz,10.,10.,sign,0)
    for x in (-174.,174.):trees(m,x,16.,z,40.,False)
    for x,y,col in ((100.,42.,TEAL),(-76.,55.,RED)):motor(m,x,y,z+.28,col,1.08)
    return m.finish()

def tank(m,x,y,z,r=13.,height=27.):
    for i,j in ((-1,-1),(-1,1),(1,-1),(1,1)):
        m.beam(ROAD,(x+i*r*.72,y+j*r*.72,z),(x+i*r*.55,y+j*r*.55,z+height),r*.16)
    m.pole(TEAL,x,y,z+height,r,r*1.74,10)
    for band in (.17,1.41):m.pole(CREAM,x,y,z+height+r*band,r*1.06,r*.081,10)
    m.pole(ROAD,x,y,z+height+r*1.74,r*1.14,r*.61,10,r*.067)

def city_block():
    m=City('CityBlock',360.)
    z=platform(m,344.,291.,12.,19.)
    lane(m,0,115.,z+.1,334.,29.)
    lane(m,-142.,-16.,z+.14,27.,225.,False)
    for n in range(6):m.pad(CREAM,-155.+n*5.,94.,z+.26,2.6,10.)
    m.land(chamfer(16.,-16.,252.,205.,9.),z+.18,3.,CREAM,STONE)
    level=z+3.18
    for ix,(x,y,w,d,h)in enumerate([(-70.,-90.,69.,50.,93.),(1.,-92.,70.,45.,113.),
       (76.,-90.,77.,49.,79.),(113.,-25.,49.,75.,99.),(112.,48.,48.,69.,64.),
       (-78.,-30.,50.,60.,78.),(-79.,42.,48.,78.,65.),(-23.,60.,59.,40.,97.),
       (52.,64.,63.,38.,54.)]):
        k=(STONE,TEAL,CREAM,STONE,CREAM)[ix%5]
        cap=(ROAD,CREAM,TEAL)[ix%3]
        blockhouse(m,x,y,level,w,d,h,k,DARK,round(h/20.),cap,2)
        if ix==0:tank(m,x-8,y+2,level+h+2.8,10.,20.)
        if ix in (6,8):
            for i in range(5):
                m.block(RED if i%2 else CREAM,x+(i-2)*w*.197,y+d*.5+4.2,level+13.4,w*.195,9.8,3.)
    park(m,17.,-16.,level,124.,89.,3)
    m.pole(STONE,17.,-16.,level+1.9,16.,4.,12)
    m.pole(TEAL,17.,-16.,level+5.9,13.7,1.,12)
    m.pole(CREAM,17.,-16.,level+6.9,4.2,13.,7,2.3)
    for x,k in ((-95.,TEAL),(43.,RED),(86.,CREAM)):motor(m,x,116.,z+.3,k)
    motor(m,-142.,-86.,z+.3,SUN,.92,90.)
    for x in (-107.,-38.,78.,128.):trees(m,x,94.,z,24.)
    return m.finish()

def train(m,x,y,z,k,engine=False):
    with m.at(x,y,z):
        m.block(ROAD,0.,0.,1.,70.,20.,6.)
        m.block(k,0.,0.,7.,68.,22.,19.)
        if engine:
            m.block(k,17.,0.,26.,26.,22.,10.)
            m.block(ROAD,17.,0.,36.,29.,24.,2.5)
            for s in SIDES:
                m.panel(DARK,17.,s*11.12,29.,18.,8.,s)
                m.panel(CREAM,-11.,s*11.16,17.,42.,3.,s)
            m.pole(ROAD,-20.,0.,26.,4.,15.,8,6.5)
            m.pole(STEEL,-20.,0.,41.,7.,2.,8)
            m.block(SUN,33.,0.,11.,4.,22.,5.)
            for s in SIDES:m.panel(CREAM,35.3,s*6.,15.,4.,4.,1,0)
        else:
            m.block(STEEL,0.,0.,26.,70.,23.2,2.6)
            for s in SIDES:
                for j in range(7):m.panel(DARK,(j-3)*9.,s*11.11,19.,6.8,8.8,s)
                m.panel(SUN,0.,s*11.19,12.,66.,2.35,s)
        for side in SIDES:
            for i in (-25.,-17.,17.,25.):
                m.panel(ROAD,i,side*11.17,5.,6.,7.,side)

def shed(m,x,y,z,w,d,h,count=3,wall=STONE,roof=TEAL):
    m.block(wall,x,y,z,w,d,h)
    for i in range(count):
        xx=x+w*((i+.5)/count-.5)
        m.gable(roof,xx,y,z+h,w/count,d*1.042,w/count*.31,wall)
        for s in SIDES:
            m.panel(DARK,xx,y+s*(d*.5+.14),z+h*.39,w/count*.65,h*.78,s)
            m.panel(CREAM,xx,y+s*(d*.5+.18),z+h*.86,w/count*.76,h*.086,s)
    for s in SIDES:
        for i in (-1,0,1):m.panel(DARK,x+s*(w*.5+.14),y+i*d*.31,z+h*.62,d*.22,h*.26,s,0)

def railway():
    m=City('RailYard',402.)
    z=platform(m,400.,230.,12.,14.)
    for y in (2.,43.,84.):
        m.pad(ROAD,0.,y,z+.13,393.,32.)
        for j in range(31):m.pad(STEEL,-186.+j*12.4,y,z+.21,3.6,27.)
        for side in SIDES:m.block(CREAM,0.,y+side*8.,z+.24,391.,1.62,2.15)
    for i,k in enumerate((TEAL,TEAL,TEAL,RED)):
        train(m,-139.+74*i,43.,z+2.42,k,i==3)
    for i,k in enumerate((TEAL,RED,SUN)):
        x=11.+i*70
        m.block(ROAD,x,2.,z+2.,67.,20.,6.)
        m.block(k,x,2.,z+8.,64.,22.,21.)
        for s in SIDES:
            for j in range(7):m.panel(STEEL,x+(j-3)*8.,2.+s*11.2,z+18.5,1.42,20.,s)
    shed(m,-67.,-63.,z,209.,76.,51.,4)
    for x in (-113.,-75.):
        m.pole(ROAD,x,-88.,z+34.,8.,76.,10,6.)
        m.pole(CREAM,x,-88.,z+91.,6.68,7.,10)
        m.pole(RED,x,-88.,z+110.,7.5,4.,10)
    tank(m,83.,-64.,z,22.,43.)
    for j in range(3):
        m.pole(STEEL,137.+19.*j,-79.,z,9.,52.,8)
        m.pole(ROAD,137.+19.*j,-79.,z+52.,10.,7.,8,1.)
    for y in (-15.,100.):
        m.block(TEAL,-56.,y,z,5.,5.,64.)
        m.block(ROAD,-56.,y,z,10.,10.,5.)
    for d in (56.,66.):m.block(TEAL,-56.,42.,z+d,4.,120.,3.)
    for j in range(8):
        m.beam(TEAL,(-56.,-16.+j*14.5,z+56.+10.*(j%2)),(-56.,-1.5+j*14.5,z+66.-10.*(j%2)),2.3)
    for y in (2.,43.,84.):
        m.block(ROAD,-56.,y,z+48.,6.,10.,12.)
        for sign in SIDES:m.panel(RED if y==43. else SUN,-56.+3.1*sign,y,z+54.,7.,6.,sign,0)
    return m.finish()


def ring(m,k,x,y,z,r1,r2,h,a0,a1,n,rise=0.,stretch=1.):
    # Banked, closed grandstand or curved embankment.
    start=None
    prev=None
    m.begin()
    for a in np.linspace(radians(a0),radians(a1),n+1):
        q=[m.w((x+r*cos(a),y+r*sin(a)*stretch,z+t))for r,t in
           ((r1,0.),(r2,0.),(r2,h+rise),(r1,h))]
        if prev is None:start=q
        else:
            for j in range(4):m.face(k,[prev[j-1],q[j-1],q[j],prev[j]])
        prev=q
    if a1-a0<359.999:
        m.face(k,start)
        m.face(k,prev[::-1])

def floodlight(m,x,y,z,angle):
    with m.at(x,y,z,angle):
        m.pole(ROAD,0.,0.,0.,3.45,90.,7,2.1)
        m.block(ROAD,0.,0.,89.,38.,6.2,21.)
        for i in (-1,0,1):
            for j in (94.,104.):m.panel(CREAM,i*11.6,3.3,j,9.4,7.5)
        for s in SIDES:m.beam(ROAD,(0.,0.,70.),(s*16.,0.,89.),1.7)

def ballpark():
    m=City('Ballpark',370.)
    m.land(loop(0.,0.,184.,170.,44),0.,12.,STONE,ROAD)
    m.land(loop(0.,0.,136.,122.,36),12.,1.5,LIME,TEAL)
    # Three stepped seating decks behind home plate, with a gap in the outfield.
    for j in range(3):
        r=122.+j*17.
        h=20.+j*13.
        ring(m,TEAL,0.,0.,12.,r,r+17.,h,-7.,184.,30,11.,.93)
        ring(m,CREAM,0.,0.,12.+h+9.,r+15.3,r+18.,3.,-7.,184.,30,0.,.93)
        ring(m,TEAL,0.,0.,12.,r,r+17.,h*.55,183.,240.,10,6.,.93)
        ring(m,TEAL,0.,0.,12.,r,r+17.,h*.52,291.,353.,10,6.,.93)
    ring(m,ROAD,0.,0.,72.,136.,177.,5.3,21.,159.,26,2.,.93)
    for a in np.linspace(22.,158.,9):
        x,y=164.*cos(radians(a)),152.*sin(radians(a))
        m.pole(ROAD,x,y,12.,2.,61.,6)
    # Street entrances and concourse signs read from a low rear angle.
    for a in np.linspace(9.,171.,11):
        x,y=173.2*cos(radians(a)),161.*sin(radians(a))
        with m.at(x,y,12.,a-90.):
            m.block(ROAD,0.,-.36,0.,17.,3.1,17.)
            m.block(CREAM,0.,1.,16.5,20.,4.,2.4)
            m.block(STONE,0.,1.,0.,1.4,1.8,17.)
            m.panel(SUN,0.,1.85,29.,10.,3.)
    # Infield, bases and foul lines are distinct planar inlays.
    def dirt(r,y,angle):
        return (r*sin(radians(angle)),y-r*cos(radians(angle)))
    q=[(0.,81.)]+[dirt(109.,81.,a)for a in np.linspace(-44.,44.,18)]
    m.land(q,13.5,.64,SUN,SUN)
    m.pad(LIME,0.,29.,14.25,57.,57.,45.)
    for p in [(0.,79.),(-51.,29.),(51.,29.),(0.,-22.)]:m.pad(CREAM,*p,14.43,6.8,6.8,45.)
    for sign in SIDES:
        m.pad(CREAM,sign*60.,19.,14.34,172.,1.6,-45.*sign)
        m.pole(SUN,sign*119.,-40.,13.,1.45,65.,6)
    m.pole(SUN,0.,29.,14.25,8.,1.,10)
    m.block(TEAL,-10.,-126.,12.,139.,12.,62.)
    m.block(ROAD,-10.,-126.,74.,107.,8.,25.)
    m.block(CREAM,-10.,-126.,99.,110.,9.,3.)
    for s in SIDES:
        for y in (83.,92.):
            for x in range(8):m.panel(SUN,-51.+x*11.8,-126.+s*4.25,y,7.4,5.,s)
    for x,y,a in [(133.,66.,116.),(-132.,73.,-115.),(-107.,-96.,-42.),(110.,-94.,44.)]:
        floodlight(m,x,y,12.,a)
    return m.finish()

def crane(m,x,y,z,angle=0.,s=1.):
    # A ship-to-shore crane with a counterweighted boom and moving trolley.
    with m.at(x,y,z,angle):
        for side in SIDES:
            m.block(ROAD,side*21*s,0.,0.,8*s,54*s,7*s)
            for t in SIDES:m.beam(SUN,(side*21*s,t*21*s,6*s),(side*12*s,t*9*s,67*s),5.2*s)
            m.beam(SUN,(side*21*s,-19*s,11*s),(side*13*s,12*s,58*s),3.1*s)
        m.block(SUN,0.,0.,64*s,42*s,32*s,8*s)
        m.pole(ROAD,0.,0.,72*s,13*s,7*s,10)
        m.block(SUN,0.,19*s,79*s,16*s,145*s,8*s)
        m.block(ROAD,0.,-38*s,84*s,26*s,30*s,15*s)
        m.block(TEAL,-7*s,18*s,65*s,15*s,14*s,13*s)
        m.pole(SUN,0.,1*s,86*s,5.4*s,42*s,6,3.2*s)
        for side in SIDES:
            for y2 in (-43.,75.):
                m.beam(ROAD,(side*2*s,1*s,126*s),(side*7*s,y2*s,86*s),1.95*s)
            m.beam(ROAD,(side*5*s,76*s,78*s),(side*5*s,76*s,48*s),1.45*s)
        m.block(SUN,0.,76*s,45*s,34*s,14*s,5*s)
        m.block(RED,0.,76*s,30*s,35*s,13*s,15*s)

def containers(m,x,y,z,n=3,angle=0.):
    with m.at(x,y,z,angle):
        for j in range(n):
            yy=(j-(n-1)*.5)*16.5
            for h in range(1+(1 if j%3!=1 else 0)):
                k=(TEAL,RED,CREAM,SUN)[(j+h+floor(x/42.))%4]
                m.block(k,0.,yy,h*15.,38.,16.,15.)
                for s in SIDES:
                    m.panel(ROAD,s*19.12,yy,h*15.+7.5,1.43,13.,s,0)
                    for i in range(6):m.pad(ROAD,-15.+6.*i,yy,h*15.+15.06,.68,13.5)

def freighter(m,x,y,z,a=0.,s=1.,sail=False):
    with m.at(x,y,z,a):
        hull=[(-82.,-20.),(49.,-20.),(69.,-13.),(89.,0.),(69.,13.),(49.,20.),(-82.,20.),(-89.,14.),(-89.,-14.)]
        m.land([(u*s,v*s)for u,v in hull],0.,14*s,CREAM,ROAD)
        if sail:
            m.pole(ROAD,-9*s,0.,14*s,2.4*s,124*s,6)
            for q in ([(-76.,0.,24.),(-12.,0.,24.),(-12.,0.,130.)],
                      [(-4.,0.,26.),(62.,0.,26.),(-4.,0.,105.)]):
                r=np.asarray(q)*s
                m.polygon(CREAM,r)
                m.polygon(CREAM,r[::-1])
        else:
            m.block(CREAM,-61*s,0.,14*s,31*s,33*s,22*s)
            m.block(DARK,-61*s,0.,36*s,34*s,38*s,6*s)
            m.block(CREAM,-61*s,0.,42*s,35*s,40*s,2*s)
            m.pole(RED,-69*s,0.,44*s,5*s,12*s,7)
            for j in range(3):
                for i in range(2):
                    m.block((SUN,RED,TEAL)[(j+i)%3],(-27.+j*34.)*s,(i-.5)*17*s,14*s,32*s,15.7*s,(27. if i==0 and j==1 else 14.)*s)
            m.pole(ROAD,63*s,0.,14*s,1.65*s,24*s,5)

def harbor():
    m=City('HarborPier',402.)
    # The finger pier terminates in open water. Cargo and gantries line the edge.
    m.land([(-197.,-116.),(184.,-116.),(197.,-99.),(197.,14.),(119.,14.),
            (119.,112.),(65.,112.),(65.,12.),(-91.,12.),(-91.,87.),(-146.,87.),
            (-146.,12.),(-196.,12.)],0.,17.,STONE,ROAD)
    m.land([(-190.,0.),(181.,0.),(170.,88.),(122.,125.),(-164.,125.),(-191.,79.)],1.,7.,TEAL,DARK)
    m.block(ROAD,0.,-17.,17.,389.,4.,1.2)
    for x in range(-167,176,34):m.pad(SUN,x,-4.,17.25,17.,4.)
    crane(m,-54.,-26.,17.,0.,1.12)
    crane(m,53.,-23.,17.,-7.,.85)
    freighter(m,-11.,84.,8.,0.,.82)
    for x in (-168.,-122.,123.,168.):containers(m,x,-50.,17.,3)
    for x in range(-111,115,42):containers(m,x,-90.,17.,2)
    for x in (-117.,92.):
        for y in (31.,59.,81.):
            m.pole(ROAD,x+19.,y,17.,3.55,6.,7)
            m.pole(SUN,x-19.,y,17.,3.55,6.,7)
    return m.finish()

def steeple(m,x,y,z,w=54.,d=92.,h=58.,a=0.):
    with m.at(x,y,z,a):
        m.block(CREAM,0.,0.,0.,w,d,h)
        m.gable(ROAD,0.,0.,h,w*1.12,d*1.045,w*.52,CREAM)
        for s in SIDES:
            for j in range(5):
                m.panel(TEAL,s*(w*.5+.16),d*(j-2)*.17,h*.49,d*.098,h*.53,s,0)
        # Radial stained-glass window and three lancets in the rear gable.
        m.spindle(TEAL,m.w((0.,-d*.523,h*1.102)),m.rot@Y,w*.131,w*.042,12,0.)
        for x in (-.24,0.,.24):
            m.panel(TEAL,x*w,-d*.5-.18,h*.45,w*.127,h*.47,-1)
            m.polygon(TEAL,[(x*w-.0635*w,-d*.5-.18,h*.685),
                            (x*w+.0635*w,-d*.5-.18,h*.685),(x*w,-d*.5-.18,h*.82)])
        b=d*.42
        m.block(STONE,0.,b,0.,w*.54,w*.54,h*1.53)
        m.block(CREAM,0.,b,h*1.53,w*.62,w*.62,w*.09)
        z1=h*1.53+w*.09
        m.block(TEAL,0.,b,z1,w*.48,w*.48,w*.52)
        for s in SIDES:
            p=m.w((0.,b+s*w*.246,z1+w*.27))
            axis=m.rot@Y*s
            m.spindle(CREAM,p,axis,w*.172,1.8,12,0.)
            m.beam(ROAD,(0.,b+s*(w*.246+1.2),z1+w*.27),(.06*w,b+s*(w*.246+1.2),z1+w*.38),1.55)
            m.beam(ROAD,(0.,b+s*(w*.246+1.2),z1+w*.27),(-.076*w,b+s*(w*.246+1.2),z1+w*.27),1.55)
        m.block(CREAM,0.,b,z1+w*.52,w*.58,w*.58,w*.09)
        m.pole(ROAD,0.,b,z1+w*.61,w*.35,w*1.16,8,w*.022)
        cap=z1+w*1.77
        m.block(SUN,0.,b,cap,2.,2.,12.)
        m.block(SUN,0.,b,cap+7.,8.,2.,2.)
        m.panel(ROAD,0.,b+w*.27+.2,h*.21,w*.32,h*.42)

def oldtown():
    m=City('OldTown',350.)
    z=platform(m,324.,275.,13.,25.)
    with m.at(0.,-3.,z,7.):
        lane(m,0.,36.,.14,304.,24.)
        lane(m,50.,-27.,.18,24.,173.,False)
        m.block(LIME,-20.,-48.,.27,99.,127.,1.5)
        steeple(m,-23.,-43.,1.77)
        for x in (-55.,16.):
            for y in (-95.,-57.,-13.):trees(m,x,y,1.78,27.,y<-50)
        m.pole(STONE,-22.,72.,0.,18.,4.,10)
        m.pole(TEAL,-22.,72.,4.,15.5,2.,10)
        m.pole(CREAM,-22.,72.,6.,5.,23.,7,3.)
        for i in range(3):
            cottage(m,-103.,-86.+i*42.,.0,39.,50.,38.+i*4.,(CREAM,STONE,CREAM)[i],TEAL if i!=1 else ROAD,-90.)
            cottage(m,94.,-90.+i*45.,.0,42.,53.,43.-i*3.,(STONE,CREAM,STONE)[i],ROAD if i!=1 else TEAL,90.)
        for i,x in enumerate((-110.,-65.,29.,73.,117.)):
            cottage(m,x,80.,0.,39.,49.,33.+(i%3)*7.,CREAM if i%2 else STONE,TEAL if i%2 else ROAD,180.)
    return m.finish()


def beacon(m,x,y,z,s=1.):
    with m.at(x,y,z):
        m.pole(ROAD,0.,0.,0.,21*s,8*s,12,18*s)
        for i in range(5):
            m.pole(CREAM if i%2==0 else RED,0.,0.,(8+17*i)*s,(17.-i*1.3)*s,17*s,12,(15.7-i*1.3)*s)
        m.pole(ROAD,0.,0.,93*s,11*s,6*s,12,17*s)
        m.pole(SUN,0.,0.,99*s,9.2*s,15*s,8)
        for i in range(6):
            a=pi*i/3.
            m.pole(ROAD,cos(a)*9.2*s,sin(a)*9.2*s,99*s,1.22*s,15*s,5)
        m.pole(ROAD,0.,0.,114*s,14*s,9*s,12,2*s)
        m.pole(RED,0.,0.,123*s,1.25*s,8*s,5)
        for a in (0.,90.,180.,270.):
            with m.at(0.,0.,0.,a):
                m.panel(DARK,0.,14.4*s,49*s,5*s,9*s)
                m.panel(DARK,0.,11.9*s,82*s,4.7*s,9*s)

def waterfront():
    m=City('Waterfront',389.)
    m.land([(-190.,-132.),(176.,-132.),(177.,92.),(162.,109.),(68.,102.),(-154.,117.),(-190.,64.)],0.,6.,TEAL,DARK)
    m.land([(-199.,-51.),(-180.,-81.),(-146.,-86.),(-99.,-17.),(-22.,-20.),(56.,-14.),
            (99.,-26.),(166.,-26.),(176.,-51.),(195.,-52.),(195.,80.),(164.,133.),
            (-155.,133.),(-199.,98.)],1.,14.,STONE,ROAD)
    z=15.
    beacon(m,-162.,-49.,z,1.05)
    cottage(m,-149.,1.,z,29.,38.,28.,CREAM,RED)
    for i,(x,d) in enumerate([(-76.,95.),(-8.,78.),(74.,110.),(126.,69.)]):
        w=27. if i!=2 else 37.
        m.block(STONE,x,-d*.5,6.,w,d,7.)
        m.pad(ROAD,x,-d*.5,13.13,w*.6,d-7.)
        for y in (-d+5.,-d*.47):
            for sign in SIDES:m.pole(ROAD,x+sign*w*.48,y,6.,2.28,11.,5)
    for i,(x,y,a) in enumerate([(-42.,-84.,-88.),(30.,-69.,-95.),(158.,-85.,-77.)]):
        freighter(m,x,y,6.,a,(.46,.57,.44)[i],True)
    lane(m,0.,51.,z+.1,386.,17.)
    for x,y,w,d,h,roof in [(-61.,12.,78.,48.,39.,ROAD),(20.,14.,65.,45.,31.,TEAL),
                          (116.,9.,95.,52.,33.,ROAD)]:
        shed(m,x,y,z,w,d,h,2 if w<90 else 3,CREAM,roof)
    for i,x in enumerate((-148.,-95.,-42.,12.,68.,123.)):
        if i==3:
            park(m,x,93.,z,50.,57.,2)
        else:
            blockhouse(m,x,93.,z,47.,49.,45.+(i%3)*14.,CREAM if i%2 else STONE,DARK,3,TEAL if i%2 else ROAD)
    motor(m,-109.,54.,z+.26,RED,.81,180.)
    motor(m,87.,48.,z+.26,SUN,.82)
    return m.finish()

def tower(m,x,y,z,w,d,h,style=0,small=False):
    # Contrasting crowns and vertical fins remain visible after reduction.
    with m.at(x,y,z):
        if style==0:
            for i,(a,b,s) in enumerate(((0.,.23,1.),(.23,.77,.78),(.77,.90,.57),(.90,.96,.34))):
                m.block(CREAM,0.,0.,a*h,w*s,d*s,(b-a)*h)
                if i<3:
                    for side in SIDES:
                        for j in ((0.,) if small else (-.25,0.,.25)):
                            m.panel(DARK,j*s*w,side*(d*s*.5+.085),(.5*a+.5*b)*h,
                                    w*s*(.53 if small else .16),.77*(b-a)*h,side)
                            m.panel(DARK,side*(w*s*.5+.085),j*d*s,(.5*a+.5*b)*h,
                                    d*s*(.53 if small else .16),.77*(b-a)*h,side,0)
            m.pole(SUN,0.,0.,h*.96,w*.175,.058*h,6,w*.05)
            m.pole(ROAD,0.,0.,h*1.018,w*.021,h*.105,5)
        elif style==1:
            m.block(DARK,0.,0.,0.,w,d,h)
            for side in SIDES:
                for t in SIDES:m.block(TEAL,t*w*.475,side*d*.474,0.,w*.082,d*.1,h*1.04)
            n=3 if small else 7
            for i in range(n):
                m.block(TEAL,0.,0.,h*(i+1)/(n+1),w*1.015,d*1.015,h*.12/n)
            m.block(TEAL,0.,0.,h,w*1.03,d*1.03,h*.036)
            m.gable(TEAL,0.,0.,h*1.035,w,d,w*.39,CREAM)
        elif style==2:
            m.pole(CREAM,0.,0.,0.,w*.48,h*.85,8,w*.38)
            m.pole(TEAL,0.,0.,h*.85,w*.4,h*.04,8,w*.59)
            m.pole(DARK,0.,0.,h*.89,w*.59,h*.086,8)
            m.pole(CREAM,0.,0.,h*.976,w*.6,h*.023,8)
            m.pole(ROAD,0.,0.,h*.999,w*.2,h*.065,8)
            if not small:
                for i in range(8):
                    with m.at(0.,0.,0.,45.*i):
                        m.beam(ROAD,(0.,.48*w,.05*h),(0.,.393*w,.845*h),w*.091,w*.049)
        else:
            blockhouse(m,0.,0.,0.,w,d,h,STONE,DARK,3 if small else 7,ROAD,0 if small else 1)

def downtown():
    m=City('Downtown',364.)
    z=platform(m,364.,296.,13.,33.)
    lane(m,-47.,0.,z+.15,23.,284.,False)
    lane(m,0.,-34.,z+.39,355.,21.)
    park(m,-115.,-88.,z,106.,78.,3)
    m.land(loop(-132.,-76.,21.,11.,10),z+1.81,.33,TEAL,TEAL)
    for x,y,w,d,h,i in ((-113.,49.,69.,71.,210.,1),(16.,69.,69.,74.,287.,0),
                         (117.,72.,65.,71.,186.,2),(92.,-87.,48.,62.,137.,3),
                         (146.,-78.,42.,58.,91.,1),(8.,-85.,66.,53.,83.,3)):
        tower(m,x,y,z,w,d,h,i)
    for x in (-139.,-92.,9.,71.,132.):blockhouse(m,x,-3.,z,34.,29.,51.+(x%34),CREAM,DARK,4,ROAD,0)
    for x,y,a,k in ((-43.,77.,90.,SUN),(-51.,-73.,-90.,TEAL),(60.,-38.,0.,RED),(-89.,-30.,180.,CREAM)):
        motor(m,x,y,z+.59,k,.9,a)
    return m.finish()

def runway(m,x,y,z,w,d,angle=0.,details=True):
    with m.at(x,y,z,angle):
        m.pad(ROAD,0.,0.,0.,w,d)
        for side in SIDES:
            m.pad(CREAM,0.,d*side*.455,.069,w*.97,d*.03)
            for i in range(5):
                m.pad(CREAM,w*side*.429,(i-2)*d*.148,.076,w*.074,d*.072)
        for i in range(11 if details else 5):
            step=.071 if details else .14
            m.pad(CREAM,w*step*(i-(5 if details else 2)),0.,.081,w*step*.52,d*.044)

def plane(m,x,y,z,s=1.,heading=0.):
    # Swept wing, stabilizers, engine nacelles and elevated rudder.
    with m.at(x,y,z,heading):
        hull=[(-43.,-1.),(-28.,-5.),(33.,-5.),(43.,-2.),(46.,0.),(43.,2.),(33.,5.),(-28.,5.),(-43.,1.)]
        m.land([(u*s,v*s) for u,v in hull],2*s,8*s,CREAM,CREAM)
        for sign in SIDES:
            for wing in ([(-17.,43.),(14.,4.),(-5.,4.),(-23.,42.)],[(-40.,15.),(-26.,3.),(-36.,1.),(-44.,15.)]):
                m.land([(u*s,sign*v*s)for u,v in wing],5*s,2.4*s,CREAM,CREAM)
            m.block(TEAL,3*s,sign*15*s,0.,17*s,6*s,6*s)
        wing=[(-43.,0.,8.),(-31.,0.,9.),(-43.,0.,24.),(-47.,0.,24.)]
        for f in (wing,wing[::-1]):m.polygon(RED,np.array(f)*s)
        m.pad(DARK,34*s,0.,10.15*s,5*s,7*s)

def peninsula():
    m=City('Peninsula',411.)
    shore=[(-202.,-76.),(-177.,-107.),(-100.,-114.),(-69.,-91.),(36.,-96.),(61.,-59.),
           (156.,-56.),(204.,-7.),(189.,23.),(131.,59.),(83.,61.),(69.,93.),(31.,111.),
           (-9.,91.),(-91.,93.),(-132.,50.),(-199.,44.),(-186.,-16.)]
    m.land([(x*.978,y*.978) for x,y in shore],0.,10.,STONE,ROAD)
    m.land(shore,10.,7.,LIME,STONE)
    z=17.
    m.land(chamfer(-12.,-5.,344.,68.,11.),z,.6,STONE,ROAD)
    runway(m,-12.,-6.,z+.76,333.,40.)
    plane(m,67.,-3.,z+.88,.88)
    plane(m,-103.,-10.,z+.88,.65)
    for i in range(2):shed(m,-125.+i*57.,-62.,z,52.,36.,22.+3*i,2,CREAM,TEAL if i else ROAD)
    tower(m,6.,-64.,z,35.,35.,74.,2)
    blockhouse(m,33.,61.,z,80.,30.,28.,CREAM,DARK,2,ROAD)
    for i in range(3):
        blockhouse(m,-100.+i*32.,55.,z,27.,39.,23.+(i%2)*12.,STONE,DARK,2,TEAL if i else ROAD,0)
    for x,y in [(-173.,-81.),(-159.,-66.),(-34.,-74.),(-35.,-54.),(85.,45.),(105.,44.),(167.,11.)]:
        trees(m,x,y,z,15.+x%9,True)
    return m.finish()


def bridge(m,x,y,z,length,width,angle=0.,stays=True):
    # Walkway along local X. Piers reach below the deck to the banks.
    with m.at(x,y,z,angle):
        w=width
        m.block(ROAD,0.,0.,0.,length,w,.15*w)
        m.pad(SUN,0.,0.,.165*w,length,.055*w)
        for side in SIDES:
            u=length*side*.231
            m.block(STONE,u,0.,-w*.53,w*.44,w*1.09,w*.53)
            m.block(CREAM,0.,side*w*.493,w*.148,length,w*.085,.11*w)
            if stays:
                for k in SIDES:
                    m.beam(CREAM,(u,k*w*.56,0.),(u,k*w*.12,length*.425),.126*w)
                    for delta in (-.227,-.132,.132,.227):
                        a,u1=(.395 if abs(delta)>.18 else .281),u+delta*length
                        m.beam(SUN,(u1,k*w*.468,w*.21),(u,k*w*(.56-a),length*a),.035*w)
                m.beam(CREAM,(u,0.,length*.35),(u,0.,length*.478),.222*w)
            else:
                m.block(TEAL,0.,side*w*.51,w*.93,length*.73,.091*w,.14*w)
                for j in range(10):
                    u0=(j-5)*length*.09125
                    u1=u0+length*.09125
                    m.beam(TEAL,(u0,side*w*.51,w*(.208+.78*(j%2))),(u1,side*w*.51,w*(.988-.78*(j%2))),.097*w)

def borough():
    m=City('Borough',408.)
    # A turning river cut between a brick neighborhood and its business district.
    m.land(chamfer(0.,0.,408.,289.,32.),0.,7.,TEAL,DARK)
    west=[(-204.,-112.),(-172.,-144.),(-46.,-144.),(-21.,-88.),(-31.,-37.),
          (-71.,14.),(-67.,65.),(-23.,144.),(-172.,144.),(-204.,112.)]
    east=[(42.,-144.),(172.,-144.),(204.,-112.),(204.,112.),(172.,144.),(54.,144.),
          (8.,62.),(10.,20.),(48.,-22.),(60.,-83.)]
    z=16.
    for shore in (west,east):m.land(shore,2.,z-2.,STONE,ROAD)
    for y,x in [(-52.,12.),(48.,-30.)]:
        lane(m,0.,y,z+.09,402.,20.)
        bridge(m,x,y,z+.17,129. if y>0 else 121.,20.,0.,y>0)
    for i in range(3):
        for j in range(3):
            x=-164.+i*42.;y=-98.+j*97.
            if i==2 and j==1:continue
            cottage(m,x,y,z,30.,42.,24.+(i+j)%3*7.,CREAM if i!=j else STONE,TEAL if j!=2 else RED)
    for x,y,h,w,k in [(112.,1.,122.,43.,0),(168.,2.,96.,45.,1),
                      (81.,94.,60.,38.,3),(140.,91.,76.,53.,3)]:
        tower(m,x,y,z,w,47.,h,k,True)
    park(m,119.,-99.,z,115.,61.,3)
    for x,y in [(-84.,20.),(-104.,5.),(-92.,-23.),(41.,9.),(56.,-14.),(54.,74.)]:trees(m,x,y,z,21.)
    freighter(m,14.,-99.,7.,85.,.365,True)
    return m.finish()

def metro_core():
    m=City('MetroCore',417.)
    # Central harbor, off-axis commercial grid and cross-river commuter districts.
    shape=[(-208.,-102.),(-170.,-147.),(130.,-147.),(197.,-106.),(208.,11.),
           (184.,100.),(136.,149.),(-144.,149.),(-208.,114.)]
    m.land(shape,0.,6.,TEAL,DARK)
    shore_a=[(-208.,-102.),(-170.,-147.),(110.,-147.),(121.,-102.),(94.,-96.),
             (88.,-72.),(152.,-64.),(161.,-41.),(75.,-33.),(63.,-10.),(108.,-5.),
             (115.,18.),(89.,49.),(24.,66.),(-58.,39.),(-149.,14.),(-208.,26.)]
    shore_b=[(-208.,114.),(-208.,68.),(-155.,56.),(-70.,84.),(9.,108.),(34.,149.),(-144.,149.)]
    shore_c=[(77.,149.),(60.,88.),(124.,70.),(161.,27.),(152.,-1.),(204.,-12.),
             (208.,11.),(184.,100.),(136.,149.)]
    z=13.
    for shore in (shore_a,shore_b,shore_c):m.land(shore,1.,z-1.,STONE,ROAD)
    bridge(m,-103.,48.,z+.22,77.,12.,105.,False)
    bridge(m,26.,89.,z+.22,89.,14.,86.,True)
    bridge(m,126.,46.,z+.22,76.,12.,34.,False)
    with m.at(-42.,-39.,z,13.):
        for y in (-37.,12.):lane(m,4.,y,.135,236.,10.)
        for x in (-93.,0.,86.):m.pad(ROAD,x,0.,.075,10.,132.)
        for i,(x,y,w,h,style)in enumerate([
           (23.,38.,25.,134.,0),(64.,40.,29.,98.,1),(-26.,38.,31.,86.,2),
           (-64.,37.,29.,64.,3),(22.,-12.,26.,69.,3),(61.,-12.,31.,85.,3),
           (113.,-9.,21.,52.,1),(112.,35.,24.,45.,3)]):
            tower(m,x,y,0.,w,28.,h,style,True)
        park(m,-46.,-12.,0.,72.,32.,2)
        for i in range(6):
            blockhouse(m,-70.+i*31.,-57.,0.,23.,21.,28.+(i*13)%34,CREAM,DARK,3,TEAL if i%2 else ROAD,0)
    for i in range(5):
        blockhouse(m,-175.+i*39.,95.+5*i,z,32.,28.,32.+i*7.,CREAM if i%2 else STONE,DARK,2,ROAD if i%2 else TEAL,0)
    park(m,116.,107.,z,69.,36.,2)
    for x,y in [(154.,78.),(169.,53.),(179.,20.)]:
        blockhouse(m,x,y,z,23.,25.,31.+(x%19),CREAM,DARK,2,TEAL,0)
    m.land(loop(-156.,-44.,36.,31.,17),z,2.,LIME,ROAD)
    ring(m,TEAL,-156.,-44.,z,25.,35.,11.,-136.,157.,16,5.,.82)
    m.pad(SUN,-154.,-51.,z+2.16,15.,15.,45.)
    for i in range(4):
        cottage(m,-164.+i*32.,-116.,z,24.,24.,21.+i*2.,CREAM,TEAL if i%2 else ROAD,detail=False)
    for i in range(3):
        m.block(STONE,122.,-92.+i*15.,6.,58.,9.,6.)
    # Small quayside cold store and park fill the low end of the peninsula.
    shed(m,59.,-111.,z,62.,43.,20.,3,CREAM,TEAL)
    park(m,1.,-114.,z,42.,37.,2)
    freighter(m,171.,-49.,6.,81.,.37)
    return m.finish()


def contains(ring,x,y):
    return sum(1 for a,b in zip(ring,ring[1:]+ring[:1]) if
               (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0])%2!=0

def boston_land():
    # All land polygons use one common east/north transform. No invented coastline.
    path=ROOT/'art/boston-land.json'
    data=json.loads(path.read_text(encoding='utf8'))
    span=420.
    unit_scale=span/max(np.ptp(np.concatenate(data['rings_m']),axis=0))
    m=City('BostonLand',span)
    rings=[(np.asarray(r)*unit_scale).tolist()for r in data['rings_m']]
    anchors={k:np.asarray(v)*unit_scale for k,v in data['anchors_m'].items()}
    z=7.
    for q in rings:m.land(q,0.,z,TEAL,SUN,ROAD)
    terrain={k:len(p)for k,(p,uv,n)in m.tris()}
    def inside_box(i,x,y,w,d):
        x,y=float(x),float(y)
        return all(contains(rings[i],x+u*w*.5,y+v*d*.5)
                   for u in (-1.,0.,1.)for v in (-1.,0.,1.))
    # Exaggerate the vertical scale of the illustrative skyline to make it
    # legible while attached to the collector. The land projection stays exact.
    cx,cy=anchors['downtown']
    for x,y,w,d,h,style in ((0.,0.,6.9,7.8,57.,0),(6.4,-8.4,5.6,6.5,38.,1),
                            (-7.9,3.8,6.7,6.6,32.,3),(-16.,-15.,7.,7.,47.,1),
                            (-25.,-20.,7.,6.,30.,3),(5.8,7.1,6.6,5.7,29.,3)):
        assert inside_box(0,cx+x,cy+y,w,d),(x,y)
        tower(m,cx+x,cy+y,z,w,d,h,style,True)
    x,y=anchors['common']
    assert inside_box(0,x,y,9.,7.)
    m.block(LIME,x,y,z,9.,7.,.71)
    m.pad(CREAM,x,y,z+.78,10.,.64,29.)
    m.pad(CREAM,x,y,z+.77,9.9,.64,-29.)
    # Two cross-river links. Test that each deck actually lands on both banks.
    for x,y,length,w,a,stays,ia,ib in [(-44.6,81.,19.,3.7,90.,True,0,3),(-21.,93.,21.,3.4,0.,False,3,1)]:
        for s,i in zip(SIDES,(ia,ib)):
            assert contains(rings[i],x+s*length*.5*cos(radians(a)),y+s*length*.5*sin(radians(a)))
        bridge(m,x,y,z,length,w,a,stays)
    # Miniature waterfront, runway and garden belts. The individual buildings
    # and green spaces are authored landmarks, not surveyed building footprints.
    for x,y,angle,w,d in [(15.,80.,-9.,24.,4.3),(15.,80.,61.,24.,4.7)]:
        runway(m,x,y,z+.092+(angle>0)*.16,w,d,angle,False)
    # Draw the streets first. Keep secondary buildings and garden strips off
    # these lanes, including the smaller southern streets at the edge of town.
    routes=[((-163.,-91.),(-144.,-81.),(-104.,-49.),(-88.,-24.),(-80.,13.),(-56.,35.),(-39.,53.)),
            ((-86.,-95.),(-66.,-76.),(-41.,-25.),(-37.,26.),(-40.,47.),(-39.,53.)),
            ((-144.,-81.),(-151.,-48.),(-110.,-44.),(-73.,-37.),(-55.,-38.),(-41.,-25.)),
            ((-119.,-17.),(-106.,7.),(-86.,29.),(-56.,35.)),
            ((-151.,-48.),(-119.,-17.),(-88.,-24.),(-53.,-2.),(-37.,26.)),
            ((-141.,-121.),(-122.,-91.),(-104.,-49.),(-66.,-76.)),
            ((-135.,60.),(-156.,54.),(-178.,39.)),
            ((-44.6,88.),(-44.6,93.),(-30.,93.)),
            ((-12.,93.),(-3.,83.),(8.,82.)),
            ((-14.,8.),(-37.,26.),(-56.,35.),(-80.,13.))]
    roads=[]
    for j,route in enumerate(routes):
        ri=3 if j==7 else 1 if j==8 else 0
        for a,b in zip(route,route[1:]):
            if any(not inside_box(ri,*p,1.68,1.68)for p in np.linspace(a,b,12)):continue
            if (a,b) in roads or (b,a)in roads:continue
            roads.append((a,b))
            m.pad(ROAD,(a[0]+b[0])*.5,(a[1]+b[1])*.5,z+.093+.022*j,
                  math.dist(a,b)+.87,1.62,degrees(atan2(b[1]-a[1],b[0]-a[0])))
    def blocked(x,y,w,d):
        # Parametric 2D line against an expanded rectangle.
        for a,b in roads:
            t0,t1=0.,1.
            for i,(center,width) in enumerate(((x,w),(y,d))):
                v=b[i]-a[i]
                if abs(v)<1.e-8:
                    if abs(a[i]-center)>width*.5+1.:t0=2.
                    continue
                ta,tb=((center+r*(width*.5+1.)-a[i])/v for r in SIDES)
                t0=max(t0,min(ta,tb))
                t1=min(t1,max(ta,tb))
            if t0<=t1:return True
        return False
    clearances=[]
    def room(r,x,y,w,d):
        return (not blocked(x,y,w,d) and inside_box(r,x,y,w,d) and
                all(abs(x-p)>(w+u)*.5+.34 or abs(y-q)>(d+v)*.5+.34 for p,q,u,v in clearances))
    parks=[(-99.,-3.,21.,9.),(-82.,-57.,16.,10.),(-143.,-67.,14.,14.),
           (-66.,17.,15.,10.),(-56.,-24.,17.,17.),(-129.,-104.,10.,12.),
           (-160.,42.,15.,10.),(-48.,26.,13.,8.),(-174.,-65.,21.,16.),
           (-101.,-91.,12.,12.),(-123.,-62.,13.,8.)]
    gardens=0
    for x,y,w,d in parks:
        spot=next(((x+u,y+v)for u,v in [(0.,0.),(2.,3.),(-4.,3.),(1.,-4.),(-2.,-7.)]
                   if room(0,x+u,y+v,w,d)),None)
        if not spot:continue
        x,y=spot
        clearances.append((x,y,w,d))
        m.land(chamfer(x,y,w,d,min(w,d)*.29),z,.65,LIME,LIME)
        m.pad(CREAM,x,y,z+.74,w*.87,.59)
        m.pad(CREAM,x,y,z+.78,.54,d*.88)
        for sign in SIDES:m.pole(TEAL,x+sign*w*.235,y+sign*d*.21,z+.65,1.67,3.95,4,.28)
        gardens+=1
    clusters=[(0,-83.,34.,3,3),(0,-29.,22.,2,2),(0,-59.,4.,3,2),(0,-111.,-21.,2,2),
              (0,-99.,-54.,2,2),(0,-142.,53.,2,2),(1,-4.,94.,2,2),(3,-48.,96.,2,2),
              (0,-39.,-52.,2,2),(0,-123.,-81.,3,2),(0,-138.,-34.,2,2),(0,-29.,-1.,2,2),
              (0,-158.,-102.,2,2),(0,-150.,-10.,2,2),(0,-79.,-13.,2,2),(0,-112.,-99.,2,2),
              (0,-72.,-45.,2,2),(2,-121.,-132.,2,2),(1,24.,112.,2,2)]
    rng=random.Random(7129)
    buildings=0
    for r,x,y,nx,ny in clusters:
        for i in range(nx):
            for j in range(ny):
                w,d=rng.uniform(5.,8.),rng.uniform(4.1,7.)
                u,v=x+(i-(nx-1)*.5)*9.1,y+(j-(ny-1)*.5)*8.4
                spot=next(((u+v1,v+v2) for v1,v2 in ((0.,0.),(-2.,2.),(2.,3.),(0.,-3.),(-4.,-4.),(4.,-4.))
                           if room(r,u+v1,v+v2,w,d)),None)
                if not spot:continue
                u,v=spot
                clearances.append((u,v,w,d))
                h=rng.uniform(4.2,13.5)*(1.42 if y>0. else .85)
                k=rng.choice([CREAM,CREAM,TEAL,ROAD,STONE])
                m.block(k,u,v,z,w,d,h)
                if h>9.:
                    for s in SIDES:m.panel(DARK,u,v+s*(d*.5+.07),z+h*.61,w*.72,h*.27,s)
                buildings+=1
    m.info.update(
        source='art/boston-land.json',source_sha256=sha(path),credit=data.get('credit'),
        crs=data.get('crs'),orientation='Local X east, Y north, Z up',
        annotations='Buildings, streets, bridges and parks are illustrative. Heights are exaggerated.',
        diameter_m=data['diameter_m'],gate_m=data['gate_m'],
        captured_exteriors=len(rings),captured_boundary_vertices=sum(map(len,rings)),
        terrain_triangles_by_material=terrain,metres_per_model_unit=1./unit_scale,
        local_ground_z=z,small_buildings=buildings,small_parks=gardens,
        land_area_m2=sum(abs(poly_area(q))for q in data['rings_m']))
    return m.finish()

GENERATORS={
    'RowHouses':row_houses,'CityBlock':city_block,'RailYard':railway,'Ballpark':ballpark,
    'HarborPier':harbor,'OldTown':oldtown,'Waterfront':waterfront,'Downtown':downtown,
    'Peninsula':peninsula,'Borough':borough,'MetroCore':metro_core,'BostonLand':boston_land,
}


def make(render=False):
    import districts_qa as qa
    report=dict(verification='Offline serialized Fallout 4 NIF checks. Identity NiNode and BSTriShape transforms. No collision, animation, controllers, or extra data.',
                units='Game units. XY centered on bounds, bottom Z zero. UV scale is measured in model units per texture cycle.',
                materials='Shared ScrapRoll BGSM and DDS in build/Data. All model geometry generated locally.',
                models={})
    import street_tiles, terrain_tiles
    generators={**GENERATORS,**street_tiles.GENERATORS,**terrain_tiles.GENERATORS}
    assert len(generators)==len(GENERATORS)+len(street_tiles.GENERATORS)+len(terrain_tiles.GENERATORS)
    for name,generate in generators.items():
        m=generate()
        assert name==m.name
        put(MESH/(name+'.nif'),m.compile())
        report['models'][name]=qa.inspect(m)
    save(QA/'districts.json',report)
    if render:qa.render(report)
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--render',action='store_true',help='Create two oblique inspection sheets and the north-up Boston view.')
    args=parser.parse_args()
    make(args.render)
