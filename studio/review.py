"""Run automated evidence checks and keep human readability decisions separate."""
import hashlib,json,sys,argparse
from pathlib import Path
from PIL import Image,ImageStat
STAGES='base silhouette face paint hair layers palms movement export'.split()
SHOTS='Front Portrait Angle-90 Angle-42 Angle42 Angle90 Angle180 Hero Distance Face Face-45 Face45 Face90 Paint PaintBack Unlit Silhouette Reach Stride Kick Hair0 Hair44 Hair90 Hair180 HairTop HairFrontHigh HairRearHigh'.split()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,why):
 if not ok:raise ValueError(why)
def scalp_ok(data,glb):
 require(data['glb']==glb and len(data['views'])==11,'Repeat crown scan on this revision')
 require(all(x['largest']<24 and x['visible']<100 for x in data['views']),'Repair visible construction cap and repeat coverage')
def continuous_ok(data,exp):
 require(data['glb']==exp['glb'],'Repeat hair inspection after export')
 require(len(data['components'])==1 and data['components'][0]>3,'Detached or stacked hair geometry')
 require(data['triangles']==exp['parts']['Hair'][0],'Hair triangle mismatch')
 require(data['badEdges']==data['badVertices']==data['degenerate']==0,'Repair hair topology')
 require(set(data['zones'])=={'crown','brow','rear','sides'},'Missing coverage region')
 for name,zone in data['zones'].items():
  require(zone['samples']>0 and zone['exposed']==0,'Exposed head in '+name+' region')
def decisions(doc,proof):
 require(doc['proof']==proof and doc.get('decision')=='approved','Draft, rejected or stale review')
 require(len(doc['traits'])>=3 and doc['sources'],'Identify reference roles and cues')
 for k in STAGES:
  a=doc['checks'][k]
  require((a['status']=='pass' or (a['status']=='not applicable' and k in ['hair','face','layers'])) and len(a['note'].strip())>10,k+' needs review')
def eye_intent(rows,boxes,plan):
 if plan is None:
  for row,box in zip(rows,boxes):
   require(abs(row[1]-row[0])<=max(2,.04*box[2]),'slanted lid in neutral expression')
 else:
  require(plan.get('intent')=='angled' and len(plan['delta'])==2,'Declare reference angles')
  tol=plan.get('tolerance',3)
  require(0<=tol<=10,'Check lid tolerance')
  for row,delta in zip(rows,plan['delta']):
   require(abs((row[1]-row[0])-delta)<=tol,'Expression differs from reference')
 require(abs(sum(rows[0])-sum(rows[1]))<=6,'eyes at different heights')
def level_eyes(folder,regions):
 import numpy as np
 arr=np.array(Image.open(folder/'Review/Face.png').convert('RGB'))
 plan=regions if isinstance(regions,dict) else None
 if plan:regions=plan['boxes']
 require(len(regions)==2,'mark two eye boxes on Face.png')
 rows=[]
 for x,y,w,h in regions:
  dark=(arr[y:y+h,x:x+w].max(axis=2)<115)
  result=[]
  for ratio in [.15,.85]:
   col=round(w*ratio)
   sample=dark[:,max(0,col-2):col+3]
   where=np.where(sample.sum(axis=1)>=3)[0]
   require(len(where)>0,'no dark upper lid in marked region')
   result.append(int(where[0])+y)

  rows.append(result)
 eye_intent(rows,regions,plan)
 return rows
def export_sizes(path):
 import io,struct
 b=path.read_bytes()
 magic,version,length,n,kind=struct.unpack_from('<4sIII4s',b)
 require((magic,version,length,kind)==(b'glTF',2,len(b),b'JSON'),'Invalid GLB header')
 doc=json.loads(b[20:20+n])
 size,key=struct.unpack_from('<I4s',b,20+n)
 require(key==b'BIN\0' and n+28+size<=length,'Missing embedded buffer')
 sizes={}
 for image in doc.get('images',[]):
  if 'bufferView' not in image:continue
  view=doc['bufferViews'][image['bufferView']]
  start=view.get('byteOffset',0)
  stop=start+view['byteLength']
  require(view['buffer']==0 and 0<=start<stop<=size,'Bad texture offset')
  with Image.open(io.BytesIO(b[28+n+start:28+n+stop])) as im:
   sizes[image.get('name')]=im.size
 return sizes

def check_hairline(plan,result):
 require(0<plan['depth']<=1 and result['intersections']>0,'Check scalp contact')
 points=plan['landmarks']
 require(len(points)==len(result['samples']) and len(set(p[0] for p in points))>=3,'Mark distinct hairline points')
 for (x,target,tolerance),row in zip(points,result['samples']):
  require(-1<x<1 and 0<=target<=1 and 0<tolerance<=.2 and x==row['x'],'Invalid hairline landmark')
  require(row['contact'] is not None and abs(row['contact']-target)<=tolerance,'Hairline misplaced at x='+str(x))
  require(row['band'] is not None and 0<=row['band']<=plan['maxBand']<=1,'Exposed support below fringe at x='+str(x))

