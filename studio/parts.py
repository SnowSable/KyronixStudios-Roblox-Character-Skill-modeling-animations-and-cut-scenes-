"""Build and review one component at a time. Component files are data only."""
from pathlib import Path
import hashlib,json,re,sys,argparse

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf8'))
def save(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,indent=1,allow_nan=False),encoding='utf8')
    tmp.replace(p)
def validate(ok,msg):
    if not ok:raise ValueError(msg)
def plan(root):
    doc=load(root/'Plan.json')
    order={}
    for s in doc['steps']:
        key=s['id']
        validate(re.fullmatch(r'[a-z][a-z0-9_-]*',key) and key not in order,'Duplicate or invalid part name')
        validate(set(s.get('after',[]))<=set(order),'Order supports before '+key)
        order[key]=s
    validate(order,'Empty build plan')
    validate(doc.get('schema',1) in (1,2),'Unsupported component plan version')
    if doc.get('schema')==2:
        validate(not (set(doc['fit'])&{'forms','clothes','crowns','relief'}) and not (set(doc['art'])&{'paint','strokes','partReviews','pieceView'}),'Put component data in Parts')
        validate(set(doc['fit'].get('offsets',{}))<=set(doc['fit']['pivots']),'No joint for a declared offset')
        for key,s in order.items():
            validate(len(s.get('frame',[]))==3 and s['frame'][-1]>0,'Frame each piece at inspection scale')
            validate(not s.get('contours') or (s.get('turn') and s.get('after')),'Inspect the hair with its supporting head')
            validate(not s.get('atlas') or s.get('contours'),'Use an atlas with a registered head comparison')
    return doc,order
def batch(order,target):
    if target is None:return list(order)
    validate(target in order,'Unknown part')
    needs={target}
    for name in reversed(order):
        if name in needs:needs.update(order[name].get('after',[]))
    return [key for key in order if key in needs]
def assets(root,step):
    names=step.get('inputs',[])
    validate(isinstance(names,list) and len(names)==len(set(names)),'List each source once')
    src=(root/'Source').resolve()
    out={}
    for f in names:
        p=(src/f).resolve()
        validate(isinstance(f,str) and re.fullmatch(r'[A-Za-z0-9 _.-]+',f) and p.name==f and p.parent==src and p.is_file(),'Use local source files for '+step['id'])
        out[f]=digest(p)
    return out

def bake_inputs(root,step):
    hashed=assets(root,step)
    cfg=load(root/'Source'/'Cel.json')
    validate(cfg['part']==step['id'] and cfg['input']+'.json' in hashed,'Declare the baked part input')
    layer,=[item for item in load(root/'Source'/(cfg['input']+'.json'))['layers'] if item['name']==step['hairSurface']]
    files={'Cel.json',layer['material']+'.png',*[s['name']+'.png' for s in cfg['plates']]}
    validate(files<=set(hashed),'Declare bake swatches and plates in inputs')
    return hashed

def atlas_ok(d):
    validate(d['overlaps']==d['inverted']==d['zeroArea']==0 and .20<=d['occupancy']<=1 and d['smallest']>0,'Inspect UV atlas')

