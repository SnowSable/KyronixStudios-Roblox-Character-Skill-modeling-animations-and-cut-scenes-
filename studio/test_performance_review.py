"""Synthetic controls with real Director interpolation, cast transforms and camera cuts."""
import json
import unittest
import numpy as np

from direction import Actor, Director
from motion import T, cf, rig, rot
from performance_review import report


def scene(kind='R15', mirror=1, scale=1., fps=30, reaction='still', air=0.,
          travel=lambda f:0., shift=0., shared=0., turned=False, retract=True):
    """The right hand touches at 0.40 s. All input curves are at 30 director frames/s."""
    chest = 'Torso' if kind == 'R6' else 'UpperTorso'
    fist = 'Right Arm' if kind == 'R6' else 'RightHand'
    def character(role):
        links = {}
        for joint, (parent, pivot) in rig(kind).items():
            p = np.array(pivot)*scale
            links[joint] = dict(parent=parent, bind=cf(T(*p)), center=p.tolist())
            if joint.endswith(('Foot', ' Leg')):
                links[joint]['sole'] = [[0,0,0]]
        links[chest]['center'] = [0, 3.4*scale, 0]
        links[fist]['center'] = [0, 3.4*scale, -3*scale]
        track = []
        sign = mirror if role == 'A' else -mirror
        for f in np.arange(0.,30.5,.5):
            later = max(0., f-12)
            leave = min(later, 1.) if retract else 0.
            x = travel(f) if role=='A' else 3.
            if role=='B' and reaction=='slide':
                x += later
            root = T((x*mirror+shared*f)*scale, air*scale, 0.)
            base = rot(y=-90*sign)
            w = {**dict.fromkeys(links,base), 'HumanoidRootPart':T(0,0,0)}
            if role=='A':
                amount = max(0.,12-f)*.3+leave*1.8
                w[fist] = base @ T(0,0,scale*amount)
                if turned:
                    w['Head'] = base @ rot(y=180)
            if role=='B' and reaction=='fold':
                w[chest] = base @ rot(x=later*8)
                w['Head'] = base @ rot(x=max(0.,later-1)*7)
            track.append((f/30.,w,root[:3,3],None))
        return Actor(links,track)
    def shot(start, x):
        return dict(start=start,purpose='Contact',camera=[[start,0,0,0,40,16*scale,x,.5]],
                    target=[[start,0,3.4*scale,0]])
    doc = dict(rate=fps,end=fps,shots=[shot(0,.5),shot(.4*fps,.5+shift)],
               performance={}, contacts=[{'frame':.4*fps,'from':dict(actor='A',joint=fist),
                                          'target':dict(actor='B',joint=chest)}])
    return Director(doc,{n:character(n) for n in ['A','B']})


