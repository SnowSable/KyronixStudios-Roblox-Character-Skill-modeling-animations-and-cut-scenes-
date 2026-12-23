import unittest
import numpy as np
from acting import direct, surface, follow, CHARACTER
from motion import solve,clip
from spacing import refine
from comic_hair import validate,transfer

class Production(unittest.TestCase):
    def test_direction(self):
        q=np.zeros(17)
        for mood in CHARACTER:
            s={'acting':dict(style=mood)}
            a,k=direct(q,1,s,[1])
            np.testing.assert_array_equal(a,q)
            self.assertEqual(k,1)
            self.assertTrue(direct(q,.5,s,[1])[0].any())

    def test_survey(self):
        p=np.array([[.5,0,.25]])
        grid=dict(x=[0,1],z=[0,1],heights=[[0,1],[2,3]])
        self.assertAlmostEqual(surface(grid)(p)[0],1.)
        self.assertEqual(surface(dict(grid,mode='step'))(p)[0],0)
        with self.assertRaises(ValueError):surface(grid)(p+3)
        with self.assertRaises(ValueError):surface(dict(grid,x=[1,0]))

    def test_directed_rigs(self):
        grid=dict(x=[-9,9],z=[-8,8],heights=[[.3,.3],[.3,.3]])
        for kind in ('R6','R15'):
            spec=dict(clip('Jab'),acting={'style':'injured'})
            a=solve(spec,kind)
            b=solve(dict(spec,surface=grid),kind)
            np.testing.assert_allclose([f[2][1] for f in b],np.array([f[2][1] for f in a])+.3,atol=1e-5)
            self.assertEqual([f[0] for f in a],[f[0] for f in b])
            with self.assertRaises(ValueError):solve(dict(spec,flight={}),kind)

    def test_tether(self):
        t=np.linspace(0,1,27);a=np.column_stack([t,t**2,np.sin(t*8)])
        b=follow(t,a)
        self.assertLessEqual(np.linalg.norm(a-b,axis=1).max(),.320001)
        self.assertFalse(np.array_equal(a,b))

    def test_avoid(self):
        a=np.zeros((7,3));b=a.copy();b[:,0]=.5
        frames=[{'Palm':np.eye(4)}]*7
        skin=[{'Palm':np.array([[x,0.,0.]])} for x in (.6,-.6)]
        report=refine([a,b],[frames,frames],skin,[('Palm','Palm')],protected=[(3,0)])
        self.assertLess(report['costAfter'],report['costBefore'])
        self.assertEqual(b[3,0],.5)
        np.testing.assert_allclose(a[:,0]+b[:,0],.5)
        with self.assertRaises(ValueError):refine([b,a],[frames,frames],skin,[('Palm','Palm')])

    def test_ink_axis(self):
        for bad in ([[0,0],[0,1]],[[0,1],[1,1]],[[0,0],[1.1,1]],[[np.nan,1]]):
            with self.assertRaises(ValueError):validate(bad)
        with self.assertRaises(ValueError):transfer([],dict(vertices=[],faces=[]))
        self.assertGreater(min(validate([[0,0],[1,1]])),.8)

