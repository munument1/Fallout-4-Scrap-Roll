"""Small, original Commonwealth silhouettes for a rolling shell.

Coordinates are in physical metres. Each family has its own building sizes
and street widths. The final transform only mirrors and centers the patch.
"""
from math import cos, sin, tau
from random import Random

import numpy as np

from harbor_materials import TILES


# Visible bays and floors on a full atlas tile. Keep the sill at the bottom
# when cropping a short wall. Roof and road patches have no baked windows.
_BAYS = {
    "Brick": (4,4), "Tan": (4,4), "Factory": (4,4), "Stone": (4,4),
    "Fluted": (4,4), "Glass": (8,6), "Smoked": (6,5), "Mill": (3,3),
    "Ruin": (3,3), "Port": (2,4),
}
_SKY = ("Glass","Stone","Fluted","Smoked")
_OLD = ("Mill","Brick","Factory","Tan")
_QUAD = ((0,1),(1,1),(1,0),(0,0))


def _rect(x,y,w,d):
    return [(x-w/2,y-d/2),(x+w/2,y-d/2),(x+w/2,y+d/2),(x-w/2,y+d/2)]


def _at(ring,z):
    return [(x,y,z) for x,y in ring]


class _Mesh:
    def __init__(self, seed):
        self.rng = Random(seed*173+3917)
        self.alt = seed>=6
        self.rows = []

    def face(self, tile, points, uv=None):
        if uv is None:
            u,v = zip(*[(p[0],-p[1]) for p in points])
            x,y = min(u),min(v)
            w,h = max(u)-x,max(v)-y
            uv = [((a-x)/w,(b-y)/h) for a,b in zip(u,v)]
        col,row = TILES[tile]
        tx = [((col+.028+.944*s)/8.,(row+.028+.944*t)/4.) for s,t in uv]
        for i in range(2,len(points)):
            self.rows.append(((points[0],points[i-1],points[i]),
                              (tx[0],tx[i-1],tx[i])))

    def wall(self, tile, a,b,c,d):
        uv = _QUAD
        if tile in _BAYS:
            bays,floors = _BAYS[tile]
            width = ((a[0]-b[0])**2+(a[1]-b[1])**2)**.5
            height = .5*(c[2]+d[2]-a[2]-b[2])
            du = min(1.,max(1,round(width/2.9))/bays)
            dv = min(1.,max(1,round(height/3.25))/floors)
            uv = [(s*du,1.-dv+t*dv) for s,t in uv]
        self.face(tile,(a,b,c,d),uv)

    def skirt(self, tile, low, high):
        for i in range(len(low)):
            mat = tile if isinstance(tile,str) else tile[i-1]
            self.wall(mat,low[i-1],low[i],high[i],high[i-1])

    def box(self, mat, x,y,w,d,z,h, roof="Roof", *, taper=1., under=False):
        # Foundations that terminate on a roof or street need no buried face.
        foot = _at(_rect(x,y,w,d),z)
        cap = _at(_rect(x,y,w*taper,d*taper),z+h)
        self.skirt(mat,foot,cap)
        if roof:
            self.face(roof,cap)
        if under or z==0:
            self.face("Steel",foot[::-1])

    def roof(self, mat, x,y,w,d,z,h, end="Wood", along=False):
        """Pair of pitched planes and two gables. Rotate the ridge for a row house."""
        p = _at(_rect(x,y,w,d),z)
        if along:
            p = p[1:]+p[:1]
            a,b = (x+w*.5,y,z+h),(x-w*.5,y,z+h)
        else:
            a,b = (x,y-d*.5,z+h),(x,y+d*.5,z+h)
        for i,u,v in ((0,a,b),(2,b,a)):
            self.face(end,(p[i],p[i+1],u),((0.,1.),(1.,1.),(.5,0.)))
            self.face(mat,(p[i+1],p[(i+2)%4],v,u),_QUAD)

    def stack(self, x,y,z,rings,coats, *, n=5, cap="Slate", angle=.28):
        """Turn a profile of (height,radius) pairs into flues, tanks and spires."""
        dirs = [(cos(angle+tau*i/n),sin(angle+tau*i/n)) for i in range(n)]
        previous = None
        for j,(height,r) in enumerate(rings):
            if not r:
                for i in range(n):
                    self.face(coats[j-1],(previous[i-1],previous[i],(x,y,z+height)),
                              ((0,1),(1,1),(.5,0)))
                return
            ring = [(x+r*c,y+r*s,z+height) for c,s in dirs]
            if previous is not None:
                self.skirt(coats[j-1],previous,ring)
            previous = ring
        self.face(cap,previous)

    def beam(self, mat, a,b, width):
        """Square-section steel member with closed ends."""
        a,b = np.asarray(a,float),np.asarray(b,float)
        axis = b-a
        axis /= np.linalg.norm(axis)
        u = np.cross(axis,(0.,0.,1.) if abs(axis[2])<.92 else (0.,1.,0.))
        u *= .5*width/np.linalg.norm(u)
        v = np.cross(axis,u)
        q = np.array((-u-v,u-v,u+v,-u+v))
        self.skirt(mat,q+a,q+b)
        self.face(mat,(q+a)[::-1],_QUAD)
        self.face(mat,q+b,_QUAD)

    def slab(self,w,d,h,soil="Paving"):
        """A sheared foundation. The top retains a useful rectangular core."""
        r = self.rng.uniform
        rim = [(-r(.33,.43),-.5),(r(.28,.44),-.5),(.5,-r(.33,.42)),(.5,r(.27,.43)),
               (r(.31,.43),.5),(-r(.25,.40),.5),(-.5,r(.30,.43)),(-.5,-r(.23,.41))]
        high = [(x*w,y*d,h) for x,y in rim]
        low = [(x*w*.84+.026*w,y*d*.86-.021*d,0.) for x,y in rim]
        self.skirt(("Rock","Dirt","Rock","Slate","Rock","Dirt","Rock","Rock"),low,high)
        self.face(soil,high)
        self.face("Slate",low[::-1])

    def strip(self, mat, a,b,width,z):
        x,y = b[0]-a[0],b[1]-a[1]
        k = .5*width/(x*x+y*y)**.5
        u,v = -y*k,x*k
        self.face(mat,[(a[0]-u,a[1]-v,z),(b[0]-u,b[1]-v,z),
                       (b[0]+u,b[1]+v,z),(a[0]+u,a[1]+v,z)],_QUAD)

    def entrance(self, mat, x,y,z,w,h):
        self.wall(mat,(x-w/2,y,z),(x+w/2,y,z),(x+w/2,y,z+h),(x-w/2,y,z+h))

    def arrays(self):
        p,uv = map(lambda a:np.asarray(a,dtype=np.float64),zip(*self.rows))
        if self.alt:
            p[:,:,0] *= -1.
            p,uv = p[:,::-1].copy(),uv[:,::-1].copy()
        lo,hi = p.min((0,1)),p.max((0,1))
        p -= ((hi[0]+lo[0])*.5,(hi[1]+lo[1])*.5,lo[2])
        return p,uv


