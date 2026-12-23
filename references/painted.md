# Painted R6 and R15 actors

For image-based characters, [generate and measure the turnaround](turnaround.md) before [fitted construction](fitted.md). Review each part separately, including the hidden side of each arm, before assembly.

See [quality rules](quality.md) and [hair construction](hair.md). Work in an empty project outside the vault. Preserve user references, editable artwork and the verified donor. Capture the requested rig and check dimensions before drawing. For the classic R6 base inspect Library/Modeling/rig/standard_r6_rigged.glb. For R15 require the user's correctly named segmented GLB. Avoid converting a six-part model by slicing it at guessed joint positions.

## Project files

Place Art.json, Layers.json and a Source directory in Work. Choose a unique name per layer. For the R6 vault donor the imported mesh is normalized to studs, X across, Z up, facing negative Y. For a named donor, use the same orientation in Blender with feet near Z zero and eyes around Z 4.5. One armature, exactly one rigid rest mesh per named segment and matching bone names. Preserve the root, neutral placement and pivots. This path uses new planar paint coordinates on the body and cylindrical coordinates on a standard head. Use a separate workflow for dynamic heads, arbitrary custom UVs or curved skinned palms. Adapt proof framing for nonstandard scale.

~~~json
{
 "layout":"vault-r6","rig":"R6","quality":"high",
 "paint":{
  "Head":{"front":"Head"},
  "Torso":{"front":"Jacket","back":"Back"},
  "Left Arm":{"front":"Sleeve","bottom":"#edb399"},
  "Right Arm":{"front":"Sleeve","bottom":"#edb399","mirror":true},
  "Left Leg":{"front":"Pants"},
  "Right Leg":{"front":"Pants","mirror":true}
 },
 "palms":{"Left Arm":"#edb399","Right Arm":"#edb399"},
 "hairStyle":"continuous","hairMaterials":["Pearl"]
}
~~~

For R15 set layout to named and rig to R15. Replace the torso with UpperTorso and LowerTorso, each arm with UpperArm, LowerArm and Hand, each leg with UpperLeg, LowerLeg and Foot, prefixed Left or Right without spaces. Set palms for LeftHand and RightHand. Specify the intended end material independently. Always check both raised hands. Blank sleeves, glove edges or mismatched end caps require repair. Do not assume the outer sleeve texture covers a hand. Use color codes for intentionally plain surfaces. Match each texture name to a PNG in Source. Additional side keys are left, right, top, bottom and back. The cylindrical head seam is behind the head and the front is at U 0.5. Draw the face in the middle third, keeping the editable expression separate. Place eyes first and fit to the rendered head. Include enough skin around the sides. Use asymmetric test markings to expose mirroring.

Layers.json contains an array of mesh records with name, bind, vertices, faces, material and optional per-face corner uv pairs, smooth and modes. Use an empty array during the base test. Supply UVs for every painted layer. For the continuous example use one closed Head layer with Pearl.png and its UVs. For a separate cap project omit hairStyle and set cap to the construction layer names. Read the hair guide before choosing the method. A permanent helmet or bald brief may omit both hairMaterials and cap. Preserve the garment overhang, hem and fasteners. Bind split layers to their corresponding segments. Replace disposable rough forms before review.

## Build and review

~~~
python studio/raster.py Work/Source
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P studio/painted.py -- Work donor.glb
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P studio/proof.py -- Work
python studio/review.py Work
~~~

Skip raster.py for ready PNGs. Use the full absolute donor path. Run a complete proof after any change. Review.json starts as a draft. Compare each view to the source at matching scale. Record three identity traits, source roles, a result and a specific observation for each check. Leave unverified items open. Repeat repairs in a fresh version. Never transfer old approvals automatically. After actual review set decision to approved for an accepted build, then run python studio/review.py Work --release. A rejected or incomplete draft stays outside Showcase. Only add approved work to Showcase/Active.json as a relative directory mapped to painted. Run python studio/check.py with that Showcase path. Reindex and verify the vault. Keep source packs separate from public distributions. Technical tests cannot decide likeness.

Use studio/build.py for separate motion output. Existing motion controls are independent of character art. Calibrate movement for the actual target. The exported GLB is a visual rig. Validate target-specific avatar wearability, calibration and playback separately in Studio.
## Eye verification

Use the neutral or angled Eyes.json format in the ink and expression guide. Mark matching strokes on the hair-hidden front. Keep eyebrows, lids and stray creases distinct. Small changes to resolution must preserve their placement. Review light markings manually.
