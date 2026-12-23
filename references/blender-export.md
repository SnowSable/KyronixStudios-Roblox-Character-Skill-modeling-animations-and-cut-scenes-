# Blender → RBXMonkey → Studio

Built on Aeresei's R6 IK+FK rig ([DevForum](https://devforum.roblox.com/t/r6-ik-fk-blender-rig/3586405); download it there, it isn't bundled) and RBXMonkey 3.0.1, Blender 5. Scripts: `scripts/blender/` (`drive_rig.py`, `bake.py`, `serve.py`, `rig_setup.py`, `selftest_blender.py`). Tested on rig V2.2 and V2.5 (the smoke test passes on both in Blender 5.3.1). If a later version names its bones differently, `selftest_blender` fails at its first check: adapt the names in `drive_rig.py` before keying anything.

## The rig
- **Never edit the original rig file;** work on a copy (`python scripts/blender/rig_setup.py make` adds the preview cameras and ground to a NEW copy; `check` compares any copy with the expected setup; set `R6_RIG_BLEND` to it). Animation goes on the control armature (`__PrimaryArmature`) with every constraint live. **Never mute the export armature's (`InternalArmature`) constraints or key it directly:** that replaces the rig.
- Keying in FK worked best in practice; a full IK drive was tested exact and left unused.
- InternalArmature parts follow `*_Positioner` bones (Torso ← `PrimaryTorso_Positioner` under `LowerTorso-FK`; Head ← `Head`; arms ← `*Arm_FK` / `*LowerArm`; legs ← `*LowerLeg` / `*Leg_FK`). IK/FK switches are `["IK/FK"]` on the empties `Right/Left Arm/Leg` and `Torso` (0 = FK); after changing one, `update_tag()` the empty and the armature and read the evaluated object.

## Exact solve (generated poses → the rig's controls)
- Legs to FK. Per frame, target T_p = D_p @ bone.matrix_local. For control c driving part p: `X = Mw(c)·basis(c)⁻¹`, `Post = Mw(c)⁻¹·Iw(p)`, `basis = X⁻¹·T_p·Post⁻¹` (evaluated world matrices).
- Stages: `LowerTorso-FK` full → `Head` full + `*UpperArm` / `*UpperLeg` rotation only → `*Arm_FK` / `*Leg_FK` full (detach). Reset the FK bones before stage 2.
- Key location + quaternion of the 10 controls every frame, Linear, with quaternion sign continuity; verify by playback (expect position error ~1e-5; a rotation error of 360° is q vs −q and fine).
- In Blender (Python console or a Blender MCP): `sys.path.insert(0, "<skill>/scripts/blender")`, then `drive_rig.run(clips_json, clips=[...])` with a JSON from `python scripts/gen/export_bl.py <module> clips.json --suffix _vN`.
- **Smoke test first:** `import selftest_blender as sb; sb.launch()` runs a background Blender on a temp copy of your rig, keys M1_Jab_v4 through the controls, bakes it, and compares the bake with the golden file → BLENDER SMOKE: ALL GOOD (the rig file's size and time stamp must not change). An MCP call may return after 60 s: start slow jobs in a thread that writes its report to a temp file.
- The author's rig bakes the Left Arm turned 0.092° about its long axis (the rig's own rest pose). It's far below what reads on screen; compensating would mean editing the rig.

## Conversion
- roblox = C·blender, C = [[1,0,0],[0,0,1],[0,−1,0]]; rest centres Torso (0,0,3), Head (0,0,4.5), arms (±1.5,0,3), legs (±0.5,0,1); the rig faces +Y.
- Blender 5 actions are layered (`layers → strips → channelbags → fcurves`). Video output: set `media_type = 'VIDEO'` before `FFMPEG`.

## Bake
- `bake.bake([actions], out_dir)` → `.rbxanim`; `bake.render(action, prefix)` → previews. By hand: InternalArmature active with no action, `rbx_anim_settings.rbx_anim_armature = 'InternalArmature'`, `rbx_full_range_bake = True`, `bpy.ops.object.rbxanims_bake_file(filepath=...)`.
- `.rbxanim` = zlib JSON `{t, kfs: [{t, kf: {Part: [[12 CFrame comps], easing, dir]}}]}`, joint-space Motor6D poses.

## RBXMonkey (N sidebar; Studio tabs Player / Rigging / Tools / More)
- Studio → Blender rig: Export Rig (.rbxm) → Import → Generate Armature (keep `__RigMeta`).
- **Always export `InternalArmature`** (only the head moving = the wrong armature was exported).
- Blender → Studio: live sync (127.0.0.1:31337), clipboard, or Bake to File → Import Animation from File(s); check the FPS after import; set Name and Priority, then Save to Rig or Upload.
- Tools: Markers, Resizer, Speed, Mirror, Resample, Simplifier.

## Previews
- `bake.render` defaults: `Cam34`, `CamSide`, `CamBack` at 640×640. Three cameras: a 3/4 view, a side view, and the in-game back view (the Roblox follow camera: 70° vertical FOV, 15° down, 8 studs behind the head). For several clips, render one action with all clips back to back and label the segments.
- Moves that travel: the cameras follow the root curve.
- If the open Blender file has unsaved work, don't open another file in that session: run builds and renders as background jobs (`blender -b <file> --python job.py`), then restore the scene.
- Rating-board videos: `scripts/critic/dailies_compose.py` stacks the three views side by side at 60 fps (loops ×3, one-shots at normal then half speed, the graph as a 4 s still).
- Afterwards restore the scene (the animator's action and frame range) and save.
