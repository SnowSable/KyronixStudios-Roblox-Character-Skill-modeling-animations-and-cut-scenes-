"""Articulated key poses. Angles refer to actor axes in an upright, forward -Z rest frame."""
import numpy as np
from motion import rot,around,I,two_bone
from targets import swing

# Follow-through window, spine response, arm sweep. Angles remain artist-editable.
FEEL={'natural':(.058,.84,.85),'realistic':(.047,.76,.78),'anime':(.067,1.,1.),
      'agile':(.038,1.08,1.04),'extreme':(.078,1.14,1.14),'snappy':(.032,1.05,1.08),
      'heavy':(.098,.98,.9),'smooth':(.085,.86,.94),'classic':(.035,.64,.74),
      'cinematic':(.072,1.03,1.02)}

def response(curve,t,end,loop,look,pins):
    """Lag secondary channels only. Return to the authored pose at pinned beats and seams."""
    delay=FEEL[look][0]
    weight=min(1,min(abs(t-u) for u in pins)/delay)
    weight=weight*weight*(3-2*weight)
    prev=curve((t-delay)%end if loop else max(0,t-delay))
    diff=prev-curve(t)
    return weight*np.clip(diff,-48,48)

def frame(axis):
    # Swing actual segment vector onto anatomical down before directing it.
    return swing(np.asarray(axis,float),np.array([0.,-1.,0.]))

def place(W,h,n,orientation):
    parent,p=h[n];r=np.eye(4);r[:3,:3]=orientation
    r[:3,3]=(W[parent]@np.r_[p,1])[:3]-orientation@p
    W[n]=r

def pose(q,h,bias,mul,look,lag=None):
    _,spine,sweep=FEEL[look]
    lag=np.zeros(17) if lag is None else lag
    p,y,r,w,ch=q[:5]
    W={'HumanoidRootPart':I}
    pelvis=rot(p,y,r*spine)
    place(W,h,'LowerTorso',pelvis[:3,:3])
    # Neither knee controls the chest. The trunk follows the line of action and resists bank.
    chest=pelvis@rot(np.clip(.22*p,-11,8)+.12*lag[0],w*spine+.18*lag[3],-.29*r+.09*lag[2])
    place(W,h,'UpperTorso',chest[:3,:3])
    head=chest@rot(ch-bias+.22*lag[4],-.64*w-.08*lag[3],-.36*r)
    place(W,h,'Head',head[:3,:3])
    for i,(side,s) in enumerate([('Right',1),('Left',-1)]):
        for arm in (True,False):
            k=(5 if arm else 11)+i*3
            lift,flex,out=q[k:k+3]
            limb,tip=('Arm','Hand') if arm else ('Leg','Foot')
            upper,lower=side+'Upper'+limb,side+'Lower'+limb
            a,b,c=[np.asarray(h[n][1]) for n in (upper,lower,side+tip)]
            if arm:
                out=np.clip(out*mul*sweep,-80,100)
                flex=np.clip(flex+.19*lag[k+1],0,156)
                plane=-s*np.clip(flex*.25+.08*lag[k],0,35)
                aim=chest@rot(lift,plane,s*out)
                distal=rot(-.13*flex+.32*lag[k],s*.20*lag[k+1],-s*out*.15)
            else:
                flex=np.clip(flex,0,156)
                aim=pelvis@rot(lift,0,s*out)
                distal=rot(np.clip(flex-lift+.15*lag[k],-39,57),0,-s*out*.45)
            U=aim[:3,:3]
            L=U@rot(flex if arm else -flex)[:3,:3]
            place(W,h,upper,U@frame(b-a))
            place(W,h,lower,L@frame(c-b))
            place(W,h,side+tip,L@distal[:3,:3])
    return W

def pin_foot(W,h,side,goal,orientation,pole):
    u,l,n=[side+x for x in ('UpperLeg','LowerLeg','Foot')]
    a,b,c=[np.asarray(h[j][1]) for j in (u,l,n)]
    start=(W['LowerTorso']@np.r_[a,1])[:3]
    knee,end=two_bone(start,goal,pole,np.linalg.norm(b-a),np.linalg.norm(c-b))
    residual=np.linalg.norm(end-goal)
    if residual>.001:raise ValueError(f'{n} unreachable by {residual:.3f} studs. Shorten stride or lower pelvis.')
    for j,base,delta in [(u,b-a,knee-start),(l,c-b,end-knee)]:
        place(W,h,j,swing(base,delta))
    place(W,h,n,orientation)

