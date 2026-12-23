"""Spot checks on reconstructed worlds. Approximate visual aids, not physics certification."""
import numpy as np

def review(frames,links,sole):
    if not links:return {'unavailable':'Measure the actor first'}
    t=np.array([r[0] for r in frames])
    path=np.asarray([r[2] for r in frames])
    mats={n:np.array([row[1][n] for row in frames]) for n in links}
    def point(n,p):
        return mats[n][:,:3,:3]@np.asarray(p)+mats[n][:,:3,3]+path
    joints={n:point(n,r['bind'][:3]) for n,r in links.items()}
    art='UpperTorso' in links
    result={'bendReversals':{},'penetrationCandidates':{},'balance':{}}
    def record(category,name,mask):
        indices=np.flatnonzero(mask)
        if len(indices):
            result[category][name]=[round(float(t[i]),5) for i in indices[np.r_[True,np.diff(indices)>1]]]
    if art:
        for s in ('Left','Right'):
            for limb,end in [('Leg','Foot'),('Arm','Hand')]:
                n=s+'Lower'+limb
                a,b,c=[joints[k] for k in (s+'Upper'+limb,n,s+end)]
                x,y=b-a,c-b
                norm=np.cross(x,y)
                strength=np.linalg.norm(norm,axis=1)
                good=strength>.2*np.linalg.norm(x,axis=1)*np.linalg.norm(y,axis=1)
                dot=(norm[1:]*norm[:-1]).sum(1)
                record('bendReversals',n,np.r_[False,good[1:]&good[:-1]&(dot<0)])
    boxes={n:r for n,r in links.items() if 'center' in r and 'size' in r}
    if len(boxes)!=len(links):
        result['bounds']='Missing center or size. Review the dressed silhouette.'
        return result
    centers={n:point(n,r['center']) for n,r in boxes.items()}
    mass=[np.prod(r['size']) for r in boxes.values()]
    com=np.average(list(centers.values()),axis=0,weights=mass)
    boots=np.concatenate([np.asarray(v)@mats[n][:,:3,:3].transpose(0,2,1)+(mats[n][:,:3,3]+path)[:,None,:] for n,v in sole.items()],1)
    height=max(.01,joints['Head'][0,1]-boots[0,:,1].min())
    mask=np.abs(boots[:,:,1])<.012*height
    plane=boots[:,:,[0,2]]
    lo=np.where(mask[:,:,None],plane,np.inf).min(1)
    hi=np.where(mask[:,:,None],plane,-np.inf).max(1)
    speed=np.linalg.norm(np.gradient(com,t,axis=0),axis=1)
    quiet=(speed<.05*height)&mask.any(1)
    offset=np.maximum(lo-com[:,[0,2]],com[:,[0,2]]-hi).max(1)
    record('balance','beyondQuietSupport',quiet&(offset>.04*height))
    result['balance']['quietSamples']=int(quiet.sum())
    result['balance']['heightRange']=[float(com[:,1].min()),float(com[:,1].max())]
    result['costumeCandidates']={}
    for name,r in links.items():
        for other,probes in r.get('clearance',{}).items():
            mask=np.zeros(len(t),dtype=bool)
            for p in probes:
                rel=np.einsum('nji,nj->ni',mats[other][:,:3,:3],point(name,p)-centers[other])
                mask|=(abs(rel)<.46*np.array(boxes[other]['size'])).all(1)
            record('costumeCandidates',name+' inside '+other,mask)
    for side in ('Left','Right'):
        n=side+('Hand' if art else ' Arm')
        palm=point(n,links[n]['palm']) if 'palm' in links[n] else centers[n] if art else 1.75*centers[n]-.75*joints[n]
        for other in (['UpperTorso','LowerTorso','Head'] if art else ['Torso','Head']):
            # Neutral actor-aligned inner box excludes ordinary surface contact.
            rel=np.einsum('nji,nj->ni',mats[other][:,:3,:3],palm-centers[other])
            record('penetrationCandidates',n+' inside '+other,(abs(rel)<.39*np.array(boxes[other]['size'])).all(1))
    return result
