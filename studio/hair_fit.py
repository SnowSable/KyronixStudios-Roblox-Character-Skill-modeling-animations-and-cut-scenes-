"""Compare isolated head silhouettes in actual rest space with measured reference rows."""
from math import sin,cos,radians,isfinite
import json
def compare(objects,views,include,diagnostics=False):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    by={o.name:o for o in objects}
    verts=[];faces=[]
    for name in ['Head']+include:
        obj=by[name]
        n=len(verts)
        verts.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
        faces.extend(tuple(n+i for i in f.vertices) for f in obj.data.polygons)
        if name=='Head':
            lo=Vector([min(t) for t in zip(*verts)])
            hi=Vector([max(t) for t in zip(*verts)])
            c=(lo+hi)*.5
            r=(hi.z-lo.z)*.5
    tree=BVHTree.FromPolygons(verts,faces)
    result={}
    for spec in views:
        a=radians(spec['angle'])
        direction=Vector((sin(a),-cos(a),0))
        across=Vector((cos(a),sin(a),0))
        w,h=spec['size']
        frame=spec.get('frame','height')
        if frame not in ('height','chinWidth'):raise ValueError('Use height or chinWidth for the reference frame')
        anchor=c.copy()
        span=r
        if frame=='chinWidth':
            # When an upper bevel is extended inside the hairstyle, keep the measured chin
            # and jaw width as the fixed reference. Never register the image to the spikes.
            span=(hi.x-lo.x)*.5
            anchor.z=lo.z+span
        scale=span/spec['radius']
        cx,cy=spec['center']
        if w*h>2000000 or len(spec['rows'])!=h or min(w,h,scale)<=0:raise ValueError('Invalid contour bounds')
        ray=-direction
        org=anchor+direction*(r*15)+across*((.5-cx)*scale)
        xs=[org+across*(x*scale) for x in range(w)]
        inter=missing=excess=0
        errors=[]
        raw=[]
        for i,runs in enumerate(spec['rows']):
            if len(runs)%2 or sorted(set(runs))!=runs or any(x<0 or x>w for x in runs):raise ValueError('Invalid run')
            target=[False]*w
            for j in range(0,len(runs),2):
                l,b=runs[j:j+2];target[l:b]=[True]*(b-l)
            dv=Vector((0,0,(cy-i-.5)*scale))
            actual=[tree.ray_cast(pt+dv,ray)[0] is not None for pt in xs]
            if actual[0] or actual[-1] or (i==0 and any(actual)):raise ValueError('Model extends outside '+spec['id']+' measurement')
            raw.append([x for x in range(w+1) if (x>0 and actual[x-1]) != (x<w and actual[x])])
            count=0
            for o,t in zip(actual,target):
                if t and o:inter+=1
                elif t:missing+=1;count+=1
                elif o:excess+=1;count+=1
            errors.append([count,round((cy-i-.5)/spec['radius'],3)])
        if inter+missing<=0:raise ValueError('Empty contour')
        result[spec['id']]=dict(iou=round(inter/(inter+missing+excess),5),common=inter,missing=missing,outside=excess,worstRows=sorted(errors,reverse=True)[:4])
        row=result[spec['id']]
        def fields(grid):
            pts=[(x,y) for y,series in enumerate(grid) for start,end in zip(series[::2],series[1::2]) for x in range(start,end)]
            xx,yy=zip(*pts)
            return ([min(xx),min(yy),max(xx)+1,max(yy)+1],[round(sum(ar)/len(ar)+.5,3) for ar in [xx,yy]])
        bounds,centroid=fields(raw)
        refbounds,refcentroid=fields(spec['rows'])
        row.update(bounds=bounds,centroid=centroid,referenceBounds=refbounds,referenceCentroid=refcentroid)
        if diagnostics:row['rows']=raw
    return result

def verify(views,result):
    if len(views)<1 or len(views)!=len(result):raise ValueError('Missing view measurements')
    for v in views:
        row=result[v['id']]
        n=row['common'];m=row['missing'];o=row['outside']
        if min(n,m,o)<0 or n+m+o<=0 or round(n/(n+m+o),5)!=row['iou']:raise ValueError('Inconsistent counts')
        if not .4<=v['minIoU']<=1 or not 0<=row['iou']<=1:raise ValueError('Check the declared goal')
        if v.get('required',True) and row['iou']<v['minIoU']:raise ValueError('Refit '+v['id']+' silhouette')
    return [v['id'] for v in views if result[v['id']]['iou']<v['minIoU']]

