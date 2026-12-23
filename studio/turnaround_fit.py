"""Measure a reviewed turnaround in Blender rest space and check matching export views.

python studio/turnaround_fit.py Turnaround.json FitBrief.json --height 6.2
python studio/turnaround_fit.py Turnaround.json Checked.json --height 6.2 --renders Reopened.json

Reopened.json uses the same views, image, box and optional landmarks as the sheet.
Use transparent panels or set background to [R,G,B] and contrast (default 32).
"""
import argparse
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from replica_model import anchor


def upright(path):
    with Image.open(path) as raw:
        return ImageOps.exif_transpose(raw)


def panel(folder, view, image_at):
    """Read a single foreground mask. Never guess an arbitrary illustrated background."""
    image = image_at(folder / view['image'])
    box = view['box']
    x, y, r, b = box
    if not (all(type(n) is int for n in box) and 0 <= x < r <= image.width
            and 0 <= y < b <= image.height):
        raise ValueError('Expected a panel inside the upright image')
    pix = np.asarray(image.crop(box).convert('RGBA'))
    points = {}
    for name, pt in view.get('landmarks', {}).items():
        u, v = pt
        if not (x <= u <= r and y <= v <= b):
            raise ValueError('Landmark outside panel: '+name)
        points[name] = np.array([u-x, v-y], float)
    if np.min(pix[:,:,3]) < 128:
        fg = pix[:,:,3] >= 128
    elif 'background' in view:
        bg = np.asarray(view['background'], float)
        threshold = view.get('contrast', 32)
        if bg.shape != (3,) or not np.all((bg >= 0) & (bg <= 255)) or not 0 <= threshold < 255:
            raise ValueError('Expected RGB background and contrast from 0 to 254')
        fg = np.abs(pix[:,:,:3] - bg).max(axis=2) > threshold
    else:
        fg = None
    h = None
    if 'floor' in points and 'crown' in points:
        h = float(points['floor'][1]-points['crown'][1])
        if h <= 1:
            raise ValueError('Place the floor below the crown on the upright view')
    return points, h, fg


def overlap(a, b):
    """Silhouette IoU in a shared floor or panel frame. No per-part recentering."""
    ma, ha, ref = a
    mb, hb, trial = b
    masked = ref is not None and trial is not None
    if ha and hb:
        unit, offset = hb/ha, mb['floor'] - ma['floor'] * (hb/ha)
        registration = 'floor and crown height'
    elif masked:
        unit = trial.shape[0]/ref.shape[0]
        if abs(unit*ref.shape[1]-trial.shape[1]) > 1:
            return {'review': 'Match the panel framing or mark floor and crown'}
        offset = np.zeros(2)
        registration = 'matching panel bounds'
    else:
        return {'review': 'Supply masks or a flat background color for both panels'}
    result = dict(registration=registration)
    shared = set(ma)&set(mb)
    if shared:
        result['errorPx'] = {k:round(float(np.linalg.norm(ma[k]*unit+offset-mb[k])), 3)
                             for k in sorted(shared)}
    if not masked:
        return dict(result,review='Supply masks or a flat background color for silhouette comparison')
    if not (ref.any() and trial.any()) or ref.all() or trial.all():
        return dict(result,review='Empty or solid panel. Check the matte')
    # Account for trial pixels outside the reference crop as well.
    def indices(n, m, shift):
        q = np.floor((np.arange(n)+.5)*unit + shift).astype(int)
        keep = np.flatnonzero((q>=0)&(q<m))
        return keep, q[keep]
    x,u = indices(ref.shape[1],trial.shape[1],offset[0])
    y,v = indices(ref.shape[0],trial.shape[0],offset[1])
    inside = ref[np.ix_(y,x)] & trial[np.ix_(v,u)]
    common = min(float(inside.sum()), float(trial.sum())/unit**2)
    union = float(ref.sum()) + float(trial.sum())/unit**2 - common
    result['silhouetteIoU'] = round(common/union, 5)
    return result


