"""Complete sheet registration, project binding and stale-reference tests."""
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
import parts
import turnaround as tr
from turnaround_fit import brief


class SheetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root/'Source'/'Turnaround'
        source = self.root/'design.png'
        Image.new('RGB',(40,40),'navy').save(source)
        tr.prepare(self.folder,[source],'both','Silver crest on anatomical right')
        for name, cols, rows in [('Sheet',4,2),('Ends',2,1)]:
            image = Image.new('RGB',(cols*40,rows*48),'white')
            for i in range(cols*rows):
                x,y = i%cols*40,i//cols*48
                image.paste((i*15,cols,40),(x+8,y+3,x+31,y+43))
            image.save(self.folder/(name+'.png'))
        tr.layout(self.folder)
        self.layout = self.folder/'Layout.json'
        self.data = tr.read(self.layout)
        self.data['review'] = dict(identity='crest',orientation='wearer right',
                                   continuity='wraps behind neck',inferred='boot soles')
        for v in self.data['views'].values():
            x,y,*_ = v['box']
            for label in v['landmarks']:
                h = dict(crown=3,chin=11,shoulders=14,waist=23,floor=43).get(label,14)
                v['landmarks'][label] = [x+{'shoulderR':8,'shoulderL':31}.get(label,20),y+h]
        self.manifest = self.folder/'Turnaround.json'

    def lock(self):
        self.layout.write_text(json.dumps(self.data))
        tr.register(self.folder)
        tr.write(self.folder/'FitBrief.json',brief(self.manifest,6.0))

    def test_rigs_and_source_change(self):
        self.lock()
        for rig in ('R6','R15'):
            self.assertEqual(tr.project(self.root,dict(rig=rig))['manifest'],tr.digest(self.manifest))
        (self.folder/'Original1.png').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'Original'):
            tr.validate(self.manifest)

    def test_incomplete_project_and_legacy(self):
        with self.assertRaisesRegex(ValueError,'Finish'):
            tr.project(self.root,dict(rig='R15'))
        self.assertIsNone(tr.project(self.root/'Legacy',dict(rig='R6')))
        with self.assertRaisesRegex(ValueError,'Finish'):
            tr.project(self.root/'Legacy',dict(rig='R6',turnaround=True))
        with self.assertRaisesRegex(ValueError,'visual review'):
            tr.register(self.folder)

    def test_measure_reopened_segments(self):
        self.lock()
        for rig,arm in [('R6',' Arm'),('R15','UpperArm')]:
            parts = {'Head':[1,[[-.6,.6],[-.6,.6],[4.2,5.8]]],
                     'Hair':[1,[[-1,1],[-1,1],[5.5,6.1]]],
                     'Shoes':[1,[[-1,1],[-1,1],[.1,.5]]]}
            for side,x in [('Left',1),('Right',-1)]:
                parts[side+arm]=[1,[[x-.5,x+.5],[0,1],[2,4]]]
            diff=tr.export_differences(self.folder,rig,parts)
            self.assertEqual(diff['height']['delta'],0)
            self.assertEqual(diff['headWithHair']['measured'],1.9)
            self.assertEqual(diff['shoulderSpan']['measured'],3)

    def test_bad_layout(self):
        views = self.data['views']
        v = views.pop('top')
        with self.assertRaisesRegex(ValueError,'eight turns'):
            self.lock()
        views['top'] = v
        v['box'] = views['bottom']['box']
        with self.assertRaisesRegex(ValueError,'overlapping'):
            self.lock()
        v['box'] = [0,0,40,48]
        views['left']['landmarks']['floor'] = [2,2]
        with self.assertRaisesRegex(ValueError,'inside'):
            self.lock()

    def test_repeated_or_original_pixels(self):
        p = self.folder/'Sheet.png'
        with Image.open(p) as image:
            modified = image.copy()
        modified.paste(modified.crop((0,0,40,48)),(40,0))
        modified.save(p)
        with self.assertRaisesRegex(ValueError,'Repeated'):
            self.lock()
        self.data['views']['top']['image'] = 'Original1.png'
        with self.assertRaisesRegex(ValueError,'reuse'):
            self.lock()

    def test_one_rig_and_stale_measurement(self):
        p = self.folder/'Brief.json'
        p.write_text(json.dumps(dict(tr.read(p),rig='R15')))
        self.lock()
        with self.assertRaisesRegex(ValueError,'another rig'):
            tr.project(self.root,dict(rig='R6'))
        self.manifest.write_text(json.dumps(dict(tr.read(self.manifest),traits='New crest')))
        with self.assertRaisesRegex(ValueError,'Stale'):
            tr.project(self.root,dict(rig='R15'))

    def test_part_invalidation(self):
        self.lock()
        tr.write(self.root/'Plan.json',dict(art=dict(rig='R6',turnaround=True),
                                            fit={},steps=[dict(id='body')]))
        (self.root/'Parts').mkdir()
        tr.write(self.root/'Parts/body.json',{})
        approved = parts.identity(self.root,'body')
        p = self.folder/'FitBrief.json'
        p.write_text(json.dumps(brief(self.manifest,6.5)))
        self.assertNotEqual(approved,parts.identity(self.root,'body'))
        (self.folder/'Ends.png').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'Regenerated page'):
            parts.identity(self.root,'body')


if __name__=='__main__':
    unittest.main()

