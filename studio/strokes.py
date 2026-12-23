"""Conform tapered strokes to a front, rear or side projection on a fitted mesh."""
from mathutils.bvhtree import BVHTree
from mathutils import Vector

def strokes(objects, spec, make):
    for group in spec:
        surface=next(o for o in objects if o.name==group['target'])
        tree=BVHTree.FromPolygons([v.co for v in surface.data.vertices],[tuple(f.vertices) for f in surface.data.polygons])
        normal=Vector(group['towardViewer']).normalized()
        up=Vector((0,0,1))
        right=up.cross(normal).normalized()
        if abs(normal.z)>.001 or right.length<.99:raise ValueError('Choose a horizontal direction')
        origin=Vector(group['center'])
        scale=group['unitsPerPixel']
        vs=[];fs=[]
        for curve in group['paths']:
            width,*points=curve
            a,b,c=[Vector(p) for p in points]
            runs=[];run=[]
            samples=group.get('samples',32)
            if not 8<=samples<=200:raise ValueError('Check stroke resolution')
            for j in range(samples+1):
                t=j/samples
                p=(1-t)**2*a+2*t*(1-t)*b+t*t*c
                vel=((1-t)*(b-a)+t*(c-b)).normalized()
                side=Vector((-vel.y,vel.x))*width*(.06+3.76*t*(1-t))/2
                row=[]
                for pt in [p-side,p+side]:
                    pos=origin+(right*pt.x-up*pt.y)*scale+normal*8
                    hit,n,idx,d=tree.ray_cast(pos,-normal)
                    if hit is None or n.dot(normal)<group.get('normalDot',.11):break
                    row.append(hit+normal*.0042)
                if len(row)!=2 or (row[0]-row[1]).length>.09:
                    if run:runs.append(run)
                    run=[]
                    continue
                if run and max((x-y).length for x,y in zip(run[-1],row))>group.get('stepLimit',.102):
                    runs.append(run);run=[]
                run.append(row)
            if run:runs.append(run)
            for fragment in runs:
                if len(fragment)<group.get('minRun',2):continue
                for i,(l,r) in enumerate(fragment):
                    k=len(vs);mid=(l+r)/2
                    fade=min(1,(i+.32)/3,(len(fragment)-i-.68)/3)
                    vs.extend([mid+(p-mid)*fade for p in [l,r]])
                    if i:fs.append([k-2,k-1,k+1,k])
        if not fs:raise ValueError('Stroke misses its surface')
        make(group['name'],surface['joint'],vs,fs,group['color'])
