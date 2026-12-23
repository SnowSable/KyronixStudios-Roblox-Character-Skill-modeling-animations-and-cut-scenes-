"""Check a packed, single-tile triangle atlas for folds and overlapping texels."""
import numpy as np

def overlapped(triangles):
    uv=np.asarray(triangles,np.float64)
    if uv.ndim!=3 or uv.shape[1:]!=(3,2) or not np.isfinite(uv).all() or uv.min()<-.00001 or uv.max()>1.00001:
        raise ValueError('Supply a single UV tile with one triangle per face')
    k=min(128,max(4,int(len(uv)**.5*.56)))
    lo=np.floor(uv.min(1)*k).astype(int)
    hi=np.floor(uv.max(1)*k).astype(int)
    cells={}
    for i,((x,y),(r,t)) in enumerate(zip(lo,hi)):
        for v in range(y,t+1):
            for u in range(x,r+1):cells.setdefault((u,v),[]).append(i)
    hits=set()
    for members in cells.values():
        if len(members)<2:continue
        if len(members)>2800:raise ValueError('Too many overlapping charts')
        x,y=np.triu_indices(len(members),1)
        a=np.asarray(members)
        ids=a[x];other=a[y]
        tri=uv[ids];two=uv[other]
        keep=((two.max(1)>tri.min(1))&(tri.max(1)>two.min(1))).all(1)
        for s,t in [(tri,two),(two,tri)]:
            d=np.roll(s,-1,1)-s
            normals=np.stack([d[:,:,1],-d[:,:,0]],2)
            a=s@normals.transpose(0,2,1);b=t@normals.transpose(0,2,1)
            gap=np.minimum(a.max(1),b.max(1))-np.maximum(a.min(1),b.min(1))
            keep&=(gap>1e-14).all(1)
        hits.update(zip(ids[keep].tolist(),other[keep].tolist()))
    return hits

def inspect(triangles,size):
    uv=np.asarray(triangles,np.float64)
    a,b=(uv[:,1:]-uv[:,:1]).transpose(1,0,2)
    area=(a[:,0]*b[:,1]-a[:,1]*b[:,0])*.5
    cross=overlapped(uv)
    return dict(occupancy=round(float(np.abs(area).sum()),6),overlaps=len(cross),inverted=int((area<0).sum()),
                smallest=round(float(np.abs(area).min())*size**2,5),zeroArea=int((np.abs(area)<1e-14).sum()))
def charts(faces,triangles):
    near=[[] for _ in faces]
    edges={}
    # GLB can split vertices on UV seams. The input to this step is the welded surface.
    for i,f in enumerate(faces.tolist()):
        for j,x in enumerate(f):
            y=f[j-1]
            q=(x,y) if x<y else (y,x)
            a,b=(j,j-1) if x<y else (j-1,j)
            if q in edges:
                u,c,d=edges.pop(q)
                if np.array_equal(triangles[i,a],triangles[u,c]) and np.array_equal(triangles[i,b],triangles[u,d]):
                    near[u].append(i);near[i].append(u)
            else:edges[q]=(i,a,b)
    ids=np.full(len(faces),-1,dtype=int)
    def grow(seeds,valid):
        from collections import deque
        todo=deque(seeds)
        while todo:
            i=todo.popleft()
            for other in near[i]:
                if ids[other]==valid:
                    ids[other]=ids[i]
                    todo.append(other)
    number=0
    for i in range(len(ids)):
        if ids[i]!=-1:continue
        ids[i]=number
        number+=1
        grow([i],-1)
    return ids,near,number
