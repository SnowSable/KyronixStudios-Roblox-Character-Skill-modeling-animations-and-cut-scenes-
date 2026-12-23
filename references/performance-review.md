# Partner motion review

Run `python studio/performance_review.py Take --fps 60` from the skill root. For a custom build, call `performance_review.report(d, fps=60)` after applying all pose and camera changes to the Director. The command loads the saved take. All authored frames use the rate in `Direction.json`. Set `--fps` to the delivery frame rate for the cut check.

The reviewer samples fitted R6 and R15 poses at 120 Hz using measured soles, a flat floor and each actor's standing head pivot height. Start with a clean side view and effects muted. Check each warning against the dressed characters at full speed and frame by frame.

## Declare intent

The optional `performance` object in `Direction.json` can describe specific beats. Use actual cast names and the corresponding rig joints. R6 uses `Right Arm` where R15 uses `RightHand`.

```json
{
  "performance": {
    "windows": [
      {"watch":"Lead","target":"Counter","start":8,"end":46,"swaps":0,"label":"Pursuit"}
    ],
    "plants": [
      {"actor":"Lead","foot":"Left","start":16,"end":20}
    ],
    "floor": [
      {"actor":"Lead","foot":"Left","frame":20,"kind":"push","fx":20,"audio":20}
    ],
    "events": [
      {"actor":"Lead","target":"Counter","joint":"RightHand","frame":12,"kind":"miss","tell":"dip","result":"evaded"},
      {"actor":"Lead","target":"Counter","joint":"RightHand","frame":32,"kind":"body","tell":"dip","result":"landed","force":[1,0,0]}
    ],
    "allow": [
      {"actor":"Counter","start":37,"end":41,"kind":"pivot"}
    ]
  }
}
```

- **Travel.** Inspect large reversals between contacts and airborne spans with nearly level root motion. A window counts side changes along the widest XZ separation or an explicit `axis` such as `[1,0]`. Split the window when the action turns. Check prolonged head turns away from the other chest using local −Z. Use `track:false` during intentional lookaways. Use short `allow` spans for deliberate pivots, reversals, skids, rolls or hovers. The accepted values are `pivot`, `reversal`, `skid`, `roll` and `hover`.
- **Grounding.** Follow one point during the plant and check the low boot for another 100 ms after release. Time dust and sound to the supporting boot. A cue more than 35 ms from the contact gets flagged. Explicit `floor` rows replace the automatic `treatment.overdrive.dust` list. These are cue times. Verify the mixed audio and rendered dust separately.
- **Contact.** Actor-to-actor contacts supply the joints and landmarks. Event rows extend these by frame and actor, with joint and target to resolve ties. A standalone miss can supply `targetJoint`, `targetLandmark` and minimum `clearance` in studs. Check the closest approach and keep `impact` and `impactSound` off. Review mesh clearance by eye.
- **Acting.** For `body`, `head`, `launch` and `blast`, inspect the receiver's chest, waist and neck turns, plus root displacement relative to incoming travel for up to 120 ms or the next beat. Supply an XYZ `force` for angled hits. A retracting fist alone earns no reaction credit. A `guard`, `check` or `palm` may absorb contact with little recoil.
- **Rhythm and framing.** Inspect four equally spaced similar actions at nearly constant range. Change the distance, timing or answer when a barrage looks looped. Check how each repeated `tell` changes the result. At a cut within one rendered frame of contact, compare the same moment through both lenses. Review shifts larger than 18% of frame width or height, then play the actual edit to check screen direction and silhouettes.

Run `python -m unittest discover -s studio -p test_performance_review.py` for mirrored, scaled and deliberately broken examples. Measurements guide review. They cannot certify the final acting, visibility or sound mix.

## Test the visible strike

On the reopened edit produced by `edit_take.py`, use the fitted mesh names and joint metadata. The file must correspond to the same take.

```sh
blender -b Shot.blend --python-exit-code 1 -P studio/mesh_impact.py -- Take/Direction.json Take/Surface.json
```

Check the striking glove against the receiver's head, forearm or torso and the entire boot against its intended target. At each declared hit or miss the tool samples two scene frames before through four after. It excludes the ink hull. Set a miss event’s optional `recovery` to the director frame at the end of retraction. A punch can clear the hair on extension and clip it as the defender rises. Inspect the entire return and avoid losing clearance between samples. A surface gap is a nearest-vertex estimate. For intersecting triangles, axial relief estimates how far the surfaces have to move apart on one axis. Use `--axis x` to study a lateral exchange along world X. This covers the declared pairs only. Inspect other nearby hands, hair, clothing, between-frame movement and projected silhouettes separately.

A glove and a long boot can land at very different joint-center distances. Calibrate from dressed surfaces, then tune the receiver's travel *through* the reaction while preserving grounded support. Recheck against the force direction. Confirm a planned miss has negative space at phone size.

## Keep charge and release separate

When the user wants combat accents, enable `treatment.overdrive` with the desired treatment and pass `combatAccents=true` to PlayTake. A `performance.beams` row needs `start`, `fire`, `end`, `from` and `target`. Each endpoint can be a joint reference like `{"actor":"Lead","joint":"RightHand"}` or a fixed point like `{"point":[0,4,0]}`. The beam samples its endpoints across charge and release. Use a palm contact without a hit burst, keep the wrist readable, then light the exit at the release marker. The local Roblox rehearsal uses native accent instances. Check final lighting, graphic effects and audio in the finished film.

## Recheck support after an additive pose

Changing a chest dip, guard or balance leg can move a stance that was already planted. Re-evaluate after layers and before exporting. On an intended plant call `performance_pair.lock_support(actor, "Right", start, end, rate=30, feather=2)` on the fitted Actor, then rebuild the Director. The function follows one sole point on R6 or R15 across the interval. It changes horizontal travel only and returns the per-sample corrections. Inspect the whole release, the support height and the opposite boot. Refit the approach whenever the correction would undo intentional travel. Never pin a skid, flight or kick.
