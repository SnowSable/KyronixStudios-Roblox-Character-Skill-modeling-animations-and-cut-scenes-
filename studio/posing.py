"""Optional performance tracks. Coordinates use the rig's upright bind space."""
from copy import deepcopy
import numpy as np
from scipy.interpolate import PchipInterpolator
from motion import rot,T,around

def vector(rows, end, width=3):
    a=np.asarray(rows,float)
    if (a.ndim!=2 or len(a)<2 or a.shape[1]!=width+1 or not np.isfinite(a).all()
        or a[0,0]<0 or a[-1,0]>end+1e-8 or min(np.diff(a[:,0]))<=0):
        raise ValueError('Expected increasing finite track rows within clip')
    curve=PchipInterpolator(a[:,0],a[:,1:])
    return lambda t:curve(np.clip(t,a[0,0],a[-1,0]))

def warp(spec, anchors):
    """Apply one monotone time mapping to the whole document, including both rigs."""
    a=np.array(anchors,float)
    duration=(spec['flow']['end']/spec['flow']['rate'] if 'flow' in spec else spec['keys'][-1][0])
    if (a.ndim!=2 or a.shape[1]!=2 or not np.isfinite(a).all() or len(a)<2
        or np.any(np.diff(a,axis=0)<=0) or np.any(a[0]!=0) or abs(a[-1,0]-duration)>1e-8):
        raise ValueError('Timing map must span the motion and start at zero')
    if 'flight' in spec:raise ValueError('Re-author ballistic motion with its impulses')
    out=deepcopy(spec)
    def at(t):
        if not -1e-8<=t<=a[-1,0]+1.e-8: raise ValueError('Time outside source clip')
        return float(np.interp(t,*a.T))
    def keys(rows):return [[at(t),*v] for t,*v in rows]
    for doc in [out,*out.get('rigs',{}).values()]:
        if 'flight' in doc:raise ValueError('Re-author the rig flight')
        if 'flow' in doc:
            flow=doc['flow'];rate=flow['rate'];last=flow['end']
            if abs(last/rate-duration)>1e-7:raise ValueError('Resolve differing rig durations separately')
            def frame(x):return at(x/rate)*rate
            def move(rows):return [[frame(t),*v] for t,*v in rows]
            if 'samples' in flow:flow['samples']=[frame(t) for t in flow['samples']]
            for k,ch in flow['channels'].items():
                if isinstance(ch,dict):
                    ch['keys']=move(ch['keys'])
                    ch['phase']=[[frame(x),frame(y)] for x,y in ch['phase']]
                else:flow['channels'][k]=move(ch)
            for k,rows in flow.get('overlays',{}).items():flow['overlays'][k]=move(rows)
            for item in flow.get('release',{}).values():item['keys']=move(item['keys'])
            for item in flow.get('stance',[])+flow.get('brace',[])+flow.get('stride',[]):
                if 'heading' in item:
                    for name in ('heading','RL','LL','RA','LA'):
                        if name in item:item[name]=move(item[name])
                    if isinstance(item.get('carry'),list):item['carry']=[frame(u) for u in item['carry']]
                    if 'span' in item.get('check',{}):item['check']['span']=[frame(u) for u in item['check']['span']]
                start,end=item['span']
                pre,post=item.get('fade',[1,1])
                item['fade']=[frame(start)-frame(start-pre),frame(end+post)-frame(end)]
                item['span']=[frame(start),frame(end)]
                if 'anchor' in item:item['anchor']=frame(item['anchor'])
                for curve in ('load','swingClearance'):
                    if curve in item:item[curve]=move(item[curve])
            for key in ('air','support'):
                for item in flow.get(key,[]):
                    start,end=item['span']
                    if key=='support':
                        item['release']=frame(min(last,end+item.get('release',2)))-frame(end)
                    item['span']=[frame(start),frame(end)]
            flow['end']=frame(last)
        if 'keys' in doc:doc['keys']=keys(doc['keys'])
        if 'markers' in doc:doc['markers']={n:at(t) for n,t in doc['markers'].items()}
        for track in doc.get('tracks',{}).values():
            for key in ('rotation','add','offset'):
                if key in track:track[key]=keys(track[key])
        if 'path' in doc:doc['path']=keys(doc['path'])
        if 'slide' in doc:doc['slide']=keys(doc['slide'])
        if 'steps' in doc:
            ratio=a[-1,1]/duration
            if not np.allclose(a[:,1],ratio*a[:,0]):raise ValueError('Use a uniform step tempo or re-author the footfalls')
            doc['steps']['seconds']*=float(ratio)
        for key in ('plants','accents','holds'):
            for item in doc.get(key,[]):
                start,end=item['span']
                if 'fade' in item:item['fade']*= (at(end)-at(start))/(end-start)
                item['span']=[at(start),at(end)]
        for target in doc.get('targets',[]):
            start,end=target['span']
            target['fade']=target.get('fade',.05)*(at(end)-at(start))/(end-start)
            target['span']=[at(start),at(end)]
            for name in ('targetKeys','poleKeys','orientationKeys'):
                if name in target:target[name]=keys(target[name])
    out.pop('pace',None)
    return out

