"""Measure a fitted take in world space. Frames use Direction.json's rate."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from direction import apply
from rig_profile import detect


def num(v):
    return round(float(v), 5)


def attack_path(start, end, phase, lift=0.):
    """Optional powered flight profile. Key the plant and arrival separately."""
    a, b = np.asarray(start, float), np.asarray(end, float)
    t = np.asarray(phase, float)
    if (a.shape != (3,) or b.shape != (3,) or not np.isfinite([a, b]).all()
            or not np.isfinite(t).all() or not math.isfinite(lift) or np.any((t < 0) | (t > 1))):
        raise ValueError('Use finite XYZ points, a lift in studs and phase in [0, 1]')
    # Leave the footprint hard. Preserve forward velocity for a follow-up hit.
    u = t + .48*t*(1.-t)
    return a + u[..., None]*(b-a) + (4.*lift*t*(1.-t))[..., None]*np.array([0., 1., 0.])


def samples(a, b, rate):
    return np.linspace(a, b, max(2, math.ceil(120*(b-a)/rate))+1)


def travel(frames, root, rate):
    delta = root[-1]-root[0]
    dist = np.linalg.norm(delta)
    if dist < 1e-6:
        raise ValueError('Select a dash with net travel')
    # First crossing avoids counting the recovery twice on an overshoot.
    projected = (root-root[0]) @ (delta/(dist*dist))
    edges = []
    for target in (.1, .9):
        i = np.flatnonzero(projected >= target)[0]
        edges.append(np.interp(target, projected[i-1:i+1], frames[i-1:i+1]))
    mid = (frames >= edges[0]) & (frames <= edges[1])
    return dict(studs=num(dist), seconds=num((frames[-1]-frames[0])/rate),
                coreFrames=[num(f) for f in edges], coreSeconds=num(np.diff(edges)[0]/rate),
                peakStudsPerSecond=num(max(np.linalg.norm(np.diff(root, axis=0), axis=1)
                                           *rate/np.diff(frames)))), mid


def support(matrices, sole, floor, epsilon):
    """Track the same sole point while the body rotates over a planted foot."""
    points = np.asarray(sole, float)
    if points.ndim != 2 or points.shape[1] != 3 or not len(points) or not np.isfinite(points).all():
        raise ValueError('Use measured sole vertices on both legs')
    world = matrices[:, :3, :3] @ points.T + matrices[:, :3, 3:4]
    height = world[:, 1, :]-floor
    low = height.min(axis=1)
    contact = np.abs(low) <= epsilon
    # Choose the point nearest the floor throughout the plant, never a fresh point per frame.
    anchor = int(np.abs(height).max(axis=0).argmin())
    xy = world[:, [0, 2], anchor]
    drift = max(np.linalg.norm(xy-xy[0], axis=1))
    return dict(groundFraction=num(contact.mean()), drift=num(drift), minHeight=num(low.min()),
                anchorHeightError=num(abs(height[:, anchor]).max())), contact


def dash(d, role, load, release, arrival, foot=None):
    if role not in d.cast or not 0 <= load < release < arrival <= d.end:
        raise ValueError('Supply a cast member and ordered load, release and arrival frames in the take')
    links = d.cast[role].links
    rig = detect(links)
    floor = d.doc.get('floor', 0.)
    height = links['Head']['bind'][1]
    if height <= 0:
        raise ValueError('Expected a positive rest height')
    epsilon = .03*height
    plant = samples(load, release, d.rate)
    flight = samples(release, arrival, d.rate)
    poses = [d.pose(role, f) for f in np.r_[plant, flight[1:]]]
    travel_poses = poses[len(plant)-1:]
    root = np.array([p['HumanoidRootPart'][:3, 3] for p in travel_poses])
    result, mid = travel(flight, root, d.rate)
    result.update(actor=role, rig=rig, frames=[load, release, arrival])
    feet, ground = {}, {}
    for side in ('Left', 'Right'):
        leg = side+('Foot' if rig == 'R15' else ' Leg')
        sole = links[leg].get('sole', [])
        matrices = np.array([p[leg] for p in poses])
        feet[side], _ = support(matrices[:len(plant)], sole, floor, epsilon)
        flight_stats, touched = support(matrices[len(plant)-1:], sole, floor, epsilon)
        feet[side]['flightMinHeight'] = flight_stats['minHeight']
        ground[side] = touched
        feet[side]['coreGroundFraction'] = num(touched[mid].mean()) if mid.any() else None
        if rig == 'R15' and mid.any():
            knee = side+'LowerLeg'
            ys = np.array([apply(w[knee], links[knee]['bind'][:3])[1]-floor for w in travel_poses])
            feet[side]['coreLowKneeFraction'] = num((ys[mid] < .18*height).mean())
    best = foot or min(feet, key=lambda s: (-feet[s]['groundFraction'], feet[s]['drift']))
    if best not in feet:
        raise ValueError('Foot must be Left or Right')
    next_hits = [c['frame'] for c in d.doc.get('contacts', []) if c['frame'] >= release
                 and c['from'].get('actor') == role and 'actor' in c['target']]
    delay = (min(next_hits)-arrival)/d.rate if next_hits else None
    notes = []
    if feet[best]['groundFraction'] < .75:
        notes.append('Inspect missing support before release')
    if feet[best]['drift'] > epsilon:
        notes.append('Check the planted sole for slip or toe roll')
    if any(min(s['minHeight'], s['flightMinHeight']) < -.04 for s in feet.values()):
        notes.append('Check the soles for floor penetration')
    if not mid.any():
        notes.append('Too few samples in the travel core')
    elif np.mean((ground['Left'] | ground['Right'])[mid]) > .25:
        notes.append('Check for a running cycle or dragging foot in flight')
    if any(s.get('coreLowKneeFraction', 0.) > .6 for s in feet.values()):
        notes.append('Knee stays low across the dash')
    if result['coreSeconds'] > .18:
        notes.append('Check prolonged transit for a near-instant dash')
    if delay is None or abs(delay) > .2:
        notes.append('Check the handoff to the next attack')
    result.update(support=best, feet=feet, followUpSeconds=None if delay is None else num(delay), review=notes)
    return result


def contact(d, cue, before, after):
    f = cue['frame']
    attack, receiver = cue['from'], cue['target']
    src, dst = attack['actor'], receiver['actor']
    actor = d.cast[dst]
    chest = 'UpperTorso' if 'UpperTorso' in actor.links else 'Torso'
    h = actor.links['Head']['bind'][1]
    def point(ref, u):
        name = ref['actor']
        return d.cast[name].point(d.pose(name, u), ref['joint'], ref.get('landmark', 'center'))
    def relative(u):
        return point(receiver, u)-point(attack, u)
    gap = np.linalg.norm(relative(f))
    notes = []
    result = dict(name=cue.get('name', str(f)), frame=f, attacker=src, receiver=dst,
                  landmarkGap=num(gap), review=notes)
    if 'tolerance' in cue and gap > cue['tolerance']:
        notes.append('Outside the authored contact tolerance')
    if f > before:
        closing = (np.linalg.norm(relative(before))-gap)*d.rate/(f-before)
        result['closingStudsPerSecond'] = num(closing)
        if closing < .5*h:
            notes.append('Check approach, held extension or intentional block')
    if after > f:
        ts = samples(f, after, d.rate)
        rotations = np.array([d.pose(dst, u)[chest][:3, :3] for u in ts])
        turns = np.arccos(np.clip((np.trace(rotations[0].T @ rotations, axis1=1, axis2=2)-1)/2, -1, 1))
        # Measure compression and release in the pair's frame, independent of shared flight.
        dv = np.array([relative(u) for u in ts])
        response = np.linalg.norm(dv-dv[0], axis=1)
        changed = np.flatnonzero((response > .01*h) | (turns > np.radians(3)))
        result.update(chestTurnDegrees=num(np.degrees(max(turns))), relativeTravel=num(max(response)),
                      changeSeconds=num((ts[changed[0]]-f)/d.rate) if len(changed) else None)
        if max(turns) < np.radians(5):
            notes.append('Inspect rigid reception, delayed recoil or intentional hold')
    if f == before or f == after:
        notes.append('Limited evidence at a take boundary')
    return result


def report(d):
    contacts = d.doc.get('contacts', [])
    events = sorted(set(c['frame'] for c in contacts))
    result = []
    for cue in contacts:
        if not all('actor' in cue[k] and 'joint' in cue[k] for k in ('from', 'target')):
            continue
        f = cue['frame']
        if not 0 <= f <= d.end:
            raise ValueError('Contact outside take')
        before = max([0., f-.09*d.rate]+[u for u in events if u < f])
        after = min([d.end, f+.12*d.rate]+[u for u in events if u > f])
        result.append(contact(d, cue, before, after))
    return dict(rate=d.rate, contacts=result, skippedNonActor=len(contacts)-len(result))


if __name__ == '__main__':
    from take import load
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--dash', nargs=4, metavar=('ACTOR', 'LOAD', 'RELEASE', 'ARRIVE'))
    p.add_argument('--foot', choices=['Left', 'Right'])
    args = p.parse_args()
    if args.foot and not args.dash:
        p.error('--foot requires --dash')
    take = load(args.folder)
    data = report(take)
    if args.dash:
        data['dash'] = dash(take, args.dash[0], *map(float, args.dash[1:]), foot=args.foot)
    print(json.dumps(data, indent=2, allow_nan=False))
