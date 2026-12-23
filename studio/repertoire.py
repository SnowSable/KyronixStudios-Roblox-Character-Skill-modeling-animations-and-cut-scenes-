"""Shared beats with separate R6 and R15 performances. Angles in degrees, times in seconds."""
from math import sin,cos,pi
from motion import REST,GUARD,LOAD,UP
from exercises import key

walks={'StrideWalk':(.48,1.18,0,.28),'Jog':(.31,1.40,0,.43),'Strafe':(.40,0,.68,.35),
       'Stairs':(.48,.88,0,.54),'Incline':(.48,.96,0,.38)}
air={'Backflip':360,'Frontflip':-360,'AerialTwist':0,'DoubleJump':0,'Tornado':0}
# Main silhouettes. Five body values, two arm triples, two leg triples.
shapes={
 'SlideDodge':[-30,38,-32,-40,28, -60,24,57,61,61,15, 94,42,21,63,132,18],
 'Uppercut':[13,25,10,36,-11, 118,41,15,25,105,12, 15,27,9,30,41,13],
 'Roundhouse':[-12,64,-35,-48,14, -68,49,31,54,58,29, 112,8,33,4,12,7],
 'Knockback':[28,-19,-15,12,22, -52,35,53,-44,25,68, 39,34,10,15,32,6],
 'Collapse':[-62,9,12,-16,-8, 65,15,18,49,82,14, 107,141,17,93,129,18],
 'Recover':[-37,-10,4,18,18, 71,31,7,-38,38,29, 84,111,8,33,81,13],
 'Exhaustion':[-39,2,2,-4,-16, 17,26,9,18,27,8, 29,52,6,27,46,5],
 'Confidence':[6,18,5,-33,-9, -22,98,32,19,102,21, 4,9,6,15,25,14],
 'Flinch':[-18,-22,-14,29,17, 65,79,17,76,74,26, 27,43,12,16,37,9],
 'Fury':[-22,1,0,7,12,-29,49,29,-39,51,22,29,62,17,34,68,19],
 'LookAround':[-2,10,4,24,-6, 0,8,10,5,12,13, 5,12,5,10,16,4],
 'Block':[-11,14,-9,-31,11, 53,85,19,78,63,29, 44,68,8,23,43,11],
 'BladeDraw':[-9,27,6,48,6, 64,12,53,-24,44,17, 42,66,9,17,31,12],
 'TwoHandGuard':[-10,4,6,8,7, 29,62,-14,38,57,-14, 37,60,9,21,40,9],
 'WallRun':[-22,-15,46,30,9, 77,49,7,-47,21,45, 98,81,16,-34,84,12],
 'LedgeGrab':[4,0,-4,7,14, 161,14,11,158,21,6, 53,71,4,20,57,9],
 'Climb':[-15,5,7,14,4, 127,73,15,164,17,8, 97,118,17,9,21,12]}
