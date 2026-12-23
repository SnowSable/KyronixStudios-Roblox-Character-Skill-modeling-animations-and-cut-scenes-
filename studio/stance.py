"""Load, arrest and push off a measured footprint. R6 uses bounded hip travel, R15 bends knees."""
import numpy as np
from posing import foot,landmark,scale
from motion import two_bone
from targets import swing

# Sampling and XML times are quantized in seconds. Test in frame units at up to 480 Hz.
FRAME_EPS=1.e-5

def region(item):
    a,b=item['span']
    i,o=item.get('fade',[1,1])
    return a-i,a,b,b+o

def prepare_stances(flow,art,pins):
    from flow import Curve
    prev=0.
    rate=flow['rate']
    work=[]
    for item in flow.get('stance',[]):
        if set(item)-{'span','sides','fade','anchor','load','point','budget','swingClearance'}:
            raise ValueError('Unknown stance option')
        start,a,b,end=region(item)
        if not prev-1e-6<=start<=a<b<=end<=flow['end']+1e-6:
            raise ValueError('Include stance fades in the non-overlapping ground interval')
        if not flow.get('ground',True):raise ValueError('A stance needs a floor')
        for hit in flow.get('air',[])+flow.get('support',[]):
            u,v=hit['span']
            if max(u,start)<min(v+hit.get('release',2 if 'side' in hit else 0),end)-1e-6:
                raise ValueError('Do not anchor a stance during flight or another support')
        sides=item['sides']
        if not sides or len(set(sides))!=len(sides) or set(sides)-{'Left','Right'}:
            raise ValueError('Name one or two supporting sides')
        if item.get('point','contact') not in ('center','contact','toe','heel','roll'):
            raise ValueError('Unknown sole landmark')
        ref=item.get('anchor',a)
        if not a<=ref<=b:raise ValueError('Use a reference frame inside the plant')
        if not 0<item.get('budget',.28)<=.45:raise ValueError('Set a bounded hip correction')
        load=Curve(item.get('load',[[a,0]]),1,flow['end'])
        if load.t[0]<start-1e-6 or load.t[-1]>end+1e-6 or any(not 0<=r[1]<=(.42 if art else .30) for r in item.get('load',[])):
            raise ValueError('Set compression in leg lengths within the stance')
        pins.extend(t/rate for t in (start,a,ref,b,end,*load.t))
        lift=None
        if 'swingClearance' in item:
            rows=item['swingClearance']
            lift=Curve(rows,1,flow['end'])
            if (len(sides)!=1 or lift.t[0]<a-FRAME_EPS or lift.t[-1]>b+FRAME_EPS
                or any(not 0<=row[1]<=.28 for row in rows)):
                raise ValueError('Set free boot clearance within one single-support interval')
            pins.extend(t/rate for t in lift.t)
        work.append((item,load,lift))
        prev=end
    return work

def patch(points,mat,key='contact'):
    if key!='contact':return landmark(points,key)
    pts=np.asarray(points)
    # Fixed point selected once. Never jump between moving boot corners.
    ys=pts@mat[1,:3]
    return pts[ys<=ys.min()+.006].mean(0)

def roll_offsets(window,n,sole,ref):
    """Cancel the tangential velocity at a travelling sole contact.

    Use the *same material point* at both ends of a segment. Comparing
    two independently selected low points would cancel the roll itself.
    """
    trail=np.zeros((len(window),2))
    for i in range(1,len(window)):
        _,first,u,_=window[i-1]
        _,last,v,_=window[i]
        p=patch(sole[n],(first[n]+last[n])*.5)
        move=((last[n]-first[n])@np.r_[p,1])[:3]+v-u
        trail[i]=trail[i-1]+move[[0,2]]
    return trail[ref]-trail

def low(W,sole,n):
    return (np.asarray(sole[n])@W[n][1,:3]).min()+W[n][1,3]

