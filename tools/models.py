"""Original magnetic salvage toy, flight suit and set pieces. Local +Y is forward, +Z up."""
from kit import *
import random
import sys

SX=axes(Y,Z)
BACK=axes(X,Z)

def merge(a,b,center,scale=1.,mat=I):
    for k,polys in b.parts.items():
        a.parts.setdefault(k,[]).extend((center+scale*p@mat.T,uv,n@mat.T) for p,uv,n in polys)

def flat(m,k,center,dims,mat=I):
    """Six planar faces. For small struts and silhouettes."""
    m.begin()
    for j in range(3):
        u,v,w=[mat[:,i]*dims[i]*.5 for i in ((j+1)%3,(j+2)%3,j)]
        for s in SIDES:
            c=center+w*s
            m.face(k,[c-u-v,c+u-v,c+u+v,c-u+v][::s])

def ell(m,k,c,r,n=20,h=12,M=I,lo=-90.,hi=90.,photo=False,relief=0.,start=0.,sweep=360.):
    """Latitude wrap. The final triangle fan has its own UV vertex per meridian."""
    m.begin()
    r=np.broadcast_to(np.array(r,float),(3,))
    if photo:m.phase=V(0,0)
    c=np.asarray(c)
    us=np.linspace(0,radians(sweep),n+1)
    vs=np.linspace(radians(lo),radians(hi),h+1)
    rings=[]
    for j,v in enumerate(vs):
        ring=[]
        for i,u in enumerate(us):
            a=u+radians(start)
            unit_p=V(cos(a)*cos(v),sin(a)*cos(v),sin(v))
            normal=unit(M@(unit_p/r))
            deform=0.
            if relief:
                deform=relief*cos(v)**2*(sin(a*11+v*4)+cos(v*17-a*6)+sin(a*13+v*16)*.8)/2.8
            p=c+M@(r*unit_p)+normal*deform
            if photo:
                uv=V(u/(2*pi),v/pi-.5)
            else:
                uv=V(u*.5*(r[0]+r[1]),v*r[2])
            ring.append((p,uv,normal))
        rings.append(ring)
    for j in range(h):
        for i in range(n):
            poly=[rings[j][i],rings[j][i+1],rings[j+1][i+1],rings[j+1][i]]
            if not j and lo==-90.:poly.pop(1)
            if j==h-1 and hi==90.:poly.pop()
            pts,uv,nms=zip(*poly)
            m.face(k,pts,uv,nms)

def trim(m,k,c,z,at,outer,inner,thickness,n=24):
    """Annular rolled lip without buried caps."""
    m.begin()
    z=unit(z)
    M=axes(cross(Z if abs(z[2])<.8 else Y,z),cross(z,cross(Z if abs(z[2])<.8 else Y,z)))
    u=np.linspace(0,2*pi,n+1)
    plane=np.stack((np.cos(u),np.sin(u),u*0),axis=-1)@M.T
    b=c+z*at
    l=thickness*.5
    for radius,s in ((outer,1),(inner,-1)):
        for i in range(n):
            j=i+1
            p=b+plane[i]*radius
            q=b+plane[j]*radius
            m.face(k,[p-z*l,q-z*l,q+z*l,p+z*l][::s],
                   [(u[i]*radius,-l),(u[j]*radius,-l),(u[j]*radius,l),(u[i]*radius,l)][::s],
                   (plane[[i,j,j,i]]*s)[::s])
    for s in SIDES:
        for i in range(n):
            j=i+1
            m.face(k,[b+z*(s*l)+plane[a]*r for a,r in [(i,inner),(i,outer),(j,outer),(j,inner)][::s]])

def shell_frame(ang,lat=0.):
    """Local right, up the globe, radial. Angle is longitude about the X pole."""
    return rx(ang)@ry(lat)@rz(90.)

def shell_box(m,k,lon,lat,rad,xyz,roll=0.,bevel=None):
    mat=shell_frame(lon,lat)@rz(roll)
    c=mat[:,2]*rad
    if bevel is None:flat(m,k,c,xyz,mat)
    else:m.box(k,c,xyz,bevel,mat)
    return c,mat

def cap(m,s,stage=0):
    """A turbine cartridge on each pole. Shrink the cartridges as rubble accumulates."""
    ax=s*X
    if stage:
        d=1.-stage*.11
        trim(m,"Steel",X*0,ax,15.13,5.8*d,4.8*d,.87,20)
        m.spindle("Tread",ax*15.47,ax,4.9*d,1.,16,.06)
        m.spindle(("Orange","Enamel","Ivory","Flare")[stage],ax*16.,ax,3.85*d,.9,12,.12)
        m.spindle("Steel",ax*16.6,ax,1.9*d,.56,6,0.)
        return
    trim(m,"Tread",X*0,ax,13.85,8.28,6.76,1.48,32)
    trim(m,"Ivory",X*0,ax,14.61,7.96,6.94,.69,32)
    m.spindle("Enamel",ax*14.74,ax,6.94,1.04,32,.18)
    trim(m,"Steel",X*0,ax,15.40,6.48,5.99,.56,28)
    m.spindle("Tread",ax*15.65,ax,5.94,.72,24,.0)
    for j in range(9):
        M=rx(40*j)@axes(Y,Z)
        flat(m,"Orange",ax*16.07+M[:,0]*4.58,(2.28,1.02,.51),M@rz(s*29.))
    m.spindle("Ivory",ax*16.16,ax,3.33,.83,20,.14)
    m.spindle("Flare",ax*16.71,ax,2.55,.72,12,.14)
    m.spindle("Steel",ax*17.08,ax,1.22,.56,6,0.)
    for j in range(6):
        m.spindle("Steel",ax*14.99+rx(60*j)@Z*7.40,ax,.38,.25,6,0.)

def core():
    m=Model("Core")
    ell(m,"Orange",X*0,15.77,48,23,SX,-61.,61.)
    # A narrow rubber drive belt and two matching ivory coachlines.
    for s in SIDES:
        for k,angle,width,r in [("Ivory",14.,4.9,15.92),("Enamel",20.5,2.5,15.88),
                                ("Ivory",53.,4.4,15.89)]:
            ell(m,k,X*0,r,48,1,SX,s*angle-width*.5,s*angle+width*.5)
        cap(m,s)
    ell(m,"Tread",X*0,15.99,48,4,SX,-11.8,11.8)
    for j in range(18):
        for s in SIDES:
            shell_box(m,"Flare" if j%3==0 else "Ivory",j*20.,5.5*s,16.10,(1.12,3.39,.68),s*26.)
    for j in range(6):
        for s in SIDES:
            a=j*60.+s*9.
            # Two small ribs connect the belt to each magnet.
            for off in (-4.7,4.7):
                shell_box(m,"Enamel",a+off,s*36.8,15.60,(1.12,8.82,1.13),0.,.13)
                for b in (22.6,50.7):
                    u=shell_frame(a+off,s*b)[:,2]
                    m.spindle("Steel",u*16.19,u,.53,.75,6,0.)
    return m