studies=set(walks)|set(air)|set(shapes)
def gait(name):
    dt,d,x,lift=walks[name]
    rise=.24 if name=='Stairs' else 0
    slope=9 if name=='Incline' else 0
    keys=[];marks={}
    for i in range(17):
        u=i/4;t=u*dt;w=sin(pi*u);z=cos(pi*u)
        if i%4==0 and i<16:marks['Support'+str(i//4+1)]=t
        amp=34 if name=='Jog' else 18
        keys.append(key(t,REST,body=[-11 if name=='Jog' else -5,7*w,3*z,-16*w,4],
            r=[amp*w,35+10*w,11],l=[-amp*w,35-10*w,11],
            leg=[-amp*w+8,8+31*max(0,-z),5],support=[amp*w+8,8+31*max(0,z),5]))
    return dict(keys=keys,markers=marks,performance=True,loop=True,
        path=[[0,0,0,0],[4*dt,x*4,4*(rise+sin(slope*pi/180)*d),-4*d]],
        steps=dict(seconds=dt,length=d,lateral=x,lift=lift,rise=rise,slope=slope,drop=.43 if rise else .32))

def aerial(name):
    turn=air[name]
    spin=1080 if name=='Tornado' else 360 if name=='AerialTwist' else 0
    final=2.0 if spin==1080 else 1.45
    a=.3
    rows=[[0,*REST],[.17,*LOAD],[a,*UP]]
    marks={'Takeoff':a,'Land':final}
    for i in range(1,13):
        u=i/13; t=round(a+u*(final-a),5)
        phase=u*u*(3-2*u)
        extend=spin==1080 and i in (3,7,11)
        if extend:marks['Kick'+str((i+1)//4)]=t
        if name=='DoubleJump' and i==6:marks['Impulse']=t
        tuck=sin(pi*u)
        if name=='DoubleJump':tuck=sin(2*pi*u)**2
        rows.append(key(t,REST,body=[turn*phase,spin*(u if spin==1080 else phase),-16*tuck,-21*sin(2*pi*u),-21*tuck],
            r=[108-112*tuck,52*tuck,16+43*tuck],l=[123-95*tuck,44*tuck,19+31*tuck],
            leg=[100 if extend else 107*tuck,6 if extend else 129*tuck,20 if extend else 11],
            support=[79*tuck,106*tuck,11]))
    for t,p in [(final,REST),(final+.12,LOAD),(final+.48,REST)]:
        rows.append(key(t,p,body=[turn+p[0],spin,*p[2:5]]))
    mid=marks.get('Impulse',(a+final)/2)
    # Preserve the second impulse only for a double jump.
    return dict(keys=rows,markers=marks,performance=True,accents=[dict(span=[0,final+.48])],
        singleArc=name!="DoubleJump",flight=[a,mid,final,2.5 if name=='DoubleJump' else 4.,5.8 if name=='DoubleJump' else 3.,-3 if name=='Backflip' else 3.4])

def study(name):
    if name in walks:return gait(name)
    if name in air:return aerial(name)
    target=shapes[name]
    acting=name in ('LookAround','Confidence','Exhaustion','Fury','Flinch')
    base=REST if acting else GUARD
    hit=.32 if not acting else .65
    if name in ('Knockback','Flinch'):hit=.14
    stop=hit+(.11 if not acting else .36)
    end=stop+(.48 if not acting else .72)
    prep=[.75*a+.25*b for a,b in zip(base,LOAD)]
    prep[1]=-target[1]*.42;prep[3]=-target[3]*.46
    if name=='Uppercut':prep=LOAD
    if name=='Recover':base=shapes['Collapse']
    if name=='Roundhouse':prep[11:14]=[76,112,12]
    tail=[.88*a+.12*b for a,b in zip(target,base)]
    tail[4]-=7
    dest=GUARD if name=='Recover' else tail if name=='Collapse' else base
    rows=[[0,*base],[hit*.55,*prep],[hit,*target],[stop,*tail],[end,*dest]]
    marks={'Load':hit*.55,'Accent':hit,'Release':stop,'Finish':end}
    path={'SlideDodge':[2.4,0,-1.75],'Knockback':[0,0,2.5],'Climb':[0,2.1,-.3],
          'WallRun':[0,1.6,-4.5],'LedgeGrab':[0,1.1,-.35]}.get(name)
    doc=dict(keys=rows,markers=marks,performance=True,accents=[dict(span=[0,end])])
    if name=='Knockback':doc['groundPrecision']=.001
    if name=='SlideDodge':
        doc['slide']=[[0,0,0,0],[.14,.19,-.15,0],[.32,1.06,1.06,0],[.46,.99,1.23,0],[end,0,0,0]]
    if path:doc['path']=[[0,0,0,0],[stop,*path],[end,*path]]
    if name in ('LookAround','Confidence','Flinch'):
        doc['tracks']={'Head':dict(add=[[0,0,0,0],[hit*.55,3,32,1],[hit,0,-35,-6],[stop,0,-33,-4],[end,0,0,0]])}
    if name in ('Uppercut','Roundhouse','BladeDraw'):
        joint='Right Leg' if name=='Roundhouse' else 'Right Arm'
        doc['rigs']={'R6':dict(tracks={joint:dict(offset=[[0,0,0,0],[hit*.55,0,0,0],[hit,0,.025,-.09],[stop,0,0,0],[end,0,0,0]])})}
    return doc
