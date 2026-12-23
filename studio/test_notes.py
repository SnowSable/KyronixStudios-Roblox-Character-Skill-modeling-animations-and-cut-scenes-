import json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from vault_notes import check,facts,search
from contact_review import between
from test_routing import measured
from motion import rig,clip,solve
from diagnose import delta

class NoteReview(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.v=Path(d.name)

    def note(self,rel,text):
        p=self.v/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(text,encoding='utf8')
        return p

    def links(self):
        return check({p.relative_to(self.v).as_posix():p for p in self.v.rglob('*.md')})

    def test_paths_and_anchors(self):
        self.note('a/Root.md','[go](My%20Guide.md#jump-here) [[My Guide#Jump here]]')
        p=self.note('a/My Guide.md','# Jump here')
        self.assertEqual(self.links(),2)
        p.write_text('# Wrong')
        with self.assertRaises(ValueError):self.links()

    def test_ambiguous(self):
        self.note('a/A.md','# One')
        self.note('b/A.md','# Two')
        self.note('Root.md','[[A]]')
        with self.assertRaises(ValueError):self.links()

    def test_lookup(self):
        self.note('Runtime/Weight and contact.md','# Support\n## Planted sole\nBoot drift')
        self.note('Library/B.md','# Boot drift')
        self.assertEqual(next(search(self.v,'sliding feet'))[0],'Runtime/Weight and contact.md')
        self.assertEqual(list(search(self.v,'r15 sliding')),[])

    def test_cached_escape(self):
        self.note('Index/notes.json',json.dumps([['../secret.md','Example',['clip'],[]]]))
        with self.assertRaises(ValueError):list(search(self.v,'clip'))

    def test_yaw_wrap(self):
        self.note('move.json',json.dumps(dict(chestYaw=[171,179,-172],hipY=[2,1,2])))
        info=facts(self.v,dict(source='move.json',frames=3))
        self.assertEqual(info['chestYaw'],(171,188,0,2))
        self.assertEqual(info['hipY'][2],1)

    def test_compare_cues(self):
        a=dict(rig='R6',markers={'Push':.1,'Hold':.3},seconds=1,lowestRootAt=.2,rootRange=.5)
        d=delta(a,dict(a,rig='R15',markers={'Push':.125,'End':1}))
        self.assertEqual(d['cueShiftSeconds'],{'Push':.025})
        self.assertEqual((d['missing'],d['extra']),(['Hold'],['End']))

    def test_ground(self):
        for k in ('R6','R15'):
            sole={n:l['sole'] for n,l in measured(k).items() if 'sole' in l}
            doc=clip('Knockback')
            before=doc.copy()
            before.pop('groundPrecision')
            old=solve(before,k,sole=sole)
            new=solve(doc,k,sole=sole)
            self.assertLess(between(old,rig(k),sole).min(),-.001)
            self.assertGreaterEqual(between(new,rig(k),sole).min(),-.001)
            for t in [f[0] for f in old]+list(doc['markers'].values()):
                self.assertLess(min(abs(t-f[0]) for f in new),1e-6)

    def test_ground_guards(self):
        for extra in (dict(groundPrecision=0),dict(flight={}),dict(steps={'slope':.1})):
            with self.assertRaises(ValueError):solve(dict(clip('Knockback'),**extra),'R6')

