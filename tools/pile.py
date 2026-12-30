"""Metric visual covers, a single removable model around the round carrier.

A shell's surface area is pi*d*d. Each of its six curved patches occupies
one sixth of that area. Match each repeat to the source sheet's measured
width and height and sample the same coordinates for visual displacement.
"""
from collections import Counter
from functools import lru_cache
from math import pi, sqrt
import json

import numpy as np
from PIL import Image

import geometry
import kit
import nif
import shell_objects
import shell_streets

GATES=(9,11,13.5,16.5,20,24,29,35,43,52,64,78,95,116,142,174,212,260,318,389,476,581,710,865,1050,1280,1560,1900,2320,2830,3450,4210,5140,6270,7650,9330,11380,13880,16930,20650,25190)
FIRST=0xA00
RADIUS=64.
STEPS=46
OBJECTS=116
STEM="Pile"
# A radio and fan, a fridge, a wreck, a house, a block, quays and an estuary.
SURFACES=(
    (9., "Salvage", "junk", -1, 3.5),
    (13.5, "Furniture", "yard", -1, 6.8),
    (29., "District", "block", -1, 20.),
    (78., "Roofline", "scales", 0, 37.),
    (260., "CityBlocks", "scales", 1, 165.),
    (1050., "HarborFront", "scales", 2, 650.),
    (4210., "Coastline", "scales", 3, 2780.),
)
FAMILIES=("junk","furniture","vehicles","houses","blocks","districts","coast","region")


def label(i):
    return f"{STEM}{i:02d}"


def scale(i):
    lower=GATES[i]
    upper=GATES[i+1] if i+1<len(GATES) else 30600.
    diameter=sqrt(lower*upper)
    _,mat,stem,quad,width=next(v for v in reversed(SURFACES) if lower>=v[0])
    return diameter,mat,stem,quad,width


def unit(x):
    return x/np.maximum(1.e-15,np.linalg.norm(x,axis=-1,keepdims=True))


