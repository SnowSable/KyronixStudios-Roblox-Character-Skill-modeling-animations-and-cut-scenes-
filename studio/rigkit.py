"""Portable import helpers for a visual rig and optional data-driven costume layers."""
from pathlib import Path
from xml.etree import ElementTree as E
import json,numpy as np
from model import Shape,PALETTE
from motion import rig,T,cf
def costume(parts,kind,doc):
 shapes=Shape();shapes.parts=parts;colors=PALETTE.copy()
 for index,color in doc.get('colors',{}).items():
  if len(color)!=6 or len(bytes.fromhex(color))!=3:raise ValueError(color)
  colors[int(index)]=color
 for p in doc.get('geometry',[]):
  bone=p['bind'][kind];assert bone in parts
  if not 0<=p['color']<len(colors):raise ValueError('bad swatch')
  if p['type']=='profile':
   shapes.profile(bone,p['rings'],p['color'],p.get('sides',10),p.get('power',.8))
  elif p['type']=='strand':
   shapes.strand(bone,p['points'],p['radii'],p['color'],p.get('sides',6),p.get('flat',.6),p.get('axis',[0,0,1]))
  else:raise ValueError('unknown geometry')
 return colors
def metadata(data):
 meta={}
 for n,(p,pivot) in data['h'].items():
  v=np.asarray(data['parts'][n][0])
  name={'Head':'Neck','Torso':'RootJoint','LowerTorso':'Root','UpperTorso':'Waist'}.get(n,n)
  for child,motor in [('UpperArm','Shoulder'),('LowerArm','Elbow'),('Hand','Wrist'),('UpperLeg','Hip'),('LowerLeg','Knee'),('Foot','Ankle'),(' Arm',' Shoulder'),(' Leg',' Hip')]:
   name=name.replace(child,motor)
  meta[n]=dict(parent=p,bind=cf(T(*pivot)),size=np.ptp(v,axis=0).tolist(),center=((v.min(0)+v.max(0))*.5).tolist(),motor=name)
 return meta
def package(out):
 doc=E.Element('roblox',version='4');folder=E.SubElement(doc,'Item',{'class':'Folder','referent':'RBX0'})
 E.SubElement(E.SubElement(folder,'Properties'),'string',name='Name').text='Kyronix'+out.name
 def module(n,source):
  node=E.SubElement(folder,'Item',{'class':'ModuleScript','referent':'RBX'+str(len(folder))})
  props=E.SubElement(node,'Properties')
  E.SubElement(props,'string',name='Name').text=n
  E.SubElement(props,'ProtectedString',name='Source').text=source
 def data(name,obj):
  text=json.dumps(obj,separators=(',',':'),allow_nan=False)
  if ']==]' in text:raise ValueError('Unsafe module delimiter')
  module(name,'return game:GetService("HttpService"):JSONDecode([==['+text+']==])')
 here=Path(__file__).parent
 for n in ['Playback','Combo','Rig','SprintWind']:module(n,(here/(n+'.luau')).read_text(encoding='utf8'))
 if (out/'Character.json').exists():data('Assembly',metadata(json.loads((out/'Character.json').read_text())))
 for file in sorted(out.glob('*.events.json')):data('Events_'+file.name.split('.')[0],json.loads(file.read_text()))
 E.ElementTree(doc).write(out/'StudioKit.rbxmx',encoding='utf-8',xml_declaration=True)
if __name__=='__main__':
 import sys
 for file in Path(sys.argv[1]).rglob('Checks.json'):package(file.parent)
