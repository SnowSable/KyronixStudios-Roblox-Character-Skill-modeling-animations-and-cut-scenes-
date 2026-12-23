"""Compare reviewed source observations to a fitted take or matched render.
All times are in seconds. Reports never approve a take or rewrite the source.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from collections import defaultdict

import numpy as np

from direction import apply, screen
from rig_profile import detect, unique


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'), object_pairs_hook=unique)


def save(path, data):
    payload = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    with Path(path).open('x', encoding='utf-8') as out:
        out.write(payload + '\n')


def number(x, lo=-math.inf, hi=math.inf):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or not lo <= x <= hi:
        raise ValueError(f'Expected finite value between {lo} and {hi}, got {x!r}')
    return float(x)


def xy(p):
    if not isinstance(p, list) or len(p) != 2:
        raise ValueError('Expected [u,v] in the chosen panel')
    return np.array([number(c) for c in p])


def label(key):
    if not isinstance(key, str) or key.count('.') != 1 or not all(key.split('.')):
        raise ValueError('Use Actor.Landmark names')
    return key.split('.')


def sites(links):
    """Role-neutral mapping for both screen measurement and fitting."""
    art = detect(links) == 'R15'
    points = {'Head': ('Head', 'center'), 'Neck': ('Head', 'pivot'),
              'Chest': ('UpperTorso' if art else 'Torso', 'center')}
    for side in ('Left', 'Right'):
        arm = side + ('UpperArm' if art else ' Arm')
        leg = side + ('UpperLeg' if art else ' Leg')
        hand = side + 'Hand' if art else arm
        boot = side + 'Foot' if art else leg
        points[side+'Shoulder'] = (arm, 'pivot')
        points[side+'Hip'] = (leg, 'pivot')
        if art:
            points[side+'Hand'] = (hand, 'center')
            points[side+'Foot'] = (boot, 'center')
        else:
            points[side+'Arm'] = (arm, 'center')
            points[side+'Leg'] = (leg, 'center')
            if 'palm' in links[hand]:
                points[side+'Hand'] = (hand, 'palm')
            if 'sole' in links[boot]:
                points[side+'Foot'] = (boot, 'sole')
        if 'palm' in links[hand]:
            points[side+'Palm'] = (hand, 'palm')
        for k in ('heel', 'toe', 'sole'):
            if 'sole' in links[boot]:
                points[side+k.title()] = (boot, k)
        if art:
            for name, joint in [('Wrist', hand), ('Elbow', side+'LowerArm'),
                                ('Knee', side+'LowerLeg'), ('Ankle', boot)]:
                points[side+name] = (joint, 'pivot')
    origin = np.mean([links[points[side+'Hip'][0]]['bind'][:3] for side in ('Left', 'Right')], axis=0)
    result = {'Hips': dict(joint='LowerTorso' if art else 'Torso', landmark='point', point=origin.tolist())}
    result.update({k:dict(joint=j, landmark=m) for k,(j,m) in points.items()})
    return result


def body_points(actor, world):
    from replica_fit import marker
    return {k:apply(world[s['joint']], marker(actor.links[s['joint']], s))
            for k,s in sites(actor.links).items()}


def director_frame(seconds, rate):
    # ffprobe prints six decimal places. Do not select the previous lens at a cut.
    f = seconds * rate
    return round(f) if abs(f-round(f)) <= .00000051 * rate else f


def project(director, seconds, locked=False, exports=None):
    f = director_frame(number(seconds, 0, director.end / director.rate + 1e-6), director.rate)
    actors, _, lens = director.at(f, locked=locked)
    marks = {}
    for role, a in director.cast.items():
        world = actors[role]
        if exports and role in exports:
            start, replacement = exports[role]
            if not -1e-6 <= seconds-start <= replacement.ts[-1]+1e-6:
                raise ValueError('Mark only the exported interval for '+role)
            world = replacement.sample(seconds-start)
        points = body_points(a, world)
        uvz = screen(lens, list(points.values()), director.aspect)
        for k, (u, v, z) in zip(points, uvz):
            if z > .05:
                marks[role+'.'+k] = [round(float(u), 7), round(float(v), 7)]
    return marks


def trace(d, samples, keep=None, locked=False):
    result = []
    for t in sorted(set(samples)):
        uv = project(d, t, locked)
        if keep:
            uv = {key: uv.get(key) for key in keep}
        result.append(dict(time=t, shot='fixed' if locked else str(d.shot(director_frame(t, d.rate))), source=uv))
    return dict(aspect=d.aspect, locked=locked, samples=result,
                note='Projected estimates. Verify visibility on the actual render and remove occluded marks.')


def style(plan):
    """Measure only within continuous visible runs. Never interpolate through a cut."""
    aspect = number(plan['aspect'], .01, 100)
    tracks = defaultdict(list)
    previous = -1.
    shot = None
    seen = set()
    for row in plan.get('samples', []):
        t = number(row['time'], 0)
        if t <= previous:
            raise ValueError('Order samples strictly by time and combine actors at each instant')
        previous = t
        if not isinstance(row['shot'], str) or not row['shot'].strip():
            raise ValueError('Give each shot a unique name')
        if row['shot'] != shot:
            if row['shot'] in seen:
                raise ValueError('Use a distinct ID after each cut')
            shot = row['shot']
            seen.add(shot)
        if not row['source']:
            raise ValueError('Mark a visible feature or omit the sample')
        actor = defaultdict(dict)
        for key, p in row['source'].items():
            who, k = label(key)
            if p is not None:
                actor[who][k] = xy(p) * [aspect, 1]
        tracks[shot].append((t, actor))
    result = {}
    for shot, rows in tracks.items():
        stats = {}
        for who in sorted({a for _, people in rows for a in people}):
            speeds = defaultdict(list)
            lean, height, spread = [], [], []
            last = {}
            for t, people in rows:
                pts = people.get(who, {})
                if 'Hips' in pts and 'Neck' in pts:
                    dx, dy = pts['Neck'] - pts['Hips']
                    if math.hypot(dx, dy) > 1e-6:
                        lean.append(round(math.degrees(math.atan2(dx, -dy)), 2))
                if 'Hips' in pts:
                    height.append(pts['Hips'][1])
                if 'LeftSole' in pts and 'RightSole' in pts:
                    spread.append(float(np.linalg.norm(pts['LeftSole']-pts['RightSole'])))
                for key in last.keys() & pts.keys():
                    speeds[key].append(float(np.linalg.norm(pts[key]-last[key])/(t-prior)))
                last, prior = pts, t
            stats[who] = dict(leanDegrees=lean, hipsVerticalRange=round(float(np.ptp(height)), 5) if len(height)>1 else None,
                              widestStance=round(max(spread), 5) if spread else None,
                              peakSpeed={k: round(max(speeds[k]), 5) for k in sorted(speeds)})
        result[shot] = dict(start=rows[0][0], lastObservation=rows[-1][0], actors=stats)
    beats = sorted(number(ev['time'], 0) for ev in plan.get('events', []) if ev['kind']=='contact')
    return dict(shots=result, contactSpacingMs=np.round(np.diff(beats)*1000, 3).tolist(),
                units='Panel heights and seconds. Camera motion and perspective affect these observations.')


def signature(plan):
    """Candidate data can change between passes. Freeze all reference evidence and policy."""
    frozen = {k: v for k, v in plan.items() if k not in ('candidate', 'candidateCrop', 'take', 'offset', 'note')}
    for key in ('samples', 'events'):
        frozen[key] = [{k: v for k, v in r.items() if k not in ('candidate', 'takeEvent')}
                       for r in plan.get(key, [])]
    return hashlib.sha256(json.dumps(frozen, sort_keys=True, allow_nan=False).encode()).hexdigest()


def compare(plan, d=None, baseline=None, exports=None):
    profile = style(plan)
    aspect = plan['aspect']
    if d is not None and plan.get('samples') and not math.isclose(d.aspect, aspect, rel_tol=1e-3):
        raise ValueError('Use the director aspect for a projected take or compare manually matched panels')
    offset = number(plan.get('offset', 0))
    tol = number(plan.get('tolerance', .025), 1e-7)
    ms = number(plan.get('toleranceMs', 20), .0001)
    locked = plan.get('locked', False)
    measures, skipped, samples = [], [], []
    def measure(kind, key, time, value, limit, unit, shot='', **extra):
        measures.append(dict(kind=kind, label=key, time=time, shot=shot, unit=unit,
                             error=round(float(value), 7), limit=limit,
                             severity=round(abs(float(value))/limit, 5), **extra))
    prev = None
    for row in plan.get('samples', []):
        t, shot = row['time'], row['shot']
        if d is not None and 'candidate' in row:
            raise ValueError('Compare the fitted take and the observed render in separate passes')
        predicted = project(d, t+offset, locked, exports) if d is not None else row.get('candidate', {})
        if not isinstance(predicted, dict):
            raise ValueError('Expected a candidate point map')
        src, dst = {}, {}
        for key, p in row['source'].items():
            if p is None or predicted.get(key) is None:
                skipped.append(dict(time=t, label=key, reason='hidden source' if p is None else 'missing candidate'))
                continue
            src[key], dst[key] = xy(p), xy(predicted[key])
            delta = (dst[key]-src[key]) * [aspect, 1]
            measure('pose', key, t, np.linalg.norm(delta), tol, 'height', shot,
                    du=round(float(dst[key][0]-src[key][0]), 7), dv=round(float(delta[1]), 7))
        if prev is not None and prev[0] == shot:
            _, prior_time, before, trial = prev
            for k in sorted(src.keys() & before.keys()):
                a = (src[k]-before[k])*[aspect, 1]
                b = (dst[k]-trial[k])*[aspect, 1]
                measure('travel', k, t, np.linalg.norm(b-a), tol, 'height', shot,
                        since=prior_time, sourceSpeed=round(float(np.linalg.norm(a)/(t-prior_time)), 5),
                        candidateSpeed=round(float(np.linalg.norm(b)/(t-prior_time)), 5))
        prev = (shot, t, src, dst)
        for pair in row.get('pairs', []):
            if not isinstance(pair, list) or len(pair)!=2 or pair[0]==pair[1] or any(k not in row['source'] for k in pair):
                raise ValueError('Name two distinct marked sites for each interaction')
            a, b = pair
            if a in src and b in src:
                def gap(pts):
                    return float(np.linalg.norm((pts[a]-pts[b])*[aspect, 1]))
                source_order = (src[b][0]-src[a][0])*aspect
                trial_order = (dst[b][0]-dst[a][0])*aspect
                flipped = bool(source_order*trial_order < 0 and min(abs(trial_order), abs(source_order))>tol)
                measure('separation', a+' / '+b, t, gap(dst)-gap(src), tol, 'height', shot,
                        reversedOrder=flipped, sourceGap=round(gap(src),6), candidateGap=round(gap(dst),6))
                if flipped:
                    measure('screen order', a+' / '+b, t, trial_order-source_order, tol, 'height', shot)
        for who in sorted({label(k)[0] for k in src}):
            a, b = who+'.Hips', who+'.Neck'
            if a in src and b in src:
                v = [(pts[b]-pts[a])*[aspect, 1] for pts in (src, dst)]
                if min(np.linalg.norm(x) for x in v) > 1e-6:
                    angles = [math.degrees(math.atan2(x, -y)) for x, y in v]
                    measure('lean', who, t, (angles[1]-angles[0]+180)%360-180,
                            number(plan.get('toleranceDeg', 7), .001, 180), 'degrees', shot)
        samples.append(dict(time=t, shot=shot, source={k:v.tolist() for k,v in src.items()},
                            candidate={k:v.tolist() for k,v in dst.items()}))
    contacts = {r['name']:r['frame']/d.rate for r in d.doc.get('contacts', []) if 'name' in r} if d else {}
    times = {}
    for ev in plan.get('events', []):
        name, t = ev['id'], number(ev['time'], 0)
        if not isinstance(name, str) or not name or name in times:
            raise ValueError('Each event needs a distinct ID')
        if 'takeEvent' in ev and 'candidate' in ev:
            raise ValueError('Choose one candidate clock per event')
        actual = contacts[ev['takeEvent']] if 'takeEvent' in ev else ev.get('candidate')
        if actual is None:
            skipped.append(dict(time=t, label=name, reason='missing candidate beat'))
            times[name] = (t, None)
            continue
        actual = number(actual, 0)-offset
        times[name] = (t, actual)
        measure('timing', name, t, (actual-t)*1000, ms, 'ms', ev.get('shot',''), event=ev['kind'])
    for ev in plan.get('events', []):
        if 'after' in ev:
            t, actual = times[ev['id']]
            a, start = times[ev['after']]
            if t < a or ev['id']==ev['after']:
                raise ValueError('Check the order of each action and reaction')
            if actual is not None and start is not None:
                measure('response', ev['id'], t, ((actual-start)-(t-a))*1000, ms, 'ms',
                        ev.get('shot',''), sourceLagMs=round((t-a)*1000, 4), candidateLagMs=round((actual-start)*1000, 4))
    if not measures:
        raise ValueError('No comparable observations. Mark both sides or attach a take.')
    measures.sort(key=lambda r: -r['severity'])
    report = dict(schema=1, signature=signature(plan), offset=offset, style=profile, samples=samples,
                  measures=measures, unobserved=skipped, reviewRequired=True)
    report['replayedRoles'] = sorted(exports or {})
    issues = [r for r in measures if r['severity'] > 1]
    worst = {}
    for m in issues:
        worst.setdefault(m['shot'] or 'events', m)
    report.update(outsideTolerance=len(issues), worstByShot=worst)
    if baseline is not None:
        if baseline['signature'] != report['signature']:
            raise ValueError('Baseline uses different reference evidence or tolerances')
        def ident(m):
            return (m['kind'], m['label'], m['time'])
        now = {ident(m):m for m in measures}
        regressions = []
        for old in baseline['measures']:
            current = now.get(ident(old))
            if current is None or (old['severity']<=1 and current['severity']>1):
                regressions.append(dict(before=old, after=current))
        report['regressions'] = regressions
    return report


def refine(spec, events, limit=.12):
    """Use named, explicitly selected timing repairs and preserve surrounding beats."""
    from posing import warp
    if 'keys' not in spec or any(k in part for part in [spec, *spec.get('rigs', {}).values()]
                                  for k in ('flow','pace','flight','capture')):
        raise ValueError('Use a keyed motion without pace, flow or ballistic constraints')
    if not math.isclose(number(spec['keys'][0][0]), 0):
        raise ValueError('Motion must begin at zero')
    limit = number(limit, 0)
    duration = number(spec['keys'][-1][0], .00001)
    marks = spec['markers']
    changes = {}
    for ev in events:
        if 'repair' not in ev:
            continue
        marker = ev['repair']
        if marker not in marks or marker in changes:
            raise ValueError('Choose each named motion marker once')
        goal = number(ev['time'], 0, duration)
        if abs(goal-marks[marker]) > limit + 1e-8:
            raise ValueError('Repair exceeds limit. Reblock this action.')
        changes[marker] = goal
    if not changes:
        raise ValueError('Select at least one repair marker')
    anchors = {0.: 0., duration: duration}
    for name, t in marks.items():
        t = number(t, 0, duration)
        goal = changes.get(name, t)
        if t in anchors and anchors[t]!=goal:
            raise ValueError('Protect boundaries and move coincident markers together')
        anchors[t] = goal
    mapping = sorted(anchors.items())
    out = warp(spec, mapping)
    return out, mapping


def closest(times, t):
    if not len(times) or t < -1e-6 or t > times[-1]+1e-6:
        raise ValueError(f'No recorded frame at {t:.6f} s')
    i = min(len(times)-1, int(np.searchsorted(times, t)))
    return i-1 if i and abs(t-times[i-1]) < abs(times[i]-t) else i


def evidence(plan, folder, report, output, count=8):
    """Select the worst observation per shot first. No global retiming or averaging."""
    from replica_media import timestamps, decode, paired_sheet
    if not 1 <= count <= 24:
        raise ValueError('Choose 1 to 24 pairs')
    selected = []
    shots = set()
    for unique_shot in (True, False):
        for m in report['measures']:
            if unique_shot and m['shot'] in shots:
                continue
            if m['time'] not in selected and len(selected) < count:
                selected.append(m['time'])
                shots.add(m['shot'])
    sides = []
    for source in ('source', 'candidate'):
        path = folder / plan[source]
        ts = timestamps(path)
        shift = report['offset'] if source=='candidate' else 0
        which = {t:closest(ts, t+shift) for t in selected}
        pics = decode(path, sorted(set(which.values())), plan.get(source+'Crop'), width=640)
        if any(abs(im.width/im.height/plan['aspect']-1)>.005 for im in pics.values()):
            raise ValueError('Crop the same panel aspect on both recordings')
        sides.append((ts, which, pics))
    pairs, native = [], []
    lookup = {row['time']:row for row in report['samples']}
    for t in sorted(selected):
        row = lookup.get(t, {})
        frames = [idx[t] for _, idx, _ in sides]
        pts = [float(ts[idx[t]]) for ts, idx, _ in sides]
        native.append(dict(requested=t, frames=frames, times=pts))
        images = [pics[idx[t]] for _, idx, pics in sides]
        def visible(k):
            return {n:p for n,p in row.get(k, {}).items() if min(p)>=0 and max(p)<=1}
        pairs.append((f'{pts[0]:.4f}s / {pts[1]:.4f}s', *images, visible('source'), visible('candidate')))
    paired_sheet(pairs, output)
    report['evidence'] = native


def review_file(planfile, folder, baseline=None, sheet=False, take=None, replacements=None):
    plan = read(planfile)
    path = planfile.parent
    take = take or (path / plan['take'] if plan.get('take') else None)
    director = None
    if take:
        from take import load
        director = load(take)
    exports = {}
    for role, start, file in replacements or []:
        from compare_motion import load as load_export
        if director is None or role not in director.cast or role in exports:
            raise ValueError('Each replacement needs a distinct role on the original take')
        source = Path(file)
        if not source.is_file() or source.suffix.lower() != '.rbxmx':
            raise ValueError('Choose a reopened .rbxmx with its bind and controller path')
        replay = load_export(source.parent, source.stem)
        if replay.links != director.cast[role].links:
            raise ValueError('Use the same measured bind to compare the exported correction')
        exports[role] = (number(float(start), 0), replay)
    if exports and any('takeEvent' in ev for ev in plan.get('events', [])):
        raise ValueError('Record new candidate event times after a clip replacement')
    report = compare(plan, director, read(baseline) if baseline else None, exports)
    folder.mkdir(parents=True, exist_ok=False)
    if sheet:
        evidence(plan, path, report, folder/'Frames.png')
    save(folder/'Review.json', report)
    rows = ['# Reference review', '',
            f"{report['outsideTolerance']} outside tolerance across {len(report['measures'])} checks. "
            f"{len(report['unobserved'])} unobserved. Inspect the marked frames before approval.", '']
    if 'regressions' in report:
        rows.append(f"Previously covered checks lost or newly outside tolerance: {len(report['regressions'])}")
    if sheet:
        rows.extend(['', '![Matched observations](Frames.png)', ''])
    rows.extend(['Largest relative errors first. Positive time means late.', '',
                 '| Seconds | Shot | Check | Subject | Error | Limit |',
                 '| --- | --- | --- | --- | --- | --- |'])
    for m in report['measures'][:30]:
        text = [str(x).replace('|', '/').replace('\n', ' ') for x in
                (round(m['time'], 5), m['shot'], m['kind'], m['label'],
                 f"{m['error']:.4f} {m['unit']}", m['limit'])]
        rows.append('| '+' | '.join(text)+' |')
    (folder/'Review.md').write_text('\n'.join(rows)+'\n', encoding='utf-8')
    print(rows[2])
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='action', required=True)
    commands = {}
    for name in ('compare', 'style', 'refine', 'trace', 'mark', 'fit-plan'):
        cmd = commands[name] = sub.add_parser(name)
        cmd.add_argument('input', type=Path, help='Fitted take folder' if name=='trace' else 'Reference plan JSON')
        cmd.add_argument('output', type=Path)
    commands['trace'].add_argument('--seconds', nargs='+', type=float, required=True)
    commands['trace'].add_argument('--points', nargs='+')
    commands['trace'].add_argument('--locked', action='store_true')
    commands['compare'].add_argument('--sheet', action='store_true')
    commands['compare'].add_argument('--baseline', type=Path)
    commands['compare'].add_argument('--take', type=Path)
    commands['compare'].add_argument('--export', nargs=3, action='append', metavar=('ROLE','START','RBXMX'))
    commands['refine'].add_argument('--motion', required=True, type=Path)
    commands['refine'].add_argument('--max-shift', type=float, default=.12)
    commands['fit-plan'].add_argument('--actor', required=True)
    a = cli.parse_args()
    try:
        if a.action=='compare':
            review_file(a.input, a.output, a.baseline, a.sheet, a.take, a.export)
        elif a.action=='trace':
            from take import load
            save(a.output, trace(load(a.input), a.seconds, a.points, a.locked))
        elif a.action=='style':
            save(a.output, style(read(a.input)))
        elif a.action=='refine':
            plan = read(a.input)
            out, anchors = refine(read(a.motion), plan['events'], a.max_shift)
            save(a.output, out)
            print('Marker mapping in seconds', anchors)
        else:
            from replica_marks import page, fit_plan
            if a.action=='mark':
                page(a.input, a.output)
            else:
                fit_plan(a.input, a.output, a.actor)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        cli.error(str(exc))


if __name__=='__main__':
    main()
