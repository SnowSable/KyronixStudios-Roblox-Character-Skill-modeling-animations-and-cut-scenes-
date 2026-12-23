"""Key generator clips onto the user's own rig (Blender R6.blend / R6_Combat_Rig.blend, Aeresei R6 IK+FK) THROUGH ITS CONTROLS.
Never mutes InternalArmature's constraints and never keys InternalArmature ("don't replace the rig").

Input JSON (from export_bl.py): {clip: [frame: {part: 3x4 D}]}, D in Blender space with  bone.matrix = D @ bone.matrix_local
on InternalArmature (parts: Torso, Head, Right/Left Arm, Right/Left Leg).

Exact per-frame solve (everything downstream of a control is a rigid chain):
  X = Mw(c) @ basis(c)^-1 ;  Post = Mw(c)^-1 @ Iw(p) ;  basis_new = X^-1 @ T_p @ Post^-1
  Mw/Iw = world matrices of the *evaluated* pose bones (constraints live), T_p = I.matrix_world @ D @ matrix_local.
  stage 1  LowerTorso-FK          full transform           -> Torso
  stage 2  Head                   full                     -> Head
           Right/LeftUpperArm/Leg rotation only (connected) -> limbs
  stage 3  Right/LeftArm_FK/Leg_FK full (detach / slide)    -> limbs (rotation comes out ~identity)
The *_FK bones are reset to identity before stage 2 each frame so the limb rotation lives on the upper bones.
Legs are switched to FK with the rig's own switch (["IK/FK"] = 0 on the 'Right Leg' / 'Left Leg' empties).

Usage inside Blender (Text editor, or via the Blender MCP):
    import importlib, sys; sys.path.insert(0, r"<skill>/scripts/blender")   # <skill> = where this skill is installed
    import drive_rig; importlib.reload(drive_rig)
    report = drive_rig.run(r"...\\clips.json", suffix="")        # one action per clip on __PrimaryArmature
"""
import json
import math

import bpy
from mathutils import Matrix

PRIMARY, INTERNAL = "__PrimaryArmature", "InternalArmature"
STAGES = [
    [("LowerTorso-FK", "Torso", "full")],
    [("Head", "Head", "full"), ("RightUpperArm", "Right Arm", "rot"), ("LeftUpperArm", "Left Arm", "rot"),
     ("RightUpperLeg", "Right Leg", "rot"), ("LeftUpperLeg", "Left Leg", "rot")],
    [("RightArm_FK", "Right Arm", "full"), ("LeftArm_FK", "Left Arm", "full"),
     ("RightLeg_FK", "Right Leg", "full"), ("LeftLeg_FK", "Left Leg", "full")],
]
CONTROLS = [c for st in STAGES for c, _, _ in st]
FK_BONES = ["RightArm_FK", "LeftArm_FK", "RightLeg_FK", "LeftLeg_FK"]


def _mat(d):
    m = Matrix.Identity(4)
    for r in range(3):
        for c in range(4):
            m[r][c] = d[r][c]
    return m


def set_legs_fk(P):
    for n in ("Right Leg", "Left Leg"):
        e = bpy.data.objects.get(n)
        if e is not None and "IK/FK" in e.keys():
            e["IK/FK"] = 0
            e.update_tag()
    P.update_tag()
    bpy.context.view_layer.update()


def solve_frame(P, I, frame, dg):
    pb = P.pose.bones
    for n in FK_BONES:
        pb[n].matrix_basis = Matrix.Identity(4)
    for stage in STAGES:
        bpy.context.view_layer.update()
        Pe, Ie = P.evaluated_get(dg), I.evaluated_get(dg)
        for c, part, mode in stage:
            Mw = P.matrix_world @ Pe.pose.bones[c].matrix
            Iw = I.matrix_world @ Ie.pose.bones[part].matrix
            T = I.matrix_world @ _mat(frame[part]) @ I.data.bones[part].matrix_local
            basis = pb[c].matrix_basis.copy()
            X = Mw @ basis.inverted()
            post = Mw.inverted() @ Iw
            new = X.inverted() @ T @ post.inverted()
            if mode == "rot":
                loc = basis.to_translation()
                new = Matrix.Translation(loc) @ new.to_quaternion().to_matrix().to_4x4()
            pb[c].matrix_basis = new
    bpy.context.view_layer.update()


