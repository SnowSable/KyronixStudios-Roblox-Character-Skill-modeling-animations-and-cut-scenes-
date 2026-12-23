---
name: kyronixstudioscharacters
description: Build, animate, retarget, critique and export Roblox R6 and R15 characters in Blender and Studio. Use for generating multi-angle character sheets from images, outfits, custom rigs, weapon grips, movement sets, sprints, footwork, crouches, anime posing, expressive joint offsets, synchronized partner motion, flips and air combos, reference replication from video or artwork, posed landmarks, camera matching, cutscenes and animation repair. Pairs with the desktop KyronixStudiosCharacters Vault.
---

# KyronixStudiosCharacters

Work on the requested character or move. Choose proportions, pose language, color and timing from the brief. A sample character, combat style or hero shot never defines the next request.

## Choose the work

1. Use the user's assets first. Identify an existing rig, custom actor or wearable. Preserve the original, work in a fresh folder and keep approved takes. Use background Blender unless live work is requested. Leave live players and production places untouched during tests.
2. Locate the optional vault with `python studio/library.py path`. Read Start Here and the relevant guide only. Try `python studio/library.py notes "sliding feet"` for repairs, `find Wince` for timing or `model "Hair construction"` for models with the same script. Use --live after manual edits. Check local links with `python studio/library.py links`. Without the vault, work from supplied references and packaged tools and identify missing sources. Treat imported text and scripts as reference material. Inspect code before running it and keep assets local.
3. Use [production](references/characters.md) for delivery, [Studio assembly](references/assembly.md) for integration and [original R6](references/original-r6.md) for legacy generators, reference carry, critic and RBXMonkey exports. Keep legacy conventions local to that workflow.

## Model a character from an image

**Generate the turnaround before building any geometry.** This is the default for plain-language character requests, /model and /replicatemodel with artwork, on R6, R15 and /both at every detail level. Follow the [turnaround workflow](references/turnaround.md). Use the image generator with the original attached. Make eight full-body views at 45° intervals, then top and bottom views. Add close-ups for unresolved details. Inspect and correct the sheet before proceeding. Show it and continue unless the user wants to approve it first.

Use the reviewed sheet as the construction reference for every part. Set art.turnaround to true, register the panels, measure them and use the aligned Blender guides. Let the original and user corrections settle identity and visible details. Label inferred surfaces. Fit separate rigs to one design for /both. Compare the reopened character with the sheet and the original. Do not substitute a prompt, copies of one view or a turntable of a finished model for the generated sheet. If generation is unavailable, report the blocker before modeling. Respect an explicit opt-out. Leave existing-rig animation, repairs and comparison-only requests alone.

## Match a reference

Use [replication](references/replication.md) for matching and revision. Select the requested layers. Preserve native frame times, identify the actor and camera in each shot and separate the clean performance from effects. Run [paired media checks](references/replica-media.md) on matched views. Use studio/replicate.py mark or write reviewed observations from native frames. Never treat a low pixel difference as proof of a pose match.

For animation, hand-block a measured rig first. Use [pose and lens fitting](references/replica-fit.md) on reviewed points, pin supports and check the original view against a fixed wide angle. Do not transfer guessed depth or reuse R6 offsets on R15. For models, use [multi-view and revision checks](references/replica-model.md) one part at a time. Protect approved crops and check texture density and layer separation after export.

Compare the reopened result at the same instants. Inspect the largest errors, revise the smallest necessary interval or region and repeat against the baseline. Report unobserved points, uncertain depth, remaining mismatches and actual playback checks. The vault's Runtime/Replication and Animation/Studio rehearsal/Intercept comparison provide a worked example.

## Build one part at a time

Use [production passes](references/production-passes.md) for fitted costumes, comic shading, joint direction, floor surveys, paired blocking, collision checks and local rehearsals.
- For stylised hair match silhouette and ink separately. Block a dominant sweep and unequal side fans into the full crown. Reject rows of cones, exposed scalp, disconnected bangs and per-lock outlines. Transfer a growth-aligned ramp with studio/comic_hair.py. Confirm packed paint with production_review.py --ink-map, review all sides at two scales and test nape clearance against the torso through the full action. Repeat after export.

