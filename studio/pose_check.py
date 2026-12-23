"""Measure reconstructed joint motion. Flags request inspection, never certify art."""
import numpy as np
from scipy.spatial.transform import Rotation
from posing import foot,landmark,scale
from targets import prepare,sample

def xyz(W,name,p):
    return (W[name]@np.r_[p,1])[:3]

def inspect_motion(frames,h,sole,spec):
    result=dict(flags=[],pivots={},support=[],contacts=[],speed={},peakTimes={})
    flags=result['flags']
    flow=spec.get('flow',{})
    result['releases']={}
    from articulation import pivots
    centers=pivots(spec,'R6' if 'Torso' in h else 'R15',h) if flow else {}
    if centers:result['motorCompensation']={}
    ts=np.array([x[0] for x in frames])
    dt=np.diff(ts)
    if min(dt)<=0:raise ValueError('Non-monotone frames')
    from stance import region,inspect_stances,inspect_braces,FRAME_EPS
    if flow:inspect_braces(result,frames,h,spec)
    inspect_stances(result,frames,h,sole,flow)
    if flow.get('stride'):
        import stride
        stride.inspect(result,frames,h,sole,flow)
    def marked(t,n):
        if n.endswith(' Arm') and any(s['side']+' Arm'==n and region(s)[0]-FRAME_EPS<=t*flow['rate']<=region(s)[-1]+FRAME_EPS for s in flow.get('brace',[])):return True
        if n in ('Left Leg','Right Leg') and any(region(s)[0]-FRAME_EPS<=t*flow['rate']<=region(s)[-1]+FRAME_EPS for s in flow.get('stance',[])):return True
        return any(a['span'][0]-1e-7<=t<=a['span'][1]+1e-7 and n in a.get('joints',h)
                   for a in spec.get('accents',[]))
    for n,(par,p) in h.items():
        rel=np.array([np.linalg.inv(W[par])@W[n] for t,W,path,q in frames])
        gap=np.linalg.norm((rel@np.r_[p,1])[:,:3]-p,axis=1)
        if n in centers:
            result['motorCompensation'][n]=float(max(gap))
            center=centers[n]
            gap=np.linalg.norm((rel@np.r_[center,1])[:,:3]-center,axis=1)
        step=np.degrees(Rotation.from_matrix(rel[:-1,:3,:3].transpose(0,2,1)@rel[1:,:3,:3]).magnitude())
        speed=step/dt
        result['speed'][n]=round(float(max(speed)),2)
        result['peakTimes'][n]=float(ts[speed.argmax()+1])
        if par!='HumanoidRootPart':
            result['pivots'][n]=round(float(max(gap)),6)
            lim=spec.get("lengths",{}).get(n,scale(n,h,sole))*.12 if n.endswith((' Arm',' Leg')) else .015
            tag=n[0]+n.split()[-1][0]
            release=flow.get('release',{}).get(tag) if n.endswith((' Arm',' Leg')) else None
            if release:
                frames0=np.array(release['keys'],float)
                extent=spec.get("lengths",{}).get(n,scale(n,h,sole))
                most=gap.argmax()
                result['releases'][n]=dict(peakStuds=round(float(gap[most]),5),peakFrame=round(float(ts[most]*flow['rate']),4),
                    fraction=round(float(gap[most]/extent),5),start=float(gap[0]),end=float(gap[-1]))
                if max(gap)>extent*release.get('budget',.45)+1e-5:flags.append(n+' release over budget')
                if not release.get('continuation') and max(gap[0],gap[-1])>lim:flags.append(n+' incomplete return')
                # Retain the ordinary offset check wherever this performance track is at rest.
                from flow import Curve
                fn=Curve(frames0,4,flow['end'])
                if any(g>lim and not marked(t,n) and np.linalg.norm(fn(t*flow['rate']))<1e-6 for g,t in zip(gap,ts)):
                    flags.append(n+' unplanned joint offset')
            elif any(g>lim and not marked(t,n) for g,t in zip(gap,ts)):flags.append(n+' check joint offset')
        if any(d>=85 or (d>42 and not marked(t,n)) for d,t in zip(step,ts[1:])):
            flags.append(n+' inspect abrupt turn')
        if spec.get('loop') and not np.allclose(rel[0],rel[-1],atol=.0001):flags.append(n+' loop seam')
    flow=spec.get('flow',{})
    plants=list(spec.get('plants',[]))
    plants.extend({**s,'span':np.array(s['span'])/flow['rate']} for s in flow.get('support',[]))
    for plant in plants:
        a,b=plant['span']
        n=foot(plant['side'],h)
        point=landmark(sole[n],plant.get('point','center'))
        pts=np.array([xyz(W,n,point)+path for t,W,path,_ in frames if a-1e-7<=t<=b+1e-7])
        drift=np.linalg.norm(pts[:,[0,2]]-pts[0,[0,2]],axis=1).max()
        lift=abs(pts[:,1]-plant.get('height',0)).max()
        result['support'].append(dict(joint=n,drift=float(drift),heightError=float(lift)))
        if drift>.035 or lift>.055:flags.append(n+' review support')
    for src in prepare(spec.get('targets',[]),ts[-1]):
        errors=[]
        for t,W,path,_ in frames:
            a,b=src['span'];fade=src.get('fade',.05)
            if not a+fade-1e-7<=t<=b-fade+1e-7:continue
            s=sample(src,t,W,path)
            arm=s['limb']=='arm'
            n=s['side']+ ((' Arm' if arm else ' Leg') if 'Torso' in h else ('Hand' if arm else 'Foot'))
            errors.append(np.linalg.norm(xyz(W,n,s.get('tip',h[n][1]))-s['target']))
        if not errors:flags.append('Target never reaches full weight')
        else:
            result['contacts'].append(dict(joint=n,residual=float(max(errors))))
            if max(errors)>.045:flags.append(n+' contact unreachable or off target')
    return result

def seam(left,right,h):
    """Compare adjacent clips in actor space, excluding controller placement."""
    a,b=left[-2:];c,d=right[:2]
    result={}
    for n,(parent,p) in h.items():
        A,B,C,D=[np.linalg.inv(f[1][parent])@f[1][n] for f in (a,b,c,d)]
        def turn(u,v):return np.degrees(Rotation.from_matrix(u[:3,:3].T@v[:3,:3]).as_rotvec())
        result[n]=dict(angle=float(np.linalg.norm(turn(B,C))),
                       gap=float(np.linalg.norm((B-C)@np.r_[p,1])),
                       speedChange=float(np.linalg.norm(turn(A,B)/(b[0]-a[0])-turn(C,D)/(d[0]-c[0]))))
    return result