def salvage(stage):
    name=['Salvage','Furniture','District'][stage-1]
    m=Model(name)
    ell(m,name,X*0,15.74,56,28,SX,-90.,90.,True,.33+.11*stage)
    for s in SIDES:cap(m,s,stage)
    # Meridian of metal fasteners conceals the panorama join at +Y.
    for j in range(-3,4):
        shell_box(m,"Steel",-90.,j*19.,15.71,(1.36,5.38,.93))
        a=shell_frame(-90.,j*19.)[:,2]
        m.spindle("Tread",a*16.24,a,.43,.31,6,0.)
    # Fixed tall details are an inexpensive silhouette. They share the shell's draw calls.
    for i in range(13):
        lon=(i*137.51)%360.
        lat=degrees(asin(((i+.5)/13.-.5)*1.69))
        if abs(lon-270.)<20.: lon+=33.
        roll=(71*i+37*stage)%164.-77.
        mat=shell_frame(lon,lat)@rz(roll)
        x,y,z=mat.T
        p=z*15.87
        if stage==1 and i in (3,8):
            # Toaster and an open metal lunch tin, polished around the handles.
            p-=z*.48
            m.box("Steel" if i==3 else "Enamel",p,(4.87,3.47,2.17),.22,mat,.76)
            for a in SIDES:
                flat(m,"Tread",p+z*1.11+y*(.71*a),(3.59,.54,.19),mat)
                if i!=3:
                    flat(m,"Steel",p+x*a*1.51+z*1.24,(.34,1.63,.42),mat)
            if i!=3:flat(m,"Steel",p+z*1.47,(3.14,.39,.33),mat)
            else:flat(m,"Flare",p+x*2.43+z*.22,(.63,.9,.71),mat)
            continue
        if stage==1 and i in (2,7):
            # Two bends of exposed plumbing.
            p-=z*.43
            m.rod("Steel",p-3.24*x,p+2.31*x,.91,10,0.)
            m.rod("Steel",p+1.65*x+y*.36,p+x*1.65-y*2.71,.84,10,0.)
            m.spindle("Enamel" if i==7 else "Flare",p-1.33*x,x,1.21,.83,10,0.)
            m.spindle("Steel",p+1.65*x-y*2.57,y,1.14,.62,10,0.)
            m.spindle("Tread",p+1.65*x-y*2.91,y,.73,.11,10,0.)
            continue
        if stage==1 and i in (10,12):
            # A stamped ring gear and a short sheave.
            trim(m,"Steel",p-z*.11,z,0.,2.39,1.21,1.27,12)
            for a in range(8):
                q=mat@rz(a*45.)
                flat(m,"Steel" if i==10 else "Tread",p+q[:,0]*2.36,(.82,.71,.99),q)
            continue
        if stage==2 and i in (3,8,10):
            # Old receiver with a rounded picture tube, two controls and side vents.
            p-=z*.49
            m.box("Steel" if i==3 else "Ivory",p,(6.21,4.48,2.06),.25,mat,.59)
            m.box("Tread",p-x*.77+z*1.02,(3.86,3.56,.73),.13,mat,.71)
            for j in SIDES:
                m.spindle("Enamel",p+x*2.12+y*j*.71+z*1.19,z,.46,.49,8,0.)
                flat(m,"Steel",p-x*2.92+y*j*.63+z*.93,(.23,.76,.32),mat)
            continue
        if stage==2 and i in (5,7,12):
            # A torn-off seat and overturned little table.
            p-=z*.35
            m.box("Enamel" if i!=7 else "Steel",p,(5.11,4.27,1.52),.21,mat)
            for s in SIDES:
                for a in SIDES:
                    flat(m,"Steel",p+x*s*2.+y*a*1.57+z*.99,(.45,.48,1.26),mat@ry(9.*s))
            if i!=12:flat(m,"Ivory",p+y*1.67+z*1.39,(4.36,.46,.51),mat)
            continue
        if stage==3 and i in (3,8,10):
            # A torn roof ventilator housing with an exposed turbine.
            p-=z*.46
            flat(m,"Asphalt",p,(5.31,5.08,1.45),mat)
            m.spindle("Steel",p+z*.71,z,2.27,.54,12,0.)
            m.spindle("Tread",p+z*.97,z,1.92,.38,12,0.)
            for angle in range(0,180,36):
                flat(m,"Steel",p+z*1.17,(3.59,.28,.32),mat@rz(angle))
            m.spindle("Flare",p+z*1.39,z,.64,.34,8,0.)
            continue
        if stage==3 and i in (5,7,12):
            # Small facade fragments, each broken across a different row of windows.
            p-=z*.61
            flat(m,"Steel",p,(6.18,4.82,1.97),mat)
            for a in SIDES:
                for j in (-1,0,1):
                    if (i+j+int(a))%5:
                        flat(m,"Tread",p+z*1.03+y*a*1.06+x*1.91*j,(1.34,1.38,.39),mat)
            flat(m,"Flare" if i==5 else "Asphalt",p+y*2.08+z*1.07,(6.13,.58,.52),mat)
            continue
        if stage==1:
            if i%3==0: # Dented tin with rolled edges.
                m.spindle("Flare" if i&1 else "Enamel",p-x*.13,x,1.19,3.45,10,.04)
                for a in SIDES:m.spindle("Steel",p+x*(a*1.76-.13),x,1.26,.19,10,0.)
            elif i%3==1: # Spanner and hex socket.
                flat(m,"Steel",p,(5.59,.77,.98),mat)
                for a in SIDES:
                    trim(m,"Steel",p+x*a*2.66,z,.01,1.23,.62,1.04,7)
            else: # Bottle neck with collar.
                m.rod("Enamel" if i==5 else "Steel",p-x*2.09,p+x*1.03,1.21,10,.10)
                m.rod("Enamel" if i==5 else "Steel",p+x*.99,p+x*1.74,1.19,10,0.,.61)
                m.spindle("Steel",p+x*2.06,x,.59,.78,10,0.)
                m.spindle("Flare",p+x*2.47,x,.69,.34,10,0.)
        if stage==2:
            if i%3==0: # Cabinet with drawers and contrasting horizontal pulls.
                p-=z*.41
                m.box("Enamel" if i==6 else "Steel",p,(4.76,5.87,1.69),.19,mat)
                for a in (-1,0,1):
                    c=p+z*.90+y*a*1.76
                    flat(m,"Ivory" if i==0 else "Enamel",c,(4.12,1.56,.30),mat)
                    flat(m,"Steel",c+z*.24,(1.63,.26,.25),mat)
            elif i%3==1: # Squashed whitewall tyre.
                trim(m,"Tread",p,z,-.05,2.84,1.63,1.63,16)
                trim(m,"Ivory",p,z,.78,2.51,2.01,.12,16)
                m.spindle("Steel",p+z*.12,z,1.71,1.63,12,.14)
                m.spindle("Tread",p+z*.94,z,.54,.32,6,0.)
            else: # Broken chair backs with spindle uprights.
                p-=z*.16
                for a in SIDES:
                    flat(m,"Ivory",p+x*a*2.,(.49,6.55,1.12),mat)
                    flat(m,"Enamel",p+y*a*2.38+z*.33,(4.08,.74,.78),mat)
                for a in (-1,0,1):flat(m,"Ivory",p+x*a*.99,(.43,4.38,.82),mat)
        if stage==3:
            if i%3==0: # Roof with ridgeline, flue, torn gable.
                p-=z*.43
                flat(m,"Steel",p,(6.48,4.23,1.18),mat)
                for a in SIDES:
                    flat(m,"Flare" if i==0 else "Asphalt",p+y*a*1.08+z*.81,(6.59,2.47,.41),mat@rx(-a*23.))
                flat(m,"Steel",p+2.11*x+.42*y+z*.94,(.92,.86,1.49),mat)
            elif i%3==1: # Wrecked girders.
                p-=z*.46
                for a in SIDES:
                    flat(m,"Steel",p+x*a*1.22,(.49,8.07,1.81),mat)
                    flat(m,"Flare" if i==4 else "Steel",p+x*a*1.22+z*.77,(1.44,8.17,.36),mat)
                for d in (-2.86,0,2.86):flat(m,"Steel",p+y*d+z*.76,(2.06,.5,.36),mat)
            else: # Road fragments scaled down into the shell.
                p-=z*.5
                flat(m,"Asphalt",p,(5.97,4.37,1.89),mat)
                for a in SIDES:
                    flat(m,"Orange" if i==11 else "Steel",p+y*a*.4+z*.98,(6.,.39,.12),mat)
                    flat(m,"Steel",p+y*a*2.02+z*.89,(6.,.31,.55),mat)
    return m

def write_model(m):
    binary=m.compile()
    path=put(DATA/'Meshes'/MOD/(m.name+'.nif'),binary)
    counts={k:len(p) for k,(p,uv,n) in m.tris()}
    a=np.concatenate([p for part in m.parts.values()for p,_,_ in part])
    dims=a.max(0)-a.min(0)
    radius=np.linalg.norm(a,axis=1).max()
    print(f"{m.name:<11} {sum(counts.values()):6d} triangles {len(counts)} batches. Bounds {m.bounds()} size {np.round(dims,2)} R{radius:.2f}",flush=True)
    return counts

FRONT=axes(-X,Z)

def viewport(m):
    """One continuous bent bubble with a stepped enamel bezel and gasket."""
    m.begin()
    n=24
    basis=V(13.4,14.6,14.2)
    prev=None
    levels=[("Visor",.0,1.84),("Visor",.23,1.79),("Visor",.48,1.65),("Visor",.71,1.42),
            ("Visor",.88,1.01),("Tread",.912,1.10),("Ivory",.931,1.48),("Ivory",1.,1.48),
            ("Steel",1.035,.99),("Tread",1.06,-.24)]
    for idx,(k,rad,height) in enumerate(levels):
        ring=[]
        for t in np.linspace(0.,2*pi,n+1):
            x=cos(t);y=sin(t)
            d=(abs(x)**4.+abs(y)**4.)**.25
            angle=radians(66.)*x*rad/d
            lat=radians(5.+y*rad*29./d)
            u=V(-sin(angle)*cos(lat),cos(angle)*cos(lat),sin(lat))
            norm=unit(u/basis)
            p=u*basis+norm*height
            ring.append((p,[angle*14.,lat*14.],norm))
        if prev is not None:
            for i in range(n):
                poly=[prev[i],ring[i],ring[i+1]]
                if idx>1:poly.append(prev[i+1])
                p,q,r=zip(*poly)
                m.face(k,p,q,r if k=='Visor' or idx==7 else None)
        prev=ring

def worker_helmet():
    m=Model('WorkerHelmet')
    n,h=22,14
    ro=V(13.4,14.6,14.2)
    ell(m,"Orange",X*0,ro,n,h)
    ell(m,"Enamel",X*0,ro+.22,n,2,lo=-39.,hi=-22.)
    ell(m,"Ivory",X*0,ro+.19,n,1,lo=-41.,hi=-38.)
    viewport(m)
    for s in SIDES:
        pole=V(0,-1.5,.5)
        a=X*s
        n=12
        m.spindle("Tread",pole+a*12.72,a,4.94,1.71,n,0.)
        m.spindle("Ivory",pole+a*13.83,a,4.37,1.46,n,0.)
        m.spindle("Enamel",pole+a*14.62,a,3.33,.94,n,0.)
        m.spindle("Flare",pole+a*15.10,a,1.94,.63,n,0.)
    # Breathing slots under the glass and a rear size-adjustment catch.
    nose=V(0,11.92,-7.24)
    grill=rx(-26.)@FRONT
    m.box("Ivory",nose,(9.71,4.36,1.96),.31,grill,.63)
    m.box("Tread",nose+grill[:,2]*.97,(8.33,3.27,.49),.12,grill,.47)
    for j in range(-2,3):
        flat(m,"Steel",nose+grill[:,2]*1.26+X*j*1.50,(.48,2.96,.30),grill)
    m.box("Enamel",V(0,-13.87,-2.77),(9.,4.46,2.32),.36,BACK,.75)
    flat(m,"Ivory",V(0,-15.05,-2.77),(6.72,1.58,.32),BACK)
    return m

