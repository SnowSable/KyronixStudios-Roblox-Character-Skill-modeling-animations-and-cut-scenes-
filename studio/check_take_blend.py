"""Reopen the saved scene in background Blender and check it against the pre-bake poses."""
import sys,bpy,math,json
from pathlib import Path
from mathutils import Matrix,Vector
assert bpy.app.background
data=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text(encoding='utf8'))
sc=bpy.context.scene
C=Matrix(((-1,0,0,0),(0,0,1,0),(0,1,0,0),(0,0,0,1)))
def cf(c):
    t=Matrix((c[3:6],c[6:9],c[9:12])).to_4x4();t.translation=Vector(c[:3]);return t
def diff(a,b):return max(abs(v) for row in (a-b) for v in row)
def seek(t):
    frame=1+t*sc.render.fps
    sc.frame_set(math.floor(frame),subframe=frame-math.floor(frame))
report={}
for label,spec in data['cast'].items():
    arm=bpy.data.objects[label]
    B=arm.matrix_world.inverted()@C
    rows=spec['keys']
    error=0.
    selected=rows
    for row in selected:
        seek(row[0])
        for name,values in zip(spec['bones'],row[1:]):
            bone=arm.pose.bones[name]
            target=B@cf(values)@B.inverted()@bone.bone.matrix_local
            error=max(error,diff(bone.matrix,target))
    report[label]={'checked':len(selected)*len(spec['bones']),'maxMatrixError':error}
    assert error<.002,(label,error)
rows=data['stage']['samples']
keys=set(range(len(rows)))
cuts=[i for i in range(1,len(rows)) if rows[i-1][1]!=rows[i][1]]
for i in cuts:keys.update([i-1,i])
angle=viewError=propError=0.
for i in keys:
    row=rows[i];seek(row[0])
    viewError=max(viewError,diff(sc.camera.matrix_world,C@cf(row[3])))
    angle=max(angle,abs(math.degrees(2*math.atan(12/sc.camera.data.lens))-row[2]))
    for name,p in zip(data['stage']['props'],row[4:]):
        propError=max(propError,diff(bpy.data.objects[name].matrix_world,C@cf(p)))
for i in cuts:
    seek((rows[i][0]+rows[i-1][0])*.5)
    assert diff(sc.camera.matrix_world,C@cf(rows[i-1][3]))<.002,'Cut blended'
assert max(angle,viewError,propError)<.002,(angle,viewError,propError)
assert len(sc.timeline_markers)==len(cuts)+1
assert not bpy.data.libraries
assert not any(i.source=='FILE' and i.users and not i.packed_file for i in bpy.data.images)
assert all(a.packed_file for a in bpy.data.sounds)
report.update(views=len(keys),cameraError=viewError,propError=propError,verticalFovError=angle,
             hardCuts=len(cuts),packedAudio=len(bpy.data.sounds),packedImages=sum(bool(i.packed_file) for i in bpy.data.images))
print('Edit checks',json.dumps(report))
if len(sys.argv)>sys.argv.index('--')+2:
    Path(sys.argv[sys.argv.index('--')+2]).write_text(json.dumps(report,indent=2),encoding='utf8')
