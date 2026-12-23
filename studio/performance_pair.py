"""Fitted R15 performance channels. Coordinates in studs, unwrapped degrees, time in director frames."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from motion import I,T,cf,rot,rig
from articulated import place,frame
from direction import apply
from rig_profile import profile

def track(rows,t):
    a=np.asarray(rows,float)
    if not np.isfinite(a).all() or len(a)<2 or np.any(np.diff(a[:,0])<=0):raise ValueError('Order the authored keys')
    return PchipInterpolator(a[:,0],a[:,1:])(np.clip(t,a[0,0],a[-1,0]))

def overlap(keys, times, lag=1., protect=None, rate=30.):
    """Delayed pose deltas in director time, independent of the output sample grid.

    Protect all sparse keys by default. For dense samples specify authored lock times
    or intervals in all, Head, RightArm and LeftArm. Preserve both clip boundaries.
    """
    ts=np.asarray(times,float)
    if rate<=0 or not np.isfinite([rate,lag]).all():raise ValueError("Invalid clock or lag")
    q=track(keys,ts)
    if q.shape[1]!=19:raise ValueError("Expected 19 performance channels")
    xp=np.asarray(keys,float)[:,0]
    if protect is None:
        # Classify authored spacing once. A different output cadence must preserve the same locks.
        dense=len(xp)>3 and np.max(np.diff(xp))<=rate/30+1e-6
        protect={} if dense else {'all':xp}
    groups={'Head':(0,1),'RightArm':(5,6),'LeftArm':(8,9)}
    if set(protect)-{'all',*groups}:raise ValueError("Unknown overlap channel")
    delay=rate/30.
    result=np.zeros_like(q)
    for name,cols in groups.items():
        distance=np.minimum(np.abs(ts-xp[0]),np.abs(ts-xp[-1]))
        for item in [*protect.get('all',()),*protect.get(name,())]:
            lo,hi=(item,item) if np.isscalar(item) else item
            if not np.isfinite([lo,hi]).all() or lo>hi:raise ValueError("Invalid protected interval")
            distance=np.minimum(distance,np.maximum(0,np.maximum(lo-ts,ts-hi)))
        u=np.clip(distance/(2*delay),0,1)
        w=u*u*(3-2*u)*lag
        prior=track(keys,ts-delay*(.82 if name=='Head' else 1))
        result[:,cols]=np.clip(prior[:,cols]-q[:,cols],-48,48)*w[:,None]
    return result

def solve_body(keys,links,heading,t,lag=1,chin_limit=None,*,protect=None,rate=30):
    if profile(links)['rig']!='R15':raise ValueError('Use rigid posing on R6')
    h={n:[links[n]['parent'],links[n]['bind'][:3]] for n in rig('R15')}
    Q=track(keys,t)
    if Q.shape[1]!=19:raise ValueError('Use pitch yaw bank twist chin, two arms, two legs, flip and spin')
    trails=overlap(keys,t,lag,protect,rate)
    out=[];floor=[]
    shoes={n:np.array(b['sole']) for n,b in links.items() if 'sole' in b}
    def R(x=0,y=0,z=0):return rot(x,y,z)[:3,:3]
    basis={}
    for side in ('Left','Right'):
        for group,end in [('Arm','Hand'),('Leg','Foot')]:
            a,b,c=[side+x for x in ('Upper'+group,'Lower'+group,end)]
            for u,v in [(a,b),(b,c)]:basis[u]=frame(np.subtract(h[v][1],h[u][1]))
    for idx,q in enumerate(Q):
        p,y,r,w,ch=q[:5];spin=R(0,heading+q[-1])@R(q[-2])
        # Let the shoulders lead the hands into the change of direction. Preserve keyed accents.
        trail=trails[idx]
        waist=spin@R(.33*p,y,r*.58)
        chest=spin@R(p,y,r)@R(0,w)
        tilt=ch+.26*trail[0]
        if chin_limit is not None:
            if chin_limit<=0:raise ValueError('Positive neck extension limit in degrees')
            if tilt>chin_limit*.7:tilt=chin_limit*(.7+.3*np.tanh((tilt/chin_limit-.7)/.3))
        head=spin@R(p+tilt,.63*y+.19*w+.14*trail[1],r*.54)
        W={'HumanoidRootPart':I}
        for n,M in zip(('LowerTorso','UpperTorso','Head'),(waist,chest,head)):place(W,h,n,M)
        for i,(side,s) in enumerate([('Right',1),('Left',-1)]):
            for arm in (True,False):
                k=(5 if arm else 11)+i*3
                a,b,o=q[k:k+3]
                if arm:
                    up=chest@R(a,-s*(b*.22+max(0,a-68)*.42),s*o)
                    low=up@R(np.clip(b+.14*trail[k+1],1,154))
                    distal=low@R(-.08*b+.25*trail[k],0,-s*o*.17)
                    group,end='Arm','Hand'
                else:
                    up=spin@R(a,.43*y,s*o)
                    low=up@R(-b)
                    distal=low@R(np.clip(b-a,-44,57),0,-s*o*.74)
                    group,end='Leg','Foot'
                for n,M in zip([side+'Upper'+group,side+'Lower'+group,side+end],[up,low,distal]):
                    place(W,h,n,M@basis[n] if n in basis else M)
        out.append(W)
        floor.append(-min((v@W[n][1,:3]).min()+W[n][1,3] for n,v in shoes.items()))
    return out,np.asarray(floor)

def capture(links,poses,path,t,rate,markers):
    h=rig('R15');frames=[]
    for W in poses:
        frames.append([cf(np.linalg.inv(W[p])@W[n]) for n,(p,_) in h.items()])
    return dict(performance=True,loop=False,markers=markers,capture=dict(links=links,rig='R15',joints=list(h),poses=frames,
        path=np.column_stack((t/rate,path)).tolist(),bind=[links[j]['bind'] for j in h]))

def plant(path,poses,links,t,side,start,end,feather=3):
    """Pin one sole point for a weight-bearing window. Ease correction outside it."""
    n=side+'Foot';sole=np.array(links[n]['sole']);i=np.argmin(abs(t-start))
    tip=sole[(sole@poses[i][n][1,:3]).argmin()]
    pts=np.array([apply(w[n],tip) for w in poses])+path
    a=np.clip(1-np.maximum(start-t,t-end)/feather,0,1)
    path[:,[0,2]]+=((pts[i]-pts)*(a*a*(3-2*a))[:,None])[:,[0,2]]


def lock_support(actor,side,start,end,rate=30.,feather=2.,floor=0.):
    """Correct horizontal drift on a fitted support boot after layering motion.

    Use on an actual plant, after all additive poses. Keeps vertical travel and
    rotations intact. Returns the applied per-sample correction, without altering
    any camera keys. Rebuild the Director after editing an actor's path.
    """
    if side not in ('Right','Left') or not np.isfinite([rate,feather,start,end,floor]).all():
        raise ValueError('Provide a measured side and finite times')
    ts=actor.ts*rate
    if rate<=0 or feather<=0 or not ts[0]-1e-6<=start<end<=ts[-1]+1e-6:
        raise ValueError('Invalid stance interval or clock')
    name=side+('Foot' if side+'Foot' in actor.links else ' Leg')
    sole=np.asarray(actor.links[name]['sole'],float)
    if sole.ndim!=2 or sole.shape[1]!=3 or not len(sole) or not np.isfinite(sole).all():
        raise ValueError('Supply the fitted sole cloud')
    times=np.linspace(start,end,max(2,int(np.ceil((end-start)*120/rate))+1))
    W=np.stack([actor.sample(f/rate)[name] for f in times])
    height=W[:,1,:3]@sole.T+W[:,1,3:4]-floor
    point=sole[np.abs(height).max(axis=0).argmin()]
    anchor=apply(W[0],point)
    delta=np.zeros_like(actor.path,dtype=float)
    for i in np.flatnonzero((ts>=start-feather)&(ts<=end+feather)):
        f=ts[i];u=np.clip(1-max(0.,start-f,f-end)/feather,0.,1.)
        src=apply(actor.sample(np.clip(f,start,end)/rate)[name],point)
        delta[i]=(anchor-src)*(u*u*(3-2*u))
    delta[:,1]=0.
    actor.path+=delta
    return delta