def pack():
    m=Model('Pack')
    c=V(0,-16.54,-1.02)
    ro=V(17.14,18.18,11.73)
    ell(m,"Orange",c,ro,32,18,BACK)
    ell(m,"Ivory",c,ro+.25,32,2,BACK,-6.,7.)
    ell(m,"Enamel",c,ro+.29,32,2,BACK,10.,18.)
    pole=-Y
    trim(m,"Tread",c,pole,8.64,13.77,11.1,2.67,32)
    trim(m,"Ivory",c,pole,10.27,13.13,11.25,1.45,32)
    m.spindle("Enamel",c+pole*10.94,pole,11.31,2.18,32,.35)
    m.spindle("Tread",c+pole*12.17,pole,9.84,.65,28,.18)
    for j in range(12):
        Q=ry(j*30.)@BACK
        m.box("Orange",c+pole*12.46+Q[:,0]*7.38,(5.24,1.62,.87),.14,Q@rz(-32.))
        m.spindle("Steel",c+pole*11.03+Q[:,0]*12.1,pole,.54,.35,6,0.)
    m.spindle("Steel",c+pole*12.64,pole,5.45,1.03,24,.17)
    m.spindle("Ivory",c+pole*13.03,pole,4.91,1.03,24,.19)
    m.spindle("Flare",c+pole*13.56,pole,3.83,1.41,20,.24)
    m.spindle("Steel",c+pole*14.21,pole,1.86,.55,6,.12)
    # Collar and shoulder webbing. The front instrument is offset to clear the chest.
    trim(m,"Enamel",X*0,Z,10.06,14.17,8.2,4.23,28)
    trim(m,"Ivory",X*0,Z,12.11,13.53,8.53,1.17,28)
    for s in SIDES:
        p=V(s*15.36,-14.9,-1.5)
        m.spindle("Enamel",p,Z,4.26,20.29,14,.55)
        for a in SIDES:
            m.spindle("Steel",p+Z*a*8.56,Z,4.52,1.58,14,.28)
            m.spindle("Flare",p+Z*a*10.16,Z,2.83,1.91,12,.24)
        m.box("Orange",V(13.9*s,-1.39,9.33),(6.74,21.5,5.7),.78,rz(-s*9.),1.69)
        m.box("Enamel",V(10.4*s,8.58,1.83),(5.37,5.57,21.),.52,rz(-s*13.)@ry(16.*s)@rx(20.))
        m.box("Steel",V(11.56*s,9.22,4.79),(5.39,2.34,6.31),.32,rz(-s*14.)@rx(20.))
    m.box("Ivory",V(0.,12.11,-4.04),(21.74,4.39,8.34),.42,rad=1.38)
    m.box("Enamel",V(0.,14.28,-4.04),(19.82,1.21,6.63),.21,rad=.42)
    m.spindle("Steel",V(5.,15.16,-4.04),Y,2.61,1.07,18,.28)
    m.spindle("Tread",V(5.,15.75,-4.04),Y,2.21,.43,18,0.)
    flat(m,"Ivory",V(4.58,16.03,-3.62),(.4,.27,2.36),ry(-32.))
    for j in range(3):
        m.spindle("Flare" if j==0 else "Ivory",V(j*3.05-7.25,15.12,-4.04),Y,.99,1.21,10,.19)
    return m

def chips(m,k,rng,c,dims,rot,n):
    """Angular stones with worn ridges. Top at +dims[2]/2."""
    m.begin()
    c=np.array(c)
    dims=np.array(dims)
    M=rz(rot)
    t=np.linspace(0,pi*2,n,endpoint=False)
    exterior=[V(cos(v),sin(v),0.)*rng.uniform(.39,.5) for v in t]
    rings=[]
    for h,size in [(-.31,.77),(.0,1.),(.36,.71)]:
        rings.append([c+M@(dims*(u*size+Z*(h+rng.uniform(-.07,.07)))) for u in exterior])
    for a,b in zip(rings,rings[1:]):
        for i in range(n):
            j=(i+1)%n
            for q in [(a[i],a[j],b[j]),(a[i],b[j],b[i])]:m.face(k,q)
    for side,ring in [(1,rings[-1]),(-1,rings[0])]:
        for i in range(n):
            j=(i+1)%n
            q=[ring[i],ring[j],c+Z*dims[2]*.5*side]
            m.face(k,q[::side])

def ground(dirt=False):
    m=Model("Rubble" if dirt else "Road")
    rng=random.Random(490 if dirt else 43)
    # This slab stays detached. No terrain, navmesh or precombined mesh is edited.
    xy=V((61.,0.),(59.,10.),(62.,16.),(55.,23.),(56.,30.),(44.,34.),(36.,40.),(31.,37.),
         (19.,44.),(4.,42.),(-12.,46.5),(-22.,40.),(-28.,42.),(-42.,35.),(-52.,35.),
         (-49.,26.),(-60.,25.),(-61.,14.),(-58.,11.),(-62.,3.),(-60.,-9.),(-57.,-17.),
         (-61.,-21.),(-47.,-25.),(-41.,-34.),(-29.,-35.),(-23.,-39.),(-9.,-38.),
         (-2.,-46.5),(13.,-41.),(22.,-37.),(34.,-41.),(40.,-34.),(46.,-35.),
         (49.,-28.),(57.,-23.),(53.,-17.),(60.,-11.))
    if dirt:
        xy=xy*V(.91,.946)
    m.begin()
    section=[]
    for j,(scale,height,relief) in enumerate([(.80,2.9,1.77),(.964,8.14,2.62),(1.,15.,1.78),(.976,20.36,1.40),(.95,23.75,0.)]):
        ring=[]
        for original in xy:
            x,y=original*(scale+rng.uniform(-.055,.031) if j<2 else scale)
            z=height+rng.uniform(-relief,relief)
            if dirt:z=z*.73+rng.uniform(-1.,1.)
            ring.append(V(x,y,z))
        section.append(ring)
    n=len(xy)
    for r,(a,b) in enumerate(zip(section,section[1:])):
        for i in range(n):
            j=(i+1)%n
            for q in [(a[i],a[j],b[j]),(a[i],b[j],b[i])]:
                k="Concrete" if r<2 or dirt else "Asphalt"
                if dirt and r<1:k="Asphalt"
                m.face(k,q)
    for s,a in [(1,section[-1]),(-1,section[0])]:
        for i in range(n):
            j=(i+1)%n
            q=[a[i],a[j],V(.0,.0,(18. if dirt else 23.75) if s>0 else 0.)][::s]
            m.face("Asphalt" if s>0 or dirt else "Concrete",q,np.array(q)[:,:2])
    ext=61. if dirt else 67.5
    for i,y in enumerate((-20.,-7.,6.,22.)):
        for side in SIDES:
            end=ext-abs(i-1)*rng.uniform(1.6,5.1)
            start=V((end-24)*side,y,10.4)
            stop=V(end*side,y,10.4)
            m.rod("Steel",start,stop,.86,8,0.)
            if i==3:
                m.rod("Steel",stop-X*side*.56,stop-X*side*2.6+Y*6+Z*3,.73,8,0.)
            for d in (1.,3.):
                m.spindle("Steel",stop-X*side*d,X,1.03,.43,8,0.)
    if not dirt:
        # Intentionally chipped line ends, with cuts across the middle of the stripes.
        for s in SIDES:
            for a,b in [(-53.,-21.),(-20.,13.),(14.2,54.)]:
                p=V((a+.76,4.39*s-1.99),(b-.95,4.39*s-1.99),(b,4.39*s+.98),
                    (b-.36,4.39*s+1.99),(a+.34,4.39*s+1.99),(a,4.39*s+.39))
                m.begin()
                m.face("Orange",np.c_[p,np.full(len(p),24.)],p)
        for x,y in [(-38,20.),(34,-20.),(-18,-27.),(28,21.)]:
            m.begin()
            # Hairline fractures on the surface with jagged split forks.
            theta=rng.uniform(-42.,42.)
            d=rz(theta)@Y
            r=rz(theta)@X
            for j in range(4):
                c=V(x,y,23.86)+(j-2)*d*4+r*(j%2)*1.7
                e=c+4*d+r*(1.7 if j%2==0 else -1.7)
                m.face("Tread",[c-r*.27,c+r*.27,e+r*.27,e-r*.27])
    else:
        for i in range(32):
            a=i*2.39996
            r=sqrt((i+.4)/32.)
            p=V(cos(a)*41*r,sin(a)*31*r,19.2-r*1.8)
            z=(34.-p[2])*2 if i==0 else 9.+rng.uniform(0,15)*(1-r)*1.15
            w=rng.uniform(13.,34.)*(1.18-r*.61)
            d=rng.uniform(10.,29.)*(1.18-r*.61)
            chips(m,"Asphalt" if i%4==1 else "Concrete",rng,p,(w,d,z),rng.uniform(0.,180.),5+i%3)
        for x,y,theta in [(22.,3.,-31.),(-21.,12.,23.),(-22.,-13.,-12.)]:
            m.box("Concrete",V(x,y,20.),(31.,9.,9.),.85,rz(theta)@ry(-13.)@rx(17.))
        for j in range(3):
            m.rod("Steel",V(0.,12.+2.4*j,18.5),V(19.,15.+3.1*j,28.4+j*1.3),.83,8,0.)
    return m

def tailoring(m,a,b,sections,n=12):
    """Tapered fabric tubes with a variable elliptical cross section and sleeve bands."""
    m.begin()
    axis=unit(b-a)
    u=unit(cross(Y if abs(axis[1])<.97 else X,axis))
    v=cross(axis,u)
    us=np.linspace(0.,2*pi,n+1)
    length=np.linalg.norm(b-a)
    circumference=max(r[1] for r in sections)
    prev=None
    for t,w,d,k in sections:
        ring=[a+(b-a)*t+cos(s)*w*u+sin(s)*d*v for s in us]
        if prev is not None:
            ot,ow,od,r=prev
            norm=[unit(cos(s)*u/w+sin(s)*v/d-axis*((w-ow)/w*cos(s)**2+(d-od)/d*sin(s)**2)/((t-ot)*length)) for s in us]
            for i in range(n):
                j=i+1
                p=[r[i],r[j],ring[j],ring[i]]
                uv=[(us[ix]*circumference,h*length)for ix,h in ((i,ot),(j,ot),(j,t),(i,t))]
                m.face(k,p,uv,[norm[i],norm[j],norm[j],norm[i]])
        else:
            m.face(k,ring[:-1][::-1])
        prev=t,w,d,ring
    m.face(k,ring[:-1])

