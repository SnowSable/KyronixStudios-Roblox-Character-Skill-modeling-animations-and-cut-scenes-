"""Continuous choreography in right-handed studs, +Y up, -Z forward. Angles stay unwrapped until sampling."""
import math, json
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation
I=np.eye(4)
def T(x=0,y=0,z=0):
 m=I.copy();m[:3,3]=x,y,z;return m
def rot(x=0,y=0,z=0):
 m=I.copy();m[:3,:3]=Rotation.from_euler('YXZ',[y,x,z],degrees=True).as_matrix();return m
def around(p,R):return T(*p)@R@T(*-np.asarray(p))
def cf(m):return np.r_[m[:3,3],m[:3,:3].flatten()].round(7).tolist()
def mat(c):
 m=T(*c[:3]);m[:3,:3]=np.reshape(c[3:],(3,3));return m
def rig(kind):
 assert kind in ('R6','R15')
 b=kind=='R15'; base='LowerTorso' if b else 'Torso'; chest='UpperTorso' if b else base
 h={base:['HumanoidRootPart',[0,2.88,0]]}
 if b:h[chest]=[base,[0,3.03,0]]
 h['Head']=[chest,[0,4.25,0]]
 for side,s in [('Right',1),('Left',-1)]:
  if b:
   for name,parent,x,y in [('UpperArm',chest,1.03,3.98),('LowerArm',side+'UpperArm',1.14,3.07),('Hand',side+'LowerArm',1.15,2.28),('UpperLeg',base,.46,2.43),('LowerLeg',side+'UpperLeg',.46,1.31),('Foot',side+'LowerLeg',.46,.31)]:
    h[side+name]=[parent,[s*x,y,0]]
  else:
   h[side+' Arm']=[chest,[s*1.03,3.98,0]]
   h[side+' Leg']=[base,[s*.46,2.43,0]]
 return h
# t, pitch, yaw, bank, twist, chin, arms R/L (lift, bend, side), legs R/L (lift, bend, side)
REST=[0,0,0,0,0, 1,9,9,1,9,9, 0,0,0,0,0,0]
LOAD=[-13,-12,2,-25,23,-52,30,33,-42,20,25, 48,96,10,48,96,10]
UP=[11,0,0,0,-10,135,8,15,156,14,16, 0,0,0,0,0,0]
GUARD=[-5,-12,-4,-21,4,24,96,14,40,77,21, 10,19,7,8,15,9]
MARK={'ChargeStart':.05,'Takeoff':.35,'DoubleJump':.95,'SpinStart':1.1,'Kick01':1.4,'Kick02':1.7,'Kick03':2.05,'Landing':2.4,'Recovery':2.8}
COMBO=[
 (0,*REST),(.20,*LOAD),(.35,*UP),
 (.47,55,0,-4,0,-19,146,12,20,118,30,22, 44,50,4,87,78,8),
 (.61,159,0,0,0,-32,38,64,33,45,55,34, 119,139,12,118,135,14),
 (.76,294,0,0,0,-25,6,43,37,2,55,28, 110,133,14,85,99,15),
 (.89,352,-14,8,14,5,-45,15,62,72,34,26, 91,112,12,11,21,9),
 (.95,340,-22,6,-13,16,-44,33,23,39,66,27,107,128,12,39,75,6),
 (1.06,367,-43,10,-28,-16,121,18,12,-38,19,60,74,90,7,-17,10,6),
 (1.16,362,-27,-8,47,-5,32,91,54,91,33,34,92,109,12,5,62,12),
 (1.31,369,236,-21,42,-9,12,65,58,45,76,29,100,108,33,16,84,15),
 (1.4,379,356,-15,17,-19,-48,20,72,61,57,40,91,4,3,4,62,23),
 (1.48,370,455,9,37,-12,-32,34,46,49,77,34,64,106,42,62,97,13),
 (1.6,351,589,24,43,2,65,51,34,-15,63,56,15,76,18,86,114,29),
 (1.7,371,719,21,14,-17,55,67,33,-49,10,72,2,89,17,96,2,4),
 (1.82,350,845,18,39,7,58,46,42,-6,61,42,88,119,18,32,92,31),
 (1.96,360,942,-27,51,-12,12,67,42,82,25,43,113,118,41,28,77,12),
 (2.05,393,1074,-25,21,-26,-63,16,75,44,50,39,76,1,5,-19,47,23),
 (2.12,383,1136,-21,9,-27,-47,33,68,52,43,47,112,16,17,12,80,18),
 (2.27,352,1099,6,-38,14,59,27,59,-34,53,33,42,52,13,4,16,5),
 (2.4,360,1080,0,-19,4,19,33,43,-11,33,51,0,0,0,0,0,0),
 (2.54,340,1080,0,-31,11,28,24,17,-59,33,32,55,110,7,55,110,7),
 (2.7,349,1080,0,-14,20,12,44,27,-32,40,22,35,70,4,35,70,4),
 (3.1,360,1080,*REST[2:])]
