# Character quality rules

For image-based characters, [generate and measure the turnaround](turnaround.md) before [fitted construction](fitted.md). Review each part separately, including the hidden side of each arm, before assembly.

A model earns approval through the appearance of its exported character in ordinary light, at rest and in motion. A valid rig, a high polygon count or an impressive cinematic cannot compensate for a failed face or silhouette.

## 1. Define the target before building

- Identify the intended rig, outfit version, expression, quality mode and use. For an existing character, work on a copy of its actual rig. Use a verified donor for joint naming. Fit the proportions to the sheet for a custom actor. Keep standard geometry for a stock body request.
- Assign each source a job. The active brief determines identity and outfit. Other examples can guide proportions, ink, materials or construction. Record unseen sides as inferred. Keep conflicting costume versions separate.
- Write down three to five visible traits that distinguish this character, including at least one facial cue when the face is visible. Record where each should remain readable. Also list anything the user specifically rejected.
- Choose the paint style from the source. Clean cel shapes, soft painted shading and dense ink each require different treatment. Do not add noisy hatching, gloss or muscle definition by default.

**Example from study 06** — Use the corrected level lids, lifted mouth corner and swept white crown to judge identity. The original full-body brief supplies the dark standing collar and trousers. White pants belong to the study. The blindfold is a separate fitted variant.

## 2. Review each stage before spending time on the next

| Stage | Required evidence | Reject and repair when |
| --- | --- | --- |
| Base | Undressed rig against its donor, front and side. Check the head, shoulder span, torso, hands, joint centers and attachments. | The body has been slimmed, the chin sculpted, or one rig relabeled as the other without permission. |
| Silhouette | Rough hair and outfit masses in solid black, beside a matched view of the reference. Check front, profile and rear at thumbnail size. | Large forms have the wrong outline, an important accessory disappears, or a generic preset has simply been recolored. |
| Face | Head alone, then with fringe and collar. Inspect the front, both three-quarter views and a profile. | The gaze, lids, brows or mouth convey the wrong expression. The surface stretches, doubles up with a default face, or features hover off the head. |
| Body paint | Show the colored base without removable clothing or lighting effects, including back, sides and bent joints. | Intended anatomy, garment structure or markings disappear with accessories removed. Seams split, directional art mirrors, or joint ends expose unfinished patches. |
| Fitted layers | Dressed turnaround plus a view with each major layer isolated. | Hair resembles evenly scattered cones. Collars float, straps lack a fastening point, sleeves cut into skin, surfaces flicker or the rear is unfinished. |
| Motion | Neutral idle, head turn, overhead reach, crouch, twist and the most extreme requested move. Inspect transitions as well as key poses. | The fringe exposes a hole, the face clips into the collar, gear detaches, paint tears or a moving limb passes visibly through clothing. |
| Delivery | Reimport the actual export in a clean scene. Compare the same poses and views. Test on the target rig in Studio when available. | Textures are missing or changed, scale or grip drifts, rig behavior differs, or the review images come from a different revision. |

A hidden face stays hidden when the design calls for it. Judge the mask and eye opening instead. For an optional blindfold variant, test both states. Do not invent facial features behind a permanently closed helmet.

## 3. Decide what gets painted and what gets modeled

**Paint directly on the standard head.** Draw an editable face layer with the brow shape, upper and lower lids, clipped iris, gaze, nose plane, mouth corners and characteristic marks. Compare these separately. Keep the skin continuous around the head. No protruding eyeballs, lip strips or sculpted anime jaw for this style.

**Paint the body underneath.** Map skin, muscle shadows, fabric panels, compressed folds, stitching, scars and symbols over the actual surfaces. Follow tension from the shoulder, belt and elbow. Use distinct front and rear art where needed. Reserve quiet areas. Keep highlights consistent with the intended material.

