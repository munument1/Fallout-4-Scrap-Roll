"""In-memory checks for the original, physically scaled street decorations."""
from collections import defaultdict
from pathlib import Path
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / "tools"))
import geometry
import shell_streets as streets
from harbor_materials import TILES


# One representative width is more useful than a shared scale factor. The low
# end of each range stays above the preceding family even with the widest seed.
FAMILY = {
    "houses": ((12,22), (5,24)),
    "blocks": ((40,80), (15,55)),
    "districts": ((150,300), (40,170)),
    "quays": ((600,1300), (100,300)),
    # Fracture depth includes the torn keel beneath the land surface.
    "coast": ((600,1300), (235,625)),
    "region": ((2500,4500), (950,2150)),
}


def _coplanar(points,normals):
    """Find positive-area intersections, allowing a shared edge or corner."""
    axis = np.argmax(np.abs(normals),axis=1)
    n = normals*np.sign(normals[np.arange(len(normals)),axis,None])
    planes = np.column_stack((n,np.einsum("ij,ij->i",n,points[:,0])))
    faces = defaultdict(list)
    for i,plane in enumerate(np.round(planes,6)):
        faces[tuple(plane)].append(i)
    for ids in faces.values():
        if len(ids)<2:
            continue
        flat = np.delete(points[ids],axis[ids[0]],axis=2)
        lo,hi = flat.min(1),flat.max(1)
        overlap = np.minimum(hi[:,None],hi)-np.maximum(lo[:,None],lo)
        a,b = np.where(np.triu((overlap>1.e-6).all(2),k=1))
        if not len(a):
            continue
        edges = np.roll(flat,-1,axis=1)-flat
        directions = np.concatenate([edges[a],edges[b]],axis=1)[:,:,::-1]*(1.,-1.)
        directions /= np.linalg.norm(directions,axis=2,keepdims=True)
        left = flat[a]@directions.transpose(0,2,1)
        right = flat[b]@directions.transpose(0,2,1)
        depth = np.minimum(left.max(1),right.max(1))-np.maximum(left.min(1),right.min(1))
        for j in np.flatnonzero((depth>1.e-6).all(1)):
            yield (ids[a[j]],ids[b[j]])


class StreetTemplates(unittest.TestCase):
    def test_input(self):
        for kind,seed in (("house",0),("coast",-1),("region",12),("blocks",1.5),
                          ("houses",True),("districts",None)):
            with self.assertRaises(ValueError):
                streets.make(kind,seed)

    def test_scale_and_variation(self):
        for name,((min_w,max_w),(min_z,max_z)) in FAMILY.items():
            variants = set()
            for seed in range(12):
                with self.subTest(family=name,seed=seed):
                    p,uv = streets.make(name,seed)
                    self.assertEqual((len(p),3,3),p.shape)
                    self.assertEqual((len(p),3,2),uv.shape)
                    self.assertEqual(p.dtype,np.float64)
                    self.assertEqual(uv.dtype,np.float64)
                    self.assertTrue(np.isfinite(p).all() and np.isfinite(uv).all())
                    self.assertTrue(60<=len(p)<=250)
                    low,high = p.min((0,1)),p.max((0,1))
                    np.testing.assert_allclose((high+low)[:2],0.,atol=1.e-9)
                    self.assertEqual(low[2],0.)
                    self.assertTrue(min_w<=high[0]-low[0]<=max_w)
                    self.assertTrue(min_z<=high[2]<=max_z)
                    p2,uv2 = streets.make(name,np.int64(seed))
                    self.assertEqual(p.tobytes(),p2.tobytes())
                    self.assertEqual(uv.tobytes(),uv2.tobytes())
                    self.assertFalse(np.shares_memory(p,p2) or np.shares_memory(uv,uv2))
                    variants.add(p.tobytes())
            self.assertEqual(len(variants),12)

    def test_atlas_and_compilation(self):
        atlas = set(TILES.values())
        for name in FAMILY:
            for seed in range(12):
                with self.subTest(family=name,seed=seed):
                    p,uv = streets.make(name,seed)
                    q = uv.astype("<f2").astype(float)
                    tiles = q*(8.,4.)
                    cell = np.floor(tiles)
                    self.assertTrue((cell==cell[:,:1]).all())
                    self.assertTrue(((tiles-cell>.02)&(tiles-cell<.98)).all())
                    used = set(map(tuple,cell[:,0]))
                    self.assertTrue(used<=atlas)
                    self.assertGreaterEqual(len(used),5)
                    self.assertTrue((np.abs(np.linalg.det(q[:,1:]-q[:,:1]))>1.e-10).all())
                    cr = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
                    area = np.linalg.norm(cr,axis=1)
                    self.assertGreater(area.min(),1.e-3)
                    n = cr/area[:,None]
                    self.assertTrue((n[(p[:,:,2]==0.).all(1),2]<-.999).all())
                    self.assertTrue((n[(p[:,:,2]==p[:,:,2].max()).all(1),2]>.999).all())
                    shape = geometry.loops(p,uv,n[:,None].repeat(3,axis=1),0,1,full=True)
                    offset = struct.calcsize("<IIiI3f9ffi4f3iQ")
                    count,vertices,size = struct.unpack_from("<IHI",shape,offset)
                    self.assertEqual(count,len(p))
                    self.assertEqual(size,28*vertices+6*count)

    def test_fractured_land(self):
        # Check the visible rim as geometry. The shared underside must come
        # to a broken point, with no flat plate under the raised surface.
        for family in ("coast","region"):
            for seed in range(12):
                with self.subTest(family=family,seed=seed):
                    p,_=streets.make(family,seed)
                    pts,idx=np.unique(p.reshape(-1,3),axis=0,return_inverse=True)
                    idx=idx.reshape(-1,3)
                    a,b=idx.ravel(),np.roll(idx,-1,axis=1).ravel()
                    edges=len(pts)*a+b
                    self.assertEqual(len(np.unique(edges)),len(edges))
                    np.testing.assert_array_equal(np.sort(edges),np.sort(len(pts)*b+a))
                    self.assertEqual(len(pts)-len(edges)//2+len(idx),2)
                    v=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
                    self.assertGreater(np.einsum("ij,ij",v,p[:,0]),0.)
                    self.assertEqual(int((pts[:,2]==0).sum()),1)
                    width=np.ptp(pts[:,0])
                    self.assertGreater(np.ptp(pts[:,2]),.32*width)
                    crown=p[:140]
                    self.assertTrue((v[:140,2]>0.).all())
                    self.assertGreater(np.ptp(crown[:,:,2]),.092*width)
                    rim=crown[-40::2,1,:]
                    radii=np.linalg.norm(rim[:,:2]-rim[:,:2].mean(0),axis=1)
                    self.assertGreater(np.ptp(radii),.11*width)

    def test_no_duplicate_surfaces(self):
        for name in FAMILY:
            for seed in range(12):
                with self.subTest(family=name,seed=seed):
                    p,_ = streets.make(name,seed)
                    cr = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
                    self.assertEqual([],list(_coplanar(p,cr/np.linalg.norm(cr,axis=1)[:,None])))


if __name__=="__main__":
    unittest.main()
