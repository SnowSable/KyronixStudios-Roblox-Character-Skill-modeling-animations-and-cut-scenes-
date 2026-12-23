import json, unittest
import numpy as np
from pathlib import Path
from tempfile import TemporaryDirectory
from reference_bank import modules,rank,BASE
from test_routing import measured,example
from motion import clip,solve,rig,rot
from direction import Actor
from landmark_motion import fit
from transition import join,choose
from mechanics import plan,TIERS,inspect

class Lab(unittest.TestCase):
    def test_roll_twist_and_pivot(self):
        _,carry,d=modules()
        key=d.P(H=[8,3,29,.1,-.03,.08],RA=[34,28,0,.02,.03,83],LL=[17,9,0,0,0,-121])
        w=d.pose(key)
        replay=d.pose(carry.from_frame(w))
        for n in w:
            for a,b in zip(w[n],replay[n]):np.testing.assert_allclose(a,b,atol=1e-8)
        self.assertEqual(len(d.build([(0,d.Z),(4,key)],lambda t:0)),5)
        self.assertAlmostEqual(carry.blend(d.Z,key,.5)['H'][2],14.5)

    def test_full_turn(self):
        _,carry,d=modules()
        fs=[d.pose(d.P(RA=[0,0,0,0,0,tw])) for tw in range(0,721,30)]
        self.assertAlmostEqual(carry.keys(fs,[(0,0),(24,48)])[-1][1]['RA'][5],720)

    def test_rank_masks_and_aliases(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            (root/BASE).mkdir(parents=True)
            row=dict(id='test/run',category='run',digest='x',canonical='test/run',extra=[],missing=[],
                     seconds=.7,keys=10,loop=True,credit='test')
            rows=[row,dict(row,id='alt/run'),dict(row,id='odd/run',digest='y',missing=['Head'])]
            (root/BASE/'Bank.json').write_text(json.dumps(rows))
            self.assertEqual(rank(root,'run',need=['Head']),[row])
            self.assertEqual(rank(root,'run',loop=False),[])
            self.assertEqual(rank(root,'alt')[0]['id'],'alt/run')

    def test_tiers(self):
        self.assertEqual([plan(n)['fps'] for n in TIERS],[30,60,60,120,120])
        self.assertEqual([len(plan(n)['passes']) for n in TIERS],[1,2,3,4,5])

    def test_direction_keeps_contact_times(self):
        from performances import direct
        for tier in TIERS:
            doc=direct('Startle',tier)
            self.assertEqual(doc['markers'],clip('Startle')['markers'])
            for rig_name in ('R6','R15'):
                self.assertGreater(len(solve(doc,rig_name,fps=30)),30)
        self.assertNotEqual(direct('Startle','cinematic')['rigs'],direct('Startle','elite')['rigs'])

    def test_floor_repair(self):
        doc=example()
        for row in doc['frames']:
            row['support']=[]
            row['orientations']={'RightFoot':rot(40)[:3,:3].tolist()}
        doc['floor']=0.
        result=fit(doc,measured('R15'))['reference']['floorRepair']
        self.assertLess(result['minBefore'],-.1)
        self.assertGreaterEqual(result['minAfter'],-1e-7)
        doc['frames'][1]['orientations']['RightFoot']=(-np.eye(3)).tolist()
        with self.assertRaises(ValueError):fit(doc,measured('R15'))

    def test_stance(self):
        for k in ('R6','R15'):
            h=rig(k)
            sole={n:r['sole'] for n,r in measured(k).items() if 'sole' in r}
            spec=clip('LiftCarry')
            frames=solve(spec,k,sole=sole,fps=30)
            for _,W,p,_ in frames:
                for n,pts in sole.items():
                    self.assertLess(abs((pts@W[n][1,:3]).min()+W[n][1,3]+p[1]),1e-6)
            self.assertGreater(inspect(frames,h,sole,spec)['verticalRange'],.12)

    def test_edit(self):
        actors=[]
        for kind in ('R6','R15'):
            links=measured(kind)
            sole={n:r['sole'] for n,r in links.items() if 'sole' in r}
            actors.append(tuple(Actor(links,solve(clip(n),kind,sole=sole,fps=30)) for n in ('Idle','StrideWalk')))
        score,start,entry=choose(actors,.27,0.)
        self.assertTrue(np.isfinite(score))
        for a,b in actors:
            kind='R6' if 'Torso' in a.links else 'R15'
            e=dict(name='a',rig=kind,markers={'Cue':0.})
            doc=join(a,b,e,dict(e,name='b'),start,entry,.27)
            self.assertIn('B_Cue',doc['markers'])
            self.assertTrue(doc['transition']['anchor'])
            self.assertGreater(len(solve(doc,kind)),60)
            with self.assertRaises(ValueError):join(a,b,e,e,start,.05,.27)
        with self.assertRaises(ValueError):choose([(actors[0][0],actors[1][1])],.28,0.)

