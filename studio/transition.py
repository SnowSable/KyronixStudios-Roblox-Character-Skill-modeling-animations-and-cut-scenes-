"""Join two fitted performances on a shared clock and a measured support."""
import argparse
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from direction import read,apply
from compare_motion import load
from motion import cf,T
from build import save

def boots(actor,W):
    return {n:(np.asarray(r['sole'])@W[n][:3,:3].T+W[n][:3,3]) for n,r in actor.links.items() if 'sole' in r}

def sample(actor,t):
    W=actor.sample(t)
    xyz=np.array([apply(W[n],actor.links[n].get('center',p)) for n,p in zip(actor.names,actor.p)])
    feet=boots(actor,W)
    return xyz,feet

def cost(a,b,start,entry,span):
    if a.links!=b.links:raise ValueError('Refit both sources to one measured bind')
    if span<=0 or min(start,entry)<0 or start+span>a.ts[-1]+1e-7 or entry+span>b.ts[-1]+1e-7:
        raise ValueError('Invalid overlap')
    errors=[];last=None
    for u in np.linspace(0,span,5):
        x,f=sample(a,start+u);y,g=sample(b,entry+u)
        shared=any(max(abs(v[:,1].min()),abs(g[n][:,1].min()))<.035 for n,v in f.items())
        mismatch=np.linalg.norm((x-x[0])-(y-y[0]),axis=1).mean()
        dv=0 if last is None else np.linalg.norm((x-y)-last,axis=1).mean()*4/span
        errors.append(mismatch+.055*dv+.46*(not shared))
        last=x-y
    return float(np.mean(errors))

def choose(pairs,span,window):
    # Fit the same edit points to both rigs. Trimming is opt-in.
    if not np.isfinite([span,window]).all() or span<=0 or window<0:raise ValueError('Invalid edit window')
    ends=np.array([[a.ts[-1],b.ts[-1]] for a,b in pairs])
    if np.any(np.ptp(ends,axis=0)>1e-6) or ends.min()<=span+window:raise ValueError('Check source lengths')
    choices=[]
    trims=np.linspace(0,window,min(12,int(np.ceil(window*30)))+1)
    for x in trims:
        for y in trims:
            start=float(ends[:,0].min()-span-x)
            score=sum(cost(a,b,start,y,span) for a,b in pairs)/len(pairs)
            choices.append((score+.15*(x+y),start,float(y)))
    return min(choices)

def mix(a,b,u):
    return (1-u)*a+u*b

