"""Refine a blocked R6/R15 pose or lens against reviewed reference landmarks."""
import argparse
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from build import save
from direction import apply, camera
from motion import I, T, cf, rig
from posing import landmark
from replica_fit_lens import calibrate, frame_params, observations, project
from rig_profile import profile, read_bind

ROOT = 'HumanoidRootPart'


def vector(value, n):
    a = np.asarray(value, float)
    if a.shape != (n,) or not np.isfinite(a).all():
        raise ValueError(f'Expected {n} finite coordinates')
    return a


def marker(link, mark):
    k = mark.get('landmark', 'center')
    if k in ('bind', 'pivot'):
        return vector(link['bind'][:3], 3)
    if k in ('sole', 'heel', 'toe') and 'sole' in link:
        return landmark(link['sole'], k)
    if k == 'point':
        return vector(mark['point'], 3)
    if k in ('palm', 'center') and k in link:
        return vector(link[k], 3)
    raise ValueError(f'Cannot measure {k} on {mark["joint"]}')


def local(links, world):
    return {n: np.linalg.inv(world[row['parent']]) @ world[n] for n, row in links.items()}


def apply_delta(links, base, path, delta):
    """Adjust around the actual bind pivots. Translation channels are opt-in."""
    W = {ROOT: T(*(path + delta[0, :3]))}
    for i, (n, link) in enumerate(links.items(), 1):
        p = np.asarray(link['bind'][:3])
        m = base[n].copy()
        m[:3, :3] = Rotation.from_rotvec(delta[i, :3]).as_matrix() @ base[n][:3, :3]
        m[:3, 3] = apply(base[n], p) - m[:3, :3] @ p + delta[i, 3:]
        W[n] = W[link['parent']] @ m
    return W


def hinge(n, links, base):
    # Continue the existing bend plane, with an anatomical fallback near extension.
    upper = links[n]['parent']
    arm = n.endswith('Arm')
    tip = n.replace('LowerArm', 'Hand').replace('LowerLeg', 'Foot')
    a, b, c = [np.asarray(links[j]['bind'][:3]) for j in (upper, n, tip)]
    u = (b-a) / np.linalg.norm(b-a)
    v = base[n][:3, :3] @ ((c-b) / np.linalg.norm(c-b))
    axis = np.cross(u, v)
    if np.linalg.norm(axis) < 1e-5:
        axis = np.cross(u, [0., 0., -1. if arm else 1.])
    return axis / np.linalg.norm(axis), math.acos(np.clip(np.dot(u, v), -1, 1))