def measure(doc, folder, height=1., renders=None):
    if not math.isfinite(height) or height <= 0:
        raise ValueError('Use a positive crown-to-floor height')
    data = doc['views']
    checks = json.loads(renders.read_text(encoding='utf-8-sig'))['views'] if renders else {}
    if set(checks)-set(data):
        raise ValueError('Unknown reopened view')
    cameras, marks, views, flags = {}, {}, {}, []
    image_at = lru_cache(maxsize=2)(upright)
    for name, view in data.items():
        pts, h, mask = source = panel(folder, view, image_at)
        row = views[name] = dict(image=view['image'], box=view['box'], yaw=view['yaw'])
        if mask is not None and (not mask.any() or mask[0].any() or mask[-1].any()
                                 or mask[:,0].any() or mask[:,-1].any()):
            flags.append(name+': inspect crop, background and silhouette clipping')
        if renders:
            if name not in checks:
                flags.append(name+': missing reopened view')
            else:
                test = checks[name]
                if test.get('yaw',view['yaw']) != view['yaw']:
                    raise ValueError('Match the reviewed yaw for '+name)
                row['reopened'] = overlap(source, panel(renders.parent, test, image_at))
                if 'review' in row['reopened']:
                    flags.append(name+': '+row['reopened']['review'])
        if h is None or view['yaw'] is None:
            continue
        angle = math.radians(view['yaw'])
        cameras[name] = dict(origin=pts['floor'].tolist(), scale=h/height,
                             right=[math.cos(angle),-math.sin(angle),0], down=[0,0,-1])
        row['panelCamera'] = cameras[name]
        row['heightPx'] = h
        row['levels'] = {k:float((pts['floor'][1]-p[1])/h) for k,p in pts.items()}
        if mask is not None:
            # Projected outer span includes hair, outfit and separated arms.
            spans = {}
            for k in ('chin', 'shoulders', 'waist', 'knees'):
                if k in pts:
                    y = min(int(pts[k][1]), len(mask)-1)
                    xs = np.flatnonzero(mask[y])
                    if xs.size:
                        spans[k] = round(float(xs[-1]-xs[0]+1)/h, 5)
            row['outerSpans'] = spans
        for k,p in pts.items():
            if k not in ('crown','floor','waist','shoulders','chin','shoulderR','shoulderL','headL','headR','knees'):
                marks.setdefault(k,{})[name] = [*p.tolist(), max(2., h*.012)]
        if name == 'front':
            front = pts
    levels = views['front']['levels']
    body = dict(headWithHair=1-levels['chin'], shoulderToWaist=levels['shoulders']-levels['waist'],
                waistToFloor=levels['waist'])
    if min(body.values()) <= 0:
        raise ValueError('Check the front crown, chin, shoulders, waist and floor')
    for key, label in [('shoulder','shoulderSpan'), ('head','headWidth')]:
        if key+'L' in front and key+'R' in front:
            body[label] = abs(float(front[key+'L'][0]-front[key+'R'][0])) / views['front']['heightPx']
    for name, v in views.items():
        for k in ('chin','shoulders','waist'):
            if k in v.get('levels',{}) and abs(v['levels'][k]-levels[k]) > .035:
                flags.append(name+': check '+k+' height against front')
    anchors = {}
    for k, observations in marks.items():
        active = {n:p for n,p in observations.items() if n in ('front','right','left','back')}
        if len(active) < 2:
            continue
        other = {n:p for n,p in observations.items() if n not in active}
        item = anchor(cameras, dict(fit=active, holdout=other))
        anchors[k] = item
        flags.extend(k+': '+issue for issue in item['flags'])
    return dict(rig=doc['rig'], height=height, basis='Blender Z up, -Y forward, floor origin',
                proportions=body, dimensions={k:v*height for k,v in body.items()},
                views=views, anchors=anchors, review=flags, manualReview=True,
                scope='Provisional generated-sheet measurements. Verify against the original. '
                      'Diagonal checks test consistency only. Silhouette overlap measures area only.')


def brief(path, height=1., renders=None):
    from turnaround import validate
    path = Path(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    result = measure(validate(path), path.parent, height, Path(renders) if renders else None)
    result['manifestSha256'] = digest
    return result


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('manifest', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--height', type=float, default=1.)
    cli.add_argument('--renders', type=Path)
    args = cli.parse_args()
    data = brief(args.manifest, args.height, args.renders)
    content = json.dumps(data, indent=2, allow_nan=False)
    with args.output.open('x',encoding='utf-8') as out:
        out.write(content+'\n')
    print(len(data['anchors']), 'anchor estimates,',len(data['review']), 'flags. Inspect the views.')