def bend(W,h,side,delta):
    # Preserve toe pitch. The authored knee leads the hinge even near a straight pose.
    u,l,n=[side+k for k in ('UpperLeg','LowerLeg','Foot')]
    jp,jk,ja=[np.asarray(h[k][1]) for k in (u,l,n)]
    p,k,a=[(W[key]@np.r_[x,1])[:3] for key,x in zip((u,l,n),(jp,jk,ja))]
    pole=k-W[u][:3,2]*np.linalg.norm(k-p)
    knee,ankle=two_bone(p,a+delta,pole,np.linalg.norm(k-p),np.linalg.norm(a-k))
    if np.linalg.norm(a+delta-ankle)>.007:
        raise ValueError('Unreachable planted R15 foot. Widen the knee angle or shift the hip.')
    for part,origin,bind,old,new in ((u,p,jp,k-p,knee-p),(l,knee,jk,a-k,ankle-knee)):
        R=swing(old,new)@W[part][:3,:3]
        W[part][:3,:3]=R
        W[part][:3,3]=origin-R@bind
    W[n][:3,3]=ankle-W[n][:3,:3]@ja

def apply_stances(work,frames,rate,h,sole,dims,centers,release):
    from flow import smooth
    art='Torso' not in h
    legs={foot(s,h):s for s in ('Right','Left')}
    sizes={n:(np.linalg.norm(h[s+'UpperLeg'][1]-landmark(sole[n],'center')) if art else dims[n]) for n,s in legs.items()}
    for item,load,lift in work:
        start,a,b,end=region(item)
        ref=item.get('anchor',a)
        _,W0,p0,_=min(frames,key=lambda row:abs(row[0]*rate-ref))
        contacts=[foot(s,h) for s in item['sides']]
        window=[row for row in frames if start-FRAME_EPS<=row[0]*rate<=end+FRAME_EPS]
        rolling=item.get('point')=='roll'
        if rolling:
            index=min(range(len(window)),key=lambda i:abs(window[i][0]*rate-ref))
            offset={n:roll_offsets(window,n,sole,index) for n in contacts}
        else:
            marks={n:np.r_[patch(sole[n],W0[n],item.get('point','contact')),1.] for n in contacts}
            fixed={n:((W0[n]@marks[n])[:3]+p0)[[0,2]] for n in contacts}
        size=min(sizes.values())
        for i,(t,W,path,_) in enumerate(window):
            f=t*rate
            w=smooth((f-start)/(a-start)) if f<a and start<a else smooth((end-f)/(end-b)) if f>b and b<end else 1.
            if w<=1e-8:continue
            shift={n:offset[n][i] if rolling else fixed[n]-((W[n]@marks[n])[:3]+path)[[0,2]] for n in contacts}
            root=np.mean(list(shift.values()),axis=0)
            path[[0,2]]+=root*w
            ys={n:low(W,sole,n) for n in legs}
            plane=np.mean([ys[n] for n in contacts])+load(f)[0]*size
            floor=min(ys.values())
            for n,side in legs.items():
                delta=np.zeros(3)
                if n in contacts:
                    delta[[0,2]]=shift[n]-root
                    delta[1]=plane-ys[n]
                else:
                    # A free knee follows the hip until the boot would fall through the floor.
                    delta[1]=max(0.,plane-ys[n]+(lift(f)[0]*sizes[n] if lift else 0.))
                delta*=w
                if np.linalg.norm(delta)<1.e-8:continue
                if art:
                    bend(W,h,side,delta)
                else:
                    W[n][:3,3]+=delta
                    p=np.r_[centers.get(n,h[n][1]),1.]
                    gap=np.linalg.norm((W[n]-W['Torso'])@p)/sizes[n]
                    budget=min(item.get('budget',.28),release[n][2] if n in release else 1.)
                    if gap>budget+1e-5:
                        msg=f'{n} at {f:.3f} requires {gap:.3f} leg lengths (cap {budget:g}). '
                        if n not in contacts:
                            msg+=f'The free boot is lower than the planted one. Check the weight transfer from {", ".join(contacts)}, lift the free leg or end the plant earlier.'
                        elif len(contacts)>1 and np.linalg.norm(delta[[0,2]])>abs(delta[1]):
                            msg+='Both boots cannot hold that spread. Shorten the double plant or let the trailing heel roll.'
                        else:
                            msg+='Repose the stance or reduce the load.'
                        raise ValueError(msg)
            path[1]+=floor-min(low(W,sole,n) for n in legs)

