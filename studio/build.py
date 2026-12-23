"""Export measured local poses, an independent travel channel, and Blender bind data."""
from motion import *
from model import *
import rigkit
import mechanics
import argparse,subprocess,sys
from xml.etree import ElementTree as E
def save(path,data):
 path.write_text(json.dumps(data,allow_nan=False,separators=(',',':'),default=float),encoding='utf8')
def read(path):return Path(path).read_text(encoding='utf-8-sig')
def skeleton(kind,bind=None):
 h=rig(kind);joints={n:T(*p) for n,(parent,p) in h.items()}
 if bind is not None:
  src=bind if isinstance(bind,dict) else json.loads(read(bind))
  if set(src)!=set(h):raise ValueError('wrong rig')
  for n,(parent,p) in h.items():
   if src[n]['parent']!=parent:raise ValueError(n)
   m=mat(src[n]['bind'])
   if not np.isfinite(m).all() or not np.allclose(m[:3,:3].T@m[:3,:3],np.eye(3),atol=1e-5) or np.linalg.det(m[:3,:3])<0:raise ValueError('bad bind')
   joints[n]=m;h[n]=[parent,m[:3,3].tolist()]
 return h,joints
def measured_soles(kind,links):
 sole={n:np.asarray(x['sole'],dtype=float) for n,x in links.items() if 'sole' in x}
 suffix='Foot' if kind=='R15' else ' Leg'
 if set(sole)!={'Left'+suffix,'Right'+suffix}:
  raise ValueError('probe both feet on the selected rig')
 for name,points in sole.items():
  if points.ndim!=2 or points.shape[1]!=3 or not len(points) or not np.isfinite(points).all():
   raise ValueError('Invalid sole samples on '+name)
 return sole

def item(parent,typ,name):
 node=E.SubElement(parent,'Item',{'class':typ});props=E.SubElement(node,'Properties')
 E.SubElement(props,'string',name='Name').text=name
 return node,props
def write_clip(out,name,kind,frames,spec,h,joints,baked):
 root=E.Element('roblox',version='4');seq,p=item(root,'KeyframeSequence',name+'_'+kind)
 E.SubElement(p,'bool',name='Loop').text=str(spec.get('loop',False)).lower()
 E.SubElement(p,'token',name='Priority').text='0' if name=='Idle' else '1' if spec.get('loop') else '4'
 markers={};err=0;peak=0;prev={};tracks=[];times=np.array([f[0] for f in frames])
 for key,t in spec['markers'].items():markers[key]=int(np.argmin(abs(times-t)))
 inverse={n:np.linalg.inv(joints[n]) for n in h}
 for i,(t,W,path,q) in enumerate(frames):
  f,p=item(seq,'Keyframe',str(i));E.SubElement(p,'float',name='Time').text=f'{t:.7f}'
  for m,at in markers.items():
   if i==at:
    _,pr=item(f,'KeyframeMarker',m);E.SubElement(pr,'string',name='Value').text=m
  nodes={};worlds={'HumanoidRootPart':I}
  parent_inverse={}
  travel=T(*path) if baked else I
  for n in ['HumanoidRootPart',*h]:
   if n in h:
    parent=h[n][0];J=joints[n];inv=inverse[n]
    if parent not in parent_inverse:
     parent_inverse[parent]=np.linalg.inv(W[parent])@(travel if parent=='HumanoidRootPart' else I)
    tr=parent_inverse[parent]@W[n]
    local=inv@tr@J
    worlds[n]=worlds[parent]@J@mat(cf(local))@inv
    err=max(err,np.abs(worlds[n]-travel@W[n]).max())
    if n in prev:peak=max(peak,math.degrees(Rotation.from_matrix(prev[n].T@local[:3,:3]).magnitude()))
    prev[n]=local[:3,:3];container=nodes[parent]
   else:local=I;container=f
   nodes[n],pr=item(container,'Pose',n)
   E.SubElement(pr,'float',name='Weight').text=str(int(n in h))
   E.SubElement(pr,'token',name='EasingStyle').text='0'
   field=E.SubElement(pr,'CoordinateFrame',name='CFrame')
   for tag,x in zip('X Y Z R00 R01 R02 R10 R11 R12 R20 R21 R22'.split(),cf(local)):E.SubElement(field,tag).text=str(x)
  tracks.append([t,*path])
 assert err<.0001 and peak<90,(err,peak)
 file=out/(name+'.rbxmx');E.ElementTree(root).write(file,encoding='utf-8',xml_declaration=True)
 doc=E.parse(file);assert len(doc.findall(".//Item[@class='Pose']"))==len(frames)*(1+len(h))
 assert len(doc.findall(".//Item[@class='KeyframeMarker']"))==len(markers)
 save(out/(name+'.events.json'),dict(name=name,rig=kind,duration=times[-1],loop=bool(spec.get('loop')),owner='pose' if baked else 'controller',markers={m:times[i] for m,i in markers.items()},path=[] if baked else tracks))
 return {'maxFkError':err,'maxDegreesPerFrame':peak,'frames':len(frames),'markers':markers}
