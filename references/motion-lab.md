# Direct and review a performance

Work from the skill root. Use a fresh output path. Keep the character, camera and optional effects independent. The vault's Animation/Performance lab links the studies and decisions. If it is unavailable, the eight actions below and the core exercises can still be built locally.

## Pick the level

| Tier | Sampling target | Direct the action | Review |
| --- | --- | --- | --- |
| basic | 30 | Block intent, load, action and recovery. Keep the silhouette clear. | Front at speed |
| standard | 60 | Lead with gaze. Connect weight shifts through the next pose. | Front and side at full and half speed |
| advanced | 60 | Separate holds from follow-through. Author socket release or distal timing. | Add rear view, check grip and support |
| elite | 120 | Fit the source, adjust secondary motion and compare a corrected pass. | Add three-quarter and quarter speed |
| cinematic | 120 | Stage the beats, add reaction, eyeline and a final settle. Check screen direction across cuts when requested. | Add reverse three-quarter and shot continuity |

Use --tier with studio/build.py, studio/take.py and studio/comparison_reel.py. Explicit fps or review angles and speed override defaults. Source keys and captures keep their timing. The new studies have authored tier variations. For bespoke clips direct the passes yourself. Increased sampling alone cannot repair a weak pose. The documented rates are targets, with extra samples on markers. Retained captures use their own grid. Geometry uses --quality and motion style uses --look.

## Find the right motion

1. Search the user's examples first. Use `python studio/library.py find run` for paired sources, timing rows and Studio records. For narrower results use `python studio/reference_bank.py find run --loop --seconds 0.65 --need "Right Leg" --need "Left Leg"`. Results show missing channels, timing and a preview path. Rank full coverage and similar length first. Inspect top candidates for lead, effort, support and character intent. A missing channel has no motion evidence. Markers and speed peaks need visual confirmation.
2. For legacy R6 use scripts/ref/carry.py and dash2. Apply carry.keys to dense frames before thinning. H now accepts yaw, pitch, roll and XYZ displacement. Limb keys append twist to the original five channels. Legacy keys still work. Subdivide ambiguous turns and inspect gimbal regions. Preserve timing and unwrapped rotations. The bank tests central poses and endpoints. Weight blending, uncommon easing, prop channels and gameplay travel require a separate check.
3. To study an articulated version run `python studio/reference_fit.py "combat/Hit 1" study.json`. Inspect the proposed knees, elbows, orientations and support labels. Correct the contact windows and root trajectory against the reference. Remove the floor field for a scene without a flat ground plane. Each orientation is a world rotation matrix. Delete an inferred orientation if a measured target should control it. Fit with `python studio/landmark_motion.py study.json MotionBind.json fitted.json`, then `python studio/build.py out --bind MotionBind.json --source fitted.json --moves Strike --tier elite`. Keep the measured bind with the result. Reject unreviewed inferred bends, lost revolutions and unsolved weapon grips. Extra prop tracks remain in the original dump.
4. The old toolkit resolves R6_STUDIO_DUMP, then the local work dump, then the character vault. Build a new project dump in its own directory. For an intentional bank update back up the vault, retain credits, regenerate the source catalog and run studio/reference_bank.py index, then library.py index and verify. Search aliases remain available. Deduplication uses sorted key payloads. Equal keys alone do not guarantee equal binds.

## Author a new performance

Use `python studio/build.py out --bind MotionBind.json --moves Stalk,Hesitate,Startle,LiftCarry,Recoil,DuckUnder,Awaken,FlareGuard --tier advanced`. Repeat for the other measured rig. For a new move replace the editable pose rows and set the markers. groundedPair is for stationary flat-floor actions. Turn it off for travel, flight, stairs and single-leg poses. Check the character in a neutral pose before specializing.

- Place support first. A retreat, a limp and a sprint must take weight differently. Watch the hips travel over the foot. Follow clean sagittal arcs in a sprint. Lead the head into a turn and delay the trailing arm. For pain compress the trunk, lower the chin and brace the injury. Check the free hand.
- R6 can release the visual shoulder or hip briefly. Keep motors intact and measure the actual costume. Return cleanly and check front, rear and profile. On R15 use connected pelvis, spine, bend planes, heel roll and wrists. Keep the same action beats. Each foot can have a different release time.
- For an interaction or weapon use measured prop anchors and check the entire approach, contact and exit. LiftCarry and Recoil are unarmed blocking studies. Supply the actual prop for grip approval. Inspect take.py Playback.json and prop_check.py before signoff.

## Join clips

Use `python studio/transition.py Practice StrideWalk Jog output Accelerate --span 0.26` where Practice contains R6 and R15 export folders. For one rig add --rig R6 or --rig R15. Each input folder needs one matching measured bind and controller-owned travel. --window 0.12 permits a bounded trim search. Retain named events. Recut explicitly if a trim would drop a cue. Review overlapping A_ and B_ events for duplicate action semantics. Join is a non-looping capture.

Score phase, velocity and support on both rigs. Blend at local pivots and align shared support. Inspect transition.anchor and the before and after target errors. A missing anchor can be valid in flight. For planted transitions choose another phase or span if the anchor is absent, if drift increases or if the torso stalls. Check outgoing speed, toe roll and the next contact.

## Review and teach

Read Checks.json for poseCheck, mechanics, bodyReview and any floor warning. Check a contact drift spike at its recorded time. Separate intended slides, rolls and holds from lost footing. Simultaneous peaks can be deliberate on impact. Break up a stiff pose with a lead, overshoot or delayed settle. Repair the responsible track, then compare the same interval using `python studio/compare_motion.py before/Move.rbxmx after/Move.rbxmx --out delta.json`. Use --limit only for unchanged beats on matching rigs. Review changed contacts and the worst joint. For paired practice dummies run `python studio/comparison_reel.py out check.mp4 --moves DuckUnder --tier advanced`. Use the actual dressed actor for delivery. Keep the camera fixed until motion reads. Review gameplay distance and the target runtime separately.

For teaching show one failed beat, explain the support and pivot, demonstrate one edit and replay the same angle. Log the rig, source, timing, evidence and user decision in the vault when requested. Keep drafts separate from approved examples.

## Inspect an export

Run from the skill root. Choose a measured controller export with MotionBind.json, Move.motion.json and Move.events.json beside Move.rbxmx. Keep Checks.json beside them for the saved look, tier and warnings.

```sh
python studio/diagnose.py candidate/Move.rbxmx
python studio/diagnose.py candidate/Move.rbxmx --baseline original/Move.rbxmx --out review.json
```

Use a fresh JSON output. For a rig comparison put R6 first as the baseline and R15 as the candidate. Read shifts in seconds as candidate minus baseline. Compare the first lowest root, vertical range and named cues. An R15 ankle can push later than an R6 boot. Preserve intended exchanges and inspect the support before retiming.

Jump to each review time, including the neighboring keys when the issue falls between them. The sample is the nearest zero-based index. A bend or costume warning is a lead for visual review. Look at both surfaces on the dressed actor at a fixed angle before editing. Verify at speed, in slow motion and in the target runtime when available.

The level floor check samples keys plus quarters of each interval. Steps and slopes need the actual surface. On a flat key-based performance, try `"groundPrecision": 0.001` to refine only suspect intervals. This tolerance is in studs. Keep explicit flight, tracked captures, foot targets, plants, holds and procedural steps on their own solvers. Rebuild and compare the cues, takeoff, landing and key count. Knockback demonstrates this repair. Sampling cannot guarantee continuous clearance.