def error(P, I, frame, dg):
    Ie = I.evaluated_get(dg)
    worst_p = worst_r = 0.0
    for part, d in frame.items():
        T = I.matrix_world @ _mat(d) @ I.data.bones[part].matrix_local
        M = I.matrix_world @ Ie.pose.bones[part].matrix
        worst_p = max(worst_p, (T.to_translation() - M.to_translation()).length)
        a = T.to_quaternion().rotation_difference(M.to_quaternion()).angle   # q and -q are the same turn: a ~ 2 pi
        worst_r = max(worst_r, min(a, 2 * math.pi - a))                      # read 360.0001 deg before (jump1, 2026-10-16)
    return worst_p, worst_r


def key_action(P, name, samples):
    """samples: [ {control: (loc xyz, quat wxyz)} per frame ] -> Linear keys on one action, quaternion continuity."""
    act = bpy.data.actions.get(name) or bpy.data.actions.new(name)
    if P.animation_data is None:
        P.animation_data_create()
    P.animation_data.action = act
    act.use_fake_user = True
    n = len(samples)
    for c in CONTROLS:
        prev = None
        for f in range(n):  # continuity: flip q when it points away from the previous frame's
            loc, q = samples[f][c]
            if prev is not None and sum(a * b for a, b in zip(q, prev)) < 0:
                q = tuple(-x for x in q)
                samples[f][c] = (loc, q)
            prev = q
        for path, k, width in (("location", 0, 3), ("rotation_quaternion", 1, 4)):
            for i in range(width):
                fc = act.fcurve_ensure_for_datablock(P, f'pose.bones["{c}"].{path}', index=i, group_name=c)
                fc.keyframe_points.clear()
                fc.keyframe_points.add(n)
                co = []
                for f in range(n):
                    co += [float(f), float(samples[f][c][k][i])]
                fc.keyframe_points.foreach_set("co", co)
                fc.keyframe_points.foreach_set("interpolation", [1] * n)  # LINEAR (every frame is keyed anyway)
                fc.update()
    return act


def run(json_path, clips=None, suffix="", verify=True):
    data = json.load(open(json_path))
    P, I = bpy.data.objects[PRIMARY], bpy.data.objects[INTERNAL]
    if I.animation_data and I.animation_data.action:
        raise RuntimeError("InternalArmature has its own action: it must stay constraint-driven (don't key the export rig)")
    set_legs_fk(P)
    scene = bpy.context.scene
    report = {}
    for clip in clips or list(data):
        frames = data[clip]
        P.animation_data_create()
        P.animation_data.action = None  # solve from the bare rig, not on top of another clip
        for c in CONTROLS:
            P.pose.bones[c].matrix_basis = Matrix.Identity(4)
        dg = bpy.context.evaluated_depsgraph_get()
        samples = []
        for fr in frames:
            solve_frame(P, I, fr, dg)
            samples.append({c: (tuple(P.pose.bones[c].location), tuple(P.pose.bones[c].rotation_quaternion)) for c in CONTROLS})
        act = key_action(P, clip + suffix, samples)
        scene.frame_start, scene.frame_end = 0, len(frames) - 1
        rep = {"frames": len(frames)}
        if verify:  # play the keyed action back and compare the constraint-driven export rig to the targets
            wp = wr = 0.0
            for f in range(len(frames)):
                scene.frame_set(f)
                p, r = error(P, I, frames[f], bpy.context.evaluated_depsgraph_get())
                wp, wr = max(wp, p), max(wr, r)
            rep.update(max_pos_err=round(wp, 6), max_rot_err_deg=round(wr * 57.2958, 4))
        report[act.name] = rep
    return report
