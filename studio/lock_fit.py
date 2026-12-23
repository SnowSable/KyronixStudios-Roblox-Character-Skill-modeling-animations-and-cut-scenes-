"""Fit swept hair guides to a measured turnaround. Never move the scalp, part, fringe or ear contacts."""
import numpy as np
import json
from scipy import ndimage
from scipy.spatial import cKDTree

def apply(guide,delta,scale):
    g=np.asarray(guide['vertices']).reshape(guide['sections'],guide['ring'],3)
    t=np.linspace(0,1,len(g))[:,None,None]
    # Keep roots in place. Each lock has two arc controls, a tip and a girth offset.
    B=np.concatenate([3*(1-t)**2*t,3*(1-t)*t**2,t**3],axis=2)
    motion=B@np.asarray(delta[:9]).reshape(3,3)/scale
    return g+motion+delta[9]*(g-g.mean(axis=1,keepdims=True))

def measure(views,spacing):
    data=[]
    for v in views:
        w,h=v['size'];cx,cy=v['center']
        mask=np.zeros((h,w),bool)
        for y,runs in enumerate(v['rows']):
            for l,r in zip(runs[::2],runs[1::2]):mask[y,l:r]=True
        # Edge pixels only. The crop cuts off the jaw half-way, exclude that line.
        yt,xt=np.nonzero(mask&~ndimage.binary_erosion(mask))
        pts=np.c_[xt+.5-cx,cy-yt-.5]*spacing/v['radius']
        pts=pts[(pts[:,1]>-spacing*.49)&((abs(pts[:,0])>1.12*spacing)|(pts[:,1]>spacing))]
        a=np.deg2rad(v['angle'])
        data.append((v['id'],pts,cKDTree(pts),np.array([[np.cos(a),np.sin(a),0],[0,0,1]])))
    return data
def estimate(guides,views,center,scale,radius,weights,steps=22):
    selected=[g for g in guides if g.get('adjust')]
    samples=np.array([np.asarray(x['vertices'],float).reshape(x['sections'],x['ring'],3) for x in selected])
    if len(samples)==0:raise ValueError('Provide adjustable closed lock guides')
    n,h,w,c=samples.shape
    changes=np.zeros((n,10))
    # Dense samples for visible edge gating. Fit errors in normalized head space.
    rings=ndimage.zoom((samples-center)*scale,(1,3,2,1),order=1,mode='nearest')
    u=np.linspace(0,1,rings.shape[1])[:,None]
    arc=np.tile(np.stack([3*(1-u)**2*u,3*(1-u)*u**2,u**3],2),(n,1,rings.shape[2],1)).reshape(n,-1,3)
    base=rings.reshape(n,-1,3)
    radial=(rings-rings.mean(axis=2,keepdims=True)).reshape(n,-1,3)
    m=base.shape[1]
    data=measure(views,radius)
    regs=np.array([x.get('stiffness',[1.8]*6+[5,4,7,320]) for x in selected])
    maxoffset=np.array([x.get('bounds',[10.]*6+[4,10,3,.22]) for x in selected])
    extent=int(radius*5)
    for iteration in range(steps):
        cur=base+arc@changes[:,:9].reshape(n,3,3)+radial*changes[:,9,None,None]
        flat=cur.reshape(-1,3)
        lhs=regs[...,None]*np.eye(10);rhs=-changes*regs
        stats=[]
        for name,target,goal,M in data:
            proj=flat@M.T
            cols=np.rint(proj).astype(int)+extent
            size=extent*2
            if cols.min()<1 or cols.max()>=size-1:raise ValueError('Check guide registration')
            mask=np.zeros((size,size),bool);mask[tuple(cols.T)]=True
            mask=ndimage.binary_fill_holes(ndimage.binary_closing(mask,iterations=2))
            edge=mask&~ndimage.binary_erosion(mask)
            sel=np.flatnonzero(edge[tuple(cols.T)]&((abs(proj[:,0])>1.12*radius)|(proj[:,1]>radius))&(proj[:,1]>-radius*.49))
            # Share the contribution of nearby samples across both directions.
            src=proj[sel]
            dist,nearest=goal.query(src)
            d2,back=cKDTree(src).query(target)
            idx=np.r_[sel,sel[back]]
            e=np.vstack([target[nearest]-src,target-src[back]])
            r=np.r_[dist,d2]
            weight=np.r_[np.full(len(dist),min(.8,len(target)/len(sel))),np.ones(len(d2))]
            weight*=float(weights.get(name,1))/(1+(r/(radius*.27))**2)
            weight*=np.where(r>radius*.87,0,1)
            stats.append(round((dist.mean()+d2.mean())/2,2))
            which,pt=idx//m,idx%m
            a=np.zeros((len(idx),2,10))
            a[:,:,:9]=(arc[which,pt][:,None,:,None]*M[None,:,None,:]).reshape(-1,2,9)
            a[:,:,9]=radial[which,pt]@M.T
            for j in np.unique(which):
                sel2=which==j
                b=a[sel2].reshape(-1,10)
                bt=(a[sel2]*weight[sel2,None,None]).reshape(-1,10).T
                lhs[j]+=bt@b
                rhs[j]+=bt@e[sel2].reshape(-1)
        if iteration in (0,steps-1):print('Fitting',iteration,stats)
        d=np.linalg.solve(lhs,rhs[...,None]).squeeze(-1)
        changes=np.clip(changes+d*.69,-maxoffset,maxoffset)
    return {g['name']:np.round(d,5).tolist() for g,d in zip(selected,changes)}
