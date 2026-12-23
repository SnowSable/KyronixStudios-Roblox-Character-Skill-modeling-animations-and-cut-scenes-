"""Bind-space inked clothing and hair lofts for rigid Blender actors. Use inside Blender."""
import bpy, math
from mathutils import Vector
from math import sin,cos,pi
def pigment(hexcode):
    name='Cel '+hexcode
    m=bpy.data.materials.get(name)
    if m:return m
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    c=[((x/255+.055)/1.055)**2.4 for x in bytes.fromhex(hexcode)]+[1.]
    m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=c
    m.diffuse_color=c
    m.use_backface_culling=True
    return m

def loft(name,joint,rings,colors,shade,ink=.009,inkcolor='260f28'):
    arm=next(a for a in bpy.context.scene.objects if a.type=='ARMATURE')
    if joint not in arm.data.bones:raise ValueError(joint)
    n=len(rings[0]);v=[Vector(p) for r in rings for p in r]
    if n<3 or len(rings)<2 or any(len(r)!=n for r in rings):raise ValueError(name)
    fs=[];ids=[]
    for i in range(len(rings)-1):
        for j in range(n):
            a=i*n+j;b=i*n+(j+1)%n
            fs.append((a,b,b+n,a+n));ids.append(shade(i,j))
    fs.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    ids.extend([ids[0],ids[-1]])
    def mesh(label,vs,faces,cols,indices,hull):
        m=bpy.data.meshes.new(label);m.from_pydata(vs,[],faces);m.update()
        ob=bpy.data.objects.new(label,m);bpy.context.scene.collection.objects.link(ob)
        ob['joint']=joint
        if hull:ob['inkHull']=True
        for c in cols:m.materials.append(pigment(c))
        for p,k in zip(m.polygons,indices):
            p.material_index=k;p.use_smooth=True
        ob.parent=arm;ob.vertex_groups.new(name=joint).add(list(range(len(vs))),1.,'REPLACE')
        ob.modifiers.new('Skin','ARMATURE').object=arm
        return ob
    ob=mesh(name,v,fs,colors,ids,False)
    if ink:
        mesh('Ink '+name,[a.co+a.normal*ink for a in ob.data.vertices],[tuple(reversed(f)) for f in fs],[inkcolor],[0]*len(fs),True)
    return ob

def strand(name,joint,points,widths,colors,scheme,flat=.68,ink=.009,axis=(0,-1,0),steps=10):
    """Cubic Bezier centerline with parallel-transported cross sections."""
    a,b,c,d=map(Vector,points);rings=[];guide=Vector(axis)
    for i in range(steps+1):
        t=i/steps;u=1-t;p=u**3*a+3*t*u*u*b+3*t*t*u*c+t**3*d
        T=(u*u*(b-a)+2*u*t*(c-b)+t*t*(d-c)).normalized()
        X=guide.cross(T)
        if X.length<1e-6:X=T.orthogonal()
        X.normalize();guide=T.cross(X).normalized()
        w=sum(x*y for x,y in zip(widths,[u**3,3*t*u*u,3*t*t*u,t**3]))
        rings.append([p+w*(X*cos(j*2*pi/len(scheme))+flat*guide*sin(j*2*pi/len(scheme))) for j in range(len(scheme))])
    return loft(name,joint,rings,colors,lambda i,j:scheme[j],ink,'6b3217' if joint=='Head' else '210d2b')

def garment(name,joint,rows,colors,steps=32,exponent=.58,ink=.01):
    rings=[]
    for z,x,y,w,d,tilt,fold,col in rows:
        def at(a):
            r=lambda t: math.copysign(abs(t)**exponent,t)
            return (x+w*r(sin(a)),y-d*r(cos(a)),z+tilt*sin(a)+fold*(.55-cos(a*2)))
        rings.append([at(j*2*pi/steps) for j in range(steps)])
    return loft(name,joint,rings,colors,lambda i,j:rows[i][-1],ink)


