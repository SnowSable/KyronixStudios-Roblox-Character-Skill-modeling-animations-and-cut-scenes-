"""Proof views from the exported GLB, in isolation."""
import bpy,sys,math,json
from pathlib import Path
from mathutils import Vector,Matrix
assert bpy.app.background
args=sys.argv[sys.argv.index('--')+1:];root=Path(args[0]);out=root/'Review';out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(root/'Character.glb'))
sc=bpy.context.scene
rig,=[o for o in sc.objects if o.type=='ARMATURE']
mesh=[o for o in sc.objects if o.type=='MESH' and o.data.materials]
sys.path.insert(0,str(Path(__file__).parent))
from outline import cull_in_cycles
inks=set()
for o in mesh:
 if o.get('inkHull'):
  m=o.data.materials[0]
  assert m.use_backface_culling,'Ink material must be single sided'
  if m.name not in inks:cull_in_cycles(m);inks.add(m.name)
  o.visible_shadow=False
sc.render.engine='CYCLES';sc.cycles.samples=5;sc.cycles.use_denoising=True;sc.cycles.max_bounces=2
sc.view_settings.view_transform='Standard'
sc.world=bpy.data.worlds.new('Slate');sc.world.use_nodes=True
bg=sc.world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.16,.19,.27,1);bg.inputs[1].default_value=.63
def aim(o,pos,target):
 o.location=pos;o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
for pos,pow,size,col in [((-4,-5,8),690,5,(1,.93,.89)),((4,-4,5),340,4,(.76,.83,1)),((2,3,7),405,4,(.79,.84,1))]:
 bpy.ops.object.light_add(type='AREA');o=bpy.context.object;o.data.energy=pow*.55;o.data.shape='DISK';o.data.size=size;o.data.color=col;aim(o,pos,(0,0,3))
bpy.ops.object.camera_add();cam=sc.camera=bpy.context.object;cam.data.type='ORTHO'
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.005));floor=bpy.context.object
m=bpy.data.materials.new('Floor');m.diffuse_color=(.088,.1,.15,1);floor.data.materials.append(m)
def draw(name,a=0,z=2.84,scale=6.35,w=600,h=760,elev=.03):
 if not name.startswith('Hairline') and name not in ['Face','Face45','Face-45','Face90']:
  framing=frames.get(name,frames.get('Hair' if name.startswith('Hair') else 'Body'))
  if framing:z,scale=framing
 aim(cam,(15*math.sin(math.radians(a)),-15*math.cos(math.radians(a)),z+15*elev),(0,0,z)) if elev<100 else aim(cam,(0,-.0001,z+15),(0,0,z))
 cam.data.ortho_scale=scale;sc.render.resolution_x=w;sc.render.resolution_y=h;sc.render.resolution_percentage=100;sc.render.filepath=str(out/(name+'.png'))
 bpy.ops.render.render(write_still=True)
art=json.loads((root/'Art.json').read_text(encoding='utf8'))
frames=art.get('frames',{})
facez,facescale=frames.get('Face',[4.51,1.57])
if art.get('fitted'):
 # Keep the exposure and framing comparable on both sides of the fitted actor.
 for lamp in list(sc.objects):
  if lamp.type=='LIGHT':bpy.data.objects.remove(lamp,do_unlink=True)
 center=frames['Body'][0]
 for side in [-1,1]:
  for x,y,z,power in [(-4,6,4.4,239),(4,6,.6,181),(-1,5,-3.5,104)]:
   bpy.ops.object.light_add(type='AREA')
   lamp=bpy.context.object;lamp.data.energy=power;lamp.data.shape='DISK';lamp.data.size=6
   aim(lamp,(x,y*side,z+center),(0,0,center))
 nt=sc.world.node_tree
 path=nt.nodes.new('ShaderNodeLightPath')
 mix=nt.nodes.new('ShaderNodeMixRGB')
 mix.inputs[1].default_value=(.64,.64,.66,1)
 mix.inputs[2].default_value=(.014,.015,.019,1)
 nt.links.new(path.outputs['Is Camera Ray'],mix.inputs[0])
 nt.links.new(mix.outputs[0],bg.inputs[0])
 bg.inputs[1].default_value=.934
 sc.cycles.filter_width=1.11
 floor.hide_render=True

