"""Background Blender, one working armature and one shared, embedded palette."""
from pathlib import Path
import bpy,sys,json,math
from mathutils import Matrix,Vector
assert bpy.app.background
root=Path(sys.argv[-1]);data=json.loads((root/'Character.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.render.fps=data['fps'];sc.frame_end=1+round(data['seconds'][-1]*data['fps']) if 'seconds' in data else len(data['frames'])
bpy.context.preferences.filepaths.save_version=0
B=Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1)))
def point(p):return B@Vector(p)
def matrix(c):
 m=Matrix((c[3:6],c[6:9],c[9:12])).to_4x4();m.translation=Vector(c[:3])
 return B@m@B.inverted()
arm=bpy.data.armatures.new(data['kind']);ob=bpy.data.objects.new('Character',arm)
sc.collection.objects.link(ob);bpy.context.view_layer.objects.active=ob;ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for n,(parent,pivot) in data['h'].items():
 b=arm.edit_bones.new(n);b.head=point(pivot);b.tail=b.head+Vector((0,0,.39))
 if parent in arm.edit_bones:b.parent=arm.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
material=bpy.data.materials.new('Ink and silk');material.use_nodes=True
nt=material.node_tree;tex=nt.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(root/'Palette.png'));tex.image.pack();tex.image.filepath='//Palette.png'
bs=nt.nodes.get('Principled BSDF');nt.links.new(tex.outputs[0],bs.inputs['Base Color']);bs.inputs['Roughness'].default_value=.68
meshes=[]
for n,(v,f,c) in data['parts'].items():
 mesh=bpy.data.meshes.new(n);mesh.from_pydata([point(p) for p in v],[],f);mesh.update()
 assert not mesh.validate()
 part=bpy.data.objects.new(n+' Mesh',mesh);sc.collection.objects.link(part);meshes.append(part)
 part.parent=ob;part.data.materials.append(material)
 part.vertex_groups.new(name=n).add(list(range(len(v))),1.,'REPLACE')
 part.modifiers.new('Bind','ARMATURE').object=ob
 uv=mesh.uv_layers.new(name='Palette')
 for poly,col in zip(mesh.polygons,c):
  poly.use_smooth=True
  for j,(u,v0) in zip(poly.loop_indices,[(.18,.18),(.82,.18),(.5,.82)]):uv.data[j].uv=((col%8+u)/8,1-(col//8+v0)/8)
def export(name,anim):
 bpy.ops.object.select_all(action='DESELECT')
 for o in meshes+[ob]:o.select_set(True)
 bpy.ops.export_scene.gltf(filepath=str(root/name),export_format='GLB',use_selection=True,export_animations=anim,export_yup=True,export_force_sampling=True,export_animation_mode='SCENE')
export('Bind.glb',False)
# A separate set of named rigid pieces for the Studio assembly utility.
for obj in meshes:
 obj.modifiers.clear();obj.parent=None;obj.name=obj.data.name
ob.select_set(False)
bpy.ops.export_scene.gltf(filepath=str(root/'Pieces.glb'),export_format='GLB',use_selection=True,export_animations=False,export_skins=False)
for obj in meshes:
 obj.parent=ob;obj.modifiers.new('Bind','ARMATURE').object=ob;obj.name=obj.data.name+' Mesh'
rest={b.name:b.matrix_local.copy() for b in arm.bones}
last={}
for i,frame in enumerate(data['frames'],1):
 world={n:matrix(c)@rest[n] for n,c in frame.items()}
 for n,(parent,_) in data['h'].items():
  bone=ob.pose.bones[n];base=rest[n]
  if parent in world:base=world[parent]@rest[parent].inverted()@base
  m=base.inverted()@world[n];q=m.to_quaternion()
  if n in last and q.dot(last[n])<0:q.negate()
  last[n]=q.copy();bone.rotation_mode='QUATERNION';bone.rotation_quaternion=q;bone.location=m.translation
  for channel in ['location','rotation_quaternion']:bone.keyframe_insert(data_path=channel,frame=(1+data['seconds'][i-1]*data['fps'] if 'seconds' in data else i))
for label,t in data['markers'].items():sc.timeline_markers.new(label,frame=1+round(t*sc.render.fps))
for i in (1,len(data['frames'])//2+1,len(data['frames'])):
 key=1+data['seconds'][i-1]*data['fps'] if 'seconds' in data else i
 sc.frame_set(math.floor(key),subframe=key-math.floor(key))
 for n,c in data['frames'][i-1].items():
  expected=matrix(c)@rest[n];actual=ob.pose.bones[n].matrix
  assert max(abs(x) for row in actual-expected for x in row)<.0001,n
sc.frame_set(1);export('Motion.glb',True)
bpy.ops.object.select_all(action='DESELECT');ob.select_set(True)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Character.blend'),compress=True)
for path in ['Bind.glb','Motion.glb','Pieces.glb']:
 bpy.ops.wm.read_factory_settings(use_empty=True)
 bpy.ops.import_scene.gltf(filepath=str(root/path))
 objs=[o for o in bpy.context.scene.objects if o.type=='MESH' and not (o.name=='Icosphere' and not o.data.materials)]
 print('inspect',[(o.name,len(o.data.uv_layers),len(o.data.materials),o.hide_render) for o in objs])
 assert len(objs)==len(data['h']) and all(o.data.uv_layers and o.data.materials for o in objs)
 assert sum(len(o.data.polygons) for o in objs)==sum(len(f) for v,f,c in data['parts'].values())
 if path!='Pieces.glb':assert all(o.vertex_groups for o in objs)
 if path=='Motion.glb':assert len(bpy.data.actions)>0
 print('Round trip',path,len(objs))
