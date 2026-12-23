"""Blender 5 background only. Append the user's fitted characters into a new editable shot sequence."""
import bpy,json,math,sys
from mathutils import Matrix,Vector
from pathlib import Path
assert bpy.app.background,'Use background Blender'
argv=sys.argv[sys.argv.index('--')+1:]
job=json.loads(Path(argv[0]).read_text(encoding='utf8'))
dest=Path(argv[1]).resolve()
if dest.suffix.lower()!='.blend' or any(Path(a['file']).resolve()==dest for a in job['cast'].values()):
    raise ValueError('Write a new .blend outside the original characters')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.name=dest.stem
sc.render.engine='CYCLES'
sc.cycles.samples=16
sc.cycles.use_denoising=True
sc.render.resolution_percentage=100
sc.render.resolution_x=1920
sc.render.resolution_y=round(1920/job['aspect'])
sc.render.fps=fps=60
sc.frame_start=1
sc.frame_end=round(job['duration']*fps)
sc.sync_mode='AUDIO_SYNC'
sc.render.film_transparent=False
sc.render.image_settings.file_format='PNG'
sc.render.filepath='//Review/frame_'
sc.view_settings.view_transform='Standard'
# The character exporter maps Blender X,Y,Z to stage -X,Z,Y.
C=Matrix(((-1,0,0,0),(0,0,1,0),(0,1,0,0),(0,0,0,1)))
def cf(c):
    t=Matrix((c[3:6],c[6:9],c[9:12])).to_4x4();t.translation=Vector(c[:3]);return t
def group(name):
    col=bpy.data.collections.new(name);sc.collection.children.link(col);return col
def put(col,name,data):
    obj=bpy.data.objects.new(name,data);col.objects.link(obj);return obj
def track(obj,matrix,frame,previous,key,channels=None):
    q=matrix.to_quaternion()
    if key in previous and previous[key].dot(q)<0:q.negate()
    previous[key]=q.copy()
    obj.rotation_mode='QUATERNION'
    obj.location=matrix.translation;obj.rotation_quaternion=q
    for path,values in [('location',matrix.translation),('rotation_quaternion',q)]:
        if channels is None or (obj.path_from_id(path),0) not in channels:
            obj.keyframe_insert(data_path=path,frame=frame,group=key)
        if channels is not None:
            for i,v in enumerate(values):
                channels.setdefault((obj.path_from_id(path),i),[]).extend([frame,v])
