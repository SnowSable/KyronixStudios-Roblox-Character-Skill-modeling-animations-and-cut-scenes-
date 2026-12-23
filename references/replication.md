# Replicating a character or performance

Start with the supplied material. Record the requested outcome, the approved features and which details can change. Use a working copy of the model or take and a fresh folder for each pass. Report actual checks and inferred areas. Keep a raw reference or a proof render in the project, outside the distributable skill.

## Choose what to match

| Prompt | Work and evidence |
| --- | --- |
| /replicate | Combine only requested layers. Build a list of shots, intentional holds, motion beats, contacts, reactions and visual cues. Solve one actor and shot at a time, then check the interaction. |
| /replicatemotion | Recover timing, weight, posture, arcs, floor contact and response. Separate camera motion before fitting. Deliver the movement with a stationary review. |
| /replicatepose | Fit a single instant. Check a second angle or describe the depth ambiguity. Save parent-relative transforms and the marked overlay. |
| /replicatecamera | Fit fixed scene landmarks and shot boundaries. Save camera parameters and an independent check. Leave the character animation untouched. |
| /replicatemodel | For new models from artwork, [generate the sheet](turnaround.md) first. Fit one part at a time using [model checks](replica-model.md). Preserve accepted regions through export and use an independent view where available. |
| /replicatestyle | Extract timing and visual principles. Apply them to an original phrase or character. Keep actor identity, exact choreography and camera independent. |
| /compare | Compare against the reference at the original times. Rank discrepancies and show the evidence. Leave the take unchanged. |
| /refine | Repair one cause at a time, rebuild, reopen and repeat the same comparison. Reject regressions. |

Use real animation data first when supplied. For an existing sequence use [motion lab](motion-lab.md) and compare_motion.py for decoded travel and rotations. For reviewed 3D marks use landmark_motion.py. For a video or still use the workflow below. A visible 2D movement constrains possible poses. It rarely determines joint twist, depth, camera and contact uniquely.

## Establish timing and framing

1. Record the clip, crop and timebase. Use [media review](replica-media.md) to inspect native timestamps and propose a recording lead-in. Verify that offset against more than one beat. Keep repeated drawings at their original duration. Label cuts, camera shakes, flashes, smears and title cards separately. Inspect adjacent native frames on both sides of fast actions.
2. Separate panels of split screens. The new tools use pixel bounds **left, top, right, bottom**. The older fight_rhythm.py uses width, height, left, top. Keep the same visible area for a pair. A slow-motion edit needs a separate clock from the normal-speed take.
3. Use [camera and pose fitting](replica-fit.md). Prefer fixed scene anchors distributed in depth. With only a floor, use a measured field of view and a credible prior or report an estimated lens. Never estimate standing height from a crouch, an airborne actor, hair or glow. Compare both lenses around a cut.
4. Block the action by eye on the measured rig. Mark load, push, airborne apex, contact, reaction and recovery. Keep the identities of actors and anatomical sides through turns. Never infer a foot plant from a camera pan. Fit each rig separately and check the clothed model.

## Mark a reference

Run commands from the character skill. Supply local paths relative to the plan. The following example uses a source video and a clean comparison render. Choose native source indices, starting at zero. Combine both performers in the same row. Give each shot a distinct name.

```json
{
  "source": "Reference.mp4",
  "candidate": "Clean.mp4",
  "points": ["A.Hips", "A.Neck", "A.RightPalm", "B.Chest"],
  "samples": [
    {"frame": 59, "shot": "Counter"},
    {"frame": 60, "shot": "Counter", "pairs": [["A.RightPalm","B.Chest"]]},
    {"frame": 61, "shot": "Counter"}
  ],
  "events": [
    {"id":"Strike", "kind":"contact", "time":1, "candidate":1.05},
    {"id":"Fold", "kind":"reaction", "after":"Strike", "time":1.03333, "candidate":1.15}
  ]
}
```

```sh
python studio/replicate.py mark Plan.json Mark.html
python studio/replicate.py style Observations.json Style.json
python studio/replicate.py compare Observations.json Review01 --sheet
```

Open Mark.html locally to place and clear points, undo edits and save Observations.json beside the plan. The agent can also inspect native frames and write observed points directly. Use the board for review or correction. No online service is needed. Work in batches of up to 48 moments. Use frame 0 for a still. Unobserved marks stay null. Use sourceCrop and candidateCrop for panels. Offset in seconds is added to the reference time to find the candidate frame. Verify a common clock first.

