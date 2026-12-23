# Roblox API facts and debugging

## API (Roblox Creator docs)
- **Play:** `animator:LoadAnimation(anim)` (Animator under the Humanoid, or AnimationController + Animator); `Play(fade = 0.1, weight = 1, speed = 1)`, `Stop(fade)`, `AdjustSpeed`, `AdjustWeight`, writable `TimePosition`, `Looped`; events `Stopped`, `Ended` (after the fade), `DidLoop`; markers via `GetMarkerReachedSignal` (KeyframeReached is deprecated). `Animator:StepAnimations(dt)` previews in edit mode. `Humanoid:LoadAnimation` is deprecated. Load each animation once per character and reuse the track: past 256 tracks on one Animator, new animations stop playing.
- **Priority:** Idle 0, Movement 1, Action 2, Action2–4 3–5, Core 1000; set on the KeyframeSequence or `track.Priority`.
- **Replication:** animations a client plays on its own character replicate; client-owned non-character models don't; play NPC animations on the server.
- **Default animations:** a server Script on `CharacterAppearanceLoaded` stops the tracks and sets the `Animate` ids (`run.RunAnim`, `walk.WalkAnim`, `jump.JumpAnim`, `idle.Animation1/2`, `fall.FallAnim`, `swim.Swim`, `swimidle.SwimIdle`, `climb.ClimbAnim`); several per state are weighted (weight ÷ total); the stock script re-rolls the idle only at a keyframe named "End", with a 0.0 s cut (`locomotion.md`).
- **KeyframeSequence:** Keyframe (`Time`) → Pose tree rooted at `HumanoidRootPart`; Pose `CFrame` (translation = detach), `Weight`, easing (applies to the segment leaving it); `Loop`, `Priority`. Skip `Weight == 0` placeholder poses when reading. FK: `Part1 = Part0·C0·Pose·C1⁻¹` with full C0/C1. Loops: duplicate the first pose at the end.
- **Editor:** 30 fps; the Curve Editor converts one way to CurveAnimation (Euler).
- **Permissions:** an animation plays only where permitted; publish under the game's owner or share it via the Creator Hub.
- **R6 rig:** Head 2×1×1, Torso 2×2×1, limbs 1×2×1, feet 3 studs below the HumanoidRootPart centre. C0/C1: Neck (0,1,0)/(0,−0.5,0); shoulders (±1,0.5,0)/(∓0.5,0.5,0); hips (±1,−1,0)/(±0.5,1,0). IKControl helps R6 little (no elbows or knees).

