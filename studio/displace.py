"""Bound the change of a displacement across an uneven triangulation before binding ink."""
import numpy as np
from scipy.sparse import csr_matrix,diags
from scipy.sparse.linalg import splu

def _map(v,f):
    p,q,r=v[f].transpose(1,0,2)
    u=q-p;w=r-p
    lug=np.linalg.norm(u,axis=1)
    if np.any(lug<=1e-12):raise ValueError('Collapsed edge')
    dx=((u/lug[:,None])*w).sum(1)
    dy=np.linalg.norm(np.cross(u,w),axis=1)/lug
    if np.any(dy<=1e-12):raise ValueError('Collapsed triangle')
    co=np.empty((2,len(f),3))
    co[0,:,1]=1/lug;co[0,:,2]=0
    co[1,:,1]=-dx/lug/dy;co[1,:,2]=1/dy
    co[:,:,0]=-co[:,:,1:].sum(2)
    A=csr_matrix((co.ravel(),np.tile(f.ravel(),2),np.arange(0,6*len(f)+1,3)),shape=(len(f)*2,len(v)))
    return A,lug*dy/2

def _norm(j):
    x,y=j.reshape(2,-1,3)
    a=(x*x).sum(1);b=(y*y).sum(1);c=(x*y).sum(1)
    return np.sqrt((a+b+np.sqrt((a-b)**2+4*c*c))*.5)

def fair(rest,goal,faces,smooth=.012,cap=.77,iterations=18,pin=None):
    """Regularize position offsets with a surface-gradient bound. Smooth is in model units."""
    v=np.asarray(rest,dtype=float);f=np.asarray(faces,dtype=int);d=np.asarray(goal,dtype=float)-v
    if not (v.ndim==2 and v.shape[1]==3 and d.shape==v.shape and np.isfinite(d).all() and 0<cap<1 and smooth>0):
        raise ValueError('Check hair displacement inputs')
    G,area=_map(v,f)
    wt=np.clip(area,np.median(area)*.12,np.median(area)*3.5)
    mass=np.bincount(f.ravel(),np.repeat(wt/3,3),minlength=len(v))
    if not np.all(mass>0):raise ValueError('Remove isolated points')
    rho=8*smooth**2
    W=diags(np.tile(wt,2))
    free=np.ones(len(v),bool) if pin is None else ~np.array(pin,bool)
    if ((~free)&(np.linalg.norm(d,axis=1)>1e-9)).any():raise ValueError('Pinned roots moved')
    grad=G[:,free].tocsc()
    adj=(grad.T@W).tocsc()
    M=diags(mass[free])
    solve=splu((M+(rho+smooth**2)*(adj@grad)).tocsc()).solve
    rhs=M@d[free]
    b=grad@d[free];dual=np.zeros_like(b)
    for _ in range(iterations):
        move=solve(rhs+rho*(adj@(b-dual)))
        j=grad@move+dual
        # Operator norm bound, invariant to triangle side order.
        b=j/np.maximum(1,np.tile(_norm(j)/cap,2)[:,None])
        dual=j-b
    peak=float(_norm(grad@move).max())
    if peak>.99:raise ValueError(f'Excessive local strain {peak:.3f}. Increase smoothing or correct the guide.')
    out=v.copy();out[free]+=move
    return out