Direct observations use `aspect` as width divided by height, and each sample uses `time` in seconds instead of frame. Coordinates are fractions of the cropped width and height from upper left. For example, a row could be `{"shot":"Turn","time":0.5,"source":{"A.Head":[0.42,0.31]},"candidate":{"A.Head":[0.40,0.29]}}`. Only compare clearly corresponding landmarks. Give overlapping or obscured marks an explicit null. The style report provides screen lean, apparent hip range, foot spacing, peak sampled speed per mark and contact spacing. Work within shots and check sparse sampling. Use the reference's duration ratios, leading body part, alternating accents and follow-through to direct a new phrase.

## Fit a measured take

Set `"take":"Fight/Take"` in the plan, using the roles from Direction.json. Only mark the source when projecting a take. Omit sample-level candidate maps. Optionally name the matching render at the top level for sheets. Use `"locked":true` only for comparison against the take's fixed witness camera. A contact event can give `"takeEvent":"Body10"` instead of candidate seconds. Keep impact timing and reaction timing independent.

- Both rigs expose Head, Neck, Chest, Hips and Left or Right Shoulder, Hip, Hand, Foot, plus measured Palm, Sole, Heel and Toe. For instance use A.RightPalm. For R6, Hand and Foot use the measured palm and sole where available. Use Arm and Leg for the block centers. R15 adds Elbow, Wrist, Knee and Ankle on each side. Hips is the torso-side midpoint, Sole is a low surface sample. For R6 reach, keep the motor, mark a real socket release and restore it. For R15 check elbow and knee planes and keep the connected chain.
- Use `python studio/replicate.py trace Fight/Take Traced.json --seconds 0.4 0.5 0.6 --points A.Head A.RightPalm` to seed marks from an existing source take. Check visibility and occlusions in the actual shot. This projects known 3D data. A projected point behind a costume can still be present.
- To convert one reviewed shot to a fit plan, include the source file, take and observation rows. Use `pin` for supports, `adjust` for permitted joints and `preserve` on unchanged boundaries. The optional `anchors` field uses full crop pixel coordinates. Review Plan.json before solving. Set independent marks as holdouts and inspect pin coverage. Use a separate fit plan for each actor and each shot.

```sh
python studio/replicate.py fit-plan Observations.json Match --actor A
python studio/replica_fit.py Match/Plan.json Pass01
python studio/build.py Rebuilt --rig R15 --moves Refined --source Pass01/Fit.motion.json --bind Fight/Take/A/R15/MotionBind.json
python studio/replicate.py compare Observations.json Review02 --baseline Review01/Review.json --export A 0.983333 Rebuilt/R15/Refined.rbxmx
```

Replace the example start with the first fitted time in seconds. A single pose writes Fit.json. A multi-frame fit also produces an editable clip. Recheck an exported interval with the same measured bind, original camera and original lens motion. Supply one --export per replaced actor. All observations must lie inside those intervals. Re-measure event times for replacement clips. After changing the camera or editing the complete interaction, rebuild the directed take and use its own camera and a fresh render. Keep pose changes and camera changes in separate reviews.

## Compare and repair

Read Review.md and Review.json. Compare motion without effects, then check the finished picture using [matched effects regions](replica-media.md). Check facial readability, strike origin and release on adjacent frames. A white flash can dominate a pixel comparison without any pose change.

- `tolerance` defaults to 0.025 of panel height for positions, changes in displacement and separation. Use a measured tolerance for close work, such as 3/720 for three pixels in a 720-high panel. `toleranceDeg` defaults to 7 for torso lean and `toleranceMs` to 20 for contact and relative reaction errors. Choose limits from visibility and source timing. Pose du and dv are signed fractions of width and height. Timing errors are positive when late.
- Review the worst frame in each shot and nearby frames. A reversal in horizontal screen order should have a motivating crossing or camera change. Inspect both actors at catches and impacts. Resolve the receiver's fold, head lag and recovery separately. Verify support, momentum and dressed contact with [performance checks](performance-review.md). The report covers the observed samples and cannot certify unseen motion.
- For modest timing changes in a keyed .motion.json, put `"repair":"Strike"` on the event with the desired time in local motion seconds. Run `python studio/replicate.py refine Observations.json Retimed.motion.json --motion Original.motion.json`. It fixes unselected marker times and endpoints. The default maximum shift is 0.12 s. Reblock nonmonotone edits, ballistic arcs and complex locomotion. Retime both partners and dependent cues deliberately.
- Compare again using --baseline. Preserve the same reference, crop, shot names, points and thresholds. The report lists checks that disappear or move from inside to outside tolerance. Inspect protected areas and independent views after export. Retain the approved version until the revision survives playback. Log the remaining uncertainty if another pass would only fit noise.

