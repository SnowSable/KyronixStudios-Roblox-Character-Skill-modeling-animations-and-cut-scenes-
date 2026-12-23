"""Inspect a closed triangular sculpt in Blender. Resolve very local decimation folds only."""
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def collisions(vs,fs):
    idx=[tuple(face) for face in fs]
    if not idx or any(len(f)!=3 for f in idx):raise ValueError('Use triangles for sculpt intersection checks')
    tree=BVHTree.FromPolygons(vs,idx,all_triangles=True)
    return [(a,b) for a,b in tree.overlap(tree) if a<b and set(idx[a]).isdisjoint(idx[b])]

def relax_pockets(mesh,rad,limit=18):
    """Unfold a few localized kinks in an otherwise closed mesh, keeping indices and volume."""
    vs=[v.co.copy() for v in mesh.vertices]
    fs=[tuple(p.vertices) for p in mesh.polygons]
    if any(len(f)!=3 for f in fs):raise ValueError('Triangulate fused hair')
    init=[p.copy() for p in vs]
    nb=[set() for p in vs]
    for a,b,c in fs:
        nb[a].update((b,c))
        nb[b].update((a,c))
        nb[c].update((a,b))
    def average(i):
        return sum((vs[k] for k in nb[i]),Vector())/len(nb[i])
    touched=set()
    for step in range(limit+1):
        bad=collisions(vs,fs)
        if not bad:break
        hit={p for a,b in bad for t in (a,b) for p in fs[t]}
        adjacent=set().union(*(nb[i] for i in hit))-hit
        touched.update(hit)
        if len(touched)>max(25,.022*len(vs)) or step==limit:
            raise ValueError('Intersecting locks. Adjust the guide bridges, voxel width or triangle budget.')
        updates={i:vs[i].lerp(average(i),.56 if i in hit else .075) for i in hit|adjacent}
        for i,pt in updates.items():
            if (pt-init[i]).length>rad:
                raise ValueError('Fold exceeds the local repair radius. Revisit the guides.')
            vs[i]=pt
    if touched:
        for v,pt in zip(mesh.vertices,vs):v.co=pt
        mesh.update()
    return dict(steps=step,affected=len(touched),maxTravel=max((v-u).length for v,u in zip(vs,init)))

def audit_folds(mesh):
    # Weld UV splits on a temporary copy before calling. Test non-neighbor pairs only.
    verts=[v.co for v in mesh.vertices]
    faces=[tuple(f.vertices) for f in mesh.polygons]
    if any(len(f)!=3 for f in faces):return {}
    pairs=collisions(verts,faces)
    return dict(selfIntersections=len(pairs),euler=len(verts)-len(mesh.edges)+len(faces))
