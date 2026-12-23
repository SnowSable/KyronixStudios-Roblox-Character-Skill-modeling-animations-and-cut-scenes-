"""Rigid secondary motion about a knot. Keep all original body bones."""
def install(rig,objects,items):
    from mathutils import Vector
    from math import isfinite
    if not items:return
    by={o.name:o for o in objects}
    for name,s in items.items():
        pivot=Vector(s['pivot'])
        bone=s['driver']
        sign=s['direction']
        arm=rig.data.bones[bone]
        if sign not in (1,-1) or not all(map(isfinite,pivot)) or (arm.matrix_local.to_3x3()@Vector((1,0,0))).x<.99:
            raise ValueError('Check the accessory pivot and local X axis for '+name)
        for obj in (by[name],by.get('Ink '+name)):
            if obj is None:continue
            if arm.parent.name!=obj.get('joint'):raise ValueError('Bind the tie to the parent of the moving joint')
            obj.shape_key_add(name='Basis')
            turn=obj.shape_key_add(name='Lift')
            tuck=obj.shape_key_add(name='Return')
            for i,v in enumerate(obj.data.vertices):
                r=v.co-pivot
                turn.data[i].co=v.co+Vector((0,sign*r.z,-sign*r.y))
                tuck.data[i].co=v.co-Vector((0,r.y,r.z))
            for key,fn in [(turn,'sin'),(tuck,'1-cos')]:
                key.slider_max=2
                drv=key.driver_add('value').driver
                var=drv.variables.new();var.type='TRANSFORMS';var.name='bend'
                dest=var.targets[0];dest.id=rig;dest.bone_target=bone;dest.transform_type='ROT_X'
                dest.transform_space='LOCAL_SPACE';dest.rotation_mode='XYZ'
                a=str(-sign)+'*bend'
                drv.expression=fn+'(min(2.6,max(0,1.15*('+a+')+.45*max(0,('+a+')-1))))'
