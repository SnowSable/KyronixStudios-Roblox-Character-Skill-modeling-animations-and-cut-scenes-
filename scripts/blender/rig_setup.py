"""Recreate the render setup of the working rig copy R6_Combat_Rig.blend from the user's rig, and check a rig copy.

R6_Combat_Rig.blend is git-ignored (110 MB, the user's working copy; paths.RIG_BLEND / R6_RIG_BLEND). It is the user's
`Blender R6.blend` (Aeresei's R6 IK+FK rig) saved under a new name, plus a render setup and the clips' actions. A fresh
clone has none of it. This module records the parts that can be rebuilt from numbers and adds them to a NEW copy of the
user's rig; it never edits the rig file itself, never mutes a constraint and never keys InternalArmature (skill: "never
replace the rig"). The actions are rebuilt the normal way (gen/export_bl.py -> blender/drive_rig.py).

Read 2026-10-12 from the author's working copy (read-only background Blender 5.2.2; file last modified 2026-10-08 08:05 UTC):
  - cameras: Cam34, CamSide, CamFront, CamBack in collection "Render"; CamDance and CamMenu in the scene collection;
  - SprintGround: a 30 x 30 plane at z = 0, in "Render";
  - scene: 60 fps, 640 x 640, Workbench, Studio light, Material colour (bake.render() sets engine and resolution itself);
  - NOT rebuildable from numbers (mesh assets the user brought in, so they stay on the PC): the preview weapons W_Greatsword,
    W_HeavyAxe, W_Warhammer (collection "PreviewWeapons"; greatsword/blender/gs_job_*.py need W_Greatsword) and the fairy
    props P_Book, P_Tome, P_Tab* (fairy/blender/fairy_job_*.py). check() lists them as missing on a rebuilt copy.

Run with Blender in the background (no scipy needed), never on the file the user has open:
    blender -b "<path>/Blender R6.blend" --factory-startup --python scripts/blender/rig_setup.py -- make <new R6_Combat_Rig.blend>
    blender -b "<rig copy>.blend" --factory-startup --python scripts/blender/rig_setup.py -- check
`make` refuses to overwrite an existing file. `check` prints one JSON line "RIG_SETUP>>{...}" (ok = rig + every camera and
the ground match the numbers below; assets are reported, not required).
"""
import json
import math
import os
import sys

# Numbers read from the working copy (see the docstring). loc in Blender units (= studs), rot = XYZ Euler in degrees.
# CamBack is the in-game view (bake.render docstring): 70 deg vertical FOV (lens 17.1378 on a 24 mm VERTICAL sensor),
# 15 deg down, behind the head. CamMenu uses the same lens, looking at the character from the front.
CAMERAS = {
    "Cam34":    {"loc": (8.5, 8.5, 4.5), "rot": (77.34, 0.0, 135.0), "type": "PERSP", "lens": 45.0, "fit": "AUTO", "clip": 0.1, "coll": "Render"},
    "CamSide":  {"loc": (14.0, 0.0, 2.0), "rot": (90.0, 0.0, 90.0), "type": "ORTHO", "ortho": 7.5, "fit": "AUTO", "clip": 0.1, "coll": "Render"},
    "CamFront": {"loc": (0.0, 14.0, 2.0), "rot": (-90.0, 180.0, 0.0), "type": "ORTHO", "ortho": 7.5, "fit": "AUTO", "clip": 0.1, "coll": "Render"},
    "CamBack":  {"loc": (0.0, -7.7274065, 6.0705523), "rot": (75.0, 0.0, 0.0), "type": "PERSP", "lens": 17.137775, "fit": "VERTICAL", "clip": 0.1, "coll": "Render"},
    "CamDance": {"loc": (0.0, 18.5, 2.7), "rot": (90.0, 0.0, 180.0), "type": "PERSP", "lens": 42.0, "fit": "VERTICAL", "clip": 0.1, "coll": None},
    "CamMenu":  {"loc": (0.0, 4.379005, 2.522631), "rot": (-84.0, -180.0, 0.0), "type": "PERSP", "lens": 17.137775, "fit": "VERTICAL", "clip": 0.05, "coll": None},
}
GROUND = {"name": "SprintGround", "size": 30.0, "coll": "Render"}
SCENE = {"fps": 60, "res": (640, 640)}
RIG_OBJECTS = ("__PrimaryArmature", "InternalArmature", "Torso", "Head", "Left Arm", "Right Arm", "Left Leg", "Right Leg")
ASSETS = ("W_Greatsword", "W_HeavyAxe", "W_Warhammer", "P_Book", "P_Tome", "P_TabInventory", "P_TabJournal", "P_TabMap",
          "P_TabQuests", "P_TabSettings")
TOL_LOC, TOL_ROT_DEG = 1e-3, 0.01     # check() tolerance (the numbers above are rounded to these; a choice, not a measurement)


