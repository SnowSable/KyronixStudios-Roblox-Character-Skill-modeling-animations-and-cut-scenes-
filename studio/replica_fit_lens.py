"""Calibrate a centered perspective lens from reviewed world and screen marks."""
import math
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from motion import T


def project(view, size, points, strict=True):
    """Project to pixel-edge coordinates. Camera forward is -Z."""
    m, fov = view
    q = (np.asarray(points) - m[:3, 3]) @ m[:3, :3]
    depth = -q[:, 2]
    if strict and np.any(depth <= .05):
        raise ValueError('A marked point is behind or too close to the lens')
    focal = size[1] / (2 * math.tan(math.radians(fov) / 2))
    return size * .5 + q[:, :2] * [focal, -focal] / np.maximum(depth, .05)[:, None]


def frame_params(view, distance=10.):
    """Return direction.camera arguments with a fixed, centered world target."""
    m, fov = view
    yaw, pitch, inv_roll = Rotation.from_matrix(m[:3, :3]).as_euler('YXZ', degrees=True)
    span = distance * 2 * math.tan(math.radians(fov) / 2)
    return dict(target=(m[:3, 3] - m[:3, 2] * distance).tolist(),
                camera=[float(yaw), float(pitch), float(-inv_roll), float(fov), span, .5, .5])


def seed(size, xyz, uv):
    # Homogeneous pinhole estimate. Scale both coordinate systems before SVD.
    origin = xyz.mean(axis=0)
    radius = np.linalg.norm(xyz - origin, axis=1).mean()
    x = np.c_[(xyz - origin) / radius, np.ones(len(xyz))]
    zero = np.zeros_like(x)
    u, v = ((uv - size / 2) * [1, -1] / size[1]).T
    a = np.vstack([np.c_[x, zero, -u[:, None]*x], np.c_[zero, x, -v[:, None]*x]])
    _, s, vt = np.linalg.svd(a, full_matrices=False)
    if s[-2] < s[0]*1e-6:
        raise ValueError('Unstable 3D anchor arrangement. Supply a blocked camera or spread marks.')
    p = vt[-1].reshape(3, 4)
    if np.linalg.det(p[:, :3]) > 0:
        p = -p
    scale = np.linalg.norm(p[:, :3], axis=1)
    focal = scale[:2].mean()/scale[2]
    orient = p[:, :3] / scale[:, None]
    orient[2] *= -1
    u, _, vt = np.linalg.svd(orient)
    m = T(*(origin - radius * np.linalg.solve(p[:, :3], p[:, 3])))
    m[:3, :3] = (u @ vt).T
    return m, np.clip(math.degrees(2 * math.atan(.5 / focal)), 2., 148.)


def observations(rows):
    pixels = np.array([r['px'] for r in rows], float)
    sigma = np.array([r.get('tolerance', 3.) for r in rows], float)
    if (pixels.shape != (len(rows), 2) or sigma.shape != (len(rows),)
            or not np.isfinite(pixels).all() or not np.isfinite(sigma).all() or min(sigma) <= 0):
        raise ValueError('Each visible mark needs finite px and positive tolerance')
    return pixels, sigma


def calibrate(size, anchors, prior=None, lock_fov=False):
    """Solve extrinsics and optionally vertical field of view. Holdouts never guide fitting."""
    if not anchors:
        if prior is None:
            raise ValueError('Provide a camera, a fitted take or world anchors')
        return prior, dict(source='prior', review=['Camera not calibrated on this frame'], anchors=[])
    xyz = np.array([r['world'] for r in anchors], float)
    uv, sigma = observations(anchors)
    use = np.array([not r.get('holdout') for r in anchors])
    if xyz.shape != (len(uv), 3) or not np.isfinite(xyz).all():
        raise ValueError('World anchors need three finite coordinates in studs')
    locked = bool(lock_fov)
    if locked and prior is None:
        raise ValueError('A fixed field of view needs a prior camera')
    required = 4 if locked else 6
    if len(np.unique(xyz[use], axis=0)) < required:
        raise ValueError(f'Need {required} distinct anchors, excluding holdouts')
    s = np.linalg.svd(xyz[use] - xyz[use].mean(0), compute_uv=False)
    if s[1] < s[0]*.01 or (not locked and s[2] < s[0]*.01):
        raise ValueError('Spread anchors horizontally, vertically and in depth. A flat stage needs a fixed lens and prior.')
    if np.linalg.svd(uv[use] - uv[use].mean(0), compute_uv=False)[-1] < .01 * min(size):
        raise ValueError('Screen anchors cluster on a line')
    base, angle = prior if prior is not None else seed(size, xyz[use], uv[use])
    project((base, angle), size, xyz[use])

    def view(z):
        m = T(*(base[:3, 3] + z[:3]))
        m[:3, :3] = base[:3, :3] @ Rotation.from_rotvec(z[3:6]).as_matrix()
        return m, angle if locked else math.degrees(z[6])

    def objective(z):
        diff = project(view(z), size, xyz[use], False) - uv[use]
        return (diff / sigma[use, None]).ravel()

    init = np.zeros(6 if locked else 7)
    low, high = np.full_like(init, -np.inf), np.full_like(init, np.inf)
    if not locked:
        low[6], high[6], init[6] = np.radians([1.001, 149.999, angle])
    result = least_squares(objective, init, bounds=(low, high), loss='soft_l1', x_scale='jac')
    fitted = view(result.x)
    predicted = project(fitted, size, xyz)
    delta = np.linalg.norm(predicted - uv, axis=1)
    scales = np.linalg.norm(result.jac, axis=0)
    condition = np.linalg.cond(result.jac / np.maximum(scales, 1e-12))
    if not result.success or not np.isfinite(condition) or condition > 1e5:
        raise ValueError('Unstable calibration. Recheck anchor depths, scale and camera prior.')
    notes = []
    if condition > 500 or result.active_mask.any():
        notes.append('Lens weakly constrained')
    if np.any(delta > sigma):
        notes.append('Check mismatched anchors before using the camera')
    if not (~use).any():
        notes.append('No independent camera check')
    rows = [dict(holdout=bool(not use[i]), px=uv[i].tolist(), projected=predicted[i].tolist(),
                 errorPx=float(err), tolerance=float(sigma[i])) for i, err in enumerate(delta)]
    return fitted, dict(source='calibrated', fixedFov=locked, condition=float(condition),
                        anchors=rows, review=notes)
