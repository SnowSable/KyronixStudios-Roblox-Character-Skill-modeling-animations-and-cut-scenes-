"""Build six-view pose strips directly from paired R15 sequences, on their own clock."""
from pathlib import Path
import json,io,hashlib
from library import write_changed

def rebuild(v,check=False):
    import numpy as np
    from PIL import Image,ImageDraw
    from take import load_actor
    from motion import rot
    base=v/'Animation/Reference Library/R15'
    rows=[];page=['# R15 motion library','','[[Start Here|Home]] / [[Animation/Reference Library/R15/Guide|Fit to your character]] / [[Index/Beat comparisons|Compare with R6]]','',
      'Read each strip from left to right. The pelvis stays centered. Gold marks the head, teal the right side and coral the left. Lines join real exported pivots. Check travel, balance and overlaps on a dressed rig.',
      '']
    for family in ('Practice','Performances','Movement Transitions'):
        folder=v/'Animation'/family/'R15'
        page.extend(['## '+family,''])
        for p in sorted(folder.glob('*.motion.json')):
            n=p.name[:-12]
            ev=folder/(n+'.events.json');clip=folder/(n+'.rbxmx')
            sig=hashlib.sha256()
            for file in [ev,clip,folder/'MotionBind.json',p]:sig.update(file.read_bytes())
            events=json.loads(ev.read_text())
            slot=base/'Sheets'/family/(n+'.png')
            row=dict(name=n,collection=family,duration=events['duration'],cues=events['markers'],source=p.relative_to(v).as_posix(),strip=slot.relative_to(v).as_posix(),fingerprint=sig.hexdigest())
            rows.append(row)
            page.extend(['### '+n,'',f"[[{row['source']}|Fitted source]] / [[{clip.relative_to(v).as_posix()}|Sequence]] / {row['duration']:.3f} s",'',f"![[{row['strip']}]]",''])
            if check:
                if not slot.is_file():raise ValueError('Missing R15 strip '+n)
                continue
            a=load_actor(folder,n,'R15')
            img=Image.new('RGB',(1200,228),'#13182a');pen=ImageDraw.Draw(img)
            M=rot(8,-39)[:3,:3]
            for j,s in enumerate(np.linspace(0,a.ts[-1],6)):
                W=a.sample(s);pts={k:M@(W[k][:3,:3]@a.p[h]+W[k][:3,3]-a.point(W,'LowerTorso')) for h,k in enumerate(a.names)}
                def xy(p):return (100+j*200+26*p[0],105-26*p[1])
                pen.line([j*200,0,j*200,228],'#38435b',1)
                for k in sorted(pts,key=lambda x:pts[x][2]):
                    p0=pts[k];q=pts.get(a.links[k]['parent'],p0)
                    col='#37d5bd' if 'Right' in k else '#ff9372' if 'Left' in k else '#b0c3ff'
                    pen.line([xy(q),xy(p0)],col,9)
                    if k.endswith(('Foot','Hand')):
                        pen.line([xy(p0),xy(M@(a.point(W,k)-a.point(W,'LowerTorso')))],col,7)
                    x,y=xy(p0);r=4
                    if k=='Head':
                        x,y=xy(M@(a.point(W,k)-a.point(W,'LowerTorso')));r=12;col='#ffd37a'
                    pen.ellipse((x-r,y-r,x+r,y+r),fill=col)
                pen.text((j*200+12,202),f'{s:.3f} s',fill='#d8dded')
            b=io.BytesIO();img.save(b,format='PNG')
            slot.parent.mkdir(parents=True,exist_ok=True)
            if not slot.exists() or slot.read_bytes()!=b.getvalue():slot.write_bytes(b.getvalue())
    if not rows:raise ValueError('No fitted R15 studies')
    for p,s in [(base/'Browse.md','\n'.join(page)),(base/'Records.json',json.dumps(rows,indent=1))]:
        if check:
            if p.read_text(encoding='utf8')!=s:raise ValueError('Stale native R15 library')
        else:write_changed(p,s)
    print('R15 motions',len(rows))

