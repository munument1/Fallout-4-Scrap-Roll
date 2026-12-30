"""In-memory terrain pin checks. Run python -B test/test_pin_relief.py."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import geometry
import harbor_pin_relief as relief
from harbor_materials import TILES


PLAN = SimpleNamespace(stage="Relief")
STEP = 144.
XY = np.array((1735., -932.))


def triangles(points, *, tint=False, rock=False):
    p = np.array(points,float)
    n = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    n /= np.linalg.norm(n,axis=1)[:,None]
    n = np.repeat(n[:,None],3,axis=1)
    if tint:
        colors = np.broadcast_to([[.4,.5,.6],[.7,.8,.9],[1.,.9,.8]],n.shape)
        n = np.concatenate((n,colors),axis=2)
    uv = np.tile([[.03,.04],[.92,.04],[.92,.94]],(len(p),1,1))
    if rock:
        uv = (uv+TILES["Rock"])/(8,4)
    return p,uv,n


def fixture(data, built=False):
    features = [SimpleNamespace(unique=True,instances=[],cluster=0)] if built else []
    lot = SimpleNamespace(features=features,chunks={k:[v] for k,v in data.items()})
    p = np.concatenate([v[0] for v in data.values()])
    lo,hi = p.min((0,1)),p.max((0,1))
    origin = [*map(float,(lo[:2]+hi[:2])*.5),float(lo[2])]
    return lot,origin


def terrain(cells, *, key="HarborOutcrop", walls=True):
    faces,edges = [],{}
    for x,y in sorted(cells):
        ring = []
        for u,v in ((x,y),(x+1,y),(x+1,y+1),(x,y+1)):
            ring.append((*tuple(XY+STEP*np.array((u,v))),11.+u*1.4+v*.9))
        faces.extend(((ring[0],ring[1],ring[2]),(ring[0],ring[2],ring[3])))
        for i,a in enumerate(ring):
            b = ring[(i+1)%4]
            if edges.pop((b,a),None) is None:
                edges[a,b] = True
    data = {key:triangles(faces,tint=True)}
    if walls:
        sides = []
        for a,b in edges:
            c,d = (*b[:2],1.24),(*a[:2],1.24)
            sides.extend(((a,d,c),(a,c,b)))
        data["HarborTown"] = triangles(sides,rock=True)
    return data


class ReliefTests(unittest.TestCase):
    def verify(self, data, *, built=False, raised=True):
        lot,origin = fixture(data,built)
        self.assertEqual(relief.has_footing(PLAN,lot),raised)
        before = {k:tuple(a.tobytes() for a in v) for k,v in data.items()}
        old_origin = origin.copy()
        base = origin[2]-115. if raised else None
        result = relief.add_relief(PLAN,lot,data,origin,base_z=base)
        again = relief.add_relief(PLAN,lot,data,origin,base_z=base)
        self.assertIsNot(result,data)
        self.assertEqual(set(result),set(data)|{"HarborTown"})
        self.assertEqual(origin,old_origin)
        for k,v in data.items():
            self.assertIs(lot.chunks[k][0],v)
            for a,b,raw in zip(v,result[k],before[k]):
                self.assertEqual(a.tobytes(),raw)
                self.assertEqual(b[:len(a)].tobytes(),raw)
        for a,b in zip(result["HarborTown"],again["HarborTown"]):
            self.assertEqual(a.tobytes(),b.tobytes())
        start = len(data["HarborTown"][0]) if "HarborTown" in data else 0
        p,uv,n = (a[start:] for a in result["HarborTown"])
        self.assertTrue(0<len(p)<=360)
        self.assertTrue(all(np.isfinite(a).all() for a in (p,uv,n)))
        tiles = np.floor(uv*(8,4)).astype(int)
        self.assertTrue(np.all(tiles==tiles[:,:1,:]))
        self.assertTrue(set(map(tuple,tiles[:,0])) <= set(TILES.values()))
        raw = geometry.loops(p-origin,uv,n,0,1,full=True)
        self.assertEqual(struct.unpack_from("<I",raw,108)[0],len(p))
        if raised:
            self.assertAlmostEqual(float(p[:,:,2].min()),base)
        return result,p,base

    def test_closed_slice_with_pond_and_detached_islands(self):
        cells = {(x,y) for x in range(5) for y in range(4)}-{(1,1),(1,2),(4,3)}
        cells.update({(5,3),(6,4),(9,0),(9,1)})
        data = terrain(cells)
        result,added,base = self.verify(data,built=True)
        floor = added[np.all(added[:,:,2]==base,axis=1)]
        signed = np.cross(floor[:,1]-floor[:,0],floor[:,2]-floor[:,0])[:,2]/2
        self.assertTrue(np.all(signed<0.))
        self.assertAlmostEqual(float(-signed.sum()),STEP**2*len(cells))
        for point in floor[:,:,:2].mean(1):
            self.assertIn(tuple(np.floor((point-XY)/STEP).astype(int)),cells)
        # Every edge of a closed, correctly wound solid has a return edge.
        edges = Counter()
        for p,_,_ in result.values():
            for tri in p:
                for i in range(3):
                    edges[tuple(tri[i-1]),tuple(tri[i])] += 1
        self.assertEqual(edges,Counter({(b,a):count for (a,b),count in edges.items()}))

    def test_world_region_has_broken_root_and_same_holes(self):
        import harbor_city as city
        cells={(x,y) for x in range(6) for y in range(5)}-{(1,2),(2,2),(5,3)}
        cells.update({(7,3),(7,4),(12,0),(12,1)})
        data=terrain(cells)
        lot,origin=fixture(data)
        surface=data["HarborOutcrop"][0]
        sides=data["HarborTown"][0]
        edge=sides[1::2,::2]
        lot.land=surface,edge
        depth=115.
        base=city.BED-depth
        result=city.close_section(data,lot,origin,base)
        extra,uv,_=result["HarborTown"]
        self.assertEqual(len(extra),2*len(sides)+len(surface))
        np.testing.assert_array_equal(extra[:len(sides)],sides)
        bottom=extra[len(sides):len(sides)+len(surface),::-1]
        self.assertTrue(np.isclose(bottom[:,:,2].min(),base))
        self.assertGreater(np.ptp(bottom[:,:,2]),depth*.5)
        center=np.asarray(origin[:2])
        d1=np.linalg.norm((bottom[:,:,:2]-center),axis=2)
        d0=np.linalg.norm((surface[:,:,:2]-center),axis=2)
        ratio=(1.-d1[d0>0]/d0[d0>0])/(city.BED-bottom[:,:,2][d0>0])
        np.testing.assert_allclose(ratio,np.median(ratio),atol=1.e-10)
        recovered=center+(bottom[:,:,:2]-center)/(1.-np.median(ratio)*(city.BED-bottom[:,:,2:]))
        np.testing.assert_allclose(recovered,surface[:,:,:2],atol=1.e-8)
        edges=Counter()
        for tri in np.concatenate((surface,extra)):
            for i in range(3):
                edges[tuple(tri[i-1]),tuple(tri[i])]+=1
        self.assertEqual(edges,Counter({(b,a):count for (a,b),count in edges.items()}))
        self.assertTrue(np.abs(np.linalg.det(np.diff(uv.astype("<f2").astype(float),axis=1))).min()>0.)

    def test_open_land_and_tinted_terraces(self):
        cells = {(x,y) for x in range(4) for y in range(4)}
        for key in ("HarborPines","GameLandForest","HarborSalt","HarborOutcrop","GameLandAsh"):
            with self.subTest(key=key):
                data = terrain(cells,key=key,walls=key!="HarborSalt")
                _,added,_ = self.verify(data)
                high = added[added[:,:,2].max(1)>30.]
                self.assertGreater(len(high),0)
                self.assertTrue(np.all((high[:,:,:2]>=XY)&(high[:,:,:2]<=XY+4*STEP)))
                local = (high[:,:,:2]-XY)/STEP
                ground = 11.+local[:,:,0]*1.4+local[:,:,1]*.9
                self.assertLess(float((high[:,:,2]-ground).min()),0.)

    def test_road_keeps_its_slope(self):
        a,b,c,d = [(42.,30.,30.),(282.,30.,45.),(282.,108.,45.),(42.,108.,30.)]
        data = {"HarborAsphalt":triangles(((a,b,c),(a,c,d)))}
        _,p,_ = self.verify(data,raised=False)
        grade = 30.+(p[:,:,0]-42.)*15./240.
        high = p[:,:,2]-grade
        self.assertGreater(float(high.max()),10.)
        self.assertLess(float(high.min()),-5.)
        self.assertTrue(np.all((p[:,:,0]>=42.) & (p[:,:,0]<=282.)))
        self.assertTrue(np.all((p[:,:,1]>=30.) & (p[:,:,1]<=108.)))

    def test_water_and_other_stages_are_unchanged(self):
        for stage,key in (("Relief","HarborShoal"),("Relief","HarborWater"),("City","HarborRock")):
            plan = SimpleNamespace(stage=stage)
            data = terrain({(0,0)},key=key,walls=False)
            lot,origin = fixture(data)
            self.assertFalse(relief.has_footing(plan,lot))
            result = relief.add_relief(plan,lot,data,origin)
            self.assertIsNot(result,data)
            self.assertEqual(list(result),[key])
            self.assertIs(result[key],data[key])

    def test_long_coast_budget(self):
        cells = {(x,y) for x in range(27) for y in range(3)}
        cells.update((x,3) for x in range(0,27,2))
        self.verify(terrain(cells))


if __name__ == "__main__":
    unittest.main()
