"""Behavioral tests for the editable performance format and fitted actors."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from motion import clip,solve,rig,base_clip
from posing import resolve,warp
from pose_check import inspect_motion,seam
from motion_check import verify_set
from duet import dummy,generate

class Performance(unittest.TestCase):
    def test_timing(self):
        times={tuple(row[0] for row in clip(n)['keys']) for n in ('Jab','Cross','Recoil','Slash')}
        self.assertEqual(len(times),4)
        for k in ('R6','R15'):
            a=resolve(clip('Jab'),k,'anime')
            b=resolve(clip('Jab'),k,'extreme')
            self.assertGreater(b['keys'][1][0],a['keys'][1][0])
            self.assertEqual(a['markers']['Contact'],b['markers']['Contact'])
            self.assertIn(a['markers']['Contact'],[f[0] for f in solve(b,k,fps=30)])
            d=seam(solve(clip('Jab'),k),solve(clip('Cross'),k),rig(k))
            self.assertLess(max(v['angle'] for v in d.values()),.0001)

    def test_offsets_and_holds(self):
        h=rig('R6');p=np.r_[h['Right Arm'][1],1]
        def dist(spec):
            return max(np.linalg.norm((W['Torso']-W['Right Arm'])@p) for _,W,_,_ in solve(spec,'R6'))
        self.assertLess(dist(base_clip('Jab')),1e-6)
        self.assertGreater(dist(clip('Jab')),.1)
        s=clip('Idle');s['tracks']={'Head':dict(rotation=[[0,0,0,0],[2,10,120,0]])}
        s['holds']=[dict(span=[.2,.7],joints=['Head'])]
        heads=[np.linalg.inv(W['Torso'])@W['Head'] for t,W,_,_ in solve(s,'R6') if .2<=t<=.7]
        self.assertTrue(all(np.allclose(m,heads[0]) for m in heads))
        s['tracks']={'RightHand':dict(offset=[[0,0,0,0],[2,1,1,1]])}
        with self.assertRaises(ValueError):solve(s,'R15')

    def test_moving_tip(self):
        spec=clip('Idle')
        target=dict(side='Right',limb='arm',span=[0,2],fade=.1,space='world',
                    targetKeys=[[0,1.15,3.36,-1.15],[2,1.3,3.42,-1.2]],tip=[1.15,2.15,0],
                    poleKeys=[[0,2,2,0],[2,2.5,2,0]],orientationKeys=[[0,0,0,0],[2,20,0,10]])
        spec.update(targets=[target],path=[[0,0,0,0],[2,0,0,-.2]])
        def residual():
            fr=solve(spec,'R15')
            return inspect_motion(fr,rig('R15'),{},spec)['contacts'][0]['residual']
        self.assertLess(residual(),1e-5)
        target['targetKeys'][1][1]=7
        self.assertGreater(residual(),1.)

    def test_retime(self):
        x=clip('TurnKick')
        x['rigs']['R15'].update(keys=x['keys'],markers=x['markers'])
        s=warp(x,[[0,0],[.5,.62],[.6,.75],[1.2,1.35]])
        self.assertEqual(s['markers']['Contact'],.62)
        self.assertEqual(s['rigs']['R15']['markers']['Contact'],.62)
        self.assertEqual(s['rigs']['R15']['keys'][-1][0],1.35)
        self.assertEqual(s['holds'][0]['span'],[.62,.75])
        for kind in ('R6','R15'):
            self.assertIn(.62,[t for t,*_ in solve(s,kind)])
        self.assertEqual(x['markers']['Contact'],.5)

    def test_fitted_clips(self):
        for kind in ('R6','R15'):
            h,_,bind=dummy(kind,True)
            sole={n:v['sole'] for n,v in bind.items() if 'sole' in v}
            for name in ('TurnKick','SlipCounter','Rush','Tempest'):
                spec=resolve(clip(name),kind,'anime')
                fr=solve(spec,kind,sole=sole,h=h)
                result=inspect_motion(fr,h,sole,spec)
                if name!='Tempest':
                    self.assertLess(result['support'][0]['drift'],1e-5)
                    self.assertLess(result['support'][0]['heightError'],.01)
                if kind=='R15':
                    self.assertLess(max(result['pivots'].values()),.0001)
            with TemporaryDirectory() as temp:
                generate(Path(temp),kind,True)
                self.assertEqual(verify_set(Path(temp)/'Fitted'/kind),2)

if __name__=='__main__':unittest.main()
