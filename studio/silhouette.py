"""Measure whether a designed R6 release reads in the selected shot, using dressed mesh projections."""
from pathlib import Path
import argparse
import numpy as np
from scipy.spatial import ConvexHull
from parts_export import collect
from direction import screen,read
from build import save

def geometry(src,links):
    _,_,bind,groups,_=collect(src)
    if set(bind)!=set(links) or any(not np.allclose(v['bind'],links[n]['bind']) for n,v in bind.items()):
        raise ValueError('Measurement rig differs from the take')
    hulls={}
    for bone in bind:
        v=np.vstack([v for (joint,_,_),blocks in groups.items() if joint==bone for v,*_ in blocks])
        hulls[bone]=v[ConvexHull(v).vertices]
    return hulls

def poly(vertices,matrix,view,aspect):
    image=screen(view,vertices@matrix[:3,:3].T+matrix[:3,3],aspect)
    if np.min(image[:,2])<.05:return None
    p=image[:,:2]*[aspect,1]
    return p[ConvexHull(p).vertices]

def margin(a,b):
    # Positive means open space even with both outlines filled. A negative result asks for a visual check.
    edges=np.vstack([np.roll(p,-1,axis=0)-p for p in (a,b)])
    axes=edges[:,::-1]*[1,-1]
    axes/=np.maximum(np.linalg.norm(axes,axis=1,keepdims=True),1e-8)
    u=a@axes.T;v=b@axes.T
    return float(max((u.min(0)-v.max(0)).max(),(v.min(0)-u.max(0)).max()))

def visible(p,aspect):
    return p is not None and (p.max(0)>0).all() and (p.min(0)<[aspect,1]).all()

def measure(d,geometry,rows,locked=False):
    results=[]
    for row in rows:
        actor=row['actor'];limb=row['limb']
        name={'RA':'Right Arm','LA':'Left Arm','RL':'Right Leg','LL':'Left Leg'}[limb]
        if 'Torso' not in d.cast[actor].names:raise ValueError('R6 release measurements require an R6 actor')
        for f in row['frames']:
            if not 0<=f<=d.end:raise ValueError('Outside take')
            w,_,view=d.at(f,locked)
            def hull(n):return poly(geometry[actor][n],w[actor][n],view,d.aspect)
            a,b=hull('Torso'),hull(name)
            ok=all(visible(p,d.aspect) for p in (a,b))
            value=margin(a,b) if ok else None
            results.append(dict(actor=actor,frame=f,limb=limb,
                gapAt1080=round(value*1080,2) if ok else None,
                review=not ok or value<row.get('minHeight',.0025) or value>row.get('maxHeight',.075)))
    return results

def frame_edges(d,geo,rows):
    """For wide proof shots, watch the dressed hull including hair, hems and soles."""
    results=[]
    for row in rows:
        a,b=row.get('span',[0,d.end])
        if not 0<=a<=b<=d.end:raise ValueError('Outside framing span')
        actor=row['actor']
        names=row.get('joints',list(geo[actor]))
        limit=row.get('margin',.025)
        if not 0<=limit<.5:raise ValueError('Bad framing margin')
        worst=1.;bad=[];closest=None
        for f in np.linspace(a,b,max(1,int(np.ceil((b-a)*2))+1)):
            w,_,view=d.at(f)
            for n in names:
                m=w[actor][n]
                p=screen(view,geo[actor][n]@m[:3,:3].T+m[:3,3],d.aspect)
                value=float(min(p[:,:2].min(),1-p[:,:2].max())) if p[:,2].min()>.05 else -1.
                if value<worst:worst=value;closest=[float(f),n]
                if value<limit:bad.append([float(f),n])
        results.append(dict(actor=actor,margin=limit,closest=closest,minSpace=round(worst,5),review=bool(bad),issues=bad))
    return results

def review(d,actors):
    check=d.doc.get('separation',[])
    bounds=d.doc.get('framingChecks',[])
    geo={n:geometry(actors[n],d.cast[n].links) for n in {r['actor'] for r in check+bounds}}
    return dict(framing=frame_edges(d,geo,bounds),shot=measure(d,geo,check),locked=measure(d,geo,check,True) if 'locked' in d.doc else [],
                note='Conservative projected gap between the dressed limb and torso hulls in 1080p pixels. Other limbs, hair and props can still occlude the gap. Inspect the movie.')

def main():
    from take import load,cast_files
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--actor',action='append',default=[])
    a=p.parse_args()
    d=load(a.folder)
    if not (d.doc.get('separation') or d.doc.get('framingChecks')):p.error('Specify separation or framingChecks in Direction.json')
    result=review(d,cast_files(a.actor))
    save(a.folder/'Silhouette.json',result)
    print('Review framing',[(x['actor'],x['closest'],x['minSpace']) for x in result['framing'] if x['review']])
    print('Tested',len(result['shot']),'projected releases. Review',[(x['actor'],x['limb'],x['frame'],x['gapAt1080']) for x in result['shot'] if x['review']])
if __name__=='__main__':main()
