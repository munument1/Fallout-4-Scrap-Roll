"""Shape and shade the boundaries of natural ground without a second surface.

The stock renderer sees a single opaque pass. Interior points lie on the
original plane. The three outside edges and the lot owner stay unchanged.
"""
import numpy as np
import harbor_ground as ground
import harbor_skin as skin

HARD = frozenset(ground.STREET_PITCH) | {
    "HarborWater", "HarborPaving", "HarborShoal", "HarborAsphalt",
    "GameLandBrick", "GameLandAsphalt",
}
# Each source face is replaced by three donor and four receiver triangles.
# The far tip, the seam endpoints and all bounding edges remain intact.
PATCH = np.array(((0,1,4),(0,4,3),(4,1,5),
                  (0,3,2),(3,4,2),(4,5,2),(5,1,2)))
MAX_SEAMS = 10500


def _candidates(stage, points, faces, tags, water, pitch):
    """Pick only real two-sided material borders, once per receiving face."""
    natural = ~water & ~np.isin(tags,list(HARD))
    atlas = np.asarray([key.startswith("GameLandL") for key in tags])
    edges = faces.ravel().astype(np.int64)
    opposite = np.roll(faces,-1,axis=1).ravel()
    key = np.minimum(edges,opposite)*len(points) + np.maximum(edges,opposite)
    order = np.argsort(key,kind="stable")
    pair = np.flatnonzero(key[order[1:]]==key[order[:-1]])
    a,b = order[pair],order[pair+1]
    i,j = a//3,b//3
    ok = natural[i] & natural[j] & (tags[i]!=tags[j]) & ~(atlas[i]&atlas[j])
    a,b = a[ok],b[ok]
    i,j = a//3,b//3
    xy = points[faces,:2]
    area = np.linalg.det(xy[:,1:]-xy[:,:1])
    take_a = atlas[i] | (~atlas[j] & (area[i]>=area[j]))
    dest = np.where(take_a,a,b)
    src = np.where(take_a,j,i)
    idx = dest//3
    length = np.linalg.norm(points[edges[dest],:2]-points[opposite[dest],:2],axis=1)
    k = ground.TRANSFORM[stage][2]
    ok = (length>175.*k) & (area[idx]>length*(96.*k))
    if stage=="Relief":
        # Reject a face straddling a course or pickup boundary. Do not give
        # a removable lot new material bindings from its neighbor.
        tri = xy[idx]
        cell = np.floor(tri/pitch)
        same = (cell==cell[:,:1]).all((1,2))
        outside = ((tri.min(1)>ground.PLAY) | (tri.max(1)<-ground.PLAY)).any(1)
        donor = np.floor(xy[src].mean(1)/pitch)
        ok &= outside | (same & (donor==cell[:,0]).all(1))
    valid = np.flatnonzero(ok)
    ranking = valid[np.argsort(-length[valid],kind="stable")]
    pick = np.unique(idx[ranking],return_index=True)[1]
    sel = ranking[np.sort(pick)[:MAX_SEAMS]]
    return dest[sel],src[sel]


