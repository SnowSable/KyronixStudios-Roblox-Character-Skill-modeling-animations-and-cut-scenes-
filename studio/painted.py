"""Blender background painted actor builder. Art.json and Layers.json are data, never executable scripts."""
import bpy,sys,json,math,os,hashlib,bmesh
from math import pi,sin,cos,atan2
from mathutils import Matrix,Vector
from pathlib import Path
assert bpy.app.background
root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
src=root/'Source'
sys.path.insert(0,str(Path(__file__).parent))
from parts import merge,assemble
args=sys.argv[sys.argv.index('--')+1:]
partial='--piece' in args
if partial:
 spec,planned,items=merge(root,args[args.index('--piece')+1])
else:
 spec=json.loads((root/'Art.json').read_text('utf8'))
 if spec.get('partReviews'):assemble(root,check=True)
 planned=None
 items=json.loads((root/'Layers.json').read_text('utf8'))
kind=spec['rig']
from turnaround import project as sheet_project
turnaround_stamp=sheet_project(root,spec)
quality=spec['quality']
assert kind in ['R6','R15'] and quality in ['high','medium','low','classic','mobile']
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
mats={}
def material(name):
 if name in mats:return mats[name]
 m=bpy.data.materials.new(name);mats[name]=m;m.use_nodes=True
 node=m.node_tree.nodes.get('Principled BSDF')
 node.inputs['Roughness'].default_value=.82
 node.inputs['Specular IOR Level'].default_value=.13
 if name.startswith('#'):
  m.diffuse_color=tuple((q/255)**2.2 for q in bytes.fromhex(name[1:]))+(1,)
  node.inputs['Base Color'].default_value=m.diffuse_color
 else:
  path=src/(name+'.png')
  assert path.resolve().parent==src and path.is_file(),name
  tx=m.node_tree.nodes.new('ShaderNodeTexImage')
  tx.image=bpy.data.images.load(str(path));tx.image.pack();tx.image.filepath='//Source/'+path.name;tx.location=(-320,150);tx.extension='EXTEND'
  m.node_tree.links.new(tx.outputs['Color'],node.inputs['Base Color'])
 return m
sys.path.insert(0,str(Path(__file__).parent))
from sheet_uv import project
objects=[]
def make(name,bind,vs,fs,tex,uv=None,smooth=True):
 mesh=bpy.data.meshes.new(name);mesh.from_pydata(vs,[],fs);mesh.update()
 o=bpy.data.objects.new(name,mesh);sc.collection.objects.link(o)
 o['joint']=bind;objects.append(o)
 if uv:
  ch=mesh.uv_layers.new(name='Artwork')
  for f,coords in zip(mesh.polygons,uv):
   for i,t in zip(f.loop_indices,coords):ch.data[i].uv=t
 mesh.materials.append(material(tex))
 bm=bmesh.new();bm.from_mesh(mesh)
 if name==bind:bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00001)
 bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
 for f in mesh.polygons:f.use_smooth=smooth
 return o
def bounds(vs):
 return [(min(a),max(a)) for a in zip(*vs)]
