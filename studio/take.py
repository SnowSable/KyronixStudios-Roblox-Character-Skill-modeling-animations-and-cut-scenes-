"""Compile a film from fitted characters. Preserve the cast, camera, props and contact evidence independently."""
from pathlib import Path
import argparse,math,json
import numpy as np
from motion import solve,mat,T,cf,rig
from posing import fitted_lengths,resolve
from build import save,write_clip
from direction import read,Actor,Director,screen,apply
from parts_export import collect
from rigkit import package
from duet import decode
from pose_check import inspect_motion
from motion_check import verify_set
from contact_review import sweep,between

def cast_files(rows):
    result={}
    for row in rows:
        name,sep,value=row.partition('=')
        if not sep or not name.isidentifier() or name in result:raise ValueError('Use Role=ActorFolder once per cast member')
        result[name]=Path(value)
    return result

def build_actor(folder,role,src,spec,fps,links=None,kind=None):
    if links is None:
        _,_,links,_,e=collect(src)
        kind=e['rig']
    from rig_profile import profile
    kind=profile(links,kind)['rig']
    if not role.isidentifier():raise ValueError('Use an identifier for the actor')
    folder=folder/role/kind;folder.mkdir(parents=True,exist_ok=True)
    # Reorder all parents before children even when an external JSON serializer sorted the keys.
    links={n:links[n] for n in rig(kind)}
    h={n:[r['parent'],r['bind'][:3]] for n,r in links.items()}
    J={n:mat(d['bind']) for n,d in links.items()}
    sole={n:r['sole'] for n,r in links.items() if 'sole' in r}
    document=resolve(spec,kind,'anime')
    if document.get('capture',{}).get('links',links)!=links:
        raise ValueError('Retained motion requires the original fitted bind and soles')
    document['lengths']=fitted_lengths(links)
    document['handHulls']={n:r['handHull'] for n,r in links.items() if 'handHull' in r}
    if kind=='R6' and document.get('flow',{}).get('sockets') in ('auto','fitted'):
        from articulation import measure
        document['sockets']=measure(links)
    result=solve(document,kind,fps=fps,sole=sole,h=h)
    save(folder/(role+'.motion.json'),spec)
    save(folder/'MotionBind.json',links)
    stats=write_clip(folder,role,kind,result,document,h,J,False)
    reread=decode(folder,role,h,J)
    stats['poseCheck']=inspect_motion(reread,h,sole,document)
    import mechanics
    stats['mechanics']=mechanics.inspect(reread,h,sole,document,document.get('tier','standard'))
    from body_review import review
    stats['bodyReview']=review(reread,links,sole)
    stats['review']=stats['poseCheck']['flags'].copy()
    stats['fps']=fps
    stats['roundTrip']=max(float(np.max(np.abs(a[n]-b[n]))) for (_,a,_,_),(_,b,_,_) in zip(result,reread,strict=True) for n in h)
    if stats['roundTrip']>.0001:raise ValueError('Excess drift after decoding')
    actor=Actor(links,reread)
    stats['minSole']=min(ground_height(W,p,sole) for _,W,p,_ in reread)
    stats['minBetween']=float(between(reread,h,sole).min())
    if min(stats['minSole'],stats['minBetween'])<-.04:stats['review'].append('check floor between poses')
    save(folder/'Checks.json',dict(rig=kind,moves={role:stats}))
    package(folder)
    verify_set(folder)
    print(role,kind,len(result),'samples',round(stats['minSole'],4),round(stats['minBetween'],4),stats['review'])
    return actor

def ground_height(W,p,sole):
    return min(float((np.asarray(v)@W[n][1,:3]).min()+W[n][1,3]+p[1]) for n,v in sole.items())

def load_actor(folder,role,kind):
    links=read(folder/'MotionBind.json')
    h={n:[r['parent'],r['bind'][:3]] for n,r in links.items()}
    J={n:mat(d['bind']) for n,d in links.items()}
    return Actor(links,decode(folder,role,h,J))

def load(folder):
    doc=read(folder/'Direction.json')
    return Director(doc,{role:load_actor(folder/role/kind,role,kind) for role,kind in doc['cast'].items()})

