"""Partition each board by actual WRLD regions and native exterior sub-blocks.

Nothing in this module reassigns regions in a player's game. Only metadata
from the user's installed masters is read, and only at package build time.
"""
from dataclasses import dataclass
import os
from pathlib import Path
from collections import defaultdict
import numpy as np

from commonwealth_survey import DEFAULT_DATA
from esm import recs, subs

# Small district and settlement boundaries win over larger, overlapping
# environment regions. Order is significant in the overlap around C.I.T.
DISTRICTS = {
    "BostonCommon":"Boston Common", "CIT":"C.I.T.", "NorthEnd":"North End",
    "BeaconHill":"Beacon Hill", "Financial":"Financial District",
    "Theater":"Theater District", "Waterfront":"Waterfront",
    "Esplanade":"Esplanade", "BackBay":"Back Bay", "Fens":"The Fens",
    "Charlestown":"Charlestown", "Cambridge":"Cambridge", "SouthBoston":"South Boston",
}
NAMED = {
    "Commonwealth": {
        **{"MapDistrict"+k:v for k,v in DISTRICTS.items()},
        "WorkshopSanctuary":"Sanctuary Hills", "Lexington":"Lexington",
        "FortHagen":"Fort Hagen", "RegionCollegeSquare":"College Square",
        "RegionGeneralAtomicsGalleria":"General Atomics Galleria",
        "AudioExtBostonAirportBoS":"Boston Airport",
        "RegionGreaterMassBloodClinic":"Greater Mass Blood Clinic",
        "JamaicaPlainRegion":"Jamaica Plain", "HubCityRegion":"Hub City",
        "UniversityPointRegion":"University Point", "BorderNahant":"Nahant",
    },
    "Harbor": {
        "FarHarborRegion":"Far Harbor", "DLC03CliffsEdgeRegion":"Cliff's Edge",
        "DLC03NorthEastHarbor":"Northeast Harbor", "DLC03ExtFarHarborAcadiaAUDIO":"Acadia",
        "DLC03ExtFarHarborGlowingSeaAUDIO01":"The Nucleus",
        "DLC03ExtFarHarborGlowingSeaAUDIO02":"The Fog",
    },
    "Nuka": {
        "DLC04AudioExtNukaWorldInnerNukaTown":"Nuka-Town USA",
        "DLC04AudioExtNukaWorldInnerKiddie":"Kiddie Kingdom",
        "DLC04AudioExtNukaWorldInnerWestern":"Dry Rock Gulch",
        "DLC04AudioExtNukaWorldInnerGalactic":"Galactic Zone",
        "DLC04AudioExtNukaWorldInnerSafari":"Safari Adventure",
        "DLC04ParkShared01":"North Park", "NukaWorldJunkyard":"Nuka-World Junkyard",
        "NukaTransit":"Nuka-Station",
    },
}
WIDE = {
    "Commonwealth": {
        "AudioExtGlowingSeaAUDIO":"Glowing Sea", "AudioExtDowntownAUDIO":"Greater Boston",
        "AudioExtForestNorthernAUDIO":"Northern Forest",
        "AudioBlastedForestAUDIO":"Blasted Forest", "AudioExtMarshAUDIO":"Southern Marsh",
        "AudioExtCoastalAUDIO":"Coast", "CoastalRegion":"Eastern Shore",
    },
    "Harbor": {
        "DLC03ExtFarHarborInlandAUDIO":"Island Interior",
        "DLC03ExtFarHarborCoastAUDIO":"Island Coast",
    },
    "Nuka": {
        "DLC04AudioExtNukaWorldInner":"Park Grounds",
        "DLC04AudioExtNukaWorldOuter":"Park Outskirts",
    },
}
WORLD = {"Commonwealth":("Fallout4.esm",0x3C,"Border"),
         "Harbor":("DLCCoast.esm",0x01000B0F,"DLC03BorderRegion"),
         "Nuka":("DLCNukaWorld.esm",0x0100290F,"DLC04NukaBorderDUPLICATE000")}
CELL = 4096
SUB_BLOCK = 8*CELL
FALLBACK = {"Commonwealth":"Commonwealth","Harbor":"The Island","Nuka":"Nuka Wastes"}