sections=args[1:] or ['main','turn','test','flat']
if 'optix' in sections:
 prefs=bpy.context.preferences.addons['cycles'].preferences
 prefs.compute_device_type='OPTIX'
 prefs.refresh_devices()
 for device in prefs.devices:device.use=(device.type=='OPTIX')
 if any(d.use for d in prefs.devices):sc.cycles.device='GPU'
if 'ultra' in sections:
 sc.cycles.samples=12
 sc.cycles.use_denoising=True
 sc.cycles.filter_width=1.1
 draw('Full4K',0,3.22,7.08,3072,4096,0)
 draw('Detail4K',-12,4.37,4.75,4096,4096,.018)
 sc.cycles.samples=6

if 'main' in sections:
 draw('Portrait',-9,4.51,2.62,840,800,.025);draw('Front')
 if 'hairline' in art:
  z,scale=art['hairline']['frame']
  for label,angle,el in [('Front',0,0),('Left',-38,-.125),('Right',38,-.125)]:
   draw('Hairline'+label,angle,z,scale,1200,800,el)
if 'turn' in sections:
 draw('Hero',-22,2.83,6.45,1250,1500,.08)
 for a in [-90,-42,42,90,180]:draw('Angle'+str(a),a)
 for a in [0,44,90,180]:draw('Hair'+str(a),a,4.885,2.28 if (root/'Flow.json').exists() else 1.99,560,490,.04)
 floor.hide_render=True
 draw('HairTop',0,4.87,2.18,550,550,10000)
 draw('HairRearHigh',180,4.90,2.16,550,550,1.32)
 draw('HairFrontHigh',0,4.90,2.16,550,550,1.32)
 floor.hide_render=bool(art.get('fitted'))
 draw('Distance',0,2.85,7,210,260)
 if art.get('fitted'):
  draw('TorsoFront',0,w=1120,h=820,elev=0)
  draw('TorsoRear',180,w=1120,h=820,elev=0)
  draw('TorsoSide',-65,w=980,h=820,elev=.04)
  draw('Back',180,w=1152,h=1536,elev=0)
  draw('Registered',0,w=1152,h=1536,elev=0)
  for o in mesh:o.hide_render=o.name not in rig.pose.bones
  draw('Anatomy',0,w=1152,h=900,elev=0)
  draw('AnatomyBack',180,w=1152,h=900,elev=0)
  for o in mesh:o.hide_render=False
