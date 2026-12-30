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
    land: object = None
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


def close_section(mounted,lot,origin,base_z):
    """Break away a block of earth along the exact surveyed group boundary.

    Every vertex on the lower skin moves toward a common apex below the
    section. Projected back along those rays, each triangle has its original
    footprint. This leaves even thin necks, lake holes and separate islands
    intact. The upper map and its contact locations never move.
    """
    from harbor_pin_relief import TILES
    top,wall=lot.land
    xyz=top.reshape(-1,3)
    xy=xyz[:,:2]
    center=(xy.min(0)+xy.max(0))*.5
    span=max(np.ptp(xy,axis=0))
    depth=BED-base_z
    assert span>0 and depth>0
    # Coherent variation across repeated corners, including islands. A
    # deeper displaced root and small ridges break the cut on long banks.
    offset=np.sin(center[0]*.0103+center[1]*.0021)
    def fault(points):
        x,y=((points-center)/span).T
        crease=np.abs(np.sin(9*x+4*y+1.42*np.sin(5*y+offset)))
        grain=np.sin(32*y-13*x+offset)+.5*np.cos(51*x+18*y-offset)
        return -.82*(x*x+y*y)+.24*crease+.089*grain+.163*np.sin(3*x+6*y)
    v=fault(xy)
    lo,delta=v.min(),max(1.e-7,np.ptp(v))
    taper=.191+.034*offset
    def breakaway(points):
        f=np.clip(1.-.62*((lo+delta)-fault(points))/delta,.38,1.)
        return np.column_stack((points-(points-center)*(taper*f[:,None]),BED-depth*f))
    floor=breakaway(xy).reshape(top.shape)[:,::-1]
    a,b=wall.transpose(1,0,2).copy()
    a[:,2]=b[:,2]=BED
    c,d=breakaway(b[:,:2]),breakaway(a[:,:2])
    side=np.stack((a,d,c,a,c,b),axis=1).reshape(-1,3,3)
    points=np.concatenate((floor,side))
    local=(points-origin).astype('f4').astype(float)
    normals=np.cross(local[:,1]-local[:,0],local[:,2]-local[:,0])
    lengths=np.linalg.norm(normals,axis=1)
    if not (lengths>.001).all():
        raise ValueError("Degenerate district base")
    # An undercut can face sideways. Check winding against the apex
    # instead of rejecting an overhang by the sign of its Z normal.
    apex=np.r_[center,BED-depth/taper]-origin
    assert (np.einsum("ij,ij->i",normals[:len(floor)],apex-local[:len(floor),0])>0).all()
    normals=np.repeat((normals/lengths[:,None])[:,None,:],3,axis=1)
    def tex(tile,uv):
        return (TILES[tile]+np.asarray(uv))/(8,4)
    bottomUV=tex("Rock",((.05,.93),(.95,.93),(.49,.07)))
    walls=np.tile(np.array(((.04,.04),(.04,.96),(.96,.96),(.04,.04),(.96,.96),(.96,.04))),(len(a),1,1))
    walls[:,1,1]=.04+.92*(BED-d[:,2])/depth
    walls[:,2,1]=walls[:,4,1]=.04+.92*(BED-c[:,2])/depth
    uv=np.concatenate((np.tile(bottomUV,(len(floor),1,1)),tex("Rock",walls).reshape(-1,3,2)))
    out=dict(mounted)
    more=points,uv,normals
    old=out.get("HarborTown")
    out["HarborTown"]=more if old is None else tuple(np.concatenate(v) for v in zip(old,more))
    return out


