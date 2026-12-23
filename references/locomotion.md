# Locomotion: runs, walks, idles, jumps, parkour

For a fast anime sprint, a change of direction, or a launch and stop, first read [rhythm and running](flow.md). The timings below describe an older in-place R6 run. Preserve the supplied or approved performance's own contact rhythm when it differs.

Measured from a combat-sprint reference and from exact KeyframeSequences of community R6 packs (Evade, HQ R6 Combat, haynob, BestRunAnimR6). Axes: Roblox (x right, y up, z back; forward = −z). Swing from vertical-down, + = limb end forward. Working example: `scripts/gen/run5.py` (the shipped run).

## Contents
Run / sprint · Other locomotion · Planted feet and soles · Idles and idle families · Jump, fall, land, running take-off · Parkour set

## Run / sprint
| Measure | Value | Notes |
|---|---|---|
| Cycle | 18 f at 30 fps = 0.6 s | in place; the planted foot's backward speed sets the game speed (15 studs/s) |
| Pitch | ~40° lean, never upright | **±1.5 oscillation (calm default, U21)**; a raw reference ±5 |
| Twist (yaw) | **±18°**, holds through a stride, flips in the passing frames | a smooth ±11° sine read as stiff |
| Roll | **±2–3° (calm default)** | a raw reference ±6 |
| Sway / surge | **±0.05 / ±0.05 (calm, U21)** | ±0.45 / ±0.22 was "too much"; a lopsided 0.16 sway reads as a limp |
| Bounce (runs) | **torso 0.19, head 0.23 studs**, matched to haynob Run(LowHP): highest at contact, lowest ~45 % into the step, quick rise then plateau, head lags slightly | 0.25 was "too much"; other loops keep bob ≤ 0.05 |
| Arm swing (U23) | **torso space +120..+136 forward, only −20..−63 back** (world ~+85 / −85 at a 40° lean); forward arm −20..−43° across the chest, back arm ~+13° out | BestRunAnimR6 Run1–3; a back swing of −82 torso (−122 world) rode high |
| Arm placement (U23) | forward arm **drops 0.5–0.6** and moves forward 0.35–0.85, shoulder end at mid-torso (−0.13..+0.13, rest 1.0); back arm **stays on the socket** (y ≈ 0, back +0.2..+0.75); sideways 0..+0.3 out, never inward | a back arm lifted 0.41 and a forward arm shoved 0.51 into the chest failed |
| Leg swing | **trailing −110..−115°** (past horizontal, U22) → knee-up +45–80°; planted +38 → −12 | Run(LowHP) −113..−115°, Run(V2) −129°; −80..−83° read as floating behind |
| Trailing-leg placement (U22) | leg top dropped ~0.45 below the socket and kept **under the torso** (fore-aft within ~±0.3 of the torso centre); foot end ≤ ~2 studs behind the torso centre, ~1.6 off the ground | reference +0.12 / 1.88; a leg top 1.13 behind with the foot 3.15 behind floated |
| Detach | 0.3–1.1 studs | separated but close: detach must not carry a limb away from the body |
| Head | counter-yaw 0.15 × torso yaw, ~−15° pitch vs the torso, half the roll, a frame late | |

**Hold, then whip:** limbs dwell at extremes for 5–6 f and cross the middle fast; the spacing bunches at the extremes, it is not a pendulum sine. The raw reference whips in 1–3 f (up to 80°/f), which read "a tad snappy"; **cap ~35°/f per part**: whips over 3–4 f, eased holds, staggered parts (legs lead, twist +0.5 f, arms +1 f). Extending an extreme (a deeper trail) breaks the cap: re-solve the curve as the closest periodic curve with |step| ≤ cap, an ease term and the planted frames fixed (`run5._capped()`, SLSQP; 54 → 31.9°/f). Arms too: the front/back abduction swap adds speed, so cap the arms at 30.

