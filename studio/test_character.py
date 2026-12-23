"""Regression tests for retired fixtures, geometry, hair coverage and review decisions."""
import unittest,json,tempfile,sys,shutil
from pathlib import Path
from review import decisions,scalp_ok,check_review
from hair import section
from model import make
class Tests(unittest.TestCase):
 def test_rejected(self):
  for rig in ['R6','R15']:
   for name in [None,'oracle']:
    with self.assertRaises(ValueError):make(rig,name)
 def test_coverage(self):
  for n in [0,23,24,760]:
   a=dict(glb='id',views=[dict(largest=n,visible=n)]*11)
   if n<24:scalp_ok(a,'id')
   else:
    with self.assertRaises(ValueError):scalp_ok(a,'id')
   with self.assertRaises(ValueError):scalp_ok(a,'stale')
 def test_decision(self):
  for mode in ['draft','rejected']:
   with self.assertRaises(ValueError):decisions(dict(decision=mode,proof='id'),'id')
 def test_continuous(self):
  from review import continuous_ok
  exp=dict(glb='id',parts={'Hair':[128]})
  zones={k:dict(samples=10,exposed=0) for k in ('brow','rear','sides','crown')}
  good=dict(glb='id',components=[66],triangles=128,badEdges=0,badVertices=0,degenerate=0,zones=zones)
  continuous_ok(good,exp)
  for change in [dict(glb='old'),dict(components=[66,3]),dict(badEdges=1),dict(badVertices=1),dict(degenerate=1),dict(triangles=126),dict(zones={})]:
   with self.assertRaises(ValueError):continuous_ok(good|change,exp)
  for key in zones:
   with self.assertRaises(ValueError):continuous_ok(good|dict(zones=zones|{key:dict(samples=10,exposed=1)}),exp)
 def test_hairline(self):
  from review import check_hairline
  plan=dict(depth=.18,maxBand=.16,landmarks=[[x,.69,.04] for x in [-.32,0,.32]])
  samples=[dict(x=x,contact=.69,band=.12) for x in [-.32,0,.32]]
  good=dict(intersections=10,samples=samples)
  check_hairline(plan,good)
  for err in [dict(band=.22),dict(contact=.6325),dict(band=None),dict(contact=None)]:
   with self.assertRaises(ValueError):check_hairline(plan,dict(intersections=10,samples=[samples[0],samples[1]|err,samples[2]]))
  with self.assertRaises(ValueError):check_hairline(plan,good|dict(intersections=0))
 def test_normalized(self):
  from sheet_uv import project
  panel=dict(normalized=True,frontCenter=[.5,.5],span=[1,1])
  for size in (512,1400,4096):
   self.assertEqual(project(panel,.25,0,.75,0,(size,size)),(.25,.75))
 def test_expression(self):
  from review import eye_intent
  boxes=[[0,0,100,100]]*2
  plan=dict(intent='angled',delta=[24,-24],tolerance=2)
  slant=[[30,54],[54,30]]
  neutral=[[42,42],[42,42]]
  eye_intent(slant,boxes,plan)
  eye_intent(neutral,boxes,None)
  with self.assertRaises(ValueError):eye_intent(neutral,boxes,plan)
  with self.assertRaises(ValueError):eye_intent(slant,boxes,None)
 def test_sections(self):
  for mode in ['high','medium','low','classic','mobile']:
   a=section('Crown',[[0,0,0],[0,0,.5],[.1,0,.7],[.25,0,1]],.08,[0,-1,0],detail=mode)
   self.assertEqual(a['bind'],'Head')
   self.assertEqual(len(a['faces']),len(a['uv']))
   edges={}
   for f,uv in zip(a['faces'],a['uv']):
    self.assertEqual(len(f),len(uv))
    for i,j in zip(f,f[1:]+f[:1]):
     k=tuple(sorted([i,j]));edges[k]=edges.get(k,0)+1
   self.assertEqual(set(edges.values()),{2})
if __name__=='__main__':
 if len(sys.argv)>1:
  src=Path(sys.argv.pop())
  check_review(src)
  with tempfile.TemporaryDirectory() as td:
   copy=Path(td)/'proof';shutil.copytree(src,copy)
   (copy/'Review/HairTop.png').unlink()
   with Tests().assertRaises(ValueError):check_review(copy)
 unittest.main()
