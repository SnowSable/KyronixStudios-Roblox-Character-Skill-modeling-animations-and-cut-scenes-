import unittest
from fight_rhythm import rhythm
import stage_shader,arena

class TestFight(unittest.TestCase):
    def test_double_impact(self):
        r=rhythm(3,[.2,.2,.6,1.2],[0,.75,1])
        self.assertEqual(r['contactBeats'],3)
        self.assertEqual(r['peakBeatsInOneSecond'],2)
        self.assertEqual(r['longestWithoutContact'],1.8)
        self.assertEqual(r['shotSeconds']['median'],.75)
    def test_no_strikes(self):
        r=rhythm(1.6,[],[0])
        self.assertEqual(r['peakBeatsInOneSecond'],0)
        self.assertIsNone(r['firstContact'])
        self.assertEqual(r['gapSeconds'],{})
    def test_time(self):
        for v in [(0,[],[0]),(1,[],[]),(1,[2],[0]),(2,[1,.5],[0])]:
            with self.assertRaises(ValueError):rhythm(*v)
    def test_opt_in(self):
        _,plain,flat=arena.setup(stage_shader)
        _,glow,mask=arena.setup(stage_shader,True)
        self.assertNotIn('beatFX',plain)
        self.assertIn('frag=vec4(c,1.);',flat)
        self.assertIn('frag=vec4(c,0.);',mask)
        self.assertIn('beatFX',glow)