def _flue(m,x,y,z,h,r):
    m.stack(x,y,z,[(0.,r),(.68*h,.73*r),(.83*h,.70*r),(h,.64*r)],
            ("Rust","White","Vermilion"),cap="Roof")


def _saws(m,x,y,w,d,z,h,teeth=3):
    m.box("Factory",x,y,w,d,z,h,None)
    for i in range(teeth):
        a = x-w/2+i*w/teeth
        b = a+w/teeth
        c = y-d/2
        e = y+d/2
        u,v = z+h,z+h+min(w/teeth*.46,h*.65)
        m.face("Steel",[(a,c,u),(b,c,v),(b,e,v),(a,e,u)],_QUAD)
        m.wall("Glass",(b,c,u),(b,e,u),(b,e,v),(b,c,v))
        m.face("Rust",[(a,c,u),(b,c,u),(b,c,v)],((0,1),(1,1),(1,0)))
        m.face("Concrete",[(b,e,u),(a,e,u),(b,e,v)],((1,1),(0,1),(1,0)))


def _porch(m,x,y,z,w,h,paint):
    m.box("Stone",x,y-.78,w+.2,1.64,z,.28,"Concrete")
    m.entrance("Roof",x,y-.04,z+.28,1.45,h-.3)
    for sx in (-1,1):
        m.box("White",x+sx*(w*.5-.22),y-1.23,.27,.32,z+.28,h-.28,"White")
    m.box("White",x,y-.81,w+.4,1.94,z+h-.03,.32,paint,under=True)
    m.roof(paint,x,y-.81,w+.4,1.94,z+h+.29,.91,"White")


def _chapel(m,x,y,z,w,d,h):
    m.box("Tan" if m.alt else "Brick",x,y,w,d,z,h,None)
    m.roof("Slate",x,y,w,d,z+h,w*.35,"White")
    front = y-d*.5
    mast = .31*w
    ty = front-.38*mast
    m.box("Stone",x,ty,mast,mast,z+.03,h*1.52-.03,"White")
    m.box("Ruin",x,ty,.83*mast,.83*mast,z+h*1.52,h*.36,"Steel")
    m.stack(x,ty,z+h*1.88,[(0.,mast*.54),(h*(.71 if m.alt else 1.15),0.)],
            ("Patina" if not m.alt else "Red",),n=4,angle=tau/8)
    m.entrance("Wood",x,ty-.5*mast-.035,z,.48*mast,h*.53)


