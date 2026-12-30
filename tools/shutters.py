"""Original Scaleform transitions. Pure SWF vectors, no embedded code, fonts or images."""
import math
from pathlib import Path
from struct import pack, unpack_from

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/"build/Arcade/Interface"
LENGTH=48
OUT_FRAME=7201
TAIL=1800
FPS=60
INK=0x081119
AMBER=0xff8828
GOLD=0xffc05b
CREAM=0xfff4d8
TEAL=0x2eb4aa
BASE=(640,389)

def bits(n,v):
    assert n>=0 and -(1<<(max(n-1,0)))<=v<1<<n
    return format(v & ((1<<n)-1),'0'+str(n)+'b') if n else ''

def binary(s):
    return int(s+'0'*(-len(s)%8),2).to_bytes((len(s)+7)//8,'big')

def width(*v):
    return max(max(abs(i).bit_length()+1 for i in v),2)

def rect(*values):
    values=[round(20*p) for p in values]
    n=width(*values)
    return binary(bits(5,n)+''.join(bits(n,v)for v in values))

def matrix(x,y,s=1.,ang=0.,vertical=None):
    # Apply impact squash in stage space, independently of the spin.
    sy=s if vertical is None else vertical
    a,c=[round(f*65536*s) for f in (math.cos(ang),math.sin(ang))]
    d,b=[round(f*65536*sy) for f in (math.cos(ang),math.sin(ang))]
    m=width(a,d)
    q=width(b,c)
    tx,ty=round(20*x),round(20*y)
    n=width(tx,ty)
    return binary('1'+bits(5,m)+bits(m,a)+bits(m,d)+'1'+bits(5,q)+bits(q,b)+bits(q,-c)+
                  bits(5,n)+bits(n,tx)+bits(n,ty))

def tag(k,data=b''):
    n=len(data)
    return pack('<H',k*64+min(n,63))+(pack('<I',n) if n>=63 else b'')+data

def u(v):
    return pack('<H',v)

def shape(i,color,paths,alpha=255):
    # DefineShape3. All rings share the same fill and alternate winding.
    pts=[p for row in paths for p in row]
    xx,yy=zip(*pts)
    b=u(i)+rect(min(xx),max(xx),min(yy),max(yy))+b'\1\0'+color.to_bytes(3,'big')+bytes([alpha,0,0x10])
    stream=''
    for path in paths:
        q=[(round(x*20),round(y*20)) for x,y in path]
        x,y=q[0]
        n=width(x,y)
        stream+='000101'+bits(5,n)+bits(n,x)+bits(n,y)+'1'
        for nx,ny in q[1:]+[q[0]]:
            dx,dy=nx-x,ny-y
            if dx or dy:
                size=width(dx,dy)
                assert size<=17
                stream+='11'+bits(4,size-2)+'1'+bits(size,dx)+bits(size,dy)
            x,y=nx,ny
    return tag(32,b+binary(stream+'000000'))

def box(x,y,w,h):
    return [(x,y),(x+w,y),(x+w,y+h),(x,y+h)]

def disk(x,y,r,n=60):
    return [(x+r*math.cos(i*math.tau/n),y+r*math.sin(i*math.tau/n))for i in range(n)]

def add(i,depth,x=0.,y=0.,size=1.,angle=0.,vertical=None):
    return tag(26,b'\x06'+u(depth)+u(i)+matrix(x,y,size,angle,vertical))

def off(depth):
    return tag(28,u(depth))

def sprite(i,stack):
    body=b''.join(add(a,j+1)for j,a in enumerate(stack))
    return tag(39,u(i)+u(1)+body+tag(1)+tag(0))

def curve(t):
    t=min(max(t,0.),1.)
    return t*t*(3-2*t)

def art():
    # Everything in a disk is parented to the same sprite, so the symbols
    # rotate by travelled distance divided by radius, including the last turn.
    out=[shape(1,INK,[box(-1480,-850,2960,1700)]),
         shape(2,INK,[box(-2180,-63,2180,126)]),
         shape(3,AMBER,[disk(0,0,55)]),shape(4,TEAL,[disk(0,0,55)]),
         shape(5,CREAM,[disk(0,0,45),disk(0,0,41)[::-1]]),
         shape(6,CREAM,[disk(0,0,9,24)]),
         shape(7,GOLD,[disk(0,0,13,32)]),shape(8,TEAL,[disk(0,0,5,18)])]
    # A tower, a lighthouse, a bridge, a bottle, a spanner and a compass.
    icons=[
        [(-23,24),(-23,-6),(-13,-6),(-13,-20),(-5,-20),(-5,-30),(5,-30),(5,-20),(14,-20),(14,4),(23,4),(23,24)],
        [(-23,26),(-23,20),(-14,20),(-9,-7),(-15,-7),(-15,-14),(-10,-14),(-10,-22),(-16,-22),(0,-33),(16,-22),(10,-22),(10,-14),(15,-14),(15,-7),(9,-7),(14,20),(23,20),(23,26)],
        [(-31,9),(-21,-2),(-21,-20),(-14,-20),(-14,-12),(0,0),(14,-12),(14,-20),(21,-20),(21,-2),(31,9),(31,15),(22,15),(22,24),(12,24),(12,15),(-12,15),(-12,24),(-22,24),(-22,15),(-31,15)],
        [(-14,26),(-15,16),(-12,7),(-16,-6),(-8,-17),(-7,-26),(-9,-26),(-9,-31),(9,-31),(9,-26),(7,-26),(8,-17),(16,-6),(12,7),(15,16),(14,26),(10,31),(-10,31)],
        [(-29,18),(-4,-6),(-6,-18),(4,-28),(14,-28),(5,-18),(13,-10),(24,-21),(24,-7),(15,2),(4,2),(-19,27),(-27,26)],
        [(0,-32),(8,-8),(32,0),(8,8),(0,32),(-8,8),(-32,0),(-8,-8)]]
    for i,poly in enumerate(icons):
        out+=[shape(10+i,CREAM,[poly]),sprite(20+i,[3+(i%2),5,10+i])]
    return b''.join(out)

# Transit art. Each pickup is a small, self-contained sticker with an ink
# shadow, screen-print keyline and highlights that travel with its silhouette.
NAVY=0x102436
PETROL=0x174b5c
MINT=0x88f1da
AQUA=0x36c9c0
CHROME=0xafd4d9
SLATE=0x4e8497
PINK=0xff90ad
RUBY=0xe8454f
RED_SHADE=0x982e45
SUN=0xffd258
OCHRE=0xcd6731
BLUE=0x28639b
CAP,BOTTLE,TIN,PLUNGER,WRENCH,RADIO,ROCKET,LUNCH,SEA_CAP=range(30,39)

def ellipse(x,y,w,h,n=22):
    return [(x+w*math.cos(i*math.tau/n),y+h*math.sin(i*math.tau/n))for i in range(n)]

def rounded(x,y,w,h,r):
    # Corners of an axis-aligned rounded rectangle, in screen coordinates.
    r=min(r,w*.49,h*.49)
    return [(cx+r*math.cos(a),cy+r*math.sin(a))
            for j,(cx,cy) in enumerate(((x+w-r,y+h-r),(x+r,y+h-r),(x+r,y+r),(x+w-r,y+r)))
            for a in ((j+i/4)*math.pi*.5 for i in range(5))]

def stroke(a,b,r):
    angle=math.atan2(b[1]-a[1],b[0]-a[0])
    return [(x+r*math.cos(t),y+r*math.sin(t)) for k,(x,y) in enumerate((b,a))
            for t in (angle+math.pi*(k-.5+j/6)for j in range(7))]

def flash(x,y,r):
    return [(x+r*u,y+r*v)for u,v in ((0,-1.17),(.23,-.22),(.85,0),(.23,.21),
                                        (0,1.17),(-.22,.22),(-.85,0),(-.23,-.22))]

def outline(points,pad):
    # Offset each edge in its outward normal direction. A miter limit keeps
    # the pointed fins and the scalloped cap teeth from developing spikes.
    edges=[]
    for i,(x,y) in enumerate(points):
        a,b=points[i-1]
        n=math.hypot(y-b,x-a)
        edges.append(((y-b)/n,(a-x)/n))
    if sum(points[i-1][0]*p[1]-points[i-1][1]*p[0] for i,p in enumerate(points))<0:
        pad=-pad
    path=[]
    for i,(x,y) in enumerate(points):
        a,b=edges[i]
        c,d=edges[(i+1)%len(points)]
        s=pad/max(.55,1+a*c+b*d)
        path.append((x+(a+c)*s,y+(b+d)*s))
    return path

class Sticker:
    def __init__(self,key):
        self.key=key
        self.layers=[]
        self.symbols=[]

    def paint(self,tone,*paths,alpha=255):
        key=self.key*64+len(self.layers)
        assert len(self.layers)<64
        self.layers.append(shape(key,tone,paths,alpha))
        self.symbols.append(key)

    def body(self,tone,poly):
        self.paint(INK,[(x+3,y+4)for x,y in outline(poly,5.1)],alpha=164)
        self.paint(CREAM,outline(poly,4.5))
        self.paint(NAVY,outline(poly,2.1))
        self.paint(tone,poly)

    def emit(self):
        return b''.join(self.layers)+sprite(self.key,self.symbols)

def bottle_cap(m,cold):
    border,face,light=(PETROL,TEAL,MINT)if cold else(RED_SHADE,RUBY,PINK)
    ridges=[(r*math.cos(a),r*math.sin(a))for j in range(14)
            for a,r in [((j+t)*math.tau/14,r)for t,r in ((.02,34),(.27,39),(.72,39))]]
    m.body(border,ridges)
    m.paint(face,[(x,y-1.8)for x,y in ridges])
    m.paint(light,*[stroke((32*math.cos(a),32*math.sin(a)),(36*math.cos(a),36*math.sin(a)),1.5)
                    for a in ((j+.48)*math.tau/14 for j in range(14))])
    m.paint(border,disk(0,0,31,34))
    m.paint(CREAM,disk(0,-1,29,34))
    m.paint(face,disk(0,-1,26,34))
    m.paint(light,stroke((-17,-14),(-10,-19),1.7),disk(-5,-21,1.6,8))
    m.paint(border,[(-1,-16),(11,-16),(3,-2),(13,-2),(-7,22),(-2,6),(-13,6)])
    m.paint(SUN if cold else CREAM,[(-2,-19),(10,-19),(2,-5),(12,-5),(-8,19),(-3,3),(-14,3)])
    m.paint(CREAM,flash(17,-8,4.8),flash(-16,11,3.2))

def soda(m):
    m.body(RED_SHADE,[(-10,-50),(10,-50),(11,-45),(9,-41),(11,-28),(19,-18),
                      (21,-11),(20,-3),(17,10),(21,29),(20,42),(16,48),(-16,48),
                      (-20,42),(-21,29),(-17,10),(-20,-3),(-21,-11),(-19,-18),
                      (-11,-28),(-9,-41),(-11,-45)])
    m.paint(RUBY,[(-7,-41),(7,-41),(10,-25),(16,-15),(17,-10),(14,10),(17,32),
                  (15,42),(-14,42),(-18,34),(-14,12),(-18,-11),(-15,-19),(-9,-26)])
    m.paint(PINK,[(-8,-38),(-2,-38),(-5,-25),(-14,-10),(-15,-17),(-9,-28)],
            stroke((-13,26),(-14,34),2.2),stroke((-12,38),(-9,39),1.5))
    m.paint(CREAM,[(-20,-6),(-10,-4),(4,-6),(20,-10),(17,7),(19,17),(4,21),(-18,22),
                   (-17,10)],stroke((-12,-21),(-9,-25),1.8))
    m.paint(RUBY,disk(0,7,10.9,22))
    m.paint(CREAM,flash(0,7,8))
    m.paint(NAVY,rounded(-13,-53,26,11,3),rounded(-10,-37,20,3,1.4))
    m.paint(SUN,rounded(-11,-51,22,6.6,2))
    m.paint(OCHRE,*[box(x,-49,2.3,4.4)for x in (-8,-3,2,7)])
    m.paint(MINT,stroke((9,37),(13,34),1.46),disk(11,27,1.56,9))

def tin_can(m):
    m.body(SLATE,[(-29,-33),(-20,-37),(10,-38),(28,-35),(30,-30),(28,-19),
                  (23,-13),(28,-7),(28,25),(30,30),(26,35),(6,38),(-22,36),
                  (-30,31),(-28,26),(-28,11),(-23,4),(-28,-6)])
    m.paint(CHROME,[(-27,-30),(17,-29),(18,33),(-20,33),(-26,28),(-25,11),(-20,4),
                    (-26,-8)])
    m.paint(RED_SHADE,[(-27,-20),(27,-20),(22,-13),(27,-7),(27,21),(-27,21),(-27,11),
                       (-22,4),(-27,-6)])
    m.paint(AMBER,[(-26,-20),(18,-19),(18,21),(-27,20),(-27,11),(-22,4),(-27,-6)])
    m.paint(SUN,[(-26,-18),(18,-16),(18,-10),(-26,-12)],box(-26,14,44,4))
    m.paint(NAVY,ellipse(0,-29,29.6,9.7),stroke((-26,29),(26,29),2.8))
    m.paint(CHROME,ellipse(0,-30,27.7,8),stroke((-27,28),(26,28),1.62))
    m.paint(SLATE,ellipse(0,-30,22.5,5.1))
    m.paint(INK,ellipse(9,-30,7,3.8))
    m.paint(CREAM,ellipse(-6,-30,7,3.2),stroke((-23,26),(-12,26),1.38),
            stroke((-19,-14),(-21,-7),1.9))
    m.paint(PETROL,ellipse(-2,2,15,11.1))
    m.paint(MINT,ellipse(-4,2,7.4,4.7),[(1,2),(8,-3),(8,7)])
    m.paint(NAVY,disk(-7,1,1.32,8))
    m.paint(CREAM,[(-26,13),(-18,5),(-21,12)],[(23,-14),(12,-5),(23,-9)])

def plunger(m):
    m.body(OCHRE,[(-5,-49),(5,-49),(8,-46),(8,-40),(5,-36),(5,12),(13,12),
                  (16,19),(25,23),(29,32),(32,34),(32,41),(27,45),(-27,45),
                  (-32,41),(-32,34),(-29,32),(-25,23),(-16,19),(-13,12),(-5,12),
                  (-5,-36),(-8,-40),(-8,-46)])
    m.paint(GOLD,rounded(-6,-47,12,9,3),box(-4,-38,5.2,50))
    m.paint(MINT,[(-6,-28),(5,-31),(5,-20),(-6,-16)])
    m.paint(PETROL,[(-6,-24),(5,-27),(5,-25),(-6,-22)])
    m.paint(NAVY,rounded(-14,9,28,12,4),rounded(-31,31,62,14,5))
    m.paint(RED_SHADE,[(-27,35),(-24,24),(-12,17),(-12,12),(12,12),(12,17),
                       (24,24),(27,35)])
    m.paint(RUBY,[(-27,33),(-23,24),(-14,18),(8,18),(16,23),(20,33)],
            rounded(-30,34,60,7.5,3))
    m.paint(PINK,stroke((-23,37),(-7,37),1.7),stroke((-17,27),(-11,22),2.7),
            stroke((-7,14),(5,14),1.6))
    m.paint(CREAM,disk(-7,21,2,8),stroke((-4,-44),(1,-44),1.6))

def wrench(m):
    m.body(SLATE,[(-18,-34),(-8,-44),(-4,-44),(-4,-30),(6,-25),(13,-32),(13,-45),
                  (21,-39),(25,-30),(24,-19),(14,-9),(8,-8),(6,25),(12,32),
                  (12,40),(7,47),(-6,47),(-13,41),(-13,32),(-7,24),(-7,-9),
                  (-16,-17),(-20,-26)])
    m.paint(CHROME,[(-17,-33),(-7,-42),(-7,-29),(5,-22),(16,-30),(16,-40),
                    (21,-31),(19,-21),(11,-12),(4,-12),(3,28),(9,33),(8,41),
                    (-7,44),(-12,37),(-5,26),(-4,-10),(-14,-19),(-17,-26)])
    m.paint(CREAM,stroke((-14,-26),(-9,-18),1.86),stroke((13,-16),(18,-24),1.54))
    m.paint(PETROL,rounded(-4,-6,8.4,28,3),disk(-.4,36.5,7.8,10))
    m.paint(SUN,stroke((-1.6,-2),(-1.6,17),1.63))
    m.paint(MINT,disk(-.4,36.5,4.7,10))
    m.paint(AMBER,[(-8,0),(7,-4),(7,4),(-8,8)], [(-8,12),(7,8),(7,12),(-8,16)])
    m.paint(PINK,flash(-12,-32,3.4))

def radio(m):
    for tone,w in ((CREAM,4.8),(NAVY,3.1),(CHROME,1.4)):
        m.paint(tone,stroke((-20,-43),(-2,-16),w),stroke((16,-47),(-2,-16),w))
    m.paint(CREAM,disk(-20,-43,6.3,12),disk(16,-47,6.3,12),
            rounded(-32,24,19,15,3),rounded(14,24,19,15,3))
    m.paint(NAVY,disk(-20,-43,4.7,12),disk(16,-47,4.7,12),
            rounded(-30,25,15,12,3),rounded(16,25,15,12,3))
    m.paint(PINK,disk(-20,-43,3.15,12),disk(16,-47,3.15,12))
    m.body(PETROL,rounded(-42,-24,84,55,11))
    m.paint(AQUA,rounded(-42,-24,80,51,10))
    m.paint(MINT,rounded(-40,-23,74,5,2))
    m.paint(NAVY,rounded(-36,-17,52,39,8))
    m.paint(PETROL,rounded(-33,-14,46,33,7))
    m.paint(MINT,[(-30,4),(-24,4),(-19,-6),(-14,9),(-10,2),(-5,2),(-1,-8),
                  (5,3),(10,3),(10,6),(3,6),(-1,-1),(-4,5),(-9,5),(-14,15),
                  (-19,1),(-22,7),(-30,7)])
    m.paint(CREAM,stroke((-25,-10),(-17,-10),1.5),flash(6,-9,3))
    m.paint(NAVY,disk(27,-9,7.9,14),*[rounded(20,4+i*5.2,13.7,2.61,1.2)for i in range(4)])
    m.paint(GOLD,disk(27,-9,5.8,14))
    m.paint(PINK,stroke((27,-9),(30,-12),1.52))
    m.paint(CREAM,disk(22,24,1.52,8),disk(29,24,1.52,8))

def rocket(m):
    m.body(RED_SHADE,[(0,-53),(9,-45),(17,-32),(21,-16),(21,4),(31,17),(34,36),
                      (19,29),(13,25),(10,32),(7,36),(9,44),(0,56),(-6,44),
                      (-9,48),(-11,35),(-14,25),(-21,31),(-34,36),(-31,17),
                      (-21,4),(-21,-16),(-17,-32),(-9,-45)])
    m.paint(RUBY,[(-32,33),(-29,17),(-17,4),(-13,23)],[(18,3),(29,18),(31,32),(11,22)])
    m.paint(AMBER,[(-9,29),(10,29),(6,38),(8,43),(0,54),(-5,41),(-9,46)])
    m.paint(SUN,[(-6,31),(6,31),(4,41),(0,46),(-2,39),(-6,41)])
    m.paint(SLATE,[(-21,0),(-20,-21),(-16,-32),(15,-32),(21,-16),(20,5),(14,26),
                   (-14,26)])
    m.paint(CREAM,[(-21,0),(-20,-20),(-16,-31),(7,-31),(12,-18),(13,1),(7,23),
                   (-14,23)])
    m.paint(RUBY,[(-17,-27),(-13,-37),(0,-52),(11,-41),(17,-28),(4,-24),(-6,-24)])
    m.paint(PINK,stroke((-8,-36),(-3,-42),1.94),stroke((-27,19),(-29,26),1.65))
    m.paint(NAVY,disk(0,-6,14,22),rounded(-14,23,28,8,3))
    m.paint(SUN,disk(0,-6,11.6,20))
    m.paint(PETROL,disk(0,-6,8.9,19))
    m.paint(MINT,stroke((-4,-7),(0,-11),2.3),disk(3,-10,1.4,9))
    m.paint(RUBY,[(-18,12),(18,12),(16,18),(-16,18)])
    m.paint(CHROME,rounded(-11,24,22,3,1.4))

def lunchbox(m):
    m.body(BLUE,[(-39,-22),(-20,-22),(-20,-33),(-14,-40),(14,-40),(20,-33),
                 (20,-22),(39,-22),(44,-15),(44,28),(38,35),(-38,35),(-44,28),
                 (-44,-15)])
    m.paint(NAVY,rounded(-15,-34,30,17,4))
    m.paint(CREAM,rounded(-12,-32,24,11,3))
    m.paint(OCHRE,rounded(-43,-16,86,50,7))
    m.paint(SUN,rounded(-42,-16,79,45,6))
    m.paint(NAVY,rounded(-43,-22,86,20,6))
    m.paint(BLUE,rounded(-41,-20,82,15,4))
    m.paint(AQUA,rounded(-39,-19,75,4.6,2))
    m.paint(PETROL,rounded(-17,2,34,22,9))
    m.paint(CREAM,flash(-3,13,7.3),disk(7,8,2.4,10),disk(7,17,1.8,9))
    for x in (-31,20):
        m.paint(NAVY,rounded(x,-13,11.5,20,3))
        m.paint(CHROME,rounded(x+1.8,-11,7.9,15.5,2))
        m.paint(CREAM,box(x+2,-9,7.2,3.3))
    m.paint(CREAM,stroke((-36,22),(-31,25),1.2),stroke((26,19),(31,14),1.52))
    m.paint(OCHRE,stroke((21,19),(25,15),1.44),disk(-31,13,1.68,8))

def transit_art():
    # Only the streaming indicator and opaque plate are shared with the iris.
    data=[shape(1,INK,[box(-1480,-850,2960,1700)]),
          shape(3,AMBER,[disk(0,0,55)]),shape(6,CREAM,[disk(0,0,9,24)]),
          shape(8,TEAL,[disk(0,0,5,18)])]
    for key,draw in ((CAP,lambda p:bottle_cap(p,False)),(BOTTLE,soda),(TIN,tin_can),
                     (PLUNGER,plunger),(WRENCH,wrench),(RADIO,radio),(ROCKET,rocket),
                     (LUNCH,lunchbox),(SEA_CAP,lambda p:bottle_cap(p,True))):
        sticker=Sticker(key)
        draw(sticker)
        data.append(sticker.emit())
    for i,tone in enumerate((CREAM,PINK,MINT,SUN)):
        data.append(shape(50+i,tone,[flash(0,0,10)]))
        data.append(shape(54+i,tone,[stroke((-22,0),(0,0),1.8)]))
    data.extend([shape(58,NAVY,[ellipse(0,0,35,6)],138),
                 shape(59,MINT,[stroke((-26,0),(0,0),1.58),stroke((-16,7),(-4,7),1.25)],212)])
    return b''.join(data)

# The tip of the wipe spends most of its time in the 16:9 picture. It travels
# farther in the first and last few frames for centered ultra-wide displays.
def front(t):
    u=2*t-1
    return 640+914*u+1070*u**9

def swell(t,y):
    return (82*math.sin(y*.0105-t*4.22+.53)+
            36*math.sin(y*.0231+t*4.31)+17*math.cos(y*.044-t*6.4))

def transit_frame(i,opening,definitions):
    if i==0:
        return [(1,*BASE)] if opening else []
    if i==LENGTH-1:
        return [] if opening else [(1,*BASE)]
    t=i/(LENGTH-1)
    center=front(t)
    sign=-1 if opening else 1
    # Each layer is one solid sheet with a continuous wavy edge. In particular
    # the ink fill does not depend on how far adjacent sprites bounce apart.
    fixed=2200 if opening else -920
    key=100+((LENGTH if opening else 0)+i)*5
    levels=(-480,-260,-125,*range(-80,817,14),880,1035,1248)
    samples=[(center+swell(t,y),y)for y in levels]
    result=[]
    for j,(tone,delta)in enumerate(((CREAM,19),(AMBER,14),(PETROL,1),(TEAL,-27),(INK,-34))):
        edge=[(max(-900,min(2180,x+sign*delta)),y)for x,y in samples]
        path=[(fixed,samples[0][1])]+edge+[(fixed,samples[-1][1])]
        definitions.append(shape(key+j,tone,[path]))
        result.append((key+j,0.,0.))
    heroes=(PLUNGER,RADIO,BOTTLE,WRENCH,LUNCH,ROCKET,TIN,SEA_CAP)
    seconds=(SEA_CAP,WRENCH,TIN,CAP,PLUNGER,BOTTLE,RADIO,LUNCH)
    phase=(.58,.14,.66,.94,.37,.77,.21,.46)
    sizes=(.75,.94,.92,.98,.90,.83,.99,.74)
    shadows=[]
    toys=[]
    flares=[]
    for lane in range(8):
        h=lane-1
        mid=60+120*h+(-28 if lane==0 else 28 if lane==7 else 0)
        r=(lane+3*int(opening))%8
        seed=phase[r]
        wave=center+swell(t,mid)
        spacing=117+29*seed
        # Small bottle caps run ahead in alternate lanes on the return pass.
        group=[(seconds[r],-spacing,.48+seed*.20,1),(heroes[r],9,sizes[r],0)]
        if lane in ((1,3,4,6) if opening else (2,3,5,6)):
            group.insert(0,(CAP if r%2 else SEA_CAP,120+22*seed,.44+.12*seed,2))
        for sid,dx,size,which in group:
            period=14.7+seed*5.2-which*1.87
            phase_at=i/period+seed+which*.386+opening*.145
            p=phase_at%1.
            age=min(p,1-p)*period
            impact=max(0.,1.-age/1.54)**2
            lift=max(0.,1.-abs(age-2.2)/1.45)
            arc=4*p*(1-p)
            jump=(27+17*seed)*(1+which*.25)
            x=wave+sign*dx+15*math.sin(phase_at*math.pi+which)+(which-1)*7
            y=mid+19+8*math.cos(8*seed+which)-jump*arc+which*3
            angle=seed*math.tau+which*2.34+opening*1.17
            angle+=i*(.195+.089*seed+.055*which)+.25*math.sin(phase_at*math.tau)
            if sid in (CAP,SEA_CAP):
                angle+=i*.143
            sx=size*(1.+.205*impact-.065*lift)
            sy=size*(1.-.19*impact+.083*lift)
            if x<-935 or x>2215:
                continue
            ground=mid+19+8*math.cos(8*seed+which)+which*3+size*40
            shadows.append((58,x+4,ground,size*(1.04-.39*arc)))
            toys.append((sid,x,y+6*size*impact,sx,angle,sy))
            if which==0:
                # Motion ticks and a small burst spread at each impact.
                streak=1.15+.48*math.cos(p*math.tau)
                shadows.append((59,x-51,y+9,streak,.042*math.cos(phase_at*math.pi)))
                if age<2.53:
                    for side in (-1,1):
                        flares.append((50+(lane+which)%4,x+side*(34+age*6),
                                       ground-4-age*3,.6*(1-age/2.6),side*age*.45))
        for j in range(3):
            k=lane*3+j
            cycle=(i*(.057+.004*(k%4))+seed*1.29+j*.34)%1.
            tx=wave+sign*(-205+j*146)+26*math.sin(.31*i+k*2.7)
            ty=mid-21+31*math.cos(k*5.7+.26*i)+17*j
            scale=(.48+.65*(k%5)/4)*math.sin(math.pi*cycle)
            if -913<tx<2193 and scale>.06:
                flares.append((50+(k+2*int(opening))%4,tx,ty,scale,cycle*1.47))
                if j==0:
                    flares.append((54+k%4,tx-21,ty+12,scale*1.44,-.19*math.cos(k)))
    return result+shadows+toys+flares

def radius(t):
    # Ease into a short hold on the player and large ball before the last beat.
    return 174.+1160.*(1.-curve(t/.70)) - 174.*curve((t-.81)/.19)

def movie(rolling):
    definitions=[transit_art() if rolling else art()]
    frames=[]
    prev=0
    def exposure(items):
        nonlocal prev
        frames.append(b''.join(off(j+1) for j in range(prev))+
                      b''.join(add(k,j+1,*args) for j,(k,*args) in enumerate(items))+tag(1))
        prev=len(items)
    def shutter(i,opening=False):
        if not rolling:
            j=LENGTH-1-i if opening else i
            rad=radius(j/(LENGTH-1))
            if rad<1.0:
                exposure([(1,*BASE)])
                return
            key=100+3*j
            if not opening:
                cuts=[disk(0,0,rad*f,100) for f in (1.,.97,.925)]
                definitions.extend([shape(key,INK,[box(-1480,-850,2960,1700),cuts[0][::-1]]),
                                    shape(key+1,INK,[cuts[0],cuts[1][::-1]],175),
                                    shape(key+2,INK,[cuts[1],cuts[2][::-1]],65)])
            exposure([(key,*BASE),(key+1,*BASE),(key+2,*BASE)])
            return
        exposure(transit_frame(i,opening,definitions))
    for i in range(LENGTH):shutter(i)
    while len(frames)<OUT_FRAME-1:
        # A little orange ball keeps moving while a world is streaming.
        v=len(frames)-LENGTH
        angle=math.tau*v/66
        cx,cy=640,376
        glow=curve(v/10)
        a=glow*(1+.065*math.sin(2*angle))
        exposure([(1,*BASE),(3,cx,cy,.28*a),(6,cx-5*a,cy-6*a,.34*a),
                  (8,cx+math.cos(angle)*27*glow,cy+math.sin(angle)*27*glow,.76*glow)])
    for i in range(LENGTH):shutter(i,True)
    exposure([])
    # In the event of a lost parent or interrupted transition the movie will
    # always clear itself before the game is asked to close the menu.
    frames.append(tag(1)*TAIL)
    count=OUT_FRAME+LENGTH+TAIL
    frame_header=rect(0,1280,0,720)+pack('<HH',FPS*256,count)
    body=frame_header+tag(69,pack('<I',8))+tag(9,b'\0\0\0')+b''.join(definitions)+b''.join(frames)+tag(0)
    result=b'FWS\x0f'+pack('<I',8+len(body))+body
    verify(result)
    return result

def verify(data):
    assert data.startswith(b'FWS\x0f') and unpack_from('<I',data,4)[0]==len(data)
    p=8+len(rect(0,1280,0,720))
    rate,count=unpack_from('<HH',data,p)
    assert rate==FPS*256 and count==OUT_FRAME+LENGTH+TAIL
    p+=4
    frames=0
    active=set()
    shapes=set()
    while p<len(data):
        head=unpack_from('<H',data,p)[0]
        p+=2
        code,n=head>>6,head&63
        if n==63:
            n=unpack_from('<I',data,p)[0]
            p+=4
        assert code in (0,1,9,26,28,32,39,69) and p+n<=len(data)
        if code in (32,39):
            shape_id=unpack_from('<H',data,p)[0]
            assert shape_id not in shapes
            shapes.add(shape_id)
        elif code==26:
            depth,sid=unpack_from('<HH',data,p+1)
            assert sid in shapes and depth not in active
            active.add(depth)
        elif code==28:
            active.remove(unpack_from('<H',data,p)[0])
        elif code==1:
            frames+=1
            if frames>=OUT_FRAME+LENGTH:assert not active
        elif code==0:
            assert p==len(data)
        p+=n
    assert frames==count and not active

def files():
    return {'Interface/ScrapRollIris.swf':movie(False),'Interface/ScrapRollTransit.swf':movie(True)}

if __name__=='__main__':
    DIR.mkdir(exist_ok=True,parents=True)
    for path,data in files().items():
        file=ROOT/'build/Arcade'/path
        assert file.resolve().parent==DIR.resolve() and not file.is_symlink()
        file.write_bytes(data)
        print(file.name,len(data),OUT_FRAME,"opening")