def worker(other=False):
    m=Model('WorkerB' if other else 'Worker')
    lhs=-1 if other else 1
    enamel='Orange' if other else 'Enamel'
    trim_color='Enamel' if other else 'Orange'
    bright='Ivory'
    leather='Tread'
    # A broad chest and pinched waist lean in the direction of the thrown arms.
    hips=V(0.,0.,61.)
    neck=V(-2.42*lhs,-2.3,103.)
    spine=lambda z:hips+(neck-hips)*((z-61.)/42.)
    ell(m,enamel,hips+Z*1.,(12.6,8.72,9.02),14,8)
    tailoring(m,hips,neck,[
        (.03,10.63,7.92,enamel),(.14,12.31,9.08,enamel),
        (.23,11.52,8.35,leather),(.40,12.3,8.79,enamel),(.67,15.19,10.14,enamel),
        (.78,15.44,10.18,trim_color),(.83,15.57,10.11,bright),(.91,15.03,9.56,trim_color),
        (.972,12.21,8.36,trim_color),(1.,7.68,7.21,enamel)],16)
    m.spindle(leather,neck,Z,7.63,8.91,14,0.)
    m.spindle(bright,neck+Z*1.27,Z,9.32,2.48,16,.22)
    chest=spine(86.)
    m.rod("Steel",spine(71.)+Y*8.60,spine(97.)+Y*10.29,.48,6,0.)
    flat(m,"Steel",spine(68.)+Y*8.94,(6.42,1.55,4.29))
    flat(m,trim_color,spine(68.)+Y*9.85,(4.71,.45,2.83))
    # Sewn pocket, rear access cover and two hip tools.
    for s in SIDES:
        M=rz(-s*21.)
        p=spine(86.)+V(6.88*s,8.64,.0)
        flat(m,enamel,p,(8.,1.46,6.32),M)
        flat(m,bright,p+M@V(0,.83,2.55),(8.04,.45,1.43),M)
        m.spindle("Steel",p+M@V(0,1.17,2.48),M[:,1],.55,.39,6,0.)
        c=hips+V(s*11.83,3.01,4.)
        flat(m,leather,c,(5.16,7.94,6.03),M)
        flat(m,"Steel",c+X*s*2.61,(.48,4.86,3.),M)
    m.box(leather,chest-Y*8.91,(16.44,5.13,19.41),.71,rad=1.63)
    m.box(trim_color,chest-Y*11.02,(13.63,2.74,15.5),.42,rad=.68)
    m.spindle(bright,chest-Y*12.53,-Y,5.56,1.39,14,0.)
    m.spindle("Flare",chest-Y*13.14,-Y,3.42,1.12,12,0.)
    # The sealed inspector's helmet matches the pilot but is safe for repeated instances.
    merge(m,worker_helmet(),V(neck[0]*1.12,-1.1,115.49),.74,rz(lhs*18.)@rx(-6.)@ry(-lhs*7.))
    for s in SIDES:
        j=s*lhs
        hip=hips+V(s*6.31,0.,.52)
        knee=V(s*(10.51 if j<0 else 9.22),12.12 if j<0 else 4.05,35.57 if j<0 else 34.39)
        boot=V(s*(16.83 if j<0 else 13.62),-4.71 if j<0 else 12.21,9.74 if j<0 else 0.)
        if other and j<0:
            knee+=V(2.6*s,4.66,3.6)
            boot+=V(s*4.1,5.7,8.25)
        ankle=boot+Z*8.5
        tailoring(m,hip,knee,[
            (-.05,5.62,6.31,enamel),(.14,7.23,7.67,enamel),
            (.54,6.21,6.57,enamel),(.82,5.44,5.92,enamel),
            (.88,5.74,6.02,enamel),(.97,5.17,5.59,enamel)],10)
        ell(m,enamel,knee,(5.58,5.43,5.51),10,6)
        ell(m,leather,knee+Y*3.66,(4.62,2.72,5.11),9,6)
        tailoring(m,knee,ankle,[
            (.01,5.17,5.27,enamel),(.19,5.47,5.46,enamel),(.35,5.37,5.32,enamel),
            (.45,5.15,5.21,bright),(.55,4.86,4.99,trim_color),(.61,5.45,5.44,leather),
            (.75,4.81,4.99,leather),(1.02,4.22,4.75,leather)],10)
        M=rz(s*(-19. if j<0 else -10.))@rx(16. if j<0 else 0.)
        m.box(leather,boot+M@V(0.,3.01,1.52),(10.13,17.91,3.04),.38,M,1.31)
        m.box(leather,boot+M@V(0.,2.74,5.10),(9.61,16.21,5.71),.81,M,1.86)
        m.box("Steel",boot+M@V(0.,8.46,5.37),(9.24,6.33,4.96),.44,M,.94)
        flat(m,trim_color,boot+M@V(0.,3.83,7.96),(8.81,1.49,1.02),M)
        # Raised arms, padded elbow, gauntlet and individual curled finger tips.
        shoulder=spine(96.)+X*(s*14.18)
        elbow=shoulder+V(s*(17.76 if j<0 else 18.11),5.99 if j<0 else -4.63,-10.41 if j<0 else 2.39)
        wrist=elbow+V(s*(7.61 if j<0 else 12.18),9.42 if j<0 else 3.52,14.86 if j<0 else 13.09)
        if other:
            elbow+=V(-s*2.54,2.11,-5.46)
            wrist+=V(s*3.21,3.35,-9.45 if j<0 else -1.53)
        ell(m,trim_color,shoulder,(6.28,6.32,6.51),10,6)
        tailoring(m,shoulder,elbow,[
            (.02,6.04,6.13,trim_color),(.27,6.05,6.18,trim_color),
            (.39,5.67,5.79,bright),(.51,5.28,5.43,enamel),(.88,4.33,4.63,enamel),
            (1.,4.07,4.31,enamel)],10)
        ell(m,enamel,elbow,4.67,9,6)
        tailoring(m,elbow,wrist,[
            (.0,4.48,4.53,enamel),(.22,4.87,4.86,enamel),(.60,4.02,4.13,enamel),
            (.68,4.57,4.55,bright),(.80,4.44,4.67,trim_color),(.93,3.63,3.76,leather),
            (1.12,3.21,3.64,leather)],10)
        d=unit(wrist-elbow+V(-s*5.33,-3.,.22))
        hor=unit(cross(Y,d))*s
        side=unit(cross(d,hor))
        palm=wrist+d*3.65
        ell(m,leather,palm,(4.09,2.44,4.73),9,6,axes(hor,side))
        for f in range(4):
            p=palm+d*2.94+hor*(f-1.5)*1.75
            q=p+d*(4.71-.64*abs(1.5-f))+hor*(f-1.5)*.68
            m.rod(leather,p,q,1.04,6,0.,.86)
        m.rod(leather,palm-hor*2.43,palm-hor*5.96+d*3.88+Y*2.29,1.49,7,0.,1.04)
    return m

def strut(m,k,a,b,w,d=None):
    axis=unit(b-a)
    x=unit(cross(Z if abs(axis[2])<.94 else Y,axis))
    flat(m,k,(a+b)*.5,(w,d or w,np.linalg.norm(b-a)),axes(x,cross(axis,x)))

def sail(m,k,pts,depth,axis):
    """Thin extruded fin. The polygon lies normal to axis."""
    if cross(pts[1]-pts[0],pts[2]-pts[0])@axis<0:pts=pts[::-1]
    m.begin()
    for s in SIDES:m.face(k,[p+axis*s*(depth/2.) for p in pts[::s]])
    for i,p in enumerate(pts):
        j=pts[(i+1)%len(pts)]
        q=axis*(depth/2.)
        m.face(k,[p-q,j-q,j+q,p+q])

