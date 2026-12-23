"""Render only the current part and its measured supports in an isolated Blender process."""
import bpy,math,sys
from mathutils import Vector
from parts import identity,digest,save,output
from outline import cull_in_cycles

def show(root,art,objects,ink_mat,gpu):
    spec=art['pieceView'];key=spec['id'];out=output(root,key)
    sketch='--sketch' in sys.argv
    if sketch or '--measure' in sys.argv:out=out/'Preview'
    out.mkdir(parents=True,exist_ok=True)
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=5
    sc.cycles.max_bounces=2
    sc.cycles.filter_width=1.2
    sc.cycles.use_denoising=True
    if gpu:
        prefs=bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type='OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices:d.use=d.type=='OPTIX'
        if any(d.use for d in prefs.devices):sc.cycles.device='GPU'
    sc.view_settings.view_transform='Standard'
    sc.world=bpy.data.worlds.new('Studio');sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.31,.34,.43,1);bg.inputs[1].default_value=.7
    x,z,scale=spec['frame']
    center=Vector((x,0,z))
    for pos,power,size in [((-3,-4,5),342,5),((3,-5,2),210,4),((-3,4,5),279,5),((3,5,2),166,4)]:
        bpy.ops.object.light_add(type='AREA',location=center+Vector(pos))
        l=bpy.context.object;l.data.energy=power;l.data.shape='DISK';l.data.size=size
        l.rotation_euler=(center-l.location).to_track_quat('-Z','Y').to_euler()
    if ink_mat:cull_in_cycles(ink_mat)
    bpy.ops.object.camera_add()
    cam=sc.camera=bpy.context.object;cam.data.type='ORTHO';cam.data.ortho_scale=scale
    sc.render.resolution_x=840;sc.render.resolution_y=660;sc.render.resolution_percentage=100
    result={}
    more={}
    if spec.get('contours'):
        from parts import load
        from hair_fit import compare
        from flow_check import audit
        from hairline import measure
        targets=load(root/'Source'/'Contours.json')
        hair=next(o for o in objects if o.name==spec['hairSurface'])
        was=hair.name
        hair.name='Hair'
        if spec.get('atlas') and not sketch and '--measure' not in sys.argv:
            from parts import check_bake
            from atlas_check import mesh_report
            check_bake(root,spec)
        check=audit(objects,art.get('hairline'))
        if art.get('hairline'):check['hairline']=measure(objects,art['hairline'])
        from hair_fit import visibility
        check['visibility']=visibility(objects,spec.get('visible',[]))
        check['views']=compare(objects,targets,['Hair']+spec.get('extraSilhouette',[]),True)
        if spec.get('atlas') and not sketch and '--measure' not in sys.argv:
            check['atlas']=mesh_report(hair)
        save(out/'FitCheck.json',check)
        hair.name=was
        if '--measure' in sys.argv:
            print({k:v['iou'] for k,v in check['views'].items()})
            raise SystemExit(0)
        from hair_fit import quality
        if not sketch:more=dict(measured=digest(out/'FitCheck.json'),differences=quality(check,targets,art))
    
    def draw(name,angle,up):
        a=math.radians(angle)
        cam.location=center+Vector((math.sin(a),-math.cos(a),up)).normalized()*15
        cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
        path=out/(name+'.png')
        sc.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        result[name]=digest(path)
    if spec.get('turn'):
        cam.data.ortho_scale=scale*1.37
    if sketch:
        sc.cycles.samples=3
        draw('Front',0,0);draw('Back',180,0)
        draw('Profile',90,0)
        return
    draw('Front',0,0);draw('Back',180,0);draw('Angle',spec.get('angle',-44),.08)
    if spec.get("turn"):
        draw('Profile',90,0)
        draw('Reverse',-90,0)
        draw('BackAngle',136,0)
        draw('High',0,1000)
        draw('OtherAngle',-42,0)
        draw('ReverseBack',-135,0)
        if 'hairline' in art:
            prev=center;z1,s1=art['hairline']['frame']
            center=Vector((0,0,z1));cam.data.ortho_scale=s1
            draw('Roots',0,0);draw('RootsSide',-38,-.105)
            center=prev;cam.data.ortho_scale=scale*1.37
    alone=set(spec['objects'])
    if spec.get('after'):
        for o in objects:o.hide_render=o.name not in alone and o.name.removeprefix('Ink ') not in alone
        draw('Alone',spec.get('isolate',18),.085)
    clay=bpy.data.materials.new('Matte clay')
    clay.use_nodes=True
    bsdf=clay.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value=(.33,.29,.26,1)
    bsdf.inputs['Roughness'].default_value=.95
    for lamp in sc.objects:
        if lamp.type=='LIGHT':
            lamp.data.energy*=1.45 if lamp.location.x<0 else .38
    sc.world.node_tree.nodes.get('Background').inputs[1].default_value=.22
    for o in objects:
        o.hide_render=bool(o.get('inkHull') or o.name in [a['name'] for a in art.get('strokes',[])])
        o.data.materials.clear();o.data.materials.append(clay)
    draw('Clay',spec.get('clay',25),.09)
    draw('RearClay',151,.04)
    save(out/'Look.json',dict(input=identity(root,key),views=result,state='inspect',note='',**more))