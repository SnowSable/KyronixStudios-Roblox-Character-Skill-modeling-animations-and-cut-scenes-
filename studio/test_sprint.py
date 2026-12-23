"""Regression cases use a synthetic rig and numerical pose landmarks. No source media required."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
from io import StringIO
from xml.etree import ElementTree as ET
import unittest
import numpy as np
from test_flow import replay,clip,rig
from posing import warp,resolve
from running import running
from sprint_wind import exchanges,wind
from cycle_study import recurrence,align
from compare_motion import load,compare
from take_slice import cut,extract
from take import build_actor
from library import authored
from motion_check import verify_set
from duet import dummy

def nearest(samples,f):
    return min(samples,key=lambda s:abs(s[0]*30-f))

class SprintTest(unittest.TestCase):
    def test_approved_run(self):
        # World-space pitches from a reviewed 16-frame cycle, including the two obscured passes.
        angles={
            'Torso':[-40.16,-42.89,-44.57,-44.63,-45.95,-51.4,-52.03,-49.29,-44.78,-43.81,-45.16,-45.09,-50.29,-52.11,-50.33,-43.96],
            'Right Arm':[-67.94,-64.06,-64.06,-62.11,-11.83,83,91,89,86,91,75,23.59,-69.88,-78.57,-77.61,-70.84],
            'Right Leg':[45,43,37,29,11.63,-68,-91,-100,-107,-111,-95,-18.98,13,29,35,41],
            'Left Arm':[95,84,79,71,26.01,-75.68,-82.5,-83.5,-80.5,-76.64,-64.06,-28.78,79,91,86,96],
            'Left Leg':[-110,-101,-96,-89,-18.76,21,30,38,45.4,42.8,34,14.36,-47,-85,-97,-103]}
        seq,r=replay(clip('Sprint'))
        for n,a in angles.items():
            M=np.stack([min(seq,key=lambda row:abs(30*row[0]-frame))[1][n] for frame in range(16)])
            np.testing.assert_allclose(np.rad2deg(np.arctan2(M[:,2,1],M[:,1,1])),a,atol=.02)
        for side in ('Left','Right'):
            z=r['runs'][0]['feet'][side]
            self.assertLess(z['frontAboveHip'],0.)
            self.assertGreater(z['rearAboveHip'],.3)
            self.assertLess(z['lateralFraction'],.06)
        self.assertGreater(r['pivots']['Right Leg'],.08)

    def test_cyclic_velocity(self):
        from flow import Curve
        c=Curve([[0,0],[1,1],[2,-1],[3,0]],1,3,True)
        self.assertGreater(c.curve.derivative()(0)[0],.5)
        np.testing.assert_allclose(c.curve.derivative()(0),c.curve.derivative()(3))

    def test_weight_and_seam(self):
        for k in ('R6','R15'):
            seq,r=replay(clip('Sprint'),k)
            self.assertFalse(r['flags'],r['flags'])
            self.assertEqual(len(r['stances']),6)
            self.assertEqual(r['runs'][0]['plants'],[['Right'],['Left']]*3)
            for s in r['stances']:
                for part in s['feet'].values():
                    self.assertLess(part['rollSlip'],.002)
                    self.assertLess(part['soleError'],.02)
            self.assertAlmostEqual(seq[-1][2][1],seq[0][2][1],places=6)
            for n in rig(k):
                np.testing.assert_allclose(seq[-1][1][n],seq[0][1][n],atol=1e-5)
            speed=[np.linalg.norm(x[2]-y[2])/(30*(x[0]-y[0])) for y,x in zip(seq,seq[1:])]
            self.assertLess(max(speed),1.18)
            variant=resolve(clip('Sprint'),k,'anime')
            self.assertEqual(variant['markers']['Exchange_R01'],4/30)
            self.assertEqual(variant['markers']['Exchange_L02'],11/30)
            if k=='R15':
                self.assertLess(max(r['pivots'].values()),1.e-5)
                self.assertGreater(r['speed']['RightLowerLeg'],20)
                self.assertAlmostEqual(variant['markers']['Push_R01'],3.75/30)
            else:self.assertAlmostEqual(variant['markers']['Push_L02'],10.98/30)

    def test_lead_and_corner(self):
        for k in ('R6','R15'):
            seq,r=replay(clip('SprintTurn'),k)
            self.assertFalse(r['flags'],r['flags'])
            self.assertEqual(r['runs'][0]['plants'][0],['Left'])
            self.assertLess(abs(seq[-1][2][0]),.001)
            self.assertLess(seq[-1][2][2],-23)
            self.assertGreater(seq[len(seq)//2][2][0],4)
            self.assertGreater(r['runs'][0]['minimumLaneGap'],.65)
            self.assertLess(r['runs'][0]['reverseStuds'],.001)
            doc=running(steps=4,heading=-90,speed=1.2,lead='left')
            self.assertTrue(doc['loop'])
            seq,r=replay(doc,k)
            self.assertFalse(r['flags'],r['flags'])
            self.assertAlmostEqual(seq[-1][0],32/36,places=6)
            self.assertAlmostEqual(seq[-1][2][0],4*3.48,places=5)
            self.assertAlmostEqual(resolve(doc,k,'anime')['markers']['Exchange_L01'],4/36,places=6)
        for opt in [dict(steps=3),dict(turn=150),dict(speed=0),dict(lead='up'),dict(lift=float('nan'))]:
            with self.assertRaises(ValueError):running(**opt)

    def test_acceleration_and_stop(self):
        for kind in ('R6','R15'):
            doc=clip('SprintBurst')
            seq,r=replay(doc,kind)
            self.assertFalse(r['flags'],r['flags'])
            self.assertGreater(seq[0][2][1]-nearest(seq,8)[2][1],.42)
            self.assertLess(nearest(seq,57)[2][1],seq[-1][2][1]-.3)
            self.assertEqual(set(r['stances'][-1]['feet']),{'Left','Right'})
            self.assertLess(max(s.get('freeFoot',{}).get('slideStuds',0) for s in r['stances']),.01)
            self.assertLess(np.linalg.norm(seq[-1][2]-nearest(seq,67)[2]),.12)
            self.assertAlmostEqual(warp(doc,[[0,0],[73/30,73/15]])['flow']['stance'][-2]['swingClearance'][-1][0],120)
        bad=clip('SprintBurst')
        bad['flow']['stance'][-2]['swingClearance']=[[48,0],[60,0]]
        self.assertTrue(any('free boot slides' in reason for reason in replay(bad)[1]['flags']))

    def test_stage_a_banked_turn(self):
        from rehearsal import place
        m=place(clip('SprintTurn'),'R6',90,[7,0,4],3,70)
        seq,r=replay(m)
        self.assertFalse(r['flags'],r['flags'])
        self.assertLess(seq[-1][2][0],-16.)
        self.assertAlmostEqual(seq[-1][2][2],4.,places=4)
        self.assertAlmostEqual(m['markers']['Catch_L01'],.1)

    def test_pinned_subframes_and_optional_wind(self):
        doc=running(steps=2)
        doc['flow']['samples']=[3.17]
        mapped=warp(doc,[[0,0],[16/30,32/30]])
        self.assertAlmostEqual(mapped['flow']['samples'][0],6.34)
        seq,_=replay(doc)
        self.assertLess(min(abs(30*t-3.17) for t,*_ in seq),1e-5)
        cue=exchanges(doc)
        self.assertEqual([i[1] for i in cue],[1,-1])
        self.assertIsNone(wind(np.zeros(3),0,cue))
        self.assertIsNone(wind(np.zeros(3),4/30,[]))
        brush=wind(np.zeros(3),4/30,cue)
        self.assertEqual(brush.shape[1],6)
        self.assertFalse(len(brush)%3)
        self.assertTrue(np.isfinite(brush).all())
        self.assertNotIn('effects',doc)
        self.assertNotIn('runWind',doc)

    def test_studies_by_intent(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for k in ('R6','R15'):
                folder=root/'Studies/Flow'/k
                folder.mkdir(parents=True)
                for n in ('Sprint','SprintTurn','Wince','SprintBurst'):
                    (folder/(n+'.motion.json')).write_text('{}')
            self.assertEqual([x[1] for x in authored(root,'R6 running')],['Sprint','SprintBurst','SprintTurn'])
            self.assertEqual([x[1] for x in authored(root,'r15 chest injury')],['Wince'])
            self.assertEqual(len(list(authored(root,'braking'))),2)

    def test_panel_period(self):
        rng=np.random.default_rng(394)
        base=rng.integers(5,230,(16,24,32,3),dtype=np.uint8)
        slow=np.repeat(base,4,axis=0)
        for cycle in (base,slow):
            x=np.tile(cycle,(4,1,1,1))
            self.assertEqual(recurrence(x,np.arange(len(x))/30)['periodFrames'],len(cycle))
        self.assertLess(align(base,slow)['relativePhaseError'],.001)
        with self.assertRaises(ValueError):recurrence(np.zeros_like(base),np.arange(16))
        with self.assertRaises(ValueError):recurrence(base,np.arange(16),12,15)

    def test_take_export_and_recapture(self):
        with TemporaryDirectory() as tmp,redirect_stdout(StringIO()):
            d=Path(tmp)
            for k in ('R6','R15'):
                links=dummy(k,False)[2]
                role='Runner'+k
                base=build_actor(d,role,None,running(steps=4,heading=90),60,links,k)
                src=d/role/k
                name='Loop'+k
                proof=cut(src/(role+'.rbxmx'),d,name,0,16,30,90,True)
                self.assertLess(proof['displacement']['maximum'],.00003)
                self.assertEqual(proof['changedContacts'],0)
                target=load(d/name/k,name)
                self.assertGreater(len(target.ts),32)
                self.assertEqual(verify_set(d/name/k),1)
                with self.assertRaises(ValueError):extract(src,role,0,8,30,90,True)
                with self.assertRaises(ValueError):extract(src,role,0,16.1234)
                with self.assertRaises(ValueError):compare(base,target,frames=40)
                file=src/(role+'.rbxmx')
                tree=ET.parse(file)
                tree.find('Item/Properties/bool').text='false'
                tree.write(file)
                with self.assertRaisesRegex(ValueError,'loop'):verify_set(src)
                tree.find('Item/Properties/bool').text='true'
                tree.find('.//R00').text='2'
                tree.write(file)
                with self.assertRaisesRegex(ValueError,'rotation'):verify_set(src)

if __name__=='__main__':unittest.main()