def _houses(m,k):
    """Each footprint is one small site with its own roofline and street front."""
    z = .42
    w = m.rng.uniform(12.2,16.8)
    if k==0:
        # Shingled cottage, offset porch and rear kitchen wing.
        depth = 9.1
        h = 5.8 if m.alt else 3.35
        m.box("Concrete",0,0,w,depth,0.,z,"Paving")
        m.box("Tan" if m.alt else "Mill",0,0,w-.22,depth-.22,z,h,None)
        m.roof("Slate" if m.alt else "Red",0,0,w-.22,depth-.22,z+h,3.15,"Wood",True)
        _porch(m,-w*.18,-(depth-.22)*.5,z,w*.34,2.43,"Patina")
        m.box("Rust",w*.29,1.07,1.15,1.12,z+h+1.4,3.16,"Roof")
        m.box("White",w*.29,1.07,1.36,1.3,z+h+4.52,.26,"Slate",under=True)
        m.box("Wood",w*.23,5.67,w*.39,2.64,.08,2.87,None)
        m.roof("Steel",w*.23,5.67,w*.39,2.64,2.95,1.52)
    elif k==1:
        # Two staggered brownstones, one with a projecting three-storey bay.
        for j,sign in enumerate((-1,1)):
            x,y = sign*w*.25,sign*.79
            h = 8.6+j*(3.2 if m.alt else 1.45)
            m.box("Brick" if j else "Stone",x,y,w*.49,11.,0,h,"Slate")
            m.box("White",x,y,w*.497,11.39,h-.14,.51,"Roof",under=True)
            m.box("Red" if j else "Rust",x+1.1,y+3.2,1.09,1.4,h+.37,1.92)
            m.entrance("Green",x-1.51,y-5.54,0,1.44,2.63)
            m.box("Concrete",x-1.51,y-6.04,1.96,1.27,.03,.35,"Paving")
        m.box("Fluted",w*.25+1.12,-5.04,2.99,1.23,1.18,7.37,"Patina",under=True)
        m.box("Green",-w*.25,-6.92,w*.41,1.59,2.75,.52,"Patina",under=True)
    elif k==2:
        # Firehouse with two red engine bays and a high hose-drying tower.
        m.box("Brick",0,0,w,11.,0.,7.44)
        m.box("White",0,0,w+.48,11.52,7.37,.62,"Slate",under=True)
        for side in (-1,1):
            x = side*.226*w
            m.entrance("Concrete",x,-5.52,.01,w*.414,4.72)
            m.entrance("Red",x,-5.56,.02,w*.35,4.22)
            m.entrance("Port",x,-5.62,2.84,w*.30,.71)
        m.box("White",0,-5.71,w*.91,.63,4.58,.42,"Red",under=True)
        tx = w*.28
        m.box("Stone",tx,2.72,3.25,3.39,7.92,4.53,"Steel")
        m.box("Smoked",tx,2.72,2.91,3.11,12.45,1.48,"Green")
        m.roof("Patina" if m.alt else "Vermilion",tx,2.72,2.91,3.11,13.93,1.42,"White")
    elif k==3:
        _saws(m,0,1.,w,9.,0.,4.63,3 if m.alt else 2)
        m.box("Tan",-w*.21,-4.64,5.71,2.93,.07,3.21,"Green")
        m.entrance("Steel",w*.19,-3.55,0.,w*.31,3.7)
        _flue(m,w*.34,6.48,.0,13.7 if m.alt else 11.2,1.12)
        m.box("Amber",-w*.21,-6.33,6.1,.74,2.42,.29,"Mint",under=True)
    elif k==4:
        # Streamlined roadside cafe with ribbon windows and a tall enamel fin.
        m.box("Steel",0,0,w,8.,0.,1.09,"White")
        m.box("Port",0,0,w-.09,7.94,1.09,2.07,"White")
        m.box("Vermilion" if m.alt else "Patina",0,0,w+.65,8.61,3.12,.69,"Mint",under=True)
        m.box("Steel",-w*.13,.52,w*.54,4.44,3.81,.94,"White")
        m.box("Red",w*.27,-2.56,.69,3.89,2.69,4.71,"Amber",taper=.62)
        m.box("Green",-w*.23,-4.71,3.36,1.86,.025,2.68,"Steel")
        m.box("White",-w*.23,-5.05,4.45,3.36,2.66,.32,"Red",under=True)
        m.entrance("Smoked",-w*.23,-5.68,0.,1.96,2.27)
        m.stack(w*.17,1.27,3.79,[(0.,.71),(2.14,.54)],("Steel",))
    else:
        _chapel(m,0.,1.4,0.,w,13.45,5.54 if m.alt else 6.11)
        m.box("Rock",0.,-9.41,.43*w,1.42,0.,.52,"Concrete")
        m.box("Mill",-w*.49,3.41,4.26,6.,.05,3.44,None)
        m.roof("Slate",-w*.49,3.41,4.26,6.,3.49,1.55,"Wood")


