# Hair construction and review

## Sweep and comic shading

First mark the forehead opening, part, sideburn ends, crown peak, widest pair of tips and nape on the supplied views. Compare those landmarks in head widths. Preserve a character's own silhouette when borrowing another character's ink treatment.

1. Block the hair in solid clay. Join the dominant front curl and unequal side fans into a scalp mass. Give the back its own rising rhythm. Stagger roots and tips in height, depth, width and tilt. Reject a ring of identical cones, repeated stair steps, a flat cap under the part, a bare crown or locks that merely touch.
2. Keep editable growth guides. Fuse the static mass first. Inspect the negative spaces around tips after welding. Check the part above and below eye level. Give animated ornaments their own pivots.
3. For comic hair, set a broad dark root plane, a middle color, a sharp light break and a narrow bright rim along growth. Reserve fine ink for folds and selected overlaps. Use a single thin inverted silhouette hull on the fused mass. Multiple per-lock hulls produce black seams. A flat metallic material loses the drawn planes when the actor turns.
4. Use studio/comic_hair.py with the original guide rings to transfer light and growth to the welded vertices. U reads the shade ramp, V runs root to tip. Match the original palette orientation and value range. Inspect for stretched patches, inverted ramps, overexposed tips and lines crossing skin. Save the packed palette and check it against the actual assigned material with production_review.py --ink-map.
5. Compare clay and ink from front, both low temples, both profiles, rear, high rear and overhead. Review a thumbnail, a close-up and reimported geometry. Scrub extreme nods, running and recovery for contact with collars or shoulders. Adjust posture or the nape before shrinking the hairstyle. A topology report alone cannot validate style.

For custom actors follow [fitted construction](fitted.md) first. Review each part separately, including the hidden side of each arm, before assembly.

Study the hairline, side part, crown, temple clearance, rear overlap and nape on the user's actual reference. Identify what is visible and what is inferred. For the local studies run python studio/library.py model "Hair construction". Inspect the six Studio views and Measurements.json together.

## What the two hairstyles teach

The orange example has a single static hair MeshPart. Its fringe descends in staggered points, with a wider broken outline above the ears and a dense crown. The green example uses a hair MeshPart driven by the head plus four cylinders and a ball attached to it. The locks sweep back from the brow. Their broad roots overlap like shingles. Keep the topknot hierarchically separate. The engine shows no assigned TextureID on either main mesh. Prioritize shape and normals. These are visual observations and instance data. Original modeling history and topology were unavailable.

Use head-local transforms. Never inherit the orange example's anchored, collidable setup on a moving actor. Keep the position relative to the actual scalp and align the hairline after scaling. Bind a rigid hair assembly to Head and parent independent ornaments to their support. Avoid one runtime object per lock. Preserve editable groups in Blender. Consolidate compatible static locks for export.

## Continuous sculpted hair

Use this workflow by default for a full swept or sculpted cut. Inspect the user's actual source first. Search the private example with `python studio/library.py model "Hair construction Flow"`. Open Flow.md and its eight views. Keep this cut's directions specific to that study. For braids, moving ponytails, intentional scalp, shaved styles, open cards or separate ornaments, plan distinct sections and checks appropriate to the brief.

### Establish the flow

1. Mark the part or whorl on front and overhead views. Mark the brow, tips at both temples, highest crest, widest outline, occipital turn and nape on the fitted head. Trace a few large paths from the root through the thickest point to the tip. Record how the side and rear paths turn, where they disappear into another mass and where they separate. Check the opposite side independently.
2. Sculpt a broad fitted core first. Push ridges out of it along the paths. Let neighboring ridges share a broad base and similar tangents. Start a branch inside the parent mass. Keep valleys shallow at the roots and deepen only where the shapes split. Vary leading edges and spacing. Turn the last third into tapered points without repeating a triangular tooth. Alternate broad planes with narrow accents. A single object can still contain hundreds of separate shells.
3. Keep the crest connected over the skull. Bridge the crown into a rear whorl or fall according to the reference. Carry side volume back above the ears, then turn lower clumps toward the nape. Preserve negative space at the brow and collar. Adjust the width, depth and height of each zone separately on the actual R6 or R15 head. Keep head geometry, face UVs and skeleton unchanged.
4. In neutral clay inspect grazing light from both sides. Reject root rings, rails, entire outlines around each lock, a visible base cap, comb rows, an empty crown or a flat rear shelf. Soften junctions locally. Keep fine directional streaks and soft occlusion in the paint, limited to the valleys. No black tube outlines, repeated silver stripes or separate glints on every clump. Check at thumbnail and zoomed scale with and without the texture.
5. For lower budgets remove secondary grooves first. Preserve the main turn, part, silhouette breaks, eye clearance and taper. Recheck all views at the exported resolution.