def inspect(d):
    report={'rate':d.rate,'end':d.end,'cuts':[s['start'] for s,_,_ in d.shots],'beats':{},'shotReview':[],'contacts':[]}
    for role,actor in d.cast.items():
        if abs(actor.ts[-1]-d.end/d.rate)>1e-6:raise ValueError('Mismatched cast duration')
        # Angular and path measures are independent of camera transforms.
        windows=[]
        for row in d.doc.get('windows',[]):
            a,b=[v/d.rate for v in row['span']]
            mask=(actor.ts>=a-1e-7)&(actor.ts<=b+1e-7)
            paths=actor.path[mask]
            if len(paths)<3:raise ValueError('Check motion review window')
            dt=np.diff(actor.ts[mask])
            turn=np.degrees(np.linalg.norm(actor.delta[mask[:-1]&mask[1:]],axis=2))
            speed=turn/dt[:,None];dist=np.linalg.norm(np.diff(paths,axis=0),axis=1)
            quiet=(speed.max(axis=1)<8)&(dist/dt<.08)
            runs=np.flatnonzero(np.diff(np.r_[False,quiet,False])).reshape(-1,2)
            longest=max((sum(dt[i:j]) for i,j in runs),default=0.)
            peaks=[round(float(actor.ts[mask][i+1]*d.rate),3) for i in speed.argmax(axis=0)]
            windows.append(dict(name=row['name'],travel=round(float(dist.sum()),4),maxStill=round(float(longest),4),
                                localPeakFrames=dict(zip(actor.names,peaks)),stationaryReview=bool(longest>row.get('hold',.12))))
        report['beats'][role]=windows
    for cue in d.doc.get('contacts',[]):
        w,p,view=d.at(cue['frame'])
        def locate(target):
            if 'prop' in target:return apply(p[target['prop']],target.get('local',[0,0,0]))
            if 'point' in target:return np.asarray(target['point'])
            return d.cast[target['actor']].point(w[target['actor']],target['joint'],target.get('landmark','center'))
        def segment(target):
            if 'segment' not in target:return locate(target)
            a,b=[apply(p[target['prop']],v) for v in target['segment']]
            dst=locate(cue['target'])
            return a+(b-a)*np.clip((dst-a)@(b-a)/((b-a)@(b-a)),0,1)
        u,v=segment(cue['from']),locate(cue['target'])
        gap=float(np.linalg.norm(u-v))
        scr=screen(view,[u,v],d.aspect)
        report['contacts'].append(dict(name=cue['name'],frame=cue['frame'],gap=round(gap,5),
                  screen=scr[:,:2].round(5).tolist(),review=gap>cue['tolerance'] or bool(np.any(scr[:,2]<=0))))
    for i,(s,_,_) in enumerate(d.shots):
        begin=s['start'];end=d.shots[i+1][0]['start'] if i+1<len(d.shots) else d.end
        info={'name':s['name'],'start':begin,'end':end,'purpose':s['purpose'],'offscreen':[]}
        for f in range(begin,end):
            w,p,view=d.at(f)
            for r in s.get('watch',[]):
                if 'span' in r and not r['span'][0]<=f<=r['span'][1]:continue
                point=apply(p[r['prop']],r.get('local',[0,0,0])) if 'prop' in r else d.cast[r['actor']].point(w[r['actor']],r['joint'],r.get('landmark','center'))
                x,y,z=screen(view,[point],d.aspect)[0]
                m=r.get('margin',.035)
                if z<.08 or min(x,y,1-x,1-y)<m:info['offscreen'].append([f,r.get('actor',r.get('prop')),r.get('joint')])
        report['shotReview'].append(info)
    report['framing']=d.match
    report['clearances']=sweep(d)
    return report

