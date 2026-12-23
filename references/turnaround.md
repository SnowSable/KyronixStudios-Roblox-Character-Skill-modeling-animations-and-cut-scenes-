# Generate the character turnaround first

A character image plus a request to build an R6 or R15 model starts here. This applies to a single illustration, a screenshot and a set of images. Use each supplied angle to constrain the same design. A request to animate an existing actor, fix a local flaw, compare images or study a pose does not require new art.

## 1. Establish the design

Inspect the actual artwork. Record the chosen version, silhouette, face and expression, key colors, proportions, hair roots and flow, visible skin, outfit layers and which side wears each asymmetrical detail. Keep corrections from the user. If the input is a portrait, preserve the face and label the proposed body and costume as inferred. Separate different outfits or characters.

Make a fresh project. In the skill folder run the following with the actual paths, requested rig and a short visual description.

~~~text
python studio/turnaround.py prepare Work/Source/Turnaround Original.png --rig R15 --traits "side-parted curls, right cheek scar, short teal jacket, bare palms and brown boots."
~~~

Supply more images after Original.png as needed. Use R6, R15 or both. The command preserves copies by default. Use --link only for stable local sources. It writes a brief and two prompts. **The prompts alone do not produce a sheet.**

## 2. Generate and inspect

Read Generate.md. Call the built-in image generator as a reference-based edit with the original artwork attached. Pass the actual images, including relevant extra angles. Use the source even when the prompt describes it well. Inspect the result at full size. Preserve the generator outputs and place copies in Work/Source/Turnaround.

- **Sheet.png** shows the same full actor eight times. Top row is front, anatomical right, back, anatomical left. Bottom row is front right, back right, back left, front left at three-quarter angles. Keep the actor at rest, framed from the highest tip to the soles. Use the same camera height, scale and plain contrasting background.
- **Ends.png** uses both the original and the checked sheet as inputs. Show crown from overhead on the left, soles from below on the right. The nose points down the page in the top view, the toes up in the bottom view.
- For a busy silhouette, request supplementary orthographic details with the original and sheet attached. Useful views include the exposed hairline, high rear, low fringe, inner arms, palm and cuff, back closure and separated garment layers. Keep these beside the main sheet. Record their roles in the part plan. Add any reference a part uses to its inputs relative to Source.
- Check face shape, asymmetry, handedness, markings, hair length and continuity, collar, sleeves, hem, footwear, palette and baseline. Correct missing, repeated, clipped or off-model views with the generator. Use accepted views as additional conditioning. Keep the original as the authority wherever it shows a feature. If an entire sheet is supplied, preserve all visible views when generating the rig-specific sheet. If explicitly told to use an existing sheet unchanged, honor that instruction and work from the supplied views.
- Show the generated sheets before starting geometry. Continue without an approval pause unless requested. For /turnaround alone deliver the artwork with inferred details identified. If generation is unavailable, keep the brief and report the missing step. Never silently replace it with a post-build render.

## 3. Register proportions before modeling

~~~text
python studio/turnaround.py layout Work/Source/Turnaround
~~~

Fill Layout.json yourself from the actual image. Treat the equal grid as an initial guess. Correct the image and box for each named view if the generator rearranged cells. A corrected panel can point to its own upright PNG beside the manifest. Use non-overlapping [left, top, right, bottom] boxes with exclusive right and bottom. Record absolute [x, y] pixels from the upper left of each whole page. Yaw is measured from front toward the actor's right.

- On every upright view mark crown at the highest tip and floor at the stance center on the sole line. Ignore cast shadows. On front and profiles mark chin, shoulders and waist at consistent levels. On front mark shoulderR and shoulderL at the outside edges. Anatomical right appears on screen left. Add headR and headL across the bare head when visible. Mark matching width endpoints on end views to calibrate their scale. Without these, inspect estimated framing manually.
- Add matching names for physical landmarks such as a collar clasp in front and a profile. Reserve a diagonal as a consistency check. Never triangulate a changing highlight or a silhouette extremum. On plain matte panels set background to [R,G,B] and contrast to a checked separation threshold. Use transparent panels when available. Omit the mask settings for gradients and inspect silhouettes visually.
- Fill review.identity, orientation, continuity and inferred with observed facts, corrections and remaining unknowns. Check the actual drawings for mirrored props, false profiles and changing designs. The registration script catches missing marks, overlapping crops and exact repeats, but cannot judge identity.

~~~text
python studio/turnaround.py register Work/Source/Turnaround
python studio/turnaround_fit.py Work/Source/Turnaround/Turnaround.json Work/Source/Turnaround/FitBrief.json --height 6.2
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P studio/turnaround_board.py -- Work/Source/Turnaround Work/Guides.blend
~~~

Replace 6.2 with the intended full height in studs including hair and shoes. Check FitBrief.json for level drift, projected offsets and uncertain depth. Correct the registration or regenerate a failing panel before fitting. Keep a new revision folder for changes. Document small contradictions with a chosen primary angle. Generated angles express a design hypothesis and cannot independently prove hidden detail.

## 4. Build directly against the sheet

In Plan.json set `art.turnaround` to true. In direct Art.json use `"turnaround": true`. The modeling tools also detect Source/Turnaround automatically. Carry the measured dimensions, projected anchors and orthographic scales into [part-by-part construction](fitted.md). Use Z up, negative Y forward, feet at zero. In Guides.blend use Material Preview. Show one guide in the Outliner, select it and press Shift+Numpad7. Compare at the registered scale without resizing each body part to hide misses.

1. Set head width, shoulder span and leg-to-body ratio from the front. Use the profiles for depth, heel extension and posture. Check the back before committing to the silhouette.
2. Draw the face on the fitted head. Check eye placement and the original expression with the hair hidden. Fit hair from the hairline through the crown into the nape, using the overhead and opposing diagonals to close the volume. Check the underside. Redraw sharp paint and ink at the intended resolution.
3. Build real clothing thickness, sleeves and attachments around the measured body. Follow seams around the back. Lift the arms to check palms, inner arms and cuffs. Check sole contact from below and in profile.
4. Keep six rigid regions on R6. On R15 preserve the same design across the waist, elbows, wrists, knees and ankles. Place hinges from a measured donor, split cloth where it must bend and test actual movement. For both rigs use separate projects with the shared reviewed sheet and independently fitted skeletons.

The painted builder saves a separate Construction.blend with hidden guides alongside the clean Character.blend and Character.glb. Never send Construction.blend through the game exporter. Sheet and measurement changes invalidate old part reviews.

## 5. Reopen and compare

Check all ten angles at matching framing. Compare the original pose and visible details separately. The normal review command reports differences in studs for total height, head with hair, shoulder span and head width when marked. Check pose and accessory bounds before changing anatomy. Record the source comparison, all view groups and remaining differences in the turnaround section of Review.json before release.

For measured image comparisons, write Reopened.json with a views object using the same names, image, box, yaw and corresponding landmarks for real renders. Run the command below with the same height.

~~~text
python studio/turnaround_fit.py Work/Source/Turnaround/Turnaround.json Work/Comparison.json --height 6.2 --renders Work/Reopened.json
~~~

Inspect errorPx, missing views and silhouetteIoU where masks support it. Repair the smallest failing part and recheck its dependents. Preserve the source, generated views, working model and actual review as separate deliverables. For an example open Studies/Turnaround/Guide in the vault.