**Add geometry for thickness, silhouette or independent movement.** Fit a hair mass against the skull, then the front, temples, crown and nape. Group locks by direction, vary spacing and paint smaller strands. Fit collars, coat tails, cuffs, armor, belts, footwear, weapons and accessories to their supports. A separate piece needs a reason to exist and a known attachment.

**Keep the rig intact.** R6 limbs remain rigid. R15 paint and fitted layers must continue across its individual moving sections. A rigid sleeve cannot bridge a bending elbow. Use a split, overlapping cuff or suitable deformation. Preserve joint movement when adding extra limbs and props.

## 4. Judge the work honestly

1. Match camera angle and pose before judging proportions. Use reference measurements as diagnostics only. Never force every character to match one reference's shoulder ratio.
2. Compare the reference and current model side by side under neutral light. Also inspect unlit color, a black silhouette, face close-up, rear view and normal gameplay distance. Disable bloom, outlines added only in post, dramatic shadows, blur, camera shake and particles for review.
3. Run three isolation tests. Hide the hair to inspect the expression. Hide the accessories to inspect the body paint. Remove color to inspect the silhouette. Evaluate only the design cues that should remain in each view.
4. For each failed cue, record the view, visible difference, likely cause and correction. Fix the earliest failed stage, render the same view again and check downstream stages. If repeated edits fail, revisit the base, UV layout or construction method. Do not keep adding detail to conceal a mismatch.
5. Use **Pass**, **Repair**, **Unverified** or **Not applicable** per check. Explain exclusions. A failed required check blocks approval. Missing evidence stays unverified. No weighted average can override a failed face, body, export or motion check.

## 5. Preserve character identity in every mode

| Mode | Where to spend the detail budget |
| --- | --- |
| /high | Full painted surfaces, directional ridges with blended roots, garment thickness, accessory construction and close-up finish. |
| /medium | Preserve the main shapes and face. Group smaller locks and paint secondary trim. |
| /low | Use larger color shapes, simple hair groups and the signature costume pieces. Retain expression and clean seams. |
| /mobile | Reduce texture and material cost, combine compatible static pieces and verify at the intended display size. Measure on device before claiming performance. |
| /classic | Deliberate block proportions, graphic expression, simplified colors and iconic accessories. |

Simplify small detail first. Preserve the requested identity, attachment integrity, readable expression and rig compatibility in every mode.

## 6. Keep unsuccessful attempts out of the vault

- Work in a separate draft directory. Never promote a generated model just because a build finished. A rejected design stays out of starter presets, search examples, default generation and showcase rebuilds.
- Store a review record with the brief, source roles, rig, mode, version, reference comparisons, unresolved issues and verified environments. Keep technical results and visual judgments separate.
- Promote only reviewed builds to the showcase. Preserve editable layers, source geometry, export, turnarounds and stress poses together. Label an offline review accurately. Reserve Studio-verified status for a successful Studio test.
- A user rejection overrides previous showcase eligibility. Keep original references and independent animations separate so removing a skin cannot erase reusable work.


## 7. Specific rejection tests

- Match each upper lid, brow and pupil to the requested emotion. A deliberate slant can define the character. With no direction, start level. Compare the hair-hidden front to the sheet, then restore the fringe and check both three-quarter views. Reject accidental skew or tilt caused by wrapped UVs.
- Check the connection to the head separately from scalp coverage. For fitted bangs use a reference-specific hairline plan and inspect the front and both low three-quarter close-ups. Return to the roots if a strip of support is visible, the center floats, or the forehead opening is wrong.
- Review flow, silhouette, coverage and topology separately. For sculpted cuts require Flow.json and reject disconnected roots even if the scalp is covered. Require the elevated rear and overhead images even when the front looks finished. Use the [hair guide](hair.md).
- Inspect both hand ends with the arms up. Reject fabric-colored palms when the hands should be bare. Set explicit underside materials and inspect across the bevel.
- Keep the approval tied to the hashes of the current model, artwork and review renders. Re-open a review after changes.
