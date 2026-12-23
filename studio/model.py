"""Build closed profile meshes in bind space. Each triangle uses a swatch from the same atlas."""
import numpy as np, math
from motion import rig
from PIL import Image,ImageDraw
PALETTE='282439 40395e 18172a 63588c 131322 f5cbb0 d18c83 391e30 f6f5ff d7d5f7 a9a2d5 ffffff 28cdfb 1668ba 090e24 f6b969 855038 c6c5dd 6946be 322147 ed4931 570e2e 271835 ffe8ac'.split()
def atlas(path,palette=PALETTE):
 im=Image.new('RGB',(512,512));d=ImageDraw.Draw(im)
 for i,c in enumerate(palette):
  x=i%8*64;y=i//8*64
  d.rectangle((x,y,x+63,y+63),fill='#'+c)
 im.save(path)
class Shape:
 def __init__(self):self.parts={}
 def shell(self,n,rings,c,rev=False):
  p=self.parts.setdefault(n,[[],[],[]]);v,f,m=p;N=len(rings[0]);a=len(v)
  v.extend(np.reshape(rings,(-1,3)).tolist())
  def face(i,j,k,col):
   f.append([i,k,j] if rev else [i,j,k]);m.append(int(col))
  for i in range(len(rings)-1):
   for j in range(N):
    x=a+i*N+j;y=a+i*N+(j+1)%N
    color=c(i,j) if callable(c) else c
    face(x,x+N,y+N,color);face(x,y+N,y,color)
  for i in range(1,N-1):
   b=a+(len(rings)-1)*N
   face(a,a+i,a+i+1,c(0,0) if callable(c) else c)
   face(b,b+i+1,b+i,c(len(rings)-2,0) if callable(c) else c)
 def profile(self,n,rows,c,N=12,power=.8):
  rings=[]
  for row in rows:
   y,x,z,w,d,*rest=row
   def pt(j):
    a=2*math.pi*j/N
    f=lambda u:math.copysign(abs(u)**power,u)
    return [x+w*f(math.sin(a)),y+(rest[0]*math.sin(a) if rest else 0),z-d*f(math.cos(a))]
   rings.append([pt(j) for j in range(N)])
  self.shell(n,rings,c)
 def strand(self,n,pts,rad,c,N=6,flat=.63,axis=(0,0,1)):
  pts=np.array(pts,float);rings=[];last=None
  for i,(p,r) in enumerate(zip(pts,rad)):
   t=pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)];t/=np.linalg.norm(t)
   u=np.cross(t,axis if last is None else np.cross(last,t))
   if np.linalg.norm(u)<1e-6:u=np.cross(t,(1,0,0))
   u/=np.linalg.norm(u);last=u;v=np.cross(t,u)
   rings.append([p+r*(math.cos(a)*u+math.sin(a)*flat*v) for a in np.arange(N)*2*math.pi/N])
  self.shell(n,rings,c,True)
