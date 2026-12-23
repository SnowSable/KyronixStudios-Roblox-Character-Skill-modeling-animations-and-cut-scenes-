# Fast unarmed fights

## Compare the right things

For split screens inspect each pane separately. Keep the source timebase. Record the first contact, supported and airborne poses, fast combinations, camera cuts, held images and ending slate. Mark any inferred timing. Run these commands from the skill root. Supply the crop as width height X Y in source pixels.

~~~sh
python studio/fight_rhythm.py Reference.mp4 --crop 960 540 0 0
python studio/fight_rhythm.py Previous/Take
python studio/fight_rhythm.py Revision/Take
python studio/performance_review.py Revision/Take --fps 60
~~~

The video pass samples at 60 Hz. It reports changes in the image, including cuts and effects. Use those times to find poses to inspect. Pixel change cannot tell you the fighter's speed in studs. The take pass decodes root movement independently of the camera. Compare first contact, gaps, peak one-second density, shot spans and travel on the same actors. For different scales compare body lengths per second. A simultaneous clash is one beat. The longest gap includes the opening and tail.

## Animate the change of advantage

- Enter on a loaded hip or an attack already underway when the reference starts in motion. Allow the first exchange to settle the geography. Keep a visible support before the spring.
- Build a continuous phrase. Extend a jab, let its recoil twist into a hook, draw up the knee, send the heel through and follow the receiver. Let the receiver slip below one strike, counter on the exit and carry the attacker into a new space. Record intentional misses separately. Skip routine resets to neutral.
- If the reference uses a weapon and the brief is unarmed, replace its reach with footwork, a jumping kick or a pursuit. Re-solve both trajectories. Never leave a hand gripping empty air.
- On R15 set hip, spine and neck counterturn separately. Chamber then extend the knee and roll the ankle. Keep motors connected. On R6 adapt the same weight shifts with rigid blocks and short socket releases. Re-anchor each plant. Start recoil after the strike, then let the head and distal limbs catch up.
- Fit the expected separation to glove and target surfaces. Review a locked unlit pass and scrub between the contact keys. Sweep both fists and both feet against the opposite torso, then hair, costume and any extra threatened surfaces. Refit the smallest interval that clears a reported crossing. Preserve the measured touch and inspect the neighboring frames.

## Give the second fighter a decision

Write down the attacker's visible tell and what the defender expects. A shoulder dip might draw a high guard, return as a feint and finally expose the ribs. Let the eyes, weight and guard change before the answer. Pay off the setup with a changed result. Keep one side of the guard late after a heavy hit so a purposeful opening survives into the next beat.

For an aerial pursuit, draw both root paths in profile and from above. Mark the launch, apex, interception and exit. Decide who will be higher and which fighter will pass the other. When the receiver is still rising, the chaser can turn the face up and spring on a diagonal toward the intercept. Keep the chaser on the approach side until the audience can see the catch. If a deliberate pass goes underneath, show the evade, turn and new target before the next strike.

Change more than the striking hand during a barrage. For example, use a short check to arrest the approach, a longer reach at a new height, a slip that passes the shoulder and a kick that opens the gap. Let one actor chase while the other rotates or recovers. A timed hover needs an active change of shape, gaze or leverage. Compare the speed, spacing and height of every strike to the previous one.

Use [partner motion review](performance-review.md) to mark the intended crossings, stance windows, repeated tells and misses. Inspect the frames between impacts for a second crossing, a flat flight path or a reversal without a turn or support. Check the dressed silhouettes before accepting a flagged movement.

## Repair a chase or a soft strike

Use [single push and impact](single-push.md) to check footing, release, travel and the reaction to individual contacts.

## Stage speed

Use a wide profile with visible floor marks for travel. Let a launched actor cross the frame before tracking. Drop close to the floor on the catch. A high oblique view clarifies a dive. Save the sharpest foreshortening for the final hand or heel. In a rapid barrage let several strikes play without cutting. A brief held silhouette can punctuate the finish before separation and a low, asymmetrical recovery. Keep the attack axis consistent.

At a cut on contact, compare the same pose through both lenses. Keep the point of impact in a similar part of the screen. If a stronger angle moves it too far, reframe or cut during the approach. Watch the first recoil and head delay with camera shake disabled.

## Optional accents

Ask what the effect should reveal. If requested, enable the paired stage renderer with this example Direction.json treatment. All intervals here use director frames. Replace Lead with a cast name.

~~~json
{"treatment":{"duel":true,"rush":[ [18,29] ],"overdrive":{"aura":0.72,"flare":[ [19,28] ],"ink":[ [41,43] ],"dust":[ [35,"Lead"] ]}}}
~~~

Use exactly two actors for this treatment. Set the aura by silhouette, keep the interior face visible and taper launch trails along prior world positions projected through the current camera. Trigger the burst at the actual world contact. Finish it before the next hit. Use --plain for a clean view. A hard flash or silhouette needs an explicit editorial reason. Avoid repeated full-screen flashes.

Repackage the take after changing markers. The local PlayTake option combatAccents=true enables gold outlines, short trails, cinders, contact bursts and landing sparks on a take built with overdrive. Inspect stop, backward seeks, skipped frames and restoration. The film's compositing and speed background remain renderer effects. Keep gameplay separate.

Set `kind` on the actual contact for local playback. Use `guard` or `parry` for a smaller burst and `palm` or `check` for a quiet placement. Keep a miss in `performance.events` so it stays out of the hit count. The reviewer uses the declared intent. The local effect schedule reads the contacts and treatment.

For a requested short-range beam, plant the support, turn the ribs and settle the palm near the fitted target. Show the brace and compress the receiver at ignition, then send the receiver along the exit line. Let the firing arm extend into the release. For the optional local preview, merge a `beams` list into `performance` alongside the overdrive treatment. Use actor and joint names from the take.

~~~json
{"performance":{"beams":[{"start":32,"fire":37,"end":41,"from":{"actor":"Lead","joint":"RightHand","landmark":"palm"},"target":{"actor":"Counter","joint":"UpperTorso"}}]}}
~~~

Choose a fitted palm landmark or omit it to use the joint center. R6 uses `Right Arm` and `Torso`. The local beam follows these points and extends beyond the receiver. Check its angle at the release and during recoil. A drifting hand or a twisting target can sweep the beam off the intended axis. End the cue before the firing hand drops.

In the audio session split gloves, boots, attack air, low pressure, aura, landings, debris, tails and music. Lead the whoosh, land the initial transient on contact, leave space for the reversal and check the final encoded mix. Preserve editable stems. Compare full speed, half speed, silence and the locked witness view before accepting the shot.
