"""Round-trip optional combat schedules through the actual Studio package writer."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree

import numpy as np

from rig_profile import detect
from take import package_stage
from test_performance_review import scene


def package(d, fps=30):
    with TemporaryDirectory() as tmp:
        take = Path(tmp)
        d.doc['cast'] = {name: detect(actor.links) for name, actor in d.cast.items()}
        for name, kind in d.doc['cast'].items():
            folder = take / name / kind
            folder.mkdir(parents=True)
            actor = d.cast[name]
            path = np.column_stack((actor.ts, actor.path)).tolist()
            (folder / (name+'.events.json')).write_text(
                json.dumps(dict(path=path, markers={})), encoding='utf8')
        with redirect_stdout(StringIO()):
            package_stage(take, d, fps)
        root = ElementTree.parse(take / 'CharacterTake.rbxmx')
        modules = {item.findtext('string'): item.findtext('ProtectedString')
                   for item in root.findall(".//Item[@class='ModuleScript']/Properties")}
        if 'CombatAccents' not in modules:
            if 'AccentSchedule' in modules:
                raise AssertionError('Orphan accent schedule')
            return None
        schedule = modules['AccentSchedule'].split('[==[', 1)[1].split(']==]', 1)[0]
        return json.loads(schedule)


class AccentScheduleTest(unittest.TestCase):
    def test_opt_in_and_hit_types(self):
        for rig in ('R6', 'R15'):
            d = scene(rig)
            self.assertIsNone(package(d))
            d.doc['treatment'] = {'overdrive': {'aura': .65}, 'rush': [[3, 6]]}
            base = d.doc['contacts'][0]
            kinds = ('miss', 'palm', 'check', 'guard', 'parry', 'body')
            d.doc['contacts'] = [dict(base, frame=2*i, kind=k) for i,k in enumerate(kinds, 1)]
            result = package(d)
            self.assertEqual([b[-1] for b in result['bursts']], [9, 9, 30])
            np.testing.assert_allclose([b[0]*d.rate for b in result['bursts']], [8, 10, 12])
            np.testing.assert_allclose(result['rush'], [[.1, .2]])

    def test_dust_follows_boot_and_omits_airborne_actor(self):
        for rig in ('R6', 'R15'):
            for lift in (0., 1.5):
                d = scene(rig, air=lift, travel=lambda f: f*.3)
                d.doc['contacts'] = []
                d.doc['treatment'] = {'overdrive': {'dust': [[10, 'A']]}}
                bursts = package(d)['bursts']
                if lift:
                    self.assertEqual(bursts, [])
                else:
                    np.testing.assert_allclose(bursts, [[10/30., 3., .02, 0., 18]])

    def test_subframe_beam_tracks_moving_hand_and_point(self):
        for fps in (30, 60):
            d = scene('R15', shared=.7)
            d.doc['treatment'] = {'overdrive': {'aura': .5}}
            src = d.doc['contacts'][0]['from']
            cue = {'start': 9.1, 'fire': 9.2, 'end': 9.4, 'from': src,
                   'target': {'point': [14., 4., 3.]}}
            d.doc['performance']['beams'] = [cue]
            record, = package(d, fps)['energy']
            points = record['samples']
            self.assertAlmostEqual(record['fire']*d.rate, 9.2)
            np.testing.assert_allclose([p[0]*d.rate for p in points], [9.1, 9.2, 9.4])
            for t, *xyz in points:
                w, props, _ = d.at(t*d.rate)
                np.testing.assert_allclose(xyz[:3], d.locate(w, props, src), atol=1e-7)
                self.assertEqual(xyz[3:], cue['target']['point'])
            self.assertGreater(points[-1][1], points[0][1])

    def test_invalid_beam_timing(self):
        d = scene()
        d.doc['treatment'] = {'overdrive': {'aura': .5}}
        for start, fire, end in ((-1, 5, 6), (4, 4, 5), (1, 3, 2), (1, 3, 31)):
            d.doc['performance']['beams'] = [dict(start=start, fire=fire, end=end)]
            with self.assertRaises(ValueError):
                package(d)


if __name__ == '__main__':
    unittest.main()
