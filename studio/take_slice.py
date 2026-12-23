"""Lift a reviewed section of a fitted take into a standalone clip without reposing it."""
import argparse
from pathlib import Path
import numpy as np
from motion import I,cf,mat,rot,rig
from direction import read
from compare_motion import load,compare
from build import save

def extract(folder,name,first,last,rate=30.,heading=0.,loop=False):
    """Input is a controller-owned, fitted sequence. Keep every in-between and pose."""
    events=read(folder/(name+'.events.json'))
    actor=load(folder,name)
    if not np.isfinite([first,last,rate,heading]).all() or not (0<rate<=480 and 0<=first<last<=rate*actor.ts[-1]+1e-5):
        raise ValueError('Cut must lie inside the source clock')
    i,j=[int(np.argmin(abs(actor.ts-v/rate))) for v in (first,last)]
    if i>=j or np.max(abs(actor.ts[[i,j]]*rate-[first,last]))>.0001:
        raise ValueError('Cut on an existing key. Add flow.samples at the exact boundaries and rebuild first.')
    start,end=actor.ts[[i,j]]
    basis=rot(y=-heading)
    root=next(iter(actor.links))
    pivot=np.asarray(actor.links[root]['bind'][:3])
    base=actor.path[i]*[1,0,1]
    # Undo stage heading around the actual root joint, even on an offset bind.
    Q=basis.copy();Q[:3,3]=pivot-basis[:3,:3]@pivot
    path=[];poses=[]
    for n,t in enumerate(actor.ts[i:j+1],i):
        W=actor.sample(t)
        displacement=actor.path[n]
        path.append([round(float(t-start),8),*(basis[:3,:3]@(displacement-base))])
        transforms=[]
        for joint,link in actor.links.items():
            local=np.linalg.inv(W[link['parent']])@W[joint]
            transforms.append(cf(Q@local if joint==root else local))
        poses.append(transforms)
    if loop:
        if abs(path[0][2]-path[-1][2])>.003 or not np.allclose(poses[0],poses[-1],atol=1e-4,rtol=0):
            raise ValueError('Loop endpoints differ. Choose two matching contacts or repair the pose first.')
        path[0][2]=path[-1][2]=max(path[0][2],path[-1][2])
        poses[-1]=poses[0]
    # Do not deliver the first catch of the next cycle twice.
    marks={n:round(max(0.,float(t-start)),8) for n,t in events['markers'].items()
           if start-1e-6<=t<=end+1e-6 and not (loop and t>=end-1e-6)}
    capture=dict(rig=events['rig'],links=actor.links,joints=actor.names,bind=[actor.links[n]['bind'] for n in actor.names],
                 path=path,poses=poses,sourceRange=[first,last],rate=rate,heading=heading)
    doc=dict(capture=capture,markers=marks,loop=loop,performance=True)
    # Carry over only the deliberately released R6 channels, for the release review.
    source=folder/(name+'.motion.json')
    if source.exists():
        raw=read(source)
        flow=raw.get('flow',{})
        if events['rig']=='R6':
            from articulation import TAGS
            released=[TAGS[k] for k in flow.get('release',{})]
            if released:doc['accents']=[dict(span=[0,path[-1][0]],joints=released)]
    return doc

def reconstruct(spec,kind,h):
    cap=spec['capture']
    names=list(h)
    if cap['rig']!=kind or cap['joints']!=names:
        raise ValueError('Use the original hierarchy for a retained clip')
    if not np.allclose(np.array(cap['bind'])[:,:3],[h[n][1] for n in names],atol=1e-5):
        raise ValueError('Fit to the source bind or rebuild from the original editable curves')
    path=np.array(cap['path'],float)
    poses=np.array(cap['poses'],float)
    if (poses.shape!=(len(path),len(names),12) or path.shape!=(len(poses),4) or len(poses)<2
        or not np.isfinite(poses).all() or not np.isfinite(path).all()
        or path[0,0]!=0 or np.diff(path[:,0]).min()<=0):
        raise ValueError('Expected ordered capture samples and complete poses')
    angles=poses[:,:,3:].reshape(-1,3,3)
    if not np.allclose(angles.swapaxes(1,2)@angles,np.eye(3),atol=1.e-5) or min(np.linalg.det(angles))<=0:
        raise ValueError('Captured joints must use proper rotations')
    if any(np.min(abs(path[:,0]-t))>1.e-6 or not np.isfinite(t) for t in spec['markers'].values()):
        raise ValueError('Each marker needs a corresponding pose')
    frames=[]
    for row,tracks in zip(path,poses):
        W={'HumanoidRootPart':I}
        for n,track in zip(names,tracks):
            W[n]=W[h[n][0]]@mat(track)
        frames.append((float(row[0]),W,row[1:].copy(),np.zeros(3)))
    return frames

def cut(src,dest,name,first,last,rate,heading,loop):
    from take import build_actor
    actor=load(src.parent,src.stem)
    doc=extract(src.parent,src.stem,first,last,rate,heading,loop)
    if not name.isidentifier() or (dest/name).exists():raise ValueError('Use a fresh destination and an identifier for the new clip')
    candidate=build_actor(dest,name,None,doc,60,links=actor.links,kind=doc['capture']['rig'])
    proof=compare(actor,candidate,first,0,last-first,rate,4,(heading,0))
    save(dest/name/'Comparison.json',proof)
    print(proof)
    if (proof['rotationDegrees']['maximum']>.005 or proof['displacement']['maximum']>.0035
        or proof['soleHeight']['maximum']>.0035 or proof['changedContacts']):
        raise ValueError('Playback differs from the source. Review Comparison.json')
    return proof

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('destination',type=Path)
    p.add_argument('name')
    p.add_argument('--frames',type=float,nargs=2,required=True)
    p.add_argument('--rate',type=float,default=30)
    p.add_argument('--heading',type=float,default=0.)
    p.add_argument('--loop',action='store_true')
    a=p.parse_args()
    cut(a.source,a.destination,a.name,*a.frames,a.rate,a.heading,a.loop)