STYLES={'arrogant':(-10,.78),'assassin':(8,.72),'berserker':(12,1.35),'martial':(0,1),'demonic':(19,1.2),'divine':(-16,1.12),'heavy':(6,1.15),'mechanical':(0,.65),'playful':(-9,1.3),'exhausted':(23,.52)}
LOOKS={'natural':.83,'agile':1.04,'anime':1.05,'extreme':1.18,'smooth':.88,'realistic':.72,'classic':.6,'heavy':1,'snappy':1.12,'cinematic':1.09}
def clip(name):
 import performances
 if name in performances.names:return performances.create(name)
 from repertoire import studies,study
 if name in studies:return study(name)
 if name=='SprintBurst':
  from burst import burst
  return burst()
 if name=='SprintTurn':
  from running import running
  return running(steps=8,heading=-40,turn=80,lead='left')
 if name=='Sprint':
  from sprint import sprint
  return sprint()
 if name in ('Wince','Drive'):
  from weight_studies import exercise as study
  return study(name)
 from exercises import exercise,attack
 if name in ('Signal','VaultStep','Coil'):
  from gestures import gesture
  return gesture(name)
 if name in ('TurnKick','Breakfall','SlipCounter','Brace','Orbit','Rush'):return exercise(name)
 return attack(name,base_clip(name))
def base_clip(name):
 if name=='Tempest':return dict(keys=COMBO,markers=MARK,accents=[dict(span=[0,.45],joints=['Right Leg','Left Leg']),dict(span=[2.31,3.1],joints=['Right Leg','Left Leg']),dict(span=[1.1,2.15])],flight=[.35,.95,2.4,3.4,7.8,16])
 if name in ('Idle','Walk','Run'):
  keys=[];a={'Idle':0,'Walk':26,'Run':52}[name];dur={'Idle':2,'Walk':1,'Run':.6}[name]
  for i in range(9):
   p=REST.copy();w=math.cos(i*math.pi/4);p[0]=-a*.22;p[3]=w*(3+a*.15)
   for j,s in enumerate((1,-1)):
    p[5+3*j:8+3*j]=[-a*w*s+2,10+a,10+2*w]
    p[11+3*j:14+3*j]=[a*w*s+a*.3,max(0,a*math.sin(i*math.pi/4)*s*1.7)+a*.12,0]
   keys.append((dur*i/8,*p))
  return dict(keys=keys,loop=True,markers={'StepR':0,'StepL':dur/2} if a else {})
 if name not in ['Jab','Cross','Slash','Finisher','Recoil','Dash','Guard','Stagger']:raise ValueError(name)
 p=GUARD.copy();hit=GUARD.copy();s=-1 if name=='Cross' else 1
 p[3]=-s*47;p[0]=-12;hit[3]=s*39;hit[0]=-18
 j=5 if s==1 else 8;p[j:j+3]=[8,120,20];hit[j:j+3]=[115,3,8]
 if name in ('Slash','Finisher'):p[5:8]=[143,29,34];hit[5:8]=[44,19,17];hit[1]=42
 if name=='Finisher':hit[1]=360;p[5:8]=[170,9,9]
 if name in ('Recoil','Stagger'):p=GUARD;hit=[28,6,-12,27,-17,-39,52,44,-15,68,52,25,49,7,28,55,9]
 if name=='Guard':p=hit=GUARD
 if name=='Dash':p=LOAD;hit=[-32,0,6,4,22,-69,20,9,85,55,8,62,50,11,4,48,6]
 end=GUARD.copy();end[1]=360 if name=='Finisher' else 0
 t=.43 if name=='Finisher' else .25
 return dict(keys=[(0,*GUARD),(.14,*p),(t,*hit),(t+.045,*hit),(t+.36,*end)],markers={'Windup':0,'Contact':t,'Buffer':t+.08,'Cancel':t+.18,'Recovery':t+.3},travel=4 if name=='Dash' else 0)
def travel(spec,t):
 if 'flight' not in spec:return np.array([0,0,-spec.get('travel',0)*min(1,max(0,(t-.14)/.18))])
 a,b,c,h,k,d=spec['flight'];t=np.clip(t,a,c)
 if spec.get('singleArc'):
  f=(t-a)/(c-a)
  return np.array([0,4*h*f*(1-f),-d*f])
 # Continuous position across the second impulse. Same effective gravity both sides.
 g=8*(k-h*.5)/(c-b)**2
 y=(h*(t-a)/(b-a)+.5*g*(t-a)*(b-t)) if t<=b else h*(c-t)/(c-b)+.5*g*(t-b)*(c-t)
 f=(t-a)/(c-a)
 return np.array([0,y,-d*f*f*(3-2*f)])