def check_review(folder,release=False):
 root=Path(folder).resolve();art=read(root/'Art.json');exp=read(root/'Export.json')
 evidence=read(root/'Proof.json')
 for f in ['Character.glb','Character.blend','Art.json','Layers.json','Export.json']+['Review/'+n+'.png' for n in SHOTS]:
  require(f in evidence,'missing view or export '+f)
 for f,h in evidence.items():
  p=(root/f).resolve()
  require(p.is_relative_to(root) and p.is_file() and digest(p)==h,'missing or stale '+f)
  if f.startswith('Review/') and f.endswith('.png'):
   with Image.open(p) as im:
    require(max(ImageStat.Stat(im.convert('RGB')).stddev)>3,'blank view '+f)
 require(art['quality']==exp['quality'] and art['rig']==exp['rig'],'wrong rig or quality')
 from turnaround import project,export_differences
 require(project(root,art)==exp.get('turnaround'),'Turnaround changed since export')
 if exp.get('turnaround'):
  deltas=export_differences(root/'Source'/'Turnaround',art['rig'],exp['parts'])
  print('Turnaround differences in studs. Check rest pose, clothing and accessories.',deltas)
  if release:
   notes=read(root/'Review.json').get('turnaround',{})
   require(all(isinstance(notes.get(k),str) and notes[k].strip() for k in
               ['source','front','profiles','back','diagonals','crown','soles','differences']),
           'Record the reopened turnaround and original likeness check')
 require(exp['glb']==evidence['Character.glb'],'export revision changed')
 require(exp['triangles']<=art.get('budget',11999),'project triangle budget exceeded')
 require(len(exp['palms'])==2 and exp['palms']==art['palms'],'palm finish changed')
 if art.get('partReviews'):
  from parts import assemble
  require('Plan.json' in evidence,'Missing part plan')
  assemble(root,check=True)
 if art.get('fitted'):
  from fitted import verify
  require('Fit.json' in evidence,'Missing fitted rig')
  verify(read(root/'Fit.json'),exp['fitted'])
  if art.get('partReviews'):
   require('Review/InnerArms.png' in evidence,'Expose both inner arms in the test pass')
   for side in ('Left','Right'):
    for angle in ('Raised','RaisedRear'):
     require('Review/'+angle+side+'.png' in evidence,'Repeat both raised leg views')
  for view in ['TorsoFront','TorsoRear','TorsoSide','Back','Registered','Anatomy','AnatomyBack']:
   require('Review/'+view+'.png' in evidence,'Missing fitted view '+view)
 if 'hairline' in art:
  require(art.get('hairStyle')=='continuous','Hairline scan needs continuous hair')
  for side in ['Front','Left','Right']:
   require('Review/Hairline'+side+'.png' in evidence,'Inspect hairline from '+side)
  from hair_fit import fringe
  flow=read(root/'Flow.json')
  check_hairline(art['hairline'],flow['hairline'])
  fringe(art['hairline'],flow)
 if art.get('hairStyle')=='continuous':
  require('Flow.json' in evidence and 'Hair' in exp['parts'] and art.get('hairMaterials') and not art.get('cap'),'Missing continuous hair evidence')
  flow=read(root/'Flow.json')
  continuous_ok(flow,exp)
  if art.get('hairFit'):
   from hair_fit import quality
   require('Source/Contours.json' in evidence,'Missing silhouette measurements')
   unmet=quality(flow,read(root/'Source/Contours.json'),art)
   require(unmet==flow.get('differences',[]),'List all measured head differences')
   if unmet:
    print('Silhouette targets still open',', '.join(unmet))
    if release:
     notes=read(root/'Review.json').get('acceptedDifferences',{})
     require(all(len(notes.get(k,'').strip())>15 for k in unmet),'Refit or document the accepted difference for each view')
 elif art.get('hairMaterials'):
  require('Hair' in exp['parts'] and art.get('cap'),'declare the base cap and consolidate hair')
 if art.get('cap'):scalp_ok(read(root/'Scalp.json'),exp['glb'])
 if art.get('textureMinimum'):embedded=export_sizes(root/'Character.glb')
 for view,dims in [('Full4K',(3072,4096)),('Detail4K',(4096,4096))]:
  file='Review/'+view+'.png'
  if file in evidence or art.get('frames',{}).get(view):
   require(file in evidence,'Missing ultra proof '+view)
   with Image.open(root/file) as im:require(im.size==dims,'Wrong proof dimensions '+view)
 for name,minimum in art.get('textureMinimum',{}).items():
  filename='Source/'+name+'.png'
  require(filename in evidence,'missing high-resolution art '+name)
  with Image.open(root/filename) as texture:
   require(embedded.get(name)==texture.size,'Missing or resized embedded texture '+name)
   require(max(texture.size)>=minimum,'insufficient long edge for '+name)
 for key in art.get('ink',{}).get('widths',{}):
  require('Ink '+key in exp['parts'],'Missing outline '+key)
 for group in art.get('strokes',[]):
  require(group['name'] in exp['parts'],'Missing hair strokes')
 for x in art['paint'].values():
  for key,v in x.items():
   if isinstance(v,str) and not v.startswith('#'):
    require('Source/'+v+'.png' in evidence,'missing paint '+v)
    with Image.open(root/'Source'/(v+'.png')) as im:
     require(len(im.convert('RGB').getcolors(64) or range(65))>16,'paint reduced to flat swatches '+v)
 if (root/'Eyes.json').exists():print('Upper eye stroke endpoints',level_eyes(root,read(root/'Eyes.json')))
 key=digest(root/'Proof.json')
 if release:decisions(read(root/'Review.json'),key)
 return key
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('folder',type=Path);parser.add_argument('--release',action='store_true')
 args=parser.parse_args();key=check_review(args.folder,args.release)
 path=args.folder/'Review.json'
 if not path.exists():
  draft=dict(proof=key,traits=[],sources=[],decision='draft',checks={k:dict(status='unverified',note='') for k in STAGES})
  if read(args.folder/'Export.json').get('turnaround'):
   draft['turnaround']=dict.fromkeys(['source','front','profiles','back','diagonals','crown','soles','differences'],'')
  path.write_text(json.dumps(draft,indent=2))
 print('Approved review matches evidence' if args.release else 'Technical evidence passed. Visual review remains separate.')