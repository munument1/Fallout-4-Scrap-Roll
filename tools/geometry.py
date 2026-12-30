import numpy as np,struct

def unit(a):
    return a/np.maximum(1e-10,np.linalg.norm(a,axis=-1,keepdims=True))

def loops(P,Q,N,name,shader,full=False):
    """FO4 BSTriShape from attributed triangles."""
    P=np.asarray(P,'f4' if full else 'f2').astype(float);Q=np.asarray(Q,'f2').astype(float)
    N=np.asarray(N,float)
    color=None
    if N.shape==(*P.shape[:2],6):
        assert full
        color=N[:,:,3:]
        assert np.all((color>=0.) & (color<=1.))
        N=N[:,:,:3]
    assert N.shape==P.shape
    N=unit(N)
    V=P[:,1:]-P[:,:1];d=Q[:,1:]-Q[:,:1];cr=np.cross(V[:,0],V[:,1]);keep=(np.linalg.norm(cr,axis=1)>1e-3)&(np.abs(np.linalg.det(d))>1e-12)
    P,Q,N,V,d,cr=P[keep],Q[keep],N[keep],V[keep],d[keep],cr[keep]
    assert (np.einsum('nij,nj->ni',N,unit(cr))>.2).all(),"Invalid winding"
    B=np.linalg.solve(d,V);n=N.reshape(-1,3);u0=B[:,0].repeat(3,0);u=unit(u0-n*np.sum(n*u0,1,keepdims=True));v=np.cross(n,u);v*=np.where(np.sum(v*B[:,1].repeat(3,0),1)<0,-1.,1.)[:,None]
    k=20 if full else 12;raw=np.empty((len(n),k+8),dtype='u1');h=np.column_stack([P.reshape(-1,3),u[:,0]]).astype('<f4' if full else '<f2').view('u1');raw[:,:k-4]=h;raw[:,k-4:k]=np.ascontiguousarray(Q.reshape(-1,2).astype('<f2')).view('u1')
    raw[:,k:]=np.rint(np.clip(127.5*np.column_stack([n,u[:,1],v,u[:,2]])+127.5,0,255)).astype('u1')
    descriptor=0x41b<<44|0x650407
    if color is not None:
        # Use color in the deduplication key. Keep the surface opaque.
        rgba=np.full((len(raw),4),255,dtype="u1")
        rgba[:,:3]=np.rint(color[keep].reshape(-1,3)*255.).astype("u1")
        raw=np.column_stack((raw,rgba))
        descriptor=(0x43b<<44)|0x7650408
    vertices,index=np.unique(raw,axis=0,return_inverse=True);index=index.reshape(-1);A=P.reshape(-1,3);center=(A.max(0)+A.min(0))/2;radius=np.linalg.norm(A-center,axis=1).max()+.05
    assert 0<len(vertices)<65536
    data=vertices.tobytes()+index.astype('<u2').tobytes();head=struct.pack("<IIiI3f9ffi",name,0,-1,14,0,0,0,1,0,0,0,1,0,0,0,1,1,-1)
    return (head+struct.pack("<4f3i",*center,radius,-1,shader,-1)+(struct.pack("<Q",descriptor) if full else bytes.fromhex("0502430000b00100"))+struct.pack("<IHI",len(P),len(vertices),len(data))+data)
