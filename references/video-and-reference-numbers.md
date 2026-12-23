# References: Studio clips, packs, videos, dances, emotes, real-life moves

## Contents
Carrying a reference near 1:1 · Studio references and the library · Mixamo clips · Working with animation packs · Measuring a reference video · 2D and anime references · Dances from a video · Emotes · Real-life references

## Carrying a reference near 1:1 (`scripts/ref/carry.py`)
- **What it does:** `carry.frames('<set>/<clip>')` reads a clip from your library at 60 fps; `carry.from_frame(frame)` turns one reference frame into a pose key (torso yaw/pitch/roll + offset, head yaw/pitch, each limb [swing, abduction, detach x, y, z] in torso space); `carry.keys(frames, [(ref frame, our frame), ...])` does it for the key poses. `dash2.build(keys, planted)` turns keys back into frames; `dash2.pose()` is `from_frame`'s exact inverse (selftest 23). Limb twist is dropped (R6 can't show it).
- **How a carried clip is built:** pick the reference's key poses (contact, apex, extremes) and carry them at the frames where they should land in ours; put house timing around them (`carry.blend` for anticipation, landings and settles); then change a key only where a U rule (the U3 speed cap, a calm torso), an R6 limit or the game needs it. Every change is named on the graph.
- **Proven:** a dash carried from three reference keys landed within 1° on the torso and 1–7° on the legs over the carried window, after a version blocked from contact sheets was 57° off in yaw. Jumps, falls, landings, hit reactions and blocks were all built this way.
- **Check:** `ref_graph.plot` and `ref_graph.rms` over the carried window (torso ≤ ~2°, limb swings ≤ ~10°), shipped with the clip.
- Studio clips only. From video, carry the timing, not the poses (U26).

