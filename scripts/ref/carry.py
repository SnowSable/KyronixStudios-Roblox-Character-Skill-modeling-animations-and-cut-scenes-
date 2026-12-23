"""Carry a reference's poses into the pose model: the near 1:1 part of reference matching.

    import carry, dash2, ref_graph
    fr = carry.frames('evade/Run')                      # 60 fps frames of a clip in your library (library.py build first)
    keys = carry.keys(fr, [(4, 10), (7, 13), (11, 17)])  # (reference frame, our frame) -> [(our frame, key)]
    keys = [(0, dash2.Z)] + keys + [(33, dash2.Z)]       # house timing around the carried poses
    ours = dash2.build(keys, planted)                   # planted(f): 1 = feet on the floor, 0 = carried
    ref_graph.rms(ours, fr, warp, chans, window)        # torso <= ~2 deg, limb swings <= ~10 deg over the carried window

Every key starts as a reference frame converted into the limb model (torso yaw/pitch/roll + offset, head yaw/pitch/roll + offset, each
limb [swing, abduction, detach x, y, z, twist] in torso space; `dash2.pose()` is its exact inverse). Change a key only where a U
rule, an R6 limit or the game needs it, and name each change on the graph (U25). Sample turns densely before unwrapping.
Studio references only: from video, take timing and block the poses by eye (U26).
"""
import os
import sys

import numpy as np
from scipy.spatial.transform import Rotation as Rot

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "gen")]
from dash2 import LIMB  # noqa: E402  (the limb model's sockets and rest offsets)


def frames(clip_id, dump_dir=None, fps=60):
    """60 fps generator-axes frames of a clip in your reference library ('<set>/<clip>', as `library.py find` lists it)"""
    import json, kfseq
    import paths
    root = dump_dir or paths.STUDIO_DUMP
    with open(os.path.join(root, "index.json"), encoding="utf-8-sig") as stream:
        entries = json.load(stream)
    e = next((x for x in entries if x["id"] == clip_id), None)
    if e is None:
        raise KeyError(f"{clip_id!r} is not in the reference library (python library.py find <words>)")
    return kfseq.frames(kfseq.load(os.path.join(root, e["file"])), e["name"], fps)


def from_frame(Pf):
    """one reference frame -> a pose key for dash2.build (including axial rotation)"""
    T, RT = Pf["Torso"]
    # Rounded dump matrices can drift from SO(3). Compute pivot offsets in the replay basis.
    RT = Rot.from_matrix(RT).as_matrix()
    y, x, z = Rot.from_matrix(RT).as_euler("YXZ", degrees=True)
    k = {"T": [y, -x, z, T[0], T[1] - 3, T[2]]}
    hy, hp, hr = Rot.from_matrix(RT.T @ Pf["Head"][1]).as_euler("YXZ", degrees=True)
    hc = Pf["Head"][0]
    rh = RT @ Rot.from_euler("YXZ",[hy,hp,hr],degrees=True).as_matrix()
    offset = RT.T @ (hc - T - rh[:,1]*.5) - [0,1,0]
    k["H"] = [hy, hp, hr, *offset]
    for g, (nm, s, J, c0) in LIMB.items():
        c, R = Pf[nm]
        sw, zz, twist = Rot.from_matrix(RT.T @ R).as_euler("XZY", degrees=True)
        Rm = RT @ Rot.from_euler("XZY",[sw,zz,twist],degrees=True).as_matrix()
        off = RT.T @ (c - T - Rm @ c0) - J
        k[g] = [sw, s * zz, s * off[0], off[1], off[2], twist]
    return k


def keys(fr, pairs):
    """[(our frame, key)] for (reference frame, our frame) pairs: the carried poses, ready for house timing around them"""
    pairs = list(pairs)
    if not pairs: return []
    # Unwrap BEFORE subsampling so that sparse selections keep whole turns.
    from dash2 import channels
    data = [from_frame(f) for f in fr]
    groups = {g: channels(data,g,True) for g in data[0]}
    return [(ours,{g: a[ref].tolist() for g,a in groups.items()}) for ref,ours in pairs]


def blend(a, b, w):
    """a key between two keys (0 = a, 1 = b): anticipation, landings and settles around the carried poses"""
    from dash2 import channels
    return {g: ([1-w,w] @ channels([a,b],g,True)).tolist() for g in a}
