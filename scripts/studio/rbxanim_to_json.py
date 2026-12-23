"""rbxanim (RBXMonkey, zlib JSON) -> compact clip JSON for studio/import_clip.lua (served to Studio over localhost,
so clips of any length import in one call instead of pasting Lua tables).
    python rbxanim_to_json.py out.json Name1=path1.rbxanim [Name2=...] [--loop Name] [--end Name] [--priority Action] [--dp 3]
--end Name: import_clip.lua names that clip's last Keyframe "End" (the stock Animate re-roll trigger, issue #23).
Per key: [t, Torso, Head, Right Arm, Left Arm, Right Leg, Left Leg], each [x, y, z, qx, qy, qz, qw] (--dp decimals,
default 3; the skill's exactness check wants 5; sign-continuous). Needs only numpy (scipy is used when present)."""
import json, sys, zlib
import numpy as np
try:
    from scipy.spatial.transform import Rotation as Rot
except ImportError:          # Blender's bundled Python may have no scipy
    Rot = None

PARTS = ["Torso", "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg"]


def mat_to_quat(m):
    """3x3 rotation matrix -> unit quaternion [x, y, z, w] (Shepperd's method; same convention as scipy as_quat)."""
    if Rot is not None:
        return Rot.from_matrix(m).as_quat()
    t = np.trace(m)
    if t > 0:
        s = 2.0 * np.sqrt(t + 1.0)
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = 2.0 * np.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2])
        q = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
    elif m[1, 1] > m[2, 2]:
        s = 2.0 * np.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2])
        q = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
    else:
        s = 2.0 * np.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1])
        q = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
    q = np.array(q)
    return q / np.linalg.norm(q)


def convert(path, dp=3):
    d = json.loads(zlib.decompress(open(path, 'rb').read())); prev = {}; out = []
    for k in d['kfs']:
        row = [round(k['t'], 4)]
        for p in PARTS:
            v = k['kf'].get(p, [[0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1]])[0]
            q = mat_to_quat(np.array(v[3:12], dtype=float).reshape(3, 3))
            if p in prev and q @ prev[p] < 0: q = -q
            prev[p] = q
            row.append([round(float(x), dp) for x in list(v[:3]) + list(q)])
        out.append(row)
    return out


if __name__ == '__main__':
    a = sys.argv[1:]; loop = set(); ends = set(); pri = 'Action'; clips = {}; dp = 3
    i = 1
    while i < len(a):
        if a[i] == '--loop': loop.add(a[i + 1]); i += 2
        elif a[i] == '--end': ends.add(a[i + 1]); i += 2
        elif a[i] == '--priority': pri = a[i + 1]; i += 2
        elif a[i] == '--dp': dp = int(a[i + 1]); i += 2
        else: n, p = a[i].split('=', 1); clips[n] = p; i += 1
    if (loop | ends) - set(clips):
        sys.exit(f"--loop/--end name a clip that isn't given: {sorted((loop | ends) - set(clips))}")
    data = {n: {'loop': n in loop, 'end': n in ends, 'priority': pri, 'keys': convert(p, dp)} for n, p in clips.items()}
    json.dump(data, open(a[0], 'w'), separators=(',', ':'))
    print({n: len(v['keys']) for n, v in data.items()})