def resolve(spec,kind,look):
    pace=spec.get('pace',{}).get(look)
    doc=warp(spec,pace) if pace else deepcopy(spec)
    doc.update(doc.pop('rigs',{}).get(kind,{}))
    doc.pop('pace',None)
    return doc

def foot(side,h):
    return side+(' Leg' if 'Torso' in h else 'Foot')

def landmark(points,which):
    points=np.array(points,float)
    low=points[points[:,1]<=points[:,1].min()+.012]
    if which in ('heel','toe'):
        z=(min if which=='toe' else max)(low[:,2])
        low=low[abs(low[:,2]-z)<.015]
    return low.mean(0)

def scale(name,h,sole):
    if name.endswith(' Leg'):
        return np.linalg.norm(np.subtract(h[name][1],landmark(sole[name],'center')))
    if name.endswith(' Arm'):
        return abs(h[name][1][1]-h['Torso'][1][1])*1.8
    return abs(h[next(iter(h))][1][1])

def fitted_lengths(bind):
    result={}
    for n,row in bind.items():
        if n.endswith(' Arm') and 'palm' in row:
            result[n]=float(np.linalg.norm(np.array(row['bind'][:3])-row['palm']))
    return result

def edit(spec,h,sole):
    end=spec['keys'][-1][0]
    tracks={}; moments=set(spec['markers'].values())
    for n,track in spec.get('tracks',{}).items():
        if n not in h or not track or set(track)-{'rotation','add','offset'}:raise ValueError('Unknown joint or channel '+n)
        if 'offset' in track and n!=next(iter(h)) and not n.endswith((' Arm',' Leg')):
            raise ValueError('Use rotations on articulated limbs')
        tracks[n]={k:vector(v,end) for k,v in track.items()}
        moments.update(row[0] for rows in track.values() for row in rows)
    for item in spec.get('plants',[])+spec.get('targets',[])+spec.get('accents',[])+spec.get('holds',[]):
        a,b=item['span']
        if not 0<=a<b<=end or item.get('fade',0)<0:raise ValueError('Invalid motion window')
        moments.update((a,b))
        for k in ('poleKeys','orientationKeys','targetKeys'):
            if k in item:moments.update(x[0] for x in item[k])
    for hold in spec.get('holds',[]):
        if not set(hold['joints'])<=set(h):raise ValueError('Unknown hold joint')
    lengths={n:spec.get('lengths',{}).get(n,scale(n,h,sole)) for n in tracks}
    if any(not np.isfinite(v) or v<=0 for v in lengths.values()):raise ValueError('Invalid fitted length')
    def apply(W,t):
        before={n:m.copy() for n,m in W.items()}
        for n,(parent,pivot) in h.items():
            local=np.linalg.inv(before[parent])@before[n]
            ch=tracks.get(n,{})
            if 'rotation' in ch:
                turn=rot(*ch['rotation'](t))
                if n.endswith(('LowerArm','LowerLeg')):
                    from articulated import frame
                    tip=n.replace('LowerArm','Hand').replace('LowerLeg','Foot')
                    turn[:3,:3]=frame(np.subtract(pivot,h[parent][1])).T@turn[:3,:3]@frame(np.subtract(h[tip][1],pivot))
                local=around(pivot,turn)
            if 'add' in ch:local=local@around(pivot,rot(*ch['add'](t)))
            if 'offset' in ch:local=T(*(ch['offset'](t)*lengths[n]))@local
            W[n]=W[parent]@local
    return apply,moments

def hold_pose(frames,h,holds):
    for hold in holds:
        start,end=hold['span']
        first=min(frames,key=lambda f:abs(f[0]-start))[1]
        for t,W,_,_ in frames:
            if not start<t<=end:continue
            old={n:m.copy() for n,m in W.items()}
            for n,(parent,_) in h.items():
                data=first if n in hold['joints'] else old
                W[n]=W[parent]@np.linalg.inv(data[parent])@data[n]

