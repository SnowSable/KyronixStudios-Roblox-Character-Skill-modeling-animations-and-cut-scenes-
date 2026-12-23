import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from replica_media import _propose, check_effects, decode, paired_sheet, pairs, sync, timestamps


class MediaTest(unittest.TestCase):
    def test_offsets_and_duplicates(self):
        a = np.random.default_rng(8).normal(size=(80,32))
        b = np.vstack((np.repeat(a[:1],12,axis=0),a))
        def features(z):
            return (np.arange(len(z))/60,z,1.)
        result = _propose(features(a),features(b),.5)
        self.assertAlmostEqual(result['offsetSeconds'], .2)
        self.assertFalse(result['ambiguous'])
        self.assertTrue(result['requiresReview'])
        self.assertAlmostEqual(_propose(features(b),features(a),.5)['offsetSeconds'], -.2)
        loop = features(np.tile(a[:4],(20,1)))
        self.assertTrue(_propose(loop,loop,.5)['ambiguous'])
        flat = features(np.zeros_like(a))
        self.assertTrue(_propose(flat,flat,.5)['ambiguous'])

    def test_regions(self):
        off = Image.new('RGB',(20,20))
        on = off.copy()
        on.paste('red',(10,10,20,20))
        regions = [dict(name='hand',mode='protect',box=[0,0,.5,.5],fraction=.1,threshold=32),
                   dict(name='light',mode='emit',box=[.5,.5,1,1],fraction=.9,threshold=32)]
        result = check_effects(off,on,regions)
        self.assertEqual([r['changedFraction'] for r in result],[0,1])
        self.assertFalse(any(r['review'] for r in result))
        self.assertTrue(check_effects(off,off,regions)[1]['review'])
        with self.assertRaises(ValueError):
            check_effects(off,off,[dict(regions[0],box=[0,0,.05,.05])])
        with self.assertRaises(ValueError):
            check_effects(off,off,[dict(regions[0],fraction=float('nan'))])

    def test_stills_and_reports(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            image = Image.new('RGB',(60,24),'red')
            image.paste('blue',(30,0,60,24))
            file = p/'panels.png'
            image.save(file)
            a = decode(file,[0,0],[30,0,60,24],width=15)[0]
            self.assertEqual(a.size,(15,12))
            self.assertEqual(a.getpixel((3,3)), (0,0,255))
            self.assertEqual(timestamps(file).tolist(), [0])
            with self.assertRaises(ValueError):
                decode(file,[1])
            with self.assertRaises(ValueError):
                decode(file,[0],[30,0,61,24])
            with self.assertRaises(ValueError):
                paired_sheet([('bad',a,a,{'heel':[1.2,.4]}, {})],p/'out.png')
            with self.assertRaises(ValueError):
                sync(file,file)
            plan = dict(source=file.name, candidate=file.name, effects=file.name,
                        sourceCrop=[0,0,30,24],candidateCrop=[0,0,30,24],effectsCrop=[30,0,60,24],
                        pairs=[dict(label='brace',source=0,candidate=0,effects=0,
                                    sourceMarks={'foot':[.2,.8]}, candidateMarks={'foot':[.3,.7]},
                                    regions=[dict(name='guard',mode='protect',box=[0,0,1,1],
                                                  threshold=32,fraction=.05)])])
            job = p/'pairs.json'
            job.write_text(json.dumps(plan),encoding='utf8')
            out = p/'review'
            pairs(job,out)
            status = json.loads((out/'Media.json').read_text(encoding='utf8'))
            self.assertTrue(status['pairs'][0]['regions'][0]['review'])
            for name in ('Pairs.png','Effects.png'):
                with Image.open(out/name) as im:
                    self.assertGreater(im.width, 3*480)
            with self.assertRaises(FileExistsError):
                pairs(job,out)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'Requires FFmpeg')
    def test_native_vfr_and_moving_crop(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)/'native clip.mkv'
            # The fifth drawing follows an extra two ticks. Repeated pixels keep distinct IDs.
            frames = np.repeat(np.arange(12,dtype=np.uint8)*18, 24*36).reshape(12,24,36)
            frames[2] = frames[1]
            frames[:,:,:18] = 0
            subprocess.run(['ffmpeg','-v','error','-f','rawvideo','-pixel_format','gray',
                            '-video_size','36x24','-framerate','20','-i','pipe:0',
                            '-vf',"setpts='PTS+2*gte(N,4)'",'-fps_mode','passthrough',
                            '-c:v','ffv1',str(p)],input=frames.tobytes(),check=True)
            t = timestamps(p)
            np.testing.assert_allclose(t[:5],[0,.05,.1,.15,.30],atol=.001)
            selected = decode(p,[11,1,2,4],[18,0,36,24])
            self.assertEqual(list(selected),[1,2,4,11])
            self.assertEqual(selected[2].tobytes(),selected[1].tobytes())
            self.assertEqual(selected[4].getpixel((2,2)),(72,72,72))
            s = sync(p,p,ref_crop=[18,0,36,24],trial_crop=[18,0,36,24])
            self.assertTrue(s['ambiguous'])
            plan = dict(source=p.name,candidate=p.name,effects=p.name,
                        pairs=[dict(source=1,candidate=1,effects=2,regions=[
                            dict(name='foot',mode='protect',box=[0,0,1,1],threshold=20,fraction=.1)])])
            job = p.with_suffix('.json')
            job.write_text(json.dumps(plan),encoding='utf8')
            with self.assertRaisesRegex(ValueError,'1 ms'):
                pairs(job,p.parent/'evidence')


if __name__ == '__main__':
    unittest.main()
