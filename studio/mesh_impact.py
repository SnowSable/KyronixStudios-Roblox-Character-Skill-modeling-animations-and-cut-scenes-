"""Check dressed contact surfaces in a baked take. Run in background Blender.

blender -b Shot.blend --python-exit-code 1 -P mesh_impact.py -- Take/Direction.json Take/Surface.json
Frame offsets use scene samples, cue times use the direction document's own rate.
Distances are sampled vertex-to-triangle estimates in scene units. Overlap counts
are intersecting triangle pairs. Neither test certifies containment or collisions
on parts outside the declared pair. No meshes or pose data are changed.
"""
import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


AIR={'miss','dodge','feint'}


def references(doc):
    rows = []
    skipped = []
    for c in doc.get('contacts', []):
        src, dst = c['from'], c['target']
        if not all('actor' in p and 'joint' in p for p in (src,dst)):
            skipped.append(c.get('name', str(c['frame'])))
            continue
        rows.append(dict(frame=c['frame'], name=c.get('name', str(c['frame'])),
                         kind=c.get('kind','hit'), source=src, target=dst))
    for e in doc.get('performance',{}).get('events',[]):
        source,target=e['actor'],e['target']
        hand='RightHand' if doc['cast'][source]=='R15' else 'Right Arm'
        chest='UpperTorso' if doc['cast'][target]=='R15' else 'Torso'
        kind=e.get('kind','body')
        matched=[r for r in rows if r['frame']==e['frame'] and
                 r['source']['actor']==source and r['target']['actor']==target and
                 r['source']['joint']==e.get('joint',r['source']['joint']) and
                 r['target']['joint']==e.get('targetJoint',r['target']['joint'])]
        if matched:
            for r in matched:
                r['kind']=e.get('kind',r['kind'])
                r['recovery']=e.get('recovery')
            continue
        src=dict(actor=source,joint=e.get('joint',hand))
        dst=dict(actor=target,joint=e.get('targetJoint','Head' if kind=='head' else chest))
        rows.append(dict(frame=e['frame'], name=e.get('name',f"{kind.title()}{e['frame']}"),
                         kind=kind, source=src, target=dst, recovery=e.get('recovery')))
    return sorted(rows,key=lambda c:c['frame']), skipped


def key(ref):
    return ref['actor'],ref['joint']


def index_meshes(scene, refs):
    groups = {ref:[] for ref in refs}
    for obj in scene.objects:
        if obj.type!='MESH' or obj.hide_render or obj.get('inkHull') or not obj.get('joint'):
            continue
        actor = obj.name.partition(' / ')[0]
        pair = (actor,obj['joint'])
        if pair in groups:
            groups[pair].append(obj)
    absent = [k for k,v in groups.items() if not v]
    if absent:
        raise ValueError(f'No visible dressed meshes for {absent}')
    return groups


def geometry(parts, graph):
    pts, tris = [], []
    offset = 0
    for obj in parts:
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.data
        if not mesh.polygons:
            continue
        xyz = np.empty((len(mesh.vertices),3),dtype=np.float32)
        mesh.vertices.foreach_get('co',xyz.ravel())
        matrix = np.asarray(evaluated.matrix_world)
        pts.append(xyz@matrix[:3,:3].T+matrix[:3,3])
        mesh.calc_loop_triangles()
        tri = np.empty((len(mesh.loop_triangles),3),dtype=np.int32)
        mesh.loop_triangles.foreach_get('vertices',tri.ravel())
        tris.append(tri+offset)
        offset += len(xyz)
    if not tris:
        raise ValueError(f'No evaluated faces for {parts[0].name}')
    p = np.vstack(pts)
    f = np.vstack(tris).tolist()
    return p,f,BVHTree.FromPolygons(p.tolist(),f,all_triangles=True)


def nearest(points, other, tree, limit=math.inf):
    # Reject queries that cannot improve the current vertex-to-surface estimate.
    lo,hi = other.min(0),other.max(0)
    outside = np.maximum(np.maximum(points-hi,lo-points),0.)
    bound = np.einsum('ij,ij->i',outside,outside)
    for i in np.argsort(bound):
        if bound[i] >= limit*limit:
            break
        gap = tree.find_nearest(points[i].tolist())[3]
        if gap is not None:
            limit = min(limit,float(gap))
    return limit


def relief(p,faces,q,tree,axis_rule):
    # A correction suggestion on the line between part bounds, never a signed
    # distance claim. Concave surfaces can meet at several separate intervals.
    axis = (p.min(0)+p.max(0)-q.min(0)-q.max(0))*.5
    if axis_rule!='bounds':
        idx='xyz'.index(axis_rule)
        axis=np.eye(3)[idx]*np.sign(axis[idx])
    length = np.linalg.norm(axis)
    if length<1.e-6:
        return None
    axis /= length
    low,high = 0.,max(.01,float((q@axis).max()-(p@axis).min())+.01)
    for _ in range(9):
        mid = .5*(low+high)
        shifted = BVHTree.FromPolygons((p+mid*axis).tolist(),faces,all_triangles=True)
        if shifted.overlap(tree):
            low=mid
        else:
            high=mid
    return round(high,4)