def _coll(bpy, name):
    if name is None:
        return bpy.context.scene.collection
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def add_render_setup(bpy):
    """Add the missing cameras / ground / scene settings to the open file. Existing objects are left as they are."""
    added = []
    for name, c in CAMERAS.items():
        if name in bpy.data.objects:
            continue
        cd = bpy.data.cameras.new(name)
        cd.type = c["type"]
        if c["type"] == "ORTHO":
            cd.ortho_scale = c["ortho"]
        else:
            cd.lens = c["lens"]
        cd.sensor_fit, cd.clip_start, cd.clip_end = c["fit"], c["clip"], 1000.0
        ob = bpy.data.objects.new(name, cd)
        ob.location = c["loc"]
        ob.rotation_euler = [math.radians(a) for a in c["rot"]]
        _coll(bpy, c["coll"]).objects.link(ob)
        added.append(name)
    if GROUND["name"] not in bpy.data.objects:
        h = GROUND["size"] / 2
        me = bpy.data.meshes.new(GROUND["name"])
        me.from_pydata([(-h, -h, 0), (h, -h, 0), (-h, h, 0), (h, h, 0)], [], [(0, 1, 3, 2)])
        ob = bpy.data.objects.new(GROUND["name"], me)
        _coll(bpy, GROUND["coll"]).objects.link(ob)
        added.append(GROUND["name"])
    s = bpy.context.scene
    s.render.fps, s.render.fps_base = SCENE["fps"], 1.0
    s.render.resolution_x, s.render.resolution_y = SCENE["res"]
    s.render.engine = "BLENDER_WORKBENCH"
    s.display.shading.light, s.display.shading.color_type = "STUDIO", "MATERIAL"
    if s.camera is None and "CamSide" in bpy.data.objects:
        s.camera = bpy.data.objects["CamSide"]
    return added


def check(bpy):
    """What the open file has vs the recorded setup: rig objects, cameras (within TOL), ground, assets, constraints live."""
    rep = {"file": bpy.data.filepath, "rig": {}, "cameras": {}, "ground": None, "assets_missing": [], "fps": bpy.context.scene.render.fps}
    for n in RIG_OBJECTS:
        rep["rig"][n] = n in bpy.data.objects
    ia = bpy.data.objects.get("InternalArmature")
    if ia is not None:   # skill: InternalArmature stays constraint-driven with no action of its own
        rep["internal_action"] = ia.animation_data.action.name if (ia.animation_data and ia.animation_data.action) else None
        rep["muted_constraints"] = sum(1 for pb in ia.pose.bones for k in pb.constraints if k.mute) + sum(1 for k in ia.constraints if k.mute)
    for name, c in CAMERAS.items():
        ob = bpy.data.objects.get(name)
        if ob is None or ob.type != "CAMERA":
            rep["cameras"][name] = "missing"
            continue
        dl = max(abs(a - b) for a, b in zip(ob.location, c["loc"]))
        da = max(abs((math.degrees(a) - b + 180) % 360 - 180) for a, b in zip(ob.rotation_euler, c["rot"]))
        lens_ok = (abs(ob.data.ortho_scale - c["ortho"]) < 1e-3) if c["type"] == "ORTHO" else (abs(ob.data.lens - c["lens"]) < 1e-3)
        ok = dl <= TOL_LOC and da <= TOL_ROT_DEG and ob.data.type == c["type"] and lens_ok and ob.data.sensor_fit == c["fit"]
        rep["cameras"][name] = "ok" if ok else f"differs (loc {dl:.4f}, rot {da:.3f} deg, type {ob.data.type}, lens_ok {lens_ok}, fit {ob.data.sensor_fit})"
    g = bpy.data.objects.get(GROUND["name"])
    if g is None or g.type != "MESH":
        rep["ground"] = "missing"
    else:
        ok_g = all(abs(d - GROUND["size"]) < 1e-3 for d in g.dimensions[:2]) and all(abs(v) < 1e-6 for v in g.location)
        rep["ground"] = "ok" if ok_g else f"differs (dims {list(g.dimensions)}, loc {list(g.location)})"
    rep["assets_missing"] = [n for n in ASSETS if n not in bpy.data.objects]
    rep["ok"] = (all(rep["rig"].values()) and all(v == "ok" for v in rep["cameras"].values()) and rep["ground"] == "ok"
                 and rep.get("internal_action") is None and rep.get("muted_constraints", 0) == 0 and rep["fps"] == SCENE["fps"])
    return rep


def main(argv):
    import bpy
    if not argv:
        raise SystemExit("usage: ... --python rig_setup.py -- make <out.blend> | check")
    if argv[0] == "make":
        out = os.path.abspath(argv[1])
        if os.path.exists(out):
            raise SystemExit(f"rig_setup: {out} exists; not overwriting (pick a new name or move it yourself)")
        if os.path.abspath(bpy.data.filepath) == out:
            raise SystemExit("rig_setup: output is the open file")
        added = add_render_setup(bpy)
        bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)   # copy=True: the opened source file stays as it was
        print("RIG_SETUP>>" + json.dumps({"made": out, "added": added}))
    elif argv[0] == "check":
        print("RIG_SETUP>>" + json.dumps(check(bpy)))
    else:
        raise SystemExit(f"rig_setup: unknown command {argv[0]}")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
