"""Cinematic and dual-rig playback from the exported character and per-sample motion."""
from view import *
from PIL import ImageDraw,ImageFont
from scipy.interpolate import PchipInterpolator
import imageio_ffmpeg,sys,json,subprocess
from pathlib import Path
from functools import lru_cache
root=Path(sys.argv[1])
fxfile=root/'Cuts.json'
if not fxfile.exists() and len(sys.argv)>3:
 sys.path.insert(0,str(Path(sys.argv[3])/'kit'/'production'))
 import geometry
 fxfile.write_text(json.dumps([geometry.geom(dict(shape='orbitCut',width=.042,sweep=4.8,pitch=.5,phase=3)),geometry.geom(dict(shape='breaker',width=.9,count=13))]))
def tris(g):return np.array(g['vertices'])[g['triangles']].reshape(-1,3)
if fxfile.exists():arc,burst=map(tris,json.loads(fxfile.read_text()))
else:
 a=np.linspace(0,4.9,80)
 arc=np.array([[math.cos(a[j]),math.sin(a[j]),.02*s] for i in range(79) for j,s in [(i,-1),(i,1),(i+1,1),(i,-1),(i+1,1),(i+1,-1)]])
 burst=arc
def read(k):
 d=json.loads((root/'Cast'/k/'Character.json').read_text())
 return geom(d['parts']),[{n:mat(c) for n,c in row.items()} for row in d['frames']]
A,fa=read('R15');B,fb=read('R6');O=geom(make('R15','warden',blind=True))
def sample(fs,t):
 x=float(np.clip(t*60,0,len(fs)-1));i=int(x);q=x-i
 if q<1e-6:return fs[i]
 v={}
 for n,a in fs[i].items():
  b=fs[i+1][n];M=T(*(a[:3,3]*(1-q)+b[:3,3]*q))
  r=a[:3,:3];M[:3,:3]=r@Rotation.from_rotvec(q*Rotation.from_matrix(r.T@b[:3,:3]).as_rotvec()).as_matrix()
  pivot=np.array(rig('R15' if len(fs[i])==15 else 'R6')[n][1])
  M[:3,3]+=((1-q)*r+q*b[:3,:3]-M[:3,:3])@pivot;v[n]=M
 return v
def path(t):return travel(clip('Tempest'),t)
def toe(t,idx):
 s=1 if idx!=1 else -1;n='RightFoot' if s>0 else 'LeftFoot'
 return (sample(fa,t)[n]@np.array([s*.46,.2,-.54,1]))[:3]
