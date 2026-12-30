"""Single-draw architecture for the two Commonwealth scale maps."""
from __future__ import annotations

import math
import numpy as np

import kit
from harbor_ground import TRANSFORM
from harbor_materials import TILES

WINDOWS = {"Brick":4, "Stone":4, "Factory":4, "Tan":4, "Fluted":4, "Glass":6,"Mill":3,"Smoked":5,"Ruin":3}


def _projection(pts):
    """Keep the up direction on walls, even for pillars and slanted gables."""
    a, b, c = pts[:3]
    x, y, z = (b[i]-a[i] for i in range(3))
    u, v, w = (c[i]-a[i] for i in range(3))
    nx, ny, nz = y*w-z*v, z*u-x*w, x*v-y*u
    if abs(nz) > max(abs(nx),abs(ny)):
        q = [(p[0], -p[1]) for p in pts]
    else:
        q = [(-ny*p[0]+nx*p[1], -p[2]) for p in pts]
    l, t = map(min, zip(*q))
    r, b = map(max, zip(*q))
    assert r>l and b>t
    return [((x-l)/(r-l), (y-t)/(b-t)) for x,y in q]


def _tile(mat, pts, uv):
    if uv is None:
        uv = _projection(pts)
    u0, v0 = TILES[mat]
    width, height = 1., 1.
    if mat in WINDOWS:
        # Snap cuts to whole bays and courses. Long faces are split at
        # construction time, so a shophouse does not get a tower's window size.
        z = [p[2] for p in pts]
        w = max(math.dist(p[:2],q[:2]) for p in pts for q in pts)
        h = max(z)-min(z)
        width = min(1.,max(1,round(w/164.))/4.)
        height = min(1.,max(1,round(h/233.))/WINDOWS[mat])
    m = .022
    return [((u0+m+(width-2*m)*u)/8., (v0+m+(height-2*m)*v)/4.) for u,v in uv]


class Batch(kit.Model):
    """Collect native XY and base-relative Z, then center the serialized pivot.

    In the yard each batch has a single removable reference. Its shape is also
    used for the small piece that travels on the rolling sphere. The vertex
    transform is baked only once. No player or game asset is used for it.
    """
    def __init__(self, name, stage, *, pickup=None):
        super().__init__(name)
        self.cx,self.cy,self.scale = TRANSFORM[stage]
        self.pickup = pickup
        self.origin = (0.,0.,0.)
        self.base = 0.
        self.rows = []
        self.tags = []

    def face(self, k, p, uv=None, norm=None):
        q = _tile(k,p,uv)
        assert len(q)==len(p) and len(p)>=3
        for i in range(2,len(p)):
            self.rows.append(((p[0],p[i-1],p[i]), (q[0],q[i-1],q[i]), self.base))

    def seal(self):
        assert self.rows
        pts,uv,z=zip(*self.rows)
        xyz=np.asarray(pts,dtype=np.float64)
        xyz-=(self.cx,self.cy,0.)
        xyz*=self.scale
        xyz[:,:,2]+=np.asarray(z)[:,None]
        low=xyz.min((0,1))
        high=xyz.max((0,1))
        if self.pickup is not None:
            # Sideways centering and a slightly buried pivot keep foundations
            # against the ball. The model has no collision in either context.
            self.origin=tuple(round(float(v),4) for v in ((low[0]+high[0])*.5,
                              (low[1]+high[1])*.5,low[2]))
            xyz-=self.origin
        n=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
        length=np.linalg.norm(n,axis=1)
        assert length.min()>.001, (self.name, length.min(), xyz[length.argmin()])
        # Half precision UVs can lose a narrow wedge. Replace only its mapping
        # with the three corners of that tile before the NIF writer rounds it.
        uv=np.asarray(uv)
        test=uv.astype(np.float16).astype(float)
        bad=np.flatnonzero(abs(np.linalg.det(test[:,1:]-test[:,:1]))<1e-12)
        if len(bad):
            lower=np.floor(uv[bad].mean(1)*(8,4))
            uv[bad]=(lower[:,None,:]+((.04,.96),(.96,.96),(.47,.04)))/(8,4)
        normals=np.repeat((n/length[:,None])[:,None,:],3,axis=1)
        self.data = xyz,uv,normals
        self.rows.clear()
        return self

    def tris(self):
        # 19k independent triangles fit even with all seams hard.
        for start in range(0,len(self.data[0]),19000):
            yield "HarborTown",tuple(a[start:start+19000] for a in self.data)

    def bounds(self):
        a=self.data[0]
        return np.r_[np.floor(a.min((0,1))),np.ceil(a.max((0,1)))].astype(int).tolist()
