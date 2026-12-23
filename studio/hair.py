"""Author a tapered section of hair from four hand-placed control points, in head-local axes.
Keep broad roots overlapping the fitted dome. Aim distinct tips along the surface flow."""
from math import isfinite
import numpy as np
def section(name,points,radius,normal,*,joint='Head',material='Lock',detail='medium',depth=.26,fringe=False):
 p=np.asarray(points,dtype=float)
 if p.shape!=(4,3) or not np.isfinite(p).all() or not isfinite(radius) or radius<=0:raise ValueError('invalid guide')
 def unit(v):
  length=np.linalg.norm(v)
  if length<1e-6:raise ValueError('Degenerate guide or parallel normal '+name)
  return v/length
 a,b,c,d=p
 vs=[];fs=[];uv=[]
 steps={'high':[0,1,2,3,4,5,6,7],'medium':[0,2,3,5,7],'low':[0,2,5,7],'classic':[0,3,7],'mobile':[0,3,5,7]}[detail]
 profile=[(-1,0),(-.44,.66),(.12,1),(.69,.53),(1,0),(0,-.75)]
 if detail!='high':profile.pop(3)
 if detail in ['classic','mobile','low']:profile.pop(1)
 N=len(profile)
 last=None
 def height(j):return [0,.15,.32,.51,.67,.80,.93,1][j]
 for i,step in enumerate(steps):
  t=height(step)
  pt=(1-t)**3*a+3*t*(1-t)**2*b+3*t*t*(1-t)*c+t**3*d
  tangent=unit((1-t)**2*(b-a)+2*t*(1-t)*(c-b)+t*t*(d-c))
  side=unit(np.cross(tangent,normal))
  if last is not None and np.dot(side,last)<0:side=-side
  last=side
  up=unit(np.cross(side,tangent))
  w=radius*([.46,.76,.96,1,.77,.47,.18,.006] if not fringe else [.64,.99,.93,.70,.5,.27,.117,.006])[step]
  for j,(x,h) in enumerate(profile):
   vs.append(pt+w*(side*x+up*h*depth))
   if i:
    k=i*N+j;l=i*N+(j+1)%N;fs.append([k-N,l-N,l,k])
    u=.5+x*.49;v=.5+profile[(j+1)%N][0]*.49
    y=height(steps[i-1]);uv.append([[u,y],[v,y],[v,t],[u,t]])
 fs.extend([list(range(N)),list(range(len(vs)-N,len(vs)))])
 uv.extend([[[.5,.22]]*N,[[.5,.92]]*N])
 return dict(name=name,bind=joint,material=material,vertices=np.round(vs,6).tolist(),faces=fs,uv=uv,smooth=True)
