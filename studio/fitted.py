"""Reference-fitted actors. Preserve semantic joint names and donor orientation."""
from math import isfinite
import json

def xyz(p):
    if len(p)!=3 or not all(isfinite(n) for n in p):
        raise ValueError('Expected three finite coordinates')
    return list(p)

def crown_profile(vertices,profile):
    """Bring the upper bevel of a cylindrical head under a high part without moving the face UVs.

    Stations are [height above center, outward multiplier] in normalized head space.
    Blend across the temples. Do not use on a head with sculpted facial features.
    """
    from math import hypot
    rows=profile['stations']
    if len(rows)<2 or not (.25<=rows[0][0]<1 and rows[0][1]==1 and rows[-1][0]==1):
        raise ValueError('Leave the expression below the hairline untouched')
    if not all(len(row)==2 and 1<=row[1]<=1.75 for row in rows) or not all(a[0]<b[0] for a,b in zip(rows,rows[1:])):
        raise ValueError('Enter increasing crown heights and bounded radii')
    spans=[(min(t),max(t)) for t in zip(*vertices)]
    (x0,y0,z0)=[(lo+hi)/2 for lo,hi in spans]
    rx,ry,rz=[(hi-lo)/2 for lo,hi in spans]
    if min(rx,ry,rz)<1e-6:raise ValueError('Flat donor head')
    lift=profile.get('lift',0.)
    if not 0<=lift<=.35:raise ValueError('Lift the upper bevel only')
    result=[]
    for x,y,z in vertices:
        height=min(1,(z-z0)/rz)
        radius=hypot((x-x0)/rx,(y-y0)/ry)
        if height>rows[0][0] and radius>1e-6 and y<y0:
            for (a,ra),(b,rb) in zip(rows,rows[1:]):
                if height<=b:
                    gain=(ra-1)+(rb-ra)*((height-a)/(b-a))
                    break
            fade=min(1,max(0,((y0-y)/(radius*ry)-.27)/.55))
            scale=1+gain*fade*fade*(3-2*fade)
            x=x0+scale*(x-x0);y=y0+scale*(y-y0)
            if abs(x-x0)>rx+1e-5 or abs(y-y0)>ry+1e-5:raise ValueError('Crown overtook the front or side of the face')
        # Continue the skin under the part. Preserve heights below the upper bevel.
        if lift and height>rows[0][0]:
            w=min(1,(height-rows[0][0])/(1-rows[0][0]))
            z+=lift*rz*w*w*(3-2*w)
        result.append((x,y,z))
    return result

def read_fit(folder, spec, parts, bones, data=None):
    if not spec.get('fitted'):
        return {},{}
    if data is None:data=json.loads((folder/'Fit.json').read_text(encoding='utf8'))
    forms=data.get('forms',{})
    if data.get('rig')!=spec['rig'] or set(data['pivots'])!=set(parts):
        raise ValueError('Supply a pivot for each original joint')
    if not set(forms).union(data.get('offsets',{}))<=set(parts):
        raise ValueError('Cannot add a joint by adjusting a part')
    for name,pivot in data['pivots'].items():
        bones[name][1]=xyz(pivot)
    for name,shift in data.get('offsets',{}).items():
        if name in forms:
            raise ValueError('Place a custom form directly in fitted rest space')
        vertices,faces=parts[name]
        xyz(shift)
        parts[name]=([[v[i]+shift[i] for i in range(3)] for v in vertices],faces)
    for name,profile in data.get('crowns',{}).items():
        if name!='Head' or name in forms:raise ValueError('Refit the top rings of custom head geometry directly')
        vs,fs=parts[name]
        parts[name]=(crown_profile(vs,profile),fs)
    for name,form in forms.items():
        faces=form['faces']
        if not faces or len(faces)!=len(form['uv']) or len(form['panels'])!=len(faces):
            raise ValueError('Supply one panel and one UV list per face on '+name)
        verts=form['vertices']
        for p in verts:xyz(p)
        for f,uv,mat in zip(faces,form['uv'],form['panels']):
            if not (len(f)==len(uv)>=3 and len(set(f))==len(f) and min(f)>=0 and max(f)<len(verts)):
                raise ValueError('Invalid index or loop count on '+name)
            if mat not in spec['paint'][name] or any(len(pt)!=2 or not all(isfinite(z) and -.00001<=z<=1.00001 for z in pt) for pt in uv):
                raise ValueError('Check panel key and UV range on '+name)
        parts[name]=(verts,faces)
    return data,forms

