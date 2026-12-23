"""Turn complete R6 studies into editable landmark proposals. All new bends are estimates."""
import argparse
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from reference_bank import BASE,modules,read
from build import save

def extract(v,identifier,hz=60):
    if hz not in (30,60,120):raise ValueError('Choose 30, 60 or 120')
    root=v/BASE
    r=next((x for x in read(root/'Bank.json') if x['id']==identifier),None)
    if not r or r['missing'] or r['keys']<2:
        raise ValueError('Use a complete clip. For overlays, isolate the active channels first.')
    k,_,_=modules()
    src=k.load(root/'studio_dump'/r['file'])
    keys,_=k.keys(src,r['name'])
    times=sorted([key['t'] for key in keys]+list(np.arange(0,r['seconds'],1/hz)))
    marks={};frames=[]
    for key in keys:
        for m in key.get('markers',[]):
            name=m['name'];tag=name;i=2
            while tag in marks:tag=name+'_'+str(i);i+=1
            marks[tag]=key['t']
    for t in times:
        if frames and t-frames[-1]['time']<1e-6:continue
        W=k.pose_world(src,keys,t)
        def at(n,x,y,z):
            return (W[n]@np.array([x,y,z,1]))[:3]+[0,3,0]
        row=dict(time=t,Neck=at('Torso',0,1,0),Crown=at('Head',0,.5,0),support=[],orientations={})
        for side,s in [('Left',-1),('Right',1)]:
            a=side+' Arm';b=side+' Leg'
            row[side+'Hip']=at('Torso',s*.5,-1,0)
            row[side+'Shoulder']=at('Torso',s*1,.55,0)
            row[side+'Wrist']=at(a,0,-.78,0)
            row[side+'Palm']=at(a,0,-1,0)
            row[side+'Ankle']=at(b,0,-.79,0)
            row[side+'Toe']=at(b,0,-.79,-.46)
            # Reconstruct a bend cue in the source limb frame. Human review required.
            for n,prox,dist,mid,sign in [(a,'Shoulder','Wrist','Elbow',1),(b,'Hip','Ankle','Knee',-1)]:
                start,end=row[side+prox],row[side+dist]
                delta=end-start
                axis=delta/max(.00001,np.linalg.norm(delta))
                pole=W[n][:3,2]*sign
                bend=.11+.36*np.clip(1-np.linalg.norm(delta)/1.8,0,1)
                row[side+mid]=.5*(start+end)+bend*(pole-axis*(axis@pole))
            floor=(k.CORN*k.SIZE[b]@W[b][:3,:3].T+W[b][:3,3])[:,1].min()+3
            if abs(floor)<.045:row['support'].append(side)
            for name,n in [(side+'Hand',a),(side+'Foot',b),('Head','Head')]:
                row['orientations'][name]=Rotation.from_matrix(W[n][:3,:3]).as_matrix().tolist()
        frames.append({n:x.tolist() if isinstance(x,np.ndarray) else x for n,x in row.items()})
    for m,t in marks.items():marks[m]=min((r['time'] for r in frames),key=lambda v:abs(v-t))
    return dict(frames=frames,markers=marks,floor=0.,study=dict(id=identifier,credit=r['credit'],digest=r['digest'],
        inferred=['knees','elbows','floor contact','hand and foot orientation from rigid limb'],
        extra=r['extra'],review='Check poles, toes, support, grip, floor and root travel before export.'))

if __name__=='__main__':
    from library import locate
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('identifier');p.add_argument('output',type=Path);p.add_argument('--vault')
    p.add_argument('--fps',type=int,default=60)
    a=p.parse_args()
    save(a.output,extract(locate(a.vault),a.identifier,a.fps))
