"""Synthetic turn panels. Only generated numeric measurements are consumed."""
import hashlib
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from turnaround_fit import brief, measure, overlap


class TurnaroundFitTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        im = Image.new('RGBA', (400, 120))
        draw = ImageDraw.Draw(im)
        self.doc = dict(rig='both',views={})
        for i,(name,angle) in enumerate([('front',0),('right',90),('frontRight',45),('top',None)]):
            cx = 100*i+50
            draw.rectangle((cx-20,10,cx+19,109),fill='blue')
            xy = dict(crown=[cx,10], chin=[cx,34], shoulders=[cx,40], waist=[cx,62],
                      floor=[cx,110]) if angle is not None else {}
            if name=='front':
                xy.update(shoulderL=[cx+18,40],shoulderR=[cx-18,40])
            if angle is not None:
                theta = math.radians(angle)
                xy['part'] = [cx+10*math.cos(theta)+5*math.sin(theta),20]
            self.doc['views'][name] = dict(image='turn.png', box=[100*i,0,100*i+100,120],
                                           yaw=angle, landmarks=xy)
        im.save(self.root/'turn.png')

    def test_brief_and_registered_anchor(self):
        path = self.root/'Turnaround.json'
        path.write_text(json.dumps(self.doc))
        with patch('turnaround.validate',return_value=self.doc) as validator:
            b = brief(path,6.)
            validator.assert_called_once_with(path)
        self.assertEqual(b['manifestSha256'],hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertAlmostEqual(b['dimensions']['shoulderSpan'], 2.16)
        self.assertAlmostEqual(b['proportions']['waistToFloor'], .48)
        self.assertAlmostEqual(b['views']['front']['outerSpans']['shoulders'], .4)
        self.assertIn('top', b['views'])
        np.testing.assert_allclose(b['anchors']['part']['position'], [.6,-.3,5.4],atol=1e-8)
        self.assertEqual(b['anchors']['part']['heldViews'], ['frontRight'])
        self.assertTrue(b['manualReview'])

    def test_angle_disagreement_and_bad_scale(self):
        self.doc['views']['frontRight']['landmarks']['part'][0] += 10
        self.doc['views']['right']['landmarks']['waist'][1] += 12
        flags = measure(self.doc,self.root)['review']
        self.assertTrue(any('frontRight outside' in f for f in flags))
        self.assertTrue(any('waist' in f for f in flags))
        with self.assertRaises(ValueError):
            measure(self.doc,self.root,-2)

    def test_reopened_crop_and_omissions(self):
        spec = self.root/'Reopened.json'
        trial = self.doc['views']['front'].copy()
        spec.write_text(json.dumps(dict(views=dict(front=trial))))
        result = measure(self.doc,self.root,renders=spec)
        self.assertEqual(result['views']['front']['reopened']['silhouetteIoU'], 1)
        self.assertIn('right: missing reopened view', result['review'])
        trial['yaw'] = 90
        spec.write_text(json.dumps(dict(views=dict(front=trial))))
        with self.assertRaises(ValueError):
            measure(self.doc,self.root,renders=spec)

    def test_measure_outline_beyond_bounds(self):
        base = np.eye(25,dtype=bool)
        expanded = np.repeat(np.repeat(base,2,axis=0),2,axis=1)
        self.assertEqual(overlap(({},None,base),({},None,expanded))['silhouetteIoU'],1)
        expanded[:,10:20]=True
        self.assertLess(overlap(({},None,base),({},None,expanded))['silhouetteIoU'],.5)
        self.assertIn('review',overlap(({},None,base),({},None,None)))

    def test_opaque_sheet_registration(self):
        image = Image.new('RGB',(100,120),'white')
        ImageDraw.Draw(image).rectangle((30,10,69,109),fill='blue')
        image.save(self.root/'opaque.png')
        trial = dict(self.doc['views']['front'],image='opaque.png')
        trial['landmarks'] = dict(trial['landmarks'], chin=[50,39])
        path = self.root/'Opaque.json'
        def compare():
            path.write_text(json.dumps(dict(views=dict(front=trial))))
            return measure(self.doc,self.root,renders=path)['views']['front']['reopened']
        obs = compare()
        self.assertIn('review',obs)
        self.assertEqual(obs['errorPx']['chin'],5.)
        trial.update(background=[255,255,255])
        self.assertEqual(compare()['silhouetteIoU'],1)

