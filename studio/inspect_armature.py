"""Read-only Blender rest graph check. Run in background with --disable-autoexec."""
import bpy, sys, json
from pathlib import Path

def graph(art):
    root='LowerTorso' if art else 'Torso'
    chest='UpperTorso' if art else root
    edges={root:'HumanoidRootPart','Head':chest}
    if art:edges[chest]=root
    for side in ('Left','Right'):
        for limb,end,parent in [('Arm','Hand',chest),('Leg','Foot',root)]:
            if art:
                edges[side+'Upper'+limb]=parent
                edges[side+'Lower'+limb]=side+'Upper'+limb
                edges[side+end]=side+'Lower'+limb
            else:edges[side+' '+limb]=parent
    return edges

def inspect(actor,aliases):
    bones=actor.data.bones
    name=lambda b:aliases.get(b.name,b.name) if b else 'HumanoidRootPart'
    by_name={name(b):b for b in bones}
    if len(by_name)!=len(bones):raise ValueError('Duplicate body aliases')
    art='LowerTorso' in by_name
    expected=graph(art)
    if (set(graph(not art))-set(expected)) & set(by_name):raise ValueError('Mixed body graph')
    report={}
    for key,parent in expected.items():
        b=by_name.get(key)
        if not b or name(b.parent)!=parent:raise ValueError(f'Expected {parent} -> {key}')
        M=actor.matrix_world@b.matrix_local
        start=actor.matrix_world@b.head_local
        end=actor.matrix_world@b.tail_local
        if (start-end).length<1e-7 or M.to_3x3().determinant()<=0:raise ValueError('Invalid transform '+key)
        report[key]=dict(parent=parent,length=(start-end).length,worldRest=[list(r) for r in M])
    return dict(rig='R15' if art else 'R6',actor=actor.name,bones=report,
                extras=sorted(set(by_name)-set(expected)-{'HumanoidRootPart'}),space='Blender world, rest')
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    actors=[o for o in bpy.context.scene.objects if o.type=='ARMATURE' and (len(args)<2 or o.name==args[1])]
    if len(actors)!=1:raise ValueError('Specify a single armature name after the output path')
    result=inspect(actors[0],json.loads(Path(args[2]).read_text()) if len(args)>2 else {})
    Path(args[0]).write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf8')
    print('Inspected',result['actor'],result['rig'])
