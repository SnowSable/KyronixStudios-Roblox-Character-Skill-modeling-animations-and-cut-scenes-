"""Keep a fast moving grip and its distal end on the same path as the rendered performance."""
import numpy as np
from scipy.spatial.transform import Rotation
from motion import mat

def reach(prop):
    bounds={'saber':[-1.,5.7],'spear':[-4.4,5.7]}.get(prop.spec.get('style'),[-1.,1.])
    return np.array([[0.,0.,0.],[bounds[0],0.,0.],[bounds[1],0.,0.],[0.,.5,0.]])

def halfway(a,b):
    r=a[:3,:3]
    delta=Rotation.from_matrix(r.T@b[:3,:3]).as_rotvec()
    mid=(a+b)*.5
    mid[:3,:3]=r@Rotation.from_rotvec(.5*delta).as_matrix()
    return mid

def offset(a,b,points):
    diff=a-b
    return np.linalg.norm(points@diff[:3,:3].T+diff[:3,3],axis=1).max()

def refine(d,times,limit=.018):
    """Add keys at fast sweeps, never beyond 16 subdivisions of a display frame."""
    if not d.props:return times
    points={k:reach(prop) for k,prop in d.props.items()}
    cache={}
    def at(t):
        if t not in cache:
            cache[t]={k:p.pose(t*d.rate,d.cast,d.pose) for k,p in d.props.items()}
        return cache[t]
    result=[times[0]]
    def split(a,b,depth):
        mid=round((a+b)*.5,9)
        if depth<4 and b-a>1/720 and any(offset(halfway(at(a)[k],at(b)[k]),at(mid)[k],points[k])>limit for k in points):
            split(a,mid,depth+1)
            split(mid,b,depth+1)
        else:result.append(b)
    for a,b in zip(times,times[1:]):split(a,b,0)
    return result

def inspect(d,stage):
    """Read the baked prop transforms. Report drift away from the active palm, excluding flight."""
    rows=stage['samples']
    stats={}
    for j,k in enumerate(stage['props']):
        prop=d.props[k]
        actorAt=prop.nodes
        probes=reach(prop)
        peak=midError=0.
        moment=midTime=None
        checks=0
        for a,b in zip(rows,rows[1:]):
            t=(a[0]+b[0])*.5*d.rate
            m=halfway(mat(a[4+j]),mat(b[4+j]))
            residual=offset(m,prop.pose(t,d.cast,d.pose),probes)
            if residual>midError:midError,midTime=residual,t
            i=sum(n['frame']<=t for n in actorAt)
            left,right=actorAt[max(0,i-1)],actorAt[min(i,len(actorAt)-1)]
            if not left.get('actor') or any(q.get('freeze') or 'at' in q for q in (left,right)):continue
            if any(left.get(z)!=right.get(z) for z in ('actor','joint','landmark')):continue
            name=left['actor']
            pin=d.cast[name].point(d.pose(name,t),left['joint'],left.get('landmark','palm'))
            grip=m[:3,0]*prop.grip(t)[0]+m[:3,3]
            error=float(np.linalg.norm(pin-grip))
            checks+=1
            if error>peak:peak,moment=error,t
        stats[k]=dict(gripSamples=checks,gripMax=round(peak,6),gripFrame=moment,
                     pathMax=round(float(midError),6),pathFrame=midTime,review=bool(peak>.025 or midError>.045))
    return dict(keys=len(rows),props=stats)
