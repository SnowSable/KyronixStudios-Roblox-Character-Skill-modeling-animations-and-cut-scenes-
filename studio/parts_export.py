"""Split a rigid painted.glb into positioned material groups with a reversible Studio assembly."""
import argparse,copy,hashlib,json,math,struct
from pathlib import Path
from xml.etree import ElementTree as XML
import numpy as np
from motion import rig,cf,T,rot

def need(ok,msg):
    if not ok:raise ValueError(msg)
def checksum(data):return hashlib.sha256(data).hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def encode(d):return json.dumps(d,allow_nan=False,separators=(',',':')).encode()
def chunks(path):
    blob=path.read_bytes()
    magic,v,end,n,tag=struct.unpack_from('<4sIII4s',blob)
    need((magic,v,end,tag)==(b'glTF',2,len(blob),b'JSON'),'Expected binary glTF 2')
    doc=json.loads(blob[20:20+n]);m,key=struct.unpack_from('<I4s',blob,20+n)
    need(key==b'BIN\0' and len(blob)==28+n+m and len(doc['buffers'])==1,'Missing embedded buffer')
    return doc,memoryview(blob)[28+n:]
def block(doc,buf,i):
    view=doc['bufferViews'][i];start=view.get('byteOffset',0)
    need(view.get('buffer',0)==0 and 'byteStride' not in view and 0<=start<=start+view['byteLength']<=len(buf),'Expected packed Blender buffer')
    return buf[start:start+view['byteLength']]
