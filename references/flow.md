# Rhythm, acting and footwork

Use these examples as movement studies. Fit the body, footwear and rhythm to the current character. Start a new output directory for each bind. Commands run from the skill root.

## Pick a performance

| Brief | Source | Inspect first |
|---|---|---|
| Low, fast anime chase | `Sprint` | Shoulder opposition, quick pass and high trailing heel |
| Go from stillness to speed and stop | `SprintBurst` | The loaded hip, departure, short braking step, two-foot recovery |
| Carve a corner | `SprintTurn` | Eye line leads, chest banks inward and boots change heading |
| Deliberate high front drive | `Drive` | Front boot clears the root for a specific accent |
| Chest injury | `Wince` | Palm protects the ribs while the torso folds over the support |
| Crouch or spring | `Coil` | Hip drop, heel contact, counterweight and rebound |
| Obstacle or air transfer | `VaultStep` | Impulse, change of lead, arrival and compression |
| Gesture and reaction | `Signal` | Gaze anticipates shoulder, wrist follows the hand |

```sh
python studio/library.py find "run"
python studio/build.py Studies --rig both --moves Sprint,SprintTurn,SprintBurst,Wince
python studio/running.py Curve.motion.json --steps 8 --heading -40 --turn 80 --lead left --speed 1.08
python studio/build.py Fitted --rig R6 --moves Curve --source Curve.motion.json --bind Actor/MotionBind.json
```

`running.py` writes editable curves for both rigs. Positive yaw turns from −Z toward −X. Step count is even because one cycle needs both leads. `--spacing` controls planned studs per catch. Read the actual fitted travel from the events path. `--speed` changes cadence. `--lift` scales flight height. A turn finishes on the new heading and plays once. For a sharp reversal, plant, compress, turn the hips and relaunch. Rebuild for each target's own measured bind. Use the companion vault's measured Flow folders for the ready-made review reel.

## Measure the reference

1. Separate distinct scenes and normal speed from slow replay. For a split comparison, crop one panel. Record visible soles, hip height relative to the floor, shoulder slope, chest pitch, gaze, foreshortening, travel, grips and occlusion. Flag the exact first touch, load minimum, push, pass and next catch. Mark any hidden poses as inferred.
2. Use the timestamps and the full set of frames around the transfer. An overview sampled at 10–15 fps can miss the entire action. A moving camera or different field of view can resemble a stride change.
3. For a steady repeating excerpt, measure image recurrence. The example uses source frames 0 through 79, followed by a slow replay through frame 271. The crop is x, y, width, height in source pixels. Substitute the actual interval and panel. Use `timing.py` for action without stable repeats.

```sh
python studio/timing.py Ref.mov Evidence --frames 0 30 --every 1
python studio/cycle_study.py Ref.mov Cycle --frames 0 80 --slow 80 272 --crop 0 78 576 362
```

Check the two rows of each phase sheet. The pink labels mark abrupt changes in surface detail that need inspection. A shorter repeat can be the opposite foot in a similar silhouette. Confirm the actual lead, then inspect the replay phase offset and timestamps before mapping beats. A static crop, a transition or a translated camera can invalidate an estimate. Re-crop, choose a cleaner interval or measure by hand. These tools measure image timing. They cannot resolve hidden joints or camera depth.

## Preserve the sprint's intent

The low sprint uses a 16-frame cycle at 30 Hz. Local frame 0 catches on the right, frame 8 on the left. The two push intervals in the R6 study end at 3.90 and 10.98. Passing beats at 4 and 11 are deliberately asymmetric. The underlying R6 study starts one frame before its source panel. Two white strokes covered those passes, so the clean arcs bridge the poses on either side. Use these numbers only for this performance.

