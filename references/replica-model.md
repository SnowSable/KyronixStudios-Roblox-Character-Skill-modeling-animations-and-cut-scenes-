# Replicating a character from several views

For a new character from artwork, [generate and measure a turnaround](turnaround.md) before fitting. Keep generated diagonals separate from independent observations of the source.

Use the same comparison process on R6 and R15. Keep the rig-specific bind and fitted joints. Save the approved revision, lights, camera and render settings. Give each reference a role such as silhouette, costume, expression or independent test. A crop or mirror of the front supplies no new depth. Record unseen areas as inferred.

## Fit a part and test another view

Pick physical points such as a collar corner or a hair part that can be identified in several views at the same pose. A changing silhouette extremum is rarely the same point in space. Check camera calibration against a known distance first. Mark the independent view without using it to fit. Turn inconsistent art into a review note before changing the model.

Run `python studio/replica_model.py Fit.json FitReport.json` from the skill folder. Use a new report path for each revision. Here is a minimal orthographic example for a model with Y up.

```json
{
  "views": {
    "front": {"origin":[100,100], "scale":10, "right":[1,0,0], "down":[0,-1,0]},
    "side":  {"origin":[100,100], "scale":10, "right":[0,0,1], "down":[0,-1,0]},
    "back":  {"origin":[100,100], "scale":10, "right":[-1,0,0], "down":[0,-1,0]}
  },
  "anchors": {
    "collar tip": {
      "fit":{"front":[110,80,1], "side":[130,80,1]},
      "holdout":{"back":[90,80,2]}
    }
  }
}
```

Use top-left image coordinates. Each observation contains X, Y and positive uncertainty in pixels. Origin locates the world origin in the image. Scale is pixels per world unit. The two axes are orthogonal unit vectors. For calibrated perspective views replace a view with `{"matrix":[[100,0,10,0],[0,100,10,0],[0,0,1,0]]}` using your actual 3 by 4 projection. Its product with [X,Y,Z,1] gives [u·depth,v·depth,depth] with positive depth in front. Use a consistent world basis across all views.

The example predicts [1,2,3]. The report gives projected minus observed offsets in pixels. Review weak angles, hidden points and calibration when residuals exceed the marked uncertainty. If you adjust geometry using the test angle, promote it to a working view and choose another independent test if available.

## Protect the accepted parts

Run the same command with a separate crop plan or combine both sections. Image paths are relative to the plan. Use opaque, registered images at the same native scale with matching lighting and pose. For differently lit concept art, compare geometry visually and use an approved render as the protected target.

```json
{
  "crops": {
    "eyes": {
      "reference":"Target.png", "baseline":"Approved.png", "revision":"New.png",
      "box":[96,80,304,140],
      "limits":{"drift.rgb":3, "delta.edge":1.5}
    }
  }
}
```

Bounds are left, top, right and bottom with the far edges excluded. Use `boxes` keyed by image role to translate crops without resizing. An optional `mask` is a crop-sized image with white over the details to measure. Omit the baseline for a first proof and use `revision.rgb` or `revision.edge` limits. RGB is mean absolute channel difference on a 0–255 scale. Edge error measures the mean magnitude of the luminance gradient difference per pixel. Drift compares new to approved. Delta measures the change in error against the target. Set limits using repeated renders of the same asset. Inspect flagged details, including the eyes after a fringe change and the inner arm after a cuff edit.

## Inspect a posed mesh in Blender

Open the working scene or a fresh scene containing the reimported export and the matched camera. Save that review copy. Run the following from the skill folder.

```sh
blender -b --factory-startup --disable-autoexec Actor.blend --python-exit-code 1 -P studio/replica_model_blender.py -- Probes.json ProbeReport.json
```

```json
{
  "shots": {
    "reach": {
      "frame":24, "camera":"Front",
      "samples": {
        "lid":{"front":"Head", "pixel":[405,215], "minTexels":1.5},
        "collar":{"front":"Collar", "behind":"Torso", "pixel":[412,302], "gap":[0.005,0.12]}
      }
    }
  }
}
```

Use exact mesh names and Blender frame numbers. Omit camera to use the active one. Choose full-frame pixel coordinates after applying render percentage. Mark new points on the same features for neutral, raised arm, crouch and close-up views. Each shot records its projection matrix for reuse. With no samples it records only camera calibration.

- For density, select a linked flat image on the visible material. Specify `image` by Blender image name if several are linked. The weak and strong readings estimate source texels per output pixel at that hit along the least and most detailed directions. Use direct UVs. Inspect transformed mapping, shader groups, mip loss and ink clarity separately. Move pixels into the weak UV island or revise the atlas, then inspect the actual export.
- For layers, the gap is the back mesh's first hit minus the front mesh's first hit along that ray in scene units. Omitting `gap` checks order alone. A miss, reversed order or excessive distance deserves a closer look. Trace several points and use oblique views. The probe isolates the selected meshes and ignores other occluders and alpha. A positive gap at one pixel cannot certify full clearance. Run the [fitted production checks](production-passes.md) on the dressed rig.

Both tools write `flags` for inspection. Successful execution means the measurements completed. Read the report and compare all affected crops, poses and the independent view after each repair. Keep previous reports. Do not promote an export on metrics alone.