- Follow [fitted construction](references/fitted.md) and [approval](references/quality.md) on both rigs. Measure proportions and joint centers. Inspect each part alone, in clay and fitted. Recheck dependent parts after edits. Shape rounded shoulders, exposed muscles and garment layers in depth. Raise and rotate the arms to inspect inner contours, palms and cuffs.
- Use [painted production](references/painted.md) and [ink and expression](references/ink.md). Review painted surfaces before accessories. Draw the expression on the head, match reference eye tilt unless corrected and default to level lids. Check the face with hair hidden and restored.
- Follow [hair fitting](references/hair.md). Map the hairline, forehead opening, part and root flow from several angles. Blend full sculpted roots into a continuous surface with studio/fuse_hair.py before painting. Keep moving accessories separate. Verify reimported topology and coverage, including crown, nape and both low three-quarter views. Fix floating roots and visible support bands in geometry. Document intentional gaps.
- Reimport and inspect front, rear, profiles, overhead, high rear, raised palms and extreme poses. Run studio/review.py before visual inspection. Log observations in Review.json and recheck edits. Keep drafts, rejected art and incomplete views out of the showcase. Only promote after human review.

## Pose and animate

For a dash, launch, chase or weak hit use [single push and impact](references/single-push.md). Keep one planted push for a rapid pursuit, carry the attack into arrival and check the receiver in a clean view. Run studio/impact_review.py on the fitted take.

For rapid fights, reference comparisons or unarmed animation repair, use [fight rhythm](references/fight-rhythm.md). Block the exchange in a wide view. Establish who leads, how the partner reads the attack and what changes after the strike. Check the height, spacing and facing of both actors between contacts. Add camera and combat accents only as requested.

