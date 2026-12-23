"""Read-only Studio dumps, deduplicated discovery and numerical pose replay."""
from pathlib import Path
from collections import Counter
import argparse, hashlib, json, sys

BASE = Path('Animation/Reference Library/R6')

def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def modules():
    scripts = Path(__file__).resolve().parents[1]/'scripts'
    old = sys.path[:]
    try:
        sys.path[:0] = [str(scripts/'ref'), str(scripts)]
        import kfseq, carry, dash2
        return kfseq,carry,dash2
    finally:
        sys.path[:] = old

def records(root):
    k,_,_=modules()
    labels=read(root/'sources.json')
    catalog={(e['file'],e['name']):e for e in read(root/'index.json')}
    seen={}
    for file in sorted(root.glob('*_[0-9]*.json')):
        src=k.load(file)
        label=file.stem.rsplit('_',1)[0].lower()
        for name in sorted(src.anims):
            keys,anim=k.keys(src,name)
            entry=catalog.pop((file.name,name),{})
            active={n for key in keys for n,p in (key['poses'] or {}).items() if p.get('w',1)>0}
            sig=hashlib.sha256(json.dumps(keys,sort_keys=True).encode()).hexdigest()
            identifier=entry.get('id',label+'/'+name)
            if not entry and len(keys)>1: raise ValueError('Unindexed animation '+identifier)
            row=dict(id=identifier,category=entry.get('category','hold'),file=file.name,name=name,
                     seconds=keys[-1]['t'],keys=len(keys),loop=bool(anim.get('loop')),
                     credit=labels[label],missing=sorted(set(k.ORDER)-active),extra=sorted(active-set(k.ORDER)),
                     markers=entry.get('markers',[]),digest=sig,canonical=seen.setdefault(sig,identifier),
                     sheet='Sheets/'+sig[:20]+'.png')
            yield row,src,keys
    if catalog: raise ValueError('Missing clips '+str(list(catalog)[:3]))

def sheet(k,poses,out):
    import numpy as np
    from scipy.spatial.transform import Rotation
    from PIL import Image, ImageDraw
    im=Image.new('RGB',(1200,256),'#131a2c')
    d=ImageDraw.Draw(im)
    view=Rotation.from_euler('xy',[12,-37],degrees=True).as_matrix()
    faces=[[0,1,3,2],[4,5,7,6],[0,1,5,4],[2,3,7,6],[0,2,6,4],[1,3,7,5]]
    for i,(t,W) in enumerate(poses):
        shapes=[]
        for n,color in zip(k.ORDER,[(105,129,178),(241,215,185),(53,207,186),(255,139,96),(47,156,164),(227,100,92)]):
            pts=(k.CORN*k.SIZE[n]@W[n][:3,:3].T+W[n][:3,3]-W['Torso'][:3,3])@view.T
            shapes.extend((pts[f,2].mean(),pts[f],color) for f in faces)
        scale=min(27,91/max(np.abs(p[:,:2]).max() for _,p,_ in shapes))
        for z,p,c in sorted(shapes,key=lambda x:x[0]):
            norm=np.cross(p[1]-p[0],p[2]-p[0])
            light=.63+.37*abs(norm@np.array([.2,.6,.76]))/max(np.linalg.norm(norm),1e-9)
            d.polygon([tuple(pt) for pt in p[:,:2]*[scale,-scale]+[100+i*200,125]],
                fill=tuple(int(a*light) for a in c),outline='#0d1220',width=2)
        d.text((77+200*i,230),f'{t:.3f} s',fill='#d1e0ed')
    d.text((10,6),'R6   /   right = teal     left = coral     /     torso centered     /     active channels listed in index',fill='#acc7dc')
    im.resize((900,192)).save(out)

def audit(k,carry,dash,src,keys):
    import numpy as np
    from scipy.spatial.transform import Rotation
    errors=[]
    for t in [0,keys[-1]['t']/2,keys[-1]['t']]:
        w=k.pose_world(src,keys,t)
        base={n:(w[n][:3,3]+[0,3,0],w[n][:3,:3]) for n in k.ORDER}
        replay=dash.pose(carry.from_frame(base))
        errors.append([max(np.linalg.norm(base[n][0]-replay[n][0]) for n in k.ORDER),
            max(np.degrees(Rotation.from_matrix(base[n][1].T@replay[n][1]).magnitude()) for n in k.ORDER)])
    return errors

