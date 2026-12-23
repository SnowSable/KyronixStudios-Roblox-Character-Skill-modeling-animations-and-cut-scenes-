"""Small mesh constructors for fitted Roblox actors. Coordinates are in the caller's design space."""
from math import sin,cos,pi
import numpy as np
from scipy.interpolate import PchipInterpolator

def profiles(controls,subdivisions=1):
    """Smoothly interpolate section dimensions along the first column, retaining every knot."""
    a=np.asarray(controls,dtype=float)
    if len(a)<2 or subdivisions<1 or np.any(np.diff(a[:,0])<=0):raise ValueError("Check profile order")
    steps=np.unique(np.r_[np.concatenate([np.linspace(lo,hi,subdivisions+1) for lo,hi in zip(a[:-1,0],a[1:,0])]),a[:,0]])
    return np.column_stack((steps,PchipInterpolator(a[:,0],a[:,1:],axis=0)(steps)))

def quarter(u,power):
    """Nearly uniform face sampling on a soft rectangular loop. Four quarters meet at rounded corners."""
    k=.5**(1./power)
    q=(2*u-1)*k
    return q,max(0,1-abs(q)**power)**(1/power)
def cross(section,u,power):
    a,b=quarter(u,power)
    return [(a,b),(b,-a),(-a,-b),(-b,a)][section%4]

def loft(rows,sides,point,panel,cap=None):
    """Every row generates a closed loop. A callback selects a panel name and continuous corner UVs."""
    if isinstance(sides,int):sides=[sides]*4
    n=sum(sides)
    verts=[];faces=[];tex=[];panels=[]
    for row in rows:
        for j,m in enumerate(sides):
            for i in range(m):
                verts.append(point(row,j,i/m))
    def put(face,key,uv):
        faces.append(face);panels.append(key);tex.append(uv)
    for h in range(len(rows)-1):
        offset=0
        for j,m in enumerate(sides):
            for i in range(m):
                a=h*n+offset+i;b=h*n+(offset+i+1)%n
                face=[a,b,b+n,a+n]
                info=[(idx,uv,rows[idx//n]) for idx,uv in zip(face,(i/m,(i+1)/m,(i+1)/m,i/m))]
                key,coords=panel(j,[(verts[idx],u,row) for idx,u,row in info])
                put(face,key,coords)
            offset+=m
    for end in [0,1]:
        start=(len(rows)-1)*n*end
        face=list(range(start,start+n))
        if end==0:face.reverse()
        key,coords=cap(end,[verts[i] for i in face]) if cap else ('bottom' if end else 'top',[[.5,.5]]*n)
        put(face,key,coords)
    return dict(vertices=verts,faces=faces,uv=tex,panels=panels)

def quilt(verts,faces,loops,lining,inside=(.5,.5),rim=(.5,.5)):
    """Close a cloth surface around all exposed borders, including holes. The caller supplies the lining."""
    n=len(verts)
    if not n or len(lining)!=n or len(loops)!=len(faces):raise ValueError('Missing lining')
    edges={}
    for f in faces:
        for i,j in zip(f,f[1:]+f[:1]):
            key=tuple(sorted((i,j)))
            edges.setdefault(key,[]).append((i,j))
    if max(map(len,edges.values()))>2:raise ValueError('Overlapping fabric faces')
    out=faces+[[v+n for v in reversed(f)] for f in faces]
    uv=loops+[([inside]*len(f) if inside is not None else coord[::-1]) for f,coord in zip(faces,loops)]
    for uses in edges.values():
        if len(uses)==1:
            i,j=uses[0];out.append([j,i,i+n,j+n]);uv.append([rim]*4)
    return dict(vertices=verts+lining,faces=out,uv=uv)

def ribbon(rows,strips,point,texture,skip=None,inside=None,rim=(.5,.5)):
    """Build a lined, rippled ribbon through any list of cross-sections. Return outside/inside pairs from point."""
    verts=[];liner=[];faces=[];uv=[]
    for row in rows:
        for i in range(strips+1):
            a,b=point(row,i/strips)
            verts.append(a);liner.append(b)
    span=strips+1
    for j in range(len(rows)-1):
        for i in range(strips):
            if skip and skip(j,i):continue
            k=j*span+i
            f=[k,k+1,k+1+span,k+span]
            faces.append(f)
            uv.append([texture(rows[l//span],(l%span)/strips,verts[l]) for l in f])
    used=sorted(set(i for face in faces for i in face))
    remap={old:i for i,old in enumerate(used)}
    return quilt([verts[i] for i in used],[[remap[i] for i in f] for f in faces],uv,[liner[i] for i in used],inside,rim)

def tube(path,radii,sides=10):
    """Parallel transport around a smooth open cord. End radii stay positive."""
    nodes=np.asarray(path,float)
    dirs=np.gradient(nodes,axis=0)
    normal=np.array([0.,0.,1.])
    v=[];fs=[];uv=[]
    for c,r,d in zip(nodes,radii,dirs):
        if not r>0 or np.linalg.norm(d)<1e-8:raise ValueError('Bad cord radius or tangent')
        d=d/np.linalg.norm(d)
        if abs(normal @ d)>.99:normal=np.eye(3)[np.argmin(abs(d))]
        normal=normal-d*(normal @ d)
        normal/=np.linalg.norm(normal)
        side=np.cross(d,normal)
        for i in range(sides):
            a=2*pi*i/sides
            v.append(list(c+r*(cos(a)*normal+sin(a)*side)))
    for j in range(len(nodes)-1):
        for i in range(sides):
            x=j*sides+i;y=j*sides+(i+1)%sides
            fs.append([x,y,y+sides,x+sides])
            uv.append([[l/sides,z/(len(nodes)-1)] for l,z in [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]])
    fs.extend([list(range(sides))[::-1],list(range(len(v)-sides,len(v)))])
    uv.extend([[[.45,.5]]*sides]*2)
    return dict(vertices=v,faces=fs,uv=uv)
