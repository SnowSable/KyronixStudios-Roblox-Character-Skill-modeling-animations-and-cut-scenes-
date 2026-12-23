"""Place two independent acting studies in a single shot. Supply names and target rigs at compile time."""
from pathlib import Path
import argparse,math
from build import save
from motion import clip,rot
from posing import resolve

def place(spec,kind,angle,origin,start=0,end=None):
    """Place a single local flow in a longer shot. Root travel uses the stage axes in a take."""
    out=resolve(spec,kind,'anime')
    flow=out['flow'];rate=flow['rate'];ch=flow['channels']
    if out.get('targets') or out.get('accents'):
        raise ValueError('Stage a local clip before adding target or review tracks')
    if end is None:end=start+flow['end']
    if len(origin)!=3 or not all(math.isfinite(x) for x in [start,end,*origin]):raise ValueError('Use finite staging values')
    if start or end>flow['end']:out['loop']=False
    if start<0 or end<start+flow['end'] or not math.isfinite(angle):raise ValueError('Bad staging span')
    if 'samples' in flow:flow['samples']=[t+start for t in flow['samples']]
    for name,rows in ch.items():
        if isinstance(rows,dict):raise ValueError('Apply a new phase map after placement')
        for row in rows:row[0]+=start
    for rows in flow.get('overlays',{}).values():
        for row in rows:row[0]+=start
    for data in flow.get('release',{}).values():
        for row in data['keys']:row[0]+=start
    for key in ('air','support','stance','brace','stride'):
        for item in flow.get(key,[]):
            x,y=item['span']
            item['span']=[x+start,y+start]
            if key=='stride':
                if 'check' in item:item['check']['span']=[u+start for u in item['check'].get('span',[x,y])]
                for name in ('heading','RL','LL','RA','LA'):
                    if name not in item:continue
                    for row in item[name]:row[0]+=start
                for row in item['heading']:row[1]+=angle
                if isinstance(item.get('carry'),list):item['carry']=[u+start for u in item['carry']]
            if key in ('support','stance','brace','stride'):
                # A still pose before the entrance or after a landing must keep its plant.
                if not x and not item.get('fade',[0,0])[0]:
                    if key in ('brace','stance'):item.setdefault('anchor',x)
                    item['span'][0]=0
                if y==flow['end'] and not item.get('fade',[0,0])[1]:
                    item['span'][1]=end
            if 'anchor' in item:item['anchor']+=start
            for row in item.get('load',[]):row[0]+=start
            for row in item.get('swingClearance',[]):row[0]+=start
            if 'pole' in item:item['pole']=(rot(y=angle)[:3,:3]@item['pole']+origin).tolist()
    flow['end']=end
    if 'basis' in ch:
        # The first rotation in YXZ is stage yaw. Compose it with every bank.
        for row in ch['basis']:row[2]+=angle
    else:
        flow.setdefault('basis',[0,0,0])[1]+=angle
    out['markers']={name:t+start/rate for name,t in out.get('markers',{}).items()}
    for row in ch['travel']:row[1:]=(rot(y=angle)[:3,:3]@row[1:]+origin).tolist()
    return out

def study(out,first='Greeter',second='Runner',kindA='R6',kindB='R6'):
    if not first.isidentifier() or not second.isidentifier() or first==second:raise ValueError('Give each actor a distinct role')
    out.mkdir(parents=True,exist_ok=True)
    a=place(clip('Signal'),kindA,138,[6.4,0,-1],0,70)
    b=place(clip('VaultStep'),kindB,-93,[-7.3,0,-1.4],13,70)
    # Acknowledge the other actor before launching and look back as the hand drops.
    b['flow']['channels']['head'][:0]=[[0,-7,-32,2],[5,9,8,3],[10,2,4,0]]
    a['flow']['channels']['head'].extend([[64,-2,5,-3],[70,3,2,1]])
    save(out/(first+'.motion.json'),a);save(out/(second+'.motion.json'),b)
    save(out/'Direction.json',dict(rate=30,end=70,cast={first:kindA,second:kindB},
        framingChecks=[dict(actor=n,margin=.035) for n in (first,second)],
        shots=[dict(name='Arrival',purpose='See who notices first and where the runner lands',start=0,
                   target=[[0,0,5.86,0]],camera=[[0,0,-5,0,32,14.5,.50,.50]],
                   watch=[dict(actor=n,joint='Head') for n in (first,second)])]))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--roles',nargs=2,default=['Greeter','Runner'])
    p.add_argument('--rigs',nargs=2,choices=['R6','R15'],default=['R6','R6'])
    a=p.parse_args();study(a.folder,*a.roles,*a.rigs)
