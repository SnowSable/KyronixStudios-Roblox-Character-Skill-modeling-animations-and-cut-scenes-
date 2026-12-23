"""Two-actor calibration study. Generate paired sequences, measure contact and re-read the XML."""
from pathlib import Path
import argparse,json,subprocess
from xml.etree import ElementTree as ET
import numpy as np
from motion import rig,clip,solve,T,rot,mat,cf,I
from posing import measure,foot,resolve,fitted_lengths
from model import Shape,atlas,PALETTE
from build import write_clip,save
from rigkit import metadata,package
from pose_check import inspect_motion,xyz

def dummy(kind,fitted):
    """Closed training shells, fitted jacket, shoulder caps, wraps and boots."""
    h=rig(kind);S=Shape();art=kind=='R15'
    torso='UpperTorso' if art else 'Torso';base='LowerTorso' if art else torso
    def form(n,x,y0,y1,w,d,col,z=0):
        b=min(.105,(y1-y0)*.26)
        S.profile(n,[(y0,x,z,w*.85,d*.85),(y0+b,x,z,w,d),(y1-b,x,z,w,d),(y1,x,z,w*.85,d*.85)],col,12,.37)
    form(base,0,2.29,3.12,.75,.43,2 if fitted else 20)
    form(torso,0,2.97,4.17,.87,.46,20)
    form('Head',0,4.17,5.39,.604,.54,20)
    form('Head',0,4.68,4.99,.62,.555,4)
    form('Head',0,4.76,4.85,.436,.03,8,-.554)
    if fitted:
        form(base,0,2.67,2.93,.84,.49,4)
        form(base,0,2.75,2.82,.86,.5,15)
        form(torso,0,3.97,4.32,.642,.524,4)
        S.profile(torso,[(2.91,0,0,.78,.48),(3.19,0,0,.811,.49),(3.76,0,0,.95,.52),(4.07,0,0,.93,.494),(4.21,0,0,.63,.414)],20,16,.49)
        for sign in (-1,1):
            S.strand(torso,[(sign*.52,4.16,-.43),(sign*.34,3.89,-.52),(0,3.51,-.524)],[.08,.092,.059],4,6)
            S.strand(torso,[(sign*.54,4.16,-.463),(sign*.36,3.89,-.568),(0,3.51,-.56)],[.026,.029,.016],15,6)
        form('Head',0,5.07,5.19,.646,.57,15)
    for s,sign in [('Left',-1),('Right',1)]:
        a,b,c,d,e,f=[s+n for n in (['UpperArm','LowerArm','Hand','UpperLeg','LowerLeg','Foot'] if art else [' Arm']*3+[' Leg']*3)]
        x=sign*1.16;y=sign*.46
        form(a,x,2.97,4.121,.336,.375,20)
        form(b,x,2.23,3.165,.318,.351,20)
        form(c,x,1.85,2.34,.29,.335,4 if fitted else 20)
        form(d,y,1.21,2.55,.396,.408,2 if fitted else 20)
        form(e,y,.235,1.425,.358,.37,2 if fitted else 20)
        form(f,y,0,.37,.372,.484,4 if fitted else 20,-.09)
        if fitted:
            S.profile(a,[(3.27,x,0,.39,.421),(3.69,x,0,.42,.445),(3.97,x,0,.43,.46),(4.148,x,0,.348,.352),(4.235,x,0,.204,.245)],20,16,.72)
            form(a,x,3.31,3.41,.413,.449,15)
            form(b,x,2.29,2.871,.35,.388,4)
            for t in (2.38,2.67):form(b,x,t,t+.065,.36,.393,15)
            form(e,y,.278,.935,.375,.421,4)
            form(e,y,.839,.96,.385,.444,20)
            form(f,y,0,.093,.386,.492,15,-.09)
    if fitted:
        # Long shins, compact jacket and wider shoulders. Apply to geometry and pivots together.
        def fit(v):
            x,y,z=v
            return [x*1.075,y*1.115 if y<=2.43 else 2.43*1.115+(y-2.43)*.975,z*1.04]
        for n in h:
            h[n][1]=fit(h[n][1])
            S.parts[n][0]=[fit(v) for v in S.parts[n][0]]
    bind=metadata(dict(h=h,parts=S.parts))
    for n,p in measure({n:v for n,(v,_,_) in S.parts.items()}).items():bind[n].update(p)
    return h,S.parts,bind

