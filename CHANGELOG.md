# Changelog

Newest first. The first `## x.y.z` heading is the version `build_skill.py` puts in the `.skill` file name.
Bump the last number for fixes and wording, the middle one for new moves, rules or scripts, the first for changes that
break how people use it (renamed scripts, changed rule numbers).

## 6.5.0

- Generate eight rotating views plus crown and sole references before image-based R6 and R15 modeling. Use /turnaround for a sheet on its own.
- Register the sheet, measure it, fit each part with Blender guides and verify the reopened actor against both art sources. Keep reference planes out of the playable export.
- Added a worked vault study and checks for mixed revisions, missing angles and rig mismatches.

## 6.4.0

- Add eight reference controls covering full matches, pose, movement, camera, model, style, comparison and refinement.
- Preserve presentation timestamps, evaluate recording offsets, annotate native frames offline and compare protected regions with effects on and off.
- Fit reviewed screen points to measured R6 and R15 actors, solve calibrated cameras and replay corrected exports at their source times.
- Compare timing, response lag, lean, screen order, spacing and motion arcs. Flag lost evidence or regressions after edits.
- Check multi-view anchors, approved details, projected texture density and clothing depth on posed meshes.

## 6.3.0

- Keep the opening pose on the first Studio heartbeat after loading fitted kits. Recheck and correct a measured boot plant after additive pose changes.
- Check visible boots, hands and targets on a reopened Blender edit at contact and six surrounding samples. Separate costume compression from joint distance.
- Add a fitted R6 and R15 partner review for root reversals, boot drift after release, airborne timing, spacing, head direction and changes of side.
- Measure the receiver's response independently of hand withdrawal. Check near misses, repeated exchanges, contact framing across cuts and authored ground cue timing.
- Time R15 follow-through in director frames. Protect selected poses, intervals or one arm through a catch while the other joints keep moving.
- Add local preview support for hand-tracked beams, lighter guard accents and ground sparks near measured soles. Include mirrored, scaled and resampled regression tests.

## 6.2.0

- Add a powered travel profile and fitted R6 and R15 checks for foot planting, airborne pursuit and follow-up timing.
- Review contact approach, receiver rotation and release independently of camera motion. Add regression tests and a paired movement study.

## 6.1.0

- Compare reference panes and articulated takes with fight_rhythm.py. Include real travel, contact intervals and shot scale.
- Add optional dual-actor gold outlines, projected launch trails, compact bursts and graphic holds. Package lightweight local Studio accents with opt-in playback.
- Add timing, camera and unarmed fight rehearsal guidance with regression checks.

## 6.0.0

- Fit rigid clothing, transfer a comic palette onto a welded scalp and check the packed ramp, crown and active pose clearance.
- Add optional keyed acting, height surveys, tether samples, paired R15 performance controls and measured spacing corrections.
- Browse native R15 poses, review nominated mesh pairs in Blender and assemble a local Studio rehearsal. Stage treatment stays optional.

## 5.2.0

- Search vault notes by symptom and check local links, duplicate names and headings. Generate timing cards with measured extrema and related moves.
- Compare fitted R6 and R15 exports on their own clocks with studio/diagnose.py. Regenerate the paired study note when indexing.
- Check interpolated level ground on more exports and refine Knockback contact on both rigs. Defer scientific imports for simple library searches.

## 5.1.0

- Preserve axial rotation, head roll, head displacement and unwrapped turns during R6 reference transfer. Isolate project exports from the vault.
- Search credited Studio studies, identify missing channels and exact duplicates, preview six poses and verify pose reconstruction. Propose editable bend landmarks for articulated fitting.
- Add five animation tiers, eight paired performances, planted acting poses, boot and pacing diagnostics and fitted transition authoring. Keep model quality separate.
- Check interpolated boot clearance, preserve event ownership, and review decoded motion with clear fixed cameras.

## 5.0.0

- Detect the measured skeleton, reject conflicts and inspect Blender rest bones. A single measured bind now selects its own rig by default.
- Give R15 independent trunk, arm and leg posing, secondary timing and measured support. Keep the approved R6 sprint, turn and injury studies.
- Add 27 exercises, reviewed landmark fitting, costume probes, balance review, comparison rendering and paired vault verification.

## 4.2.1