def paint(n,vs,fs,info):
 o=make(n,n,vs,fs,info['front'],smooth=n=='Head')
 me=o.data;uv=me.uv_layers.new(name='Paint')
 box=bounds(vs)
 # Fit the upper rings after face registration. Keep the expression anchored to the chin.
 lift=fit.get("crowns",{}).get(n,{}).get("lift",0.)
 if lift:
  low,high=box[2]
  box[2]=(low,low+(high-low)/(1+lift*.5))
 for f in me.polygons:
  axis=max(range(3),key=lambda i:abs(f.normal[i]))
  side=['right' if f.normal.x>0 else 'left','back' if f.normal.y>0 else 'front','top' if f.normal.z>0 else 'bottom'][axis]
  if axis==2:side='top' if f.center.z>sum(box[2])*.5 else 'bottom'
  panels=spec.get('sheetUV',{}).get(n,{})
  if n=='Head' and 'frontCenter' in panels.get('front',{}):
   side='front' if f.center.y < sum(box[1])/2 else 'back'
  panel=panels.get(side)
  mat=material(info.get(side,info['front']))
  if me.materials.find(mat.name)<0:me.materials.append(mat)
  f.material_index=me.materials.find(mat.name)
  coords=[]
  for idx in f.loop_indices:
   v=me.vertices[me.loops[idx].vertex_index].co
   x,y,z=[(q-a)/(b-a) for q,(a,b) in zip(v,box)]
   if lift:z=min(1.,max(0.,z))
   if n=='Head':u=.5+atan2(x-.5,.5-y)/(2*pi)
   elif axis==0:u=y if side=='right' else 1-y
   else:u=1-x if side=='back' else x
   if axis==2 and n!='Head':z=y
   if 'mirror' in info and info['mirror']:u=1-u
   if panel:
    size=next(t.image.size[:] for t in mat.node_tree.nodes if t.type=='TEX_IMAGE')
    coords.append(project(panel,x,y,z,u,size))
   else:coords.append((u,z))
  wrap=n=='Head' and not panel and max(x for x,y in coords)-min(x for x,y in coords)>.5
  for idx,(x,y) in zip(f.loop_indices,coords):
   uv.data[idx].uv=(x+1 if wrap and x<.5 else x,y)
 return o
donor=Path(sys.argv[sys.argv.index('--')+2])
assert donor.is_file(), 'Supply the verified donor GLB'
if spec.get('donor') and hashlib.sha256(donor.read_bytes()).hexdigest()!=spec['donor']:
 raise ValueError('Donor file has changed since the fit was measured')
bpy.ops.import_scene.gltf(filepath=str(donor))
old=list(sc.objects)
parts={}
bones={}
if spec['layout']=='vault-r6':
 assert kind=='R6'
 for o in old:
  if o.type!='MESH' or not o.vertex_groups:continue
  per=[o.vertex_groups[max(v.groups,key=lambda g:g.weight).group].name.split('_')[0] for v in o.data.vertices]
  for n in set(per):
   ix=[i for i,g in enumerate(per) if g==n]
   remap={i:j for j,i in enumerate(ix)}
   vs=[]
   for i in ix:
    x,y,z=(o.matrix_world @ o.data.vertices[i].co)/.3127233684
    vs.append((x,-z,y+2))
   fs=[[remap[i] for i in p.vertices] for p in o.data.polygons if p.vertices[0] in remap]
   parts[n]=(vs,fs)
 bones={'Torso':[None,[0,0,3]],'Head':['Torso',[0,0,4]]}
 for s,x in [('Left',1),('Right',-1)]:
  bones[s+' Arm']=['Torso',[x,0,3.5]];bones[s+' Leg']=['Torso',[x*.5,0,2]]
else:
 arm,=[o for o in old if o.type=='ARMATURE']
 for o in old:
  if o.type!='MESH' or o.name not in (planned['pivots'] if partial else spec['paint']):continue
  b=arm.data.bones[o.name]
  parts[o.name]=([tuple(o.matrix_world @ v.co) for v in o.data.vertices],[list(p.vertices) for p in o.data.polygons])
  bones[o.name]=[b.parent.name if b.parent and b.parent.name in spec['paint'] else None,list(arm.matrix_world @ b.head_local)]
for o in old:
 if spec['layout']!='vault-r6' and o==arm:continue
 bpy.data.objects.remove(o,do_unlink=True)
expected={'Head','Torso','Left Arm','Right Arm','Left Leg','Right Leg'} if kind=='R6' else {'Head','UpperTorso','LowerTorso'}|{s+n for s in ['Left','Right'] for n in ['UpperArm','LowerArm','Hand','UpperLeg','LowerLeg','Foot']}
assert set(parts)==(set(planned['pivots']) if partial else set(spec['paint']))==expected,(set(parts),expected)

if spec['layout']=='vault-r6':
 for n,(vs,fs) in parts.items():
  dims=[b-a for a,b in bounds(vs)]
  assert max(abs(a-b) for a,b in zip(dims,[1.2]*3 if n=='Head' else [2 if n=='Torso' else 1,1,2]))<.02