hits=[1.4,1.7,2.05];centers=[toe(t,i) for i,t in enumerate(hits)]
target=PchipInterpolator([0,.65,1.18,1.4,1.7,2.05,2.36,3.1],[[0,3,-14],[0,3,-14],[0,9.4,-11],*[v-[0,.14,.46] for v in centers],[0,5,-32],[0,3,-49]])
# Presented seconds to choreography seconds. The hit frames stay pinned.
beats=np.array([[0,0],[1.28,.045],[1.89,.22],[2.14,.35],[2.62,.59],[3.18,.89],[3.52,.95],[4.08,1.16],[4.49,1.36],[4.76,1.4],[4.9,1.408],[5.36,1.655],[5.65,1.7],[5.78,1.709],[6.24,1.95],[6.72,2.05],[6.91,2.06],[7.53,2.24],[7.94,2.40],[8.55,2.54],[9.7,2.88],[11,3.1]])
clock=PchipInterpolator(*beats.T)
rng=np.random.default_rng(190)
dust=rng.uniform([-18,.01,-34],[18,22,13],(1350,3))
speeds=rng.normal(size=(265,3));speeds/=np.linalg.norm(speeds,axis=1)[:,None];speeds*=rng.uniform(.25,1.26,(265,1))
col=np.array([.21,.99,1.96]);purple=np.array([.75,.17,1.92])
def effects(t,eye,at):
 d=unit(np.subtract(at,eye));r=unit(np.cross(d,[0,1,0]));u=np.cross(r,d);buf=[]
 def add(p,c):
  buf.append(np.hstack([p,np.broadcast_to(c,p.shape)]))
 def streak(p,tail,width,c):
  side=np.cross(p-tail,d);side/=np.maximum(1e-6,np.linalg.norm(side,axis=1,keepdims=True))
  mid=p*.79+tail*.21;add(np.stack([p,mid+side*width,tail,p,tail,mid-side*width],axis=1).reshape(-1,3),c)
 p=dust+[.16*t,.25*t,0];streak(p,p-u*.064,.015,[.38,.61,1.18])
 for i,(start,center) in enumerate(zip([.35,.95,*hits,2.4],[np.array([0,.14,0]),path(.95)+[0,1.09,0],*centers,np.array([0,.14,-16])])):
  a=t-start;contact=2<=i<=4;life=.235 if contact else .46
  c=purple if i in [1,3] else col
  if -.13<a<life and contact:
   for j in range(4):
    theta=rot(83+j*8,180+810*a+j*18,-19+14*(i-2))[:3,:3]
    v=arc@theta.T*(2.32+j*.13)+path(t)+[0,3.31,.16]
    add(v,c*(1.06-j*.217)*min(1,(a+.13)*10,1-a/life))
  if not 0<=a<life:continue
  q=a/life;w=1-q
  radius=(.25+q**.68*(4.3 if contact else 7.3))
  for j in range(2):
   R=rot(20 if contact else 90,35 if contact else 0,180*j+q*34)[:3,:3]
   add(burst@R.T*radius+center,c*w*w*.63)
   add(arc@R.T*(radius*1.08)+center,c*w*.95)
  vel=speeds.copy()
  if not contact:vel[:,1]=abs(vel[:,1])*.38
  src=center+vel*(radius+.06)
  streak(src,src-vel*(.14+w*.86),.024*w,c*w*1.72)
  if a<.073:
   for size,bright in [(.48,1.7),(.105,3.)]:
    streak(center+speeds[:17]*(size*3),center-speeds[:17]*(size*3),.071*size,c*bright*(1-a/.073))
 # Curling particles collect near the lifting hand and trail each kicking foot
 for i,h in enumerate(hits):
  if h-.18<t<h+.14:
   trail=np.array([toe(t-l,i) for l in np.linspace(0,.136,14)])
   p=trail[np.arange(265)%14]+speeds*.118;streak(p,p-speeds*.23,.025,col*max(0,1-abs(h-t)/.18))
 if t<.36:
  a=t/.36;p=speeds*(2.6-a*1.42)+[0,2.46,0];streak(p,p+speeds*.17,.021,col*(.48+a))
 return np.vstack(buf)