def _street(m,a,b,w,z):
    m.strip("Asphalt",a,b,w,z+.025)
    m.strip("Amber",a,b,max(.32,w*.047),z+.055)


def _tower(m,x,y,w,d,z,h,coat,trim):
    """A setback tower with a contrasting mechanical penthouse."""
    m.box(coat,x,y,w,d,z,h*.58,"Concrete")
    m.box(trim,x,y,w*.82,d*.82,z+h*.58,h*.32,"Steel")
    m.box("White" if m.alt else "Patina",x-w*.07,y+d*.05,w*.48,d*.61,
          z+h*.90,h*.10,"Slate",taper=.78)


def _blocks(m,k):
    w = m.rng.uniform(57.,74.)
    d = m.rng.uniform(44.,55.)
    z = m.rng.uniform(2.9,4.1)
    m.slab(w,d,z,("Paving","Concrete","Shoal","Dirt","Scrub","Paving")[k])
    if k!=2:
        _street(m,(-.42*w,-11.),(.40*w,-13.),8.,z)
    if k==0:
        for i,x in enumerate((-18.,-6.,6.,18.)):
            y = 2.5+(.97,-.46,1.82,.48)[i]
            h = (10.1,17.4,12.5,8.7)[i]+m.rng.uniform(-1,2)
            m.box(_OLD[(i+int(m.alt))%4],x,y,11.78,15.9,z,h,
                  None if i in (0,3) else "Roof")
            if i in (0,3):
                m.roof("Patina" if i else "Red",x,y,11.78,15.9,z+h,3.5,"White",True)
            else:
                m.box("Steel",x-1.5,y+4.,3.2,2.3,z+h,2.36,"Rust")
            m.box(("Red","Patina","Green","White")[i],x,y-8.65,10.3,1.79,
                  z+3.03,.78,"Mint",under=True)
    elif k==1:
        _tower(m,-6.,5.,18.4,19.8,z,44.2 if m.alt else 37.3,
               "Brick" if m.alt else "Stone","Fluted")
        m.box("Glass",11.,4.,14.4,19.,z,16.5,"Slate")
        m.box("Tan",10.,-5.,16.8,4.02,z,5.4,"Patina")
        m.stack(10.,5.,z+16.5,[(0.,1.83),(2.25,1.53),(2.49,2.58),(6.1,2.46),
                               (7.02,0.)],("Steel","Rust","Wood","Patina"),n=5)
        m.box("Mill",-19.,3.,7.3,14.6,z,9.3,"Steel")
    elif k==2:
        # A short iron through truss with masonry abutments across a canal.
        for s in (-1,1):
            m.box("Rock",s*.39*w,0,.21*w,d*.67,z,4.3,"Concrete")
            m.box("Brick",s*.39*w,10.,10.,7.,z+4.3,8.6,"Slate")
        q = w*.32
        m.box("Steel",0,-3.,q*2,10.,z+4.19,1.33,"Asphalt",under=True)
        m.strip("White",(-q,-3.),(q,-3.),.44,z+5.56)
        for s in (-1,1):
            y = -3.+s*4.45
            xh = q*(.36 if m.alt else .16)
            t = z+(13.8 if m.alt else 15.3)
            p = [(-q,y,z+5.42),(-xh,y,t),(xh,y,t),(q,y,z+5.42)]
            for i,(a,b) in enumerate(zip(p,p[1:])):
                m.beam("Red" if m.alt else "Patina",a,b,1.4 if i==1 else 1.18)
            m.box("Rust",0.,y,.92,.97,z+5.52,t-z-5.44,"Steel")
    elif k==3:
        _saws(m,-6.3,4.,28.,18.,z,9.27,4 if m.alt else 3)
        _flue(m,12.7,10.,z,38.6 if m.alt else 29.35,2.88)
        m.box("Mill",15.,-1.6,13.,10.,z,7.5,"Rust")
        for side in (-1,1):
            m.stack(15.+side*2.94,-1.5,z+7.5,[(0.,2.55),(4.23,2.55),(5.37,0.)],
                    ("White","Steel"),n=6)
        m.box("Red",-14.,-5.67,10.,2.55,z+4.3,.8,"Steel",under=True)
    elif k==4:
        _chapel(m,-10.,6.4,z,15.,19.,10.7)
        m.box("Tan",10.9,4.,15.64,17.32,z,11.2,None)
        m.roof("Red",10.9,4.,15.64,17.32,z+11.2,3.9,"Wood",True)
        m.box("Brick",20.,6.,3.73,8.83,z,7.83,"Slate")
        for i,(x,y) in enumerate(((-21.,-1.),(2.,10.),(20.,-4.))):
            m.stack(x,y,z,[(0.,.77),(3.,.56),(4.27,2.92),(9.8+i,0.)],
                    ("Wood","Scrub","Green"),n=4)
    else:
        # Bombed office wing with a surviving lift shaft and a slipped cornice.
        m.box("Smoked" if m.alt else "Ruin",-7.,4.,18.8,18.,z,17.7,"Concrete")
        m.box("Ruin",-10.,6.,12.3,12.1,z+17.7,10.7,"Rust",taper=.89)
        m.box("Concrete",-3.,4.7,4.6,5.2,z+17.7,18.4,"Steel")
        m.beam("Rust",(-4.9,5.8,z+34.),(-10.,1.,z+24.),1.53)
        m.box("Factory",10.8,4.9,15.9,18.5,z,10.65,"Roof")
        m.box("White",11.1,-4.63,17.2,3.16,z+4.,.64,"Red",under=True)
        m.stack(12.,2.,z+10.65,[(0.,2.01),(2.77,1.89),(5.28,1.63)],
                ("Steel","Rust"),n=5)