def partition(faces,triangles):
    """Split overlapping projections in face space, keeping adjacent faces together."""
    from collections import deque
    ids,links,count=charts(faces,triangles)
    conflicts=sorted(overlapped(triangles))
    # Within each folded chart grow separate regions from opposite sides of the fold.
    # Every split removes an offending pair without creating a fresh overlap.
    while conflicts:
        assigned={}
        for a,b in conflicts:
            if ids[a]!=ids[b]:raise ValueError('Packed islands overlap each other')
            u=ids[a]
            d=float(np.linalg.norm(triangles[a].mean(0)-triangles[b].mean(0)))
            if u not in assigned or d>assigned[u][0]:assigned[u]=(d,a,b)
        for u,(d,a,b) in assigned.items():
            ids[a]=count;ids[b]=count+1;count+=2
            todo=deque((a,b))
            while todo:
                i=todo.popleft()
                for j in links[i]:
                    if ids[j]==u:
                        ids[j]=ids[i];todo.append(j)
        conflicts=[(a,b) for a,b in conflicts if ids[a]==ids[b]]
    return np.unique(ids,return_inverse=True)[1].reshape(-1)

def repack(me,obj,uv,faces,triangles,size):
    """Mark actual cut edges, safely separate overlapping charts and repack once."""
    import bpy
    labels=partition(faces,triangles)
    edges={}
    seams=set()
    for i,face in enumerate(faces.tolist()):
        for j,v in enumerate(face):
            k=tuple(sorted([v,face[j-1]]))
            if k in edges and edges[k]!=labels[i]:seams.add(k)
            edges[k]=labels[i]
    for e in me.edges:e.use_seam=tuple(sorted(e.vertices)) in seams
    # Distinct offsets give each new boundary independent UV vertices, even when
    # the exact same position is shared by both sides of a pinched chart.
    off=np.c_[labels%40,labels//40]*.00027
    raw=triangles+off[:,None,:]
    uv.data.foreach_set('uv',raw.astype(np.float32).ravel())
    name=uv.name
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        done=bpy.ops.uv.pack_islands(rotate=True,rotate_method='ANY',scale=True,margin_method='ADD',margin=max(.00145,2/size),shape_method='CONVEX')
        if 'FINISHED' not in done:raise ValueError('UV packing failed')
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    result=np.array([q.uv[:] for q in me.uv_layers[name].data]).reshape(-1,3,2)
    return result

def mesh_report(obj):
    """Inspect the actual Blender mesh, including a GLB import that split vertices by UV."""
    from parts import atlas_ok
    me=obj.data
    if me.uv_layers.active is None or not all(len(p.vertices)==3 for p in me.polygons):
        raise ValueError('The baked surface must have triangulated UVs')
    tex=[n.image for m in me.materials if m and m.use_nodes for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image]
    if len(tex)!=1:raise ValueError('Expect one portable hair image')
    w,h=tex[0].size
    if w!=h or w<512:raise ValueError('Unexpected hair atlas resolution')
    uv=np.array([c.uv[:] for c in me.uv_layers.active.data]).reshape(-1,3,2)
    data=inspect(uv,w)
    atlas_ok(data)
    return dict(data,size=w)

def deformation(raw,edited,faces):
    v=np.asarray(raw,float)
    w=np.asarray(edited,float)
    f=np.asarray(faces,int)
    if v.shape!=w.shape or not np.isfinite([v,w]).all():raise ValueError('Changed rest mesh')
    def field(x):
        a,b,c=x[f].transpose(1,0,2)
        normals=np.cross(b-a,c-a)
        area=np.linalg.norm(normals,axis=1)
        if (area<=1e-12).any():raise ValueError('Collapsed triangle')
        return normals/area[:,None],area
    before,A=field(v);after,B=field(w)
    dot=np.sum(before*after,1)
    data=dict(flips=int((dot<=0).sum()),largestTurn=round(float(np.degrees(np.arccos(dot.min().clip(-1,1)))),4),
              minAreaRatio=round(float((B/A).min()),6),maxAreaRatio=round(float((B/A).max()),6))
    if data['flips']:raise ValueError('A sculpture correction turned a face through 90 degrees. Refit from the rest mesh.')
    return data