def pose(size, view, links, seed, frame):
    rows = frame.get('marks', [])
    base = local(links, seed)
    path = seed[ROOT][:3, 3]
    zero = np.zeros((1+len(links), 6))
    if any(r.get('joint') not in links for r in rows):
        raise ValueError('Check joint names against MotionBind.json')
    if not rows:
        if 'release' in frame or 'adjust' in frame or 'travel' in frame:
            raise ValueError('Pose edits require visible landmarks')
        return zero, seed, dict(marks=[], review=['Unchanged pose'])
    uv, sigma = observations(rows)
    use = np.array([not r.get('holdout') for r in rows])
    targets = [(r['joint'], marker(links[r['joint']], r)) for r in rows]
    pins = set(frame.get('pin', []))
    release = set(frame.get('release', []))
    # A pivot has no lever arm about itself. Move the upstream segment instead.
    default = set()
    for r in rows:
        if r.get('holdout'):
            continue
        n = r['joint']
        if r.get('landmark') in ('pivot', 'bind'):
            n = links[n]['parent']
        while n != ROOT:
            default.add(n)
            if not n.endswith(('Hand','Foot','LowerLeg','LowerArm')):
                break
            n = links[n]['parent']
    adjustable = set(frame.get('adjust', default))
    if (pins | release | adjustable) - links.keys():
        raise ValueError('Unknown joint in fit controls')
    protected = set()
    for n in pins:
        while n != ROOT:
            protected.add(n)
            n = links[n]['parent']
    adjustable -= protected
    if release - adjustable or release - {'Right Arm', 'Left Arm', 'Left Leg', 'Right Leg'}:
        raise ValueError('Only unpinned, adjustable R6 shoulders or hips can release')
    limit = float(frame.get('degrees', 22.))
    travel = float(frame.get('travel', 0.))
    if not 0 < limit <= 60 or not 0 <= travel <= 1 or (pins and travel):
        raise ValueError('Use 0–60 degrees and at most one stud of unpinned travel')

    axes, bounds = [], []

    def add(i, k, axis, lower, upper):
        shape = zero.copy()
        shape[i, k:k+3] = axis
        axes.append(shape)
        bounds.append((lower, upper))

    # Divide box bounds by sqrt(3) for an absolute vector-length ceiling.
    if travel:
        for axis in np.eye(3):
            add(0, 0, axis, -travel/math.sqrt(3), travel/math.sqrt(3))
    max_angle = math.radians(limit)
    for i, n in enumerate(links, 1):
        if n not in adjustable:
            continue
        if n.endswith(('LowerArm', 'LowerLeg')):
            axis, flex = hinge(n, links, base)
            add(i, 0, axis, -min(max_angle, flex), max(0, min(max_angle, math.radians(156)-flex)))
        else:
            for axis in np.eye(3):
                add(i, 0, axis, -max_angle/math.sqrt(3), max_angle/math.sqrt(3))
        if n in release:
            for axis in np.eye(3):
                add(i, 3, axis, -.1, .1)

    def points(W):
        return np.array([apply(W[n], p) for n, p in targets])

    before = project(view, size, points(seed))
    notes = []
    delta = zero
    if axes and use.any():
        matrix = np.asarray(axes)
        low, high = np.array(bounds).T
        scale = np.maximum(abs(low), abs(high))

        def unpack(z):
            return np.tensordot(z, matrix, axes=1)

        def residual(z):
            W = apply_delta(links, base, path, unpack(z))
            error = (project(view, size, points(W), False) - uv) / sigma[:, None]
            return np.r_[error[use].ravel(), .5*z/scale]

        result = least_squares(residual, np.zeros(len(axes)), bounds=(low, high), max_nfev=100, ftol=None)
        delta = unpack(result.x)
        if not result.success or result.active_mask.any():
            notes.append('Correction reached a bound. Recheck starting pose and depth.')
        if np.linalg.matrix_rank(result.jac[:2*sum(use)], tol=1e-4) < len(axes):
            notes.append('Some pose axes depend on the blocked pose. Verify in another view.')
    elif not use.any():
        notes.append('Holdout only')
    else:
        notes.append('Locked pose')
    W = apply_delta(links, base, path, delta)
    xyz = points(W)
    projected = project(view, size, xyz)
    after = np.linalg.norm(projected-uv, axis=1)
    if np.any(after > sigma):
        notes.append('Marked landmarks outside tolerance')
    marks = [dict(joint=n, landmark=r.get('landmark','center'), holdout=bool(not use[i]),
                  px=uv[i].tolist(), beforePx=before[i].tolist(), projected=projected[i].tolist(),
                  world=xyz[i].tolist(), errorPx=float(after[i]), tolerance=float(sigma[i]))
             for i, ((n, _), r) in enumerate(zip(targets, rows))]
    return delta, W, dict(marks=marks, review=notes, travel=delta[0, :3].tolist(),
                          releases={n: delta[list(links).index(n)+1, 3:].tolist() for n in sorted(release)})


def overlay(path, size, image, record, links, W):
    if image:
        with Image.open(image) as source:
            if source.size != tuple(size):
                raise ValueError('Use the original reference resolution with matching marks')
            im = source.convert('RGB')
    else:
        im = Image.new('RGB', tuple(size), '#18202d')
    art = ImageDraw.Draw(im)
    width = max(1, round(min(size)/400))
    if W is not None:
        view = camera(np.array(record['target']), record['camera'], size[0]/size[1])
        for n, link in links.items():
            start = apply(W[n], link['bind'][:3])
            ends = [apply(W[j], row['bind'][:3]) for j,row in links.items() if row['parent']==n]
            if not ends:
                for goal in ('palm','sole','center'):
                    if goal in link:
                        ends = [apply(W[n], marker(link, dict(joint=n, landmark=goal)))]
                        break
            for end in ends:
                try:
                    a,b = project(view, size, [start,end])
                except ValueError:
                    continue
                art.line([tuple(a), tuple(b)], '#80baff', width)
    for row in record['calibration']['anchors'] + record['pose']['marks']:
        x,y = row['px']
        a,b = row['projected']
        r = 4*width
        art.line([(x,y), (a,b)], 'white', width)
        art.ellipse((x-r,y-r,x+r,y+r), outline='#ffa634' if not row['holdout'] else '#d49bff', width=width)
        art.ellipse((a-width*2,b-width*2,a+width*2,b+width*2), fill='#2ee9bd' if row['errorPx'] <= row['tolerance'] else '#ff4564')
    im.save(path)