def lift():
    m=Model('Lift')
    # A lenticular cargo lighter with a blunt insulated bow. Axis points to +X.
    c=V(0.,0.,86.)
    sections=[(-145.,4.,4.,"Enamel"),(-137.,11.,10.,"Enamel"),(-116.,22.,20.,"Ivory"),
              (-87.,35.,30.,"Ivory"),(-52.,45.,38.,"Ivory"),(-15.,49.,42.,"Ivory"),
              (21.,51.,43.,"Ivory"),(56.,49.,42.,"Ivory"),(88.,45.,38.,"Ivory"),
              (115.,38.,32.,"Orange"),(134.,29.,24.,"Orange"),(148.,17.,14.,"Enamel"),
              (156.,5.,5.,"Enamel")]
    rings=[]
    m.begin()
    n=20
    for ix,(x,w,h,k) in enumerate(sections):
        ring=[V(x,w*cos(t),86.+h*sin(t))for t in np.linspace(0.,2*pi,n+1)]
        if ix:
            prev=rings[-1]
            for j in range(n):
                mat="Enamel" if j in (0,9,10,19) and ix<=9 else "Orange" if j in (1,8,11,18) and ix<=9 else k
                q=[prev[j],prev[j+1],ring[j+1],ring[j]]
                uv=[(sections[r][0],-s*2*pi*42/n)for r,s in ((ix-1,j),(ix-1,j+1),(ix,j+1),(ix,j))]
                m.face(mat,q,uv)
            if ix not in (1,12):
                # Thin raised bands follow each elliptical rib.
                u=np.asarray(ring)-V(x,0.,86.)
                for j in range(n):
                    a=V(x,0.,86.)+u[j]*1.022
                    b=V(x,0.,86.)+u[j+1]*1.022
                    m.face("Steel",[a-X*1.22,b-X*1.22,b+X*1.22,a+X*1.22])
            for j in [3,7,13,17]:
                strut(m,"Steel",prev[j],ring[j],2.03)
        rings.append(ring)
    m.spindle("Steel",c+X*155.,X,7.23,6.,12,0.)
    m.spindle("Flare",c+X*158.,X,4.73,4.,12,0.)
    m.spindle("Steel",c-X*144.,X,4.31,7.,12,0.)
    # Split tail rudders and broad horizontal vanes, clear of the cargo frame.
    for s in SIDES:
        sail(m,"Enamel",[V(x,s*y,86.)for x,y in [(-80.,18.),(-115.,60.),(-159.,55.),(-144.,7.)]],4.8,Z)
        sail(m,"Orange",[V(x,s*y,86.)for x,y in [(-115.,60.),(-126.,59.),(-147.,10.),(-137.,10.)]],5.22,Z)
        sail(m,"Enamel",[V(x,0.,86.+s*z)for x,z in [(-83.,15.),(-112.,44.),(-160.,44.),(-142.,3.)]],5.,Y)
        sail(m,"Orange",[V(x,0.,86.+s*z)for x,z in [(-115.,44.),(-128.,44.),(-145.,4.),(-133.,4.)]],5.67,Y)
        # Side-mounted ducted fans and bare suspension lines.
        p=V(-47.,s*46.,55.)
        strut(m,"Steel",p+X*9.,V(-16.,s*25.,68.),6.86)
        m.spindle("Enamel",p,X,10.5,36.,12,.86)
        m.spindle("Orange",p+X*16.,X,10.91,4.42,12,0.)
        m.spindle("Tread",p+X*20.,X,9.42,5.51,12,0.)
        m.spindle("Steel",p+X*23.5,X,4.22,3.,10,0.)
        for j in range(3):
            q=rx(120*j)@Z
            strut(m,"Ivory",p+X*23.11+q*2.,p+X*23.11+q*8.91,1.91)
        for x in (-63.,-6.,49.):
            strut(m,"Steel",V(x,20.*s,29.),V(x,31.*s,65.),2.19)
            strut(m,"Steel",V(x,20.*s,29.),V(x+20.,31.*s,65.),1.3)
    # Low deck, boxed freight and open trusswork.
    for h in (2.5,29.5):
        flat(m,"Enamel",V(-6.,0.,h),(120.,44.,5.))
    for x in (-62.,-23.,15.,51.):
        for s in SIDES:
            flat(m,"Steel",V(x,s*19.91,16.),(3.,3.,27.))
    for j,x in enumerate((-43.,-4.,34.)):
        flat(m,"Ivory" if j==1 else "Orange",V(x,0.,13.8),(30.,33.,17.71))
        for s in SIDES:
            strut(m,"Steel",V(x-17.,20.*s,5.),V(x+17.,20.*s,28.),2.11)
            strut(m,"Steel",V(x+17.,20.*s,5.),V(x-17.,20.*s,28.),2.11)
    # Elevated pilot cabin with two glazing bands and headlamps.
    m.box("Orange",V(79.,0.,46.),(44.,34.,27.),2.35,rad=4.)
    m.box("Tread",V(83.,0.,49.),(41.,35.,11.43),1.41,rad=4.)
    for s in SIDES:
        for x in (76.,90.):
            flat(m,"Ivory",V(x,17.56*s,49.),(2.33,1.14,11.34))
        m.spindle("Ivory",V(101.,11.*s,39.),X,3.71,2.3,10,0.)
    flat(m,"Steel",V(103.,0.,49.),(1.65,2.63,11.57))
    return m

def walker():
    m=Model("Walker")
    # Splayed outriggers with an inverted knee and paired hydraulic cylinders.
    for s in SIDES:
        foot=V(s*37.,s*10.,0.)
        ankle=foot+Z*17.
        knee=V(s*39.,-26.+s*3.,53.)
        hip=V(s*26.,-3.,92.)
        m.box("Tread",foot+Z*4.,(46.,69.,8.),1.32,rad=3.34)
        m.box("Orange",foot+Z*9.63,(38.,62.,9.17),1.27,rad=3.6)
        for j in (-1,0,1):
            flat(m,"Steel",foot+X*j*12.+Y*28.+Z*7.32,(9.,13.,9.91),rx(-12.))
        m.spindle("Steel",ankle,X,11.,30.,12,0.)
        for a,b,k in [(ankle,knee,"Enamel"),(knee,hip,"Orange")]:
            strut(m,k,a,b,21.,18.)
            for side in SIDES:
                offset=X*side*11.
                m.rod("Steel",a+offset,b+offset,3.71,8,0.)
                m.rod("Tread",a+offset,(a+b)*.5+offset,4.92,8,0.)
        for t,r in [(ankle,8.5),(knee,11.12),(hip,9.87)]:
            m.spindle("Tread",t,X,r,33.,12,0.)
            m.spindle("Steel",t+X*s*16.87,X,r*.73,3.5,12,0.)
            m.spindle("Orange",t+X*s*19.02,X,r*.41,3.,6,0.)
        m.rod("Steel",ankle+Y*9.,hip+Y*9.,3.47,8,0.)
        m.rod("Flare",ankle+Y*9.,(hip+ankle)*.5+Y*9.,5.73,10,0.)
    # Enclosed rotating pedestal and catwalk.
    m.box("Enamel",V(0.,-3.,91.),(86.,52.,14.),1.55,rad=3.56)
    m.spindle("Tread",V(0.,-2.,101.),Z,35.,10.,20,.57)
    m.spindle("Steel",V(0.,-2.,104.71),Z,36.,3.86,20,0.)
    m.box("Orange",V(0.,-8.,110.),(105.,74.,10.),1.76,rad=4.13)
    for side in SIDES:
        for j in (-38.,-8.,23.):
            flat(m,"Steel",V(side*50.,j,122.),(2.,2.,17.))
        flat(m,"Steel",V(side*50.,-7.5,131.),(2.,63.,2.))
        flat(m,"Ivory",V(side*50.,-7.5,124.),(2.,63.,1.6))
    # Off-axis glazed cabin, external protective bars and glazed roof beacon.
    cabin=V(-23.,-3.,138.)
    m.box("Enamel",cabin,(44.,51.,49.),1.67,rad=4.56)
    m.box("Visor",cabin+Z*4.71,(45.,52.,28.),1.63,rad=4.42)
    m.box("Ivory",cabin+Z*25.,(46.,53.,5.),1.35,rad=3.5)
    for s in SIDES:
        for a in SIDES:
            flat(m,"Orange",cabin+V(s*20.9,a*24.52,4.),(4.,4.,32.))
        flat(m,"Steel",cabin+V(s*22.5,-2.,4.),(2.,2.,31.))
        flat(m,"Ivory",cabin+V(s*8.51,26.,4.),(1.98,2.,31.))
        m.spindle("Ivory",cabin+V(s*15.,25.58,-16.),Y,4.18,4.,10,0.)
    m.spindle("Steel",cabin+Z*28.7,Z,6.,3.88,10,0.)
    m.spindle("Flare",cabin+Z*33.,Z,4.31,6.,10,.52)
    # Triangulated lifting boom, counterweight drum, cable and magnet.
    a=V(21.,-29.,125.)
    b=V(21.,35.,192.)
    m.box("Enamel",a-Y*6.,(42.,40.,28.),1.46,rad=3.41)
    m.spindle("Tread",a+Z*10.,X,14.48,46.,16,0.)
    m.spindle("Steel",a+Z*10.+X*23.45,X,11.,3.5,16,0.)
    for s in SIDES:
        u=a+X*11.*s
        v=b+X*11.*s
        strut(m,"Orange",u,v,6.31)
        strut(m,"Enamel",u+Y*28.-Z*6.,v,4.32)
        m.rod("Steel",V(21.+11.*s,-44.,129.),v,1.43,8,0.)
        m.rod("Steel",u+Y*36.-Z*11.,v*.58+u*.42,2.52,8,0.)
    for i in range(6):
        p=a+(b-a)*(i/5.)
        flat(m,"Steel",p,(24.,4.,4.),rx(44.))
        if i<5:strut(m,"Ivory",p+X*10.*(-1)**i,p+(b-a)/5.-X*10.*(-1)**i,2.65)
    m.spindle("Tread",b,X,8.,30.,16,0.)
    m.spindle("Orange",b+X*15.7,X,5.23,2.5,12,0.)
    disk=V(21.,37.5,103.)
    for s in SIDES:
        m.rod("Steel",b+V(s*5.,5.,0.),disk+V(s*5.,0.,16.),1.16,7,0.)
        m.rod("Steel",disk+V(s*5.,0.,17.),disk+V(14.*s,0.,3.),1.47,7,0.)
    m.spindle("Flare",disk+Z*15.,X,4.5,15.,10,0.)
    m.spindle("Orange",disk+Z*3.,Z,15.,11.,16,.43)
    m.spindle("Tread",disk-Z*1.,Z,17.5,5.08,16,.61)
    m.spindle("Steel",disk-Z*3.55,Z,16.,2.,16,0.)
    return m