def inspect_stances(result,frames,h,sole,flow):
    result['stances']=[]
    for item in flow.get('stance',[]):
        a,b=item['span']
        rate=flow['rate']
        window=[row for row in frames if a-FRAME_EPS<=row[0]*rate<=b+FRAME_EPS]
        W0=min(window,key=lambda row:abs(row[0]*rate-item.get('anchor',a)))[1]
        root=next(iter(h))
        hips=np.array([((W[root]@np.r_[h[root][1],1])[:3]+path)[1] for _,W,path,_ in window])
        data=dict(span=[a,b],lowestFrame=round(float(window[hips.argmin()][0]*rate),4),
                  rootY=[round(float(x),5) for x in (hips.min(),hips.max())],feet={})
        for side in item['sides']:
            n=foot(side,h)
            err=max(abs(low(W,sole,n)+path[1]) for t,W,path,_ in window)
            if item.get('point')=='roll':
                track=roll_offsets(window,n,sole,0)
                drift=np.linalg.norm(track,axis=1).max()
                slip=np.linalg.norm(np.diff(track,axis=0),axis=1).sum()
                data['feet'][side]=dict(drift=float(drift),soleError=float(err),rollSlip=float(slip))
                if slip>.06:result['flags'].append(n+' sliding during boot roll')
            else:
                p=np.r_[patch(sole[n],W0[n],item.get('point','contact')),1.]
                knots=np.array([(W[n]@p)[:3]+path for t,W,path,_ in window])
                drift=np.linalg.norm(knots[:,[0,2]]-knots[0,[0,2]],axis=1).max()
                roll=max(abs(knots[:,1]))
                data['feet'][side]=dict(drift=float(drift),soleError=float(err),pivotLift=float(roll))
                if roll>.08:result['flags'].append(n+' inspect contact roll')
            if drift>.035 or err>.025:result['flags'].append(n+' stance drift or missed floor')
        if len(item['sides'])==1:
            free='Right' if item['sides'][0]=='Left' else 'Left'
            n=foot(free,h)
            # A simple floor minimum misses a trailing boot that slides along the ground.
            # Compare the same material point only between simultaneous low samples.
            y=np.array([low(W,sole,n)+p[1] for _,W,p,_ in window])
            track=roll_offsets(window,n,sole,0)
            use=(y[:-1]<.012)&(y[1:]<.012)
            lengths=np.linalg.norm(np.diff(track,axis=0),axis=1)
            slide=float(lengths[use].sum())
            data['freeFoot']=dict(side=free,slideStuds=slide,
                firstSlideFrame=next((float(window[i][0]*rate) for i in np.flatnonzero(use & (lengths>.005))),None))
            # Keep the measurement for acting and deliberate drags. Only a
            # declared running interval or a clearance commitment implies a miss.
            running=False
            for lane in flow.get('stride',[]):
                u,v=lane.get('check',{}).get('span',lane['span'])
                if u<=a and b<=v:running=True
            if slide>.06 and ('swingClearance' in item or running):
                result['flags'].append(n+' free boot slides during support at '+str(round(a,3)))
        result['stances'].append(data)

