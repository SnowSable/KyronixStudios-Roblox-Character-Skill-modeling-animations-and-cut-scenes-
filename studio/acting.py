"""Optional direction for keyed poses. Surface heights in studs, authored independently of style."""
import numpy as np


# chest pitch, bank, chin, outward arm spread, compression, follow-through
CHARACTER={'powerful':(-5,1,3,7,9,.93),'agile':(-8,-2,5,2,11,.54),
 'arrogant':(5,3,-8,-3,0,.82),'injured':(-23,9,2,-4,24,1.15),
 'terrified':(7,-4,4,10,13,.79),'demonic':(-15,-12,11,16,18,1.4),
 'disciplined':(-3,0,1,0,3,.4),'exhausted':(-17,5,-8,-3,13,1.27)}

def direct(q,t,spec,beats):
    a=spec['acting'];mood=a['style']
    if mood not in CHARACTER:raise ValueError('Unknown acting profile')
    strength=float(a.get('strength',.7))
    if not 0<=strength<=1:raise ValueError('Acting strength outside [0,1]')
    weight=strength
    for u in beats:
        weight*=min(1,abs(t-u)/.14)**2
    p,r,c,o,k,lag=CHARACTER[mood]
    q=q.copy()
    q[0]+=weight*(p+1.6*np.sin(4.1*t));q[2]+=weight*r;q[4]+=weight*(c+2*np.sin(3.8*t))
    for j in [0,3]:
        q[7+j]+=o*weight;q[11+j]+=k*.45*weight;q[12+j]=min(155,q[12+j]+k*weight)
    return q,1+(lag-1)*weight

def surface(spec):
    xs,zs,grid=(np.array(spec[k],float) for k in ('x','z','heights'))
    if len(xs)<2 or len(zs)<2 or grid.shape!=(len(zs),len(xs)) or not all(np.isfinite(x).all() for x in (xs,zs,grid)) or min(np.diff(xs).min(),np.diff(zs).min())<=0:
        raise ValueError('Ordered X and Z with one row of heights per Z')
    mode=spec.get('mode','slope')
    if mode not in ('slope','step'):raise ValueError('Choose slope or step')
    def sample(p):
        x,z=p[:,0],p[:,2]
        if x.min()<xs[0] or x.max()>xs[-1] or z.min()<zs[0] or z.max()>zs[-1]:raise ValueError('Extend survey beyond boots')
        i=np.clip(xs.searchsorted(x,'right')-1,0,len(xs)-2)
        j=np.clip(zs.searchsorted(z,'right')-1,0,len(zs)-2)
        if mode=='step':return grid[j,i]
        u=(x-xs[i])/(xs[i+1]-xs[i]);v=(z-zs[j])/(zs[j+1]-zs[j])
        return (1-v)*((1-u)*grid[j,i]+u*grid[j,i+1])+v*((1-u)*grid[j+1,i]+u*grid[j+1,i+1])
    return sample

def clearance(W,path,sole,sample):
    result={}
    for name,v in sole.items():
        pts=np.asarray(v)@W[name][:3,:3].T+W[name][:3,3]+path
        result[name]=float(np.min(pts[:,1]-sample(pts)))
    return result

def fit_surface(frames,h,sole,description):
    from targets import constrain
    from motion import two_bone
    get=surface(description)
    cap=float(description.get('maxAdjust',.75))
    if not 0<cap<=3:raise ValueError('Check survey correction budget')
    for t,W,path,_ in frames:
        base=clearance(W,path,sole,lambda pts:0.)
        gaps=clearance(W,path,sole,get)
        desired={k:base[k]-gaps[k] for k in gaps}
        dy=min(desired.values())
        if abs(dy)>cap or max(desired.values())-dy>cap:raise ValueError('Reblock the step before fitting')
        path[1]+=dy
        for k in desired:
            lift=desired[k]-dy
            if lift<=1e-5:continue
            if k.endswith(' Leg'):
                W[k][1,3]+=min(.09,lift)
            else:
                side=k[:-4];knee=side+'LowerLeg'
                point=lambda n:(W[n]@np.r_[h[n][1],1])[:3]
                pole=point(knee)-W[side+'UpperLeg'][:3,2]*1.5
                constrain(W,h,t,[dict(span=[t,t],fade=0,side=side,limb='leg',target=point(k)+[0,lift,0],pole=pole)],two_bone)
        path[1]+=max(0.,-min(clearance(W,path,sole,get).values()))

def follow(times,anchors,gravity=(0,-18,0),stiffness=112,damping=16,limit=.32):
    """Damped secondary motion with substeps and a hard tether for cloth tips."""
    times=np.asarray(times);anchors=np.asarray(anchors,float)
    if len(times)<2 or np.any(np.diff(times)<=0) or anchors.shape!=(len(times),3) or min(stiffness,damping,limit)<=0:raise ValueError('Invalid tether track')
    samples=[anchors[0]];x=samples[0].copy();v=np.zeros(3)
    for i,dt in enumerate(np.diff(times)):
        n=max(1,int(np.ceil(dt*max(180,4*np.sqrt(stiffness),2*damping))))
        for u in range(1,n+1):
            p=anchors[i]+(anchors[i+1]-anchors[i])*u/n
            v+=(gravity+stiffness*(p-x)-damping*v)*dt/n
            x+=v*dt/n
            delta=x-p;length=np.linalg.norm(delta)
            if length>limit:
                normal=delta/length;x=p+normal*limit
                v-=max(0.,v@normal)*normal
        samples.append(x.copy())
    return np.array(samples)

