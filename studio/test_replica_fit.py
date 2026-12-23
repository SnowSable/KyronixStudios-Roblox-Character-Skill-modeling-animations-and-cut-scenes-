"""Reference fitting checks without Blender, network or external assets."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from PIL import Image
from replica_fit import ROOT, capture, pose, run
from replica_fit_lens import calibrate, frame_params, project
from direction import Actor, camera
from motion import I, solve
from test_routing import measured


class ReplicaFit(unittest.TestCase):
    def setUp(self):
        self.size = np.array([960,540])
        self.view = camera(np.array([0.,2.,0.]), [38,-9,5,46,8,.4,.59], 16/9)
        self.xyz = np.random.default_rng(14).uniform([-2,0,-2],[3,4,2],(18,3))

    def anchors(self, xyz):
        return [dict(world=q,px=p) for q,p in zip(xyz,project(self.view,self.size,xyz))]

    def test_lens_and_independent_point(self):
        rows = self.anchors(self.xyz)
        rows[-1].update(holdout=True)
        rows[-1]['px'][0] += 25.
        fit, info = calibrate(self.size,rows)
        self.assertAlmostEqual(fit[1],46.,places=6)
        np.testing.assert_allclose(fit[0],self.view[0],atol=1e-7)
        self.assertAlmostEqual(info['anchors'][-1]['errorPx'],25.,places=5)
        self.assertTrue(info['review'])
        args = frame_params(fit)
        check = camera(np.array(args['target']),args['camera'],16/9)
        np.testing.assert_allclose(check[0],self.view[0],atol=1e-7)

    def test_flat_stage_needs_measured_lens(self):
        self.xyz[:,1] = 0
        rows = self.anchors(self.xyz)
        with self.assertRaises(ValueError):
            calibrate(self.size,rows)
        prior = (self.view[0].copy(),self.view[1])
        prior[0][0,3] += .2
        fit, _ = calibrate(self.size,rows,prior,True)
        np.testing.assert_allclose(fit[0],self.view[0],atol=1e-6)
        with self.assertRaises(ValueError):
            calibrate(self.size,rows[:3],prior,True)

    def test_r6_socket_requires_explicit_release(self):
        links = measured('R6')
        seed = {n:I for n in [ROOT,*links]}
        limb = 'Right Arm'
        uv = project(self.view,self.size,[links[limb]['bind'][:3]])[0]+[5,-3]
        frame = dict(adjust=[limb],marks=[dict(joint=limb, landmark='bind',px=uv)])
        locked,W,r = pose(self.size,self.view,links,seed,frame)
        self.assertAlmostEqual(r['marks'][0]['errorPx'],np.sqrt(34))
        np.testing.assert_array_equal(locked,0)
        frame.update(release=[limb])
        _,W,r = pose(self.size,self.view,links,seed,frame)
        self.assertLess(r['marks'][0]['errorPx'],.5)
        self.assertLess(np.linalg.norm(r['releases'][limb]),.174)
        frame.update(pin=[limb])
        with self.assertRaises(ValueError):
            pose(self.size,self.view,links,seed,frame)

    def test_r15_chain_and_held_pose(self):
        links = measured('R15')
        seed = {n:I for n in [ROOT,*links]}
        goal = project(self.view,self.size,[links['RightHand']['bind'][:3]])[0]+[14,-4]
        frame = dict(pin=['LeftFoot'],marks=[dict(joint='RightHand',landmark='pivot',px=goal)])
        delta,W,r = pose(self.size,self.view,links,seed,frame)
        self.assertLess(r['marks'][0]['errorPx'],2)
        np.testing.assert_allclose(W['LeftFoot'],I)
        for n,v in links.items():
            pivot = np.r_[v['bind'][:3],1]
            np.testing.assert_allclose(W[n]@pivot,W[v['parent']]@pivot,atol=1e-8)
        hold = dict(frame,marks=[dict(frame['marks'][0],holdout=True)])
        fixed,_,r = pose(self.size,self.view,links,seed,hold)
        np.testing.assert_allclose(fixed,0)
        self.assertGreater(r['marks'][0]['errorPx'],13)
        with self.assertRaises(ValueError):
            pose(self.size,self.view,links,seed,dict(frame,release=['RightUpperArm']))
        clip = capture(links,'R15',lambda t:seed,[1.,1.5],[fixed,delta],[1.1,1.2],{'Hit':1.4})
        self.assertEqual(len(clip['capture']['path']),5)
        self.assertAlmostEqual(clip['markers']['Hit'],.4)
        replay = Actor(links,solve(clip,'R15'))
        np.testing.assert_allclose(replay.sample(.5)['RightHand'],W['RightHand'],atol=1e-6)

    def test_fresh_outputs(self):
        with TemporaryDirectory() as work:
            p = Path(work)
            (p/'bind.json').write_text(json.dumps(measured('R6')))
            args = dict(size=self.size.tolist(),bind='bind.json',**frame_params(self.view),
                        frames=[dict(time=.5),dict(time=.7)])
            (p/'job.json').write_text(json.dumps(args))
            run(p/'job.json',p/'out')
            with Image.open(p/'out/Overlay-0000.png') as im:
                self.assertEqual(im.size,tuple(self.size))
            self.assertTrue((p/'out/Fit.motion.json').is_file())
            with self.assertRaises(FileExistsError):
                run(p/'job.json',p/'out')


if __name__ == '__main__':
    unittest.main()
