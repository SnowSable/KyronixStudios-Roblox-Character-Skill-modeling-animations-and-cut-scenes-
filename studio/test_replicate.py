"""Regression coverage for native-time review and revision safety."""
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PIL import Image

from replicate import compare, project, trace, refine, style, save, read, review_file
from replica_marks import page
from test_performance_review import scene


def sample(t, x, y=.35, shot='wide'):
    return dict(shot=shot, time=t, source={'A.Hips':[.2,.55], 'A.Neck':[.2,.35], 'B.Head':[.45,.4]},
                candidate={'A.Hips':[.2,.55], 'A.Neck':[x,y], 'B.Head':[.45,.4]},
                pairs=[['A.Neck','B.Head']])


class Replication(unittest.TestCase):
    def test_rig_independent_sites(self):
        for rig in ('R6', 'R15'):
            d = scene(kind=rig)
            uv = project(d, .3)
            self.assertEqual('A.LeftElbow' in uv, rig=='R15')
            self.assertIn('B.RightSole', uv)
            plan = trace(d, [.2,.3,.45], ['A.Hips','A.RightShoulder','B.Head'])
            r = compare(plan, d)
            self.assertEqual(r['outsideTolerance'], 0)
            # No trajectory across the cut
            self.assertEqual(sum(m['kind']=='travel' for m in r['measures']), 3)
            plan['samples'][0]['source']['B.Head'][0] += .09
            self.assertGreater(compare(plan, d)['outsideTolerance'], 0)

    def test_travel_and_lean(self):
        p = dict(aspect=2, samples=[sample(.1,.2), sample(.2,.3), sample(.3,.2,shot='new')])
        r = compare(p)
        tilt = [m for m in r['measures'] if m['kind']=='lean' and m['time']==.2][0]
        self.assertAlmostEqual(tilt['error'],45)
        self.assertAlmostEqual(max(m['error'] for m in r['measures'] if m['kind']=='travel'),.2)
        self.assertTrue(any(m['kind']=='separation' and m['severity']>1 for m in r['measures']))
        self.assertIn('wide',r['worstByShot'])
        p['samples'][1]['source']['A.Neck']=None
        self.assertEqual(len(compare(p)['unobserved']),1)
        self.assertNotIn('Neck',style(p)['shots']['wide']['actors']['A']['peakSpeed'])

    def test_lead_in_does_not_hide_late_recoil(self):
        p = dict(aspect=1,offset=.2,events=[
            dict(id='strike',kind='contact',time=.5,candidate=.7),
            dict(id='turn',kind='reaction',after='strike',time=.53,candidate=.8)])
        r=compare(p)
        self.assertEqual(r['outsideTolerance'],2)
        response=next(m for m in r['measures'] if m['kind']=='response')
        self.assertEqual(response['error'],70)
        d=scene()
        d.doc['contacts'][0]['name']='hit'
        p['events'][0].pop('candidate')
        p['events'][0]['takeEvent']='hit'
        self.assertAlmostEqual(next(m for m in compare(p,d)['measures'] if m['label']=='strike')['error'],-300)

    def test_protect_accepted_marks(self):
        p=dict(aspect=1,samples=[sample(.1,.2)])
        base=compare(p)
        p['samples'][0]['candidate'].pop('A.Neck')
        self.assertTrue(compare(p,baseline=base)['regressions'])
        p['samples'][0]['source']['A.Neck'][0]+=.15
        with self.assertRaises(ValueError):
            compare(p,baseline=base)

    def test_marker_repair(self):
        spec=dict(keys=[[0,1],[.4,2],[.8,3],[1,4]],markers=dict(Plant=.2, Strike=.4, Recover=.8))
        old=deepcopy(spec)
        out, mapping=refine(spec,[dict(time=.33,repair='Strike')])
        self.assertEqual(out['markers'],dict(Plant=.2,Strike=.33,Recover=.8))
        self.assertEqual(out['keys'][1][0],.33)
        self.assertEqual(spec,old)
        with self.assertRaises(ValueError):
            refine(spec,[dict(time=.9,repair='Strike')],.6)
        spec['flight']={}
        with self.assertRaises(ValueError):
            refine(spec,[dict(time=.33,repair='Strike')])

    def test_offline_board_and_visual_reports(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            Image.new('RGB',(160,90),'orange').save(folder/'still.png')
            p=dict(source='still.png', candidate='still.png', points=['A.Neck'], samples=[sample(0,.2)])
            p['samples'][0]['shot']='</script><img src=x>'
            a=folder/'plan.json'
            save(a,p)
            page(a,folder/'board.html')
            board=(folder/'board.html').read_text(encoding='utf8')
            self.assertNotIn('</script><img',board)
            self.assertEqual(board.count('</script>'),1)
            p['aspect']=16/9
            save(folder/'with-aspect.json',p)
            r=review_file(folder/'with-aspect.json',folder/'evidence',sheet=True)
            self.assertEqual(r['evidence'][0]['frames'],[0,0])
            self.assertEqual(read(folder/'evidence/Review.json')['outsideTolerance'],0)
            with self.assertRaises(FileExistsError):
                save(a,{})

    def test_reject_reused_shot_and_nan(self):
        p=dict(aspect=1,samples=[sample(.1,.2),sample(.2,.3,shot='new'),sample(.3,.2)])
        with self.assertRaises(ValueError):
            compare(p)
        p['samples'].pop()
        p['samples'][0]['candidate']['A.Neck'][0]=float('nan')
        with self.assertRaises(ValueError):
            compare(p)


    def test_screen_order(self):
        s=sample(.1,.7)
        s['candidate']['A.Neck']=[.45,.4]
        s['candidate']['B.Head']=[.2,.35]
        r=compare(dict(aspect=1,samples=[s]))
        self.assertTrue(any(m['kind']=='screen order' for m in r['measures']))
        self.assertTrue(any(m.get('reversedOrder') and m['error']==0 for m in r['measures']))

    def test_replay_replaces_only_the_nominated_role(self):
        d=scene()
        plan=trace(d,[.3,.35], ['A.RightHand','B.Head'])
        edited=scene(travel=lambda f: 1)
        report=compare(plan,d,exports={'A': (0,edited.cast['A'])})
        errors={m['label'] for m in report['measures'] if m['severity']>1}
        self.assertEqual(errors,{'A.RightHand'})
        with self.assertRaises(ValueError):
            compare(plan,d,exports={'A':(.5,edited.cast['A'])})

    def test_marked_still_to_pose(self):
        from replica_marks import fit_plan
        from test_routing import measured
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            Image.new('RGB',(320,180),'black').save(folder/'still.png')
            (folder/'Take/A/R6').mkdir(parents=True)
            save(folder/'Take/A/R6/MotionBind.json', measured('R6'))
            save(folder/'Take/Direction.json', dict(cast={'A':'R6'},end=60,rate=30,shots=[dict(start=0)]))
            p=dict(source='still.png', take='Take',aspect=16/9,
                   samples=[dict(shot='S',time=0,source={'A.Head':[.5,.2]},pin=['Left Leg'])])
            save(folder/'plan.json',p)
            fit_plan(folder/'plan.json',folder/'fit','A')
            row=read(folder/'fit/Plan.json')['frames'][0]
            self.assertEqual(row['pin'],['Left Leg'])
            self.assertEqual(row['marks'][0]['px'],[160.,36.])
            p['samples'][0]['source']['A.LeftKnee']=[.5,.6]
            save(folder/'invalid.json',p)
            with self.assertRaises(ValueError):
                fit_plan(folder/'invalid.json',folder/'bad','A')


    def test_r6_extremities_and_rounded_cut(self):
        from replicate import director_frame, sites
        links=deepcopy(scene(kind='R6').cast['A'].links)
        links['Right Arm']['palm']=[1,2,0]
        points=sites(links)
        self.assertEqual(points['RightHand']['landmark'],'palm')
        self.assertEqual(points['RightFoot']['landmark'],'sole')
        self.assertNotIn('LeftHand',points)
        self.assertEqual(director_frame(3.433333,30),103)
        self.assertLess(director_frame(3.4333,30),103)