def _crane(m,x,y,z):
    m.box("Amber",x,y,8.,10.,z,24.,"Rust",taper=.59)
    m.box("Smoked",x,y-1.55,9.,8.,z+23.8,5.34,"White",under=True)
    m.beam("Amber",(x,y+9.,z+26.),(x,y-31.,z+43.),3.45)
    m.box("Red",x,y+8.,6.,6.,z+22.5,5.72,"Steel",under=True)
    m.beam("Steel",(x,y,z+29.),(x,y+2.1,z+39.),1.98)
    m.beam("Rust",(x,y+2.,z+38.6),(x,y-19.,z+37.),1.25)


def _districts(m,k):
    w,d = m.rng.uniform(202.,274.),m.rng.uniform(158.,204.)
    z = m.rng.uniform(10.,15.)
    m.slab(w,d,z,("Paving","Water","Dirt","Scrub","Concrete","Rock")[k])
    if k==1:
        # A working quay. Two wharves reach out past the anchored crane.
        m.box("Rock",0,.16*d,.74*w,.49*d,z,5.3,"Concrete")
        for i,x in enumerate((-36.,35.)):
            length = 48.+i*13.
            m.box("Wood",x,-.085*d-length*.5+.54,28.,length,z,5.26,"Paving")
        _crane(m,35.,-26.,z+5.26)
        _saws(m,-25.,.17*d,55.,38.,z+5.3,13.7)
        m.box("Mill",34.,.13*d,28.,29.,z+5.3,20.,"Slate")
        m.box("Vermilion",-36.,-33.,19.,25.,z+5.26,7.2,"Steel")
        return
    _street(m,(-.47*w,0.),(.47*w,0.),16.,z)
    _street(m,(-6.,-.48*d),(8.,.48*d),13.,z+.1)
    if k==0:
        _tower(m,-34.,27.,35.,31.,z,121. if m.alt else 108.,"Glass","Smoked")
        _tower(m,34.,-29.,33.,32.,z,74. if m.alt else 87.,"Stone","Fluted")
        for i,(x,y) in enumerate(((-69.,24.),(37.,29.),(68.,28.),(-30.,-29.),(-63.,-30.))):
            m.box(_SKY[i%4],x,y,27.,31.,z,m.rng.uniform(23.,48.),"Roof")
        m.box("Patina",-38.,29.,4.,4.,z+(121. if m.alt else 108.),18.,"Gold",taper=.12)
    elif k==2:
        for i,x in enumerate((-51.,-22.)):
            _flue(m,x,29.,z,77.+24.*i,5.47)
        _saws(m,48.,29.,53.,33.,z,14.3,4)
        for i,x in enumerate((-58.,-27.,38.)):
            m.stack(x,-32.,z,[(0.,14.),(18.+5.*i,14.),(23.+5.*i,0.)],
                    ("White" if i!=1 else "Steel","Red" if i==1 else "Concrete"),n=6)
        m.box("Mill",67.,-27.,25.,26.,z,21.6,"Patina")
    elif k==3:
        # Copper cupola over a pair of long stone galleries.
        m.box("Stone",-42.,24.,64.,23.,z,16.2,"Roof")
        m.box("Fluted",-42.,31.,28.,40.,z,24.2,"White")
        m.stack(-42.,31.,z+24.2,[(0.,11.),(8.,11.),(16.,7.),(20.,2.4),(27.,0.)],
                ("Stone","Patina","Patina","Gold"),n=7)
        m.box("Brick",38.,26.,38.,25.,z,24.5,None)
        m.roof("Red",38.,26.,38.,25.,z+24.5,8.8,"Tan",True)
        m.strip("Sand",(-65.,-52.),(67.,-48.),5.,z+.24)
        for i,x in enumerate((-67.,-41.,-22.,20.,47.,68.)):
            m.stack(x,-27.-(i%2)*4.,z,[(0.,4.7),(8.,7.),(15.+i,0.)],
                    ("Scrub","Green"),n=4)
    elif k==4:
        # Elevated motorway emerges from a low freight yard.
        for x in (-.31*w,-.11*w,.14*w,.35*w):
            m.box("Concrete",x,-22.,5.7,9.,z,13.2,None,taper=1.43)
        m.box("Concrete",0,-22.,w*.87,19.,z+13.2,3.6,"Asphalt",under=True)
        m.strip("White",(-.435*w,-22.),(.435*w,-22.),.81,z+16.86)
        for y in (-31.,-13.):
            m.box("Steel",0.,y,.87*w,.93,z+16.8,1.4,"White")
        _saws(m,-43.,28.,57.,32.,z,13.)
        m.box("Factory",32.,28.,30.,30.,z,23.4,"Roof")
        _flue(m,59.,22.,z,47.,4.77)
    else:
        _tower(m,35.,30.,30.,31.,z,63.,"Brick","Tan")
        m.stack(35.,30.,z+63.,[(0.,6.),(12.,4.),(24.,0.)],
                ("Patina","Gold"),n=4,angle=tau/8)
        for i,(x,y) in enumerate(((-63.,25.),(-28.,28.),(-38.,-30.),(27.,-35.),(63.,-28.))):
            h = m.rng.uniform(13.,29.)
            m.box(_OLD[i%4],x,y,29.,26.,z,h,None if i%2==0 else "Slate")
            if i%2==0:
                m.roof("Slate" if i else "Rust",x,y,29.,26.,z+h,5.7,"Brick",True)
            if i==2:
                m.box("Ruin",-40.,-31.,13.,12.,z+h+1.,18.,"Rust")


