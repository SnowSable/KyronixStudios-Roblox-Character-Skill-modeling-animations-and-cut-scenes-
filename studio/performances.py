"""Authored beats, with independently editable R6 sockets and R15 extremities."""
from motion import REST,GUARD,LOAD
from repertoire import gait
from math import sin,pi

def shape(body,r,l,legs):
    return [*body,*r,*l,*legs]

brace=[29,50,8,20,36,7]
reach=shape([-14,17,-5,21,9],[72,15,4],[8,36,17],brace)
fold=shape([-40,13,-8,16,-12],[54,12,1],[24,31,19],[65,96,6,46,89,6])
protect=shape([-24,-16,9,-18,-8],[36,88,1],[29,96,6],[44,76,8,32,54,7])
aim=shape([-6,14,-4,15,4],[75,26,3],[52,53,-12],[17,27,7,7,14,6])
gather=shape([-24,8,-6,14,-15],[13,83,22],[22,71,25],[54,99,10,49,87,9])
open_pose=shape([9,-6,1,-13,18],[-20,19,61],[-14,26,67], [16,20,11,13,24,10])

# The extra beats give the free hand and shoulders time to finish.
beats={
 'Hesitate':[(0,'Ready',REST),(.24,'Notice',[-3,3,1,9,7,*REST[5:]]),
    (.61,'Reach',reach),(.79,'Doubt',[-10,20,-3,17,-6,64,28,8,*reach[8:]]),
    (1.07,'Withdraw',protect),(1.63,'Settle',[-7,-9,3,-5,-9,*REST[5:]])],
 'Startle':[(0,'Ready',REST),(.31,'Listen',[-9,4,-6,9,4,*REST[5:]]),
    (.45,'Shock',shape([13,-17,12,-20,11],[70,53,28],[60,62,46],brace)),
    (.64,'Cover',protect),(1.02,'Peek',[-12,4,8,16,7,*protect[5:]]),(1.48,'Guard',GUARD)],
 'LiftCarry':[(0,'Ready',REST),(.27,'LookDown',[-11,2,0,3,-17, *REST[5:]]),
    (.65,'Grasp',shape([-29,0,0,0,-15],[41,14,-6],[41,14,-6],[69,104,5,69,104,5])),
    (.78,'Load',shape([-32,0,0,0,-7],[43,22,-6],[43,22,-6],[73,115,6,73,115,6])),
    (1.22,'Lift',shape([5,0,0,0,2],[15,83,-6],[15,83,-6],brace)),
    (1.57,'Balance',shape([2,-3,1,5,-8],[12,76,-7],[12,76,-7],[12,25,4,12,25,4]))],
 'Recoil':[(0,'Guard',GUARD),(.26,'Aim',aim),(.43,'Fire',aim),
    (.51,'Kickback',shape([5,-3,4,-8,-4],[94,38,11],[74,61,-3],brace)),
    (.68,'Absorb',[-11,8,-6,15,1,67,29,4,*aim[8:]]),(.94,'Reacquire',aim)],
 'DuckUnder':[(0,'Ready',GUARD),(.22,'Spot',[-10,7,2,15,8,*GUARD[5:]]),
    (.52,'Under',shape([-45,16,-16,20,21],[45,59,6],[-28,35,27],[72,119,7,58,114,5])),
    (.77,'Clear',[-32,-12,9,-15,24,*fold[5:]]),(1.21,'Recover',GUARD)],
 'Awaken':[(0,'Ready',REST),(.34,'Sink',LOAD),(.69,'Gather',gather),
    (.86,'Compress',[-31,9,-7,16,-21,*gather[5:]]),(1.04,'Release',open_pose),
    (1.25,'Overshoot',[13,-3,1,-6,23,-31,8,75,-22,10,79,*open_pose[11:]]),
    (1.82,'Settle',[4,0,0,0,6,-7,14,22,-3,11,24,9,14,7,8,13,8])],
 'FlareGuard':[(0,'Guard',GUARD),(.21,'Load',gather),(.4,'Deflect',shape([-9,28,-14,32,13],[108,17,54],[9,81,14],brace)),
    (.56,'Follow',shape([-16,32,-10,33,5],[85,21,72],[37,58,2],brace)),(.89,'Return',GUARD)]
}
names=set(beats)|{'Stalk'}