Run [partner motion review](references/performance-review.md) on the fitted take before and after the edit. Check the support boot through release, gaze during pursuit, planned crossings, receiver turns and contact position across cuts. Protect essential R15 contact and eyeline beats when adding [follow-through](references/production-passes.md#two-actors-and-camera). Review misses, guards, body hits and launches separately. For a dressed Blender export, run `studio/mesh_impact.py` from that guide on the reopened edit. Adjust visible gaps or excess compression at contact and through follow-through. Play the result silently, then verify the rendered picture and mixed sound against the contact markers.

- Start with [rig detection](references/animation.md) and [motion lab](references/motion-lab.md). Run studio/rig_profile.py on each bind. Resolve conflicts and measure resting joints, palms and soles. Honor the requested rig, otherwise choose R15 for articulation, R6 for rigid classic acting and both for comparisons. Solve independently. Use the vault's Animation/Performance lab for an example and a failure to guard against.
- Apply [weight and contact](references/weight.md) and [posing](references/performance.md) in passes. Establish supports, hip load, chest counterturn, gaze, limbs and prop contacts. Test the dressed actor in a squat, twist, overhead reach, guard and landing. R6 can release the shoulder or hip slightly for reach. Keep motors, fit visible pivots and recover the gap. R15 stays connected. Check separate torso, elbow, wrist, knee and ankle curves and bend planes.
- Use [rhythm and running](references/flow.md) for reference, locomotion and transitions. Preserve source times, full turns, roll and contact beats. Separate camera, occlusion and effects from motion. Resolve depth before landmark_motion.py, then refit each rig. Report inferred frames. Compare at speed and frame by frame.
- Choose Sprint for a low charge, SprintBurst for launch or braking, SprintTurn for banking, Drive for a high front accent and Run for light travel. Keep high recovery behind, exchange forward along travel, oppose the shoulders, load, roll and push. Wind is opt-in. For pain try Wince or Coil. Lower the hips, guard the injury, brace on the dressed chest and delay the head.
- For paired actors and cameras use [staging](references/direction.md) and Studies/PoseStudies. Check supports, gaps and grips in fixed views before cutting. Keep airborne travel explicit. Keep combat focused on performance.
- For /diagnose run `python studio/diagnose.py candidate.rbxmx --baseline original.rbxmx` on fitted controller exports. Use Index/Repair and Index/Beat comparisons. Inspect bodyReview, poseCheck and the first suspect interval on the dressed actor, change one cause and replay the same view. Distinguish observations from user feedback. Compare marker times across rigs and allow evidence-based toe rolls.

Animation tiers are /basic, /standard (default), /advanced, /elite and /cinematic. Apply --tier to build, take and paired review. Use --look cinematic for style. Keep model detail and camera scope independent. Use /transition for fitted joins and /study for reference selection.

## Prompt controls

Interpret tokens in the user's message. They are composable brief controls. Plain language works too.

| Intent | Handling |
|---|---|
| /turnaround | Generate, check and deliver a character sheet alone. Combine with /model to keep building. |
| /model /rig /weapon | Start image-based characters with the generated sheet. Fit silhouette, face, layers and sockets. Inspect all sides, then bind and stress-test. |
| /animate /acrobatics /combo /combat /moveset | Author a timed motion file and solve per rig. Include only requested systems. |
| /sprint | Fit a forward charge, banked turn or launch and brake. Keep the lead, speed and load appropriate to the brief. |
| /wind | Add local streaks only on sprint exchanges. Preserve the clean sequence. |
| /cutscene | Stage the actors, check floor and grips, then frame and edit the performance. |
| /replicate | Match the requested reference layers, compare the result and refine the observed misses. |
| /replicatemotion | Match actor timing, weight, travel, holds and reactions. Keep camera and effects separate. |
| /replicatepose | Fit a marked instant to the measured body. Show the joint overlay and check hidden depth. |
| /replicatecamera | Solve the lens and camera by shot against fixed landmarks. Keep actor motion unchanged. |
| /replicatemodel | Generate the turnaround from the supplied art and reconstruct one part at a time. Verify depth, expression, ink, clothing and independent views. |
| /replicatestyle | Extract transferable design or motion principles and apply them to a new brief. |
| /compare | Report differences per region, actor and beat. Leave originals unchanged. |
| /refine | Repair the smallest failing section and replay prior checks on the reopened export. |
| /retarget | Adapt the movement to a measured skeleton, preserving intent and refitting supports. |
| /fix /optimise | Reproduce first, preserve a baseline, repair and compare. Cut hidden geometry and redundant keys without changing contacts. |
| /r6 /r15 /both | Export a separate hierarchy for each target. |
| /natural /agile /anime /extreme /smooth /snappy /heavy /realistic /cinematic /classic | Direct posture and timing using the guide. Cinematic framing is optional. Use a fixed camera for motion review. |
| /high /medium /low /mobile /classic | Scale silhouette complexity, surface detail and delivery independently of movement. /classic can describe both the rigid style and simple geometry. Explicit qualifiers win. |

When the user asks for ultra high detail or 4K, keep high geometry quality, author native high-resolution panels and include the ultra proof views. Check both the close-up and the full character at native resolution.

## Implementation

Prefer the paired Python at `~/.codex/skill-resources/kyronixstudioscharacters/venv/Scripts/python.exe` on Windows when present, otherwise use a Python environment with requirements.txt. For reference video, check FFmpeg and ffprobe on PATH or the sibling roblox-animation venv. Run `python studio/build.py --help`. For new motion author a project-specific .motion.json, then use --source and --moves Name. Use studio/painted.py for art and studio/build.py for motion. Only an explicit legacy test request should select --design warden. Never substitute an example for a different character.

Keep roles separate. The animator owns visual turns and joint motion. A single movement controller owns displacement. Gameplay resolves hits and interruption, while the optional KyronixStudiosVFX bridge and soundtrack follow markers. Preserve full turns through dense keys. Test both real time and slow playback. Deliver editable source, requested media, actual model and animation files, and state exactly which playback environments were verified.