class PerformanceTest(unittest.TestCase):
    def test_withdrawal_and_paired_drift(self):
        for rig_name in ('R6','R15'):
            for retract, drift in [(False, 0.), (True,.2)]:
                result=report(scene(rig_name,shared=drift,retract=retract))
                self.assertIn('inert receiver',result['events'][0]['review'])
                self.assertEqual(result['actors']['A']['rig'],rig_name)
                json.dumps(result,allow_nan=False)
            slide=report(scene(rig_name,reaction='slide'))['events'][0]
            self.assertIn('rigid launch',slide['review'])

    def test_receiver_changes_at_same_time_on_different_clocks(self):
        for rig_name in ('R6','R15'):
            for mirror, scale, fps in [(1,1.,30),(-1,.5,60),(-1,2.,24)]:
                e=report(scene(rig_name,mirror,scale,fps,reaction='fold'))['events'][0]
                self.assertEqual(e['review'],[])
                self.assertGreater(e['chestDegrees'],20.)
                self.assertGreater(e['headDelayMs'],20.)

    def test_striker_bounces_off_inert_target(self):
        for mirror in (1,-1):
            d=scene(mirror=mirror,travel=lambda t: -max(0.,t-12))
            self.assertIn('striker rebounds from stationary target',report(d)['events'][0]['review'])
            d.doc['performance']['events']=[dict(frame=12,actor='A',kind='check')]
            self.assertFalse(report(d)['events'][0]['review'])

    def test_block_and_miss(self):
        s=scene()
        e=dict(frame=12,actor='A',kind='guard')
        s.doc['performance']['events']=[e]
        hit=report(s)['events'][0]
        self.assertEqual(hit['review'],[])
        e['kind']='miss'
        self.assertEqual(len(report(s)['events'][0]['review']),2)
        s.doc['contacts']=[]
        e.update(target='B',frame=22)
        miss=report(s)['events'][0]
        self.assertGreater(miss['minGap'],1.)
        self.assertEqual(miss['review'],[])
        s.doc['contacts']=[dict(frame=22,kind='miss',target=dict(actor='B',joint='UpperTorso'),
                              **{'from':dict(actor='A',joint='RightHand')})]
        self.assertFalse(report(s)['events'][0]['review'])
        e.update(impactSound=True)
        self.assertIn('miss has an impact cue',report(s)['events'][0]['review'])

    def test_lens_jump_uses_same_pose(self):
        for fps in (30,60):
            d=scene('R6',fps=fps,shift=.22,reaction='fold')
            e=report(d,fps)['events'][0]
            self.assertAlmostEqual(e['cut']['lensShift'],.22,places=4)
            self.assertIn('contact jumps with lens',e['review'])
            d=scene('R15',fps=fps,shift=.02,reaction='fold')
            self.assertFalse(report(d,fps)['events'][0]['review'])

    def test_pinned_release(self):
        for mirror,scale in [(1,1.),(-1,.7),(-1,2.)]:
            d=scene(mirror=mirror,scale=scale,travel=lambda t:np.interp(t,[16,18,22],[0.,-8.,0.]))
            s=d.doc['performance']
            s['plants']=[dict(actor='A',foot='Left',start=12,end=16)]
            r=report(d)
            self.assertIn('low boot slides after release',r['plants'][0]['review'])
            self.assertEqual(r['plants'][0]['drift'],0)
            self.assertTrue(r['actors']['A']['reversals'])
            s['allow']=[dict(actor='A',start=16,end=23,kind='pivot')]
            r=report(d)
            self.assertFalse(r['plants'][0]['review'])
            self.assertFalse(r['actors']['A']['reversals'])

    def test_watch_and_swap(self):
        step=lambda t:np.interp(t,[16,19,24],[0.,6.,0.])
        for mirror in (1,-1):
            d=scene(mirror=mirror,travel=step,turned=True)
            w=dict(watch='A',target='B',start=10,end=28,swaps=0)
            d.doc['performance']['windows']=[w]
            result=report(d)['windows'][0]
            self.assertEqual(len(result['crossings']),2)
            self.assertIn('unexpected number of side changes',result['review'])
            self.assertIn('check head direction',result['review'])
            w.update(swaps=2,track=False)
            self.assertFalse(report(d)['windows'][0]['review'])

    def test_floor_and_cue_offsets(self):
        for rig_name in ('R6','R15'):
            d=scene(rig_name,air=3.)
            d.doc['treatment']={'overdrive':{'dust':[[12,'A']]}}
            r=report(d)
            self.assertIn('fx off floor',r['floor'][0]['review'])
            self.assertTrue(r['actors']['A']['flatAirRootSpans'])
            d=scene(rig_name)
            d.doc['performance']['floor']=[dict(actor='B',frame=12,audio=10,fx=12)]
            self.assertEqual(report(d)['floor'][0]['review'],['audio mistimed'])

    def test_repetition_and_tell(self):
        d=scene(air=2.)
        rows=[dict(frame=f,actor='A',target='B',tell='dip',kind='body') for f in (6,12,18,24)]
        d.doc['performance']['events']=rows
        r=report(d)
        self.assertTrue(r['repeated'][0]['airborne'])
        self.assertFalse(r['tells'][0]['varied'])
        rows[3].update(joint='RightFoot')
        self.assertFalse(report(d)['repeated'])
        rows[3].update(joint='RightHand')
        rows[2].update(kind='guard',result='caught')
        r=report(d)
        self.assertFalse(r['repeated'])
        self.assertTrue(r['tells'][0]['varied'])

    def test_malformed_input(self):
        for spec in [{'floor':[{'actor':'B','frame':31}]},
                     {'windows':[{'watch':'A','target':'B','start':5,'end':1}]},
                     {'events':[{'actor':'A','frame':12,'force':[1,0]}]}]:
            d=scene()
            d.doc['performance']=spec
            with self.assertRaises(ValueError):
                report(d)


if __name__ == '__main__':
    unittest.main()