if 'test' in sections:
 from loose import install
 install(rig,mesh,art.get('loose'))
 def rotate(n,x=0,y=0,z=0):
  b=rig.pose.bones[n];b.matrix=Matrix.Translation(b.head)@Matrix.Rotation(math.radians(x),4,'X')@Matrix.Rotation(math.radians(y),4,'Y')@Matrix.Rotation(math.radians(z),4,'Z')@Matrix.Translation(-b.head)@b.matrix
  bpy.context.view_layer.update()
 for i in range(3):
  for b in rig.pose.bones:b.matrix_basis=Matrix.Identity(4)
  bpy.context.view_layer.update()
  rotate('Head',5,0,[-55,42,18][i])
  for side,t in [('Right',-1),('Left',1)]:
   a=side+(' Arm' if 'Torso' in rig.pose.bones else 'UpperArm')
   l=side+(' Leg' if 'Torso' in rig.pose.bones else 'UpperLeg')
   rotate(a,[-122,-48,48*t][i],[-34*t,-25*t,-42*t][i])
   rotate(l,[0,40*t,(-100 if t<0 else 10)][i],-8*t)
   if 'Torso' not in rig.pose.bones:
    rotate(side+'LowerArm',-45);rotate(side+'LowerLeg',45 if i==1 else 8)
  draw(['Reach','Stride','Kick'][i],-31,3.03,7.9,630,630,.08)
 for b in rig.pose.bones:b.matrix_basis=Matrix.Identity(4)
 bpy.context.view_layer.update()
 if art.get('fitted') and (root/'Plan.json').exists():
  # Bring the usually obscured medial faces forward to inspect the actual exported arm UVs.
  for side,d in [('Left',1),('Right',-1)]:
   rotate(side+(' Arm' if 'Torso' in rig.pose.bones else 'UpperArm'),-11,-46*d,82*d)
  shoulder=rig.pose.bones['Left Arm' if 'Torso' in rig.pose.bones else 'LeftUpperArm']
  frames['InnerArms']=[shoulder.head.z-.29*shoulder.length,frames['Body'][1]*.81]
  draw('InnerArms',0,w=1728,h=1024,elev=.095)
  for side,d in [('Left',1),('Right',-1)]:
   for b in rig.pose.bones:b.matrix_basis=Matrix.Identity(4)
   bpy.context.view_layer.update()
   arm=' Arm' if 'Torso' in rig.pose.bones else 'UpperArm'
   leg=' Leg' if 'Torso' in rig.pose.bones else 'UpperLeg'
   rotate('Head',-7,7*d,39*d)
   rotate(side+arm,40,-33*d)
   rotate(('Left' if d==-1 else 'Right')+arm,-73,36*d)
   rotate(side+leg,-71,-8*d)
   if leg=='UpperLeg':rotate(side+'LowerLeg',27)
   for k,az in [('Raised',d*55),('RaisedRear',d*141)]:
    frames[k+side]=frames.get(k+side,[frames['Body'][0]*.92,frames['Body'][1]*1.17])
    draw(k+side,az,3,7.9,760,760,.025)
  for b in rig.pose.bones:b.matrix_basis=Matrix.Identity(4)
  bpy.context.view_layer.update()
if 'flat' in sections:
 floor.hide_render=True
 for o in mesh:o.hide_render=o.name not in rig.pose.bones
 draw('Face',0,facez,facescale,600,600,0)
 for a in [-45,45,90]:draw('Face'+str(a),a,facez,facescale,440,440,0)
 for m in bpy.data.materials:
  if not m.use_nodes or 'Principled BSDF' not in m.node_tree.nodes:continue
  if m.name in inks:continue
  nt=m.node_tree;inp=nt.nodes.get('Principled BSDF').inputs['Base Color'];em=nt.nodes.new('ShaderNodeEmission')
  if inp.links:nt.links.new(inp.links[0].from_socket,em.inputs[0])
  else:em.inputs[0].default_value=inp.default_value
  nt.links.new(em.outputs[0],nt.nodes.get('Material Output').inputs[0])
 draw('Paint');draw('PaintBack',180)
 for o in mesh:o.hide_render=False
 draw('Unlit')
 for o in mesh:o.data.materials.clear()
 if art.get('fitted'):mix.inputs[2].default_value=(1,1,1,1)
 sc.world.node_tree.nodes.get('Background').inputs[0].default_value=(1,1,1,1)
 black=bpy.data.materials.new('Silhouette');black.use_nodes=True;black.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(0,0,0,1);black.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=0
 for o in mesh:o.data.materials.append(black)
 draw('Silhouette',0,2.84,6.35,300,380)

if set(sections)>={'main','turn','flat','test'}:
 import hashlib
 files=[root/'Character.glb',root/'Art.json',root/'Layers.json',root/'Character.blend',root/'Export.json']+list(src for src in (root/'Source').glob('*.png'))+list(out.glob('*.png'))
 for n in ['Plan.json','Source/Contours.json','Fit.json','Scalp.json','Flow.json','Eyes.json']:
  if (root/n).is_file():files.append(root/n)
 (root/'Proof.json').write_text(json.dumps({p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files},indent=1))