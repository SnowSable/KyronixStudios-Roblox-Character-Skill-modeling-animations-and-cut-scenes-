"""Offline native-frame annotation and transfer of reviewed observations to a pose fit."""
import base64
import io
import json
import os
from pathlib import Path
from replicate import read, save, label, closest, number, xy, sites, director_frame


def frames(plan, folder, side, width=None):
    from replica_media import timestamps, decode
    file = folder / plan[side]
    times = timestamps(file)
    offset = number(plan.get('offset', 0)) if side=='candidate' else 0
    indices = []
    for row in plan['samples']:
        if side=='source' and 'frame' in row:
            i = row.pop('frame')
            if type(i) is not int or not 0<=i<len(times) or 'time' in row:
                raise ValueError('Use one valid frame index or time per sample')
            row['time'] = float(times[i])
        else:
            i = closest(times, number(row['time'], 0)+offset)
        indices.append(i)
    if side=='source' and any(a>=b for a,b in zip(indices,indices[1:])):
        raise ValueError('Use increasing distinct native source frames')
    imgs = decode(file, sorted(set(indices)), plan.get(side+'Crop'), width=width)
    for row, i in zip(plan['samples'], indices):
        im = imgs[i]
        aspect = plan.setdefault('aspect', im.width/im.height)
        if abs(im.width/im.height/number(aspect,.01,100)-1)>.005:
            raise ValueError('Set matching panel crops before annotation')
        yield row, im, i, float(times[i])


def page(planfile, output):
    plan = read(planfile)
    rows = plan['samples']
    if not 1 <= len(rows) <= 48:
        raise ValueError('Choose 1 to 48 key instants per board')
    points = plan['points']
    if not points or len(set(points))!=len(points):
        raise ValueError('Choose distinct Actor.Landmark names')
    for p in points:
        label(p)
    sides = ['source']
    if plan.get('candidate') and not plan.get('take'):
        sides.append('candidate')
    images = {}
    for side in sides:
        images[side] = []
        for row, img, i, t in frames(plan, planfile.parent, side, width=960):
            for k in points:
                row.setdefault(side, {}).setdefault(k, None)
            buf = io.BytesIO()
            img.convert('RGB').save(buf, 'JPEG', quality=94)
            images[side].append([i, t, base64.b64encode(buf.getvalue()).decode('ascii')])
    payload = json.dumps([plan, images], allow_nan=False).replace('<', r'\u003c')
    with output.open('x', encoding='utf-8') as f:
        f.write(Path(__file__).with_name('replica_marks.html').read_text(encoding='utf-8').replace('/*DATA*/null',payload))


def fit_plan(planfile, output, actor):
    plan = read(planfile)
    folder = planfile.parent
    take = (folder / plan['take']).resolve()
    if plan.get('locked'):
        raise ValueError('Use the authored camera or recalibrate before fitting a locked pass')
    doc = read(take/'Direction.json')
    rig = doc['cast'][actor]
    links = read(take/actor/rig/'MotionBind.json')
    points = sites(links)
    rows = plan['samples']
    if not 1 <= len(rows) <= 48 or len({row['shot'] for row in rows}) != 1:
        raise ValueError('Fit 1 to 48 marked samples in one shot at a time')
    if abs(number(doc.get('aspect',16/9),.01,100)-plan['aspect'])>.003:
        raise ValueError('Match take and source aspect before fitting')
    offset = number(plan.get('offset', 0))
    fits = []
    shots = set()
    for row in rows:
        time = number(row['time']+offset,0,doc['end']/doc['rate']+1e-8)
        shots.add(sum(s['start']<=director_frame(time,doc['rate']) for s in doc['shots']))
        marks = []
        for k,p in row['source'].items():
            role, key = label(k)
            if role!=actor or p is None:
                continue
            if key not in points:
                raise ValueError(f'No measured site for {key} on {rig}')
            if min(xy(p))<0 or max(xy(p))>1:
                raise ValueError('Only fit visible reference points')
            marks.append(dict(**points[key], px=p))
        if not marks and not row.get('preserve'):
            raise ValueError('Mark the chosen actor or set preserve to keep this pose unchanged')
        if row.get('preserve'):
            marks = []
        settings = {k:row[k] for k in ('pin','adjust','release','travel','degrees','anchors','fixedFov') if k in row}
        fits.append(dict(time=time, marks=marks, **settings))
    if len(shots)>1:
        raise ValueError('Split at each candidate camera cut')
    output.mkdir(parents=True, exist_ok=False)
    size = None
    for fit, (_, img, i, _) in zip(fits, frames(plan, folder, 'source')):
        if size and size!=img.size:
            raise ValueError('Keep image dimensions fixed')
        size = img.size
        fit['image'] = f'Frame-{i:06}.png'
        img.save(output/fit['image'])
        for mark in fit['marks']:
            mark['px'] = (xy(mark['px'])*size).tolist()
    try:
        rel = os.path.relpath(take, output)
    except ValueError:
        rel = str(take)
    save(output/'Plan.json', dict(take=rel, actor=actor, size=size, frames=fits))

