# Fitted production passes

Run commands from the skill root using the character environment. Keep each actor in a separate folder. The examples use relative paths.

## Silhouette, costume and hair

Measure the supplied silhouette at head, shoulders, waist, wrist, hem and foot. Carry the actor's shape into crouch and reach. Change bind proportions before layering the outfit. Use atelier.garment in Blender with ordered rows (height, X, Y, half-width, half-depth, tilt, fold, color index) in bind coordinates. Split layers at moving joints and inspect the open edges under rotation. Use strand for trim. Check coverage inside arms and under cuffs. Fit each actor's face, hair and colors separately.

Keep the editable guides and the finished mesh. For a comic ramp, add sections, ring, unique name and ordered ring vertices to each swept guide. Keep the fitted core in the fusion input. Omit ring on the core. Pick voxel size from the narrowest lock and choose a triangle budget for the target. Example for a small head in studs:

~~~sh
blender -b --factory-startup -P studio/fuse_hair.py -- Guides.json Crown.json --voxel .012 --triangles 19300 --heal
python studio/comic_hair.py Guides.json Crown.json Ink.json --light -.82 -.04 1
blender -b Actor/Character.blend --disable-autoexec --python-exit-code 1 -P studio/production_review.py -- HairReport.json --guides Guides.json --ink-map Ramp.png
~~~

Between the last two steps, build the mesh from Ink.json and assign uv[loop.vertex_index] to each loop. Pack the artist's ramp and connect it to the active material in Blender. Check that the key follows the locks. Use lock_uv.coords with per-guide key directions for a deliberately asymmetric reflection. The checker expects Head and Hair or Continuous sweep with the fitted naming convention. It checks the assigned packed image in a direct node graph and the active UV range. Inspect complex node groups and intentional bald or open areas by hand. Investigate every warning. Recheck the finished export after decimation and count the outline in the budget.

## Pose, trajectory and character

Choose a native rig and a real performance first. In the vault use Animation/Reference Library/R15/Browse to compare the exported joint arcs. The centered strips omit world travel. Confirm weight on the dressed actor in a stationary wide view.

For ordinary keyed clips try "acting": {"style":"injured","strength":0.65}. Profiles include powerful, agile, arrogant, injured, terrified, demonic, disciplined and exhausted. The effect eases out at markers and boundaries. Author essential beats directly. Keep a hurt character low through the hand contact. For running, point push-off and knee travel along the route. Compare hands, heels and head against the reference in the same view before changing camera speed.

For a surveyed floor add "surface": {"x":[-9,9],"z":[-7,7],"heights":[[0,0],[0.24,0.24]],"mode":"slope","maxAdjust":0.75}. Supply increasing coordinates in studs and one row per Z. Step uses the lower cell. Extend the grid beyond the entire boot path. R15 fits the leg chain, R6 gets a small rigid lift with root clearance. Diagnose minSurveyAtKeys, then inspect between keys, recheck contacts and hand targets. Avoid combining either option with captured motion, authored steps, flow, flight or groundPrecision. Use acting.follow(times, anchors) in seconds for tethered cloth tip samples. Bind the result separately and review body clearance.

## Two actors and camera

Use performance_pair.solve_body on R15 links with director frame keys. Each row contains frame, torso pitch, yaw, bank, twist, chin, right then left arm triples, right then left leg triples, flip and spin in degrees. Triples mean swing, bend, spread. Keep full revolutions unwrapped. Measure the maximum comfortable extension with the hair and costume on. Set chin_limit in degrees if needed. Plant each stance, retime the receiver's compression and use capture with marker times in seconds. Check both soles after moving either path.

### Follow-through on R15

Pass the director clock as `rate`. For a 30 fps timeline sampled at 60 Hz, evaluate every half frame and keep `rate=30`. The head trails a turn slightly and the elbow and wrist complete the reach after the shoulder. Compare against `lag=0` and keep the version with the clearer contact.

~~~python
from performance_pair import solve_body

poses, floor = solve_body(
    keys, links, heading, times, rate=30, lag=.8,
    protect={"all": [8, 32], "RightArm": [(19, 21)], "Head": [17]},
)
~~~

Times and protection windows are in director frames. A single number locks one instant. A pair locks an inclusive span. Use `Head`, `RightArm`, `LeftArm` and `all` to suppress the added delay. The example protects both poses at 8 and 32, the contact arm from 19 through 21 and the head turn at 17. Other channels continue to move. A protected arm still follows its chest, so solve the actual hand contact and check it again.

Without a protection map, sparse keys keep their poses. A track of four or more samples spaced at most 1/30 second apart gets continuous follow-through. An explicit map replaces the automatic locks. Include all important contacts in it. Both clip boundaries always stay protected. The [partner review](performance-review.md) can spot a receiver that still moves as a single rigid piece.

For opposed actors ordered along X only, spacing.refine adjusts both paths in place using surface samples. Split at crossings. Protect strike samples and preserve the original. Inspect capped samples and reject a correction that breaks a plant. A joint center tolerance depends on measured hand and target sizes. Validate the mesh separately.

~~~sh
blender -b Fight.blend --disable-autoexec --python-exit-code 1 -P studio/production_review.py -- Crossings.json --pairs Checks.json
python studio/rehearse_local.py Take Test.rbxlx --actor Lead=Lead --actor Partner=Partner
~~~

Checks.json contains {"pairs":[["Lead / Hair","Lead / UpperTorso"],["Partner / RightHand","Lead / Jacket"]],"frames":[1,2,3]}. Use actual Blender object names. Check the entire playback including transitions and the terminal pose. Surface crossings miss complete enclosure. Inspect contact patches from the side and above, deliberately checking the space between strikes.

A local place contains preview kits, tracks and the take. Inspect before running the preview modules. Keep it separate from production. For an optional stage treatment use "treatment":{"duel":true,"rush":[[19,29]]} in Direction.json. Review clean and locked passes first. See [optional accents](fight-rhythm.md#optional-accents) for the local preview controls. Report the views, pairs, frames and runtime actually tested.
