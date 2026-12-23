---
name: xyzin-r6-animation
description: Use for Roblox R6 character animation, even vague requests ("make a cool run", "a sword combo", "a dash", "an idle with attitude", "match this animation"). Blocks a reference near 1:1 (its keyframes carried into an R6 pose model and graphed channel by channel), adapts it to R6 and the house style, checks it with QA gates, and exports through Blender and RBXMonkey or straight to a KeyframeSequence.
---

# Xyzin's R6 Animation skill

**The core: block a reference near 1:1.** A reference's keyframes are carried into the pose model (`scripts/ref/carry.py`), graphed against ours channel by channel (torso within ~2°, limbs within ~10°), and changed only where a house rule, an R6 limit or the game needs it, with each change named on the graph. From video, the timing is matched and the poses are blocked by eye.

A workflow, a toolkit and measured numbers for R6 player animation, built over many rated versions of runs, M1 chains, kicks, dashes, slams, weapon sets, personality idles, parkour, emotes and dances. Everything here was measured from reference animations, taken from the Roblox docs and community guides (Jespone's Guide to Animations on the DevForum), or learned from ratings. **Don't invent rules:** if something isn't covered, measure a reference or look it up, and record where the number came from.

**House style.** `references/house-style.md` holds the taste defaults (U1–U36: calm torso, detached limbs, flat soles, upright stances, no shake after contact...). Read it before authoring anything. They came from one animator's ratings; the person you're working with may tune them, and their ratings win.

## Setup
- **Toolkit:** `scripts/` in this skill (Python 3 + numpy, scipy, matplotlib; ffmpeg for previews). It never writes inside the skill: outputs go under a work folder (`R6_WORK`, default the current directory). Commands below write `scripts/...` for `<skill>/scripts/...`: run them from the work folder. Layout: `scripts/README.md`.
- **For Blender export (optional):** Blender 4.2+ or 5, an R6 control rig (built and tested on Aeresei's R6 IK+FK rig), RBXMonkey. Without Blender, `scripts/gen/rbx_export.py` writes a KeyframeSequence `.rbxmx` that Studio imports directly.
- **Roblox Studio** with an R6 test place for playback proof. Best setup: the Claude desktop app with the Blender and Roblox Studio connectors, so Claude keys the rig, bakes and play-tests itself (README, "Use it the way it was built").
- Units are studs. Roblox axes: x right, y up, z back (forward is −z). Speeds are degrees per 30 fps frame (°/f) measured on 60 fps samples (`references/review-and-qa.md`, Units).

## Start every session
1. `python <skill>/scripts/selftest.py` → must print **ALL GOOD** (it builds the shipped clips and checks their gates; about a minute). If Blender is in use, run the Blender smoke test once (`references/blender-export.md`).
2. Read the latest ratings and the drills log before acting on a chat summary: the notes carry the specifics.
3. **Don't re-derive the generator, exporter, solver or bake:** start from the closest module in `scripts/gen/`.

## Every request
1. **Classify:** locomotion loop, one-shot action, movement skill (it needs a gameplay function that moves the character, not just a clip, U24), emote or dance, weapon set. Pick the Animate slot or the priority. It's for a player character: it must play on a stock R6 through its Animator.
2. **Reference:** `python scripts/ref/library.py find <category>` if the person has a library; otherwise ask for a KeyframeSequence (best: `scripts/studio/export_keyframes.lua` gets it out of Studio), a Mixamo clip (`scripts/blender/mixamo_sample.py`), a video, or block from the numbers here. **Graph its channels before choosing poses** (`ref_graph.channels`): contact sheets alone mislead.
3. **Block from the reference.** Studio clips: carry its key poses near 1:1 with `carry.keys(carry.frames(clip), [(ref frame, our frame), ...])` and put house timing around them (`dash2.build`). Video and Mixamo: block the poses by eye, R6-styled, pose to pose (U26). Never drive limbs from a pose tracker, mocap or a fitted skeleton.
4. **Author a `gen/` module** from the closest example (table below), then spline.
5. **Graph ours against the reference (U25)** with `ref_graph.plot` / `rms` over the matched window, and name every deliberate deviation on the graph. Ship the graph.
6. **Gates, then a fresh critic** (`references/review-and-qa.md`): `python scripts/critic/critic_tools.py <module> <outdir>`. Stop at "ship" or after 3 rounds.
7. **Export:** `python scripts/gen/export_bl.py <module> clips.json --suffix _vN` → key the rig and bake (`references/blender-export.md`), or `rbx_export.rbxmx(...)` for a direct `.rbxmx`.
8. **Previews:** 3/4, side and the in-game back view (the Roblox follow camera: 70° vertical FOV, 15° down, 8 studs behind the head), one-shots at normal then half speed. With Blender: `bake.render`; without it: `critic/r6render.render_clip(frames, weapon_fn, out.mp4)` renders the same three views.
9. **Prove it plays** on a stock R6 in Studio with its gameplay code (`references/dashes-and-in-game.md`). Deliver one clip per move (or per chain cut) named `_vN`; keep old versions.

**Two speeds.** A single clip asked for quickly gets the quick path: closest module → gates → one critic round → `r6render` preview → `.rbxmx`. Sets, shipped moves and anything reference-matched get the full loop. Say which path you took.

## Vague prompts
1. Classify and find a reference. When nothing fits, block poses from the R6 technique below and get approval before polishing.
2. Measure, author, graph, gate, critique, preview.
3. Keep a drills log: every version, what changed, why, and how it was rated.

How the runs went, as a guide to the feedback to expect: a first run from sprint curves with full sway and bob was "too much swaying"; v2 calmed the torso and was wired to sprint; v3 tucked the back leg under the body; v4 matched the reference's bounce from the back view (RMS 0.003); v5 lowered the arms and kept them connected. A dash from contact sheets read wrong; converting the reference's keyframes fixed it. A dance from pose tracking was rejected; hand-blocking it from contact sheets, timed to the beat, was approved.

## Pose model (`scripts/gen/m1.py`)
- **Pose keys over groups:** torso `T` [yaw, pitch (+ forward), roll, x, y, z], head `H` [yaw, pitch (+ = chin up)] relative to the torso, each arm `LA`/`RA` [swing, inward, twist + a detach offset], each leg `LF`/`RF` (a **foot target** x, y, z, yaw, solved to a leg block).
- **PCHIP through the keys** with flat lead-in and lead-out. Never chain per-segment eases: velocity jumps at keys read as snappy. Loops: a periodic spline (`m1.Loop`), with lags wrapped modulo the cycle.
- **Never copy a key's limb groups unchanged into the next key:** PCHIP gives zero slope there and the whole body freezes for a frame. Give follow-through keys small continuing deltas.
- **Build flags:** every `gen/` module declares `M1_FLAGS = dict(SMOOTH=..., NO_INTRUDE=...)` once, after any star import; `m1.build()` applies the caller's flags. Build another module's clips inside `with m1.using(mod):`.
- **Leg solver:** block from the foot target toward the hip socket (±0.5, −1, 0), sliding to absorb length; planted feet lifted so the lowest corner sits on the floor. Stepping feet need y ≥ 0.35.
- Procedural loops: curves for one side, the other by a half-cycle shift with lateral signs mirrored.

## R6 technique (core)
- **The leg block reads as the shin, the arm block as the forearm.** Swing legs straight from the hip (a bent-knee heel kick looks broken). An arm swung forward and dropped half a stud, shoulder end at mid-torso, reads as a bent elbow with the fist in front of the chest.
- **Detach limbs** (translate as well as rotate) 0.3–1.1 studs where the style calls for it, always toward or under the body, never carrying a limb away from it.
- **Crouch without clipping:** the leg block is 2 studs from the foot target, so hip-to-foot under 2 pushes it into the torso; keep the torso higher or angle the leg.
- **Soles:** a planted leg touches the floor with its whole bottom face, its heel edge (leg pointing forward) or its toe edge (leg pointing back), never a side edge. Keep stances narrow so rigid legs stay level.
- R6 has no ankle, knee, elbow or wrist: name the limits on the clip when a reference move can't be copied (crossed legs cut into each other, a deep crouch becomes a split squat, a one-block torso can't fold like a spine, Tool.Grip fixes the blade-to-arm angle).
- Arms hanging from a leaning torso swing back by the lean: author arm angles in world space.
- **Jespone's 12:** squash and stretch, anticipation, staging, pose to pose, follow-through and overlap (everything but the root), slow in and out, arcs, secondary action, timing = spacing, exaggeration, no twinning, appeal.

## Speed and timing defaults
- **Peak ≤ ~35°/f per part, jerk ≤ ~15**, zero speed at the start and end of one-shots, loop seam key N = key 0. Lift the cap only when real speed or snap is asked for (then match the reference's speed beat for beat).
- **"Too slow" usually means dead time** (holds, slow settles, full returns to stance), not slow strikes. Wind-ups may stay slower than strikes for game balance.
- The strike is the fastest moment: every part peaks 1–2 frames before impact.

## Where the details are
| File | Read it for |
|---|---|
| `references/house-style.md` | the U rules (taste defaults) and how to tune them; read first |
| `references/locomotion.md` | runs, walks, planted feet, idles and idle families, jumps, running take-offs, parkour |
| `references/attacks.md` | M1 chains, kicks, flow chains, hit reactions and blocks, heavy-weapon slams, attack QA |
| `references/weapons-and-stances.md` | weapon sets from Mixamo (grip, aim, guard, back mount), personality stances and idles, movement sets, wands |
| `references/dashes-and-in-game.md` | dash poses and the dash function, skill binding, sprint, Studio import, the stock R6 play test |
| `references/video-and-reference-numbers.md` | building a reference library, working with packs, measuring video, dances, emotes, real-life moves |
| `references/review-and-qa.md` | units, QA gates, the critic loop, ratings, blind spots, metric pitfalls |
| `references/blender-export.md` | the rig, the exact solve onto its controls, baking, RBXMonkey, previews |
| `references/roblox-api-and-debug.md` | Animator API, priorities, KeyframeSequences, R6 joints, debug checklist |
| `references/ratings-template.md` | a ratings board layout for the feedback loop |

## Example generators (`scripts/gen/`)
| Move | Module |
|---|---|
| M1 chain (rated 8/10) | `combo8.py` (helpers in `combo2`–`combo7`) |
| Kick chain (7/10) | `kflow7.py` |
| Real-speed spinning hook kick (8/10) | `kspin3.py` |
| Action run (approved) | `run5.py` |
| Running cross, out of the run | `dash1.py` |
| Directional dash framework (the carried-pose limb model) | `dash2.py` |
| Carry a reference's poses near 1:1 | `../ref/carry.py` |
| Heavy-weapon slams and jump slams | `slam2.py` |
| Greatsword set, personality idles, movement set | `gsword.py`, `gs_*.py`, `gs_persona_*.py`, `mv_*.py`, `move_set.py` |
| Parkour set | `pk_*.py` |
| Emotes | `cmd_presence.py`, `charge_cry.py` |

## Learning from feedback
Record every new lesson in the matching reference file with its source (a measured clip, a doc, or a rating), every new critique as a U rule in `house-style.md` with its gate, and every version in the drills log. A new proven move gets a `gen/` module and a selftest line.
