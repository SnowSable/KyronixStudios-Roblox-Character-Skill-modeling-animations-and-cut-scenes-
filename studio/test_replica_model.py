import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from replica_model import anchor, calibrated, evaluate, texel_ratio


class ModelReplication(unittest.TestCase):
    def setUp(self):
        front = dict(origin=[100, 100], scale=10, right=[1, 0, 0], down=[0, -1, 0])
        side = dict(front, right=[0, 0, 1])
        rear = dict(front, right=[-1, 0, 0])
        self.views = dict(front=front, side=side, rear=rear)
        self.point = dict(fit=dict(front=[110, 80, 1], side=[130, 80, 1]),
                          holdout=dict(rear=[90, 80, 1]))

    def test_holdout_never_pulls_the_fit(self):
        fit = anchor(self.views, self.point)
        self.assertFalse(fit['flags'])
        np.testing.assert_allclose(fit['position'], [1, 2, 3])
        self.point['holdout']['rear'][0] = 103
        changed = anchor(self.views, self.point)
        self.assertEqual(fit['position'], changed['position'])
        self.assertTrue(changed['flags'])
        self.assertAlmostEqual(changed['views']['rear']['errorPx'], 13)

    def test_ambiguous_and_reused_views(self):
        self.views['side'] = self.views['front']
        fit = anchor(self.views, self.point)
        self.assertNotIn('position', fit)
        self.assertTrue(fit['flags'])
        self.point['holdout']['front'] = [110, 80, 1]
        with self.assertRaises(ValueError):
            anchor(self.views, self.point)

    def test_projective_views(self):
        m = np.array([[100., 0, 10, 0], [0, 100, 10, 0], [0, 0, 1, 0]])
        n = m.copy()
        n[0, 3] = -50
        spec = dict(fit=dict(a=[35, 60, 1], b=[22.5, 60, 1]))
        result = anchor(dict(a=dict(matrix=m), b=dict(matrix=n)), spec)
        np.testing.assert_allclose(result['position'], [1, 2, 4])
        self.assertIn('no independent view', result['flags'])
        spec['fit']['b'][0] = 50
        bad = anchor(dict(a=dict(matrix=m), b=dict(matrix=n)), spec)
        self.assertNotIn('position', bad)

    def test_anisotropic_texels(self):
        m = calibrated(self.views['front'])
        xyz = [[0, 0, 0], [1, 0, 0], [0, 1, 0]]
        uv = [[0, 0], [0.5, 0], [0, 0.0625]]
        measured = texel_ratio(m, xyz, uv, [100, 80], [.25, .25, 0])
        self.assertAlmostEqual(measured['weak'], .5)
        self.assertAlmostEqual(measured['strong'], 5)
        with self.assertRaises(ValueError):
            texel_ratio(calibrated(self.views['side']), xyz, uv, [100, 80], [0, 0, 0])

    def test_foreshortened_texture(self):
        m = np.array([[100., 0, 10, 0], [0, 100, 10, 0], [0, 0, 1, 0]])
        xyz = [[0, 0, 2], [1, 0, 3], [0, 1, 2]]
        uv = [[0, 0], [1, 0], [0, 1]]
        measured = texel_ratio(m, xyz, uv, [100, 100], [.5, 0, 2.5])
        self.assertAlmostEqual(measured['weak'], 2.5)
        self.assertAlmostEqual(measured['strong'], 3.125)

    def test_protect_approved_ink(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            tile = np.full((12, 12, 3), 170, np.uint8)
            Image.fromarray(tile).save(folder / 'flat.png')
            tile[:, 7, :] = 0
            Image.fromarray(tile).save(folder / 'ink.png')
            eyes = dict(reference='ink.png', baseline='ink.png', revision='flat.png',
                        box=[1, 1, 11, 11], limits={'drift.rgb': 2, 'delta.edge': 1})
            job = dict(crops=dict(eyes=eyes))
            result = evaluate(job, folder)
            self.assertEqual(len(result['flags']), 2)
            eyes['revision'] = 'ink.png'
            self.assertFalse(evaluate(job, folder)['flags'])
            eyes['boxes'] = dict(revision=[1, 1, 9, 11])
            with self.assertRaises(ValueError):
                evaluate(job, folder)