@lru_cache(maxsize=7)
def heights(stem,quad):
    """Source pixels only supply elevations to vertex calculations."""
    with Image.open(kit.ROOT/"art"/"shell"/(stem+"_h.png")) as f:
        values=np.asarray(f)
        if values.ndim==3:
            values=values[:,:,0]
    h,w=values.shape
    if quad<0:
        assert w==h*2
        return values
    assert h==w and w%2==0
    x,y=quad%2*(w//2),quad//2*(h//2)
    return values[y:y+h//2,x:x+w//2]


def sample(field,uv,step):
    # Integrate over the local mesh pitch. Repeat the footprint at edges
    # just as a BGSM with wrapping does. Neither image nor DDS is modified.
    h,w=field.shape
    total=np.zeros(len(uv),float)
    for u in (-.34,0.,.34):
        for v in (-.34,0.,.34):
            x,y=np.floor((uv+(u,v)*step)*(w,h)).astype(int).T
            total+=field[y%h,x%w]
    return total/(255.*9.)


@lru_cache(maxsize=1)
def topology():
    n=STEPS
    a=np.arange(n+1)*2-n
    u,v=np.meshgrid(a,a,indexing="xy")
    u,v=u.ravel(),v.ravel()
    points=[]
    for axis in range(3):
        for sign in (1,-1):
            xyz=np.stack((u,v*sign,np.full_like(u,n)),axis=1)
            xyz[:,2]*=sign
            points.append(np.roll(xyz,axis,axis=1))
    cube=np.vstack(points)
    unique,inv=np.unique(cube,return_inverse=True,axis=0)
    inv=inv.ravel()
    x=unique/n
    b,c=np.roll(x*x,1,axis=1),np.roll(x*x,2,axis=1)
    sphere=x*np.sqrt(1.-(b+c)*.5+b*c/3.)
    assert abs(np.linalg.norm(sphere,axis=1)-1.).max()<1.e-10
    # Alternate diagonals to avoid a preferred direction in the relief.
    cell=np.arange((n+1)**2).reshape(n+1,n+1)[:-1,:-1].ravel()
    even=((cell//(n+1)+cell%(n+1))%2==0)
    grid=np.where(even[:,None],(0,1,n+2,0,n+2,n+1),(0,1,n+1,1,n+2,n+1))
    tris=np.concatenate([grid+cell[:,None]+side*len(u) for side in range(6)]).reshape(-1,3)
    faces=inv[tris]
    edges=np.sort(np.vstack((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]])),axis=1)
    assert (np.unique(edges,axis=0,return_counts=True)[1]==2).all()
    return sphere,inv,tris,faces,np.stack((u,-v),axis=1)/(2*n)


def mantle(i):
    diameter,material,stem,quad,width=scale(i)
    height=width if quad>=0 else .5*width
    sphere,inv,tris,faces,grid=topology()
    repeats=diameter*sqrt(pi/6)/np.array([width,height])
    phases=np.array([[.03,.23],[.66,.53],[.47,.10],[.26,.72],[.12,.61],[.88,.35]])
    # Rotate each face around its normal, preserving metric grain. Use
    # deterministic phases so a swap only changes scale within a family.
    uv=[]
    for face,phase in enumerate(phases):
        angle=face*1.981+.13
        c,s=np.cos(angle),np.sin(angle)
        p=grid@np.array([[c,-s],[s,c]])
        p+=.004*np.sin(p[:,::-1]*18.35+face)
        uv.append(p*repeats+phase)
    uv=np.vstack(uv)
    depth=sample(heights(stem,quad),uv,repeats/STEPS)
    # Each edge has two texture charts. Weld the actual displaced positions
    # before rebuilding vertex normals, including triple junctions.
    h=np.bincount(inv,depth)/np.bincount(inv)
    amplitude=min(.075,max(.031,.185*width/diameter))
    radial=RADIUS*(1.006+amplitude*h)
    if GATES[i]>=4210.:
        # Fold ridges through cube seams in 3D. The split shoreline still
        # follows the source elevation texture at the smaller scale.
        x,y,z=sphere.T
        band=np.sin(8*x-3*z+1.2*np.sin(7*y))+.59*np.sin(13*y+5*z-2*x)
        fault=1.-np.abs(np.sin(12*z+3*y+1.4*np.sin(8*x)))
        radial+=RADIUS*(.041*(.5+.314*band)+.032*fault**2)
    xyz=sphere*radial[:,None]
    mesh=xyz[faces]
    flat=np.cross(mesh[:,1]-mesh[:,0],mesh[:,2]-mesh[:,0])
    normal=np.zeros_like(xyz)
    for j in range(3):
        np.add.at(normal,faces[:,j],flat)
    normals=unit(normal)[faces]
    dots=(normals*unit(flat)[:,None,:]).sum(2)
    crease=dots<.40
    if crease.any():
        normals[crease]=unit(normals+.8*unit(flat)[:,None,:])[crease]
    assert (unit(flat)*unit(mesh.mean(1))).sum(1).min()>.22
    tex=uv[tris]
    tex-=np.floor(tex.mean(axis=1))[:,None,:]
    return material,(mesh,tex,normals),radial,amplitude


@lru_cache(maxsize=2)
def templates(terrain=False):
    objects=[]
    for family in (FAMILIES[6:] if terrain else FAMILIES[:7]):
        small=family in FAMILIES[:3]
        maker=shell_objects.make if small else shell_streets.make
        for seed in range(16 if small else 12):
            p,q=maker('quays' if not terrain and family=='coast' else family,seed)
            extent=np.ptp(p,axis=(0,1))
            sides=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
            areas=np.linalg.norm(sides,axis=1)
            objects.append((family,seed,float(np.max(extent)),float(areas.min()),p,q,unit(sides)))
    return objects


@lru_cache(maxsize=1)
def scatter():
    # An equal-area spiral gives the same broad coverage to the poles.
    index=np.arange(OBJECTS)
    z=1.-(2.*index+1.)/OBJECTS
    phi=index*pi*(3.-sqrt(5.))
    span=np.sqrt(1.-z*z)
    direction=np.column_stack((span*np.cos(phi),span*np.sin(phi),z))
    close=np.argmax(direction@topology()[0].T,axis=1)
    return direction,close


def details(i,radial):
    diameter=scale(i)[0]
    factor=RADIUS*2/diameter
    terrain=GATES[i]>=4210.
    candidates=[row for row in templates(terrain) if .032<=row[2]/diameter<=.207 and row[3]*factor**2>.00145]
    if not candidates:
        raise ValueError(f"Missing in-scale details for {diameter}")
    # Bias toward a size legible at the expected camera distance. Do not
    # resize individual trucks, houses or bridges to force them to fit.
    weights=np.asarray([np.exp(-2.1*np.log(row[2]/((.161 if terrain else .117)*diameter))**2) for row in candidates])
    weights/=weights.sum()
    direction,closest=scatter()
    rows=[]
    mix=Counter()
    visible=0
    spans=[]
    for j,(axis,base) in enumerate(zip(direction,closest)):
        rng=np.random.default_rng(8021+j)
        a=unit(np.cross([0.,0.,1.],axis))
        b=np.cross(axis,a)
        frame=np.column_stack((a,b,axis))
        for attempt in range(12):
            family,seed,width,_,p,q,flat=candidates[rng.choice(len(candidates),p=weights)]
            tilt=min(48.,24.+4.*attempt)
            if terrain:
                tilt=48.+min(14.,attempt*3.)
            rot=frame@kit.rz(rng.uniform(-180.,180.))@kit.rx(rng.uniform(-tilt,tilt))@kit.ry(rng.uniform(-12.,12.))
            xy=p@rot.T*factor
            up=xy@axis
            rise=np.ptp(up)
            depth=min(10.85,.82*rise) if terrain else min(7.7,.65*rise)
            # Solve the radial intersection, including the lateral span.
            # At least one point actually enters the innermost support.
            lateral_sq=(xy*xy).sum(2)-up*up
            seat_r=64.12
            if terrain:
                # Measure the actual welded contact under the deepest point
                # so a small piece can bed into a raised fold without sinking.
                nearest_idx=np.unravel_index(up.argmin(),up.shape)
                normal=unit(xy[nearest_idx]+radial[base]*axis)
                foot=np.argmax(topology()[0]@normal)
                seat_r=max(64.12,radial[foot]-.64)
            seat=(np.sqrt(seat_r**2-lateral_sq)-up).max()
            anchor=min(radial[base]+depth-up.max(),seat)
            if terrain:
                # Keep the full irregular silhouette inside the bounds used
                # for the round carrier, including longer off-axis teeth.
                anchor=min(anchor,(np.sqrt(81.45**2-lateral_sq)-up).min())
            points=xy+anchor*axis
            radii=np.linalg.norm(points,axis=2)
            assert radii.min()<seat_r+.01
            if radii.max()>radial[base]+.45:
                visible+=1
                break
        normals=np.repeat((flat@rot.T)[:,None,:],3,axis=1)
        rows.append((points,q,normals))
        mix[family]+=1
        spans.append(width)
    return tuple(np.concatenate(c) for c in zip(*rows)),mix,visible,spans


class Shell(kit.Model):
    def __init__(self,index):
        super().__init__(label(index))
        self.index=index
        self.material,self.base,radial,amplitude=mantle(index)
        self.props,mix,visible,spans=details(index,radial)
        diameter,_,stem,quad,width=scale(index)
        upper=GATES[index+1] if index+1<len(GATES) else 30600
        edge_error=max(upper/diameter-1.,1.-GATES[index]/diameter)
        self.info={"name":self.name,"form":FIRST+index,"from_m":GATES[index],"reference_m":round(diameter,3),
                   "material":self.material,"tile_m":[width,width if quad>=0 else width*.5],
                   "height":stem+"_h.png","quadrant":quad,"max_scale_step_error":round(edge_error,4),
                   "relief_fraction":round(amplitude,4),
                   "welded_radius":[float(radial.min()),float(radial.max())],
                   "details":dict(mix),"exposed_tips":visible,
                   "object_span_m":[round(min(spans),3),round(max(spans),3)]}

    def tris(self):
        for k,data in ((self.material,self.base),("HarborTown",self.props)):
            for j in range(0,len(data[0]),18000):
                yield k,tuple(a[j:j+18000] for a in data)


def build():
    report=[]
    for i in range(len(GATES)):
        mesh=Shell(i)
        raw=mesh.compile()
        obj=nif.Nif(raw)
        assert obj.write()==raw
        batches=[v for typ,v in zip(obj.types,obj.b) if typ=="BSTriShape"]
        counts=[kit.struct.unpack_from("<I",v,108)[0] for v in batches]
        assert counts==[len(t[0]) for k,t in mesh.tris()]
        assert len(batches)<=5 and sum(counts)<=60000
        bounds=max(np.linalg.norm(t[0],axis=2).max() for _,t in mesh.tris())
        assert 64.<bounds<82. and mesh.info["exposed_tips"]>=.96*OBJECTS, (mesh.name,bounds,mesh.info)
        output=kit.put(kit.DATA/"Meshes"/kit.MOD/(mesh.name+".nif"),raw)
        report.append(dict(mesh.info,sha256=kit.sha(output),draws=len(counts),
                           triangles=sum(counts),outer=round(float(bounds),4)))
        print(mesh.name,GATES[i],mesh.material,sum(counts),mesh.info["details"],flush=True)
    kit.save(kit.QA/"shells.json",report)


if __name__=="__main__":
    build()
