"""Prepare an offline edit for Blender from the decoded fitted motion and the compiled camera."""
import argparse,json,bisect,math
import numpy as np
from pathlib import Path
from take import load,read,cast_files,cf,save
from props import weapon

def edit_times(actor,markers,fps=60):
    """Give every displayed frame a key. Retain useful subframes outside Blender's near-key tolerance."""
    end=float(actor.ts[-1])
    result=[i/fps for i in range(math.ceil(end*fps))]+[end]
    if len(result)>1 and (result[-1]-result[-2])*fps<.03:result.pop(-2)
    for t in [*markers,*actor.ts]:
        i=bisect.bisect_left(result,t)
        if 0<i<len(result) and min(result[i]-t,t-result[i-1])*fps>.045:
            result.insert(i,float(t))
    return result

def bake(folder,actors):
    d=load(folder)
    stage=read(folder/'Stage.json')
    if set(actors)!=set(d.cast):raise ValueError('Pass each actor folder once')
    bundle={'stage':stage,'aspect':d.aspect,'duration':d.end/d.rate,'cast':{},'geometry':{},
            'cuts':[[s['start']/d.rate,s['name']] for s,_,_ in d.shots]}
    for name,actor in d.cast.items():
        path=(actors[name]/'Character.blend').resolve(strict=True)
        # Keep the decoded motion as the authority. Re-sample at exact displayed times.
        keys=[]
        prev=None
        # The subframes added for a grip turn must drive the skeleton too.
        events=[row[0] for row in stage['samples']]+list(stage['roles'][name].values())
        for t in edit_times(actor,events):
            w=actor.sample(t)
            local=np.stack([w[p][:3,:3].T@w[n][:3,:3] for n,p in zip(actor.names,actor.parents)])
            if prev is not None and (prev*local).sum((1,2)).min()<=1.:
                raise ValueError('Turn exceeds the editable time grid. Widen the key spacing in the source.')
            prev=local
            keys.append([float(t),*[cf(w[n]) for n in actor.names]])
        bundle['cast'][name]={'file':str(path),'bones':actor.names,'joint':actor.p.tolist(),'keys':keys}
    for name,prop in d.props.items():
        bundle['geometry'][name]=[a.tolist() for a in weapon(prop.spec['style'])]
    return bundle

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path);p.add_argument('scratch',type=Path)
    p.add_argument('--actor',action='append',default=[])
    a=p.parse_args()
    save(a.scratch,bake(a.folder,cast_files(a.actor)))
if __name__=='__main__':main()
