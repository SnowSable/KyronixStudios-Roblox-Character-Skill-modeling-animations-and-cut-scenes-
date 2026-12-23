"""Fit physical anchors and protect approved character details. See references/replica-model.md."""
import argparse
import json
from pathlib import Path

import numpy as np


def calibrated(spec):
    """Top-left pixel coordinates, positive homogeneous depth in front."""
    if 'matrix' in spec:
        m = np.asarray(spec['matrix'], float)
        if m.shape != (3, 4) or not np.isfinite(m).all() or np.linalg.matrix_rank(m) != 3:
            raise ValueError('Expected a full-rank 3 by 4 projection')
        return m
    axes = np.array([spec['right'], spec['down']], float)
    origin = np.asarray(spec['origin'], float)
    scale = float(spec['scale'])
    if (axes.shape != (2, 3) or not np.allclose(axes @ axes.T, np.eye(2), atol=1e-5)
            or origin.shape != (2,) or not np.isfinite(origin).all() or not 0 < scale < np.inf):
        raise ValueError('Check view axes, origin and pixels per unit')
    return np.vstack((np.column_stack((scale * axes, origin)), [0, 0, 0, 1]))


def anchor(views, spec):
    """Estimate a point from fitting views only. Never silently fill missing depth."""
    fit = spec['fit']
    hold = spec.get('holdout', {})
    if not fit or fit.keys() & hold.keys():
        raise ValueError('Use separate fitting and test views')
    flags = []
    report = dict(flags=flags, heldViews=list(hold))
    observations = {}
    equations, values = [], []
    for key, mark in {**fit, **hold}.items():
        u, v, tol = map(float, mark)
        if tol <= 0 or not np.isfinite([u, v, tol]).all():
            raise ValueError('Need pixel coordinates and positive uncertainty')
        m = calibrated(views[key])
        observations[key] = (m, np.array([u, v]), tol)
        if key in fit:
            rows = (m[:2] - np.outer([u, v], m[2])) / tol
            equations.extend(rows[:, :3])
            values.extend(-rows[:, 3])
    A, b = np.array(equations), np.array(values)
    depth = np.ones(len(b))
    for _ in range(5):
        position, _, rank, sv = np.linalg.lstsq(A / depth[:, None], b / depth, rcond=None)
        if rank < 3 or sv[0] > 100 * sv[-1]:
            flags.append('ambiguous depth, mark a wider angle')
            return report
        world = np.r_[position, 1.]
        depth = np.repeat([observations[key][0][2] @ world for key in fit], 2)
        if np.min(depth) <= 1e-8:
            flags.append('point behind fitting camera')
            return report
    report.update(position=position.tolist(), condition=float(sv[0] / sv[-1]), views={})
    for key, (m, xy, tol) in observations.items():
        p = m @ world
        if p[2] <= 1e-8:
            flags.append(key + ' behind camera')
            continue
        offset = p[:2] / p[2] - xy
        distance = float(np.linalg.norm(offset))
        report['views'][key] = dict(errorPx=distance, offsetPx=offset.tolist(), tolerancePx=tol)
        if distance > tol:
            flags.append(key + ' outside tolerance')
    if not hold:
        flags.append('no independent view')
    return report


def texel_ratio(projection, xyz, uv, image_size, hit):
    """Singular values of the local screen-to-texture Jacobian at a visible hit."""
    xyz, uv = np.asarray(xyz, float), np.asarray(uv, float)
    image_size = np.asarray(image_size, float)
    if (xyz.shape != (3, 3) or uv.shape != (3, 2) or image_size.shape != (2,)
            or min(image_size) <= 0 or not np.isfinite(np.r_[xyz.ravel(), uv.ravel(), image_size]).all()):
        raise ValueError('Expected a triangle, its three UVs and a loaded image')
    m = np.asarray(projection, float)
    p = m @ np.r_[hit, 1.]
    if p[2] <= 1e-8:
        raise ValueError('Behind camera')
    tangent = m[:, :3] @ (xyz[1:] - xyz[0]).T
    projected = (tangent[:2] - np.outer(p[:2] / p[2], tangent[2])) / p[2]
    if np.linalg.cond(projected) > 1e8:
        raise ValueError('Degenerate projection')
    pixels = ((uv[1:] - uv[0]) * image_size).T
    strong, weak = np.linalg.svd(pixels @ np.linalg.inv(projected), compute_uv=False)
    return dict(weak=float(weak), strong=float(strong))


def crop(base, spec):
    from PIL import Image, ImageOps

    def read(key):
        with Image.open(base / spec[key]) as src:
            img = ImageOps.exif_transpose(src)
            x, y, u, v = spec.get('boxes', {}).get(key, spec.get('box', [0, 0, *img.size]))
            if not (0 <= x < u <= img.width and 0 <= y < v <= img.height
                    and all(type(c) is int for c in [x, y, u, v]) and min(u-x, v-y) >= 3):
                raise ValueError('Use integer pixel boxes within the image')
            tile = img.crop((x, y, u, v)).convert('RGBA')
            if tile.getchannel('A').getextrema() != (255, 255):
                raise ValueError('Composite the renders on the same background')
            return np.array(tile.convert('RGB'), np.float32)

    target, revision = read('reference'), read('revision')
    chosen = np.ones(target.shape[:2], bool)
    if 'mask' in spec:
        with Image.open(base / spec['mask']) as src:
            mask = np.array(src.convert('L')) >= 128
        if mask.shape != chosen.shape or not mask.any():
            raise ValueError('Expected a non-empty crop-sized mask')
        chosen = mask

    def measure(a, b):
        if a.shape != b.shape:
            raise ValueError('Register the views at equal pixel size first')
        gradients = np.gradient((a-b) @ [0.213, 0.715, 0.072])
        return dict(rgb=float(np.abs(a-b)[chosen].mean()),
                    edge=float(np.hypot(*gradients)[chosen].mean()))

    result = dict(flags=[], revision=measure(revision, target))
    if 'baseline' in spec:
        baseline = read('baseline')
        result['baseline'] = measure(baseline, target)
        result['drift'] = measure(revision, baseline)
        result['delta'] = {k: v - result['baseline'][k] for k, v in result['revision'].items()}
    limits = spec.get('limits', {})
    if not limits:
        result['flags'].append('no crop limits')
    for key, threshold in limits.items():
        metric, axis = key.split('.')
        if metric not in ('delta', 'revision', 'drift') or axis not in ('rgb', 'edge') or metric not in result:
            raise ValueError('Unknown or unavailable limit ' + key)
        if not 0 <= threshold < np.inf:
            raise ValueError('Check crop limit')
        if result[metric][axis] > threshold:
            result['flags'].append(key)
    return result


def evaluate(plan, base):
    anchors = {k: anchor(plan['views'], value) for k, value in plan.get('anchors', {}).items()}
    crops = {k: crop(base, value) for k, value in plan.get('crops', {}).items()}
    if not anchors and not crops:
        raise ValueError('Include physical anchors or matched crops')
    flags = [name + ' / ' + flag for group in [anchors, crops]
             for name, entry in group.items() for flag in entry['flags']]
    return dict(anchors=anchors, crops=crops, flags=flags, manualReview=True)


def cli(run):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding='utf-8-sig'))
    report = run(plan, args.plan.parent)
    content = json.dumps(report, allow_nan=False, indent=2)
    with args.output.open('x', encoding='utf-8') as stream:
        stream.write(content + '\n')
    print('Model review:', len(report['flags']), 'flags. Inspect matched views.')


if __name__ == '__main__':
    cli(evaluate)
