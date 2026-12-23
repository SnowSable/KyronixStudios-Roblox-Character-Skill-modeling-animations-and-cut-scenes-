"""Refine welded hair contours without changing topology, roots, the face or UVs.

Only numeric head landmarks and projections are consumed. Conflicting views
stay separate. A silhouette score measures occupied area only.
"""
import numpy as np
from scipy.spatial import cKDTree
from scipy import ndimage

def goal(v,r):
    # Record actual pixel boundaries at mid-edges. Crop excludes the lower jaw.
    mask=np.zeros(v['size'][::-1],bool)
    for y,row in enumerate(v['rows']):
        for a,b in zip(row[::2],row[1::2]):mask[y,a:b]=True
    y,x=np.nonzero(mask[:,1:]!=mask[:,:-1])
    a=np.c_[x+1,y+.5]
    y,x=np.nonzero(mask[1:]!=mask[:-1])
    p=np.vstack((a,np.c_[x+.5,y+1]))
    p=(p-v['center'])*[1,-1]*r/v['radius']
    p=p[(p[:,1]>-.58*r)&((p[:,1]>r*.93)|(abs(p[:,0])>1.18*r))]
    return p,cKDTree(p)

def crossings(start,end,points,step):
    # Intersect the silhouette edges with scan lines in either axis.
    a=points[start,1];b=points[end,1]
    lo=np.ceil(np.minimum(a,b)/step).astype(int)
    hi=np.ceil(np.maximum(a,b)/step).astype(int)
    counts=hi-lo
    idx=np.repeat(np.arange(len(a)),counts)
    y=lo[idx]+np.arange(len(idx))-(np.cumsum(counts)-counts)[idx]
    t=(y*step-a[idx])/(b[idx]-a[idx])
    x=(1-t)*points[start[idx],0]+t*points[end[idx],0]
    order=np.lexsort((x,y))
    s=np.sign((b-a)[idx][order]).astype(int)
    w=np.cumsum(s)
    # Only edges of the union, including open notches between neighboring tips.
    select=order[(w==0)|(w==s)]
    i=idx[select]
    return start[i],end[i],t[select,None]

def silhouette(V,F,M,step=.62):
    proj=V@M.T
    a,b,c=proj[F].transpose(1,0,2)
    k=(b-a);q=(c-a)
    front=F[k[:,0]*q[:,1]>q[:,0]*k[:,1]]
    start,end=front.ravel(),np.roll(front,-1,axis=1).ravel()
    edge=np.maximum(start,end)*np.int64(len(V))+np.minimum(start,end)
    _,at,count=np.unique(edge,return_index=True,return_counts=True)
    use=at[count==1]
    samples=[]
    for p in [proj,proj[:,::-1]]:
        i,j,t=crossings(start[use],end[use],p,step)
        samples.append(V[i]*(1-t)+V[j]*t)
    return np.vstack(samples)

def refine(vertices,faces,anchor,units,radius,views,priorities,iterations=15,strength=None,limit=7):
    """Move only the marked ends by a smooth field. Bounds and weights use reference pixels."""
    F=np.asarray(faces,dtype=np.int64)
    rest=(np.asarray(vertices,float)-anchor)*units
    current=rest.copy()
    if not 0<units or not radius>0 or F.ndim!=2 or F.shape[1]!=3 or not 0<limit<=radius:
        raise ValueError('Use a welded triangle surface, a registered head and a bounded displacement')
    if strength is None:
        strength=np.maximum.reduce([(abs(rest[:,0])-1.02*radius)/(.56*radius),(rest[:,1]-1.02*radius)/(.75*radius),(rest[:,2]-1.12*radius)/(.69*radius)])
        strength=np.clip(strength,0.,1.)
        strength=strength**2*(3-2*strength)
    if strength.shape!=(len(rest),) or np.any(strength<0) or np.any(strength>1):raise ValueError('Use one influence per vertex')
    data=[]
    for v in views:
        weight=priorities.get(v['id'],0)
        if weight<=0:continue
        a=np.radians(v['angle'])
        M=np.array([[np.cos(a),np.sin(a),0.],[0.,0.,1.]])
        data.append((weight,M,*goal(v,radius)))
    if not data:raise ValueError('Set at least one view priority')
    active=strength>.00001
    for it in range(iterations):
        sigma=radius*(.26-.178*it/max(1,iterations-1))
        src=[];val=[]
        for w,M,pts,index in data:
            p=silhouette(current,F,M,max(.4,.016*radius))
            xy=p@M.T
            use=(xy[:,1]>-.57*radius)&((abs(xy[:,0])>1.17*radius)|(xy[:,1]>.925*radius))
            xy=xy[use];p=p[use]
            if len(xy)<6 or len(pts)<6:raise ValueError('Too few silhouette samples')
            d,nearest=index.query(xy)
            gap,other=cKDTree(xy).query(pts)
            # Bidirectional, robust to a second drawing with a missing lock.
            dist=np.r_[d,gap]
            delta=np.vstack([pts[nearest]-xy,pts-xy[other]])@M
            sample=np.vstack([p,p[other]])
            q=w*np.r_[np.ones(len(xy))*.52,np.ones(len(pts))]/(1+(dist/(radius*.23))**2)
            q[dist>radius*.78]=0
            src.append(sample)
            val.append(np.c_[delta,np.broadcast_to(np.sum(M*M,axis=0),(len(q),3))]*q[:,None])
        src=np.vstack(src);val=np.vstack(val)
        # Smooth on a regular lattice. Re-evaluate the field at the vertices.
        grid=max(1.42,sigma*.61)
        off=np.minimum(current.min(0),src.min(0))-grid*4
        shape=tuple(np.ceil((np.maximum(current.max(0),src.max(0))-off)/grid+6).astype(int))
        if np.prod(shape)>2500000:raise ValueError('Check reference units')
        origin=np.rint((src-off)/grid).astype(int).T
        rows=(current[active]-off).T/grid
        flat=np.ravel_multi_index(origin,shape)
        fields=[]
        for a in val.T:
            splat=np.bincount(flat,weights=a,minlength=np.prod(shape)).reshape(shape)
            field=ndimage.gaussian_filter(splat,sigma/grid,mode='constant',truncate=3.2)
            fields.append(ndimage.map_coordinates(field,rows,order=1))
        num=np.array(fields[:3]).T;denom=np.array(fields[3:]).T
        move=num/(.165+denom)
        # Keep material features and small tips stable.
        move/=np.maximum(1,np.linalg.norm(move,axis=1,keepdims=True)/min(sigma*.27,1.6))
        step=move*.58*strength[active,None]
        delta=current[active]+step-rest[active]
        delta/=np.maximum(1,np.linalg.norm(delta,axis=1,keepdims=True)/limit)
        current[active]=rest[active]+delta
    return current/units+anchor
