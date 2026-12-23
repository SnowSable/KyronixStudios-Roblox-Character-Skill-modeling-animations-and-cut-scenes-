# Expressive modeling and animation

Use the character's brief to choose energy. A small idle, a heavy landing and a rapid airborne exchange need different timing. Keep the same steps for a single gesture, a combo or paired choreography.

## Model for the pose

- Block the silhouette on the real hierarchy. Set limb lengths, shoulder centers, hip height and the boot plane together. Test each part at rest, fully raised, crossed, tucked and extended before detailing it.
- Inspect the underside of the jaw, the collar against the turning head, the back of the hair, inner deltoids and sleeves, cuffs and palms, crotch, upper thighs and boot tops. Close hidden faces. Round the garment rim, paint the inside and bind each rigid layer to its moving support. Keep ink shells from bridging joints.
- Test support changes on the fully dressed actor. Use `python studio/parts_export.py ACTOR` on a fitted painted project. Its Studio/MotionBind.json includes actual shoe hulls, heel and toe estimates and palm estimates. Check against the visible mesh. A held weapon or a hanging accessory can skew extrema. Correct the motion bind in a working copy. Use `--bind MotionBind.json --rig R15` or R6 for that actor.
- Preserve the hierarchy and joint axes. Work from pelvis and support through chest, shoulders, limbs and gaze. Check the silhouette with and without clothing after every major change.

## Study and block

Survey at 15 fps. Inspect every source frame across anticipation, contact and changes of direction. For a comparison video use one panel at a time. Example for a 1920 by 1080 four-panel source with an occupied upper left panel, using inclusive zero-based ranges.

```sh
python studio/study.py reference.mp4 Study --crop 960 540 0 0 --frames 465 488 --frames 774 797
```

Mark the leading body part, direction of weight, stance foot or airborne arc, reach point, opponent response and last unobscured frame. Ignore camera roll, flashes and cuts when estimating travel. A single view cannot measure joint separation. Separate observations from choices. For each performer sketch the large poses first, remove twins and tangents, then add passing positions. Preserve deliberately fast changes. A six-frame hold at 60 fps can let one shape register while a loose wrist or trailing foot moves. Choose the duration by playback.

## Author

```sh
python studio/build.py Work --rig both --moves TurnKick,Breakfall,SlipCounter,Rush,Brace,Orbit --look anime
python studio/build.py Variant --rig R6 --moves Strike --source Work/R6/TurnKick.motion.json --look extreme
python studio/duet.py Pair
python studio/pose_reel.py Pair --proof
python studio/pose_reel.py Pair
```

The last three commands make plain and fitted training pairs and a fixed-view local review. Add `--blender PATH` to duet.py for editable training rigs. The reel requires desktop OpenGL. The two roles have different origins. Apply the second origin from each pair's Checks.json relative to the first at floor level and use one shared start time. The fitted study has its own proportions. Use the matching animations, kit and Pieces.glb together.

Use these as editable examples. For a new performance author the 17 channels in [character production](characters.md) plus the following optional fields in the motion JSON. Keep existing clip files as baselines.

- `performance: true` pins authored keys, track keys and markers to exact times. FPS sets the maximum spacing. Use timestamps for playback. `path` takes [time,x,y,z] travel samples relative to the origin. Choose a path, flight or ordinary travel. Keep the controller separate from the animated root.
- `rigs.R6` and `rigs.R15` override corresponding top-level fields in full. Put the rig-specific tracks, target tips and holds here. Shared keys and marker times carry the rhythm. `tracks` maps exact body names to channels. Each channel has two or more [seconds,x,y,z] keys, strictly increasing and finite. It holds its endpoint values. Use explicit zero keys to release an accent. Repeating a value gives a plateau. Keep turns unwrapped through 360, 720 and beyond, and key passing poses often enough to retain direction.
- `rotation` replaces local Euler angles in degrees (Y, X, Z application order, written x,y,z). `add` layers a local rotation. `offset` translates a rigid R6 limb in its parent's bind axes as a fraction of measured length, or the pelvis as a fraction of bind height. Arm scale falls back to shoulder-to-torso height times 1.8 without palm measurements. R15 articulated limbs rotate about their fitted joints.
- `holds` entries specify span [start,end] and joints to freeze in parent space. Hold the important shape, then add a release breakdown to prevent a pop. `accents` annotate intentional fast turns and offsets with span and optional joints. They never waive hard rotation limits.
- `pace` maps look names to [source time,destination time] pairs covering both endpoints. Pin contact times, then shift the chamber and release. `posing.warp` transfers multi-beat timing across tracks, holds, supports and goals. Re-author ballistic flight separately. Never retime only one performer of a locked exchange.
- `plants` entries use side Left or Right, span, point center, heel or toe, and optional release fade in seconds. They hold horizontal support relative to the start of the span. Sequence supports one at a time. For a single full-length pivot set `levelSupport` true to level that boot, follow the yaw and correct the free leg. For a moving pivot split heel and toe spans or animate a foot goal. Check vertical drift explicitly.
- `targets` use side, limb arm or leg, span and fade. Use a static target or targetKeys, plus pole or poleKeys for R15 and optional orientation or orientationKeys (xyz degrees). Vector keys use the same time format. Set tip to the actual bind-space palm or sole point for contact, required for R6. Without a tip the R15 target controls the wrist or ankle. Space world compensates for path travel in the actor's start frame. Use local with follow for a moving object on the same actor. Solve the dominant limb first. Convert a partner point into the actor's start frame before keying it.

Example R6 track inside `rigs.R6` for a strike at 0.25 s.

```json
{"tracks":{"Right Arm":{"offset":[[0,0,0,0],[0.18,0,0,0],[0.25,-0.04,0.02,-0.08],[0.4,0,0,0]]}}}
```

## Direct each rig

**R6**. Slide the shoulder forward and across the chest, lead with the hips and open the opposite arm. Tuck the trailing leg inward, then extend it through an arc. Try 5–10% of limb length on accents. A little visible separation is allowed for a stronger silhouette. A translated pivot can still be buried in the sleeve. Inspect it from the rear and the side. Keep Motor6Ds connected and return smoothly. Do not give the rigid limb an elbow or a knee.

**R15**. Initiate with the planted heel or toe and pelvis, counterbalance at the waist, delay the chest, then unfold the elbow or knee. Key UpperTorso explicitly when a knee bend should leave the chest independent. Keep the head tracking the partner and let the hand or ankle finish last. Set separate pole directions and blends on each side. Change the stance if a target is unreachable. Preserve bone lengths.

**Chaining**. Inspect Rush for the release of the jab becoming the load for the cross. Carry the outgoing velocity, supporting side and balance into the next pose. For separate clips use `pose_check.seam(left_frames,right_frames,h)` to compare local angles, offsets and angular velocity. Correct discontinuities with a shared passing pose and match controller path endpoints separately. Inspect elbows and wrists even when the hands align.

## Approval

Read Checks.json for planted drift, contact residuals, peak speeds, peak times, offset size and loop seams. Offsets measure pivots, not visible gaps. Inspect the actual meshes for clipping. Resolve flags or document intentional accents. Compare dark silhouettes in fixed front, side, rear and three-quarter views at normal and quarter speed. Check that impact is readable, the free limbs trail, the feet stay planted until release, and joint spacing survives export. Use the exact actor and its measured bind for the final Studio check. State which environments were actually tested.