## Debug checklist
- **Nothing plays:** a published id missing `rbxassetid://` (but a `RegisterKeyframeSequence` id must stay bare), not permitted, the place spawns R15, the wrong owner, or the priority is too low.
- **Only the head animates:** `__PrimaryArmature` was exported instead of `InternalArmature`.
- **Pops at the loop:** key N ≠ key 0, or non-periodic splines or lags. **Spins between keys:** quaternion sign flips.
- **Snappy:** > 35°/f, velocity jumps at keys, shakes, 1-frame snap-backs, or stop-start bursts. **The whole body freezes on one frame:** two consecutive keys share limb values (PCHIP zero slope).
- **Stops at contact:** little yaw after contact (~10°); keep twisting 10–12 f.
- **"Clipping":** limbs pushed into the torso (a lowered torso + a 2-stud leg); raise the torso or angle the legs. Joint overlap is normal for R6.
- **"Punching downwards":** a low, downward contact; raise the contact pose and level the last 3 frames.
- **A kick lacks snap / "lifts the leg then twists":** chamber during the coil, or the knee-up is faster than the kick. **"The arm follows the leg":** swing the off arm back.
- **Stiff torso:** locked pitch or twist, or roll slaved to yaw. **"Too much swaying" / bouncy:** large sway, roll, surge or bob; use the calm amplitudes.
- **The back leg floats off behind the body:** the back-swing detach pushes the leg back (+z) and the trail stops short of horizontal; drop and tuck it under the hips and rotate it past horizontal (U22).
- **Arms ride high or float off the shoulder:** the back-swing detach lifts the arm (+y), the forward arm barely drops, or detach shoves it inward; drop the forward arm ~0.5 so its shoulder end sits at mid-torso, keep the back arm on the socket, shorten the back swing to −20..−63° torso space (U23).
- **"That's not a dash":** the clip never moves the character; add the velocity burst + directional clips (U24). **Side and back dashes all look forward:** the character auto-rotates toward its movement; face the camera at the dash start and pick the clip from the direction vs that facing. **A dash goes 3 studs from standing:** a LinearVelocity fighting the Humanoid; set AssemblyLinearVelocity each Heartbeat.
- **Doesn't look like the reference:** graph it (U25) before guessing; sheets misled on a dash's twist and lean direction.
- **A pose-tracked / retargeted look:** don't ship it; block the poses by hand (U26). **Crossed arms read as belts:** tilt both hands up toward the opposite arm and let the elbows stick out past the sides. **Arms freeze, then burst, between section keys:** arm values copied onto every intermediate key; give the arms their own timing.
- **Robotic / "connected":** twinning, linear arcs, socketed limbs, pendulum timing, small ranges.
- **Weak hits:** twist, lunge and extension not peaking together, a strike decelerating into contact, no coil.
- **Weapon arms hang at contact / "small range":** a square Tool grip; angle the grip (`attacks.md`). **The weapon goes through the face or belly:** hands mid-haft with an angled grip; move them to the end of the haft and lift the overhead hands forward. **"Shaking" after a slam:** roll flips, twist reversals or arm keys changing in the floor hold; settle one way (U27).
- **The arm sinks into the torso when twisted:** the R6 shoulder pivots at the arm's inner face; turn the arm about its centre line. **The blade spins in a still fist / pops on the draw:** unwind the grip roll during the pull and tween the back weld to the hand instead of swapping it. **Grapevine legs cut into each other:** step-close.
- **A sheathed sword floats off the back, or its crossguard hits the head:** re-pick the shared mount with the whole sword modelled; never animate the mount.
- **Leg tops sink into the torso after standing a stance up:** the sockets drop with the torso and the feet sit under them; lift the torso just enough on those frames, or make a bounce dip shallower. **A planted foot still on its heel or toe edge mid-stance:** the planted-feet easing is off, or the torso leans > 20° (sneaks: by design).
- **Standing on the side of the foot:** feet wider than the hips tilt the rigid leg; narrow the stance (U30). **The leg looks tilted from behind though its sole is level:** a toe-out foot on a deep toe or heel rest; cut the foot yaw. **The head looks up when it should hang:** check the head-pitch sign (+ = chin up). **The idle reads as a statue in game:** measure px at the Roblox camera; breathe through the shoulders and arms and offset the channels.
- **Feet skate on a step:** step key y < 0.35. **Feet skate on a landing or settle:** pin planted feet. **The swing foot skims the floor / the body hops in a run:** height solved from the lowest foot instead of the stance foot.
- **A rig drive doesn't take:** IK/FK drivers not re-evaluated (`update_tag()`). **A kick foot spikes under the hip:** splined foot positions; spline azimuth, elevation and length instead.
- **Preview cameras look up from below the horizon:** the view rotation order is wrong (yaw first, then raise).
- **A fidget variant never shows:** no keyframe named "End". **A fidget pops in:** its frame 0 isn't the base idle's frame 0.
- **Arms swing up the back when fading into a raised pose:** per-part slerp takes the shortest rotation; add an enter clip. **A re-hit or take-off pops in game:** Roblox's linear fade; ramp the weight by hand with a smoothstep.
- **Passes 35°/f but still looks snappy:** the speeds were measured per 60 fps frame (half the @30 number); double them, or measure with `metrics()`.
- **A Blender-imported R6 clip plays with a still Torso or stiff limbs:** run the stock R6 play test (`dashes-and-in-game.md`) under each `Workspace.Retargeting` mode.
- **Whole body freezes on one frame in a generator:** clear the pose model's spline cache between builds (`m1._PCH.clear()`); copy shared frame dicts before editing.
