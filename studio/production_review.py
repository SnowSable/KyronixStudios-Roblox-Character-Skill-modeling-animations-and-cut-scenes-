"""Background Blender review for an inked character or a baked multi-actor take."""
import sys,json,argparse,math,bpy
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from flow_check import audit
def crown(guides,ink_map=None):
    objects=bpy.context.scene.objects
    hair=objects.get('Continuous sweep') or objects.get('Hair')
    if hair is None:raise ValueError('Fit and fuse the full sweep before paint')
    original=hair.name
    try:
        hair.name='Hair'
        report=audit([objects['Head'],hair])
    finally:hair.name=original
    issues=[]
    if len(report['components'])!=1 or any(report.get(k) for k in ['badEdges','badVertices','degenerate','selfIntersections']):
        issues.append('repair connectivity or folds')
    if report['zones']['crown']['exposed']:issues.append('check exposed crown')
    extra=[o.name for o in objects if o.get('joint')=='Head' and o!=hair and not o.get('inkHull') and any(k in o.name.lower() for k in ('crown','sweep','lock','hair','fringe','tuft'))]
    if extra:issues.append('confirm separate moving accents '+str(extra))
    if ink_map:
        from comic_hair import validate
        from hashlib import sha256
        layer=hair.data.uv_layers.active
        if not layer:issues.append('missing flow UV')
        else:
            try:report['uvSpan']=validate([tuple(v.uv) for v in layer.data])
            except ValueError as exc:issues.append(str(exc))
        expected=sha256(ink_map.read_bytes()).hexdigest()
        mats={hair.data.materials[p.material_index] for p in hair.data.polygons if p.material_index<len(hair.data.materials)}
        def linked(node,visited):
            if not node or node in visited:return False
            visited.add(node)
            if node.type=='TEX_IMAGE' and node.image and node.image.packed_file:
                return sha256(node.image.packed_file.data).hexdigest()==expected
            return any(linked(link.from_node,visited) for pin in node.inputs for link in pin.links)
        if not mats or not all(m and m.node_tree and any(linked(n,set()) for n in m.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output) for m in mats):
            issues.append('verify packed ramp and material output')
        report['expectedRamp']=expected
    if guides:
        stats=[]
        for g in json.loads(guides.read_text(encoding='utf-8-sig')):
            if not g.get('ring'):continue
            n=g['ring'];v=g['vertices']
            start=sum(map(Vector,v[:n]),Vector())/n;end=sum(map(Vector,v[-n:]),Vector())/n
            stats.append([start.z,end.z,(end-start).length,math.atan2(end.y,end.x)])
        for z,top,L,a in stats:
            group=[k for k in stats if abs(k[0]-z)<.035 and abs(k[1]-top)<.045 and abs(k[2]-L)<.06]
            if len(group)>=5:
                issues.append('review repeated spike row');break
        report['guides']=len(stats)
    report.update(review=issues,manual=['front with and without fringe','both low temples','profiles','rear and nape','overhead','ink at thumbnail and close range'])
    return report

def sweep(pairs,steps):
    sc=bpy.context.scene
    result={a+' <> '+b:[] for a,b in pairs}
    for frame in steps:
        sc.frame_set(int(frame),subframe=frame-int(frame))
        dg=bpy.context.evaluated_depsgraph_get()
        memo={}
        def geometry(label):
            if label not in memo:
                o=sc.objects[label].evaluated_get(dg)
                m=o.to_mesh()
                try:
                    points=[o.matrix_world @ v.co for v in m.vertices]
                    memo[label]=BVHTree.FromPolygons(points,[tuple(f.vertices) for f in m.polygons])
                finally:o.to_mesh_clear()
            return memo[label]
        for a,b in pairs:
            overlaps=geometry(a).overlap(geometry(b))
            if overlaps:result[a+' <> '+b].append([frame,len(overlaps)])
    return dict(frames=steps,trianglePairs=result,interpretation='Surface intersections only. Inspect seams, intended contacts and complete enclosure separately.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=Path);p.add_argument('--guides',type=Path);p.add_argument('--pairs',type=Path)
    p.add_argument('--ink-map',type=Path)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not bpy.app.background:raise ValueError('Use background Blender')
    if args.pairs:
        conf=json.loads(args.pairs.read_text(encoding='utf-8-sig'))
        result=sweep(conf['pairs'],conf['frames'])
    else:result=crown(args.guides,args.ink_map)
    with args.report.open('x',encoding='utf8') as f:json.dump(result,f,indent=1)
    print('Review',result.get('review',{}))