def read(region, data=None):
    filename, world, border = WORLD[region]
    path = Path(data or os.environ.get("FALLOUT4_DATA") or DEFAULT_DATA)
    if path.is_file():
        path = path.parent
    wanted = set(NAMED[region]) | set(WIDE[region]) | {border}
    polygons = {}
    for sig, fid, flags, version, record in recs(path/filename,["REGN"]):
        if flags & 0x20:
            continue
        fields=list(subs(record))
        meta=dict(fields)
        key=meta.get("EDID",b"").rstrip(b"\0").decode("ascii")
        if key not in wanted or int.from_bytes(meta.get("WNAM",b""),"little")!=world:
            continue
        loops=[np.frombuffer(b,"<f4").astype(float).reshape(-1,2) for k,b in fields if k=="RPLD"]
        if not loops or key in polygons or any(len(a)<3 or not np.isfinite(a).all() for a in loops):
            raise ValueError("Invalid regional boundary for "+key)
        polygons[key]=tuple(loops)
    if wanted-polygons.keys():
        raise ValueError(f"Missing {filename} regions: {sorted(wanted-polygons.keys())}")
    return polygons


def inside(points, loops):
    """Parity within each outline, union between authored region areas."""
    hit = np.zeros(len(points),bool)
    for poly in loops:
        lo,hi=poly.min(0),poly.max(0)
        ids=np.flatnonzero(((points>=lo)&(points<=hi)).all(axis=1))
        if not len(ids):
            continue
        x,y=points[ids].T
        mask=np.zeros(len(ids),bool)
        x0,y0=poly[-1]
        for x1,y1 in poly:
            if y1!=y0:
                mask ^= ((y0>y)!=(y1>y)) & (x < x0+(y-y0)*(x1-x0)/(y1-y0))
            x0,y0=x1,y1
        hit[ids]|=mask
    return hit


def label(x,y):
    return f"{'E' if x>=0 else 'W'}{x+1 if x>=0 else -x} {'N' if y>=0 else 'S'}{y+1 if y>=0 else -y}"


@dataclass(frozen=True)
class Zone:
    name:str
    edid:str
    subblock:tuple


class Atlas:
    def __init__(self, region, center, scale, data=None):
        self.region=region
        self.center=np.asarray(center,float)
        self.scale=float(scale)
        self.shapes=read(region,data)
        self.keys=[""]+list(NAMED[region])+list(WIDE[region])
        self.contacts=defaultdict(list)
        self.samples=defaultdict(int)

    def zone(self,key):
        index,x,y=key
        edid=self.keys[index]
        if edid in NAMED[self.region]:
            return Zone(NAMED[self.region][edid],edid,())
        name=WIDE[self.region].get(edid,FALLBACK[self.region])
        return Zone(name+"  "+label(x,y),edid,(x,y))

    def keys_for(self,xy):
        points=np.asarray(xy).reshape(-1,2)/self.scale+self.center
        ids=np.zeros((len(points),3),np.int32)
        ids[:,1:]=np.floor(points/SUB_BLOCK).astype(np.int32)
        for i in range(len(self.keys)-1,0,-1):
            ids[inside(points,self.shapes[self.keys[i]]),0]=i
        ids[(ids[:,0]>0)&(ids[:,0]<=len(NAMED[self.region])),1:]=0
        return ids

    def groups(self,xy,*,bound=12300.,remember=True):
        xy=np.asarray(xy,float).reshape(-1,2)
        labels=self.keys_for(xy)
        if bound:
            labels[np.abs(xy).max(1)>bound,0]=-1
        order=np.lexsort(labels.T[::-1])
        for rows in np.split(order,np.flatnonzero((np.diff(labels[order],axis=0)!=0).any(1))+1):
            if not len(rows):
                continue
            key=tuple(map(int,labels[rows[0]]))
            if key[0]<0:
                yield None,rows
                continue
            if remember:
                self.contacts[key].append(xy[rows])
                self.samples[key]+=len(rows)
            yield key,rows

    def pickup(self,key,index):
        zone=self.zone(key)
        samples=np.concatenate(self.contacts[key])
        # A river, crescent or a string of islands can have its centroid over
        # empty water. Choose contact locations ON its geometry, not the bbox.
        # Retain real shoreline/road points within each small broadphase bin.
        bins=np.floor(samples/520.).astype(int)
        dist=((samples-(bins+.5)*520.)**2).sum(1)
        order=np.argsort(dist,kind="stable")
        _,first=np.unique(bins[order],axis=0,return_index=True)
        pts=samples[order[first]]
        middle=pts.mean(0)
        order=np.argsort(((pts-middle)**2).sum(1),kind="stable")
        return dict(index=index,title=zone.name,source=zone.edid or "XCLC",
                    subblock=list(zone.subblock),sample_count=self.samples[key],
                    contacts=pts[order].round(4).tolist())

    def summary(self):
        return {"source":WORLD[self.region][0],"world":hex(WORLD[self.region][1]),
                "used_regions":sorted({self.zone(k).edid for k in self.contacts if k[0]}),
                "subblocks":len({self.zone(k).subblock for k in self.contacts if self.zone(k).subblock}),
                "unassigned":0}
