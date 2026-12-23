# House style (taste defaults; tune them)

Use [expressive modeling and animation](performance.md) for fitted motion, separate R6 and R15 posing, deliberate timing changes and synchronized training pairs. The paired workflow allows brief R6 limb separation for a clear silhouette. Review each supporting surface in the extreme pose.

These defaults came from one animator's ratings of many R6 clips. Each was a real critique ("too much swaying", "the back leg floats off behind") turned into a rule, most with a measured gate in `review-and-qa.md` and a check in `scripts/selftest.py`. Use them as a starting point and make them yours. Rule numbers (U1–U36) are used across the reference files, the critic rubric and the scripts.

## Tuning
- **Change a rule:** edit its default here and the matching gate in `review-and-qa.md`, so the two never disagree. Delete a rule you don't want, and its gate.
- **Add a rule from feedback:** when a rating or comment criticises something new, write it here as the next U number, in the animator's own words, with the clip that prompted it, and add a gate if it can be measured. Ask what an unclear critique means the first time ("too much" of what?).
- **Ratings vocabulary** (map tags to rules): Too fast → U1/U7; Weak impact → U2/U28; Snappy → U3; Stiff torso → U4; Small range → U5/U29; Limbs socketed → U6; Feet slide → contacts; Floaty (slams) → long airtime, a slow drop or a dwell after landing (U28); Too slow → dead time first.
- **When the critic and the animator disagree** by 2 or more points on a rule, add it to the blind spots in `review-and-qa.md`.
- Notes on one clip of a set apply to every clip in the set unless the animator says otherwise.
- Priority when rules collide: U (this file) > R (measured references) > P (principles).

## Workflow defaults
- **R6 for combat** (fairer hitboxes; preferred by the R6 combat community). Animate in Blender; move rigs and clips with RBXMonkey.
- **Work in the rig through its controls.** Never mute its constraints or key the export armature directly: that replaces the rig.
- **For player characters:** every clip must play on a stock R6 player through its Animator.
- **U25 reference with graphs:** graph ours against the reference channel by channel and match on the graph; ship the graph; name every deliberate deviation on it.
- **U26 block from references, never pose-track:** no limbs driven by a pose tracker, mocap or a fitted skeleton (a dance retargeted from 3D pose landmarks was rejected outright for R6). Every pose is authored by eye from the reference, R6-styled, pose to pose. Video measurements may only set timing (beats, a sway curve) and inform numbers.
- **Blocking first** on hand-keyed work: stepped poses → review → breakdowns → spline → contacts → export. A reference-matched build can skip ahead.
- **Self-critique before showing** (the critic loop in `review-and-qa.md`).
- **U24 honest names:** a strike out of a run is a "running cross", not a "dash strike". A dash *moves the character*: a velocity burst plus directional clips plus the function that drives it. Read the motion, not the file name (a Mixamo "Run" clip ran backward).
- **Real speed when asked:** for moves copied from real-life references, "make it faster, like the reference" means the reference's real timing.

## Feel and speed
- **U1 not too fast;** but not raw reference speed either (that read as "too fast, not enough impact"). Faster than ~0.9–1.5 s per hit (that was "too slow"). Wind-ups may stay slower than strikes ("for game balancing it makes sense to have a slow wind up").
- **U3 not snappy:** ≤ 35°/frame per part at 30 fps (= 1050°/s; see units in `review-and-qa.md`), jerk ≤ ~15, no shakes or abrupt stops. Lifted only when real speed or snap is asked for.
- **U7 weighty and smooth. U13 flow, not stop-start:** no dead hold after contact; a soft overshoot and settle, not an abrupt stop and shake.
- **U27 no shake after contact:** after contact every channel settles one way (no roll flips, no twist reversals).

## Body
- **U4 torso alive, U21 calm torso:** the torso twists and moves, but side sway and bounce stay very small unless asked (sway ±0.05, roll ±3°, bob ≤ 0.05, surge ±0.05, pitch oscillation ±2°). Twist and limb swing aren't sway; keep them. An action's committed lean (a dash) isn't sway: match the reference. **Exception, runs:** carry the reference's vertical bounce (torso 0.19 studs, matched to a reference curve from the back view); side sway and roll stay calm.
- **U6 limbs detached:** arms and legs translate (detach) as well as rotate; don't socket them.
- **U8 no clipping. U12 don't fold over** (a one-block torso can't bend like a spine).
- **U5 big range, committed poses.**
- **U32 upright stances:** combat stances and idles stand ~5° from vertical (a guard at 18° and an idle at 15° were too far forward); runs and sprint starts keep their ~40° lean.

## Locomotion
- **U22 tucked back leg in all locomotion:** the trailing leg rotates past horizontal but its top stays under the body ("while it's still separated it's not moving extremely far away from the model"). Runs, walks, general movement.
- **U23 low, connected arms:** the forward-swinging arm drops so its shoulder end sits at mid-torso; the back-swinging arm stays on the shoulder; nothing shoves into the chest; detach only when needed ("still connected yet not afraid to detach when needed").
- **U30 the sole touches the floor:** whole sole, heel edge or toe edge, never the side ("walking on the sidewall of the foot" looked janky). Narrow stances, feet under the hips. Runs keep their airborne moment; jumps and lying on the floor are exempt.
- **U33 planted feet, every clip:** soles flat through the middle of a stance; heel strike and toe-off stay.

## Combat
- **U2 impact reads:** twist, lunge and reach peak together, accelerating into contact.
- **U9 power from the back leg:** the rear foot plants and the weight drives forward, like real fighters. **U14 dynamic back leg.**
- **U10 punches level at chest height. U11 strikes reach the enemy.**
- **U15 follow through:** in martial arts you follow through, you don't stop.
- **U16 readable, weighty contact.**
- **U17 swift kicks. U19 the kicking leg lifts with the hip turn and snaps. U20 the off arm never follows the kicking leg.**
- **U18 hang, then SLAM on drop kicks.**

## Weapons and casting
- **U28 tiny hang, then the slam comes in fast and hard** (all slams): top → floor 9–11 frames at 60 fps after a ~6-frame hang; a jump slam spins up faster.
- **U29 arm range and outward extension on weapons.**
- **U34 the blade in the hand points at the enemy:** guard blade 35° up, 8° right of the facing. Resting blades never trail behind the body (rest them out to the side); a planted sword stands straight down, stuck in the ground.
- **U36 spells fire from the off hand:** players hold weapons mostly in the right hand, so casts come off the left unless the animator says otherwise.

## Character
- **U31 starting poses with personality:** never reuse one canned stance. Each character gets a stance and idle that read as a personality (built so far: laid back, arrogant, disciplined), and its moves start and end in that stance.
- **U35 folded arms sit on the chest,** at chest height and against it, not floating out in front.

## Previews
- Every finished clip is shown as 3/4 + side + the in-game back view, so it's judged as it will be used in game. One-shots play at normal speed, then half speed.
