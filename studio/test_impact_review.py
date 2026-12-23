import unittest
from types import SimpleNamespace

import numpy as np

from impact_review import attack_path, dash, report, support, travel
from motion import cf, rig, rot, T
from direction import apply


class Trial:
    rate = 30
    end = 12

    def __init__(self, kind='R15', drag=False, stiff=False, common=0):
        self.drag, self.stiff, self.common = drag, stiff, common
        self.links = {}
        for name, (parent, pivot) in rig(kind).items():
            entry = dict(parent=parent, bind=cf(T(*pivot)), center=pivot)
            if name.endswith(('Foot', ' Leg')):
                entry['sole'] = [[0,0,0]]
            self.links[name] = entry
        actor = SimpleNamespace(links=self.links,
                point=lambda w,n,k: apply(w[n],self.links[n][k]))
        self.cast = {'A':actor, 'B':actor}
        self.doc = {'contacts': [dict(frame=8, name='Punch',
            target={'actor':'B','joint':'UpperTorso' if kind=='R15' else 'Torso'},
            **{'from':{'actor':'A','joint':'LeftHand' if kind=='R15' else 'Left Arm'}})]}

    def pose(self, role, f):
        if role == 'A':
            x = np.clip(f-3,0,5)*5
            y = 0 if self.drag else np.clip(f-3,0,1)*2
        else:
            x,y = 26,0
        root = T(x+self.common*f,y,0)
        w = dict.fromkeys(self.links, root)
        w['HumanoidRootPart'] = root
        if role == 'B' and not self.stiff:
            w['Torso' if 'Torso' in self.links else 'UpperTorso'] = root @ rot(max(0,f-8)*16,0,0)
        return w


class TestImpact(unittest.TestCase):
    def test_profile(self):
        v = attack_path([1,0,0],[11,0,0],[0,.5,1],lift=2)
        np.testing.assert_allclose(v[[0,2]],[[1,0,0],[11,0,0]])
        self.assertGreater(v[1,0],6.)
        self.assertEqual(v[1,1],2)
        with self.assertRaises(ValueError):
            attack_path([0,0,0],[1,2,3],1.2)

    def test_first_crossing(self):
        t = np.arange(6)
        root = np.c_[[0,0,0,8,16,10],np.zeros((6,2))]
        result,_ = travel(t,root,30)
        np.testing.assert_allclose(result['coreFrames'],[2.125,3.125])
        with self.assertRaises(ValueError):
            travel(t,root*0,30)

    def test_rigs(self):
        for kind in ('R6','R15'):
            d = Trial(kind)
            r = dash(d,'A',0,3,8,'Right')
            self.assertEqual(r['rig'],kind)
            self.assertEqual(r['review'],[])
            self.assertEqual('coreLowKneeFraction' in r['feet']['Right'],kind=='R15')
            self.assertEqual(r['followUpSeconds'],0)
            self.assertGreater(report(d)['contacts'][0]['chestTurnDegrees'],40.)

    def test_drag_and_hold(self):
        d = Trial(drag=True,stiff=True)
        self.assertTrue(any('dragging' in s for s in dash(d,'A',0,3,8)['review']))
        hit = report(d)['contacts'][0]
        self.assertTrue(any('rigid' in s for s in hit['review']))
        self.assertIsNone(hit['changeSeconds'])

    def test_shared_motion(self):
        a,b = (report(Trial(common=v))['contacts'][0] for v in (0,24))
        self.assertEqual(a,b)

    def test_anchor(self):
        stats,_ = support(np.array([T(0,0,0),T(2,0,0)]),[[0,0,0],[1,0,0]],0,.1)
        self.assertEqual(stats['drift'],2.)

    def test_input(self):
        for args in [('A',2,1,8),('B',0,1,10),('A',0,3,15),('Z',0,2,8)]:
            with self.assertRaises(ValueError):
                dash(Trial(),*args)
        d = Trial()
        d.doc['contacts'] = [{'frame':4,'from':{'prop':'blade'},'target':{'point':[1,2,3]}}]
        self.assertEqual(report(d)['skippedNonActor'],1)
        self.assertIsNone(dash(d,'A',0,3,8)['followUpSeconds'])