def prepare_braces(spec,art,pins):
    flow=spec['flow']
    result=[]
    until={}
    for item in flow.get('brace',[]):
        if set(item)-{'side','span','fade','anchor','vertices','budget','height','pole'}:
            raise ValueError('Unknown brace option')
        side=item['side']
        if side not in ('Right','Left'):raise ValueError('Choose a hand')
        n=side+('Hand' if art else ' Arm')
        start,a,b,end=region(item)
        ref=item.get('anchor',a)
        if not until.get(n,0.)-1e-6<=start<=a<=ref<=b<=end<=flow['end']+1e-6 or a==b:
            raise ValueError('Check brace hold, anchor and fades')
        until[n]=end
        if not 0<item.get('budget',.22)<=.4 or not np.isfinite(item.get('height',0)):
            raise ValueError('Check brace budget or surface')
        verts=np.asarray(item.get('vertices',spec.get('handHulls',{}).get(n,[])),float)
        if verts.ndim!=2 or not len(verts) or verts.shape[1]!=3 or not np.isfinite(verts).all():
            raise ValueError('Supply fitted glove vertices or a hand contact in bind space')
        for target in spec.get('targets',[]):
            u,v=target['span']
            if target['limb']=='arm' and target['side']==side and max(start,u*flow['rate'])<min(end,v*flow['rate']):
                raise ValueError('Overlapping hand aim and brace')
        if art:
            pole=np.asarray(item.get('pole'),float)
            if pole.shape!=(3,) or not np.isfinite(pole).all():raise ValueError('R15 brace needs a world-space elbow pole')
        pins.extend(x/flow['rate'] for x in (start,a,ref,b,end))
        result.append((item,n,verts))
    return result

def brace_frames(item,n,verts,frames,rate):
    from flow import smooth
    start,a,b,end=region(item)
    _,W0,p0,_=min(frames,key=lambda row:abs(row[0]*rate-item.get('anchor',a)))
    point=np.r_[patch(verts,W0[n]),1]
    mark=((W0[n]@point)[:3]+p0)[[0,2]]
    for t,W,path,_ in frames:
        f=t*rate
        if f<start-FRAME_EPS or f>end+FRAME_EPS:continue
        w=smooth((f-start)/(a-start)) if f<a and start<a else smooth((end-f)/(end-b)) if f>b and b<end else 1.
        now=(W[n]@point)[:3]+path
        rise=(verts@W[n][1,:3]).min()+W[n][1,3]+path[1]-item.get('height',0)
        delta=np.array([mark[0]-now[0],-rise,mark[1]-now[2]])
        yield f,W,path,delta,w

def apply_braces(work,frames,rate,h,dims,centers,release):
    from targets import constrain
    for item,n,verts in work:
        for f,W,path,delta,w in brace_frames(item,n,verts,frames,rate):
            if w<1e-8:continue
            if 'Torso' in h:
                W[n][:3,3]+=w*delta
                p=np.r_[centers.get(n,h[n][1]),1.]
                gap=np.linalg.norm((W[n]-W['Torso'])@p)/dims[n]
                cap=min(item.get('budget',.22),release[n][2] if n in release else 1.)
                if gap>cap+1e-5:raise ValueError(f'{n} brace at {f:.2f} needs {gap:.3f} lengths. Lower or shift the shoulder.')
            else:
                pivot=np.r_[h[n][1],1.]
                goal=(W[n]@pivot)[:3]+w*delta
                contact=dict(side=item['side'],limb='arm',span=[0,1],target=goal,pole=np.asarray(item['pole'])-path)
                constrain(W,h,.5,[contact],two_bone,path)
                if np.linalg.norm((W[n]@pivot)[:3]-goal)>.007:
                    raise ValueError('R15 brace out of reach. Bring the shoulder toward the hand.')

def inspect_braces(result,frames,h,spec):
    result['braces']=[]
    for item,n,verts in prepare_braces(spec,'Torso' not in h,[]):
        check=[d for _,_,_,d,w in brace_frames(item,n,verts,frames,spec['flow']['rate']) if w>.999999]
        if not check:raise ValueError('No frames in brace')
        err=np.max(np.abs(check),axis=0)
        result['braces'].append(dict(joint=n,span=item['span'],maxError=err.tolist()))
        if max(err)>.025:result['flags'].append(n+' brace slipped or missed support')