**Torso, calm but not stiff.** Channels move independently, each lagging foot contact ~1 f. Step phase `ph = ((f − contact) mod 9)/9`; `side = cos(2π(f − (mid-stance + 1))/18)` (+1 over the right foot).
- Pitch = 40 + 1.5·cos(2π(ph − 0.2)); surge (z, + back) = 0.05·cos(2π(ph − 0.1)); sway (x) = 0.05·side; roll = −2·side − 0.15·yaw; twist = the curve below.
- **Bounce:** torso height = the reference's torso-height curve (`run5.REF_Y30`) time-warped per step onto ours (the reference steps were uneven, 13/17 f: map contact → contact), lifted by the max over stance frames of (contact-solve height − curve) so no planted foot sinks; the head adds its own curve. The stance leg slides down on its socket by the difference (blended over ~3 f at the stance edges) so the foot stays on the floor. Non-run loops keep 15–20 % of the contact-solve height change (bob ≤ 0.05).
- **Measure bounce from the back view:** graph torso/head y, side x and roll for the reference vs ours with the reference time-warped to our contacts; ship the graph plus a back-view side-by-side.
- Stiff = pitch or twist locked, roll slaved to yaw. Too much (U21) = the body rocking or bouncing: cut sway, roll, surge and bob, not the twist or the limbs.

**Default curves** (right side; left = shifted 9 f with x/yaw/roll mirrored; f0 = right arm forward, right leg trailing):
```
ARM = [38.4,65.1,81.3,81.5,67.2,43.2,14.6,-13.9,-39.4,-60.4,-75.3,-83.4,-86.1,-81.9,-67.9,-46.6,-20.6,8.4]   # world swing, back half x0.7 then capped at 30
LEG = [-104.9,-112.6,-113.2,-104.2,-80.5,-49.5,-18.5,12.5,35.1,43.0,38,25.5,13,0.5,-12,-34.5,-62.0,-87.8]   # planted f10–f14
YAW = [17.6,18.3,17.9,16.7,13.4,7.2,0.1,-6.9,-13.6,-17.6,-18.3,-17.9,-16.7,-13.4,-7.2,-0.1,6.9,13.6]
```
**Detach** (torso space; s = ±1): arm with st = torso-space swing (world swing + pitch): `(s·0.08·max(st,0)/130, −0.5·clip((st+50)/185, 0, 1), −0.0045·st if st > 0 else −0.01·st)`, abduction 30° across × forward fraction and 12° out × back fraction. Leg `(0, 0.3a − 0.45b + passing lift, −0.85a − 0.95b)` with b = back swing / 112: on the back swing the leg **drops and tucks forward under the body** (down 0.45–0.49, forward 0.96); pushing it back (+z) made it float off behind. Rotations: torso `Ry(yaw)·Rx(−pitch)·Rz(roll)`, arm `Ry(0.5·yaw)·Rx(swing)·Rz(abd)`, leg `Ry(0.3·yaw)·Rx(swing)`.

**Contacts and height:** heel edge while the leg points forward, toe edge once it points back. Per planted frame the torso height h = −edge height, solved from the **stance foot only**, never the lowest foot; air frames interpolate h periodically + flight lift 0.02, then compress the bob and slide the stance leg. Leftover slip ≤ 0.25.

## Other locomotion (exact references)
- Evade Run 0.65 s, pitch 17–21°, twist ±18° flat-topped, bob 0.37 with V-dips at contact, arms −72..+115° with ±30° abduction, trailing leg held ~7 f. Evade Walk 0.9 s, pitch 7–11°, twist ±10°, bob 0.14.
- HQ Run 0.533 s, pitch 26–28°, twist ±26.5°. HQ walk 1.33 s, very calm.
- haynob Run(V2) 0.533 s; Run(LowHP) 0.5 s, pitch 31–36°, trail −115°, knee-up only +26°. Transitions: toRun 0.67 s, RunEnd 1.0–1.17 s (lean back to brake), left/right-foot versions.
- BestRunAnimR6 Run1 0.59 s pitch 21° (holds ~3 f at each arm extreme), Run2 0.67 s pitch 29–32°, Run3 0.53 s pitch 26–28°.
- Default R6 walk: hip-pendulum legs ±70°, 0.667 s; the Animate script plays walk/run at speed/14.5.
- **Walks and other movement use the same tucked back leg (U22)** scaled to the gait. An R6 walk can't plant at WalkSpeed 16: author walks around 10 and play loops at rate = WalkSpeed / authored speed.