from fitted import read_fit,fit_armature,roundtrip,verify
fit,forms=read_fit(root,spec,parts,bones,planned)
for n,(vs,fs) in parts.items():
 if partial and n not in spec.get('paint',{}):continue
 info=spec['paint'][n]
 if n not in forms:
  paint(n,vs,fs,info)
  continue
 form=forms[n]
 actor=make(n,n,vs,fs,info['front'],form['uv'])
 if len(actor.data.polygons)!=len(fs):raise ValueError('Merged faces on '+n)
 for f,key in zip(actor.data.polygons,form['panels']):
  m=material(info[key])
  if actor.data.materials.find(m.name)<0:actor.data.materials.append(m)
  f.material_index=actor.data.materials.find(m.name)
for item in items:
 if quality not in item.get('modes',[quality]):continue
 assert item['bind'] in parts
 make(item['name'],item['bind'],item['vertices'],item['faces'],item['material'],item.get('uv'),item.get('smooth',True))
if spec.get('strokes'):
 from strokes import strokes
 strokes(objects,spec['strokes'],make)
if spec.get('ink'):
 from outline import outline,cull_in_cycles
 inkMat=outline(objects,spec['ink'],make,material)
if partial:
 from piece_view import show
 show(root,spec,objects,inkMat if spec.get('ink') else None,'--optix' in args)
 print('Inspection views ready')
 raise SystemExit(0)
if spec['layout']=='vault-r6':
 arm=bpy.data.armatures.new(kind);rig=bpy.data.objects.new(kind,arm);sc.collection.objects.link(rig)
 bpy.context.view_layer.objects.active=rig;rig.select_set(True);bpy.ops.object.mode_set(mode='EDIT')
 for n,(parent,p) in bones.items():
  b=arm.edit_bones.new(n);b.head=p;b.tail=Vector(p)+Vector((0,0,.4 if n=='Head' else -.45))
 for n,(parent,p) in bones.items():
  if parent:arm.edit_bones[n].parent=arm.edit_bones[parent]
 bpy.ops.object.mode_set(mode='OBJECT')
else:
 rig=arm;arm=rig.data
 if fit:fit_armature(rig,bones)
 if set(b.name for b in arm.bones if b.name in parts)!=expected:raise ValueError("Donor bones")
for o in objects:
 o.vertex_groups.new(name=o['joint']).add(list(range(len(o.data.vertices))),1,'REPLACE')
 o.modifiers.new('Rigid attachment','ARMATURE').object=rig;o.parent=rig;o.matrix_parent_inverse=rig.matrix_world.inverted()
rig.hide_render=True;arm.display_type='STICK'
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  area.spaces.active.shading.type='MATERIAL';area.spaces.active.overlay.show_overlays=False
  reg=area.spaces.active.region_3d;h=spec.get('frames',{}).get('Body',[2.9,6.35]);reg.view_location=(0,0,h[0]);reg.view_distance=h[1]*1.38;reg.view_rotation=(Vector((0,0,3))-Vector((2,-12,5))).to_track_quat('-Z','Y');reg.view_perspective='ORTHO'
bpy.ops.object.select_all(action='DESELECT')
if spec.get('ink'):inkSource,inkSocket=cull_in_cycles(inkMat)
from loose import install
install(rig,objects,spec.get('loose'))
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Character.blend'),compress=True)
if turnaround_stamp:
 from turnaround_board import attach
 detach=attach(src/'Turnaround')
 try:
  bpy.ops.wm.save_as_mainfile(filepath=str(root/'Construction.blend'),copy=True,compress=True)
 finally:
  detach()
if spec.get('ink'):inkMat.node_tree.links.new(inkSource,inkSocket)
# Preserve editable locks in the blend file. Consolidate static hair in the game export.
sections=[o for o in objects if o.get('joint')=='Head' and o.name not in ['Head',*spec.get('cap',[])] and o.data.materials[0].name in spec.get('hairMaterials',[])]
if sections:
 objects=[o for o in objects if o not in sections]
 for o in sections:o.select_set(True)
 combined=sections[0];bpy.context.view_layer.objects.active=combined
 if len(sections)>1:bpy.ops.object.join()
 combined.name='Hair';objects.append(combined)
