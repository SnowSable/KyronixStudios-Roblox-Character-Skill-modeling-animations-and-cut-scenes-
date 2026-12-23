"""Transfer lock-length and light coordinates onto a welded scalp. Requires only numeric ring guides."""
import numpy as np
from scipy.spatial import cKDTree
from scipy.ndimage import map_coordinates

def unit(x):
    return x/np.maximum(1e-10,np.linalg.norm(x,axis=-1,keepdims=True))
def dot(a,b):return (a*b).sum(axis=-1)
def mix_neighbors(faces,values,steps,amount=.48):
    a=np.copy(values)
    n=len(a)
    pairs=np.asarray(faces)
    if pairs.ndim!=2 or pairs.shape[1]!=3:raise ValueError('Supply welded triangles for hair')
    i,j=pairs.ravel(),np.roll(pairs,-1,axis=1).ravel()
    weights=np.bincount(i,minlength=n).reshape((n,)+(1,)*(values.ndim-1))
    if np.any(weights==0):raise ValueError('Isolated vertex')
    for _ in range(steps):
        v=np.zeros_like(a)
        np.add.at(v,i,a[j])
        a=(1-amount)*a+amount*v/weights
    return a
def coords(guides,V,F,light=(-.55,0,1),by_name=None):
    """One UV on each welded vertex. The user supplies a strip palette with root at V=0."""
    nodes=[];records=[]
    for g in guides:
        if 'ring' not in g:continue
        h,w=g['sections'],g['ring']
        control=np.asarray(g['vertices'],float).reshape(h,w,3)
        if h<3 or w<4:raise ValueError('A lock needs at least three rings of four vertices')
        # Periodic around each lock, clamped along its spine.
        mid=control.mean(axis=1)
        sub=2
        t,q=np.mgrid[0:h-1:complex((h-1)*sub+1),0:w:1/sub]
        pad=np.pad(control,[(0,0),(3,3),(0,0)],mode='wrap')
        pts=np.stack([map_coordinates(x,[t,q+3],order=3,mode='nearest') for x in pad.transpose(2,0,1)],2)
        n=unit(np.cross(np.gradient(pts,axis=0),np.roll(pts,-1,axis=1)-np.roll(pts,1,axis=1)))
        radial=pts-pts.mean(axis=1,keepdims=True)
        n*=np.sign(dot(n,radial))[:,:,None]
        axis=unit(np.gradient(pts.mean(axis=1),axis=0))[:,None,:]
        direction=np.asarray((by_name or {}).get(g['name'],light),float)
        key=unit(direction-axis*dot(axis,direction)[...,None])
        # Keep broad graphic planes aligned with the curve, including on bent bangs.
        shadow=dot(key,unit(.68*unit(radial)+.32*n))
        nodes.append(pts.reshape(-1,3))
        records.append(np.stack((t/(h-1),shadow),2).reshape(-1,2))
    if not nodes:raise ValueError('Add sections and ring counts to the guides')
    distances,index=cKDTree(np.concatenate(nodes)).query(V,k=5)
    values=np.concatenate(records)[index]
    w=1/(distances+1e-4)**2
    t,shine=(values*w[...,None]).sum(axis=1).T/w.sum(axis=1)
    A,B,C=V[F].transpose(1,0,2)
    cross=np.cross(B-A,C-A)
    normal=np.zeros_like(V)
    for i in range(3):np.add.at(normal,F[:,i],cross)
    normal=unit(normal)
    mid=mix_neighbors(F,V,1,1)
    size=np.linalg.norm(mid-V,axis=-1)
    curvature=dot(normal,V-mid)
    light=unit(np.asarray(light,float))
    tone=.50+.30*shine+.15*dot(normal,light)
    unmarked=np.clip(distances[:,0]*16-.15,0,1)
    tone=(1-unmarked)*tone+unmarked*(.51+.35*dot(normal,light))
    # Filter over the actual surface. Adjacent separate locks never bleed via spatial proximity.
    tone=mix_neighbors(F,tone,4,.44)
    t=mix_neighbors(F,t,4,.47)
    return tone,t,curvature,normal