def clear_demo_sword(frames,kind,h):
 """Tilt the legacy sword about its carrying joint with a short lead and release."""
 joint='RightHand' if kind=='R15' else 'Right Arm'
 pivot=np.r_[h[joint][1],1.]
 tip=np.array([1.15,2.02,-3.6,1.])
 requests=[]
 for t,pose,path,_ in frames:
  p=pose[joint]@pivot
  q=pose[joint]@tip
  if q[1]+path[1]>=.035:continue
  vector=q[:3]-p[:3]
  length=np.linalg.norm(vector)
  if length<1e-6:continue
  angle=np.arcsin(np.clip((.035-path[1]-p[1])/length,-1,1))-np.arcsin(np.clip(vector[1]/length,-1,1))
  requests.append((t,min(math.radians(22),angle)))
 if not requests:return 0.
 peak=0.
 for t,pose,path,_ in frames:
  angle=max((value*.5*(1+math.cos(math.pi*(t-at)/.085)) for at,value in requests if abs(t-at)<.085),default=0.)
  if angle<=0:continue
  p=pose[joint]@pivot
  vector=(pose[joint]@tip-p)[:3]
  axis=np.cross(vector,[0.,1.,0.])
  if np.linalg.norm(axis)<1e-6:continue
  turn=np.eye(4)
  turn[:3,:3]=Rotation.from_rotvec(axis/np.linalg.norm(axis)*angle).as_matrix()
  pose[joint]=around(p[:3],turn)@pose[joint]
  peak=max(peak,angle)
 return math.degrees(peak)