def create(name):
    if name=='Stalk':
        doc=gait('StrideWalk')
        doc['steps'].update(seconds=.68,length=.84,lift=.32,softRoll=True)
        doc['path'][-1]=[2.72,0,0,-3.36]
        doc['markers']={f'Support{i+1}':i*.68 for i in range(4)}
        for i,row in enumerate(doc['keys']):
            u=sin(pi*i/4)
            doc['keys'][i]=[.17*i,-18+2*u,6*u,-3*u,-9*u,10,23+10*u,37,12,12-11*u,49,17,*row[-6:]]
        return doc
    rows=beats[name]
    end=rows[-1][0]
    mark={m:t for t,m,_ in rows}
    hit=rows[2][0] if name not in ('Awaken','Recoil') else mark.get('Release',mark.get('Kickback'))
    doc=dict(keys=[[t,*p] for t,m,p in rows],markers=mark,performance=True,
        groundedPair=True)
    shift={'Hesitate':-22,'Startle':34,'LiftCarry':0,'Recoil':0,'DuckUnder':-9,'FlareGuard':12,'Awaken':0}[name]
    gaze=dict(add=[[0,0,0,0],[hit*.36,2,shift,0],[hit,0,shift*.32,-2],[end,0,0,0]])
    release=[[0,0,0,0],[hit*.72,0,0,0],[hit,0,.022,-.044],[min(end-.01,hit+.15),0,0,0],[end,0,0,0]]
    r6={'Head':gaze}
    r15={'Head':gaze}
    for s in (['Right','Left'] if name=='LiftCarry' else ['Right']):
        r6[s+' Arm']=dict(offset=release)
        wrist=-13 if name in ('Recoil','FlareGuard') else 11
        r15[s+'Hand']=dict(add=[[0,0,0,0],[hit,-5,0,0],[hit+.066,wrist,0,0],[end,0,0,0]])
    doc['rigs']={'R6':dict(tracks=r6,accents=[dict(span=[hit*.72,hit+.15],joints=list(r6)[1:])]),
                 'R15':dict(tracks=r15)}
    return doc


def ground(W,h,sole,q):
    # Keep each boot under a different hip. Use a small stagger to support twisting.
    import numpy as np
    from articulated import pin_foot
    from targets import swing
    root=next(iter(h))
    rigid=root=='Torso'
    depth=np.clip((q[12]+q[15])/216,0,1)
    joints=[]
    for s,side in [(1,'Right'),(-1,'Left')]:
        n=side+(' Leg' if rigid else 'Foot')
        hip=np.asarray(h[n if rigid else side+'UpperLeg'][1])
        ankle=np.asarray(h[n][1])
        vertices=np.asarray(sole[n])
        length=hip[1]-vertices[:,1].min()
        if length<=0:raise ValueError('Measure both soles below hips')
        target=ankle+np.array([s*.042*length,-vertices[:,1].min(),s*.092*length])
        joints.append((s,side,n,hip,ankle,vertices,target,length))
    scale=min(j[-1] for j in joints)/2.43
    def at(p):return (W[root]@np.r_[p,1])[:3]
    center=np.mean([j[3] for j in joints],axis=0)
    offset=center-at(center)+scale*np.array([-.003*q[2],0,.25*depth])
    if not rigid:
        drop=.09+.74*depth
        for s,side,n,hip,ankle,vertices,target,length in joints:
            knee=np.asarray(h[side+'LowerLeg'][1])
            reach=np.linalg.norm(knee-hip)+np.linalg.norm(ankle-knee)
            d=at(hip)+offset-target
            drop=max(drop,(d[1]-np.sqrt(max(0,reach**2-d[0]**2-d[2]**2)))/scale+.02)
        offset[1]-=drop*scale
        for n in h:W[n][:3,3]+=offset
        for s,side,n,hip,ankle,vertices,target,length in joints:
            pin_foot(W,h,side,target,np.eye(3),at(hip)+scale*np.array([s*.38,-.35,-2]))
    else:
        # A rigid leg has no knee. Share vertical compression at the two visible sockets.
        corrections=[]
        for s,side,n,hip,ankle,vertices,target,length in joints:
            dest=at(hip)+offset
            base=target-[0,length,0]
            R=swing([0.,1.,0.],dest-base)
            position=base+R[:,1]*length
            position[1]=-np.min((vertices-hip)@R[1])
            W[n][:3,:3]=R
            W[n][:3,3]=position-R@hip
            corrections.append(position[1]-dest[1])
        offset[1]+=np.mean(corrections)-min(.18*scale*depth,max(.0,.25*scale-np.ptp(corrections)/2))
        for n in h:
            if n not in sole:W[n][:3,3]+=offset


def direct(name,tier):
    # Only direct new studies. Never rewrite an existing performance, hold or capture.
    from mechanics import TIERS
    doc=create(name)
    if tier not in TIERS:raise ValueError('Unknown tier')
    doc['tier']=tier
    if name=='Stalk':
        if tier in ('elite','cinematic'):
            doc['tracks']={'Head':dict(add=[[0,0,0,0],[.39,2,10,0],[.84,2,11,0],
                 [1.29,0,-5,0],[1.83,1,-9,1],[2.37,0,0,0],[2.72,0,0,0]])}
        return doc
    if tier=='basic':
        doc.pop('rigs')
    elif tier=='standard':
        for rig in doc['rigs'].values():
            rig['tracks']={'Head':rig['tracks']['Head']}
            rig.pop('accents',None)
    elif tier in ('elite','cinematic'):
        # Breathing and gaze recover on an independent clock, after the main accent.
        for rig in doc['rigs'].values():
            head=rig['tracks']['Head']['add']
            t,_,y,_=head[-2]
            end=head[-1][0]
            head.insert(-1,[t+.64*(end-t),-3,y*.24,2])
            if tier=='cinematic':
                head.insert(-1,[t+.86*(end-t),1,y*.04,.3])
    return doc
