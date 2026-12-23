# Match a pose or a lens

Use `studio/replica_fit.py` for reviewed points on a still or short video interval. Keep an unmodified starting take. Work on one actor and shot at a time. Use the source clock in seconds, the reviewed image dimensions in pixels, +Y up in studs and the same crop throughout. Pixel origin is the upper left. Omit hidden marks. Treat a guessed joint depth as an estimate.

## Fit a short action

Start with a correctly scaled, posed actor and a rough camera. Identify the real right and left sides through turns. At the beginning and end, leave marks empty to preserve those poses. At contact, mark the actual surface and the supporting side. On a fast action inspect the frames immediately before and after. Replace the illustrative names, times and pixels below.

```json
{
  "size": [1280,720],
  "take": "Fight/Take",
  "actor": "Lead",
  "frames": [
    {"time": 1.95},
    {
      "time": 2.0,
      "image": "impact.png",
      "pin": ["LeftFoot"],
      "adjust": ["RightUpperArm","RightLowerArm"],
      "marks": [
        {"joint":"RightHand","landmark":"palm","px":[701,310],"tolerance":3},
        {"joint":"RightLowerArm","landmark":"pivot","px":[622,334]},
        {"joint":"Head","landmark":"center","px":[537,243],"holdout":true}
      ]
    },
    {"time": 2.05}
  ]
}
```

Save as `fit.json`. Resolve input paths from that file. Run from the skill root and use fresh output directories.

```
python studio/replica_fit.py fit.json Check
python studio/build.py Edited --rig R15 --moves Refined --source Check/Fit.motion.json --bind Fight/Take/Lead/R15/MotionBind.json
```

For a still, one frame writes the parent-relative transforms under `local` and root position under `path` in `Fit.json`. For two or more frames, `Fit.motion.json` is a retained clip for the original measured bind. It starts at zero, includes the marked interval, keeps intervening samples and carries source markers inside it. Interpolated local corrections are linear between observations. Use extra keys at extreme poses and around support changes. A bare `"bind":"Actor/MotionBind.json"` instead of a take and actor starts from neutral, with no inferred movement between marks beyond those corrections. Supply the camera explicitly or solve it from anchors.

- The default landmark is `center`. Use `pivot` for a joint center, `palm` on a measured hand or R6 arm and `sole`, `heel` or `toe` on a measured boot. The latter three use the lowest sole vertices. For a custom location use `"landmark":"point","point":[1.1,2.8,-0.1]` in rest-space studs on the named part.
- `adjust` names editable joints. If omitted, a pivot mark rotates the upstream part and a distal R15 mark opens its limb chain. Choose an empty list to evaluate a pose unchanged. `pin` preserves the listed joints and their ancestors at that frame. Repeat on neighboring frames when maintaining contact. It preserves the seed placement, including any existing slide. `travel` optionally permits an unpinned displacement of up to one stud. `degrees` bounds local rotation corrections, default 22 and maximum 60. Use the existing [pose workflow](performance.md) to block large changes first.
- R6 can add `"adjust":["Right Arm"],"release":["Right Arm"]` for an intentional socket accent. This allows up to 0.1 additional stud on each parent axis at that sample. Inspect the total gap on the dressed actor and restore the socket with an unchanged boundary key. R15 retains its connected chain. Elbows and knees follow the existing bend plane, with a neutral fallback near extension. Check bend direction and foreshortening against a second angle.
- The camera remains separate. For paired contacts, fit both participants under the same view and clock. Verify actual surface contact, stance, reaction and recovery with [partner review](performance-review.md) after rebuilding both.

## Calibrate the camera

Omit the actor and bind for camera-only work. A take supplies a camera prior. To block a camera independently, add `"target":[0,3,0],"camera":[15,-8,2,42,9,0.5,0.5]` to the plan or a frame. Values are yaw, pitch, roll, vertical field of view in degrees, visible height at the target in studs and normalized target position. A prior alone remains uncalibrated.

Add `anchors` on a frame using known fixed world positions and their observed pixels. For instance, a single anchor is `{"world":[2,0,-3],"px":[773,527],"tolerance":2}`. Use six or more distinct, widely spread points at several heights and depths to estimate a centered perspective lens. Include extra anchors with `"holdout":true` for independent checks. If only planar points are reliable, supply a close prior, a measured field of view, `"fixedFov":true` and four or more spread points. Verify orientation and floor direction by eye. Never derive standing scale from hair, a crouch or a jump. Revisit crops, lens and depth when calibration is unstable. Keep guessed depth separate from measured constraints.

Each output frame supplies `target` and `camera` values compatible with `direction.camera`. For a director track, prepend the frame number in director units to each array. Use a world target without follow offsets for these samples. Unwrap yaw and roll within a shot before interpolation. Inspect intermediate frames and handle cuts separately.

## Inspect the evidence

Open `Overlay-0000.png` and subsequent overlays. Blue lines show the fitted rig. Orange rings show observed points and lilac rings show independent checks. Green dots are projections inside the chosen tolerance, red dots outside. The default tolerance is three pixels. Use native, aligned stills for `image`. Without a still the overlay uses a blank background.

Read `Fit.json` for the original and corrected pixels, the camera residuals, unobserved axes, limits reached and the minimum sampled sole height. A small screen error can coexist with incorrect depth or an impossible grip. If a pose depends on an uncertain lens, resolve the lens first. Compare the decoded export in the matched view and a stationary wide view. Reject edits that introduce a crossing, slide, missed contact, stutter or damaged protected detail. Keep the approved original until the corrected export passes visual review.
