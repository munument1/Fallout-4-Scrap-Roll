"""Check the expansion surveys and board split with an invented, in-memory map.

Run python -B test/test_dlc_terrain.py for the offline suite. Pass --local to
also check the installed masters selected by FALLOUT4_DATA. Nothing is saved.
"""
from collections import defaultdict
import io
from pathlib import Path
from struct import pack
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import dlc_ground as board
import dlc_terrain as terrain
import harbor_city as city
from test_harbor_survey import field,group,number,record,tile


LOCAL = "--local" in sys.argv
if LOCAL:
    sys.argv.remove("--local")

SOURCE = terrain.Source("example.esm",number(b"PORT"),"Playable")
RINGS = (((-3200.,-3100.),(2700.,-3100.),(2700.,2900.),(-3200.,2900.)),
         ((2900.,400.),(3400.,400.),(3400.,1100.)))


def _source(*,rings=RINGS):
    def region(name,world,vertices):
        body = field(b"EDID",name+b"\0")+field(b"WNAM",world)
        for loop in vertices:
            body += field(b"RPLD",b"".join(pack("<ff",*p) for p in loop))
        return record(b"REGN",b"TEST",body)

    regions = (region(b"Playable",b"MOON",RINGS)
               +region(b"Mist",b"PORT",RINGS)
               +region(b"Playable",b"PORT",rings))
    cells = (tile(b"DEEP",-1,-1,lambda i,j:i-44,level=float("inf"))
             +tile(b"BANK",0,-1,lambda i,j:i-12)
             +tile(b"FALL",-1,0,lambda i,j:i-44)
             +tile(b"LAKE",0,0,lambda i,j:i-12,level=104.))
    worlds = (record(b"WRLD",b"PORT",field(b"DNAM",pack("<ff",-248.,52.)))
              +group(b"MOON",1,tile(b"VOID",0,0,lambda i,j:99))
              +group(b"PORT",1,cells))
    # The group order deliberately differs from a typical installed master.
    return group(b"WRLD",0,worlds)+group(b"REGN",0,regions)


def _survey(region="Harbor",*,rings=RINGS,bounds=None):
    with patch.dict(terrain.REGIONS,{region:SOURCE}), \
            patch.object(Path,"open",return_value=io.BytesIO(_source(rings=rings))):
        return terrain.load(region,bounds=bounds)


def _small_grid():
    coarse = np.r_[-board.EDGE,np.linspace(-board.PLAY,board.PLAY,13),board.EDGE]
    axis = np.empty(2*len(coarse)-1)
    axis[::2],axis[1::2] = coarse,(coarse[1:]+coarse[:-1])/2.
    return axis