def fit_armature(rig,bones):
    import bpy
    from mathutils import Vector
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        inv=rig.matrix_world.inverted()
        for b in rig.data.edit_bones:
            if b.name in bones or (b.parent and b.parent.name in bones):
                b.use_connect=False
        for name,(_,p) in bones.items():
            b=rig.data.edit_bones[name]
            vector=b.tail-b.head
            b.head=inv @ Vector(p)
            b.tail=b.head+vector
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')

def roundtrip(objects,bones,fit):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    import bpy
    rig,=[o for o in bpy.context.scene.objects if o.type=='ARMATURE']
    lookup={o.name:o for o in objects}
    report={'pivots':{},'gaps':{},'relief':{}}
    for name,(parent,expected) in bones.items():
        b=rig.data.bones[name]
        measured=rig.matrix_world @ b.head_local
        if parent and (not b.parent or b.parent.name!=parent):
            raise ValueError('Changed parent of '+name)
        delta=(measured-Vector(expected)).length
        if delta>.0002:
            raise ValueError('Shifted pivot on '+name)
        report['pivots'][name]=dict(position=list(measured),parent=parent,error=delta)
    def geometry(name):
        o=lookup[name]
        return [o.matrix_world @ v.co for v in o.data.vertices],[list(p.vertices) for p in o.data.polygons]
    surfaces={}
    def tree(name):
        if name not in surfaces:
            surfaces[name]=BVHTree.FromPolygons(*geometry(name))
        return surfaces[name]
    for check in fit.get('relief',[]):
        obj,side,coords=check['part'],check['side'],check['at']
        if side not in (-1,1):raise ValueError('Use -1 for front and 1 for rear')
        values=[]
        for x,z in coords:
            h=tree(obj).ray_cast((x,side*100,z),(0,-side,0))[0]
            if h is None:raise ValueError('Missed surface '+check['name'])
            values.append(h.y*side)
        report['relief'][check['name']]=[round(x,5) for x in values]
    for name,bindings in fit.get('clothes',{}).items():
        o=lookup[name]
        if bindings['joint']!=o['joint'] or name in bones:raise ValueError('Check clothing attachment '+name)
        verts,faces=geometry(name)
        proxy=tree(bindings['support'])
        gap=min(proxy.find_nearest(v)[3] for v in verts)
        report['gaps'][name]=dict(gap=gap,joint=o['joint'],faces=len(faces))
    return report

def verify(fit,report):
    if not report or set(fit['pivots'])!=set(report['pivots']):raise ValueError('Check the fitted bind')
    for name,p in fit['pivots'].items():
        sample=report['pivots'][name]
        if not all(abs(a-b)<.0002 for a,b in zip(xyz(p),xyz(sample['position']))):raise ValueError('Stale pivot '+name)
    for name,spec in fit.get('clothes',{}).items():
        row=report['gaps'][name]
        if row['joint']!=spec['joint'] or not 0<=row['gap']<=spec['reach'] or row['faces']<4:
            raise ValueError('Check support for '+name)
    for probe in fit.get('relief',[]):
        row=report['relief'][probe['name']]
        if len(row)!=len(probe['at']) or not all(isfinite(x) for x in row) or max(row)-min(row)<probe['min']:
            raise ValueError('Flat surface at '+probe['name'])