### Choose the geometry path

- When adapting a supplied mesh, inspect objects, connected components, edge boundaries, UVs, textures and scale with auto-execution disabled. Preserve an untouched source. Work on a copy. Retain usable UVs. Inspect debris before removing it. Fill only understood gaps, reduce triangles in stages and inspect repaired UV seams. A finished remesh does not reveal the artist's exact edit history.
- For original designs sculpt one continuous surface or use closed volumes from `studio/hair.py` as guides. Save only the overlapping core and fixed guides as a JSON array in Guides.json. Keep a copy. Run the following in Blender background before painting.

~~~
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P studio/fuse_hair.py -- Guides.json Sweep.json --voxel 0.009 --triangles 8000
~~~

This creates a single unpainted layer record. Voxel union discards old UVs. Choose a spacing small enough for at least three cells across thin features and check the result against the guides. A missing tip needs more thickness or finer sampling. Keep roots buried. If valleys fill up, separate the tips or reduce the voxel size. Check the result budget. Retopologize and unwrap before final paint. Supply per-face UVs and replace the clay color with the finished material. Insert the resulting record once into Layers.json, omitting the construction guides and cap.

### Export and verify

For a full closed haircut set `"hairStyle":"continuous","hairMaterials":["Pearl"]` in Art.json with your actual material name. Omit cap. Bind exactly one hair layer to Head. Inspect Flow.json from painted.py and run proof.py and review.py. The test welds seam splits on a temporary reimport copy at 0.000001 scene units. It rejects disconnected shells, bad edges, nonmanifold vertices and degenerate faces. Rays compare the hair against the real Head across the crown and upper front, sides and back. Exposed samples record world coordinates. This test assumes a centered upright head facing negative Y, a full upper hairline and one closed mass. It cannot assess sculpt quality, self-intersections, coverage between rays or an intentionally exposed part. Review the overhead, both profiles, high rear, front, turn and neck stress poses manually. Fix the art or the specified coverage region for a different cut and document the reason.

## Separate sections and legacy cap projects


1. Draw the hairline and brow clearance on the unmodified head. Mark parting position and where the hair ends at each temple, ear and neck. Compare the outer contour to the head width from matched angles. Do not enforce one haircut's ratios on every character.
2. Fit a continuous inner cap close to the scalp, then a directional underlayer. Test the bare cap and assembled hair separately. Never hide a hole with a larger plain sphere.
3. Draw curved guides for front, both temples, crest, crown bridge, back and nape. Start buried under the previous section. Vary length, bend, overlap and taper deliberately. Subdivide shapes at silhouette breaks. Do not use equal radial rings, detached needles, upright cones or repeated tube rows.
4. Bridge the crest to the rear in overlapping depth bands. Stagger rows on the rear. Aim tips along the scalp before lifting the last third. Ensure a side view reads as a sweep. Limit flyaways to expressive accents. A central fan belongs only on references with a central fan.
5. Preview under plain light with muted material. Then add restrained root shadows, broken ink accents and tapered highlights. Avoid striping that reads as chrome. Match the reference materials. Low and mobile modes simplify inner subdivisions and combine locks while preserving the outline.
6. Review front, three-quarter, profile, rear, true overhead, high front and high rear on the reimported model. Reject exposed scalp, smooth bare bands, pinwheel patterns, identical rows, flat cut tips or root gaps. Rotate the neck and lift arms. Inspect at gameplay size. Inspect the actual photos even if the cap scan passes.