def _inlet(m,w,d,z,level,k):
    """Joined cross sections through the headlands, low channel and torn banks."""
    shape = (
        ((-.06,.29),(.02,.21),(.12,.25),(.07,.21)),
        ((-.08,.32),(.07,.24),(.10,.20),(.01,.25)),
        ((.07,.26),(.13,.22),(.04,.18),(-.04,.25)),
        ((-.09,.32),(.05,.27),(.09,.20),(.10,.18)),
        ((.08,.19),(.04,.23),(.06,.19),(.03,.28)),
        ((.04,.24),(.13,.23),(.09,.22),(-.03,.31)),
    )[k]
    sections = []
    for i,(u,v) in enumerate(shape):
        y = d*(-.5,-.14,.19,.5)[i]
        left = -.50 if i==1 else -m.rng.uniform(.402,.497)
        right = .50 if i==2 else m.rng.uniform(.404,.49)
        sections.append([(x*w,y,t) for x,t in ((left,z),(u,z),(u,level),
                                                (v,level),(v,z),(right,z))])
    for i,(a,b) in enumerate(zip(sections,sections[1:])):
        ground = "Paving" if k!=3 and i==1 else ("Scrub","Dirt","Paving")[(k+i)%3]
        water = "Shoal" if (k+i)%4==0 else "Water"
        mats = (ground,"Sand",water,"Rock","Scrub" if i!=2 else "Dirt")
        for j,mat in enumerate(mats):
            m.face(mat,(a[j],a[j+1],b[j+1],b[j]),_QUAD)
        for p,q in ((a[-1],b[-1]),(b[0],a[0])):
            m.wall("Rock",(*p[:2],0.),(*q[:2],0.),q,p)
        m.face("Slate",[(p[0],p[1],0.) for p in (a[0],b[0],b[-1],a[-1])])
    for row in (sections[0],sections[-1][::-1]):
        for j in (0,2,4):
            p,q = row[j:j+2]
            m.wall("Shoal" if j==2 else "Dirt",(*p[:2],0.),(*q[:2],0.),q,p)


def _ridge(m,x,y,z,rx,ry,h,*,low=False):
    """Asymmetric rocky shoulders with a two-peak crest."""
    foot,shoulder = [],[]
    for i in range(6):
        a = (i+m.rng.uniform(-.07,.07))*tau/6.
        dx,dy = cos(a)*rx,sin(a)*ry
        foot.append((x+dx,y+dy,z))
        shoulder.append((x+.65*dx,y+.68*dy,z+h*m.rng.uniform(.31,.57)))
    if low:
        shoulder = foot
    else:
        m.skirt(("Scrub","Scrub","Rock","Dirt","Scrub","Rock"),foot,shoulder)
    l,r = (x-.28*rx,y+.04*ry,z+h),(x+.29*rx,y-.03*ry,z+h*m.rng.uniform(.72,.96))
    for i,p in enumerate(shoulder):
        q = shoulder[(i+1)%6]
        m.face(("Rock","Dirt","Rock","Rock","Scrub","Rock")[i],(p,q,l if 1<=i<=3 else r))
        if i==1:
            m.face("Rock",(p,l,r))
        elif i==4:
            m.face("Sand",(p,r,l))


