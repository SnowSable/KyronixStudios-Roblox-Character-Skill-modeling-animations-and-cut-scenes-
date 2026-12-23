"""Recognise a measured neutral actor by its body graph, never a filename."""
from pathlib import Path
import argparse,json
import numpy as np
from motion import rig,mat,rot

def unique(items):
    out={}
    for k,v in items:
        if k in out:raise ValueError('Duplicate key '+k)
        out[k]=v
    return out

def read_bind(file):
    return json.loads(Path(file).read_text(encoding='utf-8-sig'),object_pairs_hook=unique)

def detect(links,requested='auto'):
    if not isinstance(links,dict):raise ValueError('Expected a joint dictionary')
    graphs={k:rig(k) for k in ('R6','R15')}
    candidates=[k for k,h in graphs.items() if set(h)==set(links)]
    if not candidates:
        k=min(graphs,key=lambda k:len(set(graphs[k])^set(links)))
        raise ValueError(f'Incomplete or mixed skeleton. Closest {k}, missing {sorted(set(graphs[k])-set(links))}, unexpected {sorted(set(links)-set(graphs[k]))}')
    kind=candidates[0]
    if requested not in (None,'auto',kind):raise ValueError(f'Measured {kind}, requested {requested}. Supply a matching bind.')
    for name,(parent,_) in graphs[kind].items():
        row=links[name]
        if not isinstance(row,dict) or row.get('parent')!=parent:raise ValueError(f'{kind} needs {parent} -> {name}')
        raw=np.asarray(row.get('bind'),float)
        if raw.shape!=(12,) or not np.isfinite(raw).all():raise ValueError('Invalid rest frame '+name)
        r=mat(raw)[:3,:3]
        if not np.allclose(r.T@r,np.eye(3),atol=1e-5) or np.linalg.det(r)<0:raise ValueError('Reflected or scaled joint '+name)
        for field in ('palm','center','size'):
            if field not in row:continue
            v=np.asarray(row[field],float)
            if v.shape!=(3,) or not np.isfinite(v).all() or (field=='size' and min(v)<=0):raise ValueError('Invalid '+name+' '+field)
        for group,points in row.get('clearance',{}).items():
            if group not in links or group==name:raise ValueError('Check clearance target '+group)
            q=np.asarray(points,float)
            if q.ndim!=2 or q.shape[1]!=3 or len(q)<1 or not np.isfinite(q).all():raise ValueError('Invalid costume points on '+name)
        if row.get('enabled') is False:raise ValueError('Disabled body joint '+name)
        if row.get('kinematic') is False:raise ValueError('Force-driven joint needs separate tracking review: '+name)
    return kind

def profile(links,requested='auto'):
    kind=detect(links,requested)
    from build import measured_soles
    sole=measured_soles(kind,links)
    p={n:np.array(r['bind'][:3],float) for n,r in links.items()}
    lengths={};probes={};notes=[]
    art=kind=='R15'
    for side,sign in [('Right',1),('Left',-1)]:
        for limb,end in [('Arm','Hand'),('Leg','Foot')]:
            name=side+('Upper' if art else ' ')+limb
            other=('Left' if sign==1 else 'Right')+('Upper' if art else ' ')+limb
            if sign*(p[name]-p[other])[0]<=0:raise ValueError('Check left/right labels and floor frame '+name)
            if art:
                mid=side+'Lower'+limb
                u=p[mid]-p[name];v=p[side+end]-p[mid]
                a,b=map(float,map(np.linalg.norm,(u,v)))
                if min(a,b)<1e-5:raise ValueError('Zero length segment '+name)
                lengths[side+limb]=[a,b]
                # Find the bend axis in actor space, then express it in the actual joint frame.
                goal=np.array([0.,0.,-1. if limb=='Arm' else 1.])
                axis=np.cross(v,goal)
                if np.linalg.norm(axis)<1e-5:raise ValueError('Ambiguous neutral axis '+mid)
                axis/=np.linalg.norm(axis)
                J=mat(links[mid]['bind'])[:3,:3]
                from scipy.spatial.transform import Rotation
                change=J@Rotation.from_rotvec(J.T@axis*.12).as_matrix()@J.T@v-v
                if change@goal<=0:raise ValueError('Failed bend probe '+mid)
                probes[mid]=dict(jointAxis=(J.T@axis).tolist(),delta=change.tolist())
            elif limb=='Leg':lengths[name]=[float(p[name][1]-sole[name][:,1].min())]
            elif 'palm' in links[name]:lengths[name]=[float(np.linalg.norm(p[name]-links[name]['palm']))]
    if art and min(p['Head'][1]-p['UpperTorso'][1],p['UpperTorso'][1]-p['LowerTorso'][1])<=0:
        raise ValueError('Check torso order and floor direction')
    if not any('front' in row for row in links.values()):notes.append('Confirm forward against the face in the supplied upright floor frame.')
    return dict(rig=kind,segments=lengths,probes=probes,feet={n:np.ptp(v,axis=0).tolist() for n,v in sole.items()},
                hands=[n for n,r in links.items() if 'palm' in r],notes=notes)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('bind');cli.add_argument('--rig',default='auto')
    a=cli.parse_args()
    try:print(json.dumps(profile(read_bind(a.bind),a.rig),indent=2))
    except (ValueError,TypeError,OSError) as exc:cli.error(str(exc))