def make(kind,design=None,quality='high',blind=False,weapon=False):
 S=Shape();P=S.profile;L=S.strand;b=kind=='R15';tor='UpperTorso' if b else 'Torso';hip='LowerTorso' if b else tor
 if design!="warden":raise ValueError("Palette fixture only. Use painted.py for character work.")
 armor=True;rich=quality in ('high','medium');N={'high':16,'medium':12,'low':8,'mobile':8,'classic':8}[quality]
 trim=15 if armor else 3;h='Head'
 def cloth(i,j):return 1 if j in [2,N-3] and i%3 else (2 if i==0 or j in (N//2,N//2+1) else 0)
 P(hip,[(2.12,0,0,.927,.536,.045),(2.21,0,0,.94,.54,.045),(2.76,0,0,.804,.478),(3.14,0,0,.757,.429)],cloth,N,.68)
 P(tor,[(2.87,0,0,.78,.446),(3.06,0,0,.8,.48,-.045),(3.21,0,0,.79,.46),(3.76,0,0,.979,.529),(4.042,0,0,1.042,.469),(4.19,0,0,.57,.373)],cloth,N,.71)
 P(tor,[(3.01,0,-.47,.047,.019),(3.82,0,-.529,.052,.02),(4.18,0,-.43,.06,.02)],2,6)
 P(tor,[(4.03,0,0,.566,.412),(4.17,0,0,.625,.47,-.035),(4.21,0,0,.583,.457,-.04),(4.46,0,0,.69,.554,.075),(4.5,0,0,.685,.55,.075)],lambda i,j:[0,trim,2,trim][i],N)
 P(h,[(4.1,0,0,.26,.25),(4.65,0,0,.33,.31)],5,10)
 for s,side in [(1,'Right'),(-1,'Left')]:
  A,B,C,D,E,F=[side+i for i in (['UpperArm','LowerArm','Hand','UpperLeg','LowerLeg','Foot'] if b else [' Arm']*3+[' Leg']*3)]
  def part(n,rows,c=cloth,p=.72):P(n,[(y,s*x,z,w,d,s*t[0] if t else 0) for y,x,z,w,d,*t in rows],c,N,p)
  part(A,[(2.946,1.14,0,.301,.311),(3.11,1.14,0,.361,.381,.07),(3.2,1.138,0,.328,.34),(3.94,1.059,0,.402,.445),(4.059,1.037,0,.331,.361,-.075),(4.132,1,0,.181,.232)])
  part(B,[(2.219,1.15,0,.303,.324),(2.36,1.15,0,.35,.351,-.05),(2.46,1.15,0,.331,.337),(2.57,1.15,0,.372,.354,.08),(3.069,1.14,0,.341,.363),(3.21,1.139,0,.26,.264)])
  part(B,[(2.22,1.15,0,.318,.34),(2.30,1.15,0,.332,.346,.03)],2)
  part(C,[(1.84,1.143,-.044,.137,.152),(1.92,1.15,-.075,.203,.216),(2.12,1.15,-.054,.218,.222),(2.3,1.15,0,.176,.173)],4 if armor else 5)
  L(C,[(s*1.066,2.125,-.16),(s*.997,2.018,-.244),(s*.993,1.956,-.19)],[.093,.097,.069],4 if armor else 5,7,1)
  part(D,[(1.18,.46,-.01,.33,.327),(1.35,.46,-.01,.371,.36,-.029),(1.47,.46,0,.345,.36),(2.24,.46,0,.432,.453),(2.59,.46,0,.37,.41)])
  part(E,[(.248,.46,0,.303,.313),(.399,.46,0,.352,.37,.057),(.56,.46,0,.299,.306),(.99,.46,.026,.364,.362),(1.215,.46,0,.328,.342,.048),(1.41,.46,0,.289,.298)],cloth)
  part(F,[(0,.46,-.15,.32,.472),(.085,.46,-.15,.33,.482),(.19,.46,-.148,.325,.458),(.269,.46,-.101,.307,.41),(.355,.46,.004,.276,.264)],lambda i,j:4 if i<2 else 2)
  if rich:
   for n,pts in [(tor,[(.05,3.47,-.515),(.55,3.79,-.505),(.919,4.02,-.321)]),(A,[(1.379,3.98,-.234),(1.365,3.845,-.322),(1.29,3.57,-.38)]),(B,[(1.465,2.89,-.19),(1.399,2.671,-.297),(1.17,2.46,-.352)]),(E,[(.757,1.09,-.198),(.69,.789,-.282),(.572,.532,-.31)])]:
    L(n,[(s*x,y,z) for x,y,z in pts],[.007,.047,.003],trim,4,.42)
  if armor:
   part(A,[(3.65,1.15,0,.445,.46),(3.745,1.15,0,.49,.506),(4.1,1.06,0,.47,.512,-.12),(4.259,1.03,0,.231,.32)],lambda i,j:[15,18,16][i])
   part(B,[(2.31,1.15,0,.36,.38),(2.4,1.15,0,.394,.4),(2.87,1.15,0,.4,.422,.11)],lambda i,j:15 if not i else 19)
   L(h,[(s*.47,5.01,0),(s*.818,5.35,0),(s*1.02,5.97,.09)],[.21,.128,.005],15)
   L(D,[(s*.46,1.1,-.352),(s*.46,1.33,-.36),(s*.46,1.61,-.35)],[.014,.231,.085],16)
 if armor:
  P(hip,[(2.68,0,0,.86,.524),(2.87,0,0,.866,.51)],15,N)
  L(tor,[(0,3.38,-.58),(0,3.745,-.6),(0,4.111,-.549)],[.02,.24,.035],20,6)
 # Angled jaw, temple, upper cranium
 P(h,[(4.362,0,-.19,.178,.252),(4.47,0,-.127,.39,.42),(4.73,0,-.04,.547,.561),(4.99,0,0,.619,.61),(5.32,0,0,.611,.57),(5.545,0,0,.415,.43),(5.62,0,0,.213,.24)],lambda i,j:6 if i==0 or j in range(N//4,N*3//4) else 5,N,.77)
 for s in [-1,1]:
  P(h,[(4.66,.553*s,0,.047,.053),(4.83,.608*s,0,.106,.119),(4.984,.619*s,0,.08,.09)],5,8)
  def face(pts,r,c,n=6):L(h,[(s*x,y,z) for x,y,z in pts],r,c,n,.66)
  if not blind:
   face([(.097,4.904,-.616),(.203,4.929,-.619),(.325,4.946,-.586),(.429,4.998,-.512)],[.01,.083,.069,.004],11,8)
   for rad,z,col in [(.073,-.668,13),(.06,-.69,12),(.027,-.71,14),(.014,-.719,11)]:
    x=.245 if col!=11 else .274;y=4.943 if col!=11 else 4.967
    P(h,[(y+rad*math.sin(a),s*x,z,rad*math.cos(a),rad*.24*math.cos(a)) for a in [-1.49,-.84,0,.84,1.49]],col,10)
   face([(.08,4.926,-.635),(.182,5.011,-.661),(.335,5.015,-.625),(.469,5.047,-.524)],[.004,.017,.022,.002],7)
   face([(.117,4.875,-.642),(.235,4.862,-.642),(.39,4.905,-.577)],[.003,.008,.002],7)
   face([(.081,5.049,-.624),(.253,5.113,-.61),(.401,5.115,-.529)],[.006,.023,.003],10)
 if blind:P(h,[(4.777,0,0,.625,.651),(4.916,0,0,.657,.667,.037),(5.111,0,0,.658,.651,-.035)],lambda i,j:1 if (j+i*2)%7==0 else 4,N)
 L(h,[(-.163,4.613,-.616),(-.071,4.571,-.614),(.055,4.568,-.609),(.166,4.594,-.591)],[.003,.014,.011,.002],7)
 L(h,[(.016,4.814,-.626),(.034,4.735,-.66),(-.021,4.725,-.631)],[.004,.009,.003],6)
 # Crown with swept locks and asymmetric fringe
 hair=[16,15,4,2] if armor else [8,11,9,10]
 P(h,[(5.12,0,0,.638,.628),(5.391,0,0,.723,.681),(5.69,0,0,.539,.54),(5.8,0,0,.23,.28)],hair[0],N)
 # Underlayer at the occiput and a row of tapered nape locks.
 P(h,[(4.645,0,.37,.214,.176),(4.84,0,.325,.478,.314),(5.19,0,.18,.636,.512),(5.4,0,.151,.603,.46)],hair[2],N)
 for j in range(-5,6):
  a=j*.226;X,Z=math.sin(a),math.cos(a)
  L(h,[(X*.51,5.24,Z*.533),(X*.618,4.935,.078+Z*.551),(X*.585,4.611+abs(j)*.033,.14+Z*.462)],[.115,.146,.005],lambda i,k:hair[[0,2,2,3,2,0][k]],6,.66,(X,0,Z))
 rng=np.random.default_rng(98)
 for layer,count in enumerate(([16,17,13] if rich else [10,9,6])):
  for j in range(count):
   a=(j+layer*.49)*math.tau/count;X,Z=math.sin(a),-math.cos(a)
   if layer==0 and Z<-.56:continue
   def p(r,y,t=0):return [r*X-t*Z,y,r*Z+t*X]
   Y=rng.uniform(-.11,.11)
   pts=[ [p(.47,5.41),p(.64,5.18),p(.723,4.994,.057),p(.81,4.76+Y,.148)],
    [p(.16,5.61),p(.481,5.543,.023),p(.716,5.334,.014),p(1.01,5.25+Y,.113)],
    [p(.06,5.54),p(.322,5.762),p(.54,5.731,.073),p(.812,5.607+Y,.169)] ][layer]
   if blind:pts=[p(.39,5.2),p(.578,5.427),p(.629-layer*.17,5.763+Y,.102),p(.929-layer*.31+Y*.45,5.962+Y*1.8+layer*.184,.231+Y*1.9)]
   L(h,pts,[.13,.22,.119,.003],lambda i,k:hair[[0,2,3,2,0,1][k]],6,.68,(X,0,Z))
 if not blind:
  for j,x in enumerate([-.61,-.489,-.374,-.105,.025,.145,.39,.514,.665]):
   y=[4.755,4.858,5.01,4.947,5.04,4.98,5.049,4.875,4.77][j];z=-.765+.49*x*x
   pts=[(.06,5.701,-.274),(x*.521,5.525,-.6+.131*x*x),(x*.83,5.25,z),(x,y,z-.061)]
   L(h,pts,[.111,.177,.126,.003],lambda i,k:hair[[1,0,2,3,2,0][k]],6,.65)
   if rich:L(h,[(a-.013,b,c-.081) for a,b,c in pts[1:]],[.002,.009,.001],hair[2],4)
 L(h,[(0,5.637,0),(.04,5.848,-.08),(-.067,6.02,-.155),(-.243,6.124,-.21)],[.164,.137,.069,.002],hair[0])
 if weapon:
  n='RightHand' if b else 'Right Arm'
  L(n,[(1.15,2.02,.6),(1.15,2.02,-.52)],[.082,.082],16,8,1,(0,1,0))
  L(n,[(.621,2.02,-.427),(1.15,2.02,-.427),(1.679,2.02,-.427)],[.036,.155,.036],15)
  L(n,[(1.15,2.02,-.5),(1.15,2.02,-.966),(1.15,2.02,-2.97),(1.15,2.02,-3.6)],[.17,.264,.141,.004],lambda i,j:[15,17,18,15,17,18][j],6,.32,(0,1,0))
 return S.parts
def audit(parts,kind,budget=11999):
 assert set(parts)==set(rig(kind))
 tris=0
 for n,(v,f,c) in parts.items():
  a,b,d=np.asarray(v)[np.array(f)].transpose(1,0,2)
  assert np.isfinite(a).all() and np.min(np.linalg.norm(np.cross(b-a,d-a),axis=1))>1e-10,n
  from collections import Counter
  edges=Counter((i,j) for face in f for i,j in zip(face,face[1:]+face[:1]))
  assert all(count==1 and edges[j,i]==1 for (i,j),count in edges.items()),n
  tris+=len(f)
 assert tris<=budget,tris
 return tris
