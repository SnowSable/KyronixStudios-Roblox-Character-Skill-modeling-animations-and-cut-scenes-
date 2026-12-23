"""Build a clean editable sprint, or bank it through a turn. Feet drive the curve."""
import argparse
import math
from pathlib import Path
from sprint import sprint

def mirror(flow):
    """Mirror every asymmetric beat, including the shorter contact, without reversing time."""
    c=flow['channels']
    lane=flow['stride'][0]
    for d in (c,lane,flow.get('release',{})):
        for part in ('L','A','LTip','ATip'):
            r,l='R'+part,'L'+part
            if r in d:d[r],d[l]=d[l],d[r]
    for name,rows in c.items():
        columns={'body':(2,3),'head':(2,3),'waist':(2,3),'tilt':(1,),
                 'travel':(1,),'RA':(1,3),'LA':(1,3)}.get(name,(2,3))
        for row in rows:
            for i in columns:row[i]=-row[i]
    for key in ('RA','LA','RL','LL'):
        for row in lane.get(key,[]):
            row[2]*=-1
            row[3]*=-1
        for row in flow.get('release',{}).get(key,{}).get('keys',[]):row[1]*=-1
    for plant in flow['stance']:
        plant['sides']=['Left' if side=='Right' else 'Right' for side in plant['sides']]

def steer(flow,heading,turn,spacing):
    end=flow['end']
    c=flow['channels']
    lane=flow['stride'][0]
    # Arrive on the old bearing, leave on the new one. Track direction in
    # stage coordinates. Let the head sight the bend before the torso banks.
    def yaw(t):
        u=min(1,max(0,(t-5)/(end-10)))
        return heading+turn*(3-2*u)*u*u
    lane['heading']=[[t,yaw(t)] for t in range(0,end+1,2)]
    c['basis']=[[t,0,angle,0] for t,angle in lane['heading']]
    for row in c['body']:
        t=row[0]
        row[3]+=.62*(yaw(t+4)-yaw(t-4))
    for row in c['head']:
        t=row[0]
        row[2]+=.93*(yaw(t+5)-yaw(t))
    x=z=0
    keys=c['travel']=[[0,0,0,0]]
    for t in range(0,end,8):
        for f in range(t,t+8):
            angle=math.radians(yaw(f+.5))
            x-=spacing*math.sin(angle)/8
            z-=spacing*math.cos(angle)/8
        keys.append([t+8,x,0,z])

def running(steps=6,spacing=3.48,heading=0.,turn=0.,lead='right',speed=1.,lift=1.):
    """Positive yaw turns toward stage -X. Speed is a cadence factor, not studs/s."""
    doc=sprint(steps,spacing)
    if (lead not in ('left','right') or not all(map(math.isfinite,(heading,turn,speed,lift)))
        or not .5<=speed<=1.5 or not .6<=lift<=1.6):
        raise ValueError('Choose a lead, finite angles, 0.5–1.5 cadence, and 0.6–1.6 flight scale')
    if turn and (steps<4 or abs(turn)>16*(steps-1)):
        raise ValueError('Spread the change of heading over more steps or author a planted pivot')
    for variant in (doc,doc['rigs']['R15']):
        f=variant['flow']
        if lead=='left':
            mirror(f)
            variant['markers']={k.replace('_R','_X').replace('_L','_R').replace('_X','_L'):t
                                for k,t in variant['markers'].items()}
        if turn or heading:steer(f,heading,turn,spacing)
        for item in f['air']:item['height']*=lift
        f['stride'][0]['check']['maxAir']/=speed
    if turn:doc['loop']=False
    if speed!=1:
        from posing import warp
        seconds=steps*8/30
        doc=warp(doc,[[0,0],[seconds,seconds/speed]])
    return doc

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--steps',type=int,default=6)
    p.add_argument('--spacing',type=float,default=3.48,help='planned studs per catch, before foot fitting')
    p.add_argument('--heading',type=float,default=0.,help='degrees, 0 faces -Z')
    p.add_argument('--turn',type=float,default=0.,help='total degrees to bank, left positive')
    p.add_argument('--lead',choices=['left','right'],default='right')
    p.add_argument('--speed',type=float,default=1.,help='authoring cadence multiplier')
    p.add_argument('--lift',type=float,default=1.,help='relative flight height')
    args=vars(p.parse_args())
    out=args.pop('output')
    from build import save
    save(out,running(**args))
