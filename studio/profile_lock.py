"""Shape a curved lock from width and depth stations. Returns the same ring data used for UV transfer."""
import numpy as np
from scipy.interpolate import PchipInterpolator

def profile_lock(name,stations,head,units,mirror=1,axis='vertical',sections=34,ring=20,ridge=.18):
    """Local stations [along, low, high, near, far] in drawing coordinates.

    Use rows ordered root to tip. For vertical, along increases down and lo/hi are X.
    For horizontal, along is X and low/high are rows. For depth, along is the distance
    toward the back, low/high are rows and near/far are the X extents.
    Head holds [world X, world Y, world Z, row of pivot]. Mirror about the head.
    """
    s=np.asarray(stations,dtype=float)
    if not (s.ndim==2 and s.shape[1]==5 and len(s)>=3 and np.isfinite(s).all() and np.all(s[:,1]<s[:,2]) and np.all(s[:,3]<s[:,4])):
        raise ValueError('Give at least three stations of positive thickness and width')
    if axis not in ('vertical','horizontal','depth') or units<=0 or not (mirror in (-1,1) and ring>=8 and sections>=4 and 0<=ridge<.6):raise ValueError('Invalid lock basis')
    u=s[:,0]
    sign=np.sign(u[-1]-u[0])
    if not np.all(np.diff(u)*sign>0):raise ValueError('A returning hook needs another span or a curved sweep')
    t=np.linspace(u[0],u[-1],sections)
    tab=PchipInterpolator(u*sign,s[:,1:],axis=0)(t*sign)
    lo,hi,near,far=tab.T
    if np.any(lo>=hi) or np.any(near>=far):raise ValueError('Collapsed station between controls')
    q=np.arange(ring)*(2*np.pi/ring)
    # A soft crease on the visible plane. Keep the farthest point on the measured profile.
    across=(lo+hi)[:,None]*.5+(hi-lo)[:,None]*.5*np.cos(q)
    depth=(near+far)[:,None]*.5+(far-near)[:,None]*.5*np.sin(q)*(1-ridge*np.abs(np.cos(q)))
    along=np.broadcast_to(t[:,None],across.shape)
    x,row=(across,along) if axis=='vertical' else (along,across)
    if axis=='depth':x,depth,row=depth,along,across
    pts=np.stack([x*mirror,depth,head[3]-row],axis=2)/units+np.asarray(head[:3])
    end=(sections-1)*ring
    faces=[list(range(ring))[::-1],list(range(end,end+ring))]
    for i in range(sections-1):
        for j in range(ring):
            a=i*ring+j;b=i*ring+(j+1)%ring
            faces.append([a,b,b+ring,a+ring])
    if (sign*mirror>0)==(axis!='horizontal'):faces=[f[::-1] for f in faces]
    return dict(name=name,bind='Head',vertices=np.round(pts.reshape(-1,3),7).tolist(),faces=faces,sections=sections,ring=ring)