def cinema(R,sec):
 t=float(clock(sec));xyz=path(t);focus=xyz+[0,2.88,0];W=sample(fa,t);actors=[world(A,W)]
 victim=target(t);react=sum(max(0,1-(t-x)/.22) for x in hits if x<=t)
 if t<2.37:
  q=np.array(GUARD,float);q[0]+=react*48;q[5]-=react*78;q[8]-=react*61
  actors.append(world(O,pose(q,'R15'),T(*victim)@rot(0,180)@T(0,-3.4,0)))
 cam=focus.copy();roll=0
 if sec<1.28:
  cam=np.array([0,4.907,0]);eye=cam+[1.62-1.77*sec,.43-sec*.41,-4.14+1.049*sec];roll=-5+4*sec
 elif sec<2.14:
  eye=focus+[6-(sec-1.28)*2,-2.14,-8.5];roll=7
 elif sec<3.52:
  eye=focus+[11.5,-.7-2*(sec-2.14),-3.1+3.4*(sec-2.14)];roll=8-11*(sec-2.14)
 elif sec<4.08:
  eye=focus+[5,-5,8];roll=-14
 elif sec<5.01:
  cam=focus+[0,.04,-1.4];eye=cam+[13-(sec-4.08)*2.8,1,-1];roll=8
 elif sec<5.9:
  cam=focus+[0,0,-1.4];eye=cam+[-10.8,-2.6,3.6];roll=-9
 elif sec<7.53:
  cam=focus+[0,.09,-1.8];eye=cam+[12.6,-2.13+(sec-5.9)*2,4.2-(sec-5.9)*3.6];roll=-5
 elif sec<8.84:
  cam=focus+[0,-.45,0];eye=cam+[-6.7,-1.45,-10.67];roll=4
 else:
  cam=focus+[0,.6+(sec-8.84)*.53,0];eye=cam+[-3.83+1.93*(sec-8.84),-.89,-8.1+1.9*(sec-8.84)]
 a=min([abs(sec-x) for x in [2.14,3.52,4.76,5.65,6.72,7.94]])
 shock=max(0,1-a/.072);flash=max(0,1-a/.21)
 eye=eye+[.101*flash*math.sin(sec*231),.14*flash*math.cos(sec*103),0]
 return R.draw(actors,eye,cam,38,roll,xyz,flash,effects(t,eye,cam),shock*.31)
def font(sz):
 for f in ['C:/Windows/Fonts/arialbd.ttf','DejaVuSans-Bold.ttf']:
  try:return ImageFont.truetype(f,sz)
  except OSError:pass
 return ImageFont.load_default(size=sz)
def review(R,sec):
 t=sec if sec<3.1 else (sec-3.1)*.5
 xyz=path(t);focus=xyz+[0,2.9,0];eye=focus+np.array([10,1.2,-6])
 im=Image.new('RGB',(R.w*2,R.h));d=ImageDraw.Draw(im)
 for i,(G,fs) in enumerate([(B,fb),(A,fa)]):
  panel=R.draw([world(G,sample(fs,t))],eye,focus,38,foot=xyz)
  im.paste(panel,(i*R.w,0));x=i*R.w
  d.text((x+26,22),['R6','R15'][i],font=font(27),fill='#e6f3ff')
  d.text((x+R.w-30,31),'1.0x' if sec<3.1 else '0.5x',font=font(18),anchor='ra',fill='#9adffc')
  d.rectangle((x+29,R.h-28,x+30+int((R.w-60)*t/3.1),R.h-25),fill='#72ddff')
  d.text((x+27,R.h-63),max((v,k) for k,v in dict(MARK,Ready=0).items() if v<=t+1e-6)[1],font=font(20),fill='#ecfaff')
 d.line((R.w,0,R.w,R.h),fill='#14122f',width=3)
 return im
if __name__=='__main__':
 mode=sys.argv[2];large=mode!='proof'
 if not large:
  R=Render(448,252);im=Image.new('RGB',(4*448,4*252))
  for i,t in enumerate([.1,1.15,1.9,2.63,3.51,3.81,4.47,4.82,5.7,6.33,6.84,7.16,7.86,8.26,9.17,10.96]):im.paste(cinema(R,t),(i%4*448,i//4*252))
  im.save(root/'Frames.jpg',quality=93)
 else:
  dual=mode=='review';R=Render(640 if dual else 1280,720)
  dest=root/('Rig comparison.mp4' if dual else 'Tempest.mp4')
  gen=imageio_ffmpeg.write_frames(str(dest),(1280,720),fps=60 if dual else 30,codec='libx264',output_params=['-crf','16','-preset','fast','-movflags','+faststart'],macro_block_size=1,quality=None)
  gen.send(None)
  for i in range(558 if dual else 330):
   im=review(R,i/60) if dual else cinema(R,i/30)
   if i==28 and not dual:im.save(root/'Portrait.png')
   gen.send(im.tobytes())
  gen.close()
