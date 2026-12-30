"""Prepare removable Boston blocks and coast tiles for the two scale cells.

Only newly authored geometry is serialized. Installed building paths stay in
the yard plugin. Every moving miniature shares its pivot with the stationary
lot and the matching set of enable-parented exterior references.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from math import floor
import gc
import numpy as np

import kit
import commonwealth_survey
import commonwealth_terrain
import harbor_buildings
import harbor_blend
import harbor_ground as ground
import harbor_lots as lots
import harbor_materials
import harbor_mesh
import harbor_native
import harbor_roads as roads
import harbor_skin as skin


@dataclass
class Lot:
    features: list = field(default_factory=list)
    chunks: dict = field(default_factory=lambda: defaultdict(list))

    def add(self,key,arr):
        assert len(arr[0])
        self.chunks[key].append(arr)

    def title(self,stage,xy):
        if self.features:
            major=max(self.features,key=lambda f:(f.unique,-f.cluster,f.width))
            if major.unique or stage=="City":
                return major.title
            return lots.district(major.x,major.y)
        cx,cy,s=ground.TRANSFORM[stage]
        return lots.district(cx+xy[0]/s,cy+xy[1]/s)+" Terrain"


class Packed(kit.Model):
    def __init__(self,name,data):
        super().__init__(name)
        self.geometry=data
        self.plate=None
        self.instances=[]

    def tris(self):
        for key,arr in self.geometry.items():
            for i in range(0,len(arr[0]),19000):
                yield key,tuple(a[i:i+19000] for a in arr)

    def bounds(self):
        low,high=extent(self.geometry)
        return np.r_[np.floor(low),np.ceil(high)].astype(int).tolist()


def extent(data):
    return (np.min([a.min((0,1)) for a,_,_ in data.values()],axis=0),
            np.max([a.max((0,1)) for a,_,_ in data.values()],axis=0))


def centre(data,origin):
    return {k:(xyz-origin,uv,n) for k,(xyz,uv,n) in data.items()}


def chunks(parts):
    return {k:(tuple(np.concatenate(a) for a in zip(*v)) if len(v)>1 else v[0])
            for k,v in parts.items() if v}


def foundation():
    """Tiny buried parent where all visible parts belong to game references."""
    m=kit.Model("Socket")
    m.phase=kit.V(0.,0.)
    m.face("HarborRock",[(0.,0.,-2.),(2.,0.,-2.),(0.,2.,-2.)])
    return dict(m.tris())


def assemble_lot(plan,lot,index):
    name=f"Map{plan.stage}Lot{index:04d}"
    installed=[]
    hidden=[]
    data=chunks(lot.chunks)
    plate=data.copy()
    if lot.features:
        mesh=harbor_mesh.Batch(name,plan.stage)
        for f in lot.features:
            hidden.extend(plan.draw(mesh,f))
            installed.extend(f.instances)
        geo=mesh.seal().data
        show=np.ones(len(geo[0]),bool)
        for low,high in hidden:
            show[low:high]=False
        old=data.get("HarborTown")
        if old is not None:
            geo=tuple(np.concatenate(a) for a in zip(geo,old))
            show=np.r_[show,np.ones(len(old[0]),bool)]
        data["HarborTown"]=geo
        if show.any():
            plate["HarborTown"]=tuple(v[show] for v in geo)
        else:
            plate.pop("HarborTown",None)
    lo,hi=extent(data)
    origin=[round(float(x),4) for x in ((lo[0]+hi[0])*.5,(lo[1]+hi[1])*.5,lo[2])]
    model=Packed(name,centre(data,origin))
    model.origin=origin
    model.pickup={"index":index,"title":lot.title(plan.stage,origin[:2])}
    if installed:
        model.instances=installed
        model.plate=Packed(name+"Floor",centre(plate,origin) if plate else foundation())
    return model


def grid(x,y,pitch):
    return floor(x/pitch),floor(y/pitch)


PITCH=ground.PLAY/14.
BED=1.24


def groups(xy):
    labels=np.floor(xy/PITCH).astype(np.int32)
    valid=np.abs(xy).max(1)<=ground.PLAY
    code=np.where(valid,(labels[:,0]+32)*64+labels[:,1]+32,-1)
    order=np.argsort(code,kind="stable")
    for rows in np.split(order,np.flatnonzero(np.diff(code[order]))+1):
        if not len(rows):
            continue
        i=rows[0]
        yield tuple(map(int,labels[i])) if valid[i] else None,rows


def _land_chunk(lot,faces,points,uv,normals,tags,indices,edges):
    import harbor_coast
    # Keep every drawn face and its smoothed corner normal. Only the
    # perimeter of a bite receives a vertical edge down to the tidal bed.
    for k in np.unique(tags[indices]):
        ids=indices[tags[indices]==k]
        n=normals[ids]
        if str(k) in harbor_blend.HARD:
            n=n[:,:,:3]
        lot.add(str(k),(points[faces[ids]],uv[ids],n))
    if not edges:
        return
    a,b=points[np.asarray(edges)].transpose(1,0,2)
    c,d=b.copy(),a.copy()
    c[:,2]=d[:,2]=BED
    delta=b-a
    length=np.linalg.norm(delta[:,:2],axis=1)
    n=np.column_stack((delta[:,1],-delta[:,0],np.zeros(len(a))))/length[:,None]
    pair=np.stack((a,d,c,a,c,b),axis=1).reshape(-1,3,3)
    start=length*0.
    left=np.column_stack((start,(BED-a[:,2])/325.))
    right=np.column_stack((length/325.,(BED-b[:,2])/325.))
    q=np.column_stack((length/325.,start))
    p=q*0.
    tx=np.stack((left,p,q,left,q,right),axis=1).reshape(-1,3,2)
    normals=np.repeat(n,6,axis=0).reshape(-1,3,3)
    good=np.linalg.norm(np.cross(pair[:,1]-pair[:,0],pair[:,2]-pair[:,0]),axis=1)>.003
    good&=abs(np.linalg.det(np.diff(tx.astype(np.float16).astype(float),axis=1)))>1e-12
    if good.any():
        tx=harbor_coast.town("HarborRock",tx,np.full(len(a),2))
        lot.add("HarborTown",(pair[good],tx[good],normals[good]))


def cut_ground(lots_by_key,prepared):
    points,faces,tags,uv,normals,water=prepared[:6]
    centres=points[faces,:2].mean(1)
    working=np.flatnonzero(~water & (np.max(abs(centres),axis=1)<=ground.PLAY))
    size=np.array([kit.SIZE[k] for k in tags])
    uv=uv*(1.,-1.)/size[:,None,None]
    uv-=np.floor(uv.mean(1))[:,None,:]
    count=0
    for key,idx in groups(centres[working]):
        assert key is not None
        sel=working[idx]
        count+=len(sel)
        edges=set()
        for a,b,c in faces[sel].tolist():
            for x,y in ((a,b),(b,c),(c,a)):
                if (y,x) in edges:
                    edges.remove((y,x))
                else:
                    edges.add((x,y))
        _land_chunk(lots_by_key[(0,*key)],faces,points,uv,normals,tags,sel,sorted(edges))
    assert count==len(working)
    bed=kit.Model("MapReliefTidalBed")
    bed.phase=kit.V(0.,0.)
    edge=ground.PLAY+840.
    from types import SimpleNamespace
    corners=np.asarray([(-edge,-edge,BED),(edge,-edge,BED),(edge,edge,BED),(-edge,edge,BED)])
    bed.face("HarborWater",corners,ground._uv(SimpleNamespace(stage="Relief",points=corners),0))
    return bed


def cut_roads(lots_by_key,models):
    import harbor_coast
    rim=defaultdict(list)
    for m in models:
        for k,arr in m.tris():
            # Keep both triangles of a deck quad on the same side of a bite.
            batches=m.parts[k]
            xy=np.asarray([a[:,:2].mean(0) for a,_,_ in batches])
            extent=[len(a)-2 for a,_,_ in batches]
            xy=np.repeat(xy,extent,axis=0)
            assert len(xy)==len(arr[0])
            # Surface tiling follows Commonwealth dimensions on both maps.
            # Fitting long street faces into an atlas slot would stretch them.
            real_surface=k in ground.STREET_PITCH or k in ("HarborAsphalt","HarborPaving")
            town=None if real_surface else harbor_coast.town(k,arr[1],extent)
            for key,rows in groups(xy):
                if key is None:
                    rim[k].append(tuple(a[rows] for a in arr))
                elif real_surface or harbor_coast.keep_repeat(m.name,k,arr[1][rows],arr[2][rows]):
                    lots_by_key[(0,*key)].add(k,tuple(a[rows] for a in arr))
                else:
                    lots_by_key[(0,*key)].add("HarborTown",(arr[0][rows],town[rows],arr[2][rows]))
    if rim:
        yield Packed("MapReliefRim",chunks(rim))


def make(stage,survey,ter,inventory,prepared,catalog,summary,*,plan=None):
    stage=ground._stage(stage)
    fixed=skin.make(stage,ter,catalog,prepared=prepared)
    for m in fixed:
        yield m
    del fixed
    gc.collect()
    lotmap=defaultdict(Lot)
    route=roads.make(stage,survey,ter)
    if stage=="City":
        yield from route
    else:
        yield cut_ground(lotmap,prepared)
        yield from cut_roads(lotmap,route)
    if plan is None:
        plan=lots.Plan(stage,survey,ter,inventory).arrange()
    lots.traffic.settle(plan,route)
    del route
    gc.collect()
    summary["survey"]=dict(sorted(plan.counts.items()))
    if plan.counts["unresolved_wings"]:
        raise RuntimeError("Unassigned building footprint")
    for i,f in enumerate(plan.features):
        x,y=plan.xy(f.x,f.y)
        if stage=="City" and f.unique:
            key=(3,i,0)
        elif stage=="City":
            # The urban core has finer pickups than the far treeline.
            pitch=712. if max(abs(x),abs(y))<=ground.PLAY else 1350.
            key=(int(pitch>1000),*grid(x,y,pitch))
        else:
            key=(0,*grid(x,y,PITCH))
        lotmap[key].features.append(f)
    assert 0<len(lotmap)<=4096
    print(stage,len(lotmap),"lots",summary["survey"],flush=True)
    for idx,key in enumerate(sorted(lotmap)):
        yield assemble_lot(plan,lotmap.pop(key),idx)


def terrain_layers(stage,ter,catalog):
    import harbor_coast
    points,faces,tags,uv,normals,water=skin.palette(stage,ter,catalog)
    if stage=="Relief":
        centres=points[faces,:2].mean(1)
        working=np.flatnonzero(~water & (np.max(abs(centres),axis=1)<=ground.PLAY))
        tags,uv=harbor_coast.land(points,faces,tags,uv,working,PITCH)
    prepared=points,faces,tags,uv,normals,water
    return harbor_blend.finish(stage,catalog,prepared,PITCH)


def context(data=None):
    skin.bindings.clear()
    bounds=ground.SURVEY_BOUNDS
    ter=commonwealth_terrain.load(data,bounds=bounds)
    catalog=harbor_native.load(data,bounds=bounds)
    inventory=harbor_buildings.load(data)
    prepared={stage:terrain_layers(stage,ter,catalog) for stage in ground.TRANSFORM}
    harbor_materials.register_native(skin.bindings,catalog)
    return commonwealth_survey.load(data),ter,inventory,prepared,catalog
