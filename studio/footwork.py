"""Review a compiled run from two tracking cameras with fixed axes, height and lens."""
import argparse,subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from direction import camera
from stage import Stage
from take import cast_files

def font(size):
    for family in ('DejaVuSans.ttf','arial.ttf','Helvetica.ttf'):
        try:return ImageFont.truetype(family,size)
        except OSError:pass
    return ImageFont.load_default(size=size)

def encode(file,size,fps):
    return subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24',
      '-s','%dx%d'%size,'-r',str(fps),'-i','-','-an','-vf','scale=out_color_matrix=bt709:out_range=tv',
      '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-pix_fmt','yuv420p',
      '-c:v','libx264','-crf','15','-preset','fast','-movflags','+faststart',str(file)],stdin=subprocess.PIPE)

def fit_view(d,sources,views,segments,aspect=958/810):
    """Bound the projected hair, soles and clothes for a fixed 22 degree tracking lens."""
    from silhouette import geometry
    from motion import rot
    bounds=[]
    tan=np.tan(np.radians(11))
    for role,yaw in views:
        actor=d.cast[role]
        hulls=geometry(sources[role],actor.links)
        root='Torso' if 'Torso' in actor.links else 'LowerTorso'
        axes=rot(y=yaw)[:3,:3]
        times=set()
        for a,b,speed in segments:
            if not 0<=a<b<=d.end or speed<=0:raise ValueError('Check segment and speed')
            times.update(actor.ts[(actor.ts>=a/d.rate)&(actor.ts<=b/d.rate)]*d.rate)
            times.update(np.linspace(a,b,1+int(np.ceil((b-a)*60/(d.rate*min(1,speed))))))
        for f in sorted(times):
            W=d.pose(role,f)
            origin=actor.point(W,root)*[1,0,1]
            pts=np.vstack([cloud@W[n][:3,:3].T+W[n][:3,3]-origin for n,cloud in hulls.items()])@axes
            x,y,z=pts.T
            pad=z*tan*.88
            bounds.append([min(y-pad),max(y+pad),max(abs(x)/aspect+pad)])
    low,high,side=np.asarray(bounds).T
    center=(min(low)+max(high))*.5
    span=2*max(max(high)-center,max(side))/.88
    return float(center),float(span)

def show(opt):
    R=Stage(opt.folder,cast_files(opt.actor),1440,2)
    d=R.d
    if opt.role not in d.cast or (opt.partner and opt.partner not in d.cast):raise ValueError('Select a role from this take')
    if abs(d.aspect-16/9)>.0001:raise ValueError('Use a 16:9 review take')
    if opt.partner and opt.prop:raise ValueError('Check hand-held props in a single actor view')
    if opt.partner==opt.role:raise ValueError('Select two distinct actors')
    views=[(opt.role,'Profile',270+opt.heading),(opt.role,'Front',180+opt.heading)]
    if opt.partner:
        views=[(opt.role,opt.role,90+opt.heading),(opt.partner,opt.partner,136+opt.heading)]
    if opt.fit or opt.partner:
        opt.height,opt.span=fit_view(d,cast_files(opt.actor),[(role,angle) for role,_,angle in views],opt.segment)
        print('Tracking height',round(opt.height,3),'span',round(opt.span,3))
    orig=d.at
    if opt.prop and opt.prop not in d.props:raise ValueError('Name a prop in the take')
    banks={role:{k:v for k,v in R.batches.items() if k[0]==role or k==(None,opt.prop)} for role,_,_ in views}
    def fixed(f,locked,shot):
        w,p,_=orig(f)
        pt=performer.point(w[role],root)
        pt[1]=opt.height
        for name in w:
            if name!=role:
                w[name]={bone:M.copy() for bone,M in w[name].items()}
                for M in w[name].values():M[1,3]+=10000
        if f<opt.grab and opt.prop:p[opt.prop][1,3]+=10000
        return w,p,camera(pt,[yaw,0,0,22,opt.span,.5,.5],d.aspect)
    d.at=fixed
    size=(1920,974)
    title,caption=font(30),font(25)
    writer=encode(opt.out,size,60)
    try:
        for a,b,speed in opt.segment:
            if not 0<=a<b<=d.end or speed<=0:raise ValueError('Check the playback interval and speed')
            for i in range(round((b-a)*60/(d.rate*speed))):
                f=a+i*d.rate*speed/60
                grid=Image.new('RGB',size,(14,14,24))
                draw=ImageDraw.Draw(grid)
                for index,(role,label,yaw) in enumerate(views):
                    performer=d.cast[role]
                    root='Torso' if 'Torso' in performer.links else 'LowerTorso'
                    R.batches=banks[role]
                    pixels=Image.frombytes('RGB',R.dim,R.render(f,locked=True,plain=True)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                    x=index*962
                    center=R.dim[0]//2
                    grid.paste(pixels.crop((center-479,0,center+479,810)),(x,79))
                    draw.text((x+34,20),label,fill='white',font=title)
                draw.text((1883,24),'%s    /    %gx    /    Frame %05.1f'%('Footwork' if opt.partner else opt.role,speed,f),font=caption,anchor='ra',fill='#cec9ec')
                for index,owner in enumerate([opt.role,opt.partner] if opt.partner else [opt.role]):
                    performer=d.cast[owner]
                    W=d.pose(owner,f)
                    start=index*962
                    draw.text((start+35,920),'Ground contact',font=caption,fill='#c6bfdc')
                    for j,side in enumerate(('Left','Right')):
                        leg=side+(' Leg' if 'Torso' in performer.links else 'Foot')
                        M=W[leg]
                        y=float(np.min(np.asarray(performer.links[leg]['sole'])@M[1,:3])+M[1,3])
                        x=start+276+j*240
                        colour='#72ead5' if abs(y)<=.025 else '#ff827e' if y<-.025 else '#57546a'
                        draw.ellipse((x,923,x+21,944),fill=colour)
                        draw.text((x+40,920),side+' boot',font=caption,fill='#f6f3ff')
                if not opt.partner:
                    draw.text((1883,920),'Fixed angles    /    No camera roll or motion blur',anchor='ra',font=caption,fill='#c6bfdc')
                draw.rectangle((0,891,1920*(f-a)/(b-a),894),fill='#a894ff')
                writer.stdin.write(grid.tobytes())
    finally:
        writer.stdin.close()
        if writer.wait():raise RuntimeError('Video encode failed')

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('--actor',action='append',required=True)
    cli.add_argument('--role',required=True)
    cli.add_argument('--fit',action='store_true',help='Measure a fixed span for both views from the dressed rig')
    cli.add_argument('--partner',help='Compare one actor per panel on the same clock, using an automatic fit')
    cli.add_argument('--prop')
    cli.add_argument('--grab',type=float,default=0.)
    cli.add_argument('--heading',type=float,default=0.)
    cli.add_argument('--height',type=float,default=3.1)
    cli.add_argument('--span',type=float,default=8.0)
    cli.add_argument('--segment',type=float,nargs=3,action='append',metavar=('START','END','SPEED'),required=True)
    show(cli.parse_args())
