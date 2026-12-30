"""Independent tests of the two-map natural ground joins and opaque shading."""
import os
from pathlib import Path
import struct
import sys
import unittest

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import harbor_blend as blend
import harbor_ground as ground
import harbor_skin as skin
import kit
from nif import Nif


def fixture(tags=("HarborRock","HarborDirt"), origin=50., water=False):
    # A slope shared by two triangles. The same four outside edges should
    # be the only edges with exactly one incident face after refinement.
    points=np.asarray(((0.,0.,0.),(340.,0.,34.),(340.,340.,68.),(0.,340.,34.)))
    points[:,:2]+=origin
    faces=np.array(((0,1,2),(0,2,3)),dtype=np.int32)
    uv=points[faces,:2]/1750.
    n=np.tile(np.array((-.1,-.1,1.))/np.sqrt(1.02),(2,3,1))
    return points,faces,np.asarray(tags,dtype=object),uv,n,np.array((False,water))


class TerrainTests(unittest.TestCase):
    def test_perimeter_plane_coverage_and_direction(self):
        for stage in ("City","Relief"):
            old=fixture()
            pts,faces,tags,uv,n,wet=blend.finish(stage,None,old,12300./14.)
            self.assertEqual(len(faces),8)
            self.assertEqual(len(pts),7)
            self.assertFalse(wet.any())
            self.assertEqual(set(tags),set(old[2]))
            np.testing.assert_allclose((pts[:,:2]-50.).sum(1)*.1,pts[:,2])
            tri=pts[faces,:2]
            area=np.linalg.det(tri[:,1:]-tri[:,:1])
            self.assertTrue((area>0.).all())
            self.assertAlmostEqual(float(area.sum()/2),340.**2,places=5)
            pairs=set()
            for face in faces:
                for a,b in zip(face,np.roll(face,-1)):
                    if (b,a) in pairs:
                        pairs.remove((b,a))
                    else:
                        self.assertNotIn((a,b),pairs)
                        pairs.add((a,b))
            self.assertEqual(pairs,{(0,1),(1,2),(2,3),(3,0)})
            self.assertEqual(n.shape,(8,3,6))
            self.assertTrue(((n[:,:,3:]>0)&(n[:,:,3:]<=1.)).all())
            self.assertTrue((np.linalg.det(uv[:,1:]-uv[:,:1])>0.).all())

    def test_land_cannot_cross_hard_surfaces_or_owners(self):
        for key in sorted(blend.HARD):
            source=fixture(("HarborRock",key),water=key=="HarborWater")
            new=blend.finish("City",None,source,12300./14.)
            for i in (0,1,2,3,5):
                np.testing.assert_array_equal(new[i],source[i])
            np.testing.assert_array_equal(new[4][1,:,3:],1.)
        source=fixture(origin=735.)
        self.assertIs(blend.shape_edges("Relief",None,source,12300./14.),source)
        self.assertIsNot(blend.shape_edges("City",None,source,12300./14.),source)

    def test_native_coords_same_light_and_material_response(self):
        source=fixture(("HarborRidge","GameLandForest"))
        for stage in ("City","Relief"):
            cx,cy,k=ground.TRANSFORM[stage]
            xy=(source[0][:,:2]-(cx,cy))*k
            data=(np.column_stack((xy,source[0][:,2])),*source[1:])
            gains=blend.shade(stage,data)[4][:,:,3:]
            if stage=="City":
                saved=gains.copy()
            else:
                np.testing.assert_allclose(gains,saved,atol=1.e-7)
            # The brighter material is attenuated toward the darker one.
            self.assertLess(gains[0,0].mean(),gains[0,1].mean())
            self.assertGreater(gains[1,0].mean(),gains[0,0].mean())

    def test_grain_is_continuous_and_area_preserving(self):
        samples = np.array([[0.,0.],[3140.,-521.],[-71142.,2047.],[6153.,43555.]])
        def project(stage):
            cx,cy,k=ground.TRANSFORM[stage]
            return skin.grain(ground.native_xy(stage,(samples-(cx,cy))*k))
        np.testing.assert_allclose(project("City"),project("Relief"),atol=1.e-8)
        x,y=np.eye(2)*.01
        jac=np.stack([(skin.grain(samples+h)-skin.grain(samples-h))/.02 for h in (x,y)],axis=1)
        np.testing.assert_allclose(np.linalg.det(jac),1.,atol=1.e-7)
        self.assertGreater(np.ptp(jac[:,0,1]),.1)

    def test_shoal_only_matches_deep_water_on_the_shared_edge(self):
        source=fixture(("HarborWater","HarborShoal"))
        source[-1][:]=True
        result=blend.finish("Relief",None,source,12300./14.)
        for index in (0,1,2,3,5):
            np.testing.assert_array_equal(source[index],result[index])
        gains=result[4][:,:,3:]
        np.testing.assert_array_equal(gains[0],1.)
        np.testing.assert_allclose(gains[1,0],gains[1,1])
        self.assertTrue((gains[1,0]<gains[1,2]).all())
        self.assertTrue((gains[1,2]<1.).all())

    def test_renderer_receives_single_opaque_surface(self):
        pts,faces,tags,uv,n,_=blend.finish("City",None,fixture(),12300./14.)
        model=kit.Model("EdgeTest")
        model.begin()
        for i,key in enumerate(tags):
            model.face(key,pts[faces[i]],uv[i],n[i])
        mesh=Nif(model.compile())
        self.assertNotIn("NiAlphaProperty",mesh.types)
        self.assertEqual(mesh.types.count("BSTriShape"),2)
        count=0
        for i,typ in enumerate(mesh.types):
            if typ!="BSTriShape":
                continue
            b=mesh.b[i]
            self.assertEqual(struct.unpack_from("<i",b,96)[0],-1)
            self.assertEqual(struct.unpack_from("<Q",b,100)[0],(0x43b<<44)|0x7650408)
            self.assertEqual(struct.unpack_from("<II",mesh.b[i+1],16),(0x80400201,0x21))
            nt,nv,size=struct.unpack_from("<IHI",b,108)
            count+=nt
            self.assertEqual(size,nv*32+nt*6)
            rgba=np.ndarray((nv,4),"u1",b,146,(32,1))
            self.assertEqual(int(rgba[:,3].min()),255)
            self.assertLess(int(rgba[:,:3].min()),255)
        self.assertEqual(count,len(faces))


if __name__=="__main__":
    unittest.main()
