"""Render synchronized, fixed-axis reviews from exported actor keys, without effects."""
from pathlib import Path
import argparse,math
import numpy as np
from PIL import Image, ImageDraw
from footwork import encode,font
from flow_reel import load
from view import Render,world

shots=[
 ('Idle','Ready',-18,6.7,1),
 ('SprintBurst','Launch   /   four strides   /   brake',-86,7,1),
 ('SprintTurn','Banked turn',-27,7.6,1),
 ('SlideDodge','Low sliding dodge',15,7.25,1),
 ('Rush','Jab   /   cross   /   kick',-51,7.6,1),
 ('Tempest','Backflip   /   double jump   /   three kicks',-58,9.8,1),
 ('Brace','Absorb the landing',-35,7.5,1),
 ('Wince','Protect the chest   /   recover',-40,6.9,1),
 ('SprintBurst','Push and catch',-90,7,.5),
 ('SlideDodge','Weight transfer',0,7.5,.5),
 ('Rush','Shoulder lead and recovery',-72,7.6,.5),
 ('Tempest','Tuck   /   extend   /   land',-31,10,.5),
 ('Wince','Fold and settle',-77,7.1,.5)]

def render(folder,out,clips=shots,still=False):
    w,h=(480,380) if still else (800,640)
    r=Render(w,h)
    if still:sheet=Image.new('RGB',(w*2,h*len(clips)),(15,15,25))
    else:
        size=(1600,840);writer=encode(out,size,60)
        label,body,small=font(32),font(26),font(20)
    try:
        for j,(name,title,az,span,speed) in enumerate(clips):
            pair=[load(folder,name,k) for k in ('R6','R15')]
            duration=pair[0][1].ts[-1]
            if abs(pair[1][1].ts[-1]-duration)>1e-5:raise ValueError(name+' clocks')
            u=math.radians(az)
            times=[min(duration,.35 if name=='SlideDodge' else duration*.46)] if still else np.arange(round(duration*60/speed))*speed/60
            for t in times:
                if not still:
                    img=Image.new('RGB',size,'#0c101d')
                    pen=ImageDraw.Draw(img)
                    pen.text((32,14),'R6',font=label,fill='#6bdaff')
                    pen.text((32,54),'RIGID LIMBS',font=small,fill='#a2b1cc')
                    pen.text((834,14),'R15',font=label,fill='#ffbc81')
                    pen.text((834,54),'ARTICULATED',font=small,fill='#a2b1cc')
                    pen.text((1565,44),f'{speed:g}x     /     {t:04.2f} s',font=body,anchor='rm',fill='#e6e7f0')
                    pen.text((32,790),title,font=label,anchor='lm',fill='#f4f4ff')
                    pen.text((1565,790),f'KYRONIX    /    MOTION STUDIES     {j+1:02}   /   {len(clips):02}',font=small,anchor='rm',fill='#b5bbd8')
                for side,(g,actor) in enumerate(pair):
                    W=actor.sample(t)
                    pin=W['HumanoidRootPart'][:3,3].copy()
                    floor=pin.copy();floor[1]=0
                    if name in ('Tempest','Backflip','Frontflip','DoubleJump','AerialTwist','Tornado'):
                        pin[1]=2.55+max(0,pin[1])*.91
                    elif name in ('Stairs','Incline','Climb','LedgeGrab','WallRun'):pin[1]+=2.6
                    else:pin[1]=2.65
                    eye=pin+np.array([math.sin(u),.11,-math.cos(u)])*span*1.99
                    frame=r.draw([world(g,W)],eye,pin,29,foot=floor,env="floor")
                    if still:sheet.paste(frame,(w*side,j*h))
                    else:img.paste(frame,(w*side,96))
                if not still:
                    pen.line((800,96,800,736),fill='#171927',width=4)
                    pen.rectangle((0,736,1599,739),fill='#303650')
                    pen.rectangle((0,736,int(1599*t/duration),739),fill='#a59cff')
                    writer.stdin.write(img.tobytes())
        if still:sheet.save(out)
    finally:
        if not still:
            writer.stdin.close()
            if writer.wait():raise RuntimeError('Encoder failed')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--sheet',action='store_true')
    p.add_argument('--moves',nargs='+')
    p.add_argument('--angles',type=float,nargs='+')
    p.add_argument('--speed',type=float,choices=(.25,.5,1.0))
    from mechanics import plan,TIERS
    p.add_argument('--tier',choices=TIERS)
    a=p.parse_args()
    clips=[(m,m,-40,9,1) for m in a.moves] if a.moves else shots[:8] if a.sheet else shots
    views=[(m,title,angle,span,a.speed or speed) for m,title,az,span,speed in clips for angle in (a.angles or [az])]
    if a.tier:
        policy=plan(a.tier)
        views=[(m,title+'   /   '+str(angle)+' deg',angle,span,rate)
               for m,title,az,span,speed in clips for angle in (a.angles or policy['angles'])
               for rate in ([a.speed] if a.speed else [1] if a.sheet else policy['speeds'])]
    render(a.folder,a.out,views,a.sheet)
