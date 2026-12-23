"""Compare two exported performances after decoding Motor6Ds, travel and interpolation.

An interval is in source frames. Only the nominated heading and XZ origin are removed.
Keep time, vertical position, grip movement and the full joint rotations observable.
"""
import argparse,json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from motion import rot,mat,rig
from duet import decode
from direction import Actor,read

def load(folder,name):
    links=read(folder/'MotionBind.json')
    events=read(folder/(name+'.events.json'))
    if not events.get('path'):raise ValueError('Use exports with controller travel for comparison')
    expected=rig(events['rig'])
    if set(links)!=set(expected) or any(links[k]['parent']!=v[0] for k,v in expected.items()):
        raise ValueError('Unexpected hierarchy or bind')
    links={n:links[n] for n in expected}
    h={n:[r['parent'],r['bind'][:3]] for n,r in links.items()}
    frames=decode(folder,name,h,{n:mat(r['bind']) for n,r in links.items()})
    if len(frames)!=len(events['path']) or any(abs(t-v[0])>1e-5 for (t,*_),v in zip(frames,events['path'])):
        raise ValueError('Sequence and travel clocks disagree')
    return Actor(links,frames)

def sample(actor,start,offsets,rate,heading=0,relative=True):
    times=(start+offsets)/rate
    if times.min()<-1e-6 or times.max()>actor.ts[-1]+1e-6:raise ValueError('Requested check exceeds the performance')
    U=rot(y=-heading)[:3,:3]
    points=[];turns=[];contacts=[]
    for t in times:
        W=actor.sample(t)
        points.append([U@actor.point(W,n) for n in actor.names]+[U@W['HumanoidRootPart'][:3,3]])
        turns.append([U@W[n][:3,:3] for n in actor.names])
        contacts.append([(np.asarray(actor.links[n]['sole'])@W[n][1,:3]).min()+W[n][1,3] for n in actor.names if 'sole' in actor.links[n]])
    points=np.asarray(points)
    if relative:
        # Undo the stage rotation about the measured pivot, as in take_slice.
        pivot=actor.p[0]
        points-=points[0,-1].copy()*[1,0,1]
        points[:,:-1]+=pivot-U@pivot
    return points,np.asarray(turns),np.asarray(contacts)

def compare(base,target,start=0.,offset=0.,frames=None,hz=30,sub=4,angles=(0.,0.),relative=True):
    if base.names!=target.names:raise ValueError('Compare matching rigs')
    if not 0<hz<=480 or not 1<=sub<=32 or not np.isfinite([*angles,start,offset]).all():raise ValueError('Check the two starts, headings and sample rate')
    if frames is None:
        frames=base.ts[-1]*hz-start
        if abs(target.ts[-1]*hz-offset-frames)>.0001:raise ValueError('Duration changed. Choose a range for a partial comparison.')
    if not np.isfinite(frames) or not 0<frames<=hz*3600:raise ValueError('Use a positive length in frames')
    steps=np.arange(0,frames,1/sub)
    steps=np.unique(np.round(np.r_[steps,frames],7))
    # Also check every authored pose in both files, including accents between grid ticks.
    for actor,s in ((base,start),(target,offset)):
        raw=actor.ts*hz-s
        steps=np.union1d(steps,np.round(raw[(raw>0)&(raw<frames)],6))
    A,R,ca=sample(base,start,steps,hz,angles[0],relative)
    B,S,cb=sample(target,offset,steps,hz,angles[1],relative)
    distance=np.linalg.norm(A-B,axis=-1)
    angle=Rotation.from_matrix((R.swapaxes(-2,-1)@S).reshape(-1,3,3)).magnitude().reshape(len(steps),-1)
    def high(array,names):
        i,j=np.unravel_index(array.argmax(),array.shape)
        return dict(maximum=round(float(array[i,j]),8),part=names[j],baseFrame=round(float(start+steps[i]),5),candidateFrame=round(float(offset+steps[i]),5))
    soles=[n for n in base.names if 'sole' in base.links[n]]
    if len(soles)!=2 or [n for n in target.names if 'sole' in target.links[n]]!=soles:
        raise ValueError('Measure both soles')
    changes=(ca<=.025)!=(cb<=.025)
    return dict(samples=len(steps),rate=hz,heading=list(angles),relativeXZ=relative,
                displacement=high(distance,base.names+['HumanoidRootPart']),
                rotationDegrees=high(np.rad2deg(angle),base.names),
                soleHeight=high(abs(ca-cb),soles),changedContacts=int(np.sum(changes)),
                firstContactChange=round(float(start+steps[np.where(changes)[0][0]]),5) if changes.any() else None)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('baseline',type=Path,help='Original .rbxmx next to MotionBind.json and .events.json')
    p.add_argument('candidate',type=Path)
    p.add_argument('--start',type=float,default=0)
    p.add_argument('--offset',type=float,help='Candidate start in frames. Defaults to --start')
    p.add_argument('--frames',type=float,help='Interval length including the final boundary')
    p.add_argument('--rate',type=float,default=30)
    p.add_argument('--substeps',type=int,default=4)
    p.add_argument('--headings',type=float,nargs=2,default=(0,0))
    p.add_argument('--absolute',action='store_true',help='Compare world origins too')
    p.add_argument('--limit',type=float,nargs=2,metavar=('STUDS','DEGREES'))
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    if a.limit and (not np.isfinite(a.limit).all() or min(a.limit)<0):p.error('Use finite nonnegative limits')
    result=compare(*(load(f.parent,f.stem) for f in (a.baseline,a.candidate)),a.start,
                   a.start if a.offset is None else a.offset,a.frames,a.rate,a.substeps,a.headings,not a.absolute)
    text=json.dumps(result,indent=2,allow_nan=False)
    if a.out:a.out.write_text(text+'\n',encoding='utf8')
    print(text)
    if a.limit and (max(result[k]['maximum'] for k in ('displacement','soleHeight'))>a.limit[0]
                    or result['rotationDegrees']['maximum']>a.limit[1] or result['changedContacts']):
        raise SystemExit(1)
if __name__=='__main__':main()