def _crossing(m,w,z,water,lane,rise):
    # Span the shipping channel with a raised deck. Two pylons descend to water.
    m.box("Steel",.15*w,0.,.35*w,lane,z-.45,5.85,"Asphalt",under=True)
    m.strip("White",(-.025*w,0.),(.325*w,0.),lane*.115,z+5.51)
    for i,x in enumerate((.117*w,.193*w)):
        m.box("Concrete",x,0.,lane*.42,lane*.84,water,z-water+rise,
              "White",taper=.51)
        if i==0:
            m.beam("Amber",(.008*w,0.,z+4.2),(x,0.,z+rise-2.),lane*.195)
        else:
            m.beam("Amber",(x,0.,z+rise-2.),(.29*w,0.,z+4.2),lane*.195)


def _quay(m,k):
    w = m.rng.uniform(724.,1186.)
    d = w*m.rng.uniform(.72,.86)
    z = w*m.rng.uniform(.05,.078)
    level = z-m.rng.uniform(9.,19.)
    _inlet(m,w,d,z,level,k)
    _ridge(m,w*.344,d*.201,z,w*.088,d*.253,m.rng.uniform(91.,156.))
    _street(m,(-.28*w,-.41*d),(-.26*w,.39*d),19.,z)
    if k in (2,4):
        _crossing(m,w,z,level,22.,88. if k==2 else 61.)
    else:
        _street(m,(-.41*w,-.03*d),(.02*w,.09*d),15.,z+.17)
    if k==1:
        _saws(m,-.14*w,.19*d,85.,61.,z,26.,4)
        _flue(m,-.062*w,.19*d,z,122.,9.)
        for i in range(3):
            m.stack(-.18*w+44.*i,-.19*d,z,[(0.,20.),(34.+7.*i,20.),(39.+7.*i,0.)],
                    ("White","Steel" if i%2 else "Rust"),n=5)
    elif k==3:
        _ridge(m,-.18*w,.235*d,z,.196*w,.211*d,189. if m.alt else 151.)
        _ridge(m,-.32*w,-.23*d,z,.112*w,.153*d,124.)
        # Headland beacon with an iron observation deck.
        m.stack(-.085*w,-.124*d,z,[(0.,12.),(34.,7.),(37.,9.5),(44.,9.),(51.,0.)],
                ("White","Steel","Smoked","Red"),n=6)
        m.box("Mill",-.147*w,-.134*d,51.,27.,z,14.8,None)
        m.roof("Red",-.147*w,-.134*d,51.,27.,z+14.8,9.6,"Tan",True)
    else:
        # Buildings keep their lot dimensions even as the headlands change.
        h = (146.,0.,92.,0.,171.,105.)[k]
        _tower(m,-.16*w,.18*d,48.,53.,z,h,_SKY[k%4],_SKY[(k+1)%4])
        for i,(x,y) in enumerate(((-.075,.18),(-.178,-.13),(-.08,-.154),(-.34,.15))):
            m.box(_OLD[(i+k)%4] if k==5 else _SKY[i],x*w,y*d,
                  42.+6.*i,42.+i,z,m.rng.uniform(32.,h*.68),"Steel" if i==1 else "Roof")
        if k==5:
            _ridge(m,-.18*w,-.33*d,z,.153*w,.097*d,112.)
        elif k==0:
            m.box("Ruin",-.16*w,.18*d,12.,13.,z+h,37.,"Patina",taper=.5)