def package_stage(folder,d,fps):
    from xml.etree import ElementTree as E
    root=E.Element('roblox',version='4');top=E.SubElement(root,'Item',{'class':'Folder','referent':'RBX0'})
    E.SubElement(E.SubElement(top,'Properties'),'string',name='Name').text='CharacterTake'
    def module(name,text):
        obj=E.SubElement(top,'Item',{'class':'ModuleScript','referent':'RBX'+str(len(top))})
        prop=E.SubElement(obj,'Properties')
        E.SubElement(prop,'string',name='Name').text=name
        E.SubElement(prop,'ProtectedString',name='Source').text=text
    def data(name,rows):
        text=json.dumps(rows,allow_nan=False,separators=(',',':'))
        if ']==]' in text:raise ValueError('Unsafe module delimiter')
        module(name,'return game:GetService("HttpService"):JSONDecode([==['+text+']==])')
    here=Path(__file__).parent
    module('SprintWind',(here/'SprintWind.luau').read_text(encoding='utf8'))
    module('PlayTake',(here/'PlayTake.luau').read_text(encoding='utf8'))
    tracks={}
    for name,kind in d.doc['cast'].items():
        src=folder/name/kind
        events=read(src/(name+'.events.json'))
        data('Travel_'+name,events['path'])
        tracks[name]=events['markers']
    # Split camera and prop schedules into modest modules. Include cuts exactly.
    times=sorted({round(float(t),8) for t in [*np.arange(0,d.end/d.rate,1/fps),d.end/d.rate,*[s['start']/d.rate for s,_,_ in d.shots]]})
    beam_times=set()
    for cue in d.doc.get('performance',{}).get('beams',[]):
        a,b,c=[cue[k] for k in ('start','fire','end')]
        if not 0<=a<b<c<=d.end:raise ValueError('Bad beam times')
        beam_times.update(round(x/d.rate,8) for x in (a,b,c))
    times=sorted(set(times) | beam_times)
    import prop_check
    times=prop_check.refine(d,times)
    names=list(d.props);schedule=[]
    for t in times:
        f=min(d.end,round(t*d.rate,5))
        w,p,(cam,fov)=d.at(f)
        schedule.append([t,d.shot(f),round(fov,6),cf(cam),*[cf(p[k]) for k in names]])
    for i in range(0,len(schedule),180):data('Frames'+str(i//180+1),schedule[i:i+180])
    if d.doc.get('treatment',{}).get('overdrive'):
        module('CombatAccents',(here/'CombatAccents.luau').read_text(encoding='utf-8-sig'))
        bursts=[]
        for hit in d.doc.get('contacts',[]):
            if hit.get('kind') in ('miss','palm','check'):continue
            w,p,_=d.at(hit['frame'])
            point=.5*(d.locate(w,p,hit['from'])+d.locate(w,p,hit['target']))
            kind=hit.get('kind','body')
            bursts.append([hit['frame']/d.rate,*point.tolist(),9 if kind in ('guard','parry') else 30])
        for f,role in d.doc['treatment']['overdrive'].get('dust',[]):
            w=d.pose(role,f)
            soles=[np.asarray(link['sole'])@w[n][:3,:3].T+w[n][:3,3]
                   for n,link in d.cast[role].links.items() if len(link.get('sole',[]))]
            if not soles:continue
            points=np.vstack(soles)
            v=points[points[:,1].argmin()]
            if abs(v[1]-d.doc.get('floor',0))<.24:
                bursts.append([f/d.rate,float(v[0]),float(v[1]+.02),float(v[2]),18])
        energy=[]
        for cue in d.doc.get('performance',{}).get('beams',[]):
            start,fire,stop=[cue[k] for k in ('start','fire','end')]
            samples=[]
            for t in times:
                f=t*d.rate
                if start-1e-5<=f<=stop+1e-5:
                    w,p,_=d.at(f)
                    samples.append([t,*d.locate(w,p,cue['from']).tolist(),*d.locate(w,p,cue['target']).tolist()])
            energy.append(dict(fire=fire/d.rate,samples=samples))
        data('AccentSchedule',dict(energy=energy,bursts=sorted(bursts),rush=[[a/d.rate,b/d.rate] for a,b in d.doc['treatment'].get('rush',[])]))
    data('Manifest',dict(duration=d.end/d.rate,parts=math.ceil(len(schedule)/180),props=names,roles=tracks,
                       base={name:next(v['bind'][:3] for v in actor.links.values() if v['parent']=='HumanoidRootPart') for name,actor in d.cast.items()}))
    E.ElementTree(root).write(folder/'CharacterTake.rbxmx',encoding='utf8',xml_declaration=True)
    save(folder/'Stage.json',dict(roles=tracks,props=names,samples=schedule))
    report=prop_check.inspect(d,read(folder/'Stage.json'))
    save(folder/'Playback.json',report)
    print('Review playback',[k for k,s in report['props'].items() if s['review']])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--actor',action='append',default=[])
    from mechanics import TIERS,plan
    p.add_argument('--tier',choices=TIERS)
    p.add_argument('--fps',type=int,choices=[30,60,120])
    p.add_argument('--direction-only',action='store_true')
    a=p.parse_args();files=cast_files(a.actor);doc=read(a.source/'Direction.json')
    a.fps=a.fps or plan(a.tier or 'standard')['fps']
    if not a.direction_only:
        if set(files)!=set(doc['cast']):raise ValueError('Pass --actor Role=Folder for each cast member')
        for role,kind in doc['cast'].items():
            spec=read(a.source/(role+'.motion.json'))
            if kind!=read(files[role]/'Export.json')['rig']:raise ValueError('Cast rig mismatch')
            if a.tier:spec['tier']=a.tier
            build_actor(a.out,role,files[role],spec,a.fps)
    a.out.mkdir(exist_ok=True,parents=True)
    save(a.out/'Direction.json',doc)
    d=load(a.out)
    r=inspect(d);save(a.out/'Coverage.json',r)
    print('Offscreen watch points',[(x['name'],len(x['offscreen'])) for x in r['shotReview'] if x['offscreen']])
    print('Review contacts',[x['name'] for x in r['contacts'] if x['review']])
    print('Review clearances',[(n,r['review'][:8]) for n,r in r['clearances']['probes'].items() if r['review']])
    path=a.out/'Silhouette.json'
    measures=doc.get('separation',[])+doc.get('framingChecks',[])
    if measures and all(r['actor'] in files for r in measures):
        from silhouette import review
        result=review(d,files)
        save(path,result)
        print('Review framing',[(x['actor'],x['closest'],x['minSpace']) for x in result['framing'] if x['review']])
        print('Review silhouette',[(x['actor'],x['limb'],x['frame'],x['gapAt1080']) for x in result['shot'] if x['review']])
    else:
        if path.exists():path.unlink()
        if measures:print('Silhouette pending. Run silhouette.py with the fitted actor folders.')
    package_stage(a.out,d,a.fps)

if __name__=='__main__':main()