class RegionalTerrain(unittest.TestCase):
    def tearDown(self):
        board._surface.cache_clear()

    def test_regions_and_world(self):
        t = _survey()
        self.assertEqual(t.world,SOURCE.world)
        self.assertEqual(t.borders,RINGS)
        self.assertEqual(t.border_bounds,(-3200.,-3100.,3400.,2900.))
        self.assertEqual(t.center,(100.,-100.))
        self.assertEqual(t.scale*3300.,12000.)
        self.assertTrue(t.contains(3400.,1100.))
        self.assertTrue(t.contains(3250.,730.))
        self.assertFalse(t.contains(2800.,450.))
        self.assertTrue(t.contains(-3200.,-100.))
        self.assertFalse(t.contains(100.,3500.))
        self.assertEqual(t.cell_count,4)
        self.assertEqual(t.default_water,52.)
        self.assertEqual(t.default_land,-248.)
        self.assertEqual(t.height(2720.,-10.),74.)
        self.assertEqual(t.sample(-1.,-100.).water,52.)
        self.assertFalse(t.wet(2720.,-10.))
        self.assertTrue(t.wet(2720.,10.))
        self.assertIsNone(t.height(5000.,0.))
        self.assertTrue(t.shorelines())
        self.assertEqual(t.reference()["worldspace"],f"0x{SOURCE.world:08X}")

    def test_crop_and_rejection(self):
        t = _survey(bounds=(0.,0.,30.,50.))
        self.assertEqual(t.cell_count,1)
        self.assertIsNone(t.sample(-1.,20.))
        self.assertEqual(t.center,_survey().center)
        self.assertEqual(t.bounds,(0,0,4096,4096))
        with self.assertRaises(ValueError):
            board.palette("Harbor",t)
        with self.assertRaises(ValueError):
            board.height("Nuka",t,0.,0.)
        with self.assertRaises(ValueError):
            terrain.load("Unknown")
        for rings in ((),(((1.,2.),(2.,3.)),),(((1.,2.),(2.,3.),(3.,4.)),),
                      (((1.,2.),(2.,3.),(float("nan"),1.)),)):
            with self.assertRaises(ValueError):
                _survey(rings=rings)
        for bounds in ((0.,0.,0.,10.),(0.,3.,1.,1.),(0.,0.,float("inf"),2.)):
            with self.assertRaises(ValueError):
                _survey(bounds=bounds)

    def _check_palette(self,t,prepared):
        p,f,tags,q,n,water = prepared
        self.assertEqual(len(tags),len(f))
        self.assertEqual(n.shape,(len(f),3,3))
        self.assertEqual(q.shape,(len(f),3,2))
        self.assertEqual(water.shape,(len(f),))
        self.assertTrue(np.isfinite(p).all() and np.isfinite(n).all())
        self.assertGreater(p[:,2].min(),city.BED)
        self.assertTrue(water.any() and (~water).any())
        self.assertTrue(np.array_equal(water,np.isin(tags,["HarborWater","HarborShoal"])))
        self.assertGreater(p[f[water],2].max(),board.SEA)
        tri = p[f]
        edges = tri[:,1:]-tri[:,:1]
        area = np.linalg.det(edges[:,:,:2])*.5
        self.assertGreater(area.min(),0.)
        self.assertAlmostEqual(area.sum()/(2*board.EDGE)**2,1.,places=10)
        cr = np.cross(edges[:,0],edges[:,1])
        cr /= np.linalg.norm(cr,axis=1)[:,None]
        self.assertGreater(np.einsum("ijk,ik->ij",n,cr).min(),.2)
        q = q*(1.,-1.)
        q -= np.floor(q.mean(1))[:,None]
        q = q.astype("<f2").astype(float)
        self.assertGreater(np.abs(np.linalg.det(q[:,1:]-q[:,:1])).min(),1.e-12)
        centre = tri.mean(1)
        for x,y,z in centre[::max(1,len(f)//600)]:
            wx,wy = np.array([x,y])/t.scale+t.center
            self.assertAlmostEqual(board.height(t.region,t,wx,wy),z,places=7)
        active = (~water)&(np.abs(centre[:,:2]).max(1)<=board.PLAY)
        lots = defaultdict(city.Lot)
        bed = city.cut_ground(lots,prepared)
        self.assertTrue(lots and bed.parts)
        count = sum(len(a) for lot in lots.values() for k,groups in lot.chunks.items()
                    if k!="HarborTown" for a,_,_ in groups)
        self.assertEqual(count,active.sum())
        self.assertLessEqual(tri[active,:,2].max(),165.)
        return active

    def test_aligned_stages(self):
        with patch.object(board.ground,"_axis",return_value=_small_grid()):
            for region in ("Harbor","Nuka"):
                t = _survey(region)
                prepared = board.palette(region,t)
                active = self._check_palette(t,prepared)
                names = set()
                for stage in ("City","Relief"):
                    models = board.make(region,stage,t,prepared=prepared)
                    stationary = 0
                    sides = 0
                    for m in models:
                        self.assertNotIn(m.name,names)
                        names.add(m.name)
                        self.assertTrue(m.compile())
                        for mat,(p,_,_) in m.tris():
                            if "Banks" in m.name:
                                self.assertEqual(mat,"HarborShoal")
                                self.assertEqual(p[:,:,2].min(),city.BED)
                                sides += len(p)
                            else:
                                stationary += len(p)
                    self.assertEqual(stationary,len(active) if stage=="City" else (~active).sum())
                    self.assertEqual(sides>0,stage=="Relief")

    @unittest.skipUnless(LOCAL,"Use --local to verify installed expansion masters")
    def test_installed(self):
        for region in terrain.REGIONS:
            t = terrain.load(region)
            prepared = board.palette(region,t)
            active = self._check_palette(t,prepared)
            sides = 0
            for model in board._shore_skirts(region,t,prepared):
                for _,(p,q,n) in model.tris():
                    sides += len(p)
                    q = q.astype("<f2").astype(float)
                    self.assertGreater(np.abs(np.linalg.det(q[:,1:]-q[:,:1])).min(),1.e-12)
                    cr = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
                    cr /= np.linalg.norm(cr,axis=1)[:,None]
                    self.assertGreater(np.einsum("ijk,ik->ij",n,cr).min(),.2)
            self.assertGreater(sides,0)
            print(region,t.cell_count,"cells,",active.sum(),"movable faces,",
                  (~active).sum(),"fixed faces,",sides,"bank faces")
            del prepared


if __name__=="__main__":
    unittest.main()
