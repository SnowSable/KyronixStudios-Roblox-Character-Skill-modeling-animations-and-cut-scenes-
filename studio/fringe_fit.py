"""Refit the underside of a sculpted fringe to measured forehead samples.

All values are world coordinates, Z up. Keep the free tips independent of
the insertion. The result is a candidate and must be raycast again.
"""
import numpy as np
from scipy.sparse import csr_matrix,diags
from scipy.sparse.linalg import spsolve
from displace import _map,fair

def seat(vertices,faces,reference,*,band=.02,limit=.105,stiffness=.04,preserve=.7,iterations=2):
    """Work on a welded hair surface with a known head rest frame.

    reference is hairline.reference from a --measure pass. band and limit
    are fractions of head half-height. Reject shifts outside the fitted area.
    """
    src=np.asarray(vertices,dtype=float)
    f=np.asarray(faces,dtype=int)
    c=np.array(reference['center'])
    half=np.array(reference['half'])
    r=half[2]
    if src.ndim!=2 or src.shape[1]!=3 or f.ndim!=2 or f.shape[1]!=3 or not np.isfinite(src).all():
        raise ValueError('Use finite, triangulated geometry')
    if r<=0 or not (0<band<=.12 and 0<limit<=.22 and 0<stiffness<=.5 and 0<=preserve<=16 and 1<=iterations<=8):
        raise ValueError('Bound the corrections in head space')
    anchors=np.array(reference['landmarks'],dtype=float)
    if anchors.ndim!=2 or anchors.shape[1]!=3 or len(anchors)<3 or not np.isfinite(anchors).all():
        raise ValueError('Measure the skin in at least three places')
    origin=(src-c)/r
    triangle=origin[f,:2]
    a,b,d=triangle.transpose(1,0,2)
    u=b-a;v=d-a
    def cross(a,b):return a[:,0]*b[:,1]-a[:,1]*b[:,0]
    det=cross(u,v)
    def row(p,w,mandatory=False):
        h=p[:2]-a
        # Find the bottom of the nearest lock over this point on the skin.
        s=np.divide(cross(h,v),det,out=np.full_like(det,-2.),where=abs(det)>1e-12)
        t=np.divide(cross(u,h),det,out=np.full_like(det,-2.),where=abs(det)>1e-12)
        ix=np.nonzero((s>=-1e-6)&(t>=-1e-6)&(s+t<=1+1e-6)&(det<0))[0]
        if len(ix):
            bary=np.c_[1-s[ix]-t[ix],s[ix],t[ix]]
            deltas=p[2]-(origin[f[ix],2]*bary).sum(1)
            j=np.argmin(abs(deltas))
            if abs(deltas[j])<limit*1.8:
                indices.extend(f[ix[j]])
                coeff.extend(bary[j])
                goals.append(np.clip(deltas[j],-limit,limit))
                weights.append(w)
                return
        if mandatory:raise ValueError('Bangs miss skin. Adjust the guide before fine fitting.')
    weights=[];indices=[];coeff=[];goals=[]
    for point in (anchors-c)/r:
        row(point,2.6,True)
        for pct in (.93,1.08,1.215):
            row(point-[0,half[1]*reference['depth']/r*pct,-band],.78)
    if preserve:
        for x,z,e in reference.get('fringe',[]):
            row(np.array([x*half[0]/r,-reference['plane']*half[1]/r,z]),preserve)
    B=csr_matrix((coeff,indices,np.arange(0,len(coeff)+1,3)),shape=(len(goals),len(src)))
    G,area=_map(origin,f)
    M=diags(np.bincount(f.ravel(),np.repeat(area/3,3),minlength=len(src)))
    A=B.T@diags(weights)
    reg=G.T@diags(np.tile(area,2))@G
    # Avoid sharp one-vertex dimples at closely spaced marks.
    K=(A@B+M*.88+stiffness*reg+.000045*reg@diags(1/M.diagonal())@reg).tocsc()
    target=origin.copy()
    current=origin.copy()
    for i in range(iterations):
        residual=goals-B@(current[:,2]-origin[:,2])
        z=spsolve(K,A@residual)
        target[:,2]=origin[:,2]+np.clip(current[:,2]+z-origin[:,2],-limit,limit)
        current=fair(origin,target,f,smooth=.011,cap=.70,iterations=55)
    if not np.isfinite(current).all():raise ValueError('Non-finite correction')
    return c+current*r
