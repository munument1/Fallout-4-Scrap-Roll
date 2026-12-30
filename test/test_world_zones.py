"""District boundaries and on-geometry guides. The default suite is synthetic.

Run with --local to check installed WRLD regions, or --boards qa/boards.json
to check a fresh report against those same locally installed polygons.
"""
import argparse
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import world_zones as zones


LOCAL = False
REPORT = None
STAGES = {"Commonwealth":"Relief","Harbor":"HarborRelief","Nuka":"NukaRelief"}


def _rect(x,y,w,d):
    return np.array(((x,y),(x+w,y),(x+w,y+d),(x,y+d)),float)


def _fixture():
    region = "Commonwealth"
    shapes = {s:() for s in (*zones.NAMED[region],*zones.WIDE[region])}
    shapes["MapDistrictBostonCommon"] = (_rect(-1900,-500,1100,1100),
                                          _rect(800,-500,1100,1100)[::-1])
    shapes["MapDistrictCIT"] = (_rect(-1500,-500,1800,1200),)
    shapes["AudioExtDowntownAUDIO"] = (_rect(-5000,-5000,10000,10000),)
    with patch.object(zones,"read",return_value=shapes):
        return zones.Atlas(region,(0.,0.),1.)


class Districts(unittest.TestCase):
    def test_priority_and_disjoint_rings(self):
        atlas = _fixture()
        xy = [[-1200,40],[1120,1],[0,30],[505,42],[3800,0],[-3800,-7]]
        keys = atlas.keys_for(xy)
        names = [atlas.zone(tuple(k)).name for k in keys]
        self.assertEqual(names,["Boston Common","Boston Common","C.I.T.",
                                "Greater Boston  E1 N1","Greater Boston  E1 N1",
                                "Greater Boston  W1 S1"])
        self.assertTrue(np.array_equal(keys[0],keys[1]))
        self.assertTrue((keys[:3,1:]==0).all())
        self.assertFalse(np.array_equal(keys[4],keys[5]))

    def test_floor_and_drive_boundary(self):
        atlas = _fixture()
        b = zones.SUB_BLOCK
        xy = [[b,b],[-b,-b],[-b-.01,b-.01],[12300,-12300],[12300.01,0]]
        keys = atlas.keys_for(xy)
        self.assertEqual(keys[:3].tolist(),[[0,1,1],[0,-1,-1],[0,-2,0]])
        groups = list(atlas.groups(xy,remember=False))
        self.assertEqual(sorted(i for key,rows in groups if key is None for i in rows),[0,1,2,4])
        self.assertEqual(dict(groups)[(0,0,-1)].tolist(),[3])
        self.assertFalse(atlas.contacts)
        self.assertNotIn(None,dict(atlas.groups(xy,bound=None)))
        self.assertEqual(sum(atlas.samples.values()),len(xy))
        self.assertEqual(list(atlas.groups([])),[])

    def test_guide_is_real_and_bins_are_unique(self):
        atlas = _fixture()
        xy = np.array([[-1300.,260.],[-1240.,270.],[1300.,260.],[1280.,220.],
                       [1300.,260.],[1300.,-260.]])
        [(key,rows)] = list(atlas.groups(xy[:4]))
        self.assertEqual(len(rows),4)
        list(atlas.groups(xy[4:]))
        lot = atlas.pickup(key,7)
        self.assertEqual(lot["index"],7)
        self.assertEqual(lot["sample_count"],6)
        self.assertEqual(lot["subblock"],[])
        self.assertEqual(lot["source"],"MapDistrictBostonCommon")
        pts = np.array(lot["contacts"])
        self.assertCountEqual(list(map(tuple,pts)),
                              [(-1300.,260.),(1300.,260.),(1300.,-260.)])
        self.assertEqual(len(np.unique(np.floor(pts/520.),axis=0)),len(pts))
        self.assertTrue((atlas.keys_for(pts)==key).all())
        self.assertFalse((atlas.keys_for([pts.mean(0)])[0]==key).all())
        distance = np.sum((pts-pts.mean(0))**2,axis=1)
        self.assertEqual(distance[0],distance.min())
        self.assertEqual(atlas.summary()["used_regions"],["MapDistrictBostonCommon"])