def shape_edges(stage, catalog, prepared, pitch):
    points,faces,tags,uv,normals,water = prepared
    edge, donor = _candidates(stage,points,faces,tags,water,pitch)
    if not len(edge):
        return prepared
    recv = edge//3
    corners = (edge[:,None]+np.arange(3))%3
    v = faces[recv[:,None],corners]
    p = points[v]
    xy = ground.native_xy(stage,p[:,:2,:2].mean(1))
    x,y = xy.T
    phase = .55*np.sin(x/311.+y/197.)+.45*np.sin(y/271.-x/169.)
    q = np.stack((.211+.034*phase,.492-.041*phase,.784+.038*phase),axis=1)
    h = np.stack((.164+.057*np.sin(x/154.+y/296.),.182+.079*phase,
                  .160+.056*np.sin(x/238.-y/167.)),axis=1)
    # Keep both shoulder points above the adjacent fan diagonals.
    h[:,0] = np.maximum(h[:,0], .64*h[:,1])
    h[:,2] = np.maximum(h[:,2], .64*h[:,1])
    w = np.stack(((1.-q)*(1.-h),q*(1.-h),h),axis=2)
    delta = w@p
    added = np.arange(delta.size//3,dtype=faces.dtype).reshape(-1,3)+len(points)
    positions = np.vstack((points,delta.reshape(-1,3)))
    parts = np.column_stack((v,added))[:,PATCH]
    # The determinant gives exactly the area fraction in the source plane.
    ref = np.broadcast_to(np.eye(3),(len(w),3,3))
    fraction = np.linalg.det(np.concatenate((ref,w),axis=1)[:,PATCH])
    assert fraction.min()>0 and np.allclose(fraction.sum(1),1.)
    kept = np.ones(len(tags),dtype=bool)
    kept[recv]=False
    new_faces = parts.reshape(-1,3)
    def interpolate(arr):
        old = arr[recv[:,None],corners]
        return np.concatenate((old,w@old),axis=1)[:,PATCH].reshape(-1,3,arr.shape[2])
    new_uv = interpolate(uv)
    new_normals = ground._unit(interpolate(normals))
    names = np.broadcast_to(tags[recv,None],parts.shape[:2]).copy()
    names[:,:3] = tags[donor,None]
    names = names.ravel()
    change = np.flatnonzero(np.arange(len(names))%7 < 3)
    tex = np.empty((len(change),3,2))
    skin._repeats(stage,catalog,positions,new_faces[change],names[change],tex)
    new_uv[change]=tex
    result=(positions,np.vstack((faces[kept],new_faces)),np.r_[tags[kept],names],
            np.vstack((uv[kept],new_uv)),np.vstack((normals[kept],new_normals)),
            np.r_[water[kept],np.zeros(len(names),dtype=bool)])
    return result


# RGB values are relative reference swatches under the same light. They
# adjust vertex multipliers only. Nothing here is a texture or atlas tile.
# Measured in one daylight view. Seven neutral steps across four samples
# gave a median display response of gain**1.36 between black and white.
_RESPONSE=1.36
_SWATCH = {
    "HarborSand": (125, 115, 104),
    "HarborScrub": (109, 95, 78),
    "HarborRock": (97, 92, 89),
    "HarborDirt": (113, 101, 93),
    "HarborRidge": (127, 119, 115),
    # Outcrop uses the daylight response of the rock family and the mean
    # of the new illustration. The original calibration card predates it.
    "HarborOutcrop": (94, 83, 70),
    "HarborPines": (127, 104, 93),
    "HarborCinder": (74, 68, 65),
    "HarborSalt": (148, 140, 137),
    "HarborBasin": (132, 138, 150),
    "HarborWeeds": (122, 102, 85),
    "HarborWaste": (103, 100, 104),
    "HarborFlood": (71, 64, 57),
    "GameLandAsh": (43, 43, 47),
    "GameLandDirt": (75, 76, 73),
    "GameLandForest": (54, 48, 44),
    "GameLandGranite": (81, 86, 93),
    "GameLandGrass": (93, 80, 72),
    "LOD": (66, 62, 59),
    "GameLandMud": (31, 29, 26),
    "GameLandRubble": (66, 64, 63),
    "GameLandSand": (69, 65, 60),
    "GameLandScrub": (54, 52, 51),
    "GameLandShore": (44, 44, 44),
}


def estuary(points,faces,tags,water,gains):
    """Fade the shallow-water color into the channel at a shared boundary.

    The deep water remains unmodified. Only the vertex gains on the shoal
    side are affected. Width, position, normal and source UV stay intact.
    """
    shallow = np.flatnonzero(water & (tags=="HarborShoal"))
    ocean = np.flatnonzero(water & (tags=="HarborWater"))
    if not len(shallow) or not len(ocean):
        return
    ring = faces[shallow]
    weight = np.zeros(len(points))
    weight[faces[ocean]] = 1.
    for _ in range(2):
        under = weight[ring].max(1)*.48
        for column in ring.T:
            np.maximum.at(weight,column,under)
    # Relative RGB measured on either side of the same channel from above.
    scale = (np.array((57.,82.,112.))/np.array((73.,104.,119.)))**(1./_RESPONSE)
    gains[shallow] = 1.-weight[ring,None]*(1.-scale)


def shade(stage,prepared):
    """Match the brightness and hue of neighboring patches at shared corners.

    The renderer can attenuate a channel but cannot raise it above white.
    Gently reduce bright materials across their entire patch, then converge
    to the darker swatch only along the shared edge. A broad variation is
    tied to the same native XY in both scenes, independent of tile size.
    """
    points,faces,tags,uv,normals,water = prepared
    ids = np.flatnonzero(~water & ~np.isin(tags,list(HARD)))
    gains = np.ones_like(normals)
    estuary(points,faces,tags,water,gains)
    if not len(ids):
        return points,faces,tags,uv,np.concatenate((normals,gains),axis=2),water
    shapes = faces[ids]
    keys,inv = np.unique(tags[ids],return_inverse=True)
    swatch = np.asarray([_SWATCH["LOD" if k.startswith("GameLandL") else k]
                         for k in keys],float)
    light = swatch@np.array((.23,.66,.11))
    limit = np.minimum(1.,(71./light)**.84)
    desired = (swatch*limit[:,None])[inv]
    ceiling = np.full((len(points),3),np.inf)
    for v in shapes.T:
        np.minimum.at(ceiling,v,desired)
    corners = .08*desired[:,None,:]+.92*ceiling[shapes]
    x,y = ground.native_xy(stage,points[:,:2]).T
    wave = (.037*np.sin(.00064*x+.00013*y)*np.cos(.00040*y-.00027*x)
            +.024*np.sin(.00032*y-.00021*x)+.021*np.sin(.00101*x+.00076*y))
    ratio = (corners/swatch[inv,None,:])**(1./_RESPONSE)*(.93+wave[shapes,None])
    gains[ids] = np.clip(ratio,.22,1.)
    shaded = np.concatenate((normals,gains),axis=2)
    return points,faces,tags,uv,shaded,water


def finish(stage, catalog, prepared, pitch):
    return shade(stage,shape_edges(stage,catalog,prepared,pitch))