def _fracture(m,k,region):
    """A closed piece of a watershed, from a broken cap down to a torn root.

    Elevations and rip depth are separate. The top has two folded ridges
    divided by a drainage cut. The outer rim, exposed soil, broken basalt
    and underside share vertices, even at the narrowest coves.
    """
    rng = m.rng
    n = 20
    w = (2600.,2870.,3140.,3550.,3890.,4310.)[k] if region else (690.,795.,878.,973.,1070.,1195.)[k]
    w *= rng.uniform(.971,1.029)
    aspect = rng.uniform(.68,.94)
    # Spin the channel relative to the prevailing direction of the fracture.
    a, phase, turn = [rng.uniform(0.,tau) for _ in range(3)]
    wet = k in ((0,2,4,5) if region else (0,1,3,5))
    high = (.131 if region else .167)*rng.uniform(.85,1.22)
    drop = rng.uniform(.239,.314) if region else rng.uniform(.206,.287)
    points = []
    for j in range(n):
        t = tau*(j+rng.uniform(-.21,.21))/n
        r = (.938+.124*cos(3*t+phase)+.073*sin(5*t+turn)+rng.uniform(-.087,.087))
        if j in (k, k+7, (k+14)%n):
            r *= rng.uniform(.63,.83)
        points.append((r*cos(t),r*aspect*sin(t)))
    span = max(x for x,y in points)-min(x for x,y in points)
    # The unit disc is used only for sampling. All dimensions below are
    # relative to the actual width of this piece in the game world.
    points = [(x/span,y/span) for x,y in points]
    shade = ("Scrub","Gold","Scrub","Scrub","Gold","Scrub")[k]
    def vertex(x,y):
        u,v = x*cos(a)+y*sin(a), y*cos(a)-x*sin(a)
        c = u+.071*sin(v*9+phase)+.037*cos(v*13+turn)
        d = abs(c)
        # Two broken ridges, gentler on the valley side than at the scarps.
        ridge = max(0.,1.-abs(d-.224-.059*sin(9*v+turn))*(3.92 if d<.23 else 5.1))
        ledge = max(0.,1.-abs(v-.211+.069*sin(u*8+phase))*4.8)
        flank = .46+.32*cos(v*10+(phase if c>0 else turn))+.22*sin(14*u+turn)
        h = max(ridge*(.45+.72*flank),.49*ledge)
        h += rng.uniform(-.112,.152)+.097*sin(19*v+17*u+turn)
        if wet and d<(.107 if region else .120):
            z = drop
        else:
            z = drop+.032+high*max(.03,h)
        return x,y,z
    rings = [[vertex(0.,0.)]*n]
    for t in (.238,.491,.743,1.):
        ring = []
        for x,y in points:
            s = t if t==1 else t+rng.uniform(-.066,.066)
            ring.append(vertex(x*s,y*s))
        rings.append(ring)
    first = len(m.rows)
    def cap(p,q,r):
        z = [u[2]-drop for u in (p,q,r)]
        if max(z)<.001:
            mat = "Shoal" if not region else "Water"
        elif min(z)<.001:
            mat = "Sand" if sum(z)<.127 else "Rock"
        elif sum(z)>.493 or max(z)-min(z)>.146:
            mat = "Rock"
        elif sum(z)<.174:
            mat = "Scrub" if shade=="Gold" else "Gold"
        else:
            mat = shade
        # All neighbouring patches of one material share a single UV chart.
        m.face(mat,(p,q,r),[(.5+x*.66,.5-y*.66) for x,y,_ in (p,q,r)])
    for i,outer in enumerate(rings[1:]):
        inner = rings[i]
        for j in range(n):
            b,c,d,e = inner[j-1],outer[j-1],outer[j],inner[j]
            if i and (j+i+k)%2:
                cap(b,c,e)
                cap(c,d,e)
            else:
                cap(b,c,d)
                if i:
                    cap(b,d,e)
    # A narrow, ragged overhang divides the upper soil from exposed stone.
    # Each deeper vertex is on the same ray, so neighbouring clefts can
    # share a seam all the way down to the small offset-free root.
    lip,base = [],[]
    for x,y,z in rings[-1]:
        s = rng.uniform(.873,1.054)
        lip.append((s*x,s*y,min(z-.048,drop-rng.uniform(.022,.072))))
        s = rng.uniform(.419,.868)
        base.append((s*x,s*y,drop*rng.uniform(.102,.392)))
    root = (0.,0.,0.)
    for j in range(n):
        m.wall("Dirt" if j%4 else "Sand",lip[j-1],lip[j],rings[-1][j],rings[-1][j-1])
        m.wall("Rock" if (j+k)%5 else "Dirt",base[j-1],base[j],lip[j],lip[j-1])
        m.face("Rock",(base[j],base[j-1],root),((.85,.17),(.11,.21),(.44,.96)))
    for i in range(first,len(m.rows)):
        pts,uv = m.rows[i]
        m.rows[i] = (tuple((x*w,y*w,z*w) for x,y,z in pts),uv)


def _coast(m,k):
    _fracture(m,k,False)


def _region(m,k):
    _fracture(m,k,True)


_BUILDERS = {"houses": _houses, "blocks": _blocks, "districts": _districts,
             "quays": _quay, "coast": _coast, "region": _region}


def make(kind,seed):
    """Return fresh metre-space triangles and HarborTown atlas UVs for one site."""
    if kind not in _BUILDERS:
        raise ValueError(f"Unknown street family {kind!r}")
    if isinstance(seed,bool) or not isinstance(seed,(int,np.integer)) or not 0<=seed<12:
        raise ValueError("Street seed must be an integer from 0 through 11")
    m = _Mesh(int(seed))
    _BUILDERS[kind](m,int(seed)%6)
    return m.arrays()
