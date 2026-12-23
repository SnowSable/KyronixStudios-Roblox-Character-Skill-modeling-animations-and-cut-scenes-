"""Shot composition, actor playback and transferable props. Same clock as the exported pose tracks."""
from pathlib import Path
import json,math
import numpy as np
from scipy.spatial.transform import Rotation
from motion import T,I,mat,rot,cf
from flow import Curve,smooth

def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def apply(m,p):return m[:3,:3]@p+m[:3,3]

class Actor:
    """Cache parent-space deltas, then interpolate locally and rebuild the actual chain."""
    def __init__(self,links,frames):
        self.links=links
        self.names=list(links)
        self.parents=[row['parent'] for row in links.values()]
        self.p=np.array([row['bind'][:3] for row in links.values()])
        self.ts=np.array([x[0] for x in frames])
        self.path=np.array([x[2] for x in frames])
        if len(frames)<2 or np.diff(self.ts).min()<=0:raise ValueError('Bad frame times')
        pose=np.array([[W[n] for n in self.names] for _,W,_,_ in frames])
        parent=np.array([[W[n] for n in self.parents] for _,W,_,_ in frames])
        local=np.linalg.inv(parent)@pose
        self.R=local[:,:,:3,:3].copy()
        self.delta=Rotation.from_matrix((self.R[:-1].swapaxes(2,3)@self.R[1:]).reshape(-1,3,3)).as_rotvec().reshape(len(frames)-1,-1,3)
        self.pos=local[:,:,:3,3]+np.einsum('tkij,kj->tki',self.R,self.p)
    def sample(self,t):
        i=min(len(self.ts)-2,max(0,self.ts.searchsorted(t)-1))
        u=min(1.,max(0.,(t-self.ts[i])/(self.ts[i+1]-self.ts[i])))
        r=self.R[i]@Rotation.from_rotvec(self.delta[i]*u).as_matrix()
        p=(1-u)*self.pos[i]+u*self.pos[i+1]-np.einsum('kij,kj->ki',r,self.p)
        W={'HumanoidRootPart':T(*((1-u)*self.path[i]+u*self.path[i+1]))}
        m=I.copy()
        for j,(n,parent) in enumerate(zip(self.names,self.parents)):
            m[:3,:3]=r[j];m[:3,3]=p[j]
            W[n]=W[parent]@m
        return W
    def point(self,W,n,k='center'):
        return apply(W[n],self.links[n][k])

def camera(pin,params,aspect):
    """Camera from a point pinned to normalized screen (u,v). Horizontal angle from +Z toward +X."""
    yaw,pitch,roll,fov,span,u,v=params
    if not 1<fov<150 or span<=.01 or aspect<=0:raise ValueError('Bad lens or framing span')
    O=rot(y=yaw)@rot(x=pitch)@rot(z=-roll)
    d=span*.5/math.tan(math.radians(fov)*.5)
    O[:3,3]=pin-O[:3,:3]@np.array([(u-.5)*span*aspect,(.5-v)*span,-d])
    return O,float(fov)

def projection(view,aspect):
    m,fov=view
    f=1/math.tan(math.radians(fov)*.5)
    return np.array([[f/aspect,0,0,0],[0,f,0,0],[0,0,-1.00004,-.100002],[0,0,-1,0]])@np.linalg.inv(m)

def screen(view,points,aspect):
    M=projection(view,aspect)
    q=np.asarray(points)@M[:,:3].T+M[:,3]
    return np.c_[.5+.5*q[:,0]/q[:,3],.5-.5*q[:,1]/q[:,3],q[:,3]]

