"""Analyse the GLB after reimport. Weld duplicated UV vertices on a temporary copy only."""
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from math import radians, cos, sin

def topology(mesh):
    b = bmesh.new()
    try:
        b.from_mesh(mesh)
        bmesh.ops.remove_doubles(b, verts=list(b.verts), dist=1e-6)
        sizes = []
        for v in b.verts:
            if v.tag:
                continue
            v.tag = True
            pending = [v]
            n = 0
            while pending:
                v = pending.pop()
                n += 1
                for edge in v.link_edges:
                    other = edge.other_vert(v)
                    if not other.tag:
                        other.tag = True
                        pending.append(other)
            sizes.append(n)
        from sheet_guard import collisions
        b.verts.index_update()
        fs=[tuple(v.index for v in f.verts) for f in b.faces]
        extra={}
        if fs and all(len(f)==3 for f in fs):
            extra['selfIntersections']=len(collisions([v.co for v in b.verts],fs))
            extra['euler']=len(b.verts)-len(b.edges)+len(b.faces)
        return dict(**extra,components=sorted(sizes, reverse=True),
                    triangles=sum(len(f.verts)-2 for f in b.faces),
                    badEdges=sum(not e.is_manifold or not e.is_contiguous for e in b.edges),
                    badVertices=sum(not v.is_manifold for v in b.verts),
                    degenerate=sum(f.calc_area() < 1e-12 for f in b.faces))
    finally:
        b.free()

def audit(objects,plan=None):
    lookup = {o.name:o for o in objects}
    hair, head = lookup['Hair'], lookup['Head']
    result = topology(hair.data)
    def points(o):
        return [o.matrix_world @ v.co for v in o.data.vertices]
    def tree(o):
        return BVHTree.FromPolygons(points(o), [tuple(f.vertices) for f in o.data.polygons])
    skull, style = tree(head), tree(hair)
    bounds = [(min(axis),max(axis)) for axis in zip(*points(head))]
    center = Vector([(lo+hi)/2 for lo,hi in bounds])
    half = Vector([(hi-lo)/2 for lo,hi in bounds])
    radius = max((v-center).length for v in points(hair)+points(head))*1.3
    checks = {}
    def probe(region, local, direction):
        start = center + Vector([a*b for a,b in zip(half,local)]) + direction*radius
        dh = skull.ray_cast(start,-direction)[3]
        if dh is None:
            return
        distance = style.ray_cast(start,-direction)[3]
        row = checks.setdefault(region,dict(samples=0, exposed=0, examples=[]))
        row['samples'] += 1
        if distance is None or distance <= 0 or distance >= dh:
            row['exposed'] += 1
            if len(row['examples']) < 4:
                row['examples'].append([round(x,4) for x in start-direction*dh])
    for i in range(-32,33):
        for j in range(-32,33):
            if i*i+j*j <= 32**2:
                probe('crown', (i/40,j/40,0), Vector((0,0,1)))
    brow=(plan or {}).get('browArc')
    if brow:
        if not (len(brow)>=3 and brow[0][0]==-58 and brow[-1][0]==58 and
                all(.5<=b<=.965 for a,b in brow) and
                all(q[0]<r[0] for q,r in zip(brow,brow[1:]))):
            raise ValueError('Give a continuous brow arc in degrees from -58 through +58')
    for deg in range(0,360,2):
        a = radians(deg)
        region, low = ('brow',.72) if deg < 58 or deg > 302 else (('rear',.25) if 120 <= deg <= 240 else ('sides',.53))
        high=.94
        if brow and region=='brow':
            angle=deg if deg<=180 else deg-360
            high=.995
            for (left,l),(right,h) in zip(brow,brow[1:]):
                if left<=angle<=right:
                    low=l+(h-l)*(angle-left)/(right-left)
                    break
        for i in range(21):
            probe(region,(0,0,low+(high-low)*i/20),Vector((sin(a),-cos(a),0)))
    result['zones'] = checks
    if brow:result['browArc']=brow
    return result