def compare(source, target, axis_rule):
    p,faces,a = source
    q,_,b = target
    count = len(a.overlap(b))
    if count:
        row = dict(gap=0.,overlap=count)
        row['axialRelief'] = relief(p,faces,q,b,axis_rule)
        return row
    gap = nearest(q,p,a,nearest(p,q,b))
    return dict(gap=round(gap,5),overlap=0)


def check(doc,scene,args):
    fps = scene.render.fps/scene.render.fps_base
    rate = float(doc['rate'])
    if not math.isfinite(rate) or rate<=0:
        raise ValueError('Invalid direction rate')
    rows,skipped = references(doc)
    groups = index_meshes(scene,{key(c[tag]) for c in rows for tag in ('source','target')})
    work = defaultdict(list)
    for i,c in enumerate(rows):
        c['samples']=[]
        if not 0<=c['frame']<=doc['end']:
            raise ValueError(f"Out-of-range event at {c['frame']}")
        after=args.after
        if c.get('recovery') is not None:
            if not c['frame']<=c['recovery']<=doc['end']:
                raise ValueError("Miss recovery must be between the cue and the end of the take")
            after=max(after, math.ceil((c['recovery']-c['frame'])*fps/rate))
        for offset in range(-args.before,after+1):
            frame = c['frame']+offset*rate/fps
            if 0<=frame<=doc['end']:
                work[round(frame,8)].append((i,offset))
    for frame,scheduled in sorted(work.items()):
        time = scene.frame_start+frame*fps/rate
        scene.frame_set(math.floor(time),subframe=time-math.floor(time))
        graph=bpy.context.evaluated_depsgraph_get()
        cache={}
        for i,offset in scheduled:
            c=rows[i]
            keys=[key(c[tag]) for tag in ('source','target')]
            for k in keys:
                if k not in cache:cache[k]=geometry(groups[k],graph)
            row=compare(cache[keys[0]],cache[keys[1]],args.axis)
            c['samples'].append(dict(frame=frame,**row))
            if offset==0:
                c['atCue']=row
                print(c['name'],c['frame'],row,flush=True)
    review=[]
    for c in rows:
        at=c['atCue']
        nearest=min(c['samples'],key=lambda r:(r['gap'],abs(r['frame']-c['frame'])))
        c['nearestFrame']=nearest['frame']
        c['minimumGap']=nearest['gap']
        c['overlapFrames']=[r['frame'] for r in c['samples'] if r['overlap']]
        reason=None
        peak=max(c['samples'],key=lambda r:r.get('axialRelief') or 0.)
        c['peakRelief']=peak.get('axialRelief',0.)
        c['peakFrame']=peak['frame'] if c['overlapFrames'] else None
        if c['kind'] in AIR:
            if c['overlapFrames'] or nearest['gap']<args.miss_gap:reason='miss too close'
        elif at['gap']>args.gap:
            reason='late or early surface contact' if nearest['gap']<=args.gap else 'surface gap'
        elif any(r.get('axialRelief',0.) is None for r in c['samples']) or c['peakRelief']>args.overlap:
            reason='inspect intersection'
        c['review']=reason
        if reason:review.append(dict(name=c['name'],reason=reason))
    return dict(rate=rate,fps=fps,axis=args.axis,checked=len(rows),skipped=skipped,
                thresholds=dict(gap=args.gap,axialRelief=args.overlap,missGap=args.miss_gap),
                contacts=rows,review=review)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('direction',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--before',type=int,default=2)
    parser.add_argument('--after',type=int,default=4)
    parser.add_argument('--axis',choices=['bounds','x','y','z'],default='bounds',
                        help='Probe separation on the line between bounds or a Blender world axis')
    parser.add_argument('--gap',type=float,default=.14)
    parser.add_argument('--overlap',type=float,default=.24)
    parser.add_argument('--miss-gap',type=float,default=.07)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.out.suffix.lower()!='.json' or args.direction.resolve()==args.out.resolve():
        parser.error('Use a separate JSON report')
    if not all(math.isfinite(x) and x>=0 for x in (args.before,args.after,args.gap,args.overlap,args.miss_gap)):
        parser.error('Sample offsets and review thresholds must be finite and nonnegative')
    if not bpy.app.background:
        parser.error('Run this audit in background Blender')
    doc=json.loads(args.direction.read_text(encoding='utf-8-sig'))
    report=check(doc,bpy.context.scene,args)
    args.out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf8')
    print('Dressed pairs',report['checked'],'review',len(report['review']),'skipped',len(report['skipped']))

if __name__=='__main__':
    main()