def populate(ob,channels):
    # Individual key insertion can merge two protected subframe events near a fast reversal.
    # Write the complete sorted array per channel in one pass.
    for layer in ob.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for c in bag.fcurves:
                    co=channels.pop((c.data_path,c.array_index))
                    pts=c.keyframe_points
                    pts.add(len(co)//2-len(pts))
                    pts.foreach_set('co',co)
    if channels:raise ValueError('Missing motion curves')
def finish(ob,name,cuts=()):
    action=ob.animation_data.action;action.name=name
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for ch in bag.fcurves:
                    for k in ch.keyframe_points:
                        k.interpolation='CONSTANT' if round(k.co.x,3) in cuts else 'LINEAR'
                    ch.update()
rigs={}
for label,spec in job['cast'].items():
    col=group(label)
    with bpy.data.libraries.load(spec['file'],link=False) as (src,out):out.objects=src.objects
    rigs_in=[o for o in out.objects if o and o.type=='ARMATURE']
    if len(rigs_in)!=1:raise ValueError('Each character needs one armature')
    arm=rigs_in[0]
    for o in out.objects:
        if o and (o==arm or (o.type=='MESH' and not o.hide_render and o.find_armature()==arm)):
            col.objects.link(o)
            o.name=label+' / '+o.name
    arm.animation_data_clear();arm.name=label;arm.data.name=label+' rig'
    arm.show_in_front=False;arm.hide_render=True
    rigs[label]=arm
    rest={b.name:b.matrix_local.copy() for b in arm.data.bones}
    if set(spec['bones'])!=set(rest):raise ValueError('The selected armature differs from the motion')
    for n,pt in zip(spec['bones'],spec['joint']):
        if (arm.matrix_world@rest[n].translation-C@Vector(pt)).length>.0001:
            raise ValueError('Mismatch at '+label+' '+n)
    previous={};channels={};B=arm.matrix_world.inverted()@C
    for row in spec['keys']:
        frame=1+fps*row[0]
        delta={n:B@cf(v)@B.inverted() for n,v in zip(spec['bones'],row[1:])}
        for n,m in delta.items():
            pb=arm.pose.bones[n]
            local=delta[pb.parent.name].inverted()@m if pb.parent else m
            track(pb,rest[n].inverted()@local@rest[n],frame,previous,n,channels)
    populate(arm,channels)
    finish(arm,label+' • performance')
    for name,sec in job['stage']['roles'][label].items():
        arm.animation_data.action.pose_markers.new(name).frame=round(1+fps*sec)
    print('Performance',label,len(spec['keys']),'keys',len(col.objects)-1,'meshes',flush=True)

def material(name,rgb,metal=0.):
    m=bpy.data.materials.new(name)
    if not m.node_tree:m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    m.diffuse_color=(*[float(v)**2.2 for v in rgb],1.)
    bs.inputs['Base Color'].default_value=m.diffuse_color
    bs.inputs['Roughness'].default_value=.43;bs.inputs['Metallic'].default_value=metal
    return m
propcol=group('Props');props=[]
for name in job['stage']['props']:
    v,f,inks,pal=job['geometry'][name]
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(v,[],f);mesh.update()
    for j,rgb in enumerate(pal):mesh.materials.append(material(name+' '+str(j+1),rgb,.33))
    for pol,i in zip(mesh.polygons,inks):pol.material_index=i
    props.append(put(propcol,name,mesh))
unit=group('Direction')
cam=put(unit,'Cut camera',bpy.data.cameras.new('Vertical field of view'))
sc.camera=cam;cam.data.sensor_fit='VERTICAL';cam.data.sensor_height=24
cam.data.clip_start=.05;cam.data.clip_end=2000
cam.data.passepartout_alpha=1.
previous={};cuts=set();last=lastframe=None
for row in job['stage']['samples']:
    frame=1+fps*row[0]
    if last is not None and last!=row[1]:cuts.add(round(lastframe,3))
    last=row[1];lastframe=frame
    track(cam,C@cf(row[3]),frame,previous,'Lens movement')
    cam.data.lens=12/math.tan(math.radians(row[2])*.5)
    cam.data.keyframe_insert(data_path='lens',frame=frame)
    for o,c in zip(props,row[4:]):track(o,C@cf(c),frame,previous,o.name)
finish(cam,'Direction • shot changes',cuts);finish(cam.data,'Direction • field of view',cuts)
for o in props:finish(o,o.name+' • grip and transfer')
for i,(sec,name) in enumerate(job['cuts'],1):
    sc.timeline_markers.new(f'{i:02}  {name}',frame=round(1+sec*fps))

world=bpy.data.worlds.new('Dusk')
if not world.node_tree:world.use_nodes=True
sc.world=world
nt=world.node_tree;bg=nt.nodes.get('Background')
coord=nt.nodes.new('ShaderNodeTexCoord');xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
fade=nt.nodes.new('ShaderNodeMath');fade.operation='MULTIPLY';fade.inputs[1].default_value=-5.
ramp=nt.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].color=(.24,.105,.64,1)
ramp.color_ramp.elements[1].color=(.003,.001,.012,1)
ramp.color_ramp.elements.new(.31).color=(.035,.018,.099,1)
for a,b in [(coord.outputs['Normal'],xyz.inputs[0]),(xyz.outputs[2],fade.inputs[0]),(fade.outputs[0],ramp.inputs[0]),(ramp.outputs[0],bg.inputs[0])]:
    nt.links.new(a,b)
floor=bpy.data.meshes.new('Horizon')
floor.from_pydata([(-850,-850,0),(850,-850,0),(850,850,0),(-850,850,0)],[],[(0,1,2,3)])
floor.materials.append(material('Lilac',(.78,.7,.89)))
plane=put(unit,'Stage',floor)
for name,loc,color,strength in [('Key',(4,3,7),(1.,.91,.85),2.3),('Back',(-3,-6,4),(.65,.55,1.),2.),('Soft front',(-1,5,2),(.97,.95,1.),1.1)]:
    o=put(unit,name,bpy.data.lights.new(name,'SUN'));o.location=loc
    o.rotation_euler=(-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    o.data.angle=.65;o.data.energy=strength;o.data.color=color
if len(argv)>2:
    sound=Path(argv[2]).resolve(strict=True)
    strip=sc.sequence_editor_create().strips.new_sound('Timing',str(sound),1,1)
    strip.sound.pack();strip.sound.filepath='//'+sound.name
for image in bpy.data.images:
    if image.source=='FILE' and image.users:
        if not image.packed_file:image.pack()
        image.filepath='//'+Path(image.filepath).name
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            v=area.spaces.active;v.overlay.show_overlays=False
            v.region_3d.view_perspective='CAMERA'
            v.shading.type='SOLID';v.shading.color_type='TEXTURE'
            v.shading.show_backface_culling=True;v.shading.light='FLAT';v.clip_end=2500
sc.frame_set(1)
for ob in sc.objects:ob.select_set(False)
bpy.context.view_layer.objects.active=next(iter(rigs.values()))
bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
print('Completed',len(cuts)+1,'shots,',sc.frame_end,'frames')
