"""GLSL for inspecting painted motion. Optional shot-specific speed drawing and graphic silhouette pass."""
QUAD="""#version 330
out vec2 uv;
void main(){uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(uv*2.-1.,.999999,1.);}
"""
SKY="""#version 330
uniform mat4 inv;
uniform vec3 eye,feet[10];
uniform int count;
uniform vec4 cue;
uniform float clock,aspect;
uniform vec2 slash;
in vec2 uv;
out vec4 frag;
float hash(float x){return fract(sin(x*133.52)*438.72);}
float bands(float x,float y,float scale,float time){
  float i=floor(x*scale);
  float q=hash(i);
  float width=.13+.75*hash(i+80.);
  float m=1.-smoothstep(width*.48,width*.5+.08,abs(fract(x*scale)-.5));
  return m*q*q*smoothstep(.1,.86,fract(time*(.7+q)+q*32.-y*.45));
}
void main(){
 vec4 p=inv*vec4(uv*2.-1.,.85,1.);
 vec3 d=normalize(p.xyz/p.w-eye);
 vec3 c=mix(vec3(.316,.203,.559),vec3(.035,.027,.081),1.-exp(-max(d.y,0.)*9.));
 c*=.58+.42*exp(-max(d.y,0.)*10.);
 c+=vec3(.19,.1,.27)*exp(-abs(d.y)*36.);
 if(d.y<0. && eye.y>0.){
    vec3 P=eye-eye.y/d.y*d;
    c=mix(vec3(.826,.736,.957),vec3(.908,.811,1.038),exp(-.013*length(P-eye)));
    c+=.055*vec3(1.,.84,.95)*exp(-abs(d.y)*88.);
    for(int i=0;i<count;i++){
      vec3 a=feet[i];
      float falloff=exp(-.28*max(0.,a.y));
      vec2 dx=(P.xz-a.xz)*vec2(.8,1.);
      float rr=dot(dx,dx);
      float touch=exp(-14.*max(0.,a.y));
      c-=vec3(.174,.177,.135)*falloff*(.43*exp(-.12*rr)+.55*exp(-2.1*rr-1.1*max(0.,a.y)));
      c*=1.-touch*(.40*exp(-8.*rr)+.16*exp(-1.85*rr));
    }
 }
 vec2 q=uv-.5;q.x*=aspect;
 float t=clock*.167;
 if(cue.x>0.){
    float z=uv.x+sin(uv.y*1.5)*.009;
    float k=bands(z,uv.y,140.,t)+.5*bands(z,uv.y,301.,t*.7);
    vec3 lines=vec3(.01,.01,.046)+vec3(.42,.48,.9)*k;
    c=mix(c,lines,smoothstep(1.-cue.x*1.5,1.04-cue.x*1.5,uv.y+hash(floor(z*200.))*.29));
 }
 if(cue.y>0.){
    vec2 w=(uv-vec2(slash.x,slash.y))*vec2(aspect,1.);
    float r=length(w);
    float a=atan(w.y,w.x)/6.283+.5;
    float k=bands(a,r,281.,t*.68)+.33*bands(a,r,721.,t)+.65*bands(a,r,115.,t*.64);
    c=mix(c,vec3(.014,.015,.055)+vec3(.39,.53,1.13)*k*smoothstep(.025,.244,r),cue.y);
 }
 if(cue.z>0.){
    float k=bands(uv.y+.06*uv.x,uv.x,90.,t*1.6);
    c=mix(c,vec3(.976,.965,.999)-.31*k*smoothstep(.16,.99,abs(q.x)),cue.z);
 }
 if(cue.w<0.)c=mix(c,vec3(.031,.016,.021),-cue.w);
 if(cue.w>0.){
    vec2 w=mat2(.72,.694,-.694,.72)*q;
    float z=w.y;
    float r=bands(z,w.x,51.,t*.13);
    float a=bands(z,w.x,102.,t*.18);
    float grain=.57+.145*sin(z*61.+.71*sin(z*42.))+.065*sin(87.*z);
    vec3 s=mix(vec3(.155,.006,.017),vec3(1.015,.026,.038),grain);
    s+=vec3(.91,.049,.025)*(r+a*.24);
    for(int i=0;i<9;i++){
      float id=float(i);
      float p=hash(id+5.);
      float x=w.x-.9*sin(t*.34+p*6.28);
      float y=abs(z-(id-4.)*.151-.015-.11*(p-.5)-.002*x);
      float width=.0019+.0034*hash(id+3.);
      float falloff=1.-smoothstep(.08,.18+.44*p,abs(x));
      s+=vec3(1.58,1.52,1.44)*falloff*(1.-smoothstep(.0007,width,y+.0045*abs(x))+.20*exp(-y*80.));
    }
    float v=max(0.,-w.x+.129);
    float width=.47*pow(v,.9);
    float curve=z-.069+.026*v+.094*v*v-.016*sin(18.*w.x+.35*t);
    float mask=abs(curve)-width+.043*smoothstep(.24,.69,v)*sin(61.*w.x+.13*t);
    float rag= .061*sin(32.*z+.53*t)+.12*sin(57.*z+.41*t)+.17*sin(28.*z+.22*t);
    float tear=(1.-smoothstep(.72,.73,v+rag))*(1.-smoothstep(-.003,.004,mask))*smoothstep(.008,.09,v);
    s=mix(s,vec3(.36,.035,.028)+vec3(.25,.089,.044)*exp(-abs(curve)*8.),tear);
    c=mix(c,s,cue.w);
 }
 frag=vec4(c,1);
}
"""
VERT="""#version 330
uniform mat4 vp,world;
in vec3 pos,norm;
in vec2 tc;
in vec3 color;
out vec3 P,N,Q,C;
out vec2 U;
void main(){
 vec4 w=world*vec4(pos,1.);
 P=w.xyz;N=mat3(world)*norm;U=tc;Q=pos;C=color;
 gl_Position=vp*w;
}
"""
FRAG="""#version 330
uniform sampler2D art;
uniform vec3 eye;
uniform vec4 props,facePivot,mouth;
uniform float strain;
uniform float reveal,smile,white,finale;
in vec3 P,N,Q,C;
in vec2 U;
out vec4 frag;
void main(){
 vec2 uv=U;
 if(strain>0. && props.w>0.) {
    vec2 delta=(U-mouth.xy)/mouth.zw;
    float x=delta.x;
    float falloff=(1.-smoothstep(.93,1.22,abs(x)))*(1.-smoothstep(.69,1.5,abs(delta.y)));
    uv.y-=mouth.w*strain*falloff*(.69*x*x+.19*x-.11);
 }
 vec4 texel=texture(art,uv);
 if(texel.a<.42)discard;
 vec3 tint=C*texel.rgb;
 vec3 n=normalize(N),v=normalize(eye-P);
 float key=dot(n,normalize(vec3(-.36,1.,.38)));
 float edge=smoothstep(.73,.995,1.-abs(dot(n,v)));
 float rim=max(0.,dot(n,normalize(vec3(.41,.61,-.86))));
 vec3 light=mix(vec3(.72,.65,.884),vec3(1.045,1.01,1.096),smoothstep(-.55,.16,key));
 light+=vec3(.156,.134,.106)*smoothstep(.5,.68,key);
 vec3 c=tint*light+vec3(.029,.019,.063);
 c+=vec3(.47,.38,.74)*pow(rim,3.)*(.45+.6*edge);
 c+=vec3(.12,.097,.183)*edge;
 c+=vec3(.061,.037,.083)*max(0.,-n.y);
 if(props.y>.5){
  c=tint*(.68+.47*max(0.,key))+.045;
  c+=vec3(.82,.82,1.)*(edge*.47+pow(max(0.,dot(n,normalize(v+vec3(-.2,.65,.35)))),22.));
 }
 if(props.x>.5)c=tint*.78+.008;
 // Preserve ivory detail through the bright beat.
 c+=vec3(.085,.061,.063)*white;
 c=mix(c,.74+.26*(1.-exp(-max(c-.74,0.)*3.74)),step(vec3(.74),c));
 c*=vec3(.975,.978,.99);
 if(reveal>0.) {
   c*=mix(vec3(1.),vec3(.48,.43,.61),reveal);
   if(props.z>0.){
      vec3 localFace=(Q-facePivot.xyz)/facePivot.w;
      vec2 q=localFace.xy;
      float front=1.-smoothstep(-.44,-.28,localFace.z);
      float dark=front*smoothstep(-.58,-.37,q.y)*(1.-smoothstep(.12,.41,q.y))*reveal;
      c=mix(c,vec3(.013,.014,.044),dark*.95);
      float glint=length((q-vec2(.235,.025))*vec2(1.66,.78));
      float line=q.y+.236-.108*pow(abs(q.x)/.238,2.);
      float width=.026*max(0.,1.-pow(abs(q.x)/.238,2.));
      float grin=(1.-smoothstep(width,width+.006,abs(line)))*(1.-smoothstep(.22,.25,abs(q.x)))*smile;
      float halo=exp(-glint*14.)+.5*exp(-abs(line)*22.)*smile*(1.-smoothstep(.18,.32,abs(q.x)));
      float energy=(1.-smoothstep(.043,.057,glint))+.3*halo+grin;
      c+=front*reveal*energy*vec3(1.9,2.6,3.);
   }
 }
 c=mix(c,vec3(2.61,2.50,2.41),finale);
 frag=vec4(c,1.);
}
"""
ACCUM="""#version 330
in vec2 uv;out vec4 frag;
uniform sampler2D src;
uniform float weight;
void main(){frag=texture(src,uv)*weight;}
"""
POST="""#version 330
in vec2 uv;out vec4 frag;
uniform sampler2D src;
uniform vec2 pixel;
uniform float flash,strength,accent;
void main(){
 vec3 c=texture(src,uv).rgb;
 vec3 g=vec3(0.);
 for(int i=1;i<=24;i++){
   float q=float(i);
   vec2 offset=vec2(cos(q*2.4),sin(q*2.4))*(q*q*.055+.5);
   vec3 a=texture(src,uv+offset*pixel).rgb;
   g+=max(a-vec3(.95),0.)*(1.-q*.015);
 }
 c+=g*.043*strength;
 c*=1.022-.173*dot(uv-.5,uv-.5);
 if(accent>0.){
   float x=fract(uv.x*64.+uv.y*1.65),b=floor(uv.x*64.+uv.y*1.65);
   float a=fract(sin(b*61.29)*19498.);
   c+=vec3(.98,1.,1.14)*accent*(.5+.5*a)*(1.-smoothstep(.025,.06+.24*a,abs(x-.5)));
 }
 c=mix(c,vec3(1.035),flash);
 frag=vec4(c,1.);
}
"""
