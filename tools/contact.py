"""Geometry shared by the physical support point estimator and the actual NIF mounts."""
import math

SKINS={"Core":16., "CoreLarge":64., "Salvage":64., "Furniture":64., "District":128.}
# Mesh forward axis, fraction of core radius buried up to the pivot, maximum exposed fraction.
# Slot zero is slightly ahead and up. The remaining sockets visit both hemispheres.
MOUNTS=(
    ((0,0,1),15.15/16,.34),  # regular short clutter
    ((0,0,1),.42,.68),       # trunk or a long tool, pivot near its bottom
    ((0,1,0),.84,.65),       # stick centered on +Y
    ((0,-1,0),.84,.65),
    ((-1,0,0),.42,.71),      # one-ended -X fishing rod
    ((0,-.695,-.719),.84,.69), # diagonal broom
    ((0,0,1),.84,.65),       # long but vertically centered
    ((0,0,1),1.,.45),        # map plate must clear the giant shell along its coastline
)
def mount_name(i,j):
    return "SRPin"+str(j) if i==0 else f"SRPin{i}_{j}"
def basis(j):
    k=(j*7+8)%20
    x=1-(k+.5)/10
    t=(k-8)*2.399963229728653+.33
    c,s=math.cos(t),math.sin(t)
    d=math.sqrt(1-x*x)
    # Right-handed tangent frame. The object-space rod points toward n.
    return (d,-x*c,-x*s),(0,s,-c),(x,d*c,d*s)
def dot(a,b):
    return sum(x*y for x,y in zip(a,b))
def cross(a,b):
    return tuple(a[i-2]*b[i-1]-a[i-1]*b[i-2] for i in range(3))
def unit(v):
    d=math.sqrt(dot(v,v))
    return tuple(i/d for i in v)
def pins(radius):
    for i,(axis,fraction,_) in enumerate(MOUNTS):
        a=unit(axis)
        u=(1,0,0) if abs(a[0])<.8 else (0,1,0)
        v=cross(a,u)
        for j in range(20):
            p,q,n=basis(j)
            rows=[tuple(x*ux+y*vx+z*ax for ux,vx,ax in zip(u,v,a)) for x,y,z in zip(p,q,n)]
            assert all(abs(dot(a,row)-n[k])<.000001 for k,row in enumerate(rows))
            assert abs(dot(rows[0],cross(rows[1],rows[2]))-1)<.000001
            yield mount_name(i,j),tuple(d*radius*fraction for d in n),sum(rows,())
def item_axis(edid,bounds,slim):
    name=edid.lower()
    x,y,z=(max(0,b-a) for a,b in zip(bounds,bounds[3:]))
    if name in ('tree','snag','lamp','tower'):return 1
    if 'broom' in name or name in ('mop','hoe'):return 5
    if 'fishingrod' in name:return 4
    if slim>=.55:
        if y>z and y>=x:return 2 if bounds[4]>=-bounds[1] else 3
        if x>z and x>y:return 4
        return 1 if bounds[5]>.70*z else 6
    if z>max(x,y)*.83 and bounds[5]>.67*z and z>25:return 1
    return 0
def end_distance(bounds,kind):
    axis=unit(MOUNTS[kind][0])
    result=sum(a*(hi if a>=0 else lo) for a,lo,hi in zip(axis,bounds,bounds[3:]))
    if kind==0:
        # Estimate the first exposed corner of blunt clutter rather than its whole diagonal.
        result=max(result*.80,.22*max(b-a for a,b in zip(bounds,bounds[3:])))
    return max(1.,result)
def describe(row):
    kind=item_axis(row["edid"],row["box"],row["slim"])
    # Low relief miniatures need a tangent seat above the outer material.
    # Reserve the eighth profile for our own art. Catalog row IDs encode 0..6.
    if row.get("kind") == "ART":
        if row["edid"]=="House":
            kind=6
        elif row["edid"]=="Lift" or (row.get("name",0) < 0 and kind!=1):
            kind=7
    row["mount"]=kind
    row["end"]=round(row["scale"]*end_distance(row["box"],kind),4)
    return row