def capture(links, kind, seed_at, times, deltas, source_times, events):
    """Apply corrections over the original interval, preserving dense samples and markers."""
    from take_slice import reconstruct
    from contact_review import between
    a,b = times[0], times[-1]
    retain = {k:float(v)-a for k,v in events.items() if a <= v <= b}
    samples = sorted(set(times + [float(t) for t in source_times if a<t<b
                                   and min(abs(t-z) for z in times) > 1e-7]))
    for t in (a+v for v in retain.values()):
        if min(abs(t-z) for z in samples)>1e-7:
            samples.append(t)
    poses, path = [], []
    for t in sorted(samples):
        j = min(len(times)-1, max(1, int(np.searchsorted(times,t))))
        u = (t-times[j-1])/(times[j]-times[j-1])
        delta = (1-u)*deltas[j-1] + u*deltas[j]
        seed = seed_at(t)
        W = apply_delta(links, local(links,seed), seed[ROOT][:3, 3], delta)
        poses.append([cf(m) for m in local(links, W).values()])
        path.append([float(t-a), *W[ROOT][:3, 3].tolist()])
    doc = dict(capture=dict(links=links, rig=kind, joints=list(links),
                            bind=[v['bind'] for v in links.values()], poses=poses, path=path),
               markers=retain, loop=False, performance=True, reference=dict(sourceSeconds=[a,b]))
    h = {n:[r['parent'],r['bind'][:3]] for n,r in links.items()}
    rows = reconstruct(doc, kind, h)
    feet = {n:np.asarray(r['sole']) for n,r in links.items() if 'sole' in r}
    minimum = min(float(np.min(between(rows, h, feet))),
                  min(float((v @ W[n][1,:3]).min()+W[n][1,3]+d[1]) for _,W,d,_ in rows for n,v in feet.items()))
    doc['reference']['minimumSoleY'] = minimum
    return doc


def run(plan, dest):
    plan, dest = Path(plan), Path(dest)
    doc = read_bind(plan)
    size = vector(doc['size'],2)
    if not np.all((size>=16)&(size<=16384)&(size==size.astype(int))) or np.prod(size)>40e6:
        raise ValueError('Invalid frame dimensions')
    size = size.astype(int)
    rows = doc['frames']
    times = [float(x['time']) for x in rows]
    if not times or not np.isfinite(times).all() or min(times)<0 or np.any(np.diff(times)<=1e-6):
        raise ValueError('Provide ordered non-negative times in seconds')
    d = actor = links = kind = None
    events = {}
    if 'take' in doc:
        from take import load
        from replicate import director_frame
        folder = plan.parent/doc['take']
        d = load(folder)
        if times[-1] > d.end/d.rate + 1e-7:
            raise ValueError('Marks extend beyond the take')
        if 'actor' in doc:
            name = doc['actor']
            actor = d.cast[name]
            links = actor.links
            events = read_bind(folder/name/d.doc['cast'][name]/(name+'.events.json'))['markers']
    if 'bind' in doc:
        if 'actor' in doc:
            raise ValueError('Choose an actor from a take or a neutral measured bind')
        links = read_bind(plan.parent/doc['bind'])
    if links is not None:
        kind = profile(links)['rig']
        links = {n:links[n] for n in rig(kind)}
    elif 'actor' in doc or any(row.get('marks') for row in rows):
        raise ValueError('Pose matching requires a bind or an actor on a take')

    def seed_at(t):
        return actor.sample(t) if actor else {n:I.copy() for n in [ROOT,*links]}

    report = dict(size=size.tolist(), actor=doc.get('actor'), rig=kind, frames=[],
                  review=['Single-view depth and roll are estimates. Verify support and contacts on the dressed export.'])
    deltas = []
    dest.mkdir(parents=True,exist_ok=False)
    for i,(t,row) in enumerate(zip(times, rows)):
        prior = None
        source = row if 'camera' in row else doc
        if 'camera' in source:
            prior = camera(vector(source['target'],3), vector(source['camera'],7), size[0]/size[1])
        elif d:
            if abs(size[0]/size[1]-d.aspect) > .003:
                raise ValueError('Supply matching aspect or mark an explicit camera for this crop')
            prior = d.at(director_frame(t,d.rate))[2]
        view, evidence = calibrate(size, row.get('anchors',[]), prior, row.get('fixedFov',False))
        record = dict(time=t, calibration=evidence, pose=dict(marks=[],review=[]), **frame_params(view))
        W = None
        if links:
            delta,W,record['pose'] = pose(size,view,links,seed_at(t),row)
            deltas.append(delta)
            record['local'] = {n:cf(m) for n,m in local(links,W).items()}
            record['path'] = W[ROOT][:3,3].tolist()
        report['frames'].append(record)
        overlay(dest/f'Overlay-{i:04d}.png', size, plan.parent/row['image'] if 'image' in row else None, record, links, W)
    if links and len(times)>1:
        clip = capture(links,kind,seed_at,times,deltas,actor.ts if actor else [],events)
        save(dest/'Fit.motion.json',clip)
        report['capture'] = dict(samples=len(clip['capture']['path']), **clip['reference'])
        if d and d.shot(director_frame(times[0],d.rate)) != d.shot(director_frame(times[-1],d.rate)):
            report['review'].append('Interval crosses a camera cut. Check correction interpolation in a fixed view.')
    save(dest/'Fit.json',report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    data = run(args.plan,args.output)
    print(len(data['frames']), 'frames,', data['rig'] or 'camera only', '- inspect Fit.json and overlays')