def check_bake(root,step):
    key=step['id']
    rec=load(root/'Stages'/key/'Bake.json')
    validate(rec['inputs']==bake_inputs(root,step),'Repeat bake after source change for '+key)
    cfg=load(root/'Source'/'Cel.json')
    material=cfg['material']
    validate(re.fullmatch(r'[A-Za-z0-9 _-]+',material),'Invalid bake output')
    tex=root/'Source'/(material+'.png')
    piece=root/'Parts'/(key+'.json')
    validate(rec['output']==digest(tex) and rec['part']==digest(piece),'Changed bake result')
    import struct
    with tex.open('rb') as f:
        header=f.read(24)
    validate(header[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>II',header[16:24])==(rec['size'],)*2 and rec['size']>=cfg.get('minimum',2048),'Check hair texture resolution')
    atlas_ok(rec['atlas'])
    if step.get('restSurface'):
        validate(rec.get('deformation',{}).get('flips')==0,'Refit folded hair')
    return rec

def identity(root,key):
    doc,order=plan(root)
    states=[]
    used=set();joints=set()
    for name in batch(order,key):
        p=root/'Parts'/(name+'.json')
        raw=load(p)
        joints.update(raw.get('paint',{}))
        joints.update(obj['bind'] for obj in raw.get('layers',[]))
        joints.update(obj['bind'] for obj in raw.get('strokes',[]) if 'bind' in obj)
        states.append([order[name],digest(p)])
        if order[name].get('inputs'):states.append(assets(root,order[name]))
        if order[name].get('atlas'):
            states.append(digest(root/'Stages'/name/'Bake.json'))
        sources=[m for panel in raw.get('paint',{}).values() for m in panel.values()]
        sources.extend(layer['material'] for layer in raw.get('layers',[]))
        for tex in sources:
            if isinstance(tex,str) and not tex.startswith('#'):
                validate(Path(tex).name==tex and not any(x in tex for x in ('/','\\',':')),'Invalid material name')
                used.add(tex)
    art=doc['art']
    fit=doc['fit']
    fields={k:art.get(k) for k in ['quality','rig','layout','sheetUV','ink','donor']}
    if doc.get('schema',1)>=2:
        # Only the represented joints contribute to a part review. A hip adjustment must
        # open the leg chain and the assembly without discarding a checked hairline.
        fit=dict(fit)
        for field in ('pivots','offsets'):
            if field in fit:fit[field]={n:v for n,v in fit[field].items() if n in joints}
        for field in ('sheetUV','palms'):
            fields[field]={n:v for n,v in art.get(field,{}).items() if n in joints}
        fields['schema']=doc['schema']
    from turnaround import project
    turn=project(root,art)
    deps=[fit,fields,states,[(tex,digest(root/'Source'/(tex+'.png'))) for tex in sorted(used)]]
    if turn:deps.append(turn)
    for name in batch(order,key):
        if order[name].get('contours'):
            deps.append([art.get('hairline'),art.get('hairStyle'),art.get('hairMaterials'),digest(root/'Source'/'Contours.json')])
    return hashlib.sha256(json.dumps(deps,sort_keys=True).encode()).hexdigest()
def output(root,key):
    _,order=plan(root)
    validate(key in order,'Unknown part')
    return root/'Stages'/key
def report(root,key):
    path=output(root,key)/'Look.json'
    validate(path.is_file(),'Render '+key+' first')
    rec=load(path)
    validate(rec['input']==identity(root,key),'Changed part or dependency for '+key)
    doc,order=plan(root)
    step=order[key]
    if step.get('atlas'):check_bake(root,step)
    needed={'Front','Back','Angle','Clay','RearClay'}
    if step.get('after'):needed.add('Alone')
    if step.get('turn'):
        needed.update(['Profile','Reverse','BackAngle','ReverseBack','OtherAngle','High'])
        if doc['art'].get('hairline'):needed.update(['Roots','RootsSide'])
    validate(needed<=set(rec['views']),'Incomplete inspection')
    if step.get('contours'):
        from hair_fit import quality
        data=path.parent/'FitCheck.json'
        validate(digest(data)==rec.get('measured'),'Repeat the head fit check')
        targets=load(root/'Source'/'Contours.json')
        unmet=quality(load(data),targets,dict(doc['art'],hairFit=step))
        validate(rec.get('differences',[])==unmet,'Identify the remaining head differences')
    for name,h in rec['views'].items():
        validate(name in ['Front','Back','Angle','Clay','Alone','RearClay','Profile','Reverse','High','BackAngle','OtherAngle','ReverseBack','Roots','RootsSide'],'Unknown view')
        p=path.parent/(name+'.png')
        validate(p.is_file() and digest(p)==h,'Missing or stale '+str(p))
    if rec.get('state')=='checked' and rec.get('differences') and doc.get('schema')==2:
        validate(len(rec.get('deviation','').strip())>=15,'Identify the remaining mismatch on '+key)
    return rec
def checked(root,key):
    rec=report(root,key)
    validate(rec.get('state')=='checked' and len(rec.get('note','').strip())>=15,'Inspect and record '+key)
def ready(root,key):
    doc,order=plan(root)
    for name in batch(order,key):
        if name!=key:checked(root,name)
def merge(root,key=None):
    doc,order=plan(root)
    ready(root,key)
    art,fit=doc['art'],doc['fit']
    layers=[];names=set()
    for name in batch(order,key):
        raw=load(root/'Parts'/(name+'.json'))
        for dst,src,field in [(art,raw,'paint'),(fit,raw,'forms'),(fit,raw,'clothes'),(fit,raw,'crowns'),(art,raw,'textureMinimum'),(art.setdefault('ink',{}),raw,'widths')]:
            if field not in src:continue
            target=dst.setdefault(field,{})
            validate(not set(target).intersection(src[field]),'Duplicate '+field+' in '+name)
            target.update(src[field])
        fit.setdefault('relief',[]).extend(raw.get('relief',[]))
        art.setdefault('strokes',[]).extend(raw.get('strokes',[]))
        layers.extend(raw.get('layers',[]))
        own=set(raw.get('paint',{}))|{o['name'] for o in raw.get('layers',[])}|{o['name'] for o in raw.get('strokes',[])}
        validate(len(own)==sum(len(raw.get(f,[])) for f in ('paint','layers','strokes')) and own and not names.intersection(own),'Missing or duplicate objects in '+name)
        names.update(own)
        if order[name].get('contours'):
            validate('hairFit' not in art,'Choose one registered hairstyle')
            art['hairFit']=dict(extras=order[name].get('extraSilhouette',[]),id=name,visible=order[name].get('visible',[]),atlas=bool(order[name].get('atlas')),closed=order[name].get('closed',True))
        if key==name:art['pieceView']=dict(order[key],objects=sorted(own))
    if not art.get('ink',{}).get('widths'):art.pop('ink',None)
    if key is None:
        validate(set(art['paint'])==set(fit['pivots']),'Missing body panel before assembly')
        art['partReviews']={name:digest(output(root,name)/'Look.json') for name in order}
    return art,fit,layers
def assemble(root,check=False):
    for file,obj in zip(['Art.json','Fit.json','Layers.json'],merge(root)):
        if check:validate(obj==load(root/file),'Reassemble '+file+' after component changes')
        else:save(root/file,obj)
def record(root,key,state,note,deviation=""):
    validate(state in ('checked','repair') and len(note.strip())>=15,'Write a specific visual observation')
    ready(root,key)
    rec=report(root,key)
    if state=='checked':
        from PIL import Image,ImageStat
        for name in rec['views']:
            with Image.open(output(root,key)/(name+'.png')) as im:
                validate(max(ImageStat.Stat(im.convert('RGB')).stddev)>3,'Blank inspection '+name)
        if rec.get('differences'):
            if plan(root)[0].get('schema')==2:
                validate(len(deviation.strip())>=15,'Use --difference to document the remaining silhouette mismatch')
                rec['deviation']=deviation.strip()
            else:validate(len((deviation or note).strip())>=15,'Document the remaining silhouette mismatch')
    rec.update(state=state,note=note)
    save(output(root,key)/'Look.json',rec)
def status(root):
    for key in plan(root)[1]:
        try:
            ready(root,key);checked(root,key)
            print(key,'checked')
        except (FileNotFoundError,ValueError,KeyError) as e:print(key,'pending',e)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['status','record','assemble','verify'])
    p.add_argument('root',type=Path)
    p.add_argument('part',nargs='?')
    p.add_argument('--state',choices=['repair','checked'])
    p.add_argument('--note',default='')
    p.add_argument('--difference',default='',help='When a secondary view cannot agree, record which features diverge and why')
    args=p.parse_args()
    if args.action=='status':status(args.root)
    elif args.action=='record':record(args.root,args.part,args.state,args.note,args.difference)
    else:assemble(args.root,args.action=='verify')