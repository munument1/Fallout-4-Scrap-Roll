"""Synthetic fixtures for placement, path and terrain tools. No installation required."""
import sys
from collections import Counter
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import harbor_native as native
import harbor_blocks as blocks
import harbor_buildings as buildings


class CatalogTests(unittest.TestCase):
    def setUp(self):
        keys=[(4,-4,-4),(4,0,-4),(4,-4,0),(4,0,0),(8,0,0)]
        self.catalog=native.Catalog({},dict.fromkeys(keys,None),(),{(-1,0):"scrub"},(4,8))

    def test_signed_cell_corners(self):
        c=self.catalog
        self.assertEqual(c.lod_at(-.01,-.01),(4,-4,-4))
        self.assertEqual(c.lod_at(0.,0.),(4,0,0))
        self.assertEqual(c.lod_at(-.01,0.),(4,-4,0))
        self.assertEqual(c.lod_at(0.,-.01),(4,0,-4))
        self.assertEqual(c.dominant(-.01,0.),"scrub")
        self.assertIsNone(c.dominant(0.,0.))

    def test_project_edges(self):
        c=self.catalog
        r=native.terrain.CELL*4
        self.assertEqual(c.lod_at(r,0),(8,0,0))
        self.assertEqual(c.lod_at(0,0,min_level=8),(8,0,0))
        self.assertEqual(c.lod_uv((4,-4,0),-r,0),(0.,1.))
        self.assertEqual(c.lod_uv((4,0,0),r,r),(1.,0.))
        self.assertEqual(c.lod_uv((4,0,0),r/2,r/2),(.5,.5))
        self.assertIsNone(c.lod_at(2*r,0))

    def test_path_trailer(self):
        name="LOD/Invented/House.NIF"
        names={name.lower()}
        raw=(b"Meshes\\LOD\\Invented\\House.NIF\0unused").ljust(260,b"!")
        counts=Counter()
        slots=buildings._slots(bytes(260)+raw+bytes(520),names,counts)
        self.assertEqual(slots,("",name,"",""))
        self.assertFalse(counts)
        self.assertEqual(buildings._resolve(b"../House.NIF",{ "../house.nif" }),"")
        self.assertEqual(buildings._resolve(b"Unknown.nif",names),"")

    def test_short_buffer(self):
        counts=Counter()
        self.assertEqual(buildings._slots(b"X"*100,{},counts),("",)*4)
        self.assertEqual(counts["unrecognized_mnam"],1)

    def test_clipped_footprint(self):
        a=blocks._Rect(0.,0.,800.,400.,0.,300.,1)
        b=blocks._Rect(375.,0.,400.,500.,0.,300.,2)
        clipped=blocks._trim(a,blocks._Grid([b]))
        self.assertLess(clipped.w,a.w)
        self.assertIsNone(blocks._intersection(clipped,b))
        self.assertAlmostEqual(clipped.x-clipped.w/2,-400.)

    def test_angled_footprint(self):
        a=blocks._Rect(0.,0.,800.,400.,-29.,300.,1)
        b=blocks._Rect(0.,0.,200.,200.,16.,300.,2)
        self.assertAlmostEqual(blocks._intersection(a,b)[0],200.*200.)
        self.assertAlmostEqual(blocks._intersection(b,a)[0],200.*200.)
        x,y=a.world(37.,-81.)
        self.assertAlmostEqual(a.local(x,y)[0],37.)
        self.assertAlmostEqual(a.local(x,y)[1],-81.)


if __name__=="__main__":
    unittest.main()
