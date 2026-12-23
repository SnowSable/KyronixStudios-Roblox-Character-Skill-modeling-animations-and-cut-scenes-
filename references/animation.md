# One character workflow, two motion rigs

## Choose the actor first

Use the same reference sheet, part approvals, hair, ink and garment workflow on both. Fit the pivots to the actual silhouette. A smooth sleeve can hide either skeleton. Inspect each actor independently, including both fighters in a mixed cast.

1. For Studio use a neutral clone. Run `local kind, joints, extras = require(kit.Rig).inspect(clone)` and use the floor-aligned measurement in [Studio import](assembly.md). Save only the first return of Rig.measure as MotionBind.json. Compare the body graph with Humanoid.RigType when present. Inspect the extra parts separately for grip, hair, armor and loose layers. Keep active Motor6D or kinematic AnimationConstraint links. Resolve disabled, duplicated, mixed, force-driven or missing links before export.
2. For Blender inspect one armature per call. The optional second and third arguments after the output path select an object and a JSON dictionary mapping actual bone names to body names. The root can be implicit. Check the world rest matrices and scale. This report does not contain measured footwear or a Roblox bind. For fitted projects use parts_export.py and its Studio/MotionBind.json.
3. Validate the measured bind. The floor frame uses +Y up, +X actor right and -Z forward. Check a small elbow and knee bend against the character. Confirm hand, heel and toe positions after fitting shoes and sleeves. A changed body, boot or pivot invalidates the previous contact solution.

```sh
blender -b --factory-startup --disable-autoexec Character.blend --python-exit-code 1 -P studio/inspect_armature.py -- Rest.json
python studio/rig_profile.py MotionBind.json
python studio/build.py Work --bind MotionBind.json --moves StrideWalk,SprintBurst,SlideDodge,Brace --look natural
```

Auto picks the measured graph. A conflicting explicit --rig fails. Without a measured bind the build CLI makes both demonstration skeletons by default. For a new single actor without a rig preference choose R15 explicitly. Use separate fresh output roots for different measured subjects. Supply the actor to Playback so the event rig is checked. Do a round trip on a Studio duplicate before claiming in-engine readiness.

## Direct the performance

Define the intention, line of action, support foot, gaze, contact, release and recovery first. Use separate rig tracks for the same dramatic beats. Lead a change of direction with the eyes and chest, load the planted side and bank through the turn. Reserve the widest shape for the accent. Let the next motion begin during recovery.

| Beat | R6 | R15 |
| --- | --- | --- |
| Sprint and brake | Keep the approved SprintBurst and SprintTurn as baselines. Compress, lift past the hip and drive backwards in the travel plane. Use a short shoulder or hip translation with a visible return. | Lower and shift the pelvis over support. Counter-rotate the waist, swing opposite arms, fold the knee under the hip, extend to catch and roll off the boot. Preserve the independently timed push. |
| Strike or guard | Aim the entire arm from the shoulder, guide reach with a small offset and settle the seam. | Drive from the floor through hips, waist and shoulder. Let elbow then wrist follow. Aim at the contact point and pin the off hand to the prop through the hold. |
| Flip and kick | Stage the tuck with intersecting silhouettes separated in depth. Check the lowest boot and land with a clear compression. | Curl through the waist, fold knees, lead with the head, spot the landing and open before contact. Carry full turns in sampled keys. Keep airborne motion on its arc. |
| Injury | Lower the center, protect the chest and sink onto an uneven stance. | Hips yield, shoulders close, wrist rests against the wound, head drops after impact. Hold a breath, then recover in stages. |
| Environment | Use a purposeful lean and measured limb reach. | Solve against the actual tread height, grade, ledge edge or wall plane. Set palm and boot targets and stable poles. Move the body to restore reach before stretching a joint. |

Use /natural or /realistic for smaller shapes, /agile or /snappy for a shorter trailing action, /heavy for longer follow-through, /smooth for softened accents and /anime or /extreme for wider poses. /cinematic still needs a clean fixed view. Keyed R15 poses use these response profiles. Authored Flow tracks and retained takes have their own timing. Edit their actual controls. Keep wind off unless requested.

Start with the vault Animation/Guide. For a bespoke move edit the .motion.json, then rebuild with --source and --moves NewName. The steps controls use seconds per step, forward length, lateral travel, rise per step, slope in degrees and lift, scaled to leg length. They own the path. Retime steps uniformly. Re-author impulses for airborne retiming. Use [performance tracks](performance.md) for target keys, contacts and rig overrides. Wall, ledge and weapon exercises are pose starters. Supply the actual contact surfaces and prop sockets for the shot.

## Reconstruct a reference

Use timing.py and cycle_study.py to locate every support change and inspect native frames around fast events. Remove camera motion from actor travel, review depth from other views and record camera-corrected XYZ landmarks. The vault Animation/Landmarks.json is a short synthetic arm lift. Keep the first sample at zero, increasing times in seconds and marker times on samples. Mark Neck, Crown and bilateral Shoulder, Elbow, Wrist, Palm, Hip, Knee, Ankle and Toe. Use support arrays of Left and/or Right for flat grounded holds. Leave them empty in flight. Split shots at cuts.

```sh
python studio/landmark_motion.py Landmarks.json MotionBind.json Lift.motion.json
python studio/build.py Review --bind MotionBind.json --source Lift.motion.json --moves Lift
python studio/comparison_reel.py "VAULT/Animation/Practice" Views.mp4 --moves Jog Brace --angles 0 -45 -90 180 --speed 0.25
```

Run the fit separately on each target bind. The solver carries roll forward through straight poses and reports short inferred gaps up to 0.15 seconds between observed endpoints. Review inferred frames, support residuals and any obstructions. Correct roll, depth and grounded foot roll by hand where ambiguous. Keep original timestamps. A retained capture requires its own original bind. Use the landmarks or editable curves again to retarget. The comparison renderer uses the paired training bodies only.

## Approval

- Inspect Checks.json, including calibration, review, poseCheck and bodyReview. Compare body height, foot drift, wrist speed, abrupt joint turns, contact timing and repeated loop seams. Scrub any bend reversal, palm penetration or quiet balance candidate. The volume-weighted center and foot bounds are approximations for quiet level ground. Moving leans and airborne actions need visual review.
- Fit clothing at deep squat, high reach, cross-body guard, shoulder roll, kick and landing. Check collars under the jaw, cuffs, waist gaps and boot clearance from front, profile, rear and overhead. To sample cloth collision, add a clearance field on the owning bind link, e.g. `"clearance":{"Head":[[0,4.1,-0.32]]}` for a collar on UpperTorso. Use measured points in neutral floor space and the target link name. The check uses inner boxes. Inspect the actual mesh for clipping.
- Replay at full speed, half and quarter speed. Keep contact readable without cuts, shake or effects. Check controller displacement exactly once, marker delivery and reset in Studio. Report offline review and live playback separately.

Roblox interface references include [Humanoid](https://create.roblox.com/docs/reference/engine/classes/Humanoid), [Motor6D](https://create.roblox.com/docs/reference/engine/classes/Motor6D), [AnimationConstraint](https://create.roblox.com/docs/reference/engine/classes/AnimationConstraint) and [Pose](https://create.roblox.com/docs/reference/engine/classes/Pose).
