import unittest
import numpy as np
from performance_pair import lock_support
from test_performance_review import scene

class SupportTest(unittest.TestCase):
    def test_fitted_boot_after_additive_motion(self):
        for rig in ('R6','R15'):
            for mirror in (1,-1):
                actor=scene(rig,mirror=mirror,travel=lambda f:np.sin(f*.31),air=.08).cast['A']
                before=actor.path.copy()
                rotations=actor.R.copy()
                delta=lock_support(actor,'Right',5,12,30,2)
                np.testing.assert_allclose(before+delta,actor.path)
                np.testing.assert_allclose(actor.path[:,1],before[:,1])
                np.testing.assert_allclose(actor.R,rotations)
                self.assertLess(np.ptp(actor.path[10:25,0]),1e-7)
                np.testing.assert_allclose(actor.path[28:],before[28:])
                np.testing.assert_allclose(actor.path[:7],before[:7])
    def test_bad_plant(self):
        actor=scene().cast['B']
        for args in [('Left',3,3),('Right',2,32),('Unknown',0,5),('Left',2,4,30,0)]:
            with self.assertRaises(ValueError):lock_support(actor,*args)

