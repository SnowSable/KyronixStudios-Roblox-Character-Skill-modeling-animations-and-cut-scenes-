"""Fixed-view review from the actual XML keyframes and separate travel samples."""
import argparse,json,subprocess
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from PIL import Image,ImageDraw,ImageFont
from view import Render,geom,world
from motion import mat,T,rot,I
from duet import decode

def sample(frames,h,t):
    # Interpolate local transforms at the joint, never lerp a rendered image.
    times=np.array([f[0] for f in frames])
    j=np.clip(np.searchsorted(times,t),1,len(times)-1)
    a,b=frames[j-1:j+1];u=np.clip((t-a[0])/(b[0]-a[0]),0,1)
    W={'HumanoidRootPart':I}
    for n,(p,v) in h.items():
        A,B=[np.linalg.inv(f[1][p])@f[1][n]@T(*v) for f in (a,b)]
        local=T(*((1-u)*A[:3,3]+u*B[:3,3]))
        delta=Rotation.from_matrix(A[:3,:3].T@B[:3,:3]).as_rotvec()
        local[:3,:3]=A[:3,:3]@Rotation.from_rotvec(delta*u).as_matrix()
        W[n]=W[p]@local@T(*-np.array(v))
    return W,T(*((1-u)*a[2]+u*b[2]))

class Pair:
    def __init__(self,folder):
        load=lambda f:json.loads((folder/f).read_text())
        self.label=folder.name+'   /   '+folder.parent.name.upper()
        data=load('Character.json');h=self.h=data['h']
        J={n:mat(d['bind']) for n,d in load('MotionBind.json').items()}
        self.A=decode(folder,'TurnKick',h,J);self.B=decode(folder,'Breakfall',h,J)
        self.origin=mat(load('Checks.json')['pair']['originB'])
        self.red=geom(data['parts']);self.blue=geom(data['parts'])
        for group,tint,trim in [(self.red,[1,.24,.16],[1,.72,.32]),(self.blue,[.23,.51,.89],[.68,.86,1])]:
            for _,_,c in group.values():
                primary=(c[:,0]>.9)&(c[:,1]<.4)
                accent=(c[:,0]>.9)&(c[:,1]>.6)&(c[:,2]<.5)
                c[primary]=tint;c[accent]=trim
    def draw(self,R,t,view=0):
        a,p=sample(self.A,self.h,t);b,q=sample(self.B,self.h,t)
        mid=self.origin[:3,3]*.5+[0,2.8,-.73]
        eye=mid+np.array([[14,2.5,1.4],[10,3,-10],[1,4,-14]][view])
        scene=[world(self.red,a,p),world(self.blue,b,self.origin@q)]
        floor=np.array([[x*100,0,z*100,0,1,0,-1,0,0] for x,z in [(-1,1),(1,1),(1,-1),(-1,1),(1,-1),(-1,-1)]])
        return R.draw(scene+[floor],eye,mid,fov=30,env=False)

def font(size):
    for f in ('segoeuib.ttf','DejaVuSans-Bold.ttf'):
        try:return ImageFont.truetype(f,size)
        except OSError:pass
    return ImageFont.load_default(size=size)

def reel(root,proof):
    R=Render(800,450)
    pairs=[Pair(root/style/k) for style in ('Plain','Fitted') for k in ('R6','R15')]
    def draw(t,view=0,speed=''):
        out=Image.new('RGB',(1612,988),'#0a101d');g=ImageDraw.Draw(out)
        g.text((21,14),'TURNING KICK    /    CONTACT STUDY',font=font(25),fill='#ecf4ff')
        g.text((1584,15),f'{speed}      {t:.3f} s',font=font(23),fill='#ffdc88',anchor='rt')
        for i,pair in enumerate(pairs):
            x=i%2*812;y=i//2*460+63
            out.paste(pair.draw(R,t,view),(x,y))
            g.text((x+19,y+13),pair.label,font=font(18),fill='#f7f8ff')
        return out
    if proof:
        for i in range(3):draw(.50,i).save(root/f'Contact-{i}.jpg',quality=95)
        for i,pair in enumerate(pairs):
            sheet=Image.new('RGB',(1440,810))
            for j,t in enumerate([0,.16,.32,.45,.5,.625,.74,.91,1.2]):
                sheet.paste(pair.draw(R,t).resize((480,270)),(480*(j%3),270*(j//3)))
            sheet.save(root/f'Poses-{i}.jpg',quality=94)
        return
    import imageio_ffmpeg
    proc=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1612x988','-r','60','-i','-','-c:v','libx264','-threads','4','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(root/'Exchange.mp4')],stdin=subprocess.PIPE)
    try:
        for speed,angle,label in [(1,0,'1x   /   SIDE'),(.25,0,'0.25x   /   SIDE'),(1,1,'1x   /   THREE-QUARTER'),(.25,1,'0.25x   /   THREE-QUARTER')]:
            for i in range(round(72/speed)):
                proc.stdin.write(draw(i*speed/60,angle,label).tobytes())
    finally:
        proc.stdin.close()
        if proc.wait():raise RuntimeError('Encoding failed')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('--proof',action='store_true')
    args=p.parse_args();reel(args.root,args.proof)
