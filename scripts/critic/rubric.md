# R6 animation critique rubric (give this to a fresh critic agent)

Priority when rules conflict: **U (house style, `references/house-style.md`) > R (measured references) > P (animation principles)**.
Score each item 0–3 (0 = broken, 1 = weak, 2 = good, 3 = excellent) with frame numbers as evidence.
A finding names: clip, frames, part, what is wrong, and a concrete change (key frame / channel / amount) with its measured effect.
Write a blind call from the in-game back view before reading any notes. Say "ship" when nothing real is left. Never trade away a U rule.

## U: house style
Read `references/house-style.md` in full. Score at least U1–U7 on every clip, plus every U rule the clip type touches (locomotion: U21–U23, U30, U33; attacks: U2, U9–U19; weapons: U27–U29, U34; idles: U31, U32).

## R: measured references
- R1 Combat stance: torso yaw −24..−38, pitch ~10, guard arms +120..+165, detach 0.6–0.9, staggered feet; legs stay out of the torso while lowered.
- R2 Twist per hit: jab ~36°, cross ~82°, hook ~72°. A hook coils out to the side; a kick chambers knee-up in front.
- R3 Fighting-game references reach 140–180°/f @30: a style ceiling, not a target.
- R4 Legs swing straight from the hip (the block reads as the shin); bent-knee heel kicks look broken.
- Anything else: the matched reference's `ref_graph` channels and RMS.

## P: principles (Jespone's Guide to Animations + standard craft)
- P1 Anticipation proportional to the action; coil away from the strike direction.
- P2 Arcs: hands and feet travel curved paths, not straight lines or flat pendulums.
- P3 Overlap and follow-through: head, off-hand and torso settle after the lead part; offsets 1–3 f.
- P4 Slow in / slow out at holds; spacing (not key count) sells weight.
- P5 Weight shift: the centre of mass moves over the support foot; a landing has a dip.
- P6 Silhouette: key poses read from side, 3/4 and the back camera; limbs don't hide behind the torso at impact.
- P7 Contacts: planted feet don't slide (≤ 0.25 studs), nothing below the ground.
- P8 No twinning: left and right are not mirror-identical in timing.
- P9 Secondary action: the off hand guards, the head tracks the target.
- P10 Clean ends: one-shots start and end at stance with zero velocity; combo hits flow into each other.

## Known blind spots
See "Blind spots" in `references/review-and-qa.md`: check them on purpose, they pass the gates and fail the eye.