def skyline():
    m=Model('Skyline')
    slab=ground()
    # A small downtown intersection. Preserve physical UV scale on the torn rock.
    scale=V(330./135.,290./93.,1.67)
    for k,polys in slab.parts.items():
        for p,uv,n in polys:
            new_n=n/scale
            new_n/=np.linalg.norm(new_n,axis=1,keepdims=True)
            span=scale[np.argsort(abs(n[0]))[:2]]
            m.parts.setdefault(k,[]).append((p*scale,uv*span,new_n))
    def building(p,w,d,h,levels,color,step=False):
        shell=(w,d,h)
        flat(m,color,p+Z*h*.5,shell)
        flat(m,"Concrete",p+Z*3.,(w+5.,d+5.,6.))
        flat(m,"Steel",p+Z*(h-2.),(w+3.,d+3.,5.))
        # Recessed wraparound windows with vertical mullions.
        for i in range(levels):
            z=8.+(h-13.)*(i+.5)/levels
            flat(m,"Visor",p+Z*z,(w+.74,d+.74,(h-13.)/levels*.51))
        for s in SIDES:
            for u in (-.43,-.14,.14,.43):
                flat(m,color,p+V(w*u,s*d*.5,h*.5),(2.55,2.51,h-.66))
            for v in (-.38,.0,.38):
                flat(m,color,p+V(s*w*.5,d*v,h*.5),(2.42,2.49,h-.66))
        if step:
            flat(m,"Concrete",p+Z*(h+6.),(w*.74,d*.74,12.))
            flat(m,"Enamel",p+Z*(h+13.),(w*.79,d*.79,3.))
            flat(m,"Steel",p+Z*(h+20.),(w*.52,d*.51,11.))
        else:
            flat(m,"Enamel",p+V(-w*.18,0.,h+3.36),(w*.44,d*.6,6.71))
            for a in SIDES:
                m.spindle("Steel",p+V(-w*.18,a*d*.15,h+6.91),Z,min(w,d)*.104,2.18,8,0.)
    z=39.3
    building(V(-79.,56.,z),55.,45.,102.,6,"Enamel")
    building(V(-11.,69.,z),57.,65.,165.,9,"Ivory",True)
    building(V(66.,51.,z),53.,43.,81.,4,"Concrete",True)
    building(V(-72.,-54.,z),44.,41.,59.,3,"Concrete")
    building(V(-12.,-64.,z),49.,55.,92.,5,"Enamel")
    building(V(66.,-61.,z),54.,42.,124.,7,"Ivory")
    # Crown antenna and sectional mechanical equipment.
    apex=V(-11.,69.,229.)
    m.rod("Steel",apex,apex+Z*38.,3.77,8,0.,1.43)
    m.spindle("Orange",apex+Z*13.,Z,4.81,7.,8,0.)
    m.spindle("Orange",apex+Z*38.,Z,2.63,6.,8,0.)
    for s in SIDES:
        flat(m,"Concrete",V(0.,s*29.,40.22),(241.,5.,3.4))
        for x in (-76.,-5.,58.):
            p=V(x,s*27.33,40.)
            m.rod("Steel",p,p+Z*28.,1.33,6,0.,.91)
            m.rod("Steel",p+Z*28.,p+Z*28.-s*Y*9.,1.,6,0.)
            flat(m,"Orange",p+Z*27.-s*Y*9.,(4.,6.,2.59))
    # Salvage girders punching out beneath a sheared foundation.
    for x in (-66.,0.,66.):
        for s in SIDES:
            p=V(x,s*98.,20.)
            strut(m,"Steel",p-Y*s*41.,p+Y*s*26.,7.,5.42)
            flat(m,"Orange",p+Z*3.,(11.2,49.2,2.4))
    return m
DRUM_X=np.array([-20.35,-12.25,-11.3,-10.5,-9.7,-8.7,-7.7,-6.7,-5.8,-4.9,-4.1,-3.35,-2.5,-1.75,-1.,0.,1.,1.75,2.5,3.35,4.1,4.9,5.8,6.7,7.7,8.7,9.7,10.5,11.3,12.25,20.35])
# Tighter sampling around the roll-offs, with the back and ends still circular.
DRUM_ANGLES=np.unique(np.r_[np.linspace(-pi,pi,65),np.arange(-10,11)*pi/32+pi/64,np.arange(1,9)*pi/32+pi/128,np.arange(1,9)*pi/32+3*pi/128])
DRUM_STEPS=len(DRUM_ANGLES)-1
DRUM_TRIANGLES=(len(DRUM_X)-1)*DRUM_STEPS*2+2*(DRUM_STEPS-2)

def party_hat():
    """A closed round drum with one filleted face contact plane."""
    m=Model('Helmet')
    center=V(0.,-4.28,0.)
    R=13.30
    def point(x,a,r):
        return center+V(x,cos(a)*r,sin(a)*r)
    def radial(a):
        return V(0.,cos(a),sin(a))
    def blend(t):
        t=max(.0,min(1.,t))
        return t*t*t*(10.+t*(6.*t-15.))
    def lower(u,v,w):
        # C2 soft minimum, exactly planar or exactly circular outside the fillet.
        d=abs(u-v)
        if d>=w:return min(u,v)
        q=(d/w)**2
        return .5*(u+v-w*(3.+q*(6.-q))*.125)
    def surface(x,a):
        p=point(x,a,R)
        if cos(a)>0. and abs(x)<12.25:
            z=p[2]+2.8
            # The flat cheek and jaw contact merges into the scalp behind the
            # forehead. A single sloping upper face avoids a rolled brow ridge.
            shoulder=3.39+.50*z-.90*blend((abs(x)-1.12)/3.12)
            face=-lower(-4.17,-shoulder,1.63)
            chord=lower(p[1],face,1.7)
            p[1]+=(chord-p[1])*(1.-blend((abs(x)-4.65)/7.60))
        return p
    m.begin()
    rings=[]
    for x in DRUM_X:
        ring=[]
        for a in DRUM_ANGLES:
            # Carry the curved side normals across the fillets with a flat
            # central span. Never turn the normal back down over the brow.
            apex=blend((abs(x)-3.6)/8.65)
            weight=(1.-apex)*(1.-blend((abs(a)-.16)/.90))
            n=radial(a*(1.-.83*weight))
            ring.append((surface(x,a),(a*R,x),n))
        if rings:
            old=rings[-1]
            for j in range(DRUM_STEPS):
                m.face("Green",*zip(old[j],old[j+1],ring[j+1],ring[j]))
        rings.append(ring)
    for end,s in ((rings[0],-1),(rings[-1],1)):
        edge=np.array([r[0]for r in end[:-1]])[::s]
        m.face("Green",edge,edge[:,1:])
    for s in SIDES:
        ax=X*s
        # Raised enamel end plugs with two concentric brass seams and a knurled tensioning screw.
        m.spindle("Green",center+ax*20.34,ax,R+.11,2.11,32,.32)
        m.spindle("Gold",center+ax*21.35,ax,11.98,.80,28,.12)
        m.spindle("Green",center+ax*21.73,ax,11.26,.98,28,.27)
        trim(m,"Ivory",center,ax,22.18,6.96,6.13,.58,24)
        m.spindle("Tread",center+ax*22.22,ax,5.34,.71,20,0.)
        m.spindle("Gold",center+ax*22.68,ax,4.53,.87,16,.14)
        m.spindle("Green",center+ax*23.11,ax,2.87,1.,8,0.)
        flat(m,"Tread",center+ax*23.65,(.26,3.99,.86),rx(33.))
        for x,w,k in [(18.91,1.18,"Ivory"),(17.44,.48,"Gold"),(12.57,.57,"Gold")]:
            trim(m,k,center,ax,x,R+.34,R-.29,w,32)
        for j in range(8):
            a=pi*j/4.
            m.spindle("Gold",point(s*15.04,a,R+.23),radial(a),.56,.91,8,0.)
            m.spindle("Gold",point(s*22.21,a+.19,9.43),ax,.68,.59,8,0.)
        # Dark decorative cooling fins lie on top of the unbroken back panel.
        for j in (-1,0,1):
            a=pi+j*.16
            flat(m,"Tread",point(s*6.14,a,R+.09),(6.97,.36,.77),rx(a))
    # Raised brass tension latch on the back of the drum.
    m.box("Green",center-Y*(R-.08),(5.2,1.31,8.43),.23)
    flat(m,"Gold",center-Y*(R+.69),(2.17,.74,7.54))
    # Oblique red and cream bands run continuously around the little celebration cone.
    deck=center+V(-2.13,-.55,R-.42)
    m.spindle("Green",deck-Z*.46,Z,6.41,3.03,24,.32)
    m.spindle("Gold",deck+Z*1.04,Z,6.58,.97,24,.21)
    m.spindle("Ivory",deck+Z*1.77,Z,6.16,.76,24,.13)
    base=deck+Z*1.92
    tilt=ry(-6.4)@rx(4.88)
    height=14.81
    m.begin()
    last=None
    for i,(sz,k) in enumerate([(0.,"Flare"),(.16,"Flare"),(.25,"Ivory"),(.41,"Flare"),(.50,"Ivory"),(.67,"Flare"),(.76,"Ivory"),(1.,"Flare")]):
        row=[]
        for a in np.linspace(0.,2*pi,25):
            t=sz+.091*sin(a+.1)*sin(pi*sz)
            r=5.95*(1.-t)+.26*t
            q=base+tilt@V(r*cos(a),r*sin(a),height*t)
            normal=tilt@unit(V(cos(a),sin(a),5.69/height))
            row.append((q,(a*4.,t*height),normal))
        if last:
            for j in range(24):
                m.face(k,*zip(last[j],last[j+1],row[j+1],row[j]))
        last=row
    tip=base+tilt@Z*height
    ell(m,"Gold",tip,1.49,12,7)
    return m

def center_ground(m):
    xyz=np.concatenate([p for parts in m.parts.values()for p,_,_ in parts])
    shift=(xyz.min(0)+xyz.max(0))*.5
    shift[2]=xyz[:,2].min()
    for parts in m.parts.values():
        for p,_,_ in parts:p-=shift
    return m