def stabilize(frames,plants,sole,h):
    # Lock one declared support at a time. The other leg remains free for an arc or target.
    last=-1
    for plant in plants:
        a,b=plant['span'];fade=plant.get('fade',.08)
        if a<last:raise ValueError('Overlapping support windows. Use an IK target on the second leg.')
        last=b
        n=foot(plant['side'],h);point=np.r_[landmark(sole[n],plant.get('point','center')),1]
        def at(f):return (f[1][n]@point)[:3]+f[2]
        start=min(frames,key=lambda f:abs(f[0]-a))
        anchor=at(start)
        for frame in frames:
            t,W,path,_=frame
            if t<a or t>b+fade:continue
            u=1 if t<=b else max(0,1-(t-b)/fade)
            delta=(anchor-at(frame))*u*u*(3-2*u)
            for joint in h:W[joint][[0,2],3]+=delta[[0,2]]

def measure(vertices):
    """Geometry in bind coordinates. Include boots and gloves, omit ink hulls."""
    out={}
    for name,points in vertices.items():
        v=np.asarray(points,float)
        if name.endswith((' Leg','Foot')):
            # Preserve support extrema for rolling the boot, not just its flat rest plane.
            from scipy.spatial import ConvexHull
            hull=v[ConvexHull(v).vertices]
            out[name]=dict(sole=hull.tolist(),heel=landmark(hull,'heel').tolist(),toe=landmark(hull,'toe').tolist())
        if name.endswith((' Arm','Hand')):
            palm=v[v[:,1]<=v[:,1].min()+np.ptp(v[:,1])*(.19 if name.endswith(' Arm') else .75)]
            from scipy.spatial import ConvexHull
            glove=palm[ConvexHull(palm).vertices] if np.linalg.matrix_rank(palm-palm.mean(0))==3 else palm
            out[name]=dict(palm=((palm.min(0)+palm.max(0))/2).tolist(),handHull=glove.tolist())
    return out

def landing(W,h,sole,spec,t,q):
    """Fit both sides separately. Blend rotations, then rebuild each pivot from its parent."""
    from scipy.spatial.transform import Rotation
    from motion import two_bone
    a,_,c=spec['flight'][:3]
    weight=np.clip(1-max(0,min(t-a,c-t))/.095,0,1)
    if not weight:return
    def blend(n,goal,p,point):
        old=W[n][:3,:3]
        r=old@Rotation.from_rotvec(weight*Rotation.from_matrix(old.T@goal).as_rotvec()).as_matrix()
        W[n][:3,:3]=r
        W[n][:3,3]=point-r@p
    if 'Torso' in h:
        bend=(q[12]+q[15])*.5
        lengths=[scale(n,h,sole) for n in sole]
        shift=min(.177,bend*.00165)*weight*np.mean(lengths)
        for n in ['Torso','Head','Right Arm','Left Arm']:W[n][1,3]-=shift
        for side,sign in [('Right',1),('Left',-1)]:
            n=side+' Leg';p=np.asarray(h[n][1]);point=(W[n]@np.r_[p,1])[:3]
            blend(n,rot(z=sign*min(4,bend*.04))[:3,:3],p,point)
            footpoint=landmark(sole[n],'center')
            delta=footpoint-(W[n]@np.r_[footpoint,1])[:3]
            W[n][[0,2],3]+=delta[[0,2]]*weight
        return
    for side,angle in [('Right',q[12]),('Left',q[15])]:
        upper,lower,toe=[side+x for x in ('UpperLeg','LowerLeg','Foot')]
        hip,knee,ankle=[np.array(h[n][1]) for n in (upper,lower,toe)]
        start=(W['LowerTorso']@np.r_[hip,1])[:3]
        thigh=np.linalg.norm(knee-hip);shin=np.linalg.norm(ankle-knee)
        reach=np.sqrt(thigh**2+shin**2+2*thigh*shin*np.cos(np.radians(np.clip(angle,0,155))))
        # Aim beneath each measured hip. Project the bend toward the character's front.
        from targets import swing
        mid,goal=two_bone(start,start+[0,-reach,0],start+[0,0,-1],thigh,shin)
        blend(upper,swing(knee-hip,mid-start),hip,start)
        joint=(W[upper]@np.r_[knee,1])[:3]
        blend(lower,swing(ankle-knee,goal-mid),knee,joint)
        endpoint=(W[lower]@np.r_[ankle,1])[:3]
        blend(toe,np.eye(3),ankle,endpoint)
    drift=(W['LeftFoot'][2,3]+W['RightFoot'][2,3])*.5
    for n in h:W[n][2,3]-=weight*drift
