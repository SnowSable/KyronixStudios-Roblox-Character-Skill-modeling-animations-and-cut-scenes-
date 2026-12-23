"""Fuse closed, overlapping head-bound sculpt guides before UV work, in Blender background."""
import bpy, bmesh, sys, json, argparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from flow_check import topology

def fuse(guides, voxel, limit, material, drop_collapsed=False,heal=False):
    if not bpy.app.background or not 100 <= limit <= 100000 or not voxel > 0:
        raise ValueError('Use Blender background, a positive voxel size and a valid budget')
    verts, faces = [], []
    for g in guides:
        if g['bind'] != 'Head':
            raise ValueError('Include only the static hair core and its locks')
        start = len(verts)
        verts.extend(g['vertices'])
        for face in g['faces']:
            if len(face)<3 or not all(0<=i<len(g['vertices']) for i in face):
                raise ValueError('Bad guide indices')
            faces.append([i+start for i in face])
    if not verts or max(max(a)-min(a) for a in zip(*verts))/voxel > 400:
        raise ValueError('Check guide bounds and voxel resolution')
    me = bpy.data.meshes.new('Flow blockout')
    me.from_pydata(verts, [], faces)
    me.update()
    b = bmesh.new()
    b.from_mesh(me)
    if any(not e.is_manifold for e in b.edges):
        raise ValueError('Close the guide volumes before merging')
    bmesh.ops.recalc_face_normals(b, faces=list(b.faces))
    b.to_mesh(me)
    b.free()
    o = bpy.data.objects.new('Flow blockout', me)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    me.remesh_voxel_size = voxel
    me.remesh_voxel_adaptivity = 0
    if 'FINISHED' not in bpy.ops.object.voxel_remesh():
        raise ValueError('Volume union failed')
    smooth = o.modifiers.new('Blend roots','SMOOTH')
    smooth.factor, smooth.iterations = .58, 3
    dec = o.modifiers.new('Silhouette budget','DECIMATE')
    dec.ratio = min(1, limit/max(1,sum(len(f.vertices)-2 for f in o.data.polygons)))
    dec.use_collapse_triangulate = True
    bpy.context.view_layer.update()
    m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    if drop_collapsed:
        # Tiny closed pockets can collapse to pairs of reversed triangles. Do not discard larger islands.
        b=bmesh.new()
        b.from_mesh(m)
        tiny=[]
        for seed in b.verts:
            if seed.tag:continue
            seed.tag=True
            stack=[seed]
            group=[]
            while stack:
                v=stack.pop()
                group.append(v)
                for edge in v.link_edges:
                    other=edge.other_vert(v)
                    if not other.tag:
                        other.tag=True
                        stack.append(other)
            if len(group)<=3:
                tiny.extend(group)
        if tiny:
            if len(tiny) > len(b.verts)*.01:
                raise ValueError('Excessive debris. Revise the volumes.')
            print('Discarding collapsed pocket vertices',len(tiny))
            bmesh.ops.delete(b,geom=tiny,context='VERTS')
            b.to_mesh(m)
        b.free()
    if heal:
        from sheet_guard import relax_pockets
        print('Local fold repair',relax_pockets(m,voxel*5))
    check = topology(m)
    print('Fused guide inspection',check)
    if len(check['components'])!=1 or any(check[k] for k in ('badEdges','badVertices','degenerate')):
        raise ValueError('Check disconnected roots, thin gaps or collapse damage. Change the guides or resolution.')
    if check.get('selfIntersections'):
        raise ValueError('Fused hair has non-adjacent triangle intersections. Refine the guides or try --heal for small folds.')
    return dict(name='Continuous sweep', bind='Head', material=material, smooth=True,
                vertices=[list(v.co) for v in m.vertices], faces=[list(f.vertices) for f in m.polygons])

if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('guides',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--voxel',type=float,required=True)
    parser.add_argument('--triangles',type=int,required=True)
    parser.add_argument('--color',default='#bebdd0')
    parser.add_argument('--drop-collapsed',action='store_true')
    parser.add_argument('--heal',action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not args.color.startswith('#') or len(bytes.fromhex(args.color[1:]))!=3:
        raise ValueError('Use #RRGGBB for the clay test')
    data = json.loads(args.guides.read_text(encoding='utf8'))
    layer = fuse(data,args.voxel,args.triangles,args.color,args.drop_collapsed,args.heal)
    with args.output.open('x',encoding='utf8') as f:
        json.dump(layer,f,separators=(',',':'))