## Author a section

~~~python
from hair import section
# Example guide in Blender X, Y, Z. Replace all four points to fit the chosen head.
layers.append(section('Temple L',[(.32,-.48,4.8),(.55,-.44,4.94),
    (.69,.09,5.1),(.67,.47,5.14)],.105,(1,0,.1),detail='high'))
~~~

For a legacy cap build, each guide produces a closed, tapered volume with paint coordinates. The normal indicates the outward side of the scalp and must not run parallel to the guide. Keep the underlayer in the same material family. Name the construction cap separately. The builder combines the head-bound hair materials while retaining other accessories. The ray test samples eleven views at 112 squared pixels. A connected patch of at least 24 samples or 100 total exposed samples in a view blocks a full-coverage build. This heuristic can miss small gaps, poorly arranged locks and visible underlayers. For intentional partings separate the deliberately visible region from the construction cap.

## Ink on sculpted cuts

Draw a dark contour around major locks, then add sparse tapered interior strokes following growth and narrow highlights along the leading planes. Preserve broad light masses. Inspect profile, rear and overhead for broken strokes or a shell obscuring the hair. Count outline geometry separately in the total. Use --drop-collapsed only for tiny collapsed pockets after guide fusion. Never remove a detached lock to force a pass. Recheck topology, tip shapes and scalp coverage.

## Check where bangs meet the head

The crown scan can pass even when a strip of inner hair shows across the forehead. Placement and coverage answer different questions.

1. Align the reference with a hair-hidden front view by the head width, eyes and chin. Mark the center part, the upper skin edge on each side, the temples and the lowest tips. From profile distinguish the root attached to the skull from the lock that projects in front of it. Keep an intentional offset in the part.
2. Fit the inner volume against the actual forehead. Trim it behind the contour where the visible locks begin. Let those locks start inside the mass, branch at the part and arc away from the skin toward their tips. Preserve small triangular root shapes present in the drawing. A smooth helmet rim, a separate gold stripe and a hanging center bridge are failure cases. Do not hide them under a dark painted stripe.
3. Check neutral clay first, then add a narrow contact shadow that follows the measured edge and tapered ink that follows the locks. Inspect the underside, both temples and profile in the final export. Reject stray ink crossing the skin, bright seams, floating center points or a part obscuring the eyes. Scrub head turns before animation delivery.
4. For continuous forelocks with a visible skin boundary, include a hairline object in Art.json. Use a fresh work folder. The example below fits one short parted fringe. Measure the actual design separately for each character.

~~~json
{"hairline":{"landmarks":[[-0.32,0.69,0.04],[0,0.69,0.04],[0.32,0.69,0.04]],"depth":0.18,"maxBand":0.16,"frame":[4.96,1.82]}}
~~~

Each row is [horizontal position, intended contact height, allowed error]. Coordinates are relative to the head center in half-widths and half-heights. Positive Z is up. Use at least three distinct positions across the exposed forehead and include the part. Do not use the overhanging tips as landmarks. The frame is [world height, orthographic scale] for the close-ups.

On the reimport, painted.py records the mesh intersections and the first near-contact between the head and hair above the head center at each position in Flow.json. Depth is the forward projection in head half-depths used to identify the overhanging fringe. Band estimates the height from contact to that projection in head half-heights. Set maxBand from the reference. It should allow short root wedges while rejecting an exposed inner shell. Use these measurements only for centered, upright closed cuts facing negative Y with a forward fringe. Short crops, swept-back cuts, uncovered parts and intentional gaps need their own visual comparison.

The main section of proof.py renders HairlineFront, HairlineLeft and HairlineRight. Check the reference against all three, including the underside at each temple. Run review.py after the full proof. It rejects a missing view, missing contact, an out-of-place edge or an oversized band for configured cuts. Older projects without the plan do not run these extra checks. The projection is a geometric estimate, so record visual findings in the hair review too.
