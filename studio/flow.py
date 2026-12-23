"""Independent action curves for rigid and articulated characters. All editable keys use source frames."""
import math
from bisect import bisect_left
import numpy as np
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator
from scipy.spatial.transform import Rotation
from motion import T,rot,I,around,two_bone
from posing import scale,foot,landmark
from targets import prepare,constrain

class Curve:
    """C1 interpolation. A passing key preserves velocity. Reversals and flat spans stay bounded."""
    def __init__(self,rows,width,end=None,cycle=False):
        a=np.asarray(rows,dtype=float)
        if a.ndim!=2 or a.shape[1]!=width+1 or not len(a) or not np.isfinite(a).all():
            raise ValueError(f'Expected finite [frame, {width} values] keys')
        t=a[:,0];y=a[:,1:]
        if t[0]<0 or (end is not None and t[-1]>end) or np.any(np.diff(t)<=0):
            raise ValueError('Keys must increase within the source timeline')
        self.t=t;self.start=y[0];self.end=y[-1]
        if len(t)>1:
            # Harmonic interior slopes avoid overshooting a fingertip, heel or lens pin.
            v=PchipInterpolator(t,y).derivative()(t)
            v[[0,-1]]=0
            # A matching contact is a through-key. Use the last approach and
            # first departure for the same monotone slope on both sides.
            if (cycle and len(t)>2 and t[0]==0 and t[-1]==end and
                np.allclose(y[0],y[-1],rtol=0,atol=1.e-8)):
                dt=[t[-2]-t[-1],0,t[1]]
                v[[0,-1]]=PchipInterpolator(dt,y[[-2,0,1]]).derivative()(0)
            self.curve=CubicHermiteSpline(t,y,v)
    def __call__(self,t):
        if t<=self.t[0]:return self.start.copy()
        if t>=self.t[-1]:return self.end.copy()
        return self.curve(t)

def smooth(x):
    x=max(0.,min(1.,x))
    return x*x*(3-2*x)

def timed_curve(rows,width,end,cycle=False):
    """Optional local phase editing via a monotone [played frame, source frame] map."""
    if not isinstance(rows,dict):
        curve=Curve(rows,width,end,cycle)
        return curve,curve.t
    if set(rows)-{'keys','phase'}:raise ValueError('Unknown curve option')
    curve=Curve(rows['keys'],width,end)
    time=np.asarray(rows['phase'],float)
    if time.ndim!=2 or time.shape[1]!=2 or not np.isfinite(time).all() or np.any(np.diff(time,axis=0)<=0) or np.any(time[0]!=0) or np.any(time[-1]!=end):
        raise ValueError('Phase map must increase from [0,0] to [end,end]')
    warp=PchipInterpolator(*time.T)
    from scipy.optimize import brentq
    pins=[brentq(lambda t:float(warp(t))-k,0,end,xtol=1e-10) if 0<k<end else k for k in curve.t]
    return lambda f:curve(float(warp(f))),np.r_[pins,time[:,0]]

def timeline(fps,duration,pins):
    if not (0<fps<=480 and 0<duration<=3600):raise ValueError('Invalid rate or duration')
    times={round(float(t),8) for t in pins}
    if not all(np.isfinite(t) and 0<=t<=duration+1e-7 for t in times):raise ValueError('Key or marker outside action')
    keys=sorted(times|{0.,round(duration,8)})
    grid=[]
    for a,b in zip(keys,keys[1:]):
        if b-a<1e-6:continue
        grid.extend(np.linspace(a,b,max(1,math.ceil((b-a)*fps-1e-6)),endpoint=False))
    return [*grid,keys[-1]]

def local_swing(angle,depth,spin):
    """Long axis goes from down toward +X, positive depth moves the distal end toward +Z."""
    return rot(z=angle)@rot(-depth)@rot(y=spin)

def place(W,h,n,R,delta=None):
    parent,p=h[n]
    attach=(W[parent]@np.r_[p,1.])[:3]
    if delta is not None:attach+=delta
    W[n]=T(*attach)@R@T(*-np.array(p))

