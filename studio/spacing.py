"""Offline spacing pass for opposed actors. Preserve local rotations, markers and the pair midpoint."""
import numpy as np
from scipy.ndimage import maximum_filter1d,gaussian_filter1d
from scipy.spatial import cKDTree

def skin(groups,joints,budget=900):
    result={}
    for j in joints:
        p=np.concatenate([item[0] for (n,ink,_),items in groups.items() if not ink and n==j for item in items])
        p=np.unique(p,axis=0)
        result[j]=p[::max(1,len(p)//budget)]
    return result

def depth(a,b,radius=.14):
    """Required separation on X for surfaces sharing a YZ neighborhood."""
    if a[:,0].max()<b[:,0].min() or any(x.max()<y.min()-radius or y.max()<x.min()-radius for x,y in zip(a.T[1:],b.T[1:])):return 0.
    dist=cKDTree(a[:,1:]).sparse_distance_matrix(cKDTree(b[:,1:]),radius,output_type='coo_matrix')
    if not dist.nnz:return 0.
    return float(max(0,np.max(a[dist.row,0]-b[dist.col,0]-.48*dist.data)))

def refine(paths,frames,clouds,pairs,limit=1.35,slack=.055,smooth=2.0,protected=()):
    """Use only for face-to-face blocking with actor zero left of actor one along +X."""
    if len(paths)!=2 or len(paths[0])!=len(paths[1]) or any(len(f)!=len(paths[0]) for f in frames):raise ValueError('Match both clocks')
    if np.any(paths[0][:,0]>=paths[1][:,0]):raise ValueError('Split at changes of lead')
    if limit<=0 or slack<0 or smooth<=0:raise ValueError('Bad spacing parameters')
    req=[]
    for i in range(len(paths[0])):
        def world(k,j):
            m=frames[k][i][j]
            return clouds[k][j]@m[:3,:3].T+m[:3,3]+paths[k][i]
        req.append(max(depth(world(0,a),world(1,b)) for a,b in pairs))
    raw=np.maximum(0,np.array(req)-slack)
    # For a translation along X the residual is the original signed gap minus the correction.
    cap=np.full(len(raw),float(limit))
    for i,allowed in protected:
        if not 0<=i<len(raw) or allowed<0:raise ValueError('Invalid contact window')
        cap=np.minimum(cap,allowed+.017*(np.arange(len(raw))-i)**2)
    best=np.zeros(len(req));score=lambda x:np.sum(np.maximum(raw-x,0)**2)+.075*np.sum(np.diff(x,2)**2)+.007*np.sum(x*x)
    for radius in (1,2,3):
        trial=np.minimum(cap,gaussian_filter1d(maximum_filter1d(raw,2*radius+1),smooth))
        if score(trial)<score(best):best=trial
    for path,side in zip(paths,(-1,1)):path[:,0]+=side*.5*best
    return dict(peakBefore=max(req),peakResidual=float(max(np.maximum(0,req-best))),peakChange=float(max(best)),capped=np.flatnonzero(raw>cap).tolist(),costBefore=float(score(np.zeros(len(req)))),costAfter=float(score(best)))

