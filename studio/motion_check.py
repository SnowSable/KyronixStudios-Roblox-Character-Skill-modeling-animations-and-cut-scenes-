"""Validate generated motion folders without loading any Roblox scripts."""
import json
import math
from xml.etree import ElementTree as ET

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

FIELDS = "X Y Z R00 R01 R02 R10 R11 R12 R20 R21 R22".split()

def verify_pose_tree(frame, parents, label):
    """Walk each pose once. A detached limb still needs its joint and full pose weight."""
    seen = set()
    pending = [(frame, None)]
    while pending:
        node, parent = pending.pop()
        for pose in node:
            if pose.tag != 'Item' or pose.get('class') != 'Pose':
                continue
            props = pose.find('Properties')
            if props is None:
                raise ValueError(label+' missing pose properties')
            joint = props.findtext('string')
            if (not joint or joint in seen or
                    (parent is None and joint != 'HumanoidRootPart') or
                    (parent is not None and parents.get(joint) != parent)):
                raise ValueError(label+' broken joint hierarchy at '+str(joint))
            seen.add(joint)
            pending.append((pose, joint))
            weight = props.find('float')
            if weight is None or weight.get('name') != 'Weight' or float(weight.text) != int(parent is not None):
                raise ValueError(label+' invalid pose weight at '+joint)
            fields = props.find('CoordinateFrame')
            if fields is None or fields.get('name') != 'CFrame' or [x.tag for x in fields] != FIELDS:
                raise ValueError(label+' CFrame fields at '+joint)
            values = [float(x.text) for x in fields]
            if not all(map(math.isfinite, values)):
                raise ValueError(label+' invalid transform at '+joint)
            a,b,c,d,e,f,g,h,j = values[3:]
            err = max(abs(a*a+b*b+c*c-1),abs(d*d+e*e+f*f-1),abs(a*d+b*e+c*f),
                      abs(b*f-c*e-g),abs(c*d-a*f-h),abs(a*e-b*d-j))
            if not err < .0001:
                raise ValueError(label+' invalid rotation at '+joint)
    if len(seen) != len(parents)+1:
        raise ValueError(label+' incomplete pose tree')

def verify_set(folder):
    report = read(folder / 'Checks.json')
    rig = report['rig']
    def need(condition, message):
        if not condition:
            raise ValueError(f'{folder} / {message}')
    need(rig in ('R6','R15') and folder.name == rig, 'Rig mismatch')
    from motion import rig as hierarchy
    from posing import resolve
    parents={n:v[0] for n,v in hierarchy(rig).items()}
    names = set(report['moves'])
    need(names, 'No moves')
    modules = {}
    for module in ET.parse(folder / 'StudioKit.rbxmx').findall(".//Item[@class='ModuleScript']"):
        label = module.findtext('Properties/string')
        need(label and label not in modules, 'Duplicate or unnamed Studio module')
        modules[label] = module.findtext('Properties/ProtectedString')
    need({'Playback','Rig','Combo'} <= modules.keys(), 'Missing runtime module')
    if 'SprintWind' in modules['Playback']:
        need('SprintWind' in modules, 'Missing optional sprint module')
    bundled = {n[7:] for n in modules if n.startswith('Events_')}
    need(bundled == names, f'Studio kit and checks disagree on {sorted(bundled ^ names)}')
    for ext in ('.motion.json','.events.json','.rbxmx'):
        found = {p.name[:-len(ext)] for p in folder.glob('*'+ext) if p.name != 'StudioKit.rbxmx'}
        need(found == names, f'{ext} and checks disagree on {sorted(found ^ names)}')
    for name, stats in report['moves'].items():
        ev = read(folder / (name+'.events.json'))
        spec = read(folder / (name+'.motion.json'))
        spec=resolve(spec,rig,stats.get('look','anime'))
        need(ev['rig'] == rig and ev['name'] == name, name+' identity')
        embedded = modules['Events_'+name].partition('[==[')[2].partition(']==]')[0]
        need(embedded and json.loads(embedded) == ev, name+' events in Studio kit')
        tree = ET.parse(folder / (name+'.rbxmx'))
        seq=tree.findall("Item[@class='KeyframeSequence']")
        need(len(seq)==1 and seq[0].findtext("Properties/string[@name='Name']")==name+'_'+rig,name+' sequence identity')
        loop=bool(spec.get('loop',False))
        priority='0' if name=='Idle' else '1' if loop else '4'
        need(seq[0].findtext("Properties/bool[@name='Loop']")==str(loop).lower() and ev.get('loop',None if 'SprintWind' in modules else loop)==loop,
             name+' mismatched loop')
        need(seq[0].findtext("Properties/token[@name='Priority']")==priority,name+' priority')
        frames = seq[0].findall("Item[@class='Keyframe']")
        need(len(frames) == stats['frames'] and len(frames)>1, name+' frame count')
        times = [float(f.findtext('Properties/float')) for f in frames]
        need(times[0]==0 and all(a<b for a,b in zip(times,times[1:])) and
             abs(times[-1]-ev['duration'])<1e-6, name+' frame times')
        path = ev['path']
        need((ev['owner']=='pose' and path==[]) or
             (ev['owner']=='controller' and len(path)==len(frames) and
              all(len(row)==4 and all(map(math.isfinite,row)) and abs(row[0]-t)<1e-6
                  for row,t in zip(path,times))), name+' root motion')
        marks = {}
        for i,frame in enumerate(frames):
            verify_pose_tree(frame, parents, f'{folder} / {name} frame {i}')
            for item in frame.findall("Item[@class='KeyframeMarker']"):
                key = item.findtext('Properties/string')
                need(key not in marks, name+' duplicate marker')
                marks[key] = i
        need(marks==stats['markers'] and set(marks)==set(ev['markers'])==set(spec['markers']),
             name+' marker names or frames')
        if spec.get('performance'):
            need('poseCheck' in stats and all(abs(times[i]-spec['markers'][key])<1e-6 for key,i in marks.items()),name+' missing pose review or exact beat')
        for key,i in marks.items():
            need(abs(ev['markers'][key]-times[i])<1e-6 and
                 abs(spec['markers'][key]-times[i]) <= (times[-1]/(len(times)-1))*.5+1e-6,
                 name+' mistimed '+key)
    return len(names)