def evaluate(spec,kind,fps,sole,h):
    flow=spec['flow']
    cycle=bool(spec.get('loop'))
    known={'rate','end','channels','air','basis','support','ground','stretch','space','overlays','clearance','release','sockets','stance','brace','stride','samples'}
    if set(flow)-known:raise ValueError('Unknown flow field '+str(set(flow)-known))
    if set(spec)&{'keys','flight','path','travel','levelSupport','holds','tracks','plants','pace'}:
        raise ValueError('Use flow channels, phase and support for this take')
    rate=float(flow['rate']);end=float(flow['end'])
    if not 0<rate<=480 or not 0<end<=rate*3600:raise ValueError('Invalid source clock')
    art=kind=='R15'
    if sole is None:
        sole={s+('Foot' if art else ' Leg'):[[x*.46,0,z] for z in [-.45,.45]] for s,x in [('Left',-1),('Right',1)]}
    sole={n:np.asarray(v,float) for n,v in sole.items()}
    if set(sole)!={foot(side,h) for side in ('Left','Right')}:raise ValueError('Measure both soles')
    root=next(iter(h));chest='UpperTorso' if art else 'Torso'
    names={'body':3,'head':3,'waist':3,'travel':3,'basis':3,'tilt':1}
    for label in ('RA','LA','RL','LL'):
        names[label]=4
        names[label+'Offset']=3
        names[label+'Tip']=3
    channels=flow['channels']
    if set(channels)-names.keys():raise ValueError('Unknown channel '+str(set(channels)-names.keys()))
    if not {'travel','body'}<=channels.keys():raise ValueError('Specify travel and body')
    if art and any(n.endswith('Offset') for n in channels):raise ValueError('R15 uses joint rotation instead of limb translation')
    if 'basis' in flow and 'basis' in channels:raise ValueError('Choose a constant or animated basis')
    if flow.get('space','stage') not in ('stage','local'):raise ValueError('Use stage or local axes')
    c={};pins=list(spec.get('markers',{}).values())
    # Retain a reviewed in-between when lifting a section into another take.
    # This track carries timing only. It never becomes a joint or a gameplay event.
    samples=np.asarray(flow.get('samples',[]),float)
    if samples.ndim!=1 or not np.isfinite(samples).all() or np.any((samples<0)|(samples>end)) or np.any(np.diff(samples)<=0):
        raise ValueError('Use increasing sample frames inside the motion')
    pins.extend(samples/rate)
    for n,width in names.items():
        c[n],points=timed_curve(channels.get(n,[[0,*([0]*width)]]),width,end,cycle)
        pins.extend(points/rate)
    # A release translates a whole rigid segment, after torso-relative rotation overlays.
    # x/y/z are in the chosen axes. Reach follows the current bone even through a roll.
    from articulation import pivots
    centers=pivots(spec,kind,h)
    releases={}
    for label,entry in flow.get('release',{}).items():
        if art:raise ValueError('Use a dedicated R15 pass with articulated reach in place of R6 release')
        if label not in ('RA','LA','RL','LL'):raise ValueError('Only arms and legs can release')
        if set(entry)-{'keys','space','budget','continuation'}:raise ValueError('Unknown release option')
        axes=entry.get('space','stage')
        if axes not in ('stage','local'):raise ValueError('Bad release space')
        budget=float(entry.get('budget',.45))
        if not 0<budget<=1:raise ValueError('Use a release budget of up to one measured limb length')
        rows=entry['keys']
        track=Curve(rows,4,end,cycle)
        if len(rows)<2:raise ValueError('Give the release a start and a recovery')
        if not entry.get('continuation') and np.max(np.abs(np.array(rows)[[0,-1],1:]))>1.e-7:
            raise ValueError('A release must return to zero or declare a continuation')
        n=('Right' if label[0]=='R' else 'Left')+(' Arm' if label[1]=='A' else ' Leg')
        pins.extend(track.t/rate)
        releases[n]=(track,axes,budget)
    overlays={};edges={};history={}
    for n,rows in flow.get('overlays',{}).items():
        if n not in h or n==root:raise ValueError('Unknown overlay joint')
        overlay=Curve(rows,4,end,cycle)
        if np.any((np.array(rows)[:,-1]<0)|(np.array(rows)[:,-1]>1)):raise ValueError('Use overlay weights in [0,1]')
        pins.extend(overlay.t/rate)
        overlays[n]=overlay
        edges[n]=[row[0] for row in rows if row[-1] in (0,1)]
    def blend_turn(n,f,axis):
        # The shortest branch of log(R) changes sign at half a turn. Follow the
        # selected branch through each partial fade, including refinement samples.
        group=(n,bisect_left(edges[n],f))
        times,turns=history.setdefault(group,([],[]))
        i=bisect_left(times,f)
        if times:
            j=min([k for k in (i-1,i) if 0<=k<len(times)],key=lambda k:abs(times[k]-f))
            r=np.linalg.norm(axis)
            if r>1e-9:
                direction=axis/r
                axis=axis+math.tau*round((direction@turns[j]-r)/math.tau)*direction
        times.insert(i,f);turns.insert(i,axis)
        return axis
    spans=[]
    for key in ('air','support'):
        last=-1
        for entry in flow.get(key,[]):
            a,b=entry['span']
            if not last<=a<b<=end or a<0:raise ValueError('Overlapping or invalid '+key+' window')
            pins.extend([a/rate,b/rate])
            if key=='air':
                if not np.isfinite(entry['height']) or entry['height']<0:raise ValueError('Invalid arc height')
                spans.append((a/rate,b/rate,entry['height']))
            elif entry['side'] not in ('Right','Left') or entry.get('release',2)<0:
                raise ValueError('Bad support')
            elif any(max(a/rate,x)<min(b/rate,y) for x,y,_ in spans):raise ValueError('Plant during flight')
            last=b
    from stance import prepare_stances,apply_stances
    from stance import prepare_braces,apply_braces
    braces=prepare_braces(spec,art,pins)
    work=prepare_stances(flow,art,pins)
    import stride
    strides=stride.prepare(flow,pins,art,cycle)
    targets=prepare(spec.get('targets',[]),end/rate)
    for s in targets:
        pins.extend(s['span'])
        for key in ('targetKeys','orientationKeys','poleKeys'):pins.extend(row[0] for row in s.get(key,[]))
    times=timeline(fps,end/rate,pins)
    dims={n:spec.get('lengths',{}).get(n,scale(n,h,sole)) for n in h}
    if any(l<=0 or not np.isfinite(l) for l in dims.values()):raise ValueError('Bad bind length')
    stretch=float(flow.get('stretch',.16))
    if not 0<=stretch<=.25:raise ValueError('Review R6 offsets above a quarter limb')
    def sample(t):
        f=t*rate
        path=c['travel'](f)
        pitch,yaw,bank=c['body'](f)
        basis=rot(*flow['basis']) if 'basis' in flow else rot(*c['basis'](f))
        body=basis@rot(z=bank)@rot(pitch,yaw)
        if 'tilt' in channels:body=body@rot(z=c['tilt'](f)[0])
        W={'HumanoidRootPart':I,root:around(h[root][1],body)}
        if art:W[chest]=W[root]@around(h[chest][1],rot(*c['waist'](f)))
        W['Head']=W[chest]@around(h['Head'][1],rot(*c['head'](f)))
        for side in ('Right','Left'):
            for limb in ('Arm','Leg'):
                tag=side[0]+limb[0]
                angle,depth,spin,flex=c[tag](f)
                upper=side+('Upper' if art else ' ')+limb
                anchor=W[h[upper][0]]
                axes=anchor.copy() if flow.get('space')=='local' else basis.copy()
                axes[:3,3]=0
                aim=axes@local_swing(angle,depth,spin)
                if strides:aim,flex=stride.steer(strides,f,tag,aim,flex)
                if art:
                    if not -1e-5<=flex<=156:raise ValueError('Review elbow or knee flexion')
                    lower=side+'Lower'+limb;tip=side+('Hand' if limb=='Arm' else 'Foot')
                    l1=np.linalg.norm(np.subtract(h[upper][1],h[lower][1]))
                    l2=np.linalg.norm(np.subtract(h[lower][1],h[tip][1]))
                    b=math.radians(flex if limb=='Arm' else -flex)
                    # Counter-rotate by the measured triangle angle, then let the distal joint break the line.
                    lead=math.atan2(l2*math.sin(b),l1+l2*math.cos(b))
                    a=aim@rot(-math.degrees(lead));d=a@rot(math.degrees(b))
                    place(W,h,upper,a);place(W,h,lower,d)
                    place(W,h,tip,d@rot(*c[tag+'Tip'](f)))
                else:
                    gap=c[tag+'Offset'](f)
                    if np.linalg.norm(gap)>stretch+1e-6:raise ValueError('R6 offset over chosen budget on '+tag)
                    place(W,h,upper,aim,anchor[:3,:3]@gap*dims[upper])
        if overlays:
            # Recompose descendants from locals when posing relative to a turning chest.
            raw=W.copy()
            for n,(p,pivot) in h.items():
                if n==root:continue
                m=np.linalg.inv(raw[p])@raw[n]
                if n in overlays:
                    angle,depth,spin,w=overlays[n](f)
                    if w:
                        base=m[:3,:3]
                        goal=local_swing(angle,depth,spin)[:3,:3]
                        if w>=1-1.e-9:aim=goal
                        else:
                            axis=blend_turn(n,f,Rotation.from_matrix(base.T@goal).as_rotvec())
                            aim=base@Rotation.from_rotvec(w*axis).as_matrix()
                        m[:3,3]+=(base-aim)@pivot
                        m[:3,:3]=aim
                W[n]=W[p]@m
        for n,center in centers.items():
            W[n][:3,3]+=(W[chest][:3,:3]-W[n][:3,:3])@(center-h[n][1])
        for n,(track,space,budget) in releases.items():
            q=track(f)
            axes=basis if space=='stage' else W[chest]
            shift=axes[:3,:3]@q[:3]-W[n][:3,1]*q[3]
            W[n][:3,3]+=shift*dims[n]
            base=np.r_[centers.get(n,h[n][1]),1.]
            distance=np.linalg.norm((W[n]-W[chest])@base)
            if distance>budget*dims[n]+1e-5:raise ValueError(f'{n} exceeds its release budget at {f:.3f} ({distance/dims[n]:.3f})')
        low=min((v@W[n][1,:3]).min()+W[n][1,3] for n,v in sole.items())
        if flow.get('ground',True):path[1]-=low
        return float(t),W,path,np.array([pitch,yaw,bank])
    # Alias protection for unwrapped turns, including a complete revolution between frames.
    angle_channels=[c[n] for n in ('body','basis','tilt','head','RA','LA','RL','LL','waist','LATip','RATip','LLTip','RLTip') if n in channels]
    angle_channels+=list(overlays.values())
    angle_channels.extend(fn for *_,curves in strides for fn in curves.values())
    def winding(t):return np.hstack([fn(t*rate)[:3] for fn in angle_channels])
    keys=np.stack([winding(t) for t in times])
    divisions=np.maximum(1,np.ceil(abs(np.diff(keys,axis=0)).max(axis=1)/38).astype(int))
    if divisions.max()>256:raise ValueError('Author more keys for this turn')
    times=[t for a,b,n in zip(times,times[1:],divisions) for t in np.linspace(a,b,n,endpoint=False)]+[times[-1]]
    frames=[sample(t) for t in times]
    # Subdivide aggressive spins only where a local delta is too large for playback.
    for iteration in range(7):
        prev=None;more=[]
        for t,W,path,q in frames:
            current=np.stack([W[p][:3,:3].T@W[n][:3,:3] for n,(p,_) in h.items()])
            if prev is not None and (current*prev).sum((1,2)).min()<1+2*math.cos(math.radians(40)):
                more.append(sample((t+lastT)*.5))
            prev=current;lastT=t
        if not more:break
        frames=sorted(frames+more,key=lambda x:x[0])
    else:raise ValueError('Add an intermediate turn key near '+str([round(v[0]*rate,4) for v in more[:12]]))
    if flow.get('ground',True) and flow.get('clearance'):
        from contact_review import between
        for _ in range(3):
            low=between(frames,h,sole)
            more=[]
            for i in np.flatnonzero(low<-.0025):
                t=(frames[i][0]+frames[i+1][0])/2
                if not any(a<t<b for a,b,_ in spans):more.append(sample(t))
            if not more:break
            frames=sorted(frames+more,key=lambda row:row[0])
    if work:apply_stances(work,frames,rate,h,sole,dims,centers,releases)
    if strides:stride.carry(flow['stride'],flow,frames,spec.get('loop',False))
    def index(t):return min(range(len(frames)),key=lambda i:abs(frames[i][0]-t))
    for a,b,height in spans:
        i,j=index(a),index(b)
        start,finish=frames[i][2][1],frames[j][2][1]
        for t,W,path,_ in frames[i+1:j]:
            u=(t-a)/(b-a)
            path[1]=(1-u)*start+u*finish+4*u*(1-u)*height
    # Apply a short smooth correction to the root only where fast boot rotation cuts the ground.
    clearance=flow.get('clearance',0.)
    if not 0<=clearance<=.15:raise ValueError('Adjust the trajectory for large ground errors')
    if clearance:
        corrections=[]
        for t,W,path,_ in frames:
            low=min((v@W[n][1,:3]).min()+W[n][1,3] for n,v in sole.items())+path[1]
            if low<0 and -low<=clearance:corrections.append((t,-low))
        for t,W,path,_ in frames:
            path[1]+=max((v*smooth(1-abs(t-u)*rate/2) for u,v in corrections if abs(t-u)*rate<2),default=0.)
    for s in flow.get('support',[]):
        a,b=np.asarray(s['span'])/rate;fade=s.get('release',2)/rate
        n=foot(s['side'],h);point=np.r_[landmark(sole[n],s.get('point','center')),1.]
        def pin(frame):return (frame[1][n]@point)[:3]+frame[2]
        origin=pin(frames[index(a)])
        delta=0.
        for frame in frames[index(a):]:
            t,W,path,_=frame
            if t>b+fade+1e-7:break
            if t<=b+1e-7:delta=origin-pin(frame)
            weight=1 if t<=b+1e-7 else smooth(1-(t-b)/fade)
            path[[0,2]]+=delta[[0,2]]*weight
    if clearance:
        from contact_review import safe_floor
        safe_floor(frames,h,sole,clearance)
        # The end of a travelling loop is also the first terrain sample of
        # the next pass. Match small clearance lifts on either side of the seam.
        if spec.get('loop'):
            first,last=frames[0],frames[-1]
            if abs(first[2][1]-last[2][1])<.005 and all(np.allclose(first[1][n],last[1][n],atol=.0001) for n in h):
                # A middle cycle can also be lifted out for playback. Only
                # synchronize tiny offsets on matching planted, identical poses.
                same=[first,last]
                for plant in flow.get('stance',[]):
                    f=frames[index(plant.get('anchor',plant['span'][0])/rate)]
                    if abs(f[2][1]-first[2][1])<.005 and all(np.allclose(first[1][n],f[1][n],rtol=0,atol=.00001) for n in h):
                        same.append(f)
                level=max(x[2][1] for x in same)
                for row in same:row[2][1]=level
    if targets:
        for t,W,path,_ in frames:constrain(W,h,t,targets,two_bone,path)
    if braces:apply_braces(braces,frames,rate,h,dims,centers,releases)
    return frames
