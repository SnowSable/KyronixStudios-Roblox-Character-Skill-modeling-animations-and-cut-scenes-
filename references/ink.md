# Ink, expression and sharp artwork

For custom actors follow [fitted construction](fitted.md) first. Review each part separately, including the hidden side of each arm, before assembly.

## Draw the character

Use the closest front and profile from the sheet as measurement guides. Draw original panels at the intended output size. Preserve the rig hierarchy. Sculpt the large forms for custom bodies and paint the smaller features on those forms. Compare the head width, brow height, fringe split, shoulder line and waist against the reference before detail work.

- Face. Record the inner and outer corners of both eyes, pupil centers, nose and mouth relative to head bounds. Draw the eye whites first, then iris, pupil, rim, upper lid and brow. Match the intended eye slope. Inspect neutral and angry faces separately. Check both the face alone and its negative space between the bangs.
- Skin. Block in a warm midtone. Put a broad, lighter plane on the deltoid and upper chest, a narrow rim on the top of the shoulder and a darker shape beneath the pectoral, ribs and wraps. Taper the line weight inside each form. Break up long lines across the chest. Leave open skin between marks. Continue shadows around the arm sides, scapulae and spine. Keep fingers, palms and limb end caps in the skin palette unless covered. Test with arms lifted and compare the unlit paint too.
- Hair. Fuse the underlying cut before adding ink. Carry the light from roots to tips in broad groups. Place the strongest outline on the outside and fine strokes in the direction of the sweep. Check the rear, forehead and true overhead for coverage. Reduce thin lines that flicker at play distance.
- Cloth. Give overlapping tears a dark underside and a light edge. Let a small number of torn edges break the silhouette. Keep wrap shadows off the palms.

## Register the panels

Use local SVG paths with explicit pixel width, height and viewBox. Rasterize once at the delivery size. For a high-detail portrait start with a 4096 square face, 4096 long edge for the chest and 2048 or more for each arm. Keep the original paths. Enlarging a small render cannot restore the drawing. In Art.json use normalized coordinates so a resolution change preserves registration.

~~~json
{
  "sheetUV":{"Head":{"front":{"normalized":true,"frontCenter":[0.5,0.5],"span":[1,1]}}},
  "textureMinimum":{"FaceArt":4096,"ChestArt":4096},
  "ink":{"color":"#2b1720","widths":{"Head":0.009,"Torso":0.01}}
}
~~~

Use actual texture stems and object names from the project. Omit optional ink for plain paint. Widths are in studs. Each hull follows its joint, adds triangles and needs single-sided rendering. Recheck the total budget before delivery. On targets that draw both sides, hide the Ink objects or bake appropriate lines into the paint. Test the actual target separately.

For optional surface lines supply a strokes array of groups. Each group has a unique name, target mesh, hex color, horizontal towardViewer vector, center (the 3D location for pixel zero at top left in mesh space), unitsPerPixel and paths. A path is [widthInPixels, [startX,startY], [controlX,controlY], [endX,endY]]. Project onto the nearest visible lock. Split a line before crossing a silhouette or deep crease.

## Verify

On the 600 square Face.png mark each eye in left-to-right image order. Use two [x,y,width,height] boxes as an array in Eyes.json for neutral lids. For deliberate angles an example is below.

~~~json
{"intent":"angled","boxes":[[134,208,140,119],[326,208,140,119]],"delta":[65,-65],"tolerance":7}
~~~

Measure fresh boxes and target slopes for each design. The test finds the first dark stroke at 15% and 85% of each box. Delta is the signed change in pixel y, positive downward. Sample the same contour at both ends on both eyes. Check actual pupils and lids visually if the measured stroke is the brow. Keep other dark marks outside the samples. Do not relax tolerances to hide drift. For asymmetric or faint expressions document manual inspection instead.

Append `ultra main turn test flat` after the project path in the proof.py Blender command. Add `optix` only on supported hardware. Optional Art.json frames map view names to [targetHeight, orthographicScale], with Body and Hair fallbacks. Register Full4K and Detail4K there for required ultra proofs. Inspect Full4K.png at 3072 by 4096 and Detail4K.png at 4096 square at 100% zoom. Check for UV drift, halos, sawtooth lines, overlaps, missing strokes and loss of contrast. Run studio/review.py to verify proof hashes, dimensions and the long-edge minimum and original size of each declared texture embedded in the GLB. Review the reimport at gameplay scale before deciding on any simplification.
