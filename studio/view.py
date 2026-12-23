"""Headless OpenGL review of the actual bind-space faces and motion. No captured sprites."""
import moderngl as gl, numpy as np, math
from PIL import Image
from model import *
from motion import *
def painted_views(folder):
 import os,subprocess
 from pathlib import Path
 subprocess.run([os.environ.get("BLENDER","blender"),"-b","--factory-startup","--disable-autoexec","--python-exit-code","1","-P",str(Path(__file__).with_name("proof.py")),"--",str(folder.resolve())],check=True)
def unit(v):return v/np.linalg.norm(v)
def camera(eye,at,fov,aspect,roll=0):
 d=unit(np.subtract(at,eye));r=unit(np.cross(d,[0,1,0]));u=np.cross(r,d)
 V=I.copy();V[:3,:3]=[r,u,-d];V=rot(z=roll)@V@T(*-np.array(eye))
 f=1/math.tan(math.radians(fov)*.5)
 return np.array([[f/aspect,0,0,0],[0,f,0,0],[0,0,-1.0002,-.10001],[0,0,-1,0]])@V
VS='''#version 330
uniform mat4 vp;
in vec3 pos, norm, tint;
out vec3 P,N,C;
void main(){P=pos;N=norm;C=tint;gl_Position=vp*vec4(P,1);}
'''
FS='''#version 330
in vec3 P,N,C;
uniform vec3 eye,foot;
uniform float flash;
out vec4 frag;
float hash(vec2 v){return fract(sin(dot(v,vec2(57.13,24.72)))*4892.1);}
void main(){
vec3 n=normalize(N),v=normalize(eye-P);
vec3 key=normalize(vec3(-.5,.85,-.52));
float l=dot(n,key);float rim=pow(1.-abs(dot(n,v)),3.);
float b=dot(n,normalize(vec3(.5,.45,1.)));
vec3 c=C*(.64+.24*smoothstep(-.45,-.34,l)+.17*smoothstep(.28,.34,l)) + vec3(.06,.084,.175)*max(0.,b);
c+=rim*vec3(.17,.34,.6)*(.32+max(b,0.)) + vec3(.24,.12,.39)*smoothstep(.64,.7,b)*rim;
if(C.r>.75)c*=.85; c+=flash*(.17+.42*rim)*vec3(.44,.69,1.);
if(C.b>C.r*2.5&&C.g>.59)c=C*1.95;
if(C.r<0.){
 vec2 q=P.xz/3.2;vec2 edge=abs(fract(q)-.5);
 float line=smoothstep(.49,.498,max(edge.x,edge.y));
 float m=hash(floor(q));float dist=length(P.xz-foot.xz);
 float arc=smoothstep(.015,.0,abs(fract(dist/3.2)-.5));
 c=vec3(.087,.092,.18)*(1.+m*.48)+vec3(.035,.042,.078)*line;
 c+=vec3(.16,.26,.48)*(.32+flash)*exp(-dist*.22)*(1.+arc*1.35);
 c*=1.-.79*exp(-dist*dist*.75-foot.y*.6);
}
float fog=smoothstep(12.,75.,length(P-eye));
frag=vec4(mix(c,vec3(.21,.225,.46),fog*.83),1);}
'''
QUAD='''#version 330
out vec2 uv;
void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,.999999,1.);}
'''
SKY='''#version 330
uniform mat4 inv;
uniform vec3 eye;
in vec2 uv;out vec4 frag;
void main(){
vec4 p=inv*vec4(uv*2.-1.,.9,1.);vec3 d=normalize(p.xyz/p.w-eye);
vec3 c=mix(vec3(.33,.265,.56),vec3(.023,.028,.105),smoothstep(-.15,.49,d.y));
float dist=distance(d,normalize(vec3(-.65,.38,.71)));
c+=vec3(.47,.65,.94)*(exp(-dist*5.)+.85*(1.-smoothstep(.14,.142,dist)));
frag=vec4(c,1);}
'''
POST='''#version 330
uniform sampler2D tex;
uniform vec2 px;
uniform float shock;
in vec2 uv;out vec4 frag;
void main(){vec3 c=texture(tex,uv).rgb;vec3 g=vec3(0);
for(int i=0;i<32;i++){float j=float(i); vec2 v=vec2(sin(2.4*j),cos(2.4*j))*px*(1.+j*j*.035);
g+=clamp(texture(tex,uv+v).rgb-.72,0.,4.)*.037;}
c+=g*.59;c*=1.07-.53*dot(uv-.5,uv-.5); c=mix(c,vec3(.9,.96,1.),shock);
frag=vec4(c,1);}
'''
def geom(parts):
 out={}
 for n,(v,f,c) in parts.items():
  v=np.array(v);f=np.array(f);a,b,d=v[f].transpose(1,0,2)
  norms=np.cross(b-a,d-a);norms/=np.linalg.norm(norms,axis=1)[:,None]
  sm=np.zeros_like(v)
  for j in range(3):np.add.at(sm,f[:,j],norms)
  sm/=np.maximum(np.linalg.norm(sm,axis=1,keepdims=True),1e-9)
  normals=sm[f]*.78+norms[:,None,:]*.22
  cols=np.array([list(bytes.fromhex(x)) for x in PALETTE])/255
  out[n]=(v[f].reshape(-1,3),normals.reshape(-1,3),cols[c].repeat(3,0))
 return out
