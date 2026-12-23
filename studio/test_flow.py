"""Replay the movement rules on ordinary R6 and R15 binds without private actors."""
import unittest
import numpy as np
from motion import clip,solve,rig,T
from flow import Curve,timed_curve
from posing import resolve,warp,foot
from stance import roll_offsets
from pose_check import inspect_motion
from rehearsal import place
from direction import Prop,apply,camera,screen

def soles(kind):
    return {s+('Foot' if kind=='R15' else ' Leg'):
            np.array([[x*.46,0,z] for z in (-.45,.45)]) for s,x in [('Left',-1),('Right',1)]}

def replay(spec,kind='R6',fps=60):
    h=rig(kind)
    doc=resolve(spec,kind,'anime')
    samples=solve(doc,kind,fps=fps,h=h,sole=soles(kind))
    return samples,inspect_motion(samples,h,soles(kind),doc)

def still():
    return dict(flow=dict(rate=30,end=23,channels=dict(travel=[[0,0,0,0]],body=[[0,0,0,0]])),markers={})

class Movement(unittest.TestCase):
    def test_crouch_load_and_recovery(self):
        for kind in ('R6','R15'):
            frames,report=replay(clip('Coil'),kind)
            self.assertFalse(report['flags'],report)
            metric=report['stances'][0]
            self.assertAlmostEqual(metric['lowestFrame'],14,delta=.65)
            low,high=metric['rootY']
            self.assertGreater(high-low,.57)
            self.assertLess(metric['feet']['Right']['drift'],.001)
            self.assertLess(metric['feet']['Right']['soleError'],.01)
            if kind=='R15':
                self.assertLess(max(report['pivots'].values()),1.e-5)
                self.assertGreater(report['speed']['RightLowerLeg'],20.)
            else:
                self.assertGreater(report['pivots']['Left Arm'],.05)
                for t,W,_,_ in (frames[0],frames[-1]):
                    p=np.r_[rig(kind)['Left Arm'][1],1]
                    self.assertLess(np.linalg.norm((W['Left Arm']-W['Torso'])@p),.001)

    def test_no_pop_at_a_quantized_end_or_when_a_partner_keeps_acting(self):
        for kind in ('R6','R15'):
            for end in (65,70):
                doc=place(clip('VaultStep'),kind,-93,[-7.3,0,-1.4],13,end)
                frames,r=replay(doc,kind)
                self.assertFalse(r['flags'],r['flags'])
                landing=r['stances'][-1]
                self.assertEqual(landing['span'],[46,end])
                self.assertLess(landing['feet']['Right']['drift'],.0001)
                self.assertLess(np.linalg.norm(frames[-1][2]-frames[-2][2]),.01)

    def test_rock_across_a_boot_without_skating(self):
        spec=still()
        f=spec['flow']
        f['channels']['RL']=[[0,0,0,0,0],[11,20,25,12,0],[23,2,-14,3,0]]
        f['stance']=[dict(span=[0,23],sides=['Right'],point='roll',anchor=11,fade=[0,0])]
        for kind in ('R6','R15'):
            n=foot('Right',rig(kind))
            frames,r=replay(spec,kind)
            stat=r['stances'][0]['feet']['Right']
            self.assertLess(stat['rollSlip'],.0001)
            self.assertLess(stat['soleError'],.0001)
            frames[12][2][0]+=.15
            bad=roll_offsets(frames,n,soles(kind),0)
            self.assertGreater(np.linalg.norm(np.diff(bad,axis=0),axis=1).sum(),.28)
            self.assertIn(n+' sliding during boot roll',inspect_motion(frames,rig(kind),soles(kind),spec)['flags'])

    def test_brace_reaches_a_bench(self):
        for kind in ('R6','R15'):
            x=1.03 if kind=='R6' else 1.15
            doc=still()
            doc['flow']['brace']=[dict(span=[5,15],anchor=10,side='Right',
                vertices=[[x,2,0]],height=2.06,pole=[2.1,3.2,.8],fade=[3,3])]
            seq,r=replay(doc,kind)
            self.assertLess(max(r['braces'][0]['maxError']),.001)
            doc['flow']['brace'][0]['height']=-4.
            with self.assertRaises(ValueError):replay(doc,kind)

    def test_reject_incompatible_requests(self):
        doc=still()
        f=doc['flow']
        f['stance']=[dict(span=[2,8],sides=['Right'])]
        f['air']=[dict(span=[7,13],height=1)]
        with self.assertRaisesRegex(ValueError,'flight'):replay(doc)
        f.pop('air')
        f['release']={'RA':dict(keys=[[0,0,0,0,0],[10,0,0,0,.2],[22,0,0,0,0]],budget=.1)}
        with self.assertRaisesRegex(ValueError,'release'):replay(doc,'R15')
        with self.assertRaises(ValueError):replay(doc)
        f['release']['RA'].update(budget=.3)
        f['release']['RA']['keys'][-1][1]=.1
        with self.assertRaises(ValueError):replay(doc)

    def test_drive_load_roll_and_forward_progress(self):
        for kind in ('R6','R15'):
            seq,r=replay(clip('Drive'),kind)
            self.assertFalse(r['flags'],r['flags'])
            run=r['runs'][0]
            self.assertEqual(run['plants'],[['Right'],['Left']]*2+[['Right']])
            self.assertGreater(run['minimumLaneGap'],.95)
            self.assertGreater(run['forwardStuds'],15)
            self.assertLess(run['reverseStuds'],.001)
            self.assertLess(run['longestFlightSeconds'],.23)
            for s in run['feet'].values():
                self.assertLess(s['lateralFraction'],.15)
                self.assertGreater(s['foreAftRange'],1.1)
                if kind=='R6':self.assertGreater(s['soleAboveRoot'],.29)
            for plant in r['stances']:
                for boot in plant['feet'].values():
                    self.assertLess(boot['rollSlip'],.001)
                    # Between-key clearance lifts the entire actor a few thousandths of a stud.
                    self.assertLess(boot['soleError'],.005)
            raw=resolve(clip('Drive'),kind,'anime')
            raw['flow'].pop('clearance')
            for plant in replay(raw,kind)[1]['stances']:
                for boot in plant['feet'].values():
                    self.assertLess(boot['soleError'],1e-6)
            if kind=='R15':self.assertLess(max(r['pivots'].values()),.0001)

    def test_stride_can_turn_and_change_timing(self):
        for k in ('R6','R15'):
            for doc,bounds in [(place(clip('Drive'),k,64,[-1,0,2],3,60),[3,52]),
                               (warp(clip('Drive'),[[0,0],[49/30,2.]]),[0,60])]:
                frames,stat=replay(doc,k)
                self.assertFalse(stat['flags'],stat['flags'])
                run=stat['runs'][0]
                self.assertEqual(run['span'],bounds)
                self.assertGreater(run['forwardStuds'],15)
                self.assertLess(run['reverseStuds'],.001)

    def test_stride_rejects_sideways_kick_and_flight_as_a_run(self):
        spec=clip('Drive')
        block=spec['flow']['stride'][0]
        block['RL'][3][2]=39.
        with self.assertRaisesRegex(ValueError,'lateral cut'):replay(spec)
        block['RL'][3][2]=28.
        block['check'].update(maxAir=.05)
        _,r=replay(spec)
        self.assertIn('Long unsupported flight in run',r['flags'])
        self.assertIn('Right boot swings across the travel direction',r['flags'])
        block.pop('heading')
        with self.assertRaisesRegex(ValueError,'heading'):replay(spec)

    def test_wince_settles_contracts_and_looks_up(self):
        for kind in ('R6','R15'):
            frames,r=replay(clip('Wince'),kind)
            self.assertFalse(r['flags'],r['flags'])
            self.assertAlmostEqual(r['stances'][0]['lowestFrame'],10,delta=.55)
            def height(f):
                _,W,path,_=min(frames,key=lambda row:abs(row[0]*30-f))
                return (W['Head']@np.r_[rig(kind)['Head'][1],1])[1]+path[1]
            self.assertGreater(height(4)-height(10),.75)
            self.assertGreater(height(23)-height(31),.30)
            self.assertGreater(height(46)-height(31),.36)
            self.assertLess(height(46),height(0)-.20)
            if kind=='R15':
                self.assertLess(r['contacts'][0]['residual'],.001)
                self.assertLess(max(r['pivots'].values()),.0001)

    def test_passing_key_and_retime(self):
        c=Curve([[0,0],[4,3],[8,6],[11,2]],1,11)
        self.assertGreater(float((c(4.001)-c(3.999))[0]),.0005)
        self.assertLessEqual(max(float(c(t)[0]) for t in np.linspace(4,11,100)),6.)
        fn,pins=timed_curve(dict(keys=[[0,0],[5,6],[10,3]],phase=[[0,0],[4,5],[10,10]]),1,10)
        self.assertAlmostEqual(fn(4)[0],6)
        self.assertLess(min(abs(pins-4)),1.e-6)
        doc=warp(clip('Coil'),[[0,0],[14/30,.35],[34/30,1.27]])
        for k in ('R6','R15'):
            seq,r=replay(doc,k)
            self.assertAlmostEqual(doc['markers']['Low'],.35)
            self.assertAlmostEqual(seq[-1][0],1.27)
            self.assertAlmostEqual(r['stances'][0]['lowestFrame'],10.5,delta=1)

    def test_unwrapped_turn_survives_sparse_output(self):
        doc=still()
        doc['flow']['channels']['body']=[[0,0,0,0],[1,0,720,0],[23,0,720,0]]
        frames,r=replay(doc,'R6',30)
        m=np.array([w['Torso'] for t,w,_,_ in frames])
        self.assertAlmostEqual(np.unwrap(np.arctan2(m[:,0,2],m[:,0,0]))[-1],4*np.pi,places=4)

    def test_lens_and_sliding_grip(self):
        pt=np.array([3.,5.,4.])
        view=camera(pt,[51,25,-31,43,9,.65,.31],16/9)
        np.testing.assert_allclose(screen(view,[pt],16/9)[0,:2],[.65,.31],atol=1.e-6)
        p=dict(style='spear',gripX=[[0,-2],[12,2]],angles=[[0,0,0,0],[12,143,42,14]],
               anchors=[dict(frame=0,point=pt)])
        prop=Prop(p,12)
        for f in range(13):
            np.testing.assert_allclose(apply(prop.pose(f,{},None),[prop.grip(f)[0],0,0]),pt,atol=1.e-6)
        with self.assertRaisesRegex(ValueError,'gripX'):Prop({**p,'style':'saber'},12)

if __name__=='__main__':unittest.main()
