"""Two synchronized rig views decoded from the vault's exported keyframes and root paths."""
import argparse,math,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from duet import dummy,decode
from direction import Actor
from motion import mat
from view import Render,geom,world
from footwork import encode,font

def load(folder,name,rig):
    h,parts,links=dummy(rig,False)
    geometry=geom(parts)
    for n,(v,normal,c) in geometry.items():
        # Near and far limbs differ in value so crossing feet stay distinguishable.
        mask=(c[:,0]>.8)&(c[:,1]<.5)
        rgb=np.array([.095,.52,.76] if rig=='R6' else [1.,.57,.25])
        level=.50 if 'Left' in n else .89 if 'Torso' in n else 1.
        c[mask]=rgb*level
        if 'Leg' in n or 'Foot' in n:
            c[mask]*=.81
            c[mask&(v[:,1]<.4)]=[.14,.17,.33]
        if 'Hand' in n or 'Arm' in n:c[mask&(v[:,1]<2.38)]=[.98,.89,.72]
    J={n:mat(d['bind'])for n,d in links.items()}
    return geometry,Actor(links,decode(folder/rig,name,h,J))

moves=[('Sprint','Low sprint',-90,6.64,[1,4,6,9,12]),
       ('SprintBurst','Load, sprint and brake',-62,7.15,[0,8,13,53,60]),
       ('SprintTurn','Bank through a corner',-19,7.23,[1,16,32,48,61]),
       ('Wince','Guard and fold',6,6.64,[4,10,23,31,46]),
       ('Drive','Lift, catch and push',-63,7.44,[2,6,11,14,17]),
       ('Coil','Compress and rise',-41,6.95,[2,10,14,20,30]),
       ('VaultStep','Take off and land',-44,11.86,[7,13,21,33,40]),
       ('Signal','Lead with the eyes',-21,7.33,[8,16,25,35,45])]

def preview(folder,out,smear=False,compare=False):
    from sprint_wind import exchanges,wind
    studies=moves[:1] if compare else moves
    still=out.suffix.lower() in ('.jpg','.png')
    w=800;h=640
    r=Render(w,h)
    if still:
        sheet=Image.new('RGB',(5*210,len(studies)*2*168),'#121420')
    else:
        size=(1604,820);writer=encode(out,size,60)
        big,mid,small=font(36),font(29),font(24)
    try:
        for i,(name,title,az,span,frames) in enumerate(studies):
            rigs=('R6','R6') if compare else ('R6','R15')
            if compare:title='Change of lead'
            actors=[load(folder,name,n) for n in rigs]
            cues=[exchanges(json.loads((folder/k/(name+'.events.json')).read_text())) for k in rigs] if name=='Sprint' and (smear or compare) else []
            duration=actors[0][1].ts[-1]
            if abs(duration-actors[1][1].ts[-1])>.0001:raise ValueError('Rig clocks disagree')
            for speed in ([1.] if still else [1.,.25 if compare else .5]):
                times=np.array(frames)/30 if still else np.arange(round(duration*60/speed))*speed/60
                for j,t in enumerate(times):
                    if not still:
                        grid=Image.new('RGB',size,'#10121d');pen=ImageDraw.Draw(grid)
                        pen.text((30,26),title,font=big,fill='white')
                        pen.text((1572,35),'%s     /     %gx     /     Frame %04.1f'%(name,speed,30*t),anchor='ra',font=small,fill='#d3cfe9')
                        pen.text((30,754),'R6    /    Clean' if compare else 'R6',font=mid,fill='#80dcec')
                        pen.text((836,754),'R6    /    Optional wind' if compare else 'R15',font=mid,fill='#ffb784')
                        pen.rectangle((0,731,int(1604*t/duration),735),fill='#c1baff')
                    for k,(g,actor) in enumerate(actors):
                        W=actor.sample(t)
                        pin=W['HumanoidRootPart'][:3,3].copy()
                        pin[1]=span*.42
                        u=math.radians(az)
                        eye=pin+np.array([math.sin(u),.13,-math.cos(u)])*span*1.94
                        accent=wind(pin,t,cues[k]) if cues and (k or not compare) else None
                        im=r.draw([world(g,W)],eye,pin,29,foot=(pin[0],0,pin[2]),fx=accent)
                        if still:sheet.paste(im.resize((210,168),Image.Resampling.LANCZOS),(j*210,(2*i+k)*168))
                        else:grid.paste(im,(k*804,90))
                    if not still:writer.stdin.write(grid.tobytes())
        if still:sheet.save(out,quality=96)
    finally:
        if not still:
            writer.stdin.close()
            if writer.wait():raise RuntimeError('Video encode failed')

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path);cli.add_argument('out',type=Path)
    group=cli.add_mutually_exclusive_group()
    group.add_argument('--smear',action='store_true',help='Enable short white exchange strokes on both Sprint studies')
    group.add_argument('--compare-smear',action='store_true',help='Show the same R6 run clean and with wind, then at quarter speed')
    a=cli.parse_args()
    preview(a.folder,a.out,a.smear,a.compare_smear)