def decode(folder,name,h,J):
    doc=ET.parse(folder/(name+'.rbxmx'))
    path=json.loads((folder/(name+'.events.json')).read_text())['path']
    inverse={n:np.linalg.inv(joint) for n,joint in J.items()}
    result=[]
    for i,frame in enumerate(doc.findall(".//Item[@class='Keyframe']")):
        W={'HumanoidRootPart':I}
        for child in frame.findall(".//Item[@class='Pose']")[1:]:
            n=child.findtext('Properties/string')
            m=mat([float(x.text) for x in child.find('Properties/CoordinateFrame')])
            W[n]=W[h[n][0]]@J[n]@m@inverse[n]
        result.append((float(frame.findtext('Properties/float')),W,np.array(path[i][1:]),None))
    return result

def layout(frames,h,parts,time):
    """Face B toward A. Align the foremost edge of the kicking sole to the chest plane."""
    def at(name):
        t,W,path,_=min(frames[name],key=lambda row:abs(row[0]-time))
        if abs(t-time)>1e-6:raise ValueError('Missing contact sample')
        return W,path
    a,pa=at('TurnKick');b,pb=at('Breakfall')
    n=foot('Right',h);ch='Torso' if 'Torso' in h else 'UpperTorso'
    vertices=np.array(parts[n][0]);verts=vertices@a[n][:3,:3].T+a[n][:3,3]+pa
    tip=vertices[verts[:,2].argmin()]
    contact=xyz(a,n,tip)+pa
    face=np.array(parts[ch][0])
    center=face[abs(face[:,0])<.2]
    surface=center[center[:,2].argmin()]
    normal=b[ch][:3,1]
    if abs(normal[1])<.3:raise ValueError('Specify a manual chest contact')
    chest=surface+np.array([0,(contact[1]-pb[1]-xyz(b,ch,surface)[1])/normal[1],0])
    if not 0<=chest[1]-np.min(face[:,1])<=np.ptp(face[:,1]):raise ValueError('Strike misses torso height')
    delta=contact-rot(y=180)[:3,:3]@(xyz(b,ch,chest)+pb)
    delta[1]=0
    origin=T(*delta)@rot(y=180)
    err=float(np.linalg.norm(contact-(origin@T(*pb)@b[ch]@np.r_[chest,1])[:3]))
    return dict(contact=time,originB=cf(origin),tip=tip.tolist(),target=chest.tolist(),residual=err)

def generate(out,kind,fitted,blender=None):
    folder=out/('Fitted' if fitted else 'Plain')/kind
    folder.mkdir(exist_ok=True,parents=True)
    h,parts,bind=dummy(kind,fitted)
    J={n:mat(v['bind']) for n,v in bind.items()};sole={n:r['sole'] for n,r in bind.items() if 'sole' in r}
    checks=dict(rig=kind,moves={},triangles=sum(len(f) for _,f,_ in parts.values()))
    frames={}
    for name in ('TurnKick','Breakfall'):
        spec=resolve(clip(name),kind,'anime')
        spec['lengths']=fitted_lengths(bind)
        save(folder/(name+'.motion.json'),spec)
        seq=solve(spec,kind,h=h,sole=sole)
        info=write_clip(folder,name,kind,seq,spec,h,J,False)
        back=decode(folder,name,h,J)
        error=max(np.max(abs(W[n]-w[n])) for (_,W,_,_),(_,w,_,_) in zip(seq,back,strict=True) for n in h)
        if error>.0001:raise ValueError('Export drift')
        info['roundTrip']=error
        info['poseCheck']=inspect_motion(back,h,sole,spec)
        info['minSole']=min(np.min(np.asarray(v)@W[n][1,:3]+W[n][1,3]+path[1]) for t,W,path,q in back for n,v in sole.items())
        info['review']=info['poseCheck']['flags']
        checks['moves'][name]=info
        frames[name]=back
    checks['pair']=layout(frames,h,parts,.50)
    save(folder/'Checks.json',checks)
    save(folder/'MotionBind.json',bind)
    save(folder/'Character.json',dict(kind=kind,design='Training',h=h,parts=parts,markers=json.loads((folder/'TurnKick.motion.json').read_text())['markers'],
            fps=60,seconds=[t for t,*_ in frames['TurnKick']],frames=[{n:cf(T(*p)@W[n]) for n in h} for _,W,p,_ in frames['TurnKick']]))
    atlas(folder/'Palette.png')
    package(folder)
    if blender:
        subprocess.run([blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',str(Path(__file__).with_name('blend.py')),'--',str(folder.resolve())],check=True)
    print(kind,folder.parent.name,checks['pair'],[m['review'] for m in checks['moves'].values()])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--blender')
    opt=p.parse_args()
    for fitted in (False,True):
        for kind in ('R6','R15'):generate(opt.out,kind,fitted,opt.blender)
