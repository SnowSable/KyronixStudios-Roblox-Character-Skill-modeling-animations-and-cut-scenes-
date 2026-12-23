"""Bake rig-driven actions to .rbxanim with RBXMonkey, and render preview videos. Runs inside Blender.

    import sys, importlib; sys.path.insert(0, r"<skill>/scripts/blender")   # <skill> = where this skill is installed
    import bake; importlib.reload(bake)
    bake.bake(["M1_Jab_v4"], bake.paths.RIG_DRIVEN)               # toolkit/paths.py (R6_RIG_DRIVEN env var overrides)
    bake.render("M1_Jab_v4", bake.paths.out("m1_review", "jab"))   # 3/4, side, in-game back

InternalArmature stays constraint-driven (no action of its own); RBXMonkey bakes what it evaluates to.
In Studio: RBXMonkey 'Import Animation from File(s)', or Blender Sync -> Import Animation from Blender (server 31337).
"""
import os
import sys

import bpy

try:                    # toolkit/paths.py, when imported as a module (exec(open(...).read()) has no __file__: paths = None)
    _T = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    if _T not in sys.path:
        sys.path.append(_T)
    import paths
except (NameError, ImportError):
    paths = None

PRIMARY, INTERNAL = "__PrimaryArmature", "InternalArmature"


def _range(action):
    lo, hi = action.frame_range
    return int(round(lo)), int(round(hi))


def _use(action):
    P = bpy.data.objects[PRIMARY]
    P.animation_data_create()
    P.animation_data.action = action
    s = bpy.context.scene
    s.frame_start, s.frame_end = _range(action)
    return s


def bake(actions, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    I = bpy.data.objects[INTERNAL]
    if I.animation_data and I.animation_data.action:
        raise RuntimeError("InternalArmature has an action: the export rig must stay constraint-driven")
    done = {}
    for name in actions:
        scene = _use(bpy.data.actions[name])
        st = scene.rbx_anim_settings
        st.rbx_anim_armature = INTERNAL
        st.rbx_full_range_bake = True
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        I.select_set(True)
        bpy.context.view_layer.objects.active = I
        path = os.path.join(out_dir, name + ".rbxanim")
        bpy.ops.object.rbxanims_bake_file(filepath=path)
        done[name] = os.path.getsize(path) if os.path.exists(path) else None
    return done


def render(action, out_prefix, cams=("Cam34", "CamSide", "CamBack"), res=(640, 640)):
    """Workbench preview per camera -> <out_prefix>_<cam>.mp4 (Blender 5: media_type must be set before FFMPEG).
    CamBack = the in-game view: Roblox follow camera (70 deg vertical FOV, 15 deg down), 8 studs behind the head (default zoom is 12.5)."""
    scene = _use(bpy.data.actions[action])
    r = scene.render
    r.engine = "BLENDER_WORKBENCH"
    r.resolution_x, r.resolution_y, r.resolution_percentage = res[0], res[1], 100
    r.image_settings.media_type = "VIDEO"
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format, r.ffmpeg.codec = "MPEG4", "H264"
    out = []
    for cam in cams:
        if cam not in bpy.data.objects:
            continue
        scene.camera = bpy.data.objects[cam]
        r.filepath = f"{out_prefix}_{cam}_"
        bpy.ops.render.render(animation=True)
        out.append(r.filepath)
    return out