## Planted feet and soles (U30, U33)
- R6 has no ankle, so a planted leg's fore-aft lean p is eased to p − 7·tanh(p/7) (`m1.SOLE_D`; taper the easing off between 10° and 22° of lean: full up to a 10° torso pitch, none from 20°); the leg top slides fore-aft instead (≤ ~0.25).
- Weight the easing by time on the floor, not foot height (`m1.plant_weights`: 1 while planted, smoothstep out over 8 f after lift-off, in before landing): a height-based weight stalled swinging legs and snapped at lift-off (jerk 37). Ease outward side lean only: inward easing crossed the legs. Modules that place planted legs themselves call `m1.sole_up` or their first frame pops against the stance. Result: walks went from 12–14 % to 35–38 % of planted frames flat mid-stance, stances 100 %.
- A rigid leg hung from the hip to a foot wider than the hip tilts sideways and stands on its side edge (a guard at 14°). R6 reference idles: sole within 3.8° (median, p90 9.5), leg tops under the hips. On a deep heel or toe rest keep the foot's yaw small, or the leg looks tilted from the back camera even with a level sole.
- Hips drop only 2 − √(4 − offset²) for a foot `offset` from its socket; a deeper sink pushes the leg tops into the torso, so widen the stagger instead. A foot shuffled along the floor counts as slide.

## Idles and idle families
- Breathing sine ~3.4 s, head bob ~0.07 studs (Evade 0.04), almost no sway; one fidget, not constant motion (out 0.6–0.7 s, hold ~2.5–2.9 s, back ~0.5–0.7 s, then a ~0.3 s still tail).
- **How the stock R6 `Animate` script switches idles** (read from the installed client's script): while standing idle it re-rolls only at a keyframe named exactly **"End"**, with a **0.0 s fade** (a hard cut); stopping from a walk also rolls the idle (0.1 s fade). Weights come from `Weight` NumberValues (none = 1). Re-rolling the clip already playing changes nothing. Almost every pack clip ends on a keyframe named "Keyframe", so its fidget never shows.
- So every clip of an idle family (base, fidgets, emotes that return to it) starts on the base's frame 0, loops end on it, `Loop = true`, and the last keyframe is named "End" (`studio/clip_to_luau.py --end`, `studio/rbxanim_to_json.py --end`). Gate: `critic/idle_family.py`. A custom animate script may crossfade instead: a design choice for the game.
- Personality idles and how to make them read in game: `weapons-and-stances.md`. Fidget blocking passes: `scripts/gen/gs_fidget_*.py`.

## Jump, fall, land, running take-off
- References: Evade Jump 0.417 s ends on the Fall pose; Fall 1.65 s, arms overhead, slow pedal; haynob Land(lite). There's no stock Land slot: the game plays Land on touchdown.
- A floor rule that keeps planted feet on the ground also cancels a crouch or a landing dip and bobs the fall: build airborne clips without it. Check torso translation pops separately (angular metrics can't see them).
- **Running take-off:** the press can land on any run frame, so blend the take-off in over the still-playing run with a **smoothstep weight over ~0.37 s**, picking the left or right take-off from the run's phase. Roblox's own linear `Play` fade from the run into a jump fails U3 at every length (a 154° gap).
- Landing depth vs clipping (U8) is the animator's call: show both.

## Parkour set (`scripts/gen/pk_*.py`)
16 clips: idle, walk, sprint (= the run), crouch idle/walk, slide start/loop/exit, jump/fall/land, wall cling, wall jump (+ hang), ledge hang + climb. WalkSpeed 10, SprintSpeed 20.
- R6 collides with Torso + Head only, so crouch and slide lower the hitbox through the clips (crouch top < 4.6, slide < 4).
- The movement script's ledge numbers must equal the clips' geometry.
- Aim limbs along world directions (`pk_base.aim`, `arm_to`, `leg_to`); place planted feet by simulating the leg (`place_foot`): the pose model aims a planted leg from its floor target and then lifts it by its corner. A whole-body floor lift silently cancels authored drops: fix the limb path instead.
- Limb blocks are 1 stud thick, so a hand or foot on a wall is pushed out until it only touches (`touch()`).
- A fade into a clip whose root the script just turned 180° spins the body: no fade there. A one-shot's last frame must equal the loop playing under it.
- Reference numbers: sprint 0.6 s twist ±16°; roll 0.67 s (4 f anticipation, flip in ~6 f); wallrun = sprint + 15–25° roll; slide = a held pose (side-on, leaning back ~47°).