bpy.ops.export_scene.gltf(filepath=str(root/'Character.glb'),export_format='GLB',export_animations=False,export_morph=False,export_extras=True,export_yup=True,export_image_format='AUTO')
def fingerprint(obs):
 return {o.name:[sum(len(f.vertices)-2 for f in o.data.polygons),[tuple(round(v,3) for v in ab) for ab in bounds([o.matrix_world @ v.co for v in o.data.vertices])],sorted(m.name for m in o.data.materials)] for o in obs}
before=fingerprint(objects)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(root/'Character.glb'))
after=[o for o in bpy.context.scene.objects if o.type=='MESH']
after=[o for o in after if not(o.name=='Icosphere' and not o.data.materials and not o.vertex_groups)]
assert before==fingerprint(after),'round trip mesh or materials changed'
for o in after:
 assert len(o.vertex_groups) and o['joint'] in o.vertex_groups and o['joint'] in parts
 assert all(any(g.weight>.999 and o.vertex_groups[g.group].name==o['joint'] for g in v.groups) for v in o.data.vertices)
 if any(not m.name.startswith('#') for m in o.data.materials):
  assert len(o.data.uv_layers) and all(math.isfinite(c) for l in o.data.uv_layers.active.data for c in l.uv)
  assert all(any(t.type=='TEX_IMAGE' and t.image and t.image.size[0] for t in m.node_tree.nodes) for m in o.data.materials if not m.name.startswith('#'))
palms={}
for side in ('Left','Right'):
 n=side+(' Arm' if kind=='R6' else 'Hand')
 hand,=[o for o in after if o.name==n]
 low=min((hand.matrix_world @ v.co).z for v in hand.data.vertices)
 planes=[f for f in hand.data.polygons if all((hand.matrix_world @ hand.data.vertices[i].co).z<low+.002 for i in f.vertices)]
 if not planes:raise ValueError('Mark a horizontal palm end in rest space for '+n)
 actual={hand.data.materials[f.material_index].name for f in planes}
 if actual!={spec['palms'][n]}:raise ValueError(f'Palm material mismatch on {n} {actual}')
 palms[n]=actual.pop()
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
fitted_report=None
if fit:
 fitted_report=roundtrip(after,bones,fit)
 verify(fit,fitted_report)
(root/'Export.json').write_text(json.dumps(dict(fitted=fitted_report,turnaround=turnaround_stamp,rig=kind,quality=quality,palms=palms,donor=digest(donor),glb=digest(root/'Character.glb'),parts=before,triangles=sum(o[0] for o in before.values()),bind=bones),indent=1))
if spec.get('hairStyle')=='continuous':
 sys.path.insert(0,str(Path(__file__).parent))
 from flow_check import audit
 if spec.get('cap') or len(sections)!=1 or not spec.get('hairMaterials'):
  raise ValueError('Continuous hair requires a single fitted surface without a separate cap')
 report=audit(after,spec.get('hairline'))
 if 'hairline' in spec:
  from hairline import measure
  report['hairline']=measure(after,spec['hairline'])
 if spec.get('hairFit'):
  from hair_fit import compare,quality as check_fit
  views=json.loads((root/'Source'/'Contours.json').read_text(encoding='utf8'))
  report['views']=compare(after,views,['Hair',*spec['hairFit']['extras']],True)
  if spec['hairFit'].get('atlas'):
   from atlas_check import mesh_report
   report['atlas']=mesh_report(next(o for o in after if o.name=='Hair'))
  from hair_fit import visibility
  report['visibility']=visibility(after,spec['hairFit'].get('visible',[]))
  report['differences']=check_fit(report,views,spec)
  print('Registered head overlap', {k:v['iou'] for k,v in report['views'].items()})
 report['glb']=digest(root/'Character.glb')
 (root/'Flow.json').write_text(json.dumps(report,indent=1))
 print('Flow',{k:v for k,v in report.items() if k!='views'})
if spec.get('cap'):
 sys.path.insert(0,str(Path(__file__).parent))
 from scalp import coverage
 result=coverage(after,spec['cap'])
 result['glb']=digest(root/'Character.glb')
 (root/'Scalp.json').write_text(json.dumps(result,indent=1))
 print('Cap',result['maxPatch'],result['maxVisible'])