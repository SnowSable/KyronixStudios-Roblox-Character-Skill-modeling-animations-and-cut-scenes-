"""Optional fitted duel accents. No textures or actor names required."""
import math
import numpy as np
from direction import screen
HEAD="""
uniform vec4 ribbon[2];
uniform vec4 anchor[2];
uniform vec4 beatFX;
uniform vec3 debris;
float seedFX(float v){return fract(sin(v*21.746)*45183.341);}
float fillFX(vec2 p){return 1.-texture(src,clamp(p,vec2(.001),vec2(.999))).a;}
"""
PASS="""
if(beatFX.x>0.){
 vec2 ratio=vec2(pixel.y/pixel.x,1.);
 vec2 st=uv*ratio;
 float cut=beatFX.z;
 float fill=fillFX(uv);
 float t=tick*.033333;
 float outer=0.,nearEdge=0.,inner=0.,wax=0.;
 float power=beatFX.x;
 float id=floor(st.x*98.+sin(st.y*11.-t*9.)*1.45);
 float rough=seedFX(id+floor(t*14.));
 float lift=.034+.065*rough+.026*sin(id*12.+t*35.);
 // Depth-tested silhouette, animated broken flame and a tight inner key line.
 for(int j=0;j<12;j++){
    float k=float(j);
    vec2 ray=vec2(cos(k*2.39996),sin(k*2.39996))/ratio;
    float n=fillFX(uv+ray*.0026);
    nearEdge=max(nearEdge,n);
    inner=max(inner,1.-n);
    outer+=fillFX(uv+ray*(.007+k*.004));
    float h=lift*(.09+k*.087)*power;
    wax+=fillFX(uv-vec2(.14*h*sin(110.*st.x-t*14.)+.01*h,h))*(1.-k/12.);
 }
 float rim=nearEdge*(1.-fill);
 float tongue=smoothstep(1.85,4.65,wax);
 vec3 gold=vec3(1.,.485,.036);
 vec3 hot=vec3(1.,.893,.36);
 vec3 fx=gold*(outer*.178+wax*.056+pow(tongue,3.)*.52);
 fx+=hot*(1.14*rim+.16*tongue);
 for(int j=0;j<2;j++){
    vec2 base=anchor[j].xy*ratio;
    float w=anchor[j].z;
    vec2 h=(st-base)/w;
    vec2 L=ribbon[j].xy*ratio, v=ribbon[j].zw*ratio-L;
    float len=length(v);
    if(len>.038){
       float b=dot(st-L,v)/(len*len);
       float x=clamp(b,0.,1.);
       float d=length(st-L-v*x)/w;
       float taper=.19+.78*sqrt(max(.0,1.-x));
       float z=abs(d/taper);
       float slashes=pow(max(.0,cos(22.*z+1.7*sin(b*8.)-t*12.)),12.);
       fx+=(gold*(exp(-z*1.6)*.64+slashes*exp(-z*.85)*.78)+hot*exp(-z*9.)*.7)*smoothstep(-.06,.14,b)*(1.-x)*smoothstep(.038,.22,len);
    }
    float a=atan(h.y,h.x);float r=length(h);
    float s=seedFX(floor(a*14.)+floor(t*16.));
    fx+=gold*.5*exp(-r*1.48);
    fx+=gold*.68*smoothstep(.8,.96,s)*exp(-abs(r-1.35)*3.)*pow(abs(sin(a*44.)),10.);
    // Narrow rising cinders at the edge of the field.
    vec2 cells=vec2(h.x*9.,(h.y-t*2.5)*4.);
    cells.y+=seedFX(floor(cells.x))*17.;
    float rand=seedFX(floor(cells.x)*51.+floor(cells.y));
    vec2 d=abs(fract(cells)-.5);
    fx+=hot*step(.88,rand)*(1.-smoothstep(.05,.14,d.x+d.y*.29))*(1.-smoothstep(1.,2.5,r))*1.45;
 }
 if(debris.z>0.){
    vec2 v=(uv-debris.xy)*ratio;v.y*=4.5;
    float h=debris.z;
    float a=atan(v.y,v.x);
    float r=length(v);
    float band=abs(r-.69*sqrt(h)+.014*sin(7.*a));
    fx+=mix(hot,vec3(.42,.28,.24),h)*(1.-h)*(.8*exp(-band*27.)+1.3*exp(-band*251.));
    fx+=gold*step(.78,seedFX(floor(a*24.)))*exp(-band*13.)*(1.-h);
 }
 c+=power*((1.-fill)*fx+fill*inner*vec3(.6,.26,.014)*.55);
 // A high-contrast graphic hold preserves the actual pose.
 if(cut>.0){
   vec2 v=(uv-.5)*ratio;float a=atan(v.y,v.x);
   float scratch=seedFX(floor(a*120.));
   vec3 bg=vec3(.91,.047,.024)*(.68+scratch*.32+.62*exp(-length(v)*3.));
   bg+=vec3(.43,.18,.014)*step(.79,scratch)*smoothstep(.22,.81,length(v));
   c=mix(c,mix(bg,vec3(.019,.009,.03),fill)+hot*rim*.86,cut);
 }
}
"""
def apply(bg,post,frag):
    bg=bg.replace('vec3(.976,.965,.999)-.31*k','vec3(.39,.30,.49)-.29*k')
    frag=frag.replace('frag=vec4(c,1.);','frag=vec4(c,0.);')
    post=post.replace('void main(){',HEAD+'void main(){').replace(' c=mix(c,vec3(1.035)',PASS+' c=mix(c,vec3(1.035)')
    return bg,post,frag

def cues(r,f,clean):
    d=r.d;spec=d.doc['treatment']['overdrive']
    post=r.post
    if clean:
        post['beatFX'].value=(0,0,0,0)
        return
    if len(d.cast)!=2:raise ValueError('Duel effects require two actors')
    def ramp(key):
        return max([min(1.,(f-a)*2,(b-f)*2) for a,b in spec.get(key,[]) if a<=f<=b]+[0.])
    now,_,cam=d.at(f)
    post['beatFX'].value=(spec.get('aura',.8)+ramp('flare')*.28,0,ramp('ink'),0)
    lines=[];points=[]
    for label,actor in d.cast.items():
        bone='UpperTorso' if 'UpperTorso' in actor.links else 'Torso'
        aim=actor.point(now[label],bone)
        old=actor.point(d.pose(label,max(0,f-d.rate*.102)),bone)
        a,b=screen(cam,[aim,old],d.aspect)
        if min(a[2],b[2])<=0:a=b=np.array([-10.,-10.,1.])
        scale=np.clip(2.85/(2*a[2]*math.tan(math.radians(cam[1])/2)),.028,.53)
        lines.extend([(float(a[0]),1-float(a[1]),float(b[0]),1-float(b[1]))])
        points.append((float(a[0]),1-float(a[1]),float(scale),0.))
    post['anchor'].value=points
    post['ribbon'].value=lines
    ring=(0.,0.,0.)
    for start,label in spec.get('dust',[]):
        u=(f-start)/d.rate
        if 0<=u<.36:
            pos=d.pose(label,start)['HumanoidRootPart'][:3,3].copy()
            pos[1]=0.
            x,y,z=screen(cam,[pos],d.aspect)[0]
            if z>0:ring=(x,1-y,.02+u*2.7)
    post['debris'].value=ring