def mount_copy(plan,lot,name,data,origin):
    """Give each pickup its own silhouette without moving a street, roof or tire."""
    import harbor_pin_detail as detail
    import harbor_pin_relief as relief

    lo,hi=extent(data)
    width=max(float(hi[0]-lo[0]),float(hi[1]-lo[1]))
    height=float(hi[2]-lo[2])
    assert width>0. and height>=0., name
    if height<1.e-5:
        # Two small deck panels on the Castle coast consist of one quad.
        # Keep the original top boards. Close their cut sides on the pin
        # with a timber rim and galvanized base, seated at the local origin.
        assert set(data)=={"HarborTown"} and len(data["HarborTown"][0])==2
        top=np.unique(data["HarborTown"][0].reshape(-1,3),axis=0)
        assert len(top)==4
        angle=np.arctan2(top[:,1]-origin[1],top[:,0]-origin[0])
        top=top[angle.argsort()]
        brace=top-(0,0,width*.07)
        bottom=top-(0,0,width*.29)
        draft=relief._Detail(origin)
        relief._ring(draft,brace,top,"Steel")
        relief._ring(draft,bottom,brace,"Wood")
        draft.face("Rust",bottom[::-1])
        result=Packed(name+"Pin",centre(draft.append(data),np.r_[origin[:2],bottom[:,2].min()]))
        result.treatment=dict(architecture=0,geology=len(draft.points),
                              vertical_scale=1.,base_depth=round(float(width*.29),5))
        return result
    level=plan.stage
    mounted=data.copy()
    detail_count=0
    if lot.features:
        additions=harbor_mesh.Batch(name+"Pin",level)
        detail_count=detail.append_details(plan,lot,additions)
        if additions.rows:
            extra=additions.seal().data
            assert len(extra[0])==detail_count
            current=mounted.get("HarborTown")
            mounted["HarborTown"]=extra if current is None else tuple(
                np.concatenate(a) for a in zip(current,extra))
    grounded=level=="Relief" and (lot.land is not None or relief.has_footing(plan,lot))
    # Z alone may be exaggerated on the rolling miniature. XY, material phase
    # and the course meshes stay identical at every map scale. The wall is
    # calculated from the actual perimeter, including ponds and islands.
    target=.335 if grounded else .30
    # Very flat outcrops need a taller silhouette. Keep vehicle proportions
    # and recognizable landmarks close to the survey.
    rock=bool(lot.features) and all(f.title in ("Granite ledge","Boulder pile") for f in lot.features)
    limit=1.64 if grounded else 2.15 if rock or not lot.features else 1.25
    zscale=max(1.,min(limit, target*width/height))
    lift=max(.052*width/zscale,target*width/zscale-height) if grounded else 0.
    depth=0
    if level=="Relief":
        before=sum(len(arr[0]) for arr in mounted.values())
        if lot.land is not None:
            mounted=close_section(mounted,lot,origin,origin[2]-lift)
        else:
            mounted=relief.add_relief(plan,lot,mounted,origin,
                                      base_z=origin[2]-lift if grounded else None)
        depth=sum(len(arr[0]) for arr in mounted.values())-before
        assert depth>=0
        if grounded:
            assert depth and abs(extent(mounted)[0][2]-origin[2]+lift)<.001, name
    # A standalone bridge panel can acquire a lower underside when the
    # rail is added. Its new local bottom is the mounting point.
    tuck=0.
    if not grounded and depth:
        tuck=max(0.,float(origin[2]-extent(mounted)[0][2]))
    if not (detail_count or depth or lift or zscale>1.01):
        return None
    out={}
    for key,(points,uv,n) in mounted.items():
        xyz=points-np.array([origin[0],origin[1],origin[2]-lift-tuck])
        xyz[:,:,2]*=zscale
        if zscale!=1.:
            n=n.copy()
            normal=n[:,:,:3]
            normal[:,:,2]/=zscale
            normal/=np.linalg.norm(normal,axis=2,keepdims=True)
        out[key]=(xyz,uv,n)
    result=Packed(name+"Pin",out)
    result.treatment=dict(architecture=int(detail_count),geology=int(depth),
                          vertical_scale=round(zscale,6),base_depth=round(lift*zscale,5),
                          deck_underside=round(tuck*zscale,5))
    if level=='Relief' and lot.land is not None:
        result.treatment['fracture_triangles']=len(lot.land[0])
    return result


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
    model.mount=mount_copy(plan,lot,name,data,origin)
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
    lot.land=(points[faces[indices]],points[np.asarray(edges)])
    a,b=lot.land[1].transpose(1,0,2)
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