def join(a,b,ea,eb,start,entry,span,fps=60):
    score=cost(a,b,start,entry,span)
    if fps not in (30,60,120) or ea['rig']!=eb['rig']:raise ValueError('Check rig or frame rate')
    end=start+span
    marks=dict(BlendIn=start,BlendOut=end)
    omitted=[]
    for event,prefix,offset,lo,hi in [(ea,'A_',0.,0.,end),(eb,'B_',start-entry,entry,b.ts[-1])]:
        for key,t in event['markers'].items():
            if lo-1e-7<=t<=hi+1e-7:marks[prefix+key]=float(np.clip(t,lo,hi)+offset)
            else:omitted.append(prefix+key)
    if omitted:raise ValueError('Trim would discard events '+str(omitted)+'. Shorten --window or cut explicitly.')
    # Preserve both grids in the overlap and each original clock outside it.
    candidates=[*(t for t in a.ts if t<=end),*(t+start-entry for t in b.ts if t>=entry),
                *marks.values(),*np.linspace(start,end,1+int(np.ceil(span*fps)))]
    ts=[]
    for t in sorted(candidates):
        if not ts or t-ts[-1]>5e-7:ts.append(round(float(t),7))
    mid=span*.5
    A=a.sample(start+mid);B=b.sample(entry+mid)
    fa,fb=boots(a,A),boots(b,B)
    common=[n for n in fa if max(abs(fa[n][:,1].min()),abs(fb[n][:,1].min()))<.04]
    anchor=min(common,key=lambda n:np.linalg.norm(fa[n].mean(0)-fb[n].mean(0)-(A['HumanoidRootPart']-B['HumanoidRootPart'])[:3,3])) if common else None
    shift=((fa[anchor].mean(0)-fb[anchor].mean(0)) if anchor else
           (A['HumanoidRootPart']-B['HumanoidRootPart'])[:3,3])*[1,0,1]
    poses=[];path=[];before=[];after=[]
    for t in ts:
        x=float(np.clip((t-start)/span,0,1))
        w=x*x*x*(10+x*(-15+6*x))
        A=a.sample(t);B=b.sample(t-start+entry)
        root='HumanoidRootPart'
        d=mix(A[root][:3,3],B[root][:3,3]+shift,w)
        W={root:T(*d)}
        row=[]
        for n,p,parent in zip(a.names,a.p,a.parents):
            M=np.linalg.inv(A[parent])@A[n];N=np.linalg.inv(B[parent])@B[n]
            R=M[:3,:3]
            r=R@Rotation.from_rotvec(w*Rotation.from_matrix(R.T@N[:3,:3]).as_rotvec()).as_matrix()
            q=mix(M[:3,:3]@p+M[:3,3],N[:3,:3]@p+N[:3,3],w)
            L=T(*(q-r@p));L[:3,:3]=r
            W[n]=W[parent]@L
            row.append(cf(L))
        if 0<x<1:
            f,g,h=[boots(a,U) for U in (A,B,W)]
            def floor(j):return min(v[:,1].min() for v in j.values())
            # Preserve flight and changing floor height on the source tracks.
            d[1]+=mix(floor(f),floor(g),w)-floor(h)
            if anchor:
                goal=mix(f[anchor].mean(0),g[anchor].mean(0)+shift,w)
                diff=(goal-h[anchor].mean(0))*[1,0,1]
                confidence=np.clip(1-max(abs(j[anchor][:,1].min()) for j in (f,g))/.08,0,1)
                before.append(np.linalg.norm(diff))
                d+=confidence*diff
                after.append(np.linalg.norm((1-confidence)*diff))
        path.append([t,*d]);poses.append(row)
    return dict(performance=True,loop=False,markers=marks,
        transition=dict(sources=[ea['name'],eb['name']],exitStart=start,entry=entry,span=span,
        score=score,anchor=anchor,peakTargetErrorBefore=max(before,default=None),peakTargetErrorAfter=max(after,default=None)),
        capture=dict(rig=ea['rig'],links=a.links,joints=a.names,path=path,poses=poses,bind=[a.links[n]['bind'] for n in a.names]))

def compile_pair(folder,left,right,out,name,span=.24,window=0.,kinds=('R6','R15')):
    from argparse import Namespace
    from tempfile import TemporaryDirectory
    from build import build
    if not all(n.isidentifier() for n in [left,right,name]):raise ValueError('Use clip names')
    pairs=[(load(folder/k,left),load(folder/k,right)) for k in kinds]
    _,start,entry=choose(pairs,span,window)
    docs=[]
    for k,(a,b) in zip(kinds,pairs):
        events=[read(folder/k/(n+'.events.json')) for n in (left,right)]
        docs.append(join(a,b,*events,start,entry,span))
    with TemporaryDirectory() as temp:
        src=Path(temp)/'join.json'
        for k,doc in zip(kinds,docs):
            print(k,doc['transition'])
            save(src,doc)
            build(Namespace(out=out,bind=folder/k/'MotionBind.json',moves=name,source=src,
                quality='high',costume=None,design=None,blind=False,weapon=False,blender=None,
                look='anime',style='martial',baked=False,fps=60,tier='advanced'),k)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path);p.add_argument('first');p.add_argument('second')
    p.add_argument('out',type=Path);p.add_argument('name')
    p.add_argument('--span',type=float,default=.24);p.add_argument('--window',type=float,default=0)
    p.add_argument('--rig',choices=('R6','R15','both'),default='both')
    a=p.parse_args()
    compile_pair(a.folder,a.first,a.second,a.out,a.name,a.span,a.window,('R6','R15') if a.rig=='both' else [a.rig])
