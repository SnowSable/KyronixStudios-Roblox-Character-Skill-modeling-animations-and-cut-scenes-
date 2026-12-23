"""Optional contact passes on top of sampled FK. Use local bind space or a world target after travel."""
import numpy as np
from scipy.spatial.transform import Rotation
def swing(a,b):
 a=a/np.linalg.norm(a);b=b/np.linalg.norm(b)
 u=np.cross(a,b);c=np.clip(a@b,-1,1)
 if c<-.999999:raise ValueError('ambiguous 180 degree swing, adjust pole or prepose')
 m=np.array([[0,-u[2],u[1]],[u[2],0,-u[0]],[-u[1],u[0],0]])
 return np.eye(3)+m+m@m/(1+c)
def prepare(targets,end):
 from posing import vector
 result=[]
 for src in targets:
  item=dict(src)
  if item['side'] not in ('Right','Left') or item['limb'] not in ('arm','leg'):raise ValueError('Unknown limb')
  if item.get('space','local') not in ('local','world') or (item.get('follow') and item.get('space')=='world'):raise ValueError('Ambiguous target space')
  if item.get('poleFollow') and (not item.get('follow') or not ('pole' in item or 'poleKeys' in item)):
   raise ValueError('A body-relative pole needs a follow joint and a pole')
  item['_curves']={k:vector(item[k+'Keys'],end) for k in ('target','orientation','pole') if k+'Keys' in item}
  result.append(item)
 return result

def sample(src,t,W,path):
 spec=dict(src)
 for key,curve in src.get('_curves',{}).items():spec[key]=curve(t)
 target=np.array(spec['target'],float)
 if spec.get('follow'):target=(W[spec['follow']]@np.r_[target,1])[:3]
 if spec.get('poleFollow'):spec['pole']=(W[spec['follow']]@np.r_[spec['pole'],1])[:3]
 if spec.get('space')=='world':
  target-=path
  if 'pole' in spec:spec['pole']=np.asarray(spec['pole'])-path
 spec['target']=target
 return spec

def constrain(W,h,t,targets,solver,path=np.zeros(3)):
 for spec in targets:
  start,end=spec['span']
  if not start<=t<=end:continue
  blend=spec.get('fade',.05);w=min(1,(t-start)/blend,(end-t)/blend) if blend else 1
  s=spec['side'];arm=spec['limb']=='arm';limb='Arm' if arm else 'Leg'
  spec=sample(spec,t,W,path)
  target=spec['target']
  w=w*w*(3-2*w)
  if 'Torso' in h:
   n=s+' '+limb;p=np.array(h[n][1])
   pivot=(W[n]@np.r_[p,1])[:3]
   endpt=(W[n]@np.r_[spec['tip'],1])[:3]
   v=(1-w)*(endpt-pivot)+w*(target-pivot)
   if np.linalg.norm(v)<1e-6:raise ValueError('degenerate R6 aim')
   W[n][:3,:3]=swing(endpt-pivot,v)@W[n][:3,:3];W[n][:3,3]=pivot-W[n][:3,:3]@p
   continue
  names=[s+'Upper'+limb,s+'Lower'+limb,s+('Hand' if arm else 'Foot')]
  p,j,e=[np.array(h[n][1]) for n in names]
  a,b,c=[(W[n]@np.r_[v,1])[:3] for n,v in zip(names,[p,j,e])]
  if not w:continue
  if 'tip' in spec:
   contact=Rotation.from_euler('xyz',spec['orientation'],degrees=True).as_matrix() if 'orientation' in spec else W[names[-1]][:3,:3]
   target=target-contact@(np.array(spec['tip'])-e)
  mid,tip=solver(a,target,np.asarray(spec['pole'],float),np.linalg.norm(j-p),np.linalg.norm(e-j))
  u,l,f=names;parent=a
  for name,old,new,pivot,delta in [(u,b-a,mid-a,p,j-p),(l,c-b,tip-mid,j,e-j)]:
   change=Rotation.from_matrix(swing(old,new)).as_rotvec()
   R=Rotation.from_rotvec(change*w).as_matrix()@W[name][:3,:3]
   W[name][:3,:3]=R;W[name][:3,3]=parent-R@pivot;parent=parent+R@delta
  if 'orientation' in spec:
   base=W[f][:3,:3];r=Rotation.from_euler('xyz',spec['orientation'],degrees=True).as_matrix()
   W[f][:3,:3]=base@Rotation.from_rotvec(w*Rotation.from_matrix(base.T@r).as_rotvec()).as_matrix()
  W[f][:3,3]=parent-W[f][:3,:3]@e
