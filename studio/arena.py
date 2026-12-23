"""Optional director treatment for fitted fights. No effect on clean pose exports."""
SKY=r"""
float noise(vec2 q){
 vec2 c=floor(q),u=fract(q);u=u*u*(3.-2.*u);
 float n=dot(c,vec2(1.,83.));
 return mix(mix(hash(n),hash(n+1.),u.x),mix(hash(n+83.),hash(n+84.),u.x),u.y);
}
vec3 dusk(vec3 d){
 vec2 p=vec2(atan(d.x,-d.z),d.y);
 float t=clock*.00019;
 float y=abs(p.y);
 vec2 v=p*vec2(3.,8.)+vec2(t,0.);
 float cloud=noise(v)*.62+noise(v*2.71)*.26+noise(v*6.6)*.12;
 vec3 col=mix(vec3(.116,.155,.34),vec3(.97,.426,.246),exp(-y*7.3));
 col=mix(col,vec3(.17,.14,.31)+vec3(.55,.245,.18)*exp(-5.*y),smoothstep(.46,.79,cloud));
 float sun=length(d-normalize(vec3(-.49,.207,-1.)));
 col+=vec3(1.,.53,.15)*(.65*exp(-sun*4.)+1.42*(1.-smoothstep(.127,.13,sun)));
 col+=vec3(.5,.23,.128)*smoothstep(.43,.58,cloud)*(1.-smoothstep(.55,.64,cloud))*exp(-4.*y);
 for(int i=0;i<3;i++){
    float j=float(i);float u=17.*p.x+32.*j;
    float h=(noise(vec2(u*.23,1.))*.214+noise(vec2(u*.81,2.))*.104+noise(vec2(u*3.3,7.))*.032)*(.94-.26*j)-.02;
    vec3 far=mix(vec3(.515,.269,.362),vec3(.098,.105,.227),j*.47)+vec3(.23,.083,.02)*exp(-sun*3.);
    col=mix(col,far+(h-y)*.23,1.-smoothstep(h-.001,h+.002,y));
 }
 return mix(col,vec3(.36,.18,.31),exp(-abs(d.y)*38.));
}
"""
FLOOR=r"""
 vec3 c=dusk(d);
 if(d.y<0. && eye.y>0.){
    vec3 P=eye-eye.y/d.y*d;
    float dst=length(P-eye);
    vec2 tile=P.xz*.174;
    vec2 edge=abs(fract(tile)-.5);
    float k=max(edge.x,edge.y);
    vec2 q=floor(tile);
    float seed=noise(q+vec2(20.,.03));
    float grout=(1.-smoothstep(.484,.5,k));
    vec3 a=mix(vec3(.13,.145,.229),vec3(.32,.309,.409),seed);
    a+=.036*noise(P.xz*4.);
    a*=.79+.21*grout;
    vec3 glint=dusk(normalize(vec3(d.x,-d.y,d.z)));
    a=mix(a,glint,.078+.32*exp(4.*d.y));
    float ring=abs(length(P.xz)-32.);
    a+=vec3(.97,.57,.18)*(.76*exp(-ring*9.)+.27*exp(-abs(ring-.8)*13.));
    c=mix(a,vec3(.27,.14,.24),smoothstep(28.,100.,dst));
    c+=vec3(.09,.04,.07)*exp(-abs(d.y)*27.);
"""
INK=r"""
 if(pulse.z>=0.){
    vec2 v=(uv-pulse.xy)*vec2(1.777778,1.);
    float a=atan(v.y,v.x), r=length(v),u=pulse.z;
    float h=fract(sin(floor(64.*a)*53.74)*3541.);
    float d=abs(sin(5.*a+.1*u));
    float spread=.033+sqrt(u+.003)*.408;
    float shock=exp(-abs(r-spread*(.85+h*.14))*127.)*(1.-u);
    float tail=smoothstep(.5,.93,h)*smoothstep(.1,.74,r/spread)*(1.-smoothstep(.68,1.3,r/spread));
    float spark=exp(-d*(12.+112.*r)-r*(.6+6.*u));
    vec3 hue=mix(vec3(.36,.85,1.),vec3(1.,.56,.12),pulse.w);
    c+=hue*.79*(.75*shock+2.15*tail+.93*spark+1.82*exp(-r*13.))*(1.-u)*(1.-u);
    c+=vec3(.83,.66,.36)*exp(-r*6.-u*14.);
 }
 if(speed>0.){
   vec2 v=(uv-.5)*vec2(1.3,1.);
   float a=atan(v.y,v.x);
   float edge=smoothstep(.26,.84,length(v));
   float grain=fract(sin(floor(a*247.)*17.+floor(tick*1.8))*9385.);
   c+=vec3(.97,.82,.63)*edge*pow(grain,9.)*.49*speed;
 }
"""
def setup(code,effects=False):
    sky=code.SKY
    sky=sky[:sky.index(' vec3 c=mix')]+FLOOR+sky[sky.index('    for(int i=0;i<count;i++'): ]
    sky=sky.replace('void main(){',SKY+'void main(){').replace('vec3(.174,.177,.135)','vec3(.113,.103,.135)')
    post=code.POST.replace('uniform float flash','uniform vec4 pulse;uniform float tick,speed;\nuniform float flash').replace(' c=mix(c,vec3(1.035)',INK+' c=mix(c,vec3(1.035)')
    frag=code.FRAG.replace('vec3(.47,.38,.74)','vec3(.79,.38,.112)').replace('vec3(.029,.019,.063)','vec3(.015,.009,.026)').replace('vec3(.12,.097,.183)','vec3(.126,.087,.058)')
    if effects:
        import combat_fx
        return combat_fx.apply(sky,post.replace('hue*.79','hue*.56').replace('1.82*exp(-r*13.', '1.29*exp(-r*20.'),frag)
    return sky,post,frag

def cues(renderer,f,clean):
    from direction import screen
    import numpy as np
    d=renderer.d
    over=d.doc['treatment'].get('overdrive')
    if over:
        import combat_fx
        combat_fx.cues(renderer,f,clean)
    val=(0.,0.,-1.,0.)
    speed=0.
    if not clean:
        for cue in d.doc.get('contacts',[]):
            u=(f-cue['frame'])/d.rate
            if -.23<u<.23:speed=max(speed,1.-abs(u)/.23)
            if 0<=u<(.15 if over else .31):
                w,p,_=d.at(cue['frame'])
                _,_,view=d.at(f)
                x,y,z=screen(view,[.5*(d.locate(w,p,cue['from'])+d.locate(w,p,cue['target']))],d.aspect)[0]
                if z>0:val=(x,1.-y,u/(.15 if over else .31),float(cue['from']['actor']==next(iter(d.cast))))
        for a,b in d.doc.get('treatment',{}).get('rush',[]):
            if a<f<b:speed=max(speed,np.sin(np.pi*(f-a)/(b-a)))
    renderer.post['pulse'].value=val
    renderer.post['tick'].value=f
    renderer.post['speed'].value=float(speed)