def beetle():
    m=Model('Roach')
    # Overlapping split wing covers and clockwork abdominal segments.
    ell(m,"Tread",V(0.,-6.54,4.85),(6.35,12.82,3.73),12,7)
    for j in range(4):
        m.spindle("Steel",V(0.,-3.34-j*3.,3.91),X,2.36,11.08-j*.56,7,0.)
    ell(m,"Enamel",V(0.,5.54,5.71),(6.77,5.26,4.37),12,7)
    ell(m,"Tread",V(0.,10.45,4.27),(5.09,4.02,3.27),10,6)
    for s in SIDES:
        ell(m,"Orange",V(s*3.02,-7.17,6.49),(3.61,12.63,4.03),12,7,rz(-s*4.7)@ry(10.*s))
        for y in (-11.,-4.):
            m.spindle("Gold",V(3.57*s,y,10.11),Z,.64,.71,6,0.)
        # Compound lens and mandible.
        ell(m,"Gold",V(4.17*s,11.6,5.38),(1.41,1.94,1.37),8,5)
        m.rod("Steel",V(2.73*s,12.24,3.42),V(1.22*s,16.25,2.33),1.27,6,0.,.32)
        root=V(2.14*s,11.88,6.22)
        tip=V(7.82*s,19.74,9.04)
        elbow=V(3.67*s,15.71,9.34)
        m.rod("Tread",root,elbow,.45,6,0.,.35)
        m.rod("Tread",elbow,tip,.35,6,0.,.23)
        ell(m,"Orange",tip,.56,7,4)
        for j in (-1,0,1):
            p=V(s*4.28,5.92*j-.6,4.77)
            q=V(s*(9.75-.42*abs(j)),8.41*j-.87,6.+.85*j)
            foot=V(s*(11.69-.45*abs(j)),11.74*j-1.29,.49)
            m.rod("Steel",p,q,.89,6,0.,.62)
            m.spindle("Gold",q,Y,.91,1.27,6,0.)
            m.rod("Tread",q,foot,.71,6,0.,.35)
            m.rod("Tread",foot,foot+Y*(.98 if j>=0 else -1.27)+s*X*.37-Z*.19,.45,6,0.,.29)
    return center_ground(m)

def mole():
    m=Model('Mole')
    # Low-slung trench scout. A porcelain belly under a steel and teal shell.
    ell(m,"Enamel",V(0.,-4.6,19.15),(16.01,24.22,17.96),16,10,rx(-6.))
    ell(m,"Ivory",V(0.,4.56,10.52),(13.56,19.54,9.28),14,9)
    ell(m,"Steel",V(0.,-8.,25.88),(14.24,16.33,12.53),14,8)
    for y in (-12.,-5.):
        ell(m,"Enamel",V(0.,y,24.64),(14.71,3.64,13.92),12,7)
    # A compact articulated tail, safely folded inside the silhouette.
    pts=[V(0.,-21.,14.),V(-1.,-31.,10.),V(4.,-36.,8.),V(11.,-37.,10.),V(15.,-35.,15.)]
    for j,(a,b) in enumerate(zip(pts,pts[1:])):
        m.rod("Tread",a,b,3.67-j*.65,8,0.,3.28-j*.65)
        m.spindle("Steel",b,b-a,3.36-j*.61,1.89,8,0.)
    # Nose, cheeks, eye sockets, little incisors and the triangular side flanges.
    ell(m,"Enamel",V(0.,17.21,18.),(14.39,15.67,13.91),16,10,rx(-14.))
    ell(m,"Ivory",V(0.,27.24,14.69),(9.24,8.54,7.26),12,8)
    for s in SIDES:
        n=unit(V(s*.68,.65,.39))
        c=V(s*9.51,26.27,23.76)
        m.spindle("Gold",c,n,3.45,1.98,12,0.)
        ell(m,"Tread",c+n*1.22,2.81,10,6)
        ell(m,"Steel",c+n*3.01+Z*.67,.82,7,4)
        ear=V(s*10.7,10.22,28.38)
        m.spindle("Gold",ear,n,5.38,3.33,12,.41)
        m.spindle("Enamel",ear+n*1.81,n,4.36,1.71,12,.26)
        flat(m,"Ivory",V(1.68*s,34.28,9.93),(2.83,3.91,6.27),rx(-16.))
        for j in (0,1):
            m.rod("Steel",V(6.*s,30.97,14.79+j*1.74),V(15.22*s,32.-j*4.03,13.51+j*4.),.38,6,0.,.18)
        # Forepaws and broad digging claws.
        ell(m,"Enamel",V(12.43*s,11.3,10.39),(5.04,9.36,7.27),10,6,rx(-24.))
        ell(m,"Tread",V(s*13.21,18.9,5.37),(5.72,8.39,4.37),10,6)
        for j in (-1,0,1):
            m.rod("Steel",V(s*13.31+j*2.97,22.29,5.17),V(s*13.33+j*3.74,30.81-abs(j)*2.1,1.04),1.66,7,0.,.33)
        ell(m,"Enamel",V(s*10.21,-15.63,13.04),(8.55,10.79,11.69),12,7)
        ell(m,"Tread",V(s*11.41,-12.41,4.52),(6.52,11.27,4.52),10,6)
        for j in (-1,0,1):
            m.rod("Steel",V(s*11.41+j*2.57,-6.71,4.41),V(s*11.58+j*3.17,-.62,1.86),1.52,6,0.,.43)
    # Isolated 32 px salmon swatch from the retained furniture sheet.
    ell(m,"Rose",V(0.,35.28,16.76),(5.24,3.71,3.08),12,7)
    for s in SIDES:
        ell(m,"Tread",V(2.3*s,38.31,17.21),(.92,.63,.94),7,4)
    return center_ground(m)

def loft(m,base,levels):
    """Octagonal pressed panels with long flat sides and chamfered ends."""
    m.begin()
    prev=None
    for z,w,d,r,k in levels:
        pts=np.array([base+V(x,y,z) for x,y in
                      ((w,d-r),(w-r,d),(-w+r,d),(-w,d-r),
                       (-w,-d+r),(-w+r,-d),(w-r,-d),(w,-d+r))])
        if prev is None:m.face(k,pts[::-1])
        else:
            for i in range(8):
                j=(i+1)%8
                m.face(k,[prev[i],prev[j],pts[j],pts[i]])
        prev=pts
    m.face(k,pts)

def wagon():
    m=Model("Car")
    # A roof-loaded station wagon with an ivory hardtop and flared tail fins.
    loft(m,X*0,[
        (15.,43.,111.,10.,"Tread"),(20.,51.,120.,12.,"Enamel"),
        (35.,52.,123.,15.,"Enamel"),(39.,53.,123.,15.,"Ivory"),
        (47.,52.5,120.,14.,"Enamel"),(50.,49.,115.,12.,"Enamel")])
    loft(m,V(0.,-24.,0.),[
        (49.,47.4,87.,11.,"Steel"),(53.,46.1,85.6,10.,"Steel"),
        (74.,39.8,72.,10.,"Visor"),(77.,39.,71.,10.,"Ivory")])
    loft(m,V(0.,-24.,0.),[(76.,41.,74.,12.,"Ivory"),(79.,41.5,74.,12.,"Ivory"),(82.,35.,68.,11.,"Ivory")])
    for s in SIDES:
        # A pillar, two door frames and the rear quarter pillar.
        for low,high in [(51.,39.),(5.,5.),(-52.,-52.),(-99.,-86.)]:
            strut(m,"Ivory" if low in (51.,-99.) else "Steel",V(46.6*s,low,52.),V(39.64*s,high,76.),
                  4.27 if low in (51.,-99.) else 2.41,4.)
        for a in SIDES:
            ax=X*s
            wheel=V(s*48.6,a*78.,20.)
            m.spindle("Tread",wheel,ax,20.,14.58,16,1.27)
            m.spindle("Ivory",wheel+ax*7.57,ax,15.61,1.17,16,0.)
            m.spindle("Steel",wheel+ax*8.11,ax,11.89,1.,14,0.)
            m.spindle("Enamel",wheel+ax*8.52,ax,8.8,.5,12,0.)
            m.spindle("Steel",wheel+ax*8.73,ax,4.13,.34,8,0.)
            flat(m,"Steel",V(s*52.41,a*23.-5.,42.41),(1.6,12.,2.36))
        # Angular tail, marker and side trim.
        sail(m,"Enamel",[V(47.*s,y,z)for y,z in [(-119.,37.),(-32.,45.),(-116.,62.)]],9.,X)
        strut(m,"Ivory",V(s*47.,-117.,62.),V(s*47.,-32.,45.),2.9,8.98)
        m.spindle("Steel",V(s*45.,-120.,49.),Y,7.81,6.27,12,0.)
        m.spindle("Flare",V(s*45.,-123.57,49.),Y,6.18,4.,10,.43)
        # Front lights and wraparound bumper overriders.
        m.spindle("Steel",V(s*42.,118.,42.),Y,9.27,11.8,14,.61)
        m.spindle("Ivory",V(s*42.,124.5,42.),Y,7.57,3.21,14,.56)
        flat(m,"Steel",V(s*31.,126.,24.),(5.63,8.,17.))
        flat(m,"Steel",V(s*31.,-126.,24.),(5.63,8.,17.))
        m.spindle("Ivory",V(s*32.,-124.,35.),Y,3.27,4.,10,0.)
        strut(m,"Steel",V(s*46.,33.,51.),V(s*55.,31.,57.),2.)
        flat(m,"Ivory",V(54.29*s,31.,58.),(6.42,6.74,5.01))
        # Luggage runners.
        flat(m,"Steel",V(s*28.,-28.,83.),(3.,113.,4.))
    m.box("Steel",V(0.,123.,26.),(108.,8.,8.),.75,rad=3.3)
    m.box("Steel",V(0.,-123.,26.),(108.,8.,8.),.75,rad=3.3)
    flat(m,"Tread",V(0.,123.,38.),(63.,3.,15.))
    for j in range(4):flat(m,"Steel",V(0.,125.,32.5+j*3.56),(64.,2.,1.64))
    flat(m,"Steel",V(0.,-122.52,37.),(44.,2.17,3.8))
    for u in (-63.,-28.,7.):flat(m,"Steel",V(0.,u,84.),(66.,4.,3.1))
    # Strapped salvaged trunk and bundled tubing.
    m.box("Flare",V(-12.,-35.,89.76),(33.43,62.,11.89),1.31,rad=3.52)
    for j in range(3):
        m.spindle("Steel",V(11.+j*7.62,-32.+j*2.,89.14),Y,3.57,81.+j*8.,10,0.)
        m.spindle("Tread",V(11.+j*7.62,8.8+j*6.,89.14),Y,2.61,.71,10,0.)
    for y in (-54.,-17.):flat(m,"Tread",V(0.,y,94.57),(62.,3.39,2.86))
    return m