class Prop:
    """The local +X axis runs down the blade from grip to tip. Tangible handoffs use measured palm points."""
    def __init__(self,spec,end):
        self.spec=spec
        self.angles=Curve(spec['angles'],3,end)
        # A sliding grip keeps the palm on the shaft as leverage changes.
        keys=spec.get('gripX',[[0,0]])
        self.grip=Curve(keys,1,end)
        limits={'saber':(-.9,.5),'spear':(-4.36,3.39)}.get(spec.get('style'),(-1,1))
        if any(not limits[0]<=x<=limits[1] for t,x in keys):raise ValueError('Keep gripX on the handle or shaft')
        self.nodes=[]
        for row in spec['anchors']:
            if not 0<=row['frame']<=end or self.nodes and row['frame']<=self.nodes[-1]['frame']:
                raise ValueError('Order prop anchors')
            if ('actor' in row)==('point' in row):raise ValueError('Give a hand or a stage point')
            self.nodes.append(row)
        if not self.nodes:raise ValueError('No prop anchor')
        self.pins=[(x,Curve(x['point'],3,end)) for x in spec.get('aim',[])]
    def pose(self,frame,cast,sample):
        def pos(row):
            if 'point' in row:return np.array(row['point'],float)
            name=row['actor'];actor=cast[name];node=row['joint']
            W=sample(name,row.get('at',row['frame'] if row.get('freeze') else frame))
            return actor.point(W,node,row.get('landmark','palm'))
        i=sum(n['frame']<=frame for n in self.nodes)
        a=self.nodes[max(0,i-1)]
        b=self.nodes[min(i,len(self.nodes)-1)]
        if a==b or (a.get('actor') and a.get('actor')==b.get('actor') and a['joint']==b['joint'] and not (a.get('freeze') or b.get('freeze') or 'at' in a or 'at' in b)):
            p=pos(a)
        else:
            u=(frame-a['frame'])/(b['frame']-a['frame'])
            def endpt(node):return pos({**node,'freeze':True})
            p=(1-u)*endpt(a)+u*endpt(b)
            p+=np.array(a.get('arc',[0,0,0]))*(4*u*(1-u))
        az,depth,roll=self.angles(frame)
        r=rot(z=az)@rot(y=-depth)@rot(x=roll)
        for window,goal in self.pins:
            start,stop=window['span'];blend=window.get('fade',2.)
            if frame<start-blend or frame>stop+blend:continue
            weight=1 if start<=frame<=stop else smooth(1-max(start-frame,frame-stop)/blend)
            d=goal(frame)-p
            if np.linalg.norm(d)<1e-6:raise ValueError('Aim is the grip')
            from targets import swing
            v=Rotation.from_matrix(swing(r[:3,0],d)).as_rotvec()
            r[:3,:3]=Rotation.from_rotvec(v*weight).as_matrix()@r[:3,:3]
        return T(*p)@r@T(-float(self.grip(frame)[0]),0,0)

class Director:
    def __init__(self,doc,cast):
        self.doc,self.cast=doc,cast
        self.rate=doc['rate'];self.end=doc['end'];self.aspect=doc.get('aspect',16/9)
        if not 0<self.rate<=480 or self.end<=0 or self.aspect<=0:raise ValueError('Invalid clock or aspect')
        self.shots=[];self.props={n:Prop(v,self.end) for n,v in doc.get('props',{}).items()}
        for s in doc['shots']:
            f=s['start']
            if not 0<=f<self.end or (self.shots and f<=self.shots[-1][0]['start']):raise ValueError('Check cut list')
            if s['camera'][0][0]!=f:raise ValueError('Each cut needs a camera key')
            if not s.get('purpose'):raise ValueError('Give the shot an intention')
            self.shots.append((s,Curve(s['camera'],7,self.end),Curve(s.get('target',[[f,0,0,0]]),3,self.end)))
        if not self.shots or self.shots[0][0]['start']!=0:raise ValueError('First camera starts at zero')
        for i,(s,c,p) in enumerate(self.shots[:-1]):
            if max(c.t[-1],p.t[-1])>self.shots[i+1][0]['start']:raise ValueError('Take camera keys out of the next shot')
        self.cache={}
        self.corrections={};self.match=[]
        from framing import setup
        setup(self)
    def pose(self,name,f):
        key=(name,round(f,7))
        if key not in self.cache:
            if len(self.cache)>320:self.cache.clear()
            self.cache[key]=self.cast[name].sample(f/self.rate)
        return self.cache[key]
    def shot(self,f):return max(0,sum(s['start']<=f for s,c,p in self.shots)-1)
    def locate(self,world,props,ref):
        if 'point' in ref:return np.asarray(ref['point'],float)
        if 'prop' in ref:return apply(props[ref['prop']],ref.get('local',[0,0,0]))
        return self.cast[ref['actor']].point(world[ref['actor']],ref['joint'],ref.get('landmark','center'))
    def at(self,f,locked=False,shot=None):
        f=min(self.end,max(0.,f))
        world={name:self.pose(name,f) for name in self.cast}
        props={n:p.pose(f,self.cast,self.pose) for n,p in self.props.items()}
        if locked:
            s=self.doc['locked']
            return world,props,camera(np.asarray(s['target']),s['camera'],self.aspect)
        idx=self.shot(f) if shot is None else shot
        s,track,point=self.shots[idx]
        target=point(f)
        for ref in s.get('follow',[]):
            target+=self.locate(world,props,ref)*ref.get('weight',1)
        params=track(f)
        view=camera(target,params,self.aspect)
        if idx in self.corrections:
            from framing import correct
            view=correct(view,self.corrections[idx],params[4],f)
        return world,props,view