- Load through the supporting boot. Show the push and short unsupported interval. The **rear** sole can pass hip height. Keep the front boot beneath the hip for this run. At contact, advance the lead leg toward the path and send the arm on that side back. Rotate the torso independently. Check front and profile through the exchange. Sideways boot swings usually come from applying torso yaw to the stride.
- In `SprintBurst`, load on 8 and launch on 11.7. The first running contact is on 16. Brake on 48, absorb on 57 and settle near 67. Lift the passing foot through the stop, then catch the remaining weight with both feet. Let the head and arms finish after the hips.
- For R6, preserve rigid limb geometry. Open a shoulder or hip in the direction of reach, using its measured socket. Inspect the garment edge and the visible joint on the actual camera. Return smoothly or carry into the next matching contact. For R15, animate hip and waist opposition separately, flex the knee through recovery, roll through the ankle, direct the elbow and delay the wrist. Keep the joints connected.
- For a pain reaction, identify the affected side. Sink and shift the pelvis first. Bring the ribs toward the guarding hand, lower the chin after impact, then let the free arm counterbalance or brace. Hold tension with breath and small changes in pressure. Recheck from a camera that cannot hide the supporting foot.

## Edit curves

`flow.rate` sets source frames per second. `end` is the inclusive last frame. All flow times use frames, including fractional keys and `samples`. Top-level markers and `posing.warp` anchors are in seconds. Use `rigs.R15` for the full articulated override. Resolve the rig with `posing.resolve` before editing a single pass.

| Track | Row after the frame number |
|---|---|
| `channels.travel` | x, y, z in studs. Grounding, plants and air refine this path. |
| `basis`, `body`, `head`, `waist` | Pitch, yaw and bank in degrees. The head follows its chest. `tilt` adds a local shoulder slope. |
| `RA`, `LA`, `RL`, `LL` | Swing toward +X, depth toward +Z, twist, flex. Use zero flex for R6. On R15 add `Tip` channels for hands and feet. |
| `stride` | Give each interval a `span`, `heading` keys and limb tracks of forward pitch, splay, toe twist and flex. Heading also drives the lane test. Match it to the travel direction. |
| `release` | R6 keys give x, y, z and extension along the limb, as fractions of measured length. Use `space` of `stage` or `local`. Specify a budget, returning to zero unless the motion explicitly continues. |
| `stance` | Name supporting `sides`, a `span`, fades and anchor. `point` set to `roll` tracks the changing contact on the actual sole. `load` compresses in leg lengths. A `swingClearance` curve reserves minimum free-boot height during single support. |
| `air` | Give the frame span from release to catch and the apex height in studs above the line joining them. |
| `brace` | Fit a hand to its support with the dressed hand hull or an explicit palm landmark. Check the elbow pole on R15. |

The solver preserves authored beats, adds samples during quick turns and checks under-floor interpolation. Use `flow.samples` at exact cut and contact frames. Matching cyclic channels use a shared slope through the seam. For a nonuniform retime, preserve every planted interval, exchange, target span and partner contact together. Recheck gravity and support after retiming. Re-author impulse-driven flips when changing flight duration.

## Read the result

Open `Checks.json`. Inspect `minBetween`, `poseCheck.stances`, `runs`, `releases` and `flags`. A rolling boot can translate while the same patch of sole holds the ground. Review `rollSlip`, `soleError` and the other boot's `freeFoot.slideStuds` independently. Run checks flag a slide over 0.06 studs inside the declared review span or an explicit clearance commitment. A deliberate skid elsewhere still appears in the measurements. Confirm where friction returns. Verify fixed views before adding the shot camera.

Keep `Sprint` clean by default. With an explicit request for wind, `Playback.start(track, clip, {actor = actor, runWind = true})` adds short local marks at `Exchange_R01` and matching cues. Pass the existing movement controller as `move` for travel. `windScale` changes their size. For a directed take, use `runWind = {Runner = 1}`. Stop on cancellation. Keep only one owner of displacement. Inspect [staging and review](direction.md) for a retained loop, camera work and final comparisons.
