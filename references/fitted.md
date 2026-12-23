# Build and check one part at a time

Use [expressive modeling and animation](performance.md) for fitted motion, separate R6 and R15 posing, deliberate timing changes and synchronized training pairs. The paired workflow allows brief R6 limb separation for a clear silhouette. Review each supporting surface in the extreme pose.

Follow this workflow for a character sheet or a fitted actor. Preserve an existing playable rig when required. Match the character's proportions with custom forms when the reference calls for them. Use the verified donor hierarchy, motion limits and bind axes. Fit the visible body and pivots together.

## Plan the body

For new characters from artwork, [generate the turnaround](turnaround.md) first. Put `"turnaround": true` in Plan.json under art. Use FitBrief.json and the aligned guides to set the form dimensions, then measure pivots on the actual rig.

Register the floor, crown, chin, neck, shoulders, waist, fingertips, knees and boots on a common scale. Measure head width, shoulder span and torso to leg ratio. Keep one scale across the turnaround. Record any inconsistent views and choose a primary angle. Compare silhouettes at matched framing. Never call silhouette overlap a percentage of overall likeness.

Build each item in its own file. Finish the base and check the rear before fitting clothes. Check each dependent item again after a change to its support.

1. Shape the torso with a trapezius slope, pectoral shelf, ribcage and a tapered waist where the drawing shows them. Give the back independent scapulae, spine and lats. Check clay and color.
2. Fit rounded deltoids into both sockets. Check the armpit, biceps, triceps and forearm from **inside** as well as front, rear and outside. Give visible muscles volume, a recessed line between groups, and shading that follows the form around the arm. On a detailed exposed limb, a flat inner color swatch is a defect. Inspect the underside from the exported rig with the arms lifted and rotated before signing off. Preserve palm color and cuff clearance. Keep the R6 arm rigid. Respect the elbow and wrist on R15.
3. Draw the expression on the actual head. Fit eyes to its curvature, preserve deliberate slant and inspect with bangs hidden. Check side seams, ears and neck.
4. Complete the hair checks below. Then set hip centers, leg lengths, knees and soles. Test stance, high kick and stride. Avoid a hollow hip at full lift.
5. Fit wrist wraps, boots and trousers around their supports. Give torn edges thickness, openings, lining and irregular folds. Continue the shoulder cloth across the back. Connect the belt, knot and tails. Split garments at articulating joints. Test both raised legs from front and rear and inspect the upper arm with each shoulder raised.

## Hair and forehead

Mark the part, forehead opening, roots, major tip directions, temple sweep, ears and nape against a fitted head. Work from primary masses to small cuts. Sweep continuous ridges away from shared roots. Avoid a visible cap, empty crown, detached fringe, mirrored cone rings and gaps under the bangs. Use overhead, rear high and low three-quarter views. Preserve negative space between tips and shade the locks along their length. Check the head with and without ink.

For a registered sculpt, measure the supplied sheet with `studio/measure_contours.py SHEET Source/HairViews.json Source/Contours.json`. Fit original guide volumes, fuse them with `studio/fuse_hair.py` and check connectivity with `studio/tunnels.py`. Inspect contact samples separately from the visible fringe. Use the local contour and fringe fitting helpers for corrections. Recheck visibility of ears, coverage, folds, intersections, UV islands and tip silhouettes after each correction. For a painted atlas, configure Source/Cel.json and run Blender with `studio/bake_locks.py -- PROJECT --size 4096`. Keep the same mesh across views. Record which tips disagree when the drawing changes shape across angles.

## Reproducible review

Use a new project with Plan.json schema 2. Set art.fitted, rig, quality, layout, donor digest, frames, palms and ink. Set fit.rig and fit.pivots in Blender world space with Z up and forward along negative Y. Use the measured R6 or R15 joints. Each step has an id, earlier supports in after and a framing triple of horizontal center, height center and scale. Write Parts/ID.json for that one item. Use forms with vertices, faces, panels and face-corner UVs, paint keyed by segment and panel, and layers with a name, bind, material, vertices, faces and UVs. Use studio/tailor.py for section profiles, closed lofts and lined cloth. Check the actual mesh in clay.

Run these from the skill directory with your own project and donor paths. Replace ID with the current part. Use Blender's background mode for each Blender command.

```text
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P studio/painted.py -- PROJECT DONOR.glb --piece ID
python studio/parts.py status PROJECT
```

Review Stages/ID in isolation and with supports. Record a specific observation with `python studio/parts.py record PROJECT ID --state checked --note "observation"`. Use repair for defects and --difference to explain unresolved secondary silhouettes. Regenerate affected stages when the inputs change.

```text
python studio/parts.py assemble PROJECT
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P studio/painted.py -- PROJECT DONOR.glb
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P studio/proof.py -- PROJECT ultra main turn test flat
python studio/parts.py verify PROJECT
python studio/review.py PROJECT
python studio/parts_export.py PROJECT
python studio/parts_export.py PROJECT --verify
```

Inspect Review/InnerArms.png and the raised poses from the reimport. Require a visual check of artwork, exposed sides and contact. Technical checks and human approval are separate. Keep review drafts out of the showcase.

Use `python studio/local_preview.py PROJECT PROJECT/Studio/LocalPreview.rbxlx` for a local session preview. In an isolated Studio file run `require(workspace.FittedKit.Preview)().Parent = workspace` in the Command Bar. This uses temporary meshes and reduced textures. The Studio kit uses split parts and measured joints. Check the final import separately. Blender cloth drivers need a separate runtime equivalent.