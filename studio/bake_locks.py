"""Bake original painted bands from registered views into a portable hair UV atlas.

Run in a disposable background Blender. Inputs and output belong to one part.
"""
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import sys,bpy,math,json,argparse,re,os,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from parts import load,save,digest,plan,bake_inputs,ready,atlas_ok

def asset(src,name,ext='.png'):
    path=(src/(name+ext)).resolve()
    if path.parent!=src or not re.fullmatch(r'[A-Za-z0-9 _-]+',name):
        raise ValueError('Use a simple local material name')
    return path

def build(root,gpu=False,size=None):
    if not bpy.app.background:raise ValueError('Use isolated Blender')
    src=(root/'Source').resolve()
    config=load(src/'Cel.json')
    key=config['part']
    spec=plan(root)[1][key]
    ready(root,key)
    inputs=bake_inputs(root,spec) if spec.get('atlas') else {}
    delta={}
    piece=load(asset(src,config['input'],'.json'))
    hair,=[layer for layer in piece['layers'] if layer['name']==spec['hairSurface']]
    out=config['material']
    destination=asset(src,out)
    size=size or config.get('resolution',4096)
    if size not in [512,1024,2048,4096,8192] or not 1<=len(config['plates'])<=6:raise ValueError('Choose a power of two and up to six paint passes')
    if out in [hair['material']]+[s['name'] for s in config['plates']]:raise ValueError('Keep the base swatch and art separate')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;scene.render.engine='CYCLES'
    scene.cycles.samples=1;scene.cycles.use_denoising=False
    if gpu:
        prefs=bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type='OPTIX'
        prefs.refresh_devices()
        for dev in prefs.devices:dev.use=dev.type=='OPTIX'
        if any(dev.use for dev in prefs.devices):scene.cycles.device='GPU'
    me=bpy.data.meshes.new('Surface')
    me.from_pydata(hair['vertices'],[],hair['faces']);me.update()
    obj=bpy.data.objects.new('Paint study',me)
    scene.collection.objects.link(obj);obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    mat=bpy.data.materials.new('Cel')
    mat.use_nodes=True;me.materials.append(mat)
    nt=mat.node_tree
    nt.nodes.clear()
    def node(n):return nt.nodes.new('ShaderNode'+n)
    def link(a,b):nt.links.new(a,b)
    def channel(title,data):
        val=np.asarray(data,np.float32).reshape(-1,2)
        if len(val)!=len(me.loops) or not np.isfinite(val).all():raise ValueError('Invalid UVs on '+title)
        layer=me.uv_layers.new(name=title,do_init=False)
        layer.data.foreach_set('uv',val.ravel())
        return layer
    def sample(ch,name):
        uv=node('UVMap');uv.uv_map=ch.name
        tx=node('TexImage')
        tx.image=bpy.data.images.load(str(asset(src,name)))
        tx.extension='CLIP'
        link(uv.outputs['UV'],tx.inputs['Vector'])
        return tx.outputs
    base=sample(channel('Base',hair['uv']),hair['material'])
    color=base['Color']
    pts=np.array(hair['vertices'])
    faces=np.array(hair['faces'])
    if faces.ndim!=2 or faces.shape[1]!=3:raise ValueError('Use welded triangles before baking')
    if spec.get('restSurface'):
        from atlas_check import deformation
        rest=spec['restSurface']
        if rest not in inputs:raise ValueError('Declare the rest sculpt as an input')
        base_sculpt=load(src/rest)
        if base_sculpt['faces']!=hair['faces']:raise ValueError('Rebind to the current rest topology')
        delta=deformation(base_sculpt['vertices'],pts,faces)
    xyz=(pts-config['center'])*config['units']
    probe=BVHTree.FromPolygons(pts.tolist(),faces.tolist(),all_triangles=True)
    W=np.array([v.normal[:] for v in me.vertices])
    for n,s in enumerate(config['plates']):
        angle=math.radians(s['angle'])
        normal=Vector((math.sin(angle),-math.cos(angle),0.))
        across=np.array([math.cos(angle),math.sin(angle),0.])
        l,t,r,b=s['rect']
        if l>=r or t>=b:raise ValueError('Check the paint bounds')
        uv=np.c_[(xyz@across-l)/(r-l),(xyz[:,2]+b)/(b-t)]
        tex=sample(channel('Art'+str(n),uv[faces]),s['name'])
        # Facing and line of sight keep the rear plate off the bangs.
        trans=np.clip((W@np.array(normal)-s.get('lower',.05))/s.get('fade',.55),0,1)
        # Preserve the painted ridge over the actual facing surface. Prevent a side
        # streak from continuing through to a second lock on a different chart.
        if 'limit' in s:
            competing=np.abs(W@across)
            gap=W@np.array(normal)-competing
            trans*=np.clip(.5+(gap+s['limit'])/s.get('transition',.44),0,1)
        eps=1e-4/config['units']
        for i in np.flatnonzero(trans>.001):
            if probe.ray_cast(Vector(pts[i])+normal*eps,normal)[0] is not None:trans[i]=0
        if not 0<s.get('strength',1.)<=1 or np.count_nonzero(trans>.01)<5:raise ValueError('No visible area for '+s['name'])
        trans=trans*trans*(3-2*trans)*s.get('strength',1.)
        # A narrow fade at sculpt boundaries smooths the joins between directions.
        ii=faces.ravel();jj=np.roll(faces,-1,axis=1).ravel()
        for _ in range(s.get('blur',2)):
            trans=.65*trans+.35*np.bincount(ii,weights=trans[jj])/np.maximum(1,np.bincount(ii))
        ch=me.attributes.new(name='Sight'+str(n),type='FLOAT',domain='POINT')
        ch.data.foreach_set('value',np.array(trans,dtype=np.float32))
        attr=node('Attribute');attr.attribute_name=ch.name
        opacity=node('Math');opacity.operation='MULTIPLY'
        link(tex['Alpha'],opacity.inputs[0]);link(attr.outputs['Fac'],opacity.inputs[1])
        mix=node('MixRGB')
        link(opacity.outputs[0],mix.inputs[0]);link(color,mix.inputs[1]);link(tex['Color'],mix.inputs[2])
        color=mix.outputs[0]
    dest=node('OutputMaterial');em=node('Emission')
    link(color,em.inputs['Color']);link(em.outputs[0],dest.inputs['Surface'])
    chart=me.uv_layers.new(name='Cut',do_init=False)
    me.uv_layers.active_index=len(me.uv_layers)-1
    chart.active_render=True
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66),margin_method='ADD',island_margin=.006,area_weight=.45,scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    chart=me.uv_layers['Cut']
    newuv=np.array([c.uv[:] for c in chart.data]).reshape(-1,3,2)
    if not np.isfinite(newuv).all() or newuv.min()<-.001 or newuv.max()>1.001:raise ValueError('Invalid islands')
    from atlas_check import repack,inspect
    newuv=repack(me,obj,chart,faces,newuv,size)
    check=inspect(newuv.round(8),size)
    print('Final atlas',check,flush=True)
    if check['overlaps']:
        from atlas_check import overlapped
        for a,b in list(overlapped(newuv.round(8)))[:2]:print('Crowded',a,b,newuv[[a,b]])
    atlas_ok(check)
    if spec.get('atlas') and size<config.get('minimum',2048):raise ValueError('Use at least the plan resolution')
    u=newuv[:,1]-newuv[:,0];v=newuv[:,2]-newuv[:,0]
    surf=np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])/2
    print('UV occupancy and collapsed faces',surf.sum(),int((surf<1e-12).sum()))
    if surf.sum()<.20 or np.any(surf<=1e-14):raise ValueError('Inspect UV charts')
    target=node('TexImage')
    target.image=bpy.data.images.new(out,width=size,height=size,alpha=False)
    nt.nodes.active=target;target.select=True
    if 'FINISHED' not in bpy.ops.object.bake(type='EMIT',margin=max(2,size//512),margin_type='EXTEND',uv_layer='Cut'):
        raise ValueError('Bake failed')
    tex=target.image;tex.file_format='PNG'
    tex.filepath_raw=str(asset(src,out+' baking'))
    tex.save()
    pending=asset(src,out+' baking')
    if pending.stat().st_size<2500:raise ValueError('Empty bake')
    if spec.get('atlas') and inputs!=bake_inputs(root,spec):raise ValueError('Sources changed during the bake')
    pending.replace(destination)
    hair['uv']=np.clip(newuv,0,1).round(8).tolist()
    hair['material']=out
    piece.setdefault('textureMinimum',{})[out]=config.get('minimum',2048)
    save(root/'Parts'/(key+'.json'),piece)
    save(root/'Stages'/key/'Bake.json',dict(inputs=inputs,size=size,atlas=check,deformation=delta,
         output=digest(destination),part=digest(root/'Parts'/(key+'.json'))))
    print('Baked',out,size,digest(destination))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('project',type=Path)
    ap.add_argument('--optix',action='store_true')
    ap.add_argument('--size',type=int)
    o=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    build(o.project.resolve(),o.optix,o.size)