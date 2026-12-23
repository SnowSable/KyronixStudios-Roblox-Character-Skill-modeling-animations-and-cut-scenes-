"""Read a measured controller export and locate review beats on the actual clip clock."""
import argparse,json
from pathlib import Path
import numpy as np
from direction import read
from rig_profile import profile,read_bind
from duet import decode
from build import skeleton,measured_soles
from posing import resolve
from mechanics import inspect
from body_review import review
from contact_review import between

def measure(file):
    file=Path(file)
    root=file.parent
    name=file.stem
    if file.suffix.lower()!='.rbxmx' or not file.is_file():raise ValueError('Choose the sequence .rbxmx')
    events=read(root/(name+'.events.json'))
    links=read_bind(root/'MotionBind.json')
    kind=profile(links,events['rig'])['rig']
    if not events.get('path') or events.get('owner')!='controller':raise ValueError('Use a controller-owned measured sequence')
    h,J=skeleton(kind,links)
    sole=measured_soles(kind,links)
    doc=read(root/(name+'.motion.json'))
    frames=decode(root,name,h,J)
    ts=np.array([f[0] for f in frames])
    if len(ts)<2 or len(ts)!=len(events['path']) or not np.allclose(ts,[p[0] for p in events['path']],rtol=0,atol=1e-6):
        raise ValueError('Travel and pose clocks disagree')
    info=root/'Checks.json'
    saved=read(info).get('moves',{}).get(name,{}) if info.is_file() else {}
    spec=resolve(doc,kind,saved.get('look','anime'))
    notes=inspect(frames,h,sole,spec,saved.get('mechanics',{}).get('tier','standard'))
    body=review(frames,links,sole)
    marks=events['markers']
    leads=[]
    def add(t,part,reason,action):
        i=int(np.argmin(abs(ts-t)))
        near=min(marks,key=lambda n:abs(marks[n]-t)) if marks else None
        leads.append(dict(seconds=round(float(t),6),sample=i,joint=part,nearestMarker=near,
                          issue=reason,inspect=action))
    root_name=next(iter(h))
    y=np.array([(W[root_name]@np.r_[h[root_name][1],1])[1]+d[1] for _,W,d,_ in frames])
    minimum=int(y.argmin())
    floor=None
    steps=spec.get('steps',{})
    if not (spec.get('surface') or steps.get('rise') or steps.get('slope') or spec.get('transition',{}).get('slope')):
        # Identify the exact quarter interval and frame. Slopes need their own surface.
        heights=[min(float((np.asarray(v)@W[n][1,:3]).min()+W[n][1,3]+d[1]) for n,v in sole.items()) for _,W,d,_ in frames]
        i=int(np.argmin(heights))
        floor,t=heights[i],ts[i]
        for u in (.25,.5,.75):
            sample=between(frames,h,sole,(u,))
            j=int(sample.argmin())
            if sample[j]<floor:floor,t=float(sample[j]),ts[j]+u*(ts[j+1]-ts[j])
        if floor<-.015:add(t,'boots','below flat floor','Check actual terrain height, hip drop and the interpolated ankle arc.')
    terrain=None
    if 'surface' in spec:
        from acting import surface,clearance
        query=surface(spec['surface'])
        terrain,t=min((min(clearance(W,d,sole,query).values()),t) for t,W,d,_ in frames)
        if terrain<-.015:add(t,'boots','below surveyed floor','Compare boot to the sampled height grid.')
    for field,advice in [('bendReversals','Review the pole at extension and maintain the bend side.'),
                         ('penetrationCandidates','Inspect both surfaces on the dressed mesh.'),
                         ('costumeCandidates','Check sleeve, hem and trim in motion before changing the pose.')]:
        for n,times in body.get(field,{}).items():
            if times:add(times[0],n,field,advice)
    for n,stats in notes['soles'].items():
        if stats['drift']>.25 and not spec.get('slide') and floor is not None:
            add(stats['inspectAt'],n,'possible slip','Follow the same tread point. Allow heel roll and intentional pivots.')
    for a,b in notes['still']:
        if not spec.get('holds'):add(a,'body','quiet through '+str(round(b,3))+' s','Check intent. Let the head or trailing hand settle later if needed.')
    if notes.get('speedBreak',{}).get('delta',0)>6:
        add(notes['speedBreak']['seconds'],root_name,'hip velocity change','Compare against launch, impact or support change before smoothing.')
    if any('Peaks coincide' in x for x in notes['notes']):
        add(min(notes['jointPeaks'].values()),'body','simultaneous peaks','Compare gaze, trunk and reach. Keep deliberate impacts.')
    return dict(name=name,rig=kind,samples=len(ts),seconds=float(ts[-1]),markers=marks,
                lowestRootAt=float(ts[minimum]),rootRange=float(np.ptp(y)),minFlatFloor=floor,minSurveyAtKeys=terrain,
                review=sorted(leads,key=lambda x:x['seconds']),mechanics=notes,
                exportWarnings=saved.get('review',[]))

def delta(a,b):
    """Compare beats across rigs, preserving both clocks and each rig's toe-off."""
    common=sorted(a['markers'].keys()&b['markers'].keys())
    return dict(reference=a['rig'],candidate=b['rig'],durationChange=b['seconds']-a['seconds'],
                missing=sorted(a['markers'].keys()-b['markers'].keys()),extra=sorted(b['markers'].keys()-a['markers'].keys()),
                cueShiftSeconds={n:round(b['markers'][n]-a['markers'][n],6) for n in common},
                lowestRootShift=b['lowestRootAt']-a['lowestRootAt'],
                rootRangeChange=b['rootRange']-a['rootRange'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('sequence',type=Path);p.add_argument('--baseline',type=Path);p.add_argument('--out',type=Path)
    a=p.parse_args()
    try:
        report=measure(a.sequence)
        if a.baseline:report['comparison']=delta(measure(a.baseline),report)
        text=json.dumps(report,indent=2,allow_nan=False)
        if a.out:
            if a.out.exists() or a.out.suffix.lower()!='.json':raise ValueError('Choose a new .json report')
            a.out.write_text(text+'\n',encoding='utf8')
        else:print(text)
    except (KeyError,ValueError,OSError) as exc:p.error(str(exc))