- Reuse parent transforms and foot measurements during export. Validate pose weights, hierarchy and rotations in one pass.
- Include paired kick, recovery, draw and showcase examples in search. Check measured soles, study timing, links and incomplete kits. Decode whole preview animations before refreshing the index.
- Run every studio test module in continuous integration.

## 4.2.0

- Added per-limb animation curves, posing from fitted shoulder and hip centers, rolling plants, free foot clearance, chest and ground braces, independent R15 bends and detailed movement checks.
- Added Sprint, SprintBurst, SprintTurn, Wince, Drive, Signal, Coil and VaultStep on both rigs. Search for them through the paired vault. Wind at a change of lead stays optional.
- Added local reference timing and repeated-pose analysis, directional camera work, fitted two-actor takes, gesture, prop and framing checks, a Blender bake and a Roblox rehearsal kit.
- Added portable clip extraction, readback comparisons, loop continuity checks, measured-bind protection and playback tests.

## 4.1.0

- Added expressive per-rig joint tracks, exact contact keys, moving targets and offset, support and reach diagnostics.
- Added fitted boot and palm measurements, a paired study, six exercise templates and separate attack rhythms.
- Updated travel sampling and Blender key times for irregular intervals. Contact schedules for the revised action templates have changed. Keep the previous timing files with older projects.

## 4.0.1

- Added automatic KyronixStudiosCharacters Vault discovery with support for the earlier folder name.
- Accelerated motion searches and skipped unchanged index writes. Added a live search option.
- Preserved checks across motion batches. Verify clip markers, runtime event data and preview pairs.
- Retimed constraint windows with attack timing and reused joint inverses during export.
- Corrected sword clearance for the default equipped Warden Dash and Tempest tests. Measured binds and custom animation sources keep their own authored poses.

## 4.0.0

- Added individual part reviews, fitted joints, shaped anatomy, inside arm checks, lined garments and multi-angle hair fitting.
- Added editable hair atlas baking, reimport checks and local Studio rig previews.

## 3.3.0

- Added reference-specific hairline measurements on the reimported head and three close-ups for fitted bangs. Test for a low support band or missing contact separately from crown coverage.
- Kept prior projects and cuts with intentional gaps compatible.

## 3.2.0

- Added normalized face mapping, neutral and angled expression checks, separate outline meshes and tapered hair strokes.
- Added native 4K proof renders and checks for embedded texture size. Documented painted anatomy and multi-angle review.

## 3.1.0

- Added a continuous sculpt workflow with a guide fusion tool, head coverage rays and a topology check on the exported hair.
- Linked the private eight-view study. Kept the separate cap workflow available for previous projects.

## 3.0.0

- Split painted actors and motion builds. Motion generation no longer creates an example character.
- Added editable paint, fitted hair sections, cap coverage and palm checks, actual GLB proofs and approval tied to a revision.
- Added the private hair study lookup and explicit showcase manifest.

## 2.0.0

KyronixStudiosCharacters adds dual rig choreography, custom cel characters, a local R6R15 Vault, Studio assembly, timed combat cues, film tools and regression checks. The R6 generator and critic workflows remain available.

## 1.0.0
First public release.
- Near 1:1 reference matching: `scripts/ref/carry.py` carries a reference's key poses into the pose model (exact
  round trip, selftest 23); README and SKILL.md lead with it.
- References in: `export_keyframes.lua` works from the command bar (parts written into ServerStorage.R6Exports);
  `blender/mixamo_sample.py` converts a Mixamo FBX into the JSON `ref/mixamo.py` reads.
- Core SKILL.md with a quick path and a full loop; nine reference files and a ratings template.
- House style U1–U36 as tunable defaults (U35 folded arms on the chest, U36 spells from the off hand).
- Toolkit with example generators (M1 chain, kick chain, spinning hook kick, run, running cross, dash framework, slams,
  greatsword set with personality idles and a movement set, parkour set, two emotes), gates, critic sheets, Blender-free
  previews and `.rbxmx` export, a reference library that builds from your own dumps, Studio import and play-test scripts,
  Blender keying and bake scripts.
- `scripts/selftest.py` (23 sections) runs with no reference data.
- `build_skill.py` checks text, file names, binary contents and the git identity (name, email, history) for personal details, refuses binaries
  it can't read, and writes the `.skill` zip with no file dates, owner IDs or extra fields.
