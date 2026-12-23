"""Fit camera-corrected, manually reviewed 3D landmarks to either measured skeleton."""
from pathlib import Path
import argparse,json
import numpy as np
from motion import I,cf,rig
from targets import swing
from rig_profile import profile,read_bind
from articulated import place
from build import save

def unit(v):
    if np.linalg.norm(v)<1e-6:raise ValueError('Coincident landmarks or ambiguous plane')
    return v/np.linalg.norm(v)

def basis(right,up):
    y=unit(up);z=unit(np.cross(right,y))
    return np.stack([np.cross(y,z),y,z],axis=1)

def fit(doc,links):
    kind=profile(links)['rig']
    art=kind=='R15'
    order=list(rig(kind))
    h={n:[links[n]['parent'],np.array(links[n]['bind'][:3])] for n in order}
    root=order[0]
    rows=doc['frames']
    times=np.asarray([x['time'] for x in rows],float)
    if len(rows)<2 or times[0]!=0 or not np.isfinite(times).all() or np.any(np.diff(times)<=0):
        raise ValueError('Use original, increasing timestamps starting at zero')
    required=['Neck','Crown']+[s+n for s in ('Left','Right') for n in
        ('Hip','Knee','Ankle','Toe','Shoulder','Elbow','Wrist','Palm')]
    inferred=[];xyz={}
    for n in required:
        good=[i for i,row in enumerate(rows) if row.get(n) is not None]
        if not good or good[0]!=0 or good[-1]!=len(rows)-1:
            raise ValueError('Mark first and last '+n)
        values=np.asarray([rows[i][n] for i in good],float)
        if values.shape!=(len(good),3) or not np.isfinite(values).all():raise ValueError('Check '+n)
        for a,b in zip(good,good[1:]):
            if b>a+1:
                if times[b]-times[a]>.15:raise ValueError('Review occlusion at '+n+' '+str(times[a]))
                inferred.append([n,a+1,b-1])
        xyz[n]=np.stack([np.interp(times,times[good],v) for v in values.T],1)
    hips=.5*(xyz['RightHip']+xyz['LeftHip'])
    scale=np.mean([h[s+('UpperLeg' if art else ' Leg')][1][1]-np.min(np.asarray(links[s+('Foot' if art else ' Leg')]['sole'])[:,1]) for s in ('Right','Left')])
    actor_leg=np.median([np.linalg.norm(xyz[s+'Hip']-xyz[s+'Knee'],axis=1)+np.linalg.norm(xyz[s+'Knee']-xyz[s+'Ankle'],axis=1) for s in ('Right','Left')])
    if actor_leg<1e-5:raise ValueError('Check source leg lengths')
    factor=scale/actor_leg
    poses=[];path=[];previous={};anchors={};errors=[]
    for i,(row,t) in enumerate(zip(rows,times)):
        p={n:data[i] for n,data in xyz.items()}
        W={'HumanoidRootPart':I}
        up=p['Neck']-hips[i]
        hip=basis(p['RightHip']-p['LeftHip'],up)
        chest=basis(p['RightShoulder']-p['LeftShoulder'],up)
        place(W,h,root,hip if art else chest)
        if art:place(W,h,'UpperTorso',chest)
        place(W,h,'Head',basis(p.get('RightShoulder')-p['LeftShoulder'],p['Crown']-p['Neck']))
        for side in ('Right','Left'):
            for limb,joints in [('Arm',('Shoulder','Elbow','Wrist','Palm')),('Leg',('Hip','Knee','Ankle','Toe'))]:
                a,b,c,d=[p[side+n] for n in joints]
                if art:
                    u,l=side+'Upper'+limb,side+'Lower'+limb
                    tip=side+('Hand' if limb=='Arm' else 'Foot')
                    for n,nxt,goal in [(u,l,b-a),(l,tip,c-b),(tip,None,d-c)]:
                        neutral=h[nxt][1]-h[n][1] if nxt else np.array([0.,-1,0] if limb=='Arm' else [0.,0,-1])
                        # Parallel transport roll through straight poses instead of flipping the pole.
                        base=previous.get(n,chest if limb=='Arm' else hip)
                        R=swing(base@neutral,unit(goal))@base
                        place(W,h,n,R);previous[n]=R
                else:
                    n=side+' '+limb
                    aim=unit(.75*(c-a)+.25*(b-a))
                    place(W,h,n,swing(chest@np.array([0.,-1,0]),aim)@chest)
        # Optional observed orientation for a head, hand or foot. Never bypass the joint pivot.
        for n,value in row.get('orientations',{}).items():
            if n not in ('Head','LeftHand','RightHand','LeftFoot','RightFoot'):raise ValueError('Unsupported orientation '+n)
            if n not in h:continue
            R=np.asarray(value,float)
            if R.shape!=(3,3) or not np.isfinite(R).all() or not np.allclose(R.T@R,np.eye(3),atol=1e-5) or np.linalg.det(R)<0:
                raise ValueError('Expected a proper rotation on '+n)
            place(W,h,n,R);previous[n]=R
        displacement=(hips[i]-hips[0])*factor
        support=row.get('support',[])
        if not isinstance(support,list) or set(support)-{'Left','Right'}:raise ValueError('Label support sides')
        anchors={s:v for s,v in anchors.items() if s in support}
        shifts=[]
        for s in support:
            n=s+('Foot' if art else ' Leg')
            boot=np.asarray(links[n]['sole'])@W[n][:3,:3].T+W[n][:3,3]+displacement
            point=boot.mean(0);point[1]=boot[:,1].min()
            if s not in anchors:anchors[s]=point*[1,0,1]
            shifts.append(anchors[s]-point)
        if shifts:
            displacement+=np.mean(shifts,axis=0)
            errors.append(float(np.max(np.linalg.norm(shifts-np.mean(shifts,axis=0),axis=1))))
        poses.append([cf(np.linalg.inv(W[h[n][0]])@W[n]) for n in order])
        path.append([float(t),*displacement])
    result=dict(performance=True,loop=False,markers=doc.get('markers',{}),
        reference=dict(study=doc.get('study'),inferred=inferred,scale=float(factor),maxSupportResidual=max(errors,default=0),
                       notes='Depth, occluded landmarks and axial roll require visual review.'),
        capture=dict(links=links,rig=kind,joints=order,poses=poses,path=path,bind=[links[n]['bind'] for n in order]))

    if 'floor' in doc:
        from take_slice import reconstruct
        from contact_review import between
        fy=float(doc['floor'])
        if not np.isfinite(fy):raise ValueError('Check floor')
        sole={n:np.asarray(r['sole']) for n,r in links.items() if 'sole' in r}
        solved=reconstruct(result,kind,h)
        base=np.array([min((v@W[n][1,:3]).min()+W[n][1,3] for n,v in sole.items())+d[1] for _,W,d,_ in solved])
        lifts=np.maximum(0,fy-base)
        for f,dy in zip(solved,lifts):f[2][1]+=dy
        corner=np.maximum(0,fy-between(solved,h,sole))
        lifts+=np.maximum(np.r_[corner,0],np.r_[0,corner])
        for coord,dy in zip(path,lifts):coord[2]+=dy
        result['reference']['floorRepair']=dict(plane=fy,minBefore=float(base.min()),maxLift=float(lifts.max()),
            minAfter=float(min((base+lifts).min(),between(reconstruct(result,kind,h),h,sole).min())))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('landmarks',type=Path);p.add_argument('bind',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args()
    result=fit(json.loads(args.landmarks.read_text(encoding='utf8')),read_bind(args.bind))
    save(args.output,result);print(result['reference'])