def cut_ground(lots_by_key,prepared,atlas=None):
    points,faces,tags,uv,normals,water=prepared[:6]
    centres=points[faces,:2].mean(1)
    working=np.flatnonzero(~water & (np.max(abs(centres),axis=1)<=ground.PLAY))
    size=np.array([kit.SIZE[k] for k in tags])
    uv=uv*(1.,-1.)/size[:,None,None]
    uv-=np.floor(uv.mean(1))[:,None,:]
    count=0
    partition=atlas.groups if atlas else groups
    for key,idx in partition(centres[working]):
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


def cut_roads(lots_by_key,models,atlas=None):
    import harbor_coast
    rim=defaultdict(list)
    for m in models:
        for k,arr in m.tris():
            # Keep both triangles of a deck quad on the same side of a bite.
            if k=="HarborTown" and hasattr(m,"data"):
                xyz=arr[0]
                xy=xyz[:,:,:2].mean(1)
                extent=np.ones(len(xy),int)
                # Batch.face is a triangle fan. Keep adjacent halves of
                # a deck together even if a border runs through the seam.
                same=(xyz[1:,0]==xyz[:-1,0]).all(1)&(xyz[1:,1]==xyz[:-1,2]).all(1)
                seam=np.flatnonzero(same)
                if len(seam):
                    xy[seam]=xy[seam+1]=(xyz[seam,:,:2].sum(1)+xyz[seam+1,2,:2])/4.
            else:
                batches=m.parts[k]
                xy=np.asarray([a[:,:2].mean(0) for a,_,_ in batches])
                extent=[len(a)-2 for a,_,_ in batches]
                xy=np.repeat(xy,extent,axis=0)
            assert len(xy)==len(arr[0])
            # Surface tiling follows Commonwealth dimensions on both maps.
            # Fitting long street faces into an atlas slot would stretch them.
            real_surface=k in ground.STREET_PITCH or k in ("HarborAsphalt","HarborPaving")
            town=None if real_surface else harbor_coast.town(k,arr[1],extent)
            partition=atlas.groups if atlas else groups
            for key,rows in partition(xy):
                if key is None:
                    rim[k].append(tuple(a[rows] for a in arr))
                elif real_surface or harbor_coast.keep_repeat(m.name,k,arr[1][rows],arr[2][rows]):
                    lots_by_key[(0,*key)].add(k,tuple(a[rows] for a in arr))
                else:
                    lots_by_key[(0,*key)].add("HarborTown",(arr[0][rows],town[rows],arr[2][rows]))
    if rim:
        yield Packed("MapReliefRim",chunks(rim))


def make(stage,survey,ter,inventory,prepared,catalog,summary,*,plan=None,data=None):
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
        from world_zones import Atlas
        x0,y0,k=ground.TRANSFORM[stage]
        atlas=Atlas("Commonwealth",(x0,y0),k,data)
        yield cut_ground(lotmap,prepared,atlas)
        yield from cut_roads(lotmap,route,atlas)
    if plan is None:
        plan=lots.Plan(stage,survey,ter,inventory).arrange()
    lots.traffic.settle(plan,route)
    del route
    gc.collect()
    summary["survey"]=dict(sorted(plan.counts.items()))
    if plan.counts["unresolved_wings"]:
        raise RuntimeError("Unassigned building footprint")
    if stage=="Relief":
        xy=[plan.xy(f.x,f.y) for f in plan.features]
        for key,rows in atlas.groups(xy,bound=None):
            lotmap[(0,*key)].features.extend(plan.features[i] for i in rows)
        summary["zones"]=atlas.summary()
    else:
        for i,f in enumerate(plan.features):
            x,y=plan.xy(f.x,f.y)
            if f.unique:
                key=(3,i,0)
            else:
                pitch=712. if max(abs(x),abs(y))<=ground.PLAY else 1350.
                key=(int(pitch>1000),*grid(x,y,pitch))
            lotmap[key].features.append(f)
    assert 0<len(lotmap)<=4096
    print(stage,len(lotmap),"lots",summary["survey"],flush=True)
    for idx,key in enumerate(sorted(lotmap)):
        model=assemble_lot(plan,lotmap.pop(key),idx)
        if stage=="Relief":
            model.pickup=atlas.pickup(key[1:],idx)
        yield model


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