def read(doc,buf,i):
    src=doc['accessors'][i];v=block(doc,buf,src['bufferView'])
    dtype={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[src['componentType']]
    d={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[src['type']]
    need(not src.get('sparse') and not src.get('normalized'),'Expected unquantized painted export')
    a=np.frombuffer(v,dtype,src['count']*d,offset=src.get('byteOffset',0)).reshape((-1,d))
    need(np.isfinite(a).all(),'Nonfinite mesh data')
    return a
def data(doc,buf,p,spin=False):
    attr=p['attributes']
    v=read(doc,buf,attr['POSITION']);n=read(doc,buf,attr['NORMAL'])
    uv=read(doc,buf,attr['TEXCOORD_0']) if 'TEXCOORD_0' in attr else np.zeros((len(v),2),dtype='<f4')
    idx=read(doc,buf,p['indices']).reshape((-1,3)).astype(np.int32)
    need(p.get('mode',4)==4 and 0<=idx.min()<=idx.max()<len(v)==len(uv)==len(n),'Invalid indexed mesh')
    if spin:
        # glTF +Z faces the camera. Rotate about world up to face Studio -Z without mirroring ink.
        v=v.copy();n=n.copy()
        v[:,::2]*=-1;n[:,::2]*=-1
    return v,n,uv,idx
def collect(src):
    exp=load(src/'Export.json');path=src/'Character.glb'
    need(exp['glb']==checksum(path.read_bytes()),'Export metadata does not match the GLB')
    doc,buf=chunks(path)
    need(not doc.get('animations') and len(doc['skins'])==1,'Export a stationary rigid skin')
    bones=exp['bind'];kind=exp['rig'];expected=rig(kind)
    need(set(bones)==set(expected),'Incomplete skeleton')
    groups={};body={};ids=doc['skins'][0]['joints']
    for node in doc['nodes']:
        if 'mesh' not in node:continue
        need(node.get('skin')==0 and not set(node)&{'matrix','translation','rotation','scale'},'Apply transforms before splitting')
        props=node['extras'];joint=props['joint'];ink=bool(props.get('inkHull',False))
        need(joint in bones,'Unknown segment')
        for p in doc['meshes'][node['mesh']]['primitives']:
            a=p['attributes'];w=read(doc,buf,a['WEIGHTS_0']);j=read(doc,buf,a['JOINTS_0'])
            k=ids.index(next(i for i in ids if doc['nodes'][i]['name']==joint))
            need(np.allclose(w.sum(axis=1),1) and (w[j!=k]==0).all(),'A painted layer has mixed weights')
            v,n,uv,f=data(doc,buf,p,True)
            if node['name']==joint:body.setdefault(joint,[]).append(v)
            groups.setdefault((joint,ink,p['material']),[]).append((v,n,uv,f))
    links={}
    for name,(parent,pivot) in bones.items():
        parent=parent or 'HumanoidRootPart'
        need(parent==expected[name][0],'Mismatched parent for '+name)
        v=np.vstack(body[name]);lo=v.min(0);hi=v.max(0)
        motor={'Head':'Neck','Torso':'RootJoint','LowerTorso':'Root','UpperTorso':'Waist'}.get(name,name)
        for a,b in [('UpperArm','Shoulder'),('LowerArm','Elbow'),('Hand','Wrist'),('UpperLeg','Hip'),('LowerLeg','Knee'),('Foot','Ankle'),(' Arm',' Shoulder'),(' Leg',' Hip')]:
            motor=motor.replace(a,b)
        x,y,z=pivot;m=T(-x,z,y)
        # Give R6 its classic joint axes, with custom translations taken from the fitted skeleton.
        if kind=='R6':
            if name in ('Head','Torso'):m[:3,:3]=[[-1,0,0],[0,0,1],[0,1,0]]
            else:m=m@rot(y=90 if name.startswith('Right') else -90)
        links[name]=dict(parent=parent,motor=motor,bind=cf(m),center=((lo+hi)*.5).tolist(),size=(hi-lo).tolist())
    from posing import measure
    vertices={j:np.vstack([part[0] for (n,ink,_),items in groups.items() if n==j and not ink for part in items]) for j in bones}
    for joint,props in measure(vertices).items():links[joint].update(props)
    return doc,buf,links,groups,exp
def batches(groups):
    for (joint,ink,mi),group in groups.items():
        a=[];nf=nv=0
        for v,n,u,idx in group:
            for i in range(0,len(idx),19900):
                unique,inv=np.unique(idx[i:i+19900].reshape(-1),return_inverse=True)
                vi=v[unique];fi=inv.reshape((-1,3))
                if nf+len(fi)>19900 or nv+len(vi)>59700:
                    yield joint,ink,mi,tuple(np.vstack(x) for x in zip(*a))
                    a=[];nf=nv=0
                a.append((vi,n[unique],u[unique],fi+nv))
                nf+=len(fi);nv+=len(vi)
        if a:yield joint,ink,mi,tuple(np.vstack(x) for x in zip(*a))
def pad(x,b=b'\0'):return x+b*((-len(x))%4)
def swatch(m):
    f=m['pbrMetallicRoughness'].get('baseColorFactor',[1,1,1,1])
    return [round(255*(12.92*x if x<.0031308 else 1.055*x**(1/2.4)-.055)) for x in f[:3]]
def convert(src):
    doc,buf,links,groups,exp=collect(src);out=src/'Studio';out.mkdir(exist_ok=True)
    res={k:copy.deepcopy(doc[k]) for k in ('materials','textures','images','samplers') if k in doc}
    res.update(asset=dict(version='2.0',generator='KyronixStudios Characters'),scene=0,scenes=[dict(name='Pieces',nodes=[])],
               nodes=[],meshes=[],accessors=[],bufferViews=[])
    for m in res['materials']:m.pop('extensions',None)
    blob=bytearray();pieces={}
    def put(b,target=None):
        v=dict(buffer=0,byteOffset=len(blob),byteLength=len(b))
        if target:v['target']=target
        blob.extend(b);blob.extend(b'\0'*((-len(blob))%4))
        res['bufferViews'].append(v)
        return len(res['bufferViews'])-1
    def arr(a,key):
        idx=key=='index';a=np.ascontiguousarray(a,dtype='<u2' if idx else '<f4')
        acc=dict(bufferView=put(a.tobytes(),34963 if idx else 34962),componentType=5123 if idx else 5126,
                 type='SCALAR' if idx else 'VEC'+str(a.shape[1]),count=a.size if idx else len(a))
        if key=='position':acc.update(min=a.min(0).tolist(),max=a.max(0).tolist())
        res['accessors'].append(acc);return len(res['accessors'])-1
    for im in res.get('images',[]):im['bufferView']=put(block(doc,buf,im['bufferView']))
    for i,(joint,ink,mi,(v,n,u,f)) in enumerate(batches(groups)):
        name='V%03d'%i;lo=v.min(0);hi=v.max(0);center=(lo+hi)/2
        need(np.all(hi-lo>=.001),'Thin or flat geometry in '+name+' needs a physical backing')
        attr=dict(POSITION=arr(v-center,'position'),NORMAL=arr(n,'normal'),TEXCOORD_0=arr(u,'uv'))
        m=res['materials'][mi]
        tex=m['pbrMetallicRoughness'].get('baseColorTexture')
        res['meshes'].append(dict(name=name,primitives=[dict(attributes=attr,indices=arr(f,'index'),material=mi)]))
        res['nodes'].append(dict(name=name,translation=center.tolist(),mesh=i))
        res['scenes'][0]['nodes'].append(i)
        pieces[name]=dict(joint=joint,ink=ink,size=(hi-lo).tolist(),center=center.tolist(),material=m['name'],
                          color=swatch(m),texture=tex is not None,triangles=len(f),twoSided=m.get('doubleSided',False) and not ink)
    res['buffers']=[dict(byteLength=len(blob))]
    js=pad(encode(res),b' ')
    payload=struct.pack('<4sIII4s',b'glTF',2,28+len(js)+len(blob),len(js),b'JSON')+js+struct.pack('<I4s',len(blob),b'BIN\0')+blob
    model=dict(schema=1,rig=exp['rig'],links=links,pieces=pieces,source=exp['glb'],geometry=checksum(payload))
    (out/'Pieces.glb').write_bytes(payload)
    (out/'MotionBind.json').write_bytes(encode(links))
    (out/'Assembly.json').write_bytes(encode(model))
    (out/'StudioKit.rbxmx').write_bytes(kit(model))
    verify(src)
def literal(v):
    if isinstance(v,dict):return '{'+','.join('['+literal(k)+']='+literal(x) for k,x in v.items())+'}'
    if isinstance(v,list):return '{'+','.join(literal(x) for x in v)+'}'
    if isinstance(v,str):
        need(all(ord(c)>=32 for c in v),'Invalid control character')
        return json.dumps(v,ensure_ascii=False)
    return json.dumps(v,allow_nan=False)
def item(parent,i,kind,name):
    el=XML.SubElement(parent,'Item',{'class':kind,'referent':'RBX'+str(i)})
    props=XML.SubElement(el,'Properties')
    XML.SubElement(props,'string',name='Name').text=name
    return el
def kit(model):
    root=XML.Element('roblox',version='4')
    folder=item(root,0,'Folder','FittedKit')
    for i,(name,s) in enumerate([('Assembly','return '+literal(model)),('FittedRig',Path(__file__).with_name('FittedRig.luau').read_text('utf-8'))]):
        obj=item(folder,i+1,'ModuleScript',name)
        XML.SubElement(obj.find('Properties'),'ProtectedString',name='Source').text=s
    return XML.tostring(root,encoding='utf-8',xml_declaration=False)
def verify(src):
    out=src/'Studio';m=load(out/'Assembly.json');path=out/'Pieces.glb'
    doc,buf,links,groups,exp=collect(src);d,b=chunks(path)
    need(m['links']==links and m['source']==exp['glb'] and m['geometry']==checksum(path.read_bytes()),'Stale assembly data')
    if (out/'MotionBind.json').exists():need(load(out/'MotionBind.json')==links,'Stale motion bind')
    need(kit(m)==(out/'StudioKit.rbxmx').read_bytes(),'Regenerate the assembly kit')
    need(len(doc.get('images',[]))==len(d.get('images',[])),'Missing texture')
    for a,c in zip(doc.get('images',[]),d.get('images',[])):
        need(block(doc,buf,a['bufferView'])==block(d,b,c['bufferView']),'Texture changed')
    total=0;error=0
    for (joint,ink,mi,(v,n,uv,f)),node in zip(batches(groups),d['nodes'],strict=True):
        p=d['meshes'][node['mesh']]['primitives'][0];e=m['pieces'][node['name']]
        need(e['joint']==joint and e['ink']==ink and p['material']==mi and 0<len(f)<=19900,'Changed grouping')
        w,n2,u2,f2=data(d,b,p)
        err=float(np.max(abs(w+np.array(e['center'])-v)))
        need(node['translation']==e['center'] and np.allclose(e['size'],np.ptp(v,axis=0),atol=1e-6) and err<.00001,'Moved geometry')
        need(np.array_equal(n,n2) and np.array_equal(uv,u2) and np.array_equal(f2,f),'Changed shading or topology')
        total+=len(f);error=max(error,err)
    need(total==exp['triangles'] and len(d['nodes'])==len(m['pieces']),'Missing triangles')
    print(exp['rig'],len(links),'joints,',len(d['nodes']),'pieces,',total,'triangles,',len(doc['images']),'embedded images. Max position error %.9g studs.'%error)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('actor',type=Path);p.add_argument('--verify',action='store_true')
    a=p.parse_args()
    (verify if a.verify else convert)(a.actor)