def pose(q,kind,style='martial',look='anime',h=None,lag=None):
 h=h or rig(kind);b=kind=='R15';p,y,r,w,ch=q[:5];bias,mul=STYLES[style];amp=LOOKS[look]
 if b:
  from articulated import pose as articulate
  return articulate(q,h,bias,mul,look,lag)
 root=next(iter(h));R={root:rot(p,y,r*amp)}
 R[root]=R[root]@rot(0,w*.49)
 R['Head']=rot(ch-bias,-w*.64,-r*.31)
 for i,(side,s) in enumerate([('Right',1),('Left',-1)]):
  a,e,z=q[5+i*3:8+i*3];l,k,v=q[11+i*3:14+i*3]
  z=s*min(89,z*mul*amp)
  R[side+' Arm']=rot(a+e*.48,-s*min(30,e*.32),z)
  R[side+' Leg']=rot(l-k*.32,-w*.42,s*(v+k*.19))
 W={'HumanoidRootPart':I}
 for name,(parent,pivot) in h.items():W[name]=W[parent]@around(pivot,R[name])
 return W
def solve(spec,kind,style='martial',look='anime',fps=60,sole=None,h=None):
 from posing import resolve,edit,vector,stabilize,hold_pose
 spec=resolve(spec,kind,look)
 h=h or rig(kind)
 if ('acting' in spec or 'surface' in spec) and any(k in spec for k in ('capture','flow','steps','flight','groundPrecision')):
  raise ValueError('Use directed keys without another ground solver')
 if 'groundPrecision' in spec:
  # Only add samples where interpolation cuts a flat floor. Preserve the original keys.
  from contact_review import between
  eps=float(spec.pop('groundPrecision'))
  if not 0<eps<=.015 or any(k in spec for k in ('flow','capture','steps','flight','targets','holds','plants')):
   raise ValueError('Use groundPrecision on a flat key-based action with tolerance in (0, .015]')
  if sole is None:sole={s+('Foot' if kind=='R15' else ' Leg'):[[a*.46,0,z] for z in [-.45,.45]] for s,a in [('Left',-1),('Right',1)]}
  spec['performance']=True
  for _ in range(7):
   frames=solve(spec,kind,style,look,fps,sole,h)
   bad=np.flatnonzero(between(frames,h,sole)<-eps)
   if not len(bad):return frames
   spec['_floorPins']=[f[0] for f in frames]+[(frames[i][0]+frames[i+1][0])*.5 for i in bad]
  raise ValueError('Floor tolerance unresolved. Inspect contact keys and root path.')
 if 'capture' in spec:
  from take_slice import reconstruct
  return reconstruct(spec,kind,h)
 if 'flow' in spec:
  from flow import evaluate
  return evaluate(spec,kind,fps,sole,h)
 keys=np.asarray(spec['keys'],float);frames=[]
 if keys.ndim!=2 or len(keys)<2 or fps<=0:raise ValueError('Invalid sampling or key count')
 if 'path' in spec and ('flight' in spec or spec.get('travel')):raise ValueError('Use one root travel source')
 ts=keys[:,0]
 if keys.shape[1]!=18 or ts[0]!=0 or np.any(np.diff(ts)<=0) or not np.isfinite(keys).all():raise ValueError('invalid channels/time')
 if any(not 0<=t<=ts[-1] for t in spec['markers'].values()):raise ValueError('marker outside motion')
 if sole is None:sole={s+('Foot' if kind=='R15' else ' Leg'):[[a*.46,0,z] for z in [-.45,.45]] for s,a in [('Left',-1),('Right',1)]}
 layer,moments=edit(spec,h,sole)
 custom=vector(spec['path'],ts[-1]) if 'path' in spec else None
 curve=PchipInterpolator(ts,keys[:,1:]);times=np.linspace(0,ts[-1],max(2,round(ts[-1]*fps)+1))
 if spec.get('performance') or any(k in spec for k in ('tracks','holds','plants','path','targets')):
  pins=sorted(set([*moments,*ts,*spec.get('_floorPins',[]),*(x[0] for x in spec.get('path',[]))]))
  # Keep authored contact times. Subdivide long gaps without tiny duplicate frames.
  grid=[]
  for a,b in zip(pins,pins[1:]):
   if b-a<1e-7:continue
   grid.extend(np.linspace(a,b,max(1,int(np.ceil((b-a)*fps-1e-8))),endpoint=False))
  times=[*grid,ts[-1]]
 from articulated import response,gait,slide
 skid=vector(spec['slide'],ts[-1]) if 'slide' in spec else None
 beats=[0,ts[-1],*spec['markers'].values()]
 for t in times:
  lag=response(curve,t,ts[-1],spec.get('loop'),look,beats) if kind=='R15' else None
  q=curve(t)
  if 'acting' in spec:
   from acting import direct
   q,factor=direct(q,t,spec,beats)
   if lag is not None:lag*=factor
  W=pose(q,kind,style,look,h,lag);path=custom(t) if custom else travel(spec,t)
  if 'flight' in spec:
   from posing import landing
   landing(W,h,sole,spec,t,q)
  if spec.get('tracks'):layer(W,t)
  if spec.get('groundedPair'):
   from performances import ground
   ground(W,h,sole,q)
  if spec.get('levelSupport'):
   from posing import foot
   for plant in spec['plants']:
    if plant['span']!=[0,ts[-1]]:raise ValueError('Full length support required for levelSupport')
    n=foot(plant['side'],h);p=np.array(h[n][1])
    anchor=(W[n]@np.r_[p,1])[:3]
    W[n]=T(*anchor)@rot(y=.58*q[1])@T(*-p)
    # A trailing boot below the declared support would lift that support during grounding.
    def bottom(j):
     return np.min(np.asarray(sole[j])@W[j][1,:3]+W[j][1,3])
    side='Right' if plant['side']=='Left' else 'Left'
    free=foot(side,h)
    correction=bottom(n)-bottom(free)
    if correction>0:
     if kind=='R6':
      from posing import scale
      # Split deep compression between sockets on short rigs with wide boots.
      # Existing offsets count toward the limit. Leave excess for the review report.
      pivot=np.r_[h[free][1],1]
      x,y,z=((W[free]-W['Torso'])@pivot)[:3]
      budget=.119*scale(free,h,sole)
      lift=min(correction,max(0,np.sqrt(max(0,budget**2-x*x-z*z))-y))
      W[free][1,3]+=lift
      W[n][1,3]-=min(correction-lift,.085*scale(n,h,sole))
     else:
      from targets import constrain
      start=(W[free]@np.r_[h[free][1],1])[:3]
      knee=side+'LowerLeg';hip=side+'UpperLeg'
      plane=(W[knee]@np.r_[h[knee][1],1])[:3]-W[hip][:3,2]*1.5
      constrain(W,h,t,[dict(span=[0,ts[-1]],fade=0,limb='leg',side=side,
          target=start+[0,correction,0],pole=plane)],two_bone)
  if skid is not None:
   if kind=='R15':slide(W,h,sole,skid(t))
   else:
    drop=skid(t)[0]
    for name,pitch in [('Right Leg',64),('Left Leg',-53)]:
     old=W[name][:3,:3]
     dest=rot(pitch,0,9 if pitch>0 else -9)[:3,:3]
     R=old@Rotation.from_rotvec(min(1,drop)*Rotation.from_matrix(old.T@dest).as_rotvec()).as_matrix()
     W[name][:3,3]+=(old-R)@h[name][1]
     W[name][:3,:3]=R
    for n in ['Torso','Head','Left Arm','Right Arm']:W[n][1,3]-=.22*drop
  if 'steps' in spec:
   gait(W,h,sole,t,spec,path)
   frames.append((float(t),W,path,q))
   continue
  low=min(np.min(np.asarray(points)@W[n][1,:3]+W[n][1,3]) for n,points in sole.items())
  fix=-low
  if 'flight' in spec:
   a,_,c=spec['flight'][:3]
   if a<t<c:fix*=max(0,1-min(t-a,c-t)/.105)**2
  for n in h:W[n][1,3]+=fix
  frames.append((float(t),W,path,q))
 if spec.get('holds'):hold_pose(frames,h,spec['holds'])
 stabilize(frames,spec.get('plants',[]),sole,h)
 if spec.get('targets'):
  from targets import constrain,prepare
  constraints=prepare(spec['targets'],ts[-1])
  for t,W,path,_ in frames:constrain(W,h,t,constraints,two_bone,path)
 if 'surface' in spec:
  from acting import fit_surface
  frames=[(t,W,np.array(path,float),extra) for t,W,path,extra in frames]
  fit_surface(frames,h,sole,spec['surface'])
 return frames
def two_bone(start,target,pole,a,b):
 """Return joint and reachable endpoint for a measured limb."""
 d=np.subtract(target,start);length=np.linalg.norm(d)
 if length<1e-7 or min(a,b)<=0:raise ValueError('degenerate target or limb')
 d=d/length;x=np.clip(length,abs(a-b)+1e-7,a+b-1e-7)
 v=np.subtract(pole,start).astype(float);v-=d*np.dot(v,d)
 if np.linalg.norm(v)<1e-6:raise ValueError('change pole')
 u=(a*a+x*x-b*b)/(2*x)
 return start+d*u+v/np.linalg.norm(v)*math.sqrt(max(0,a*a-u*u)),start+x*d
