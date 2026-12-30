"""Assemble the two DLC pairs with the same pivots, ground and split borders."""
from collections import Counter, defaultdict
from types import SimpleNamespace

import numpy as np

import dlc_terrain
import dlc_ground
import dlc_landmarks
import harbor_city as city
from world_zones import Atlas


def piece(stage, index, lot, title, pickup=None):
    name=f"Map{stage}Lot{index:04d}"
    data=city.chunks(lot.chunks)
    lo,hi=city.extent(data)
    origin=[round(float(x),4) for x in ((lo[0]+hi[0])*.5,(lo[1]+hi[1])*.5,lo[2])]
    model=city.Packed(name,city.centre(data,origin))
    model.origin=origin
    mode="City" if stage.endswith("City") else "Relief"
    plan=SimpleNamespace(stage=mode)
    model.mount=city.mount_copy(plan,lot,name,data,origin)
    model.pickup=pickup or dict(index=index,title=title)
    samples=model.pickup.get("contacts",[origin])
    if min(max(abs(x) for x in p[:2]) for p in samples)>12180.+560.:
        raise ValueError(f"Unreachable pickup {name} at {origin}")
    return model


def make(stage, summary, data=None):
    detailed=stage.endswith("City")
    mode="City" if detailed else "Relief"
    region=stage[:-len(mode)]
    terrain=dlc_terrain.load(region,data)
    prepared=dlc_ground.palette(region,terrain)
    yield from dlc_ground.make(region,mode,terrain,prepared=prepared)
    survey=dlc_landmarks.load(region,data)
    buildings=list(dlc_landmarks.architecture(region,terrain,detailed=detailed,survey=survey))
    summary["survey"]=dict(sorted(Counter(site["key"] for site in buildings).items()))
    summary["transform"]=[*map(float,terrain.center),float(terrain.scale)]
    road=list(dlc_landmarks.roads(region,terrain,detailed=detailed,survey=survey))
    if detailed:
        for i,mesh in enumerate(road):
            mesh.name=f"Map{stage}Route{i}"
            yield mesh
        for index,bldg in enumerate(buildings):
            lot=city.Lot()
            lot.add("HarborTown",bldg["data"])
            yield piece(stage,index,lot,bldg["title"])
        return
    atlas=Atlas(region,terrain.center,terrain.scale,data)
    lotmap=defaultdict(city.Lot)
    bed=city.cut_ground(lotmap,prepared,atlas)
    bed.name=f"Map{stage}TidalBed"
    yield bed
    for i,mesh in enumerate(city.cut_roads(lotmap,road,atlas)):
        mesh.name=f"Map{stage}Rim{i}"
        yield mesh
    xy=[(b["x"],b["y"]) for b in buildings]
    for key,rows in atlas.groups(xy,bound=None):
        for row in rows:
            lotmap[0,*key].add("HarborTown",buildings[row]["data"])
    summary["zones"]=atlas.summary()
    for index,key in enumerate(sorted(lotmap)):
        pickup=atlas.pickup(key[1:],index)
        yield piece(stage,index,lotmap.pop(key),pickup["title"],pickup)
