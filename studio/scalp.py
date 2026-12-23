"""Check visibility of a construction cap on actual reimported geometry using orthographic ray grids."""
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from math import radians,sin,cos
from array import array
def coverage(mesh,caps,N=112):
 names={o.name for o in mesh}
 if not set(caps)<=names:raise ValueError('Declared scalp mesh missing')
 vs=[];fs=[];marked=[];base=[]
 for o in mesh:
  if o.name in caps:base.extend(o.matrix_world @ v.co for v in o.data.vertices)
  offset=len(vs);vs.extend(o.matrix_world @ v.co for v in o.data.vertices)
  for f in o.data.polygons:
   fs.append(tuple(offset+i for i in f.vertices));marked.append(o.name in caps)
 tree=BVHTree.FromPolygons(vs,fs)
 center=sum(base,Vector())/len(base);R=max((v-center).length for v in base)*1.04
 rows=[]
 for a,e in [(0,0),(45,15),(90,0),(135,30),(180,0),(225,30),(270,0),(315,15),(0,90),(180,52),(0,52)]:
  t=radians(a);el=radians(e);normal=Vector((sin(t)*cos(el),-cos(t)*cos(el),sin(el)))
  right=Vector((cos(t),sin(t),0));up=normal.cross(right)
  mask=set()
  for y in range(N):
   pos=center+normal*(R*3)+up*(R*((y+.5)*2/N-1))
   for x in range(N):
    hit=tree.ray_cast(pos+right*(R*((x+.5)*2/N-1)),-normal)[2]
    if hit is not None and marked[hit]:mask.add((x,y))
  count=len(mask);peak=0
  while mask:
   pending=[mask.pop()];size=0
   while pending:
    x,y=pending.pop();size+=1
    for n in [(x-1,y),(x+1,y),(x,y+1),(x,y-1)]:
     if n in mask:mask.remove(n);pending.append(n)
   peak=max(peak,size)
  rows.append(dict(azimuth=a,elevation=e,visible=count,largest=peak))
 return dict(grid=N,views=rows,maxPatch=max(r['largest'] for r in rows),maxVisible=max(r['visible'] for r in rows))
