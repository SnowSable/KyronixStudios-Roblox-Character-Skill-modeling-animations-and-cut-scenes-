"""Playback-space probes for soles, carried objects and dressed limbs. Report proxies as proxies."""
import numpy as np
from scipy.spatial.transform import Rotation
from direction import apply

def intervals(values,times,threshold):
    v=np.asarray(values)
    runs=np.flatnonzero(np.diff(np.r_[False,v<threshold,False])).reshape(-1,2)
    return [[round(float(times[i]),6),round(float(times[j-1]),6)] for i,j in runs]

def between(frames,h,sole,subframes=(.25,.5,.75)):
    """Reconstruct each foot after local rotation interpolation, including angular child sweep."""
    nodes=set(sole)
    for n in sole:
        while n in h:
            nodes.add(n)
            n=h[n][0]
    path=np.array([f[2] for f in frames])
    count=len(path)-1
    parents={'HumanoidRootPart':np.tile(np.eye(4),(count,1,1))}
    parts=[n for n in h if n in nodes]
    world={n:np.array([W[n] for t,W,d,q in frames]) for n in parts}
    steps=[]
    for n in parts:
        parent,pivot=h[n]
        local=world[n] if parent not in h else np.linalg.inv(world[parent])@world[n]
        r=local[:,:3,:3]
        p=local[:,:3,3]+r@pivot
        v=Rotation.from_matrix(r[:-1].transpose(0,2,1)@r[1:]).as_rotvec()
        steps.append((n,parent,pivot,r,p,v))
    heights=[]
    for u in subframes:
        Y=(1-u)*path[:-1,1]+u*path[1:,1]
        low=np.full(count,np.inf)
        for n,parent,pivot,r,p,v in steps:
            rr=r[:-1]@Rotation.from_rotvec(u*v).as_matrix()
            t=(1-u)*p[:-1]+u*p[1:]-rr@pivot
            m=np.tile(np.eye(4),(count,1,1))
            m[:,:3,:3]=rr
            m[:,:3,3]=t
            parents[n]=parents[parent]@m
            if n in sole:
                plane=parents[n][:,1,:]
                for i in range(0,count,512):
                    sub=plane[i:i+512]
                    low[i:i+512]=np.minimum(low[i:i+512],
                         (sub[:,:3]@np.asarray(sole[n]).T).min(1)+sub[:,3])
        heights.append(low+Y)
    return np.minimum.reduce(heights)

def safe_floor(frames,h,sole,budget):
    # Only rescue small intersample errors. A substantial penetration requires re-posing.
    before=between(frames,h,sole)
    rise=np.where((before<-.0001)&(before>=-budget),.00025-before,0.)
    rise=np.maximum(np.r_[rise,0.],np.r_[0.,rise])
    for amount,(_,_,path,_) in zip(rise,frames):path[1]+=amount
    return float(rise.max())

def sweep(d,substeps=2):
    """Sweep decoded playback. Dressed boxes are a rough review aid, not exact triangle collisions."""
    from props import weapon
    names={}
    for name,actor in d.cast.items():
        names[name]=[n for n,r in actor.links.items() if 'palm' in r]
    shapes={name:weapon(p.spec['style'])[0] for name,p in d.props.items() if p.spec.get('style') in ('saber','spear')}
    floor=d.doc.get('floor',0.)
    if substeps<1:raise ValueError('Need one or more samples per source frame')
    frames=np.arange(int(d.end*substeps))/substeps
    data={'camera':[]}
    for n in shapes:data['prop.'+n]=[]
    for name,limbs in names.items():
        for n in limbs:data[name+'.'+n]=[]
    for f in frames:
        w,p,view=d.at(f)
        data['camera'].append(view[0][1,3]-floor)
        for n,v in shapes.items():
            data['prop.'+n].append((v@p[n][1,:3]).min()+p[n][1,3]-floor)
        for name,limbs in names.items():
            a=d.cast[name]
            chest='Torso' if 'Torso' in a.names else 'UpperTorso'
            r=a.links[chest]
            inv=np.linalg.inv(w[name][chest])
            half=.5*np.asarray(r['size'])
            for n in limbs:
                q=apply(inv,a.point(w[name],n,'palm'))-r['center']
                data[name+'.'+n].append((abs(q)-half).max())
    report={}
    for n,v in data.items():
        vals=np.array(v)
        spans=intervals(vals,frames,-.001)
        exceptions=d.props[n[5:]].spec.get('embed',[]) if n.startswith('prop.') else []
        mask=np.zeros(len(vals),bool)
        for a,b in exceptions:
            if not 0<=a<=b<=d.end:raise ValueError('Invalid embedded prop interval')
            mask|=(frames>=a)&(frames<=b)
        report[n]=dict(minimum=round(float(vals.min()),5),frame=float(frames[vals.argmin()]),below=spans,
                       planned=exceptions,review=intervals(np.where(mask,np.inf,vals),frames,-.001))
    return dict(samples=len(frames),units='studs',notes='Ground clearance for lens and props. Signed palm margin outside the oriented torso box for actors.',probes=report)