def world(G,W,root=I):
 out=[]
 for n,(v,norm,c) in G.items():
  m=root@W[n];r=m[:3,:3].T
  out.append(np.hstack([v@r+m[:3,3],norm@r,c]))
 return np.vstack(out)
def stage():
 S=Shape();rng=np.random.default_rng(81)
 for radius,num in [(18,16),(32,24),(53,40)]:
  for a in np.linspace(.13,math.tau+.13,num,endpoint=False):
   x,z=radius*math.cos(a),radius*math.sin(a)-8;h=rng.uniform(4,17)
   if abs(x)<14.2 and -30<z<13:continue
   for y,Y,r,c in [(-.2,.6,1.67,4),(.6,.89,1.42,1),(.89,h,1.12,2),(h,h+.35,1.43,1),(h+.35,h+.62,1.62,2)]:
    S.profile('P',[(y,x,z,r,r),(Y,x,z,r,r)],c,8,.61)
 g=world(geom(S.parts),{'P':I})
 floor=np.array([[x*150,0,z*150,0,1,0,-1,0,0] for x,z in [(-1,1),(1,1),(1,-1),(-1,1),(1,-1),(-1,-1)]])
 return np.vstack([floor,g])
class Render:
 def __init__(self,w=1280,h=720):
  self.w=w;self.h=h;ctx=self.ctx=gl.create_standalone_context()
  self.tex=ctx.texture((w,h),4,dtype='f2');self.tex.repeat_x=self.tex.repeat_y=False
  self.f=ctx.framebuffer(self.tex,ctx.depth_renderbuffer((w,h)));self.out=ctx.simple_framebuffer((w,h))
  self.obj=ctx.program(vertex_shader=VS,fragment_shader=FS)
  self.sky=ctx.program(vertex_shader=QUAD,fragment_shader=SKY);self.bg=ctx.vertex_array(self.sky,[])
  self.post=ctx.program(vertex_shader=QUAD,fragment_shader=POST);self.quad=ctx.vertex_array(self.post,[])
  self.fx=ctx.program(vertex_shader=VS.replace('in vec3 pos, norm, tint;','in vec3 pos, tint;').replace('N=norm;','N=vec3(0);'),fragment_shader='#version 330\nin vec3 C;out vec4 frag;void main(){frag=vec4(C,1);}')
  self.set=self.va(stage())
 def va(self,a,fx=False):
  buf=self.ctx.buffer(np.array(a,'f4').tobytes())
  return buf,self.ctx.vertex_array(self.fx if fx else self.obj,[(buf,'3f 3f','pos','tint') if fx else (buf,'3f 3f 3f','pos','norm','tint')])
 def draw(self,actors,eye,at,fov=36,roll=0,foot=(0,0,0),flash=0,fx=None,shock=0,env=True):
  ctx=self.ctx;vp=camera(eye,at,fov,self.w/self.h,roll);self.vp=vp
  self.f.use();self.f.clear(.13,.15,.25);ctx.disable(gl.DEPTH_TEST)
  if env:
   self.sky['inv'].write(np.linalg.inv(vp).T.astype('f4').tobytes());self.sky['eye'].value=tuple(eye);self.bg.render(vertices=3)
  ctx.enable(gl.DEPTH_TEST)
  self.obj['vp'].write(vp.T.astype('f4').tobytes());self.obj['eye'].value=tuple(eye);self.obj['foot'].value=tuple(foot);self.obj['flash'].value=flash
  if env=='floor':self.set[1].render(vertices=6)
  elif env:self.set[1].render()
  b,v=self.va(np.vstack(actors));v.render();v.release();b.release()
  if fx is not None and len(fx):
   self.fx['vp'].write(vp.T.astype('f4').tobytes());ctx.enable(gl.BLEND);ctx.blend_func=gl.ONE,gl.ONE;self.f.depth_mask=False
   b,v=self.va(fx,True);v.render();v.release();b.release();ctx.disable(gl.BLEND);self.f.depth_mask=True
  ctx.disable(gl.DEPTH_TEST);self.out.use();self.tex.use();self.post['px'].value=(1/self.w,1/self.h);self.post['shock'].value=shock;self.quad.render(vertices=3)
  return Image.frombytes('RGB',(self.w,self.h),self.out.read()).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
if __name__=='__main__':
 import sys
 root=Path(sys.argv[1]);R=Render(880,660)
 for j,(kind,design) in enumerate([('R15','warden'),('R6','warden')]):
  G=geom(make(kind,design,weapon=j));W=pose(REST,kind)
  for i,(eye,at) in enumerate([([.41,4.91,-2.71],[0,4.93,0]),([4,3.8,-10],[0,3,0])]):
   R.draw([world(G,W)],eye,at).save(root/f'test{j}{i}.png')