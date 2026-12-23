"""Local, synthetic regression tests. No external vault or Studio install required."""
from pathlib import Path
import os, unittest, tempfile, json
from unittest.mock import patch
import library

class VaultTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.desktop = self.home / 'Desktop'
        self.v = self.desktop / library.VAULT_NAME
        self.src = self.seed(self.v)
        for p in (patch.object(Path,'home',return_value=self.home),
                  patch.object(library,'__file__',str(self.home/'install/skill/studio/library.py')),
                  patch.dict(os.environ,{'R6R15_VAULT':'','OneDrive':'','OneDriveConsumer':'','OneDriveCommercial':''})):
            p.start()
            self.addCleanup(p.stop)

    def seed(self,v):
        src = v / library.MOVE_ROOT / 'sword' / 'Cut.json'
        src.parent.mkdir(parents=True)
        src.write_text(json.dumps(dict(frames=31,fps=30,hits=[6],attrs={})))
        return src

    def test_names(self):
        old = self.desktop / 'R6R15 Vault'
        self.seed(old)
        self.assertEqual(library.locate(), self.v)
        self.v.rename(self.home/'stored')
        self.assertEqual(library.locate(), old)
        os.environ['R6R15_VAULT'] = str(self.home/'stored')
        self.assertEqual(library.locate(),self.home/'stored')
        self.assertEqual(library.locate(old),old)
        with self.assertRaises(FileNotFoundError):
            library.locate(self.home/'missing')

    def test_sibling_and_redirect(self):
        sibling = self.home / 'install' / library.VAULT_NAME
        self.seed(sibling)
        self.assertEqual(library.locate(),sibling)
        self.desktop.rename(self.home/'cloud')
        os.environ['OneDrive'] = str(self.home/'cloud')
        cloud = self.home/'cloud'/'Desktop'/library.VAULT_NAME
        self.seed(cloud)
        sibling.rename(self.home/'moved')
        self.assertEqual(library.locate(),cloud)

    def test_index(self):
        from PIL import Image
        for f in [self.src.with_suffix('.gif'),self.src.with_name('Cut_sheet.jpg')]:
            Image.new('RGB',(6,6)).save(f)
        library.refresh(self.v)
        library.verify(self.v)
        files = {p:p.stat().st_mtime_ns for p in self.v.rglob('*') if p.is_file()}
        library.refresh(self.v)
        self.assertEqual(files,{p:p.stat().st_mtime_ns for p in files})
        expected = list(library.search(self.v,'sword cut',live=True))
        self.assertEqual(len(expected),1)
        with patch.object(library,'moves',side_effect=AssertionError()):
            self.assertEqual(expected,list(library.search(self.v,'sword cut')))
        index = self.v/'Index/motions.json'
        index.write_text('broken')
        self.assertEqual(expected,list(library.search(self.v,'cut')))
        with self.assertRaises(ValueError):
            library.verify(self.v)
        library.refresh(self.v)
        self.src.with_suffix('.gif').unlink()
        with self.assertRaises(ValueError):
            library.verify(self.v)

    def test_transfer(self):
        row = next(library.moves(self.v))
        spec = dict(keys=[[0],[.5],[1]],markers={'Contact':.5},targets=[{'span':[.25,.75]}])
        src, out = self.home/'source.json', self.home/'result.json'
        src.write_text(json.dumps(spec))
        library.match(row,src,out)
        result = json.loads(out.read_text())
        self.assertEqual(result['keys'],[[0],[.2],[1]])
        self.assertAlmostEqual(result['targets'][0]['span'][0],.1)
        self.assertAlmostEqual(result['targets'][0]['span'][1],.6)
        row['hits']=[]
        with self.assertRaises(ValueError):
            library.match(row,src,out)

    def test_study_search(self):
        for sub in ('Studies/PoseStudies/Fitted/R15','Studies/PoseStudies/Plain/R15','Showcase/Warden/R6'):
            base = self.v/sub
            base.mkdir(parents=True)
            (base/'TurnKick.motion.json').write_text('{}')
        self.assertEqual(len(list(library.authored(self.v,'turnkick'))),3)
        self.assertEqual(list(library.authored(self.v,'r15 fitted turnkick')),
            [('R15','TurnKick','Studies/PoseStudies/Fitted/R15/TurnKick.motion.json')])

    def test_pair_timing(self):
        marks = {'Brake':4,'Absorb':4.3}
        for i,side in enumerate('RLRL'):
            for prefix,offset in [('Catch',0),('Push',.4),('Exchange',.5)]:
                marks[f'{prefix}_{side}{i+1:02}'] = i+offset
        def compare(**updates):
            library.verify_beats('SprintBurst',marks,{**marks,**updates},5)
        compare(Push_L02=1.6)
        for change in (dict(Push_L02=2.1),dict(Absorb=4.5),dict(Exchange_R01=.6)):
            with self.assertRaises(ValueError):
                compare(**change)

    def test_incomplete_study(self):
        folder = self.v/'Studies/DrawCut/R6'
        folder.mkdir(parents=True)
        (folder/'Checks.json').write_text('{}')
        with self.assertRaisesRegex(ValueError,'StudioKit'):
            library.verify_bundles(self.v)

    def test_link_target(self):
        note=self.v/'Start Here.md'
        note.write_text(r'[[Studies/Running#Lead|Run]] · [[Studies/Running\|Go]]')
        paths={'Start Here.md':note}
        with self.assertRaisesRegex(ValueError,'Running'):
            library.verify_links(paths)
        paths['Studies/Running.md']=note
        library.verify_links(paths)

    def test_broken_preview_does_not_replace_index(self):
        from PIL import Image
        for f in [self.src.with_suffix('.gif'),self.src.with_name('Cut_sheet.jpg')]:
            Image.new('RGB',(64,64)).save(f)
        library.refresh(self.v)
        index=self.v/'Index/inventory.json'
        before=index.read_bytes()
        image=self.src.with_suffix('.gif')
        image.write_bytes(image.read_bytes()[:-10])
        with self.assertRaises(OSError):
            library.refresh(self.v)
        self.assertEqual(index.read_bytes(),before)

    def test_measured_soles(self):
        from build import measured_soles
        for rig,suffix in [('R6',' Leg'),('R15','Foot')]:
            links={side+suffix:{'sole':[[0,0,0]]} for side in ('Left','Right')}
            self.assertEqual(len(measured_soles(rig,links)),2)
            for points in ([], [[0,0]], [[0,float('nan'),0]]):
                links['Right'+suffix]['sole']=points
                with self.assertRaises(ValueError):
                    measured_soles(rig,links)

    def test_multiple_batches(self):
        import build
        from types import SimpleNamespace
        from motion_check import verify_set
        opts=SimpleNamespace(out=self.home,bind=None,design=None,quality='high',blind=False,
             weapon=False,style='martial',look='anime',moves='Jab',source=None,
             fps=60,baked=False,blender=None,costume=None)
        build.build(opts,'R6')
        opts.moves='Slash'
        build.build(opts,'R6')
        self.assertEqual(verify_set(self.home/'R6'),2)
        clip=self.home/'R6/Jab.rbxmx'
        original=clip.read_bytes()
        clip.write_bytes(original.replace(b'Weight">1<',b'Weight">0<',1))
        with self.assertRaisesRegex(ValueError,'weight'):
            verify_set(self.home/'R6')
        clip.write_bytes(original)
        file=self.home/'R6/Checks.json'
        data=json.loads(file.read_text())
        del data['moves']['Jab']
        file.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            verify_set(self.home/'R6')

if __name__ == '__main__':
    unittest.main()
