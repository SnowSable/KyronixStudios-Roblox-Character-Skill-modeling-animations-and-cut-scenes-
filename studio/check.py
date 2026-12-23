"""Regression suite, including an independent decode of the exported pose tree."""
from build import *
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import struct
def glb(path,kind,skinned):
 b=path.read_bytes();magic,ver,size,n,typ=struct.unpack('<4s4I',b[:20])
 assert magic==b'glTF' and ver==2 and size==len(b)
 d=json.loads(b[20:20+n]);count=0;nodes=[o for o in d['nodes'] if 'mesh' in o]
 assert len(nodes)==len(rig(kind))
 assert all('bufferView' in im for im in d['images'])
 if not skinned:assert {o['name'] for o in nodes}==set(rig(kind))
 for o in nodes:
  if skinned:assert 'skin' in o and d['skins'][o['skin']]['joints']
  for p in d['meshes'][o['mesh']]['primitives']:
   a=p['attributes'];assert 'TEXCOORD_0' in a and 'material' in p
   if skinned:assert 'JOINTS_0' in a and 'WEIGHTS_0' in a
   count+=d['accessors'][p['indices']]['count']//3
 assert count<=11999
 if path.name=='Motion.glb':assert d['animations']
 return count
def check(out,kind):
 for n in ['Bind.glb','Motion.glb','Pieces.glb']:
  if (out/n).exists():assert glb(out/n,kind,n!='Pieces.glb')==json.loads(read(out/'Checks.json'))['triangles']
 seq=E.parse(out/'Tempest.rbxmx')
 D=json.loads(read(out/'Character.json'));events=json.loads(read(out/'Tempest.events.json'))
 fs=seq.findall(".//Item[@class='Keyframe']");assert len(fs)==len(D['frames'])==187
 def visit(node,M,parent):
  n=node.find('Properties/string').text
  if n!='HumanoidRootPart':
   par,p=D['h'][n];assert par==parent
   j=T(*p);transform=mat([float(x.text) for x in node.find('Properties/CoordinateFrame')])
   M=M@j@transform@np.linalg.inv(j)
   assert np.max(abs(M-mat(D['frames'][i][n])))<1e-4
  for child in node.findall('Item'):visit(child,M,n)
 for i,f in enumerate(fs):visit(f.find("Item[@class='Pose']"),T(*events['path'][i][1:]),None)
 assert set(events['markers'])==set(MARK)
def test():
 for k in ['R6','R15']:
  for quality in ['high','medium','low','classic','mobile']:
   for d in ['warden']:
    for blind in [True,False]:audit(make(k,d,quality,blind,True),k)
  for style in STYLES:
   frames=solve(clip('Tempest'),k,style)
   assert len(frames)==187 and frames[-1][3][:2].tolist()==[360,1080]
  for look in LOOKS:
   frames=solve(clip('Run'),k,look=look)
   assert all(np.allclose(m,frames[-1][1][n]) for n,m in frames[0][1].items())
  with TemporaryDirectory() as tmp:
   p=Path(tmp)
   args=SimpleNamespace(out=p,bind=None,design='warden',quality='medium',blind=False,weapon=False,style='martial',look='extreme',moves='Tempest',source=None,fps=60,baked=False,blender=None,costume=None)
   build(args,k);check(p/k,k)
   temp=rigkit.metadata(json.loads(read(p/k/'Character.json')))
   for n,row in temp.items():
    if n.endswith(('Foot',' Leg')):row['sole']=[[row['center'][0],0,0]]
    row['bind']=cf(mat(row['bind'])@rot(37,81,5))
   save(p/'test-bind.json',temp)
   args.bind=p/'test-bind.json';args.out=p/'calibrated';args.baked=True;build(args,k)
   assert json.loads(read(args.out/k/'Tempest.events.json'))['path']==[]
  with TemporaryDirectory() as sword_folder:
   for name in ('Dash','Tempest'):
    args.bind=None;args.baked=False;args.weapon=True;args.look='anime';args.moves=name
    args.out=Path(sword_folder)/name
    build(args,k)
    stats=json.loads(read(args.out/k/'Checks.json'))['moves'][name]
    assert stats['minTip']>=0 and stats['maxFkError']<1e-4
    if name=='Tempest':check(args.out/k,k)
  spec=clip('Idle');spec['targets']=[dict(span=[0,2],side='Right',limb='arm',target=[1.03,3.3,-1.12],tip=[1.15,2.28,0],pole=[2.5,3.0,0],orientation=[0,0,0])]
  W=solve(spec,k)[60][1]
  if k=='R15':assert np.allclose((W['RightHand']@np.r_[1.15,2.28,0,1])[:3],[1.03,3.3,-1.12])
 try:solve(dict(keys=[(0,*REST),(0,*GUARD)],markers={}),"R15")
 except ValueError:pass
 else:raise AssertionError('invalid time accepted')
 print('Dual rig regressions passed')
if __name__=='__main__':
 test()
 if len(sys.argv)>1:
  root=Path(sys.argv[1])
  active=json.loads((root/'Active.json').read_text(encoding='utf8'))
  if not active:raise ValueError('No active examples declared')
  for key,mode in active.items():
   folder=(root/key).resolve()
   if not folder.is_relative_to(root.resolve()) or not folder.is_dir():raise ValueError(key)
   if mode=='legacy':
    if json.loads(read(folder/'Character.json'))['design']!='warden':raise ValueError(key)
    for name in ['Bind.glb','Motion.glb','Pieces.glb']:glb(folder/name,folder.name,name!='Pieces.glb')
   elif mode=='painted':
    from review import check_review
    check_review(folder,True)
   else:raise ValueError(mode)
  print('Showcase passed')