def process(v,write=False):
    import numpy as np
    folder=v/BASE
    k,carry,dash=modules()
    if write:(folder/'Sheets').mkdir(exist_ok=True,parents=True)
    rows=[];errors=[]
    for row,src,keys in records(folder/'studio_dump'):
        rows.append(row)
        if row['keys']>1:errors.extend(audit(k,carry,dash,src,keys))
        if row['canonical']==row['id']:
            dest=folder/row['sheet']
            if write:
                sheet(k,[(t,k.pose_world(src,keys,t)) for t in np.linspace(0,row['seconds'],6)],dest)
            else:
                from PIL import Image
                with Image.open(dest) as im: im.verify()
    peak=np.max(errors,axis=0)
    if not np.isfinite(errors).all() or peak[0]>.0001 or peak[1]>.01:raise ValueError(('Replay mismatch',peak))
    if len({r['id'] for r in rows})!=len(rows):raise ValueError('Repeated id')
    index=folder/'Bank.json'
    if write:
        index.write_text(json.dumps(rows,indent=1),encoding='utf8')
        browse(folder,rows)
    elif read(index)!=rows:raise ValueError('Bank differs from source')
    print('Records',len(rows),'keys',sum(r['keys'] for r in rows),'unique',len({r['digest'] for r in rows}),
          'samples',len(errors),'peak center/angle',peak)

def browse(folder,rows):
    lines=['# R6 motion index','','Local study collection from the supplied Xyzin Studio exports. See studio_dump/sources.json for original credits. Times mark samples. Gray-blue is the torso, teal is right and coral is left. Missing channels show rest pose. Use the measured target rig to rebuild motion.','']
    cats=sorted(Counter(r['category'] for r in rows).items())
    lines+=[' / '.join(f'[[#{cat} ({count})|{cat.replace("_"," ").title()} ({count})]]' for cat,count in cats),'']
    for cat,count in cats:
        lines+=['## '+cat+' ('+str(count)+')','','[[#R6 motion index|All categories]]','','| Six poses | Seconds | Playback | Channels | Credit |','| --- | ---: | --- | --- | --- |']
        for r in rows:
            if r['category']!=cat:continue
            label=r['id'].replace('|','&#124;')
            credit=r['credit'].replace('|','&#124;')
            if r['id']!=r['canonical']:credit+=' (same keys as '+r['canonical']+')'
            coverage='missing '+', '.join(r['missing']) if r['missing'] else 'full'
            play='hold' if r['keys']==1 else 'loop' if r['loop'] else 'single'
            lines.append(f"| [{label}]({r['sheet']}) | {r['seconds']:.3f} | {play} | {coverage} | {credit} |")
        lines+=['']
    (folder/'Browse.md').write_text('\n'.join(lines),encoding='utf8')

def rank(v,query='',seconds=None,need=(),loop=None):
    p=v/BASE/'Bank.json'
    if not p.is_file():return []
    terms=query.casefold().split()
    best={}
    for r in read(p):
        label=' '.join([r['id'],r['category'],r['credit'],*r['extra']]).casefold()
        if not all(t in label for t in terms) or set(need).intersection(r['missing']):continue
        if loop is not None and loop!=r['loop']:continue
        score=(r['keys']==1,len(r['missing']),abs(r['seconds']-seconds) if seconds is not None else 0,
               r['id']!=r['canonical'],r['id'])
        if r['digest'] not in best or score<best[r['digest']][0]:best[r['digest']]=(score,r)
    return [r for _,r in sorted(best.values())]

if __name__=='__main__':
    from library import locate
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['index','verify','find'])
    p.add_argument('words',nargs='?',default='')
    p.add_argument('--vault');p.add_argument('--seconds',type=float)
    p.add_argument('--need',action='append',choices=modules()[0].ORDER,default=[])
    p.add_argument('--loop',action=argparse.BooleanOptionalAction,default=None)
    a=p.parse_args();v=locate(a.vault)
    if a.action=='find':
        for r in rank(v,a.words,a.seconds,a.need,a.loop):
            print(r['id'],r['seconds'],r['missing'],v/BASE/r['sheet'])
    else:process(v,a.action=='index')