def build(args,kind):
 from rig_profile import profile,read_bind
 links=read_bind(args.bind) if args.bind else None
 calibration=profile(links,kind) if links is not None else None
 if calibration:kind=calibration['rig']
 h,J=skeleton(kind,links)
 out=args.out/kind;out.mkdir(parents=True,exist_ok=True)
 saved=out/'MotionBind.json'
 if saved.exists() and not args.bind:
  raise ValueError('Supply the existing MotionBind.json with --bind or use a fresh folder')
 if args.bind and saved.exists() and json.loads(read(saved))!=links:
  raise ValueError('Mismatched measured bind. Use a fresh output directory.')
 if not args.design and (args.blender or args.weapon or args.blind or args.costume):
  raise ValueError("For a painted model use painted.py with a donor. --design warden selects a legacy demo.")
 if not args.design and (out/'Character.json').exists():raise ValueError("Choose an empty motion directory")
 parts=make(kind,args.design,args.quality,args.blind,args.weapon) if args.design else {}
 colors=rigkit.costume(parts,kind,json.loads(read(args.costume)) if args.costume else {})
 report={'rig':kind,'triangles':audit(parts,kind) if parts else 0,'moves':{}}
 if calibration:report['calibration']=calibration
 # A second batch keeps the other clips and events in the kit. Preserve their checks too.
 if (out/'Checks.json').is_file() and not parts:
  previous=json.loads(read(out/'Checks.json'))
  if previous['rig']!=kind:raise ValueError('Existing report belongs to a different rig')
  for prior,metrics in previous['moves'].items():
   if prior.isidentifier() and all((out/(prior+ext)).exists() for ext in ('.rbxmx','.motion.json','.events.json')):
    report['moves'][prior]=metrics
 if args.bind and args.blender:raise ValueError('Measured clips export onto the donor rig. Use default bind for generated Blender characters.')
 if args.bind:
  sole=measured_soles(kind,links)
  if not saved.exists():
   if report['moves']:raise ValueError('Existing clips have no recorded bind. Use a fresh folder.')
   save(saved,links)
 elif not parts:
  sole={s+('Foot' if kind=='R15' else ' Leg'):[[a*.46,0,z] for z in [-.45,.45]] for s,a in [('Left',-1),('Right',1)]}
 else:
  sole={n:v for n,(v,*_) in parts.items() if n.endswith(('Foot',' Leg'))}
 # Sole geometry is fixed for the entire batch. Only flight clips need ankle traces.
 sole_arrays={n:np.asarray(v) for n,v in sole.items()}
 ankle_points={n:np.r_[v[np.isclose(v[:,1],v[:,1].min())].mean(0),1] for n,v in sole_arrays.items()}
 names=args.moves.split(',')
 for name in names:
  if not name.isidentifier():raise ValueError(name)
  spec=json.loads(read(args.source)) if args.source else clip(name)
  if not args.source and getattr(args,'tier',None):
   from performances import names as lab_moves,direct
   if name in lab_moves:spec=direct(name,args.tier)
  if args.source and len(names)>1:raise ValueError('specify one name for a new clip')
  from posing import resolve
  source=spec
  spec=resolve(spec,kind,args.look)
  if args.bind:
   from posing import fitted_lengths
   spec['lengths']=fitted_lengths(links)
   spec['handHulls']={n:r['handHull'] for n,r in links.items() if 'handHull' in r}
   if kind=='R6' and spec.get('flow',{}).get('sockets') in ('auto','fitted'):
    from articulation import measure
    spec['sockets']=measure(links)
  if 'capture' in spec:
   if not args.bind:raise ValueError('Use --bind with the retained MotionBind.json')
   cap=spec['capture']
   if cap.get('links') and cap['links']!=links:raise ValueError('Capture requires the original fitted bind and soles')
   if not np.allclose(cap['bind'],[cf(J[n]) for n in h],atol=1.e-5,rtol=0):
    raise ValueError('Mismatched capture bind')
  frames=solve(spec,kind,args.style,args.look,args.fps,sole,h)
  correction=0.
  if args.weapon and not args.bind and not args.source and name in ('Dash','Tempest'):
   correction=clear_demo_sword(frames,kind,h)
  result=write_clip(out,name,kind,frames,spec,h,J,args.baked)
  save(out/(name+'.motion.json'),source)
  result['look']=args.look
  result['style']=args.style
  result['fps']=args.fps
  if correction:result['swordLiftDegrees']=correction
  floors=[];tips=[];ankles=[]
  grade=np.tan(np.radians(spec.get('steps',{}).get('slope',0)))
  for t,W,path,q in frames:
   floors.append(min(np.min(v@W[n][1,:3]+W[n][1,3]+path[1]+grade*(v@W[n][2,:3]+W[n][2,3]+path[2])) for n,v in sole_arrays.items()))
   if 'flight' in spec:
    ankles.append([((W[n]@point)[:3]+path).tolist() for n,point in ankle_points.items()])
   if args.weapon and not args.bind:
    hand='RightHand' if kind=='R15' else 'Right Arm'
    tips.append((W[hand]@np.array([1.15,2.02,-3.6,1]))[1]+path[1])
  result['minSole']=min(floors);result['minTip']=min(tips) if tips else None
  if 'capture' not in spec:result['windingDegrees']=(frames[-1][-1][:2]-frames[0][-1][:2]).tolist()
  if 'flight' in spec:
   a,b,c=spec['flight'][:3];fits=[]
   for x,y in [(a,b),(b,c)]:
    tt,yy=np.array([(t,path[1]) for t,W,path,q in frames if x<=t<=y]).T
    co=np.polyfit(tt,yy,2);fits.append(dict(gravity=-2*co[0],error=max(abs(np.polyval(co,tt)-yy))))
   result['flight']=fits
   result['plantRangeXZ']=[np.ptp(np.array(ankles)[mask][:,:,[0,2]],axis=0).max() for mask in ([f[0]<=a for f in frames],[f[0]>=c for f in frames])]
  result['review']=[]
  if not (spec.get("surface") or spec.get('steps',{}).get('rise') or spec.get('steps',{}).get('slope')):
   from contact_review import between
   result['minBetween']=float(between(frames,h,sole).min())
   if result['minBetween']<-.015:result['review'].append('floor between keys')
  if result['minSole']<-.015:result['review'].append('sole under floor')
  if tips and min(tips)<-.02:result['review'].append('weapon intersects floor')
  if max(result.get('plantRangeXZ',[0]))>.16:result['review'].append('inspect stance spread')
  from pose_check import inspect_motion
  result['poseCheck']=inspect_motion(frames,h,sole,spec)
  from body_review import review
  result['bodyReview']=review(frames,links,sole)
  result['review'].extend(result['poseCheck']['flags'])
  result['mechanics']=mechanics.inspect(frames,h,sole,spec,getattr(args,'tier',None) or spec.get('tier','standard'))
  report['moves'][name]=result
  if name==names[0] and not args.bind and parts:
   atlas(out/'Palette.png',colors)
   data=dict(kind=kind,design=args.design,h=h,parts=parts,markers=spec['markers'],fps=args.fps,seconds=[f[0] for f in frames],frames=[{n:cf(T(*path)@W[n]) for n in h} for _,W,path,q in frames])
   save(out/'Character.json',data)
   if args.blender:subprocess.run([args.blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',str(Path(__file__).with_name('blend.py')),'--',str(out.resolve())],check=True)
 rigkit.package(out)
 save(out/'Checks.json',report);print(kind,report['triangles'],len(names),[(n,r['review']) for n,r in report['moves'].items() if r['review']])
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--rig',choices=['auto','R6','R15','both'],default='auto')
 p.add_argument('--costume');p.add_argument('--design',choices=['warden'],help='explicit legacy palette fixture only');p.add_argument('--moves',default='Tempest');p.add_argument('--source');p.add_argument('--bind')
 p.add_argument('--fps',type=int,choices=[30,60,120],default=None);p.add_argument('--blender')
 p.add_argument('--tier',choices=mechanics.TIERS)
 p.add_argument('--quality',choices=['high','medium','low','mobile','classic'],default='high')
 p.add_argument('--style',choices=STYLES,default='martial');p.add_argument('--look',choices=LOOKS,default='anime')
 for f in ('blind','weapon','baked'):p.add_argument('--'+f,action='store_true')
 args=p.parse_args()
 args.fps=args.fps or mechanics.plan(args.tier or 'standard')['fps']
 if args.rig=='auto' and not args.bind:args.rig='both'
 if args.bind and args.rig=='both':p.error('one measured skeleton at a time')
 for k in (['R6','R15'] if args.rig=='both' else [args.rig]):build(args,k)