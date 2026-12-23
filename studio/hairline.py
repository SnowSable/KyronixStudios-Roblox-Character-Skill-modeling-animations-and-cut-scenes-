"""Measure contact on a full fringe in the exported actor's rest pose."""
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def measure(objects, plan):
    by_name={o.name:o for o in objects}
    def surface(name):
        o=by_name[name]
        vs=[o.matrix_world @ v.co for v in o.data.vertices]
        return vs,BVHTree.FromPolygons(vs,[tuple(p.vertices) for p in o.data.polygons])
    vertices,head=surface('Head')
    _,hair=surface('Hair')
    bounds=[(min(a),max(a)) for a in zip(*vertices)]
    c=Vector([(a+b)/2 for a,b in bounds])
    r=Vector([(b-a)/2 for a,b in bounds])
    rows=[]
    targets=[]
    for x,target,_ in plan['landmarks']:
        intended=c+Vector((r.x*x,-r.y*6,r.z*target))
        point=head.ray_cast(intended,(0,1,0))[0]
        if point is None:raise ValueError('Target misses the forehead at '+str(x))
        targets.append(list(point))
        contact=None
        band=None
        # Probe the *skin* independently from the foremost dangling locks.
        for i in range(401):
            z=i/400
            origin=c+Vector((r.x*x,-r.y*6,r.z*z))
            skin=head.ray_cast(origin,(0,1,0))[0]
            if skin is None:continue
            if contact is None:
                closest,_,_,distance=hair.find_nearest(skin)
                if closest is None or distance>r.z*.005:continue
                contact=z
            outer=hair.ray_cast(origin,(0,1,0))[0]
            if outer is not None and skin.y-outer.y>=plan['depth']*r.y:
                band=round(z-contact,4)
                break
        rows.append(dict(x=x,contact=contact,band=band))
    result=dict(samples=rows,intersections=len(head.overlap(hair)),
                reference=dict(center=list(c),half=list(r),landmarks=targets,depth=plan['depth'],
                               fringe=plan.get('fringe',[]),plane=plan.get('fringePlane',0)))
    if 'fringe' in plan:
        # A dangling bang can have a good scalp contact and the wrong visible end.
        # Measure the first visible hair from the chin upwards, in head half-heights.
        result['fringe']=[]
        for x,_,_ in plan['fringe']:
            edge=None
            for j in range(-360,481):
                z=j/400
                origin=c+Vector((r.x*x,-r.y*6,r.z*z))
                point=hair.ray_cast(origin,(0,1,0))[0]
                if point is None or point.y>=c.y-r.y*plan.get('fringePlane',0):continue
                skin=head.ray_cast(origin,(0,1,0))[0]
                if skin is not None and point.y>=skin.y:continue
                edge=z
                break
            result['fringe'].append(dict(x=x,edge=edge))
    return result