## Studio references and the library (best)
- **Exact KeyframeSequences beat any video fit.** Ask for them first when the reference is Roblox footage.
- **Build your library:** run `scripts/studio/export_keyframes.lua` (it follows `AnimSaves` links). From the command bar (`OUTPUT = "script"`) it writes the JSON into ServerStorage → R6Exports as parts; paste them in order into one `<Set>_<n>.json` (one file per rig) in `<work>/studio_dump/`. Through a Studio MCP (`OUTPUT = "return"`) Claude saves the parts itself, but every part passes through Claude, so point `ROOTS` at just the clips you need (one punch is ~50 KB; a game's whole set of 14 combat and movement clips was 1.5 MB, 9 parts): export big sets from the command bar. Optional `studio_dump/sources.json` `{"<set>": "<creator / where it came from>"}` credits each set; `categories.json` fixes clips whose names mislead. Then `python scripts/ref/library.py build <work>/studio_dump` measures every clip with the same code as ours (`index.json` + `CATALOG.md` in that folder).
- **Use it:** `library.py find <category or words>` (attack, attack_heavy, hit_reaction, block, clash, dash, run, walk, strafe, transition, idle, jump, fall, land, roll, slide, wallrun, ledge_climb, crouch_prone, grab, emote...); `sheet <set>/<clip> <dump_dir> out.png` to look; `compare <module> <clip> <category>` for ours vs the references. **Sheets only orient you; read the numbers with `ref_graph.channels()` before authoring** (a dash built from sheets was 57° off in yaw).
- `scripts/ref/kfseq.py` reads dumps exactly like Roblox: limb in torso space = `C0·Pose.CFrame·C1⁻¹`, detach = `C0.Rotation·Pose.Position`, weight-0 placeholder poses skipped, per-pose easing. Bake at 60 fps and read easing from the spacing.
- A rig's `AnimSaves` ObjectValue points at `ServerStorage.RBX_ANIMSAVES.<rig>`, where the editor keeps its clips. For a few clips, measure straight in Luau (per keyframe the formulas above) and return a compact CSV.
- **When someone points at a pose in Studio** ("the leg at 0.28"): read the selected model's part CFrames relative to its HumanoidRootPart (find the Model with a Humanoid in the selection; it can change under you), match them against the dumped clips at that time (`kfseq.pose_world`) to find the exact clip, and measure the whole cycle.
- **Graph before posing (U25):** `ref_graph.plot([(ours, fr, None), (ref, ref_fr, warp)], chans, png)` and `ref_graph.rms(...)` over the matched window; a warp = list of (ref frame, our frame) anchors.
- Packs measured for the numbers in these files: Combat Animations, Dash Animations by Nugget, Evade Animations, Parkour Animations, High Quality R6 Combat Animations, anims by haynob (locomotion with start/stop transitions, low-HP, crouch, slide, roll, swim, emotes; fighter M1s, skills, grabs), BestRunAnimR6. A sword pack turned out to be R15 (not usable for R6 numbers).

## Mixamo clips
- Download at 60 fps (Mixamo's frames-per-second option), one at a time, yourself. Convert each with `blender -b --factory-startup --python scripts/blender/mixamo_sample.py -- clip.fbx <work>/mixamo_ref/clip.json` (27 joint positions + 7 orientations per frame; about a second per clip). `ref/mixamo.py` reads them (`load`, `blade_dir`, `elev_az`, `arm_angles`).
- They're a different skeleton, so block R6 poses from them by eye (U26) and use their numbers for timing, arcs, contacts and travel (`weapons-and-stances.md`). Keep the FBX and the JSON local (Adobe's terms).

## Working with animation packs and existing games
- **Code often drives the timing, not the clip:** dashes and vaults may play at `Length × scale` and last a fixed time; a land may play at 2×. Real time = saved length ÷ playback speed. Find how the game plays a clip (priority, `AdjustSpeed`, who stops it) before judging its speed.
- **Markers and lengths can be gameplay:** a combo may need `Swing` then `Hit`; a server may drop markers earlier than a minimum delay; a boost may last exactly its clip. Re-exporting a clip without its marker silently breaks the move: list markers before replacing a clip. NPCs may play the same clips on their own timers, so retiming a player clip doesn't retime the AI.
- **Names:** games look clips up by `Animation` object name, which can differ from the save name. Match by name before re-publishing.
- **Check the rig before blaming the frames:** clips can key parts the rig doesn't have (props, other rigs' sheathes); the Animator ignores poses whose Part1 name doesn't exist under that Part0 name. Two poses with one name are legal (a draw keys the weapon under the arm and under the sheathe; only the one matching the current Part0 plays), and any exporter that keys poses by name alone loses one.
- **Frame errors to look for:** a first keyframe left at the rest pose (a 100°+ snap on frame 1), attacks saved with Loop on (check the seam), lying clips with limbs under the floor (measure each limb's lowest corner with the root at standing height), state clips that don't chain (compare end and start poses; up to 161° apart). Fix as a copy next to the original and say so.
- **Not every big number is a bug:** one- and two-frame smears into a held hit pose, a one-frame wall kick, flips (up to 179° of torso tilt) and a fast limb during a flip are intended. Render and look before "fixing".
- **Pack priorities are often wrong:** set priorities in code (idle/walk Idle or Core, runs Movement, dashes Action, death Action4). Check start and end poses before wiring a dash (half start mid-lean or end crouched). Packs repeat clips across places: compare key by key before cataloguing one as new.
- Big Studio dumps through an MCP can be cut silently at 100,000 characters: read 95,000-character slices and compare a checksum.

## Measuring a reference video (timing only, U26)
Video times things; it never drives limbs. Every pose is blocked by eye from numbered contact sheets, R6-styled, pose to pose. `python scripts/ref/clip_breakdown.py analyze <clip> <out>` does the mechanical part (probe, cuts → shots, numbered full-speed sheets per shot, held drawings with the camera's zoom / roll / pan, flashes).
1. **Probe and split:** `ffprobe` for fps and length; camera cuts (`ffmpeg -vf "select='gt(scene,0.3)',showinfo"`); study each shot on its own.
2. **Numbered contact sheets** of the full-speed action (`drawtext=text='%{n}'`, 12×4 tiles, zoomed on the character). Put `drawtext` **before** any `select`/`trim`, or the labels restart at 0. Two reps when the clip has them.
3. **Beat table:** phase (coil, strike, contact, follow-through, recover, settle) → frames at the source fps, converted to 30 and 60. Loops: match poses to find the cycle.
4. **Block the key poses by eye** in R6 terms (arm block = shoulder → wrist line, leg block = the shin, detach where needed, soles flat); judge the 3/4, side and in-game back views.
5. **What video may measure:** beat lengths, holds, where the fastest segment falls, a frame-difference or colour-centroid curve for sway or bob timing. These shape the spacing between blocked poses; they never set a pose.
6. **Reconcile with the house style** (U > R > P) and retime to the animator's tempo unless the reference's real speed is asked.
7. **Build and check:** blocking first on hand-keyed work, then generate, gates, critic loop, and the U25 graph.

## 2D and anime references
They're drawn on 2s/3s, so find the held drawings by frame differencing; separate camera motion from character motion (in game the camera is the player's, so the body alone must read); smears, multiples and impact frames become spacing and VFX notes, not distorted limbs; anime timing = ratios between beats; every 2D breakdown gets a VFX section (each effect's shape, colours, layers and timing against the beats).

## Dances from a video (approved after a pose-tracked version was rejected)
1. **Read it:** numbered contact sheets of the whole clip (every 6 frames; tile index × step = source frame) and close-ups of every transition (every 3 frames). List sections and key poses with frames.
2. **Time it** (timing aids only, never limbs): the music beat from the audio onset envelope (autocorrelation; the approved dance: 0.708 s = 42.5 f at 60 fps); hip-sway extremes from a costume colour centroid (the hips went right on every beat, left between, the body settling ~5 f after each side).
3. **Block:** the pose model with feet as world targets; one named arm pose per section, section keys on their own timing, a per-beat torso layer (x, roll, small yaw, dip) at the sway extremes, and a small per-beat pump inside each held shape. R6 readings: the arm block = forearm, so hands up / flex = arm raised beside the head with outward detach; crossed arms = laid across the stomach about 1 stud forward, hands rising to the opposite arm, elbows past the sides (flat ones read as two belts); planted wide stance, toes out.
4. **Review the blocking:** a key sheet (reference frame over our front pose at each key) and a stepped clip in a comparison video (reference | blocking | front | in-game back, with the reference audio). Then spline: the arms travel between section keys; copying arm values onto every sway key froze them (PCHIP) and made bursts.
5. **Graph (U25):** our hip sway and bob vs the colour-centroid curve with the beats (approved: RMS 0.046 / 0.043 studs).
6. **Studio:** a one-shot emote at Action priority as a skill; moving, dashing or attacking stops it.
- QA: feet planted (slide 0), transitions may run at the reference's real speed (48°/f), jerk ≤ ~18. Respect the choreographer: credit the source and don't sell someone else's dance.

## Emotes (`scripts/gen/cmd_presence.py`, `charge_cry.py`)
- One-shots at Action, ending on a held pose (to keep it, pause the track just before the end: `AdjustSpeed(0)`), markers on the beats.
- Key raised or flared arms as **world** directions (`pk_base.aim`) and world-lock the head (head yaw = constant − torso yaw). The body leads the gesture: the torso's speed peaks before the arm's.
- A torso roll toward one side drops that shoulder's hanging arm into the thigh (lift or out-detach it). The R6 shoulder pivots 0.5 below the arm top.
- An imaginary sword in the standard Tool hold (blade out of the front of the fist, square to the arm) can't point up AND forward with the arm raised: past vertical with the forearm turned over gives forward-up (~34° up / 9° right); a raw twist swings a raised arm over the head (untwist about the centre line).

## Real-life references (spinning hook kick, `scripts/gen/kspin3.py`)
- Read beats from **numbered contact sheets** of full-speed reps (12×4 tiles), two reps; never pose-track (U26). Without a pose model, read beats from the sheets.
- Measured spin hook kick at 30 fps: turn 4 f → chamber 2–3 → extend 3–4 → apex → sweep 4–5 (fastest) → T follow-through 5–6 → recover 6 → land 4 (~1.0–1.1 s).
- Retarget: the leg block = the shin (hip-to-foot ≥ 1.25 in a chamber); no knee to hook, so sell the hook with the crescent arc; the torso rolls away into a T (≤ 68°); the support foot pivots under the hip; the head spots and switches shoulders.
- **Airborne moves from parameter curves** (body yaw/pitch/roll, hip height, leg azimuth/elevation/length about the hip) sampled every frame; splining foot positions cuts chords under the hip. Unwrap yaw in metrics.
- Timing: a first pass came out 1.5–1.9× slower; for real speed, re-time beat for beat with a piecewise time warp, compressing coil, holds and recovery most (74 f, peaks 45–60°/f). The strike must be the fastest moment: every part peaks 1–2 f before impact; if a chamber peaks first, give it more frames and shorten the apex → contact sweep; scale head swings on every key, not some.