def _atlas(region):
    if region=="Commonwealth":
        from harbor_ground import TRANSFORM
        x,y,scale = TRANSFORM["Relief"]
        return zones.Atlas(region,(x,y),scale)
    border = zones.read(region)[zones.WORLD[region][2]]
    vertices = np.concatenate(border)
    lo,hi = vertices.min(0),vertices.max(0)
    return zones.Atlas(region,(lo+hi)/2.,24000./max(hi-lo))


class Installed(unittest.TestCase):
    def setUp(self):
        if not LOCAL:
            self.skipTest("Use --local to inspect installed region polygons")

    def test_world_and_district_coverage(self):
        districts = {"MapDistrict"+s for s in zones.DISTRICTS}
        self.assertEqual(len(districts),13)
        for region in STAGES:
            atlas = _atlas(region)
            border = atlas.shapes[zones.WORLD[region][2]]
            actual = {s for s in atlas.shapes if s.startswith("MapDistrict")}
            self.assertEqual(actual,districts if region=="Commonwealth" else set())
            for name,title in zones.NAMED[region].items():
                with self.subTest(region=region,name=name):
                    poly = atlas.shapes[name]
                    vertices = np.concatenate(poly)
                    axes = [np.linspace(v.min(),v.max(),23)[1:-1] for v in vertices.T]
                    native = np.stack(np.meshgrid(*axes),axis=-1).reshape(-1,2)
                    native = native[zones.inside(native,border)&zones.inside(native,poly)]
                    xy = (native-atlas.center)*atlas.scale
                    keys = atlas.keys_for(xy)
                    wanted = atlas.keys.index(name)
                    seen = xy[keys[:,0]==wanted]
                    self.assertGreater(len(seen),0,name)
                    [(key,rows)] = list(atlas.groups(seen,bound=None))
                    self.assertEqual(key,(wanted,0,0))
                    lot = atlas.pickup(key,0)
                    self.assertEqual(lot["title"],title)
                    self.assertEqual(lot["sample_count"],len(rows))
                    self.assertTrue((atlas.keys_for(lot["contacts"])==key).all())

    def test_report_roundtrip(self):
        if REPORT is None:
            self.skipTest("Use --boards to compare a generated report")
        boards = json.loads(REPORT.read_text("utf8"))
        for region,stage in STAGES.items():
            atlas = _atlas(region)
            info = boards["stages"][stage]
            if "transform" in info:
                np.testing.assert_allclose(info["transform"],[*atlas.center,atlas.scale])
            lots = [boards["models"][mesh]["pickup"] for mesh in info["names"]
                    if "pickup" in boards["models"][mesh]]
            self.assertTrue(lots,stage)
            # Check both the reported decimals and how Papyrus sees the same
            # contacts. The first sample is the guide target on a torn parcel.
            expected,xy = [],[]
            for lot in lots:
                source = lot["source"]
                index = 0 if source=="XCLC" else atlas.keys.index(source)
                key = (index,*(lot["subblock"] or [0,0]))
                self.assertEqual(atlas.zone(key).name,lot["title"])
                expected.extend([key]*len(lot["contacts"]))
                xy.extend(lot["contacts"])
            for kind in (np.float64,np.float32):
                points = np.asarray(xy,dtype=kind).astype(float)
                actual = atlas.keys_for(points)
                bad = np.flatnonzero((actual!=expected).any(axis=1))
                if len(bad):
                    i = bad[0]
                    self.fail(f"{stage} {kind.__name__} has {len(bad)} misplaced samples. "
                              f"First at {points[i].tolist()} in {actual[i].tolist()}, "
                              f"expected {expected[i]}")


if __name__=="__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--local",action="store_true")
    parser.add_argument("--boards",type=Path)
    args,rest = parser.parse_known_args()
    REPORT = args.boards
    LOCAL = args.local or REPORT is not None
    unittest.main(argv=[sys.argv[0],*rest])
