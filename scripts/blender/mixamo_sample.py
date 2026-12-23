"""Turn a Mixamo FBX you downloaded into the JSON that ref/mixamo.py reads (reference and measurement only, U26).

    blender -b --factory-startup --python mixamo_sample.py -- <clip.fbx> <out.json>

Download clips at 60 frames per second (Mixamo's download option). The FBX is imported into an empty scene, and at every
frame of its action the script records the world head position of 27 joints and the world orientation of 7 (hips, chest,
head, forearms, hands): metres, Blender world axes (z up), quaternions w, x, y, z. Put the results in <work>/mixamo_ref/.
Download clips yourself and keep the FBX and the JSON local: Adobe's terms don't allow redistributing them or using them
to train AI.
"""
import json
import os
import sys

import bpy

JOINTS = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head", "HeadTop_End",
          "LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand", "LeftHandMiddle1",
          "RightShoulder", "RightArm", "RightForeArm", "RightHand", "RightHandMiddle1",
          "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", "LeftToe_End",
          "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase", "RightToe_End"]
ROT_JOINTS = ["Hips", "Spine2", "Head", "LeftForeArm", "LeftHand", "RightForeArm", "RightHand"]


def sample(fbx, out, fps=60):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps, sc.render.fps_base = fps, 1
    bpy.ops.import_scene.fbx(filepath=fbx)                      # may set the scene frame rate from the file
    src = sc.render.fps / sc.render.fps_base                    # recorded only: some files report odd rates (600)
    arm = next((o for o in sc.objects if o.type == "ARMATURE"), None)
    if arm is None or not (arm.animation_data and arm.animation_data.action):
        raise SystemExit(f"{fbx}: no animated armature (download it 'With Skin' or 'Without Skin', FBX)")
    f0, f1 = (float(x) for x in arm.animation_data.action.frame_range)
    bones = {pb.name.split(":")[-1]: pb for pb in arm.pose.bones}   # "mixamorig:Hips" -> "Hips"
    missing = [j for j in JOINTS if j not in bones]
    if missing:
        raise SystemExit(f"{fbx}: not a Mixamo skeleton, missing {missing}")
    pos, rot = [], []
    for f in range(int(round(f0)), int(round(f1)) + 1):          # one sample per keyed frame (clips downloaded at 60 fps)
        sc.frame_set(f)
        mw = arm.matrix_world
        pos.append([round(c, 6) for j in JOINTS for c in (mw @ bones[j].head)])
        rot.append([round(c, 6) for j in ROT_JOINTS for c in (mw @ bones[j].matrix).to_3x3().normalized().to_quaternion()])
    name = os.path.splitext(os.path.basename(fbx))[0]
    json.dump({"name": name, "file": os.path.basename(fbx), "scene_fps": fps, "source_fps": src,
               "frame_range": [int(round(f0)), int(round(f1))], "joints": JOINTS, "rot_joints": ROT_JOINTS,
               "units": "m, Blender world (z up)", "pos": pos, "rot": rot, "n_bones": len(arm.pose.bones)},
              open(out, "w"))
    return len(pos)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) < 2:
        raise SystemExit(__doc__)
    print(f"{sample(argv[0], argv[1])} frames -> {argv[1]}")