def gait(W,h,sole,t,spec,path):
    """Alternating measured stance. Footfall positions stay fixed through support."""
    g=spec['steps'];dt=g['seconds']
    if not dt>0:raise ValueError('Set positive step seconds')
    step=t/dt
    height=g.get('rise',0);length=g['length'];cross=g.get('lateral',0)
    if not dt>0 or not np.isfinite([height,length,cross,step]).all():raise ValueError('Invalid step')
    from posing import landmark
    from math import sin,cos,pi,floor
    rigid='Torso' in h
    extent=(2.12/2.43*min(h[n][1][1]-np.min(np.asarray(v)[:,1]) for n,v in sole.items())) if rigid else min(np.linalg.norm(np.subtract(h[s+'UpperLeg'][1],h[s+'LowerLeg'][1]))+
               np.linalg.norm(np.subtract(h[s+'LowerLeg'][1],h[s+'Foot'][1])) for s in ('Left','Right'))
    if extent<=0:raise ValueError('Check leg length')
    unit=extent/2.12
    slope=np.radians(g.get('slope',0))
    delta=unit*np.array([cross,height+np.tan(slope)*length,-length])
    path[:]=step*delta
    root=np.array(h['Torso' if rigid else 'LowerTorso'][1])
    shift=np.array([unit*.065*np.cos(pi*step),-unit*(g.get('drop',.33)+.057*np.cos(2*pi*step)),0.])
    if not rigid:
        for j in h:W[j][:3,3]+=shift
    shifts=[]
    for i,side in enumerate(('Right','Left')):
        phase=(step-i+.5)%2
        idx=2*floor((step-i+.5)/2)+i
        u=max(0,phase-1)
        blend=u*u*(3-2*u)
        if g.get('softRoll'):
            # Pick up the boot before driving forward. Stop reaching before touchdown.
            blend=u**3*(10-15*u+6*u*u)
        foot=side+(' Leg' if rigid else 'Foot')
        ankle=np.asarray(h[foot][1])
        solept=landmark(sole[foot],'center')
        orient=rot(np.degrees(slope)-24*sin(2*pi*u)*sin(pi*u))[:3,:3]
        local=solept+(idx+2*blend-step)*delta
        local[1]-=solept[2]*np.tan(slope)
        local[1]+=g.get('lift',.39)*unit*sin(pi*u)**2*(.68 if rigid else 1)
        if rigid:
            # A single rigid leg follows the arc from the hip. Allow a measured offset.
            hip=(W['Torso']@np.r_[ankle,1])[:3]
            orient=swing(solept-ankle,local-hip)
        vertices=np.asarray(sole[foot])
        samples=(vertices-solept)@orient.T
        local[1]-=min(samples[:,1]+samples[:,2]*np.tan(slope))
        goal=local+orient@(ankle-solept)
        if rigid:
            W[foot][:3,:3]=orient
            W[foot][:3,3]=goal-orient@ankle
            shifts.append((goal-hip)*.5)
            continue
        pole=root+unit*np.array([.54 if i==0 else -.54, -1.,-2.5])
        pin_foot(W,h,side,goal,orient,pole)
    if rigid:
        for name in ('Torso','Head','Right Arm','Left Arm'):
            W[name][:3,3]+=sum(shifts)


def slide(W,h,sole,control):
    from posing import landmark
    drop,reach,_=control
    unit=min(np.linalg.norm(np.subtract(h[s+'UpperLeg'][1],h[s+'LowerLeg'][1]))+
             np.linalg.norm(np.subtract(h[s+'LowerLeg'][1],h[s+'Foot'][1])) for s in ('Left','Right'))/2.12
    for n in h:W[n][1,3]-=unit*(.16+drop)
    for side,sign in [('Right',1),('Left',-1)]:
        n=side+'Foot'
        p=np.asarray(h[n][1])
        pt=landmark(sole[n],'center')
        p=p.copy()
        p[1]-=pt[1]
        p+=unit*np.array([sign*(.12+drop*.31),0,-reach*(1. if sign>0 else -.38)])
        pin_foot(W,h,side,p,np.eye(3),p+unit*np.array([sign*.6,1.,-2.]))
