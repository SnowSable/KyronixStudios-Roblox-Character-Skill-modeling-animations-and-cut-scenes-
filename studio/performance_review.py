"""Review evaluated R6/R15 partner motion, choreography, camera cuts and authored cues."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from direction import apply, screen
from impact_review import num, samples, support
from rig_profile import detect


def _runs(mask):
    return np.flatnonzero(np.diff(np.r_[0, np.asarray(mask, int), 0])).reshape(-1, 2)


def _angle(r):
    return np.degrees(np.arccos(np.clip((np.trace(r, axis1=-2, axis2=-1) - 1) / 2, -1, 1)))


def _turns(r):
    return _angle(r[0].T @ r)


def _frame(d, f):
    if not 0 <= f <= d.end:
        raise ValueError(f'Frame {f} outside the take')
    return f


def _span(d, w):
    a, b = (_frame(d, w[k]) for k in ('start', 'end'))
    if a >= b:
        raise ValueError('Use a positive interval')
    return a, b


def _allowed(d, actor, f, kinds):
    return any(w['actor'] == actor and w['kind'] in kinds and w['start'] <= f <= w['end']
               for w in d.doc.get('performance', {}).get('allow', []))


class _Body:
    def __init__(self, d, name, t):
        self.d, self.name, self.t = d, name, t
        self.links = links = d.cast[name].links
        self.rig = detect(links)
        self.h = links['Head']['bind'][1]
        if self.h <= 0:
            raise ValueError('Use upright rest poses with positive neck heights')
        self.chest = 'Torso' if self.rig == 'R6' else 'UpperTorso'
        self.base = 'HumanoidRootPart' if self.rig == 'R6' else 'LowerTorso'
        self.floor = float(d.doc.get('floor', 0.))
        self.soles = {}
        for side in ('Right', 'Left'):
            bone = side + ('Foot' if self.rig == 'R15' else ' Leg')
            sole = np.asarray(links[bone].get('sole', []), float)
            if sole.ndim != 2 or sole.shape[1] != 3 or not len(sole) or not np.isfinite(sole).all():
                raise ValueError('Fit measured sole points for ' + name + ' ' + bone)
            self.soles[side] = (bone, sole)
        # Retain just the fields needed across the take. Re-evaluate exact contacts separately.
        roots, heads, faces, chests, feet = [], [], [], [], []
        for f in t:
            w = self.pose(f)
            roots.append(w['HumanoidRootPart'][:3, 3].copy())
            heads.append(self.point(w, 'Head'))
            faces.append(-w['Head'][:3, 2].copy())
            chests.append(self.point(w, self.chest))
            feet.append(self.low(w))
        self.root, self.head, self.face, self.torso, self.lowest = map(
            np.asarray, (roots, heads, faces, chests, feet))

    def pose(self, f):
        return self.d.pose(self.name, f)

    def point(self, w, joint, key='center'):
        link = self.links[joint]
        pt = link['bind'][:3] if key == 'center' and key not in link else link[key]
        return apply(w[joint], pt)

    def low(self, w, side=None):
        pairs = [self.soles[side]] if side else self.soles.values()
        return min((sole @ w[bone][1, :3]).min() + w[bone][1, 3] for bone, sole in pairs) - self.floor

    def motion(self, events):
        d, t, h = self.d, self.t, self.h
        # Compare incoming and outgoing travel over ~100 ms. Reject small weight shifts.
        step = int(round(.10 * d.rate / (t[1]-t[0])))
        reversals, holds = [], []
        if step and len(t) > 2 * step:
            delta = np.diff(self.root[:, [0, 2]], axis=0)
            dist = self.root[step:, [0, 2]] - self.root[:-step, [0, 2]]
            a, b = dist[:-step], dist[step:]
            mag = np.linalg.norm(dist, axis=1)
            cosine = (a * b).sum(axis=1) / np.maximum(mag[:-step] * mag[step:], 1e-12)
            amplitude = np.minimum(mag[:-step], mag[step:])
            for i, j in _runs((cosine < -.80) & (amplitude > .52*h)):
                k = i + np.argmax(amplitude[i:j])
                f = t[k + step]
                if _allowed(d, self.name, f, ('pivot', 'reversal', 'skid')):
                    continue
                on_beat = any(abs(e['frame']-f) <= .07*d.rate and self.name in
                              (e['actor'], e['target']) for e in events)
                slip = np.max(np.linalg.norm(delta[k:k+2*step], axis=1))
                reversals.append(dict(frame=num(f), inStuds=num(mag[k]), outStuds=num(mag[k+step]),
                                      nearEvent=on_beat, peakStep=num(slip)))
        air = self.lowest > h*.18
        slow = np.abs(np.diff(self.root[:, 1]) / np.diff(t) * d.rate) < .16*h
        for i, j in _runs(air[:-1] & air[1:] & slow):
            if t[j]-t[i] >= .16*d.rate and not _allowed(d, self.name, t[(i+j)//2], ('hover',)):
                holds.append([num(t[i]), num(t[j])])
        return dict(rig=self.rig, neckHeight=num(h), reversals=reversals, flatAirRootSpans=holds)

    def plant(self, row):
        a, b = _span(self.d, row)
        bone, sole = self.soles[row['foot']]
        t = samples(a, b, self.d.rate)
        m = np.array([self.pose(f)[bone] for f in t])
        eps = .03*self.h
        stats, _ = support(m, sole, self.floor, eps)
        # Continue following the release point for as long as the boot stays low.
        u = samples(b, min(self.d.end, b+.1*self.d.rate), self.d.rate)
        tip = sole[(sole @ m[-1, 1, :3]).argmin()]
        streak = []
        for f in u:
            w = self.pose(f)
            if self.low(w, row['foot']) > eps:
                break
            streak.append(apply(w[bone], tip)[[0, 2]])
        shift = max((np.linalg.norm(p-streak[0]) for p in streak), default=0.)
        prompts = []
        if stats['groundFraction'] < .75:
            prompts.append('missing support')
        if stats['drift'] > eps and row.get('kind') not in ('skid', 'roll'):
            prompts.append('plant drift')
        if shift > .30*self.h and not _allowed(self.d, self.name, b, ('skid', 'pivot', 'roll')):
            prompts.append('low boot slides after release')
        return dict(**stats, actor=self.name, foot=row['foot'], span=[a, b],
                    releaseDrift=num(shift), review=prompts)

    def ground_event(self, row):
        f = _frame(self.d, row['frame'])
        side = row.get('foot')
        frames = {k: _frame(self.d, row[k]) for k in ('audio', 'fx') if row.get(k) is not None}
        low = {k: num(self.low(self.pose(t), side)) for k, t in dict(contact=f, **frames).items()}
        prompts = [k+' off floor' for k, y in low.items() if abs(y) > .035*self.h]
        for k, t in frames.items():
            if abs(t-f) > .035*self.d.rate:
                prompts.append(k+' mistimed')
        return dict(actor=self.name, frame=f, foot=side, kind=row.get('kind', 'ground'),
                    channels=frames, soleHeight=low, review=prompts)


def _window(d, bodies, w):
    a, b = _span(d, w)
    x = bodies[w['watch']]
    y = bodies[w['target']]
    sel = (x.t >= a) & (x.t <= b)
    t = x.t[sel]
    if len(t) < 2:
        raise ValueError('Use at least two samples in a performance window')
    gap = (y.root[sel] - x.root[sel])[:, [0, 2]]
    axis = np.asarray(w.get('axis', gap[np.linalg.norm(gap, axis=1).argmax()]), float)
    if axis.shape != (2,) or not np.isfinite(axis).all():
        raise ValueError('Use a finite XZ axis')
    scale = np.linalg.norm(axis)
    if scale == 0 and 'axis' in w:
        raise ValueError('Choose a nonzero XZ axis')
    spacing = gap @ (axis / max(scale, 1e-10))
    order = np.flatnonzero(abs(spacing) > .035*min(x.h, y.h))
    cuts = np.flatnonzero(np.diff(np.sign(spacing[order])))
    swaps = [num(t[order[k+1]]) for k in cuts]
    toward = y.torso[sel]-x.head[sel]
    gaze = np.sum(x.face[sel]*toward, axis=1) / np.maximum(1e-9, np.linalg.norm(toward, axis=1))
    away = [[num(t[i]), num(t[j-1])] for i, j in _runs(gaze < .15) if t[j-1]-t[i] >= .14*d.rate]
    prompts = []
    if len(swaps) != w.get('swaps', len(swaps)):
        prompts.append('unexpected number of side changes')
    if 'swaps' not in w and any(np.diff(swaps) < .55*d.rate):
        prompts.append('rapid double crossing')
    if away and w.get('track', True):
        prompts.append('check head direction')
    return dict(label=w.get('label', ''), span=[a, b], actor=x.name, target=y.name,
                crossings=swaps, headAway=away, review=prompts)


def _events(d, bodies, spec):
    events = []
    for cue in d.doc.get('contacts', []):
        src, dst = cue['from'], cue['target']
        if not all('actor' in ref and 'joint' in ref for ref in (src, dst)):
            continue
        joint = dst['joint']
        kind = 'head' if joint == 'Head' else ('guard' if joint.endswith(('Hand', 'Arm')) else 'body')
        events.append(dict(frame=cue['frame'], actor=src['actor'], target=dst['actor'],
                           joint=src['joint'], targetJoint=joint, kind=cue.get('kind', kind),
                           landmark=src.get('landmark','center'), targetLandmark=dst.get('landmark','center'),
                           marked=True, impact=cue.get('impact', cue.get('kind') not in ('miss','dodge','feint')),
                           impactSound=cue.get('impactSound', False)))
    for row in spec.get('events', []):
        matches = [event for event in events if event['frame'] == row['frame']
                   and event['actor'] == row['actor']
                   and all(k not in row or row[k] == event[k] for k in ('joint', 'target'))]
        if len(matches) > 1:
            raise ValueError('Disambiguate simultaneous beats by target and joint')
        if matches:
            matches[0].update(row)
        else:
            events.append(dict(row, marked=False))
    for e in events:
        _frame(d, e['frame'])
        src, dst = bodies[e['actor']], bodies[e['target']]
        e.setdefault('kind', 'body')
        e.setdefault('joint', 'RightHand' if src.rig == 'R15' else 'Right Arm')
        e.setdefault('targetJoint', 'Head' if e['kind'] == 'head' else dst.chest)
    return sorted(events, key=lambda item:item['frame'])


def _cut(d, f, midpoint, fps):
    """Keep the contact pose fixed and compare lenses on either side of a cut."""
    if not getattr(d, 'shots', []):
        return None
    frame = d.rate/fps
    for i, (s, _, _) in enumerate(d.shots[1:], 1):
        if abs(s['start'] - f) > frame + 1e-7:
            continue
        before = max(0., s['start']-frame)
        def xy(t, shot):
            with np.errstate(divide='ignore', invalid='ignore'):
                x, y, z = screen(d.at(t, shot=shot)[2], [midpoint(t)], d.aspect)[0]
            return [num(x), num(y)] if z > 1e-6 else None
        p, q, held = xy(before, i-1), xy(s['start'], i), xy(s['start'], i-1)
        visible = all(pt and min(pt) >= 0 and max(pt) <= 1 for pt in (p, q))
        delta = num(np.max(np.abs(np.subtract(q, held)))) if held and q else None
        return dict(frame=s['start'], before=p, after=q, held=held, inFrame=visible,
                    lensShift=delta)
    return None


def _reaction(d, bodies, e, next_frame, fps):
    a, b = bodies[e['actor']], bodies[e['target']]
    f, kind = e['frame'], e['kind']
    def position(t):
        return (a.point(a.pose(t), e['joint'], e.get('landmark', 'center')),
                b.point(b.pose(t), e['targetJoint'], e.get('targetLandmark', 'center')))
    pts = position(f)
    gap = np.linalg.norm(pts[1]-pts[0])
    cut = _cut(d, f, lambda t: np.mean(position(t), axis=0), fps)
    notes = []
    if cut and not cut['inFrame']:
        notes.append('contact outside frame at cut')
    elif cut and cut['lensShift'] is not None and cut['lensShift'] > .18:
        notes.append('contact jumps with lens')
    w, v = a.pose(f), b.pose(f)
    delta = v['HumanoidRootPart'][:3, 3] - w['HumanoidRootPart'][:3, 3]
    air = a.low(w) > .06*a.h and b.low(v) > .06*b.h
    data = dict(frame=f, actor=a.name, target=b.name, kind=kind, joint=e['joint'],
                targetJoint=e['targetJoint'], marked=e['marked'], gap=num(gap),
                airborne=bool(air), xzSpacing=num(np.linalg.norm(delta[[0,2]])), cut=cut, review=notes)
    if kind in ('miss', 'dodge', 'feint'):
        if e.get('impact') or e.get('impactSound'):
            notes.append('miss has an impact cue')
        span = samples(max(0, f-.06*d.rate), min(d.end, f+.06*d.rate), d.rate)
        data['minGap'] = num(min(np.linalg.norm(np.subtract(*position(t))) for t in span))
        if data['minGap'] < e.get('clearance', .11*min(a.h,b.h)):
            notes.append('verify miss clearance on dressed actor')
        return data
    if d.end <= f:
        notes.append('no recovery frames')
        return data
    # Isolate the receiver. Shared translation cancels in relative joints. At a strike,
    # compare forward travel with extrapolated incoming velocity, never with the fist.
    end = min(f+.12*d.rate, next_frame, d.end)
    ts = samples(f, end, d.rate)
    wb = [b.pose(t) for t in ts]
    def orientation(joint, parent=None):
        values = np.array([m[joint][:3, :3] for m in wb])
        if parent:
            values = np.array([m[parent][:3, :3].T for m in wb]) @ values
        return _turns(values)
    chest = orientation(b.chest)
    hinge = orientation(b.chest, b.base)
    neck = orientation('Head', b.chest)
    root = np.array([m['HumanoidRootPart'][:3, 3] for m in wb])
    start = max(0., f-.05*d.rate)
    normal = np.asarray(e.get('force', delta), float)
    if normal.shape != (3,) or not np.isfinite(normal).all():
        raise ValueError('Use a finite XYZ force direction')
    normal = normal/max(np.linalg.norm(normal), 1e-9)
    def push(actor, trajectory):
        base = trajectory[0]
        velocity = (base-actor.pose(start)['HumanoidRootPart'][:3,3])/max(f-start,1e-9)
        return (trajectory-base-np.outer(ts-f, velocity)) @ normal
    outgoing = push(b, root)
    # Check for a rigid translation, and for a puncher bouncing off an inert body.
    turn = np.maximum.reduce([chest, hinge, neck])
    changed = np.flatnonzero(turn > 3)
    chest_change = np.flatnonzero(chest > 3)
    head_change = np.flatnonzero(orientation('Head') > 3)
    if len(chest_change) and len(head_change):
        data['headDelayMs'] = num((ts[head_change[0]]-ts[chest_change[0]])*1000/d.rate)
    data.update(chestDegrees=num(max(chest)), waistDegrees=num(max(hinge)), neckDegrees=num(max(neck)),
                firstTurnMs=num((ts[changed[0]]-f)*1000/d.rate) if len(changed) else None,
                forwardChange=num(max(outgoing)), backwardChange=num(-min(outgoing)))
    if kind in ('body', 'head', 'launch', 'blast'):
        if max(turn) < 5:
            notes.append('rigid launch' if max(outgoing) > .08*b.h else 'inert receiver')
        if -min(outgoing) > max(.15*b.h, max(outgoing)*1.6):
            notes.append('check recoil against force')
        retreat = (np.array([a.pose(t)['HumanoidRootPart'][:3,3] for t in ts]) - w['HumanoidRootPart'][:3,3]) @ normal
        if -min(retreat) > .33*a.h and max(outgoing) < .08*b.h and max(turn) < 8:
            notes.append('striker rebounds from stationary target')
    return data


def _rhythm(events, hits, rate):
    tells = defaultdict(list)
    repeated = []
    for i, e in enumerate(events):
        if e.get('tell'):
            tells[e['actor'], e['target'], e['tell']].append((e['frame'], e.get('result',e['kind'])))
        seq = hits[i:i+4]
        if len(seq) < 4 or len({frozenset((s['actor'],s['target'])) for s in seq}) > 1:
            continue
        dt = np.diff([s['frame'] for s in seq])/rate
        ranges = [s['xzSpacing'] for s in seq]
        if (0 < min(dt) and max(dt) <= .40 and np.ptp(dt) <= .035 and
                np.ptp(ranges) < .12*np.mean(ranges) and len({s['kind'] for s in seq}) == 1 and
                len({s['joint'].endswith(('Foot', 'Leg')) for s in seq}) == 1):
            repeated.append(dict(frames=[s['frame'] for s in seq], meanSeconds=num(dt.mean()),
                            meanSpacing=num(np.mean(ranges)), airborne=all(s['airborne'] for s in seq)))
    patterns = [dict(actor=a, target=b, tell=t, frames=[f for f,_ in seq], results=[r for _,r in seq],
                     varied=len({r for _,r in seq})>1) for (a,b,t),seq in tells.items()]
    return repeated, patterns


def report(d, fps=60):
    """Measure the evaluated Director. Use the render rate only for frame-to-frame cut tests."""
    if not 0 < fps <= 480 or d.end <= 0:
        raise ValueError('Supply a positive duration and display rate up to 480')
    spec = d.doc.get('performance', {})
    for allowed in spec.get('allow', []):
        _span(d, allowed)
        if allowed['actor'] not in d.cast:
            raise ValueError('Unknown actor in performance.allow')
    t = samples(0, d.end, d.rate)
    bodies = {name:_Body(d, name, t) for name in d.cast}
    events = _events(d, bodies, spec)
    times = sorted({e['frame'] for e in events})
    after = dict(zip(times, times[1:]+[d.end]))
    hits = [_reaction(d, bodies, e, after[e['frame']], fps) for e in events]
    repeated, patterns = _rhythm(events, hits, d.rate)
    windows = spec.get('windows')
    if windows is None and len(bodies)==2:
        x,y = bodies
        windows = [dict(watch=x,target=y,start=0,end=d.end,track=False)]
    floor = spec.get('floor')
    if floor is None:
        overdrive = (d.doc.get('treatment') or {}).get('overdrive')
        dust = overdrive.get('dust', []) if isinstance(overdrive, dict) else []
        floor = [dict(frame=f, actor=name, fx=f, kind='dust')
                 for f,name in dust]
    return dict(rate=d.rate, fps=fps, end=d.end, actors={k:b.motion(events) for k,b in bodies.items()},
                windows=[_window(d, bodies, w) for w in windows or []],
                plants=[bodies[p['actor']].plant(p) for p in spec.get('plants',[])],
                floor=[bodies[r['actor']].ground_event(r) for r in floor],
                events=hits, repeated=repeated, tells=patterns)


if __name__ == '__main__':
    from take import load
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('take', type=Path)
    cli.add_argument('--fps', type=float, default=60)
    args = cli.parse_args()
    try:
        print(json.dumps(report(load(args.take), args.fps), indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        cli.error(str(exc))
