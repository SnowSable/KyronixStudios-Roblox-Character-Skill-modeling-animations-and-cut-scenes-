# Single push and impact

## Separate the source tracks

Read at native speed, then advance by single source frames. Number the first frame explicitly. Log repeats, cuts and flashes before deriving durations. Pick a fixed floor seam, the support toe, hip, striking limb and receiver's chest. Compare positions on each side of contact. Keep a row for each actor, a row for framing and a row for light, sound and trails. Note when the camera catches up with motion already underway. Depth and speed in studs are estimates until a rig or known reference scale is available.

For a near-instant pursuit, keep the original launch and replace the run with one supported push. Match the reference's screen direction and speed changes. If the source has a thrown prop and the request is unarmed, reclaim that screen time for the push and follow-up. A long travelling hold recreates the pause that the dash was supposed to remove.

## Author the push

1. **Load.** Shift the pelvis over one planted sole. Bring the free knee forward. Stretch the opposite arm back to show the direction before the silhouette leaves the ground.
2. **Release.** Drive the hip away from the toe and let the support leg lengthen behind it. Verify the same place on the shoe stays over the same floor mark until toe-off. Give the toe roll its own short interval when needed.
3. **Travel.** For an explosive follow-up, try a crossing of 3–6 frames at 30 fps. Carry the hip and both feet clear. Track the opponent with the face and chamber the next attack in flight. Avoid restarting a stride during the crossing.
4. **Arrive.** Aim the leading shoulder or hip through the target. Use a tightly timed counter, block or strike. Let the last fraction of the dash supply the strike's forward motion. If a deliberate suspension precedes contact, show a change in tension or angle.

R15 uses the ankle, knee, hip and waist in sequence. Check that the trailing knee opens and clears the floor. R6 uses two rigid leg sweeps, a forward torso hinge and a short socket offset if needed. Recover the offset before support. Keep each rig's own links and measured soles.

Track the toe for the next 100 ms after release. Check whether an eased plant correction is dragging the boot backward or sending the pelvis past the opponent and back. Set the next travel key from the released hip position and outgoing direction. Preserve the planted interval while easing into the new curve. If the actor skids, show sole contact and braking through the hips until the actual lift. Place the dust and scuff on that boot.

For a starting root path, import `attack_path` from `impact_review` with studio on the Python path. Pass start and end XYZ, phase from 0 through 1, and optional lift in studs. It front-loads travel and carries velocity into arrival. Fit the endpoint to the opponent at contact. Author support and pose separately.

## Give the strike consequences

- Use different timings for a feint, a glancing hit and a launch. Start from the receiver's intended exit line. Load the attacker in opposition and accelerate late. On a punch turn the pelvis before the chest and let the elbow open last. On a kick turn the support foot, lead with the knee, then send the heel through.
- Set the contact marker from the first visible meeting of the fitted surfaces. Check both fighters and the adjacent frames. If the receiver folds before the strike, move the reaction later. If they move away as one rigid piece, compress or twist the chest first and delay head, loose arm and legs according to the force line.
- Try one or two displayed frames of near-still compression on a heavy hit. Preserve a visible direction change when movement resumes. Keep quick checks moving. A guard absorbs, a body blow folds, a rising kick lifts, and a launch needs visible displacement.
- Watch full speed with the camera locked and effects off. Read the silhouette at the plant, first touch and separation. Then add the staged camera, short accent, local burst and sound. Lead with air, put the hard transient on the touch and let dust or bass trail the recoil. Preserve a quiet interval before the strongest reversal.

## Inspect a decoded take

From the skill root, substitute real names and director frames. This example studies a right-foot plant from 20 to 24 and travel from 24 to 29.

~~~sh
python studio/impact_review.py Take
python studio/impact_review.py Take --dash Chaser 20 24 29 --foot Right
python studio/performance_review.py Take --fps 60
~~~

The first command reports all actor-to-actor contact cues. The second also samples the plant and travel at least 120 times per second, including the boundaries. Omit --foot to infer support from ground time and drift. Select a flat, level floor. Pass the floor height through Direction.json when the plane lies away from zero.

- **Footing** uses measured sole vertices. Inspect ground fraction and drift for the support foot, then both feet during the middle 10–90% of net travel. R15 adds the fraction of that interval spent with a low knee. A rolling shoe may change its support point. Review it visually.
- **Timing** reports the first 10% and 90% crossings along the net root displacement and the interval from arrival to the next outgoing actor contact. A negative delay means contact before the marked arrival. Split curved pursuits at direction changes.
- **Contact** reports landmark gap, average approach over up to 90 ms, receiver chest rotation and relative travel over up to 120 ms. Neighboring cues bound these windows. Change time is the first clear relative movement or torso turn after the marker. A hand withdrawing can register here even if the receiver is stiff.
- **Review prompts** are starting points. The quick dash check flags more than 180 ms in the middle crossing or 200 ms between arrival and attack. A deliberate hold, dodge or block may explain a flag. Keep the source timestamps with that decision. Inspect actual costume and body geometry for contact. Rotation, joint centers and distances alone cannot establish weight, injury or surface contact.

The third command runs [partner motion review](performance-review.md). Add a `performance.plants` row with the same support interval and a `performance.windows` row covering the approach through recovery. Check the receiver alone for chest turn, head delay and a change in travel along the force line. When a fist retracts from a still torso, the relative distance grows even though the target has barely reacted. Keep the striker moving through the blow unless a brace, parry or counter explains the bounce.