def shop():
    m=Model('House')
    # Midcentury corner lunch counter. The uneven raised parapet separates it from a house.
    flat(m,"Concrete",V(0.,0.,5.),(250.,230.,10.))
    c=V(0.,-12.,0.)
    loft(m,c,[(10.,115.,92.,11.,"Concrete"),(29.,115.,92.,11.,"Concrete"),
              (34.,116.,93.,11.,"Enamel"),(48.,116.,93.,11.,"Enamel"),
              (52.,117.,94.,11.,"Ivory"),(118.,115.,92.,11.,"Visor"),
              (123.,116.,93.,11.,"Ivory"),(140.,116.,93.,11.,"Enamel")])
    # Back of house occupies the non-glazed end.
    flat(m,"Concrete",V(0.,-69.8,84.),(236.6,76.,113.))
    for side in SIDES:
        for y in (-32.,5.,41.,71.):
            flat(m,"Ivory",V(115.*side,y,85.),(5.72,4.,70.))
        flat(m,"Enamel",V(118.*side,-70.,76.),(5.,35.,49.))
        for j in range(5):
            flat(m,"Steel",V(121.*side,-70.,60.+j*8.),(3.,31.,3.12),ry(side*16.))
    for x in (-102.,-62.,-22.,18.,58.,102.):
        flat(m,"Ivory",V(x,80.,85.),(4.,6.64,70.))
    flat(m,"Steel",V(0.,82.,105.),(209.,3.5,3.73))
    # Recessed frame, inset door glass and a long pull.
    flat(m,"Enamel",V(79.,83.,66.),(47.,6.,112.))
    flat(m,"Steel",V(79.,86.,64.),(41.,3.,104.))
    flat(m,"Visor",V(79.,88.,76.),(35.,2.,75.))
    flat(m,"Ivory",V(65.,90.,62.),(3.,4.81,27.))
    flat(m,"Steel",V(79.,92.,11.7),(51.,22.,4.))
    # Alternating fabric panels and a narrow projecting valance.
    for i in range(11):
        x=(i-5)*20.
        color="Flare" if i%2==0 else "Ivory"
        flat(m,color,V(x,96.,117.),(20.,35.,3.1),rx(-21.))
        flat(m,color,V(x,112.2,106.12),(20.,3.11,10.46))
    for x in (-97.,47.):
        strut(m,"Steel",V(x,82.,85.),V(x,111.,111.),2.74)
    # Stepped flat roof and asymmetrical fin, without signage.
    loft(m,c,[(139.,120.,98.,12.,"Steel"),(146.,121.,99.,12.,"Ivory"),
               (155.,121.,99.,12.,"Flare"),(159.,119.,97.,12.,"Ivory")])
    flat(m,"Tread",V(0.,-12.,159.),(214.,174.,3.))
    flat(m,"Enamel",V(-2.,58.46,169.31),(125.,34.,23.))
    for x in (-53.,-5.,49.):
        flat(m,"Ivory",V(x,75.5,169.),(3.5,4.12,19.))
    for j in range(3):
        flat(m,"Flare" if j!=1 else "Ivory",V(-85.+j*9.,56.,189.-4.*j),(8.,61.-7.*j,62.-8.*j))
    # Rear ventilator box, flue and umbrella cap.
    flat(m,"Steel",V(27.,-39.,173.),(88.,54.,25.))
    for x in (6.,47.):
        m.spindle("Tread",V(x,-39.,186.),Z,17.,4.11,12,0.)
        for ang in range(0,180,45):
            flat(m,"Steel",V(x,-39.,188.),(28.,3.,2.31),rz(ang+15.))
        m.spindle("Enamel",V(x,-39.,189.),Z,4.67,4.,8,0.)
    m.spindle("Steel",V(91.,-63.,182.),Z,8.6,50.,10,0.)
    m.rod("Enamel",V(91.,-63.,204.),V(91.,-63.,212.),14.,10,0.,6.)
    flat(m,"Enamel",V(-49.,-107.,63.),(49.,5.,105.))
    flat(m,"Ivory",V(-30.,-111.,61.),(3.,5.,22.))
    return m

def tower():
    m=Model("Tower")
    # A compact Art Deco office shaft with punched window strips, terraced crown and aerial.
    def floor_block(z1,z2,w,d,floors,piers,color):
        h=z2-z1
        p=Z*((z1+z2)*.5)
        flat(m,color,p,(w,d,h))
        for level in range(floors):
            z=z1+(level+.52)*h/floors
            flat(m,"Visor",Z*z,(w+1.8,d+1.8,h/floors*.58))
        for side in SIDES:
            for x in np.linspace(-w*.463,w*.463,piers):
                flat(m,color,V(x,side*d*.5,(z1+z2)*.5),(5.47,6.72,h))
            for y in np.linspace(-d*.47,d*.47,piers+1):
                flat(m,color,V(side*w*.5,y,(z1+z2)*.5),(7.,5.3,h))
        flat(m,"Steel",Z*(z2-1.3),(w+10.,d+10.,4.))
        flat(m,"Enamel",Z*(z2+1.3),(w+5.,d+5.,3.6))
    flat(m,"Concrete",Z*4.,(180.,210.,8.))
    floor_block(8.,68.,170.,176.,2,6,"Concrete")
    floor_block(68.,291.,141.,150.,9,6,"Ivory")
    floor_block(291.,341.,118.,123.,2,5,"Concrete")
    floor_block(341.,374.,88.,90.,1,4,"Ivory")
    # Central vertical piers, paired entrance doors and projecting canopy.
    for side in SIDES:
        for x in (-46.,46.):
            flat(m,"Enamel",V(x,side*76.,190.),(13.,12.,240.))
            flat(m,"Steel",V(x,side*82.,190.),(4.,3.,236.))
        for yy in (-42.,42.):
            flat(m,"Concrete",V(side*71.,yy,179.),(12.,16.,222.))
    flat(m,"Enamel",V(0.,92.,29.),(48.,7.,44.))
    for x in (-11.,11.):
        flat(m,"Visor",V(x,96.,27.),(18.,3.4,38.))
        flat(m,"Ivory",V(x*.42,98.,26.),(2.78,3.,17.))
    flat(m,"Steel",V(0.,94.,52.),(64.,22.,6.4))
    for x in (-27.,27.):
        flat(m,"Steel",V(x,101.,27.),(4.,4.,44.))
    loft(m,X*0,[(374.,38.,39.,6.,"Enamel"),(382.,33.,34.,5.,"Enamel"),
                (389.,29.,30.,4.,"Steel"),(395.,19.,20.,4.,"Enamel")])
    m.rod("Steel",Z*393.,Z*417.,4.,10,0.,1.94)
    m.spindle("Ivory",Z*416.,Z,3.51,8.,10,.35)
    return m

def streetlamp():
    m=Model('Lamp')
    # A swept steel swan neck supports a flared enameled shade and sealed ivory globe.
    base=V(0.,-32.,0.)
    m.box("Concrete",base+Z*4.,(27.,27.,8.),1.01,rad=1.63)
    for x in (-8.7,8.7):
        for y in (-8.7,8.7):
            m.spindle("Steel",base+V(x,y,8.56),Z,1.43,2.04,6,0.)
    m.rod("Enamel",base+Z*7.,base+Z*31.,11.68,12,.83,7.48)
    m.spindle("Steel",base+Z*31.,Z,8.26,5.17,12,.54)
    m.rod("Enamel",base+Z*33.,base+Z*200.,6.12,12,0.,3.85)
    for h,r in ((36.,6.84),(177.,5.12),(183.,5.09),(197.,5.43)):
        m.spindle("Steel",base+Z*h,Z,r,3.4,10,0.)
    arch=base+V(0.,31.,200.)
    m.begin()
    last=None
    for t in np.linspace(0.,pi,15):
        radial=V(0.,-cos(t),sin(t))
        c=arch+radial*31.
        ring=[]
        for a in np.linspace(0.,pi*2,9):
            normal=radial*cos(a)+X*sin(a)
            ring.append((c+4.*normal,(t*31.,a*4.),normal))
        if last:
            for i in range(8):m.face("Enamel",*zip(last[i],last[i+1],ring[i+1],ring[i]))
        last=ring
    strut(m,"Steel",base+V(0.,0.,180.),base+V(0.,36.,230.),3.01)
    p=base+Y*62.
    m.spindle("Steel",p+Z*198.83,Z,6.89,9.01,12,.41)
    m.rod("Enamel",p+Z*179.,p+Z*196.,18.02,18,.64,7.)
    m.spindle("Steel",p+Z*179.,Z,19.21,3.14,18,.43)
    ell(m,"Ivory",p+Z*178.,(14.63,14.63,12.48),16,8)
    m.spindle("Enamel",p+Z*165.96,Z,5.04,3.72,12,.44)
    return center_ground(m)

GENERATORS={'Core':core, 'Salvage':lambda:salvage(1), 'Furniture':lambda:salvage(2), 'District':lambda:salvage(3),'Helmet':party_hat,'Pack':pack,'Road':ground,'Rubble':lambda:ground(True),'Worker':worker,'WorkerB':lambda:worker(True),'Lift':lift,'Walker':walker,'Skyline':skyline,'Roach':beetle,'Mole':mole,'Car':wagon,'House':shop,'Tower':tower,'Lamp':streetlamp}
if __name__=='__main__':
    for name in sys.argv[1:] or GENERATORS:
        write_model(GENERATORS[name]())