def fringe(plan,measurement):
    if plan.get('browArc')!=measurement.get('browArc'):
        raise ValueError('Verify the declared brow arc at export')
    if 'fringe' not in plan:return
    rows=measurement['hairline'].get('fringe',[])
    targets=plan['fringe']
    if not 0<=plan.get('fringePlane',0)<=3 or len(rows)!=len(targets) or len(set(q[0] for q in targets))<3:
        raise ValueError('Choose distinct fringe positions in front of the head')
    for (x,t,e),row in zip(targets,rows):
        if not (-2<x<2 and -.9<=t<=1.2 and 0<e<=.2 and row['x']==x and row['edge'] is not None and abs(row['edge']-t)<=e):
            raise ValueError('Refit the visible fringe at '+str(x))

def visibility(objects,requests):
    """Fraction of a feature still visible after adding hair. Account for the skull itself."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    by={o.name:o for o in objects}
    def surface(name):
        o=by[name]
        vertices=[o.matrix_world @ v.co for v in o.data.vertices]
        return vertices,BVHTree.FromPolygons(vertices,[tuple(p.vertices) for p in o.data.polygons])
    _,head=surface('Head')
    _,hair=surface('Hair')
    result=[]
    for entry in requests:
        name=entry['object']
        if name in ('Head','Hair') or not 0<=entry['minimum']<=1:raise ValueError('Use a separate visible feature')
        vert,feature=surface(name)
        a=radians(entry['angle'])
        normal=Vector((sin(a),-cos(a),0))
        across=Vector((cos(a),sin(a),0))
        lo,hi=[fn(v.dot(across) for v in vert) for fn in (min,max)]
        top,bottom=[fn(v.z for v in vert) for fn in (max,min)]
        depth=max(v.dot(normal) for v in vert)+100
        if hi<=lo or top<=bottom:raise ValueError('Feature has no projected area')
        count=clear=0
        for j in range(40):
            pt=normal*depth+Vector((0,0,bottom+(j+.5)*(top-bottom)/40))
            for i in range(40):
                pos=pt+across*(lo+(i+.5)*(hi-lo)/40)
                layer=feature.ray_cast(pos,-normal)[3]
                if layer is None:continue
                skin=head.ray_cast(pos,-normal)[3]
                if skin is not None and skin<=layer:continue
                count+=1
                lock=hair.ray_cast(pos,-normal)[3]
                clear+=int(lock is None or lock>layer)
        if count<15:raise ValueError('Check the feature position before fitting hair')
        result.append(dict(object=name,angle=entry['angle'],base=count,visible=clear))
    return result

def quality(measurement,views,policy):
    config=policy.get('hairFit',{})
    requests=config.get('visible',[])
    projected=measurement.get('visibility',[])
    if len(projected)!=len(requests):raise ValueError('Check feature visibility')
    for req,val in zip(requests,projected):
        if (req['object']!=val['object'] or req['angle']!=val['angle'] or val['base']<15 or
            not 0<=req['minimum']<=val['visible']/val['base']<=1):
            raise ValueError('Hair obscures '+req['object']+' at '+str(req['angle']))
    if config.get('closed',True) and (measurement.get('euler')!=2 or 'selfIntersections' not in measurement):
        raise ValueError('Inspect the fused surface for tunnels or missing topology evidence')
    if config.get('atlas'):
        from parts import atlas_ok
        atlas_ok(measurement['atlas'])
    if measurement.get('selfIntersections',0) or len(measurement['components'])!=1 or any(measurement[k] for k in ('badEdges','badVertices','degenerate')):
        raise ValueError('Invalid hair surface')
    if set(measurement['zones'])!={'crown','sides','rear','brow'} or any(f['exposed'] or not f['samples'] for f in measurement['zones'].values()):
        raise ValueError('Scalp coverage')
    if 'hairline' in policy:
        plan=policy['hairline']
        fringe(plan,measurement)
        samples=measurement['hairline']
        if not samples['intersections'] or len(samples['samples'])!=len(plan['landmarks']):raise ValueError('Check the roots')
        for (x,t,e),row in zip(plan['landmarks'],samples['samples']):
            if row['x']!=x or row['contact'] is None or abs(row['contact']-t)>e or row['band'] is None or row['band']>plan['maxBand']:
                raise ValueError('Hairline or exposed root band at '+str(x))
    return verify(views,measurement['views'])