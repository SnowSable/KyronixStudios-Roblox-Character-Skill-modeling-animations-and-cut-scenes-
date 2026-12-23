# R6 animation toolkit

The code behind the skill. Python 3 + numpy, scipy, matplotlib; ffmpeg for previews and video breakdowns. Run any script from your **work folder** (or set `R6_WORK`): nothing is written inside the skill. `python paths.py` shows where every folder resolves.

**First:** `python selftest.py` → ALL GOOD. It needs no reference data.

## Layout
| Path | What it is |
|---|---|
| `gen/m1.py` | The pose model. Roblox axes (x right, y up, z back; forward = −z; ground y = 0; torso rest centre y = 3). Groups: `T` [yaw, pitch (+ forward), roll, x, y (offset from 3), z]; `H` [yaw, pitch] relative to the torso; `LA`/`RA` [swing, inward, twist, ox, oy, oz] (detach in torso space); `LF`/`RF` world foot targets [x, y, z, yaw]. `pose(**over)`, PCHIP sampling, `Loop` (periodic), `build(keys, lag)`, the leg solver, planted-sole easing (`SOLE_D`, `plant_weights`, `sole_up`), build flags (`M1_FLAGS`, `flags()`, `using()`). |
| `gen/*.py` | Example generators; each exposes `CLIPS` (or a chain with `chain_frames()`, `CUTS`, `IMPACT_ABS`). See the table in `SKILL.md`. |
| `gen/export_bl.py` | `python gen/export_bl.py <module> <out.json> [--suffix _vN] [--clips A,B]` → Blender-space part deltas for `blender/drive_rig.py`. |
| `gen/rbx_export.py` | `rbxmx(frames, name, fps=60, loop=False, priority='Action', markers=None)` → a KeyframeSequence `.rbxmx` string (no Blender or RBXMonkey needed). |
| `critic/critic_tools.py` | Gates and critic sheets: `python critic/critic_tools.py <module> <outdir>` (poses from side / 3-4 / front, limb-tip trails, the speed graph with the 35° line, `metrics.json`). In code: `load(module)`, `frames_of(mod, clip)`, `metrics(frames, impact)`, `clipping(frames)`, `min_turn_frames(deg, ease)`. |
| `critic/flow_report.py` | The same for flow chains (per cut and for the whole chain). |
| `critic/ref_graph.py` | `channels(frames)`, `plot([(label, frames, warp), ...], chans, png)`, `rms(ours, ref, warp, chans, window)`: ours vs a reference channel by channel (U25). |
| `critic/gs_review.py` | Soles (`sole`), weapon and arm checks (`weapon_in_body`, `weapon_in_arms`, `sheath_in_body`, `arm_head`, `arm_leg`) for weapon sets. |
| `critic/idle_family.py` | Idle family gate (base + fidgets + emotes cut with the stock Animate's 0.0 s fade at an "End" keyframe). |
| `critic/gates_every.py`, `critic/rules_audit.py` | Every gate for every clip of a set, one line each; house-rule audit. |
| `critic/dailies_compose.py` | A rating-board video: three views side by side, loops ×3, one-shots at normal then half speed, the graph as a still. |
| `critic/rubric.md` | What a fresh critic agent gets. |
| `critic/r6render.py` | Previews without Blender: `render_clip(frames, weapon_fn, out_mp4, title='')` → an mp4 of the 3/4, side and in-game back views (one-shots at normal then half speed). `weapon_fn(P)` returns grip axes or None. |
| `ref/kfseq.py` | Reads KeyframeSequence dumps exactly like Roblox (`load`, `frames`, `summary`, `pose_world`). |
| `ref/library.py` | Your reference library: `build <dump_dir>`, `find <category or words>`, `show`, `sheet`, `compare <module> <clip> <category>`. Index and catalog live in the dump folder. |
| `ref/carry.py` | **Near 1:1 reference matching:** `frames(clip_id)` from your library, `from_frame(frame)` → a pose key for `gen/dash2.build`, `keys(frames, [(ref f, our f), ...])`, `blend(a, b, w)`. |
| `ref/mixamo.py` | Reads your own Mixamo clips once converted (`load`, `blade_dir`, `elev_az`, `arm_angles`). |
| `ref/clip_breakdown.py` | Video breakdown, timing only: `analyze <clip> <out>` (shots, numbered sheets, held drawings, camera moves, flashes). `synth_clips.py` = its synthetic tests. |
| `studio/export_keyframes.lua` | Dump KeyframeSequences out of Studio as JSON for the library: `OUTPUT = "script"` (command bar: parts in ServerStorage.R6Exports to copy) or `"return"` (a Studio MCP). |
| `studio/clip_to_luau.py`, `rbxanim_to_json.py`, `import_clip.lua`, `import_direct.py` | Get a baked clip into Studio as a KeyframeSequence (see `references/dashes-and-in-game.md`). |
| `studio/r6_playtest.lua`, `PLAYTEST.md` | Stock R6 play test under each `Workspace.Retargeting` mode. |
| `studio/idle_reroll_test.lua` | Checks the stock Animate idle re-roll with and without an "End" key. |
| `studio/TravelMoves.lua` | Plays a clip that travels and moves the HumanoidRootPart along its root curve. |
| `blender/drive_rig.py` | Keys clips onto the rig **through its controls** (exact solve, FK, quaternion continuity) and verifies by playback. |
| `blender/bake.py` | `bake(actions, out_dir)` → `.rbxanim` via RBXMonkey; `render(action, prefix)` → previews from three cameras. |
| `blender/serve.py` | A local HTTP server that hands clip JSON to `studio/import_clip.lua`. |
| `blender/rig_setup.py` | `make` a working copy of your rig with the preview cameras and ground; `check` any copy. |
| `blender/selftest_blender.py` | Blender smoke test on a temp copy of your rig (`launch()` inside Blender). |
| `blender/mixamo_sample.py` | A Mixamo FBX → the JSON `ref/mixamo.py` reads: `blender -b --factory-startup --python mixamo_sample.py -- clip.fbx out.json`. |
| `_selftest/` | The golden M1_Jab_v4 clip and its bake, for the smoke tests. |
| `paths.py` | Every folder in one place; env vars `R6_WORK`, `R6_STUDIO_DUMP`, `MIXAMO_REF`, `R6_EXPORTS`, `R6_RIG_DRIVEN`, `R6_STUDIO_IMPORT`, `R6_RIG_BLEND`, `R6_BLENDER`, `R6_OUT`. |
| `selftest.py` | End-to-end check of everything that runs without Blender or Studio. |

## Adding a proven move
1. A new `gen/<move><n>.py` with `M1_FLAGS` declared once, after any star import.
2. Its gates pass (`critic/critic_tools.py`), the critic says ship, and the animator approves.
3. A selftest section that builds it and checks the gates it was approved on.
4. A row in the example table in `SKILL.md`, and its lessons in the matching reference file.
