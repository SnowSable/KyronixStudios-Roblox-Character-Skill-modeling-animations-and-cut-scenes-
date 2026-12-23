"""R15 overlapping motion in director frames with explicit protection for acting beats."""
import unittest

import numpy as np

from duet import dummy
from performance_pair import overlap, solve_body


def sweep(times, rate=30):
    """Constant angular speed with the same physical motion at different clocks."""
    t = np.asarray(times, float)
    q = np.full((len(t), 19), 14.) + (90.*t/rate)[:, None]
    return np.column_stack((t, q))


class OverlapTest(unittest.TestCase):
    def test_dense_defaults_trail_only_head_and_arms(self):
        t = np.arange(13)
        keys = sweep(t)
        delta = overlap(keys, t)
        expected = np.zeros(19)
        expected[[0, 1]] = -3.*.82
        expected[[5, 6, 8, 9]] = -3.
        np.testing.assert_allclose(delta[6], expected)
        np.testing.assert_equal(delta[[0, -1]], 0.)
        np.testing.assert_equal(overlap(keys, t, lag=0.), 0.)
        np.testing.assert_allclose(overlap(keys, t, lag=.6), .6*delta)

    def test_dense_input_resampled_at_double_rate(self):
        t = np.arange(13)
        keys = sweep(t)
        slow = overlap(keys, t)
        fast = overlap(keys, np.arange(0, 12.5, .5))
        np.testing.assert_allclose(fast[::2], slow, atol=1e-10)
        self.assertLess(fast[11, 5], -2.9)

    def test_30_and_60_frame_clocks_keep_physical_delay(self):
        def run(rate):
            ticks = np.arange(int(.4*rate)+1)
            return overlap(sweep(ticks, rate), ticks, rate=rate,
                           protect={'LeftArm': [(.1*rate, .2*rate)]})
        np.testing.assert_allclose(run(30), run(60)[::2], atol=1e-10)

    def test_sparse_authored_keys_remain_locked(self):
        ticks = np.arange(21)
        keys = sweep([0, 6, 11, 20])
        delta = overlap(keys, ticks)
        np.testing.assert_equal(delta[[0, 6, 11, 20]], 0.)
        self.assertLess(delta[3, 5], -2.9)
        self.assertLess(overlap(keys, ticks, protect={})[6, 5], -2.9)

    def test_channel_windows_fade_independently(self):
        ticks = np.arange(17)
        locks = {'all': [12], 'Head': [(4, 6)], 'RightArm': [8]}
        delta = overlap(sweep(ticks), ticks, protect=locks)
        np.testing.assert_equal(delta[[0, 12, 16]], 0.)
        np.testing.assert_equal(delta[4:7, :2], 0.)
        np.testing.assert_equal(delta[8, 5:7], 0.)
        np.testing.assert_allclose(delta[8, 8:10], -3.)
        self.assertAlmostEqual(delta[7, 5], -1.5)
        self.assertLess(delta[8, 0], -2.)

    def test_solver_keeps_feet_and_contact_side_fixed(self):
        _, _, links = dummy('R15', True)
        ticks = np.arange(21)
        keys = sweep(ticks, 60)
        args = (keys, links, 0., ticks)
        fixed, floor = solve_body(*args, rate=60, lag=0.)
        poses, levels = solve_body(*args, rate=60, protect={'RightArm': [(8, 10)]})
        np.testing.assert_allclose(levels, floor, atol=1e-10)
        for joint in ('LowerTorso', 'UpperTorso', 'RightHand', 'LeftFoot', 'RightFoot'):
            np.testing.assert_allclose(poses[9][joint], fixed[9][joint], atol=1e-10)
        for joint in ('Head', 'LeftHand'):
            self.assertFalse(np.allclose(poses[9][joint], fixed[9][joint]))
        self.assertFalse(np.allclose(poses[14]['RightHand'], fixed[14]['RightHand']))
        with self.assertRaises(ValueError):
            solve_body(keys, dummy('R6', True)[2], 0., ticks)

    def test_invalid_channel_count_clock_and_protection(self):
        t = np.arange(5)
        keys = sweep(t)
        for kwargs in ({'rate': 0.}, {'lag': np.nan}, {'protect': {'RightFoot': [1]}},
                       {'protect': {'LeftArm': [(3, 1)]}}, {'protect': {'all': [np.inf]}}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                overlap(keys, t, **kwargs)
        with self.assertRaises(ValueError):
            overlap(keys[:, :-1], t)


if __name__ == '__main__':
    unittest.main()
