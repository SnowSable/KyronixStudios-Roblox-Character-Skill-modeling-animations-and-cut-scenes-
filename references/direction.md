# Staging, cutscenes and reusable motion

Keep modeling and animation as the deliverable. Add a cinematic camera for a requested film, a plain witness view for motion review, and optional effects only where requested. A camera should clarify the action. Resolve missed poses before changing the lens.

## Read the shot

1. Use `timing.py` and the [reference workflow](flow.md). Write down source timestamps, cuts, hold lengths and playback changes. `timing.py --frames` includes the last frame. The cycle study uses an exclusive end. Use `--stage` only with a light flat floor below a dark backdrop. A cropped or hidden horizon is weak evidence.
2. Mark each support, the lowest pelvis, contact or miss, direction of recoil, final gaze and when the second actor reacts. Measure silhouette and spacing as fractions of the image. Mark hidden hands and feet as inferred. Separate narrator cuts, camera roll, lens changes and drawn accents from real travel. Keep an effects-only request free of copied camera motion.
3. Block the floor and both bodies on one clock. Work through pelvis, ribs, head, each shoulder, arms, then props. Establish who owns a grip at the exact handoff. Test the reach before closing a gap with a longer limb. At a low crouch, compare the hip-to-floor distance with standing height, then look for pressure in a boot, knee or palm.
4. Check a fixed profile and three-quarter view first. Keep a contact visible in at least one clear silhouette. Use wider two-shots to establish spacing, a lower profile to read a push and an off-center close view for expression. Lead a moving subject with clear space. Hold through the weight transfer. Cut on intent or a change of advantage. Preserve screen direction unless an intervening shot establishes the new axis.
5. Match the lens to the action. Measure headroom, heel clearance and hand separation against dressed vertices. A tiny hidden gap at an R6 socket is different from daylight through an entire shoulder. Inspect the view and adjust the pose first. Recheck the original view after changing any joint.

## Rehearse two actors

Use two fitted actor folders with their own `Export.json`, geometry, original textures, measured bind and editable Blender source. Assign roles to folders explicitly. The built-in rehearsal combines an acting study and a landing. It is a staging example that can be replaced or edited.

```sh
python studio/rehearsal.py Source --roles Greeter Runner --rigs R6 R15
python studio/take.py Source Take --actor Greeter=Cast/A --actor Runner=Cast/B
python studio/stage.py Take Poses.jpg --actor Greeter=Cast/A --actor Runner=Cast/B --board 0 8 16 24 36 49 61 69 --samples 1 --plain --cols 4
python studio/stage.py Take Film.mp4 --actor Greeter=Cast/A --actor Runner=Cast/B --width 1920 --fps 60
python studio/footwork.py Take Boots.mp4 --actor Greeter=Cast/A --actor Runner=Cast/B --role Runner --segment 0 70 1 --segment 13 50 .25 --fit
```

- `Source/Role.motion.json` holds the limbs and markers. `rehearsal.place` rotates the path, stage basis and stride heading together. Place local actions first, then author absolute targets and review tracks. Check the duration of every role.
- `Direction.json` contains `rate`, `end`, `cast` and `shots`. Give each shot a name, a purpose, the first frame and camera rows of `[frame, yaw, pitch, roll, vertical FOV, vertical span, u, v]`. Use degrees, studs and normalized image coordinates. The first shot begins at 0. A camera key at the cut belongs to the new shot. Use `target` rows of `[frame,x,y,z]`. Optional `follow` landmarks contribute weighted world positions. Use a fixed `locked` target and camera without a frame column when producing a `--locked` view.
- `footwork.py --fit` measures the body, clothes, hair and footwear for one constant zoom and height. It follows horizontal position to preserve floor interaction. With `--partner Greeter`, compare one actor per panel with independent boot indicators. Use a full-stage check for props and interaction.
- Review `Checks.json` for each actor and `Coverage.json`, `Playback.json` and, when requested, `Silhouette.json` for the whole shot. Check both the start and end of each cut. Add explicit `watch`, `contacts`, `framingChecks` and `separation` probes for the action that matters. An empty probe list gives no evidence of contact. Re-run with the actor folders after changes. Use `--direction-only` for camera edits to an existing take.

## Reuse a reviewed section

Keep a snapshot of the approved export, its bind, event file and motion source. Use a separate path for every test. For a clean, editable variation, retime or modify the original flow and recheck support. For exact playback on the same actor, retain the compiled poses. Cut on existing keys. Include both matching boundaries for a loop. The second copy of the first catch stays out of the marker list.

```sh
python studio/take_slice.py Take/Runner/R6/Runner.rbxmx Cuts RunLoop --frames 16 32 --rate 30 --heading 90 --loop
python studio/compare_motion.py Take/Runner/R6/Runner.rbxmx Cuts/RunLoop/R6/RunLoop.rbxmx --start 16 --offset 0 --frames 16 --headings 90 0 --limit .0035 .005
```

These example numbers assume an R6 take with a full repeating cycle facing 90 degrees at frames 16 and 32. Choose the actual contact pair. Use the original measured bind for the retained capture. A different actor needs a refit from the editable tracks. The comparison checks interpolated positions, rotations, sole heights and changing touch states. It removes declared yaw and initial horizontal origin by default. Use `--absolute` for a whole unchanged take. A comparison of two exports says nothing about unseen poses in a source movie.

## Playback

For Blender, run `python studio/bake_take.py Take LocalBake.json --actor Greeter=Cast/A --actor Runner=Cast/B`. Keep this machine-specific scratch file out of public packages. Use Blender in background mode with factory startup, auto-execution disabled, and `--python-exit-code 1 -P studio/edit_take.py -- LocalBake.json Film.blend`. Optionally append a user-provided audio path. Reopen the saved file with `-P studio/check_take_blend.py -- LocalBake.json Review.json` and inspect representative poses at each cut.

For local Studio rehearsal, import `CharacterTake.rbxmx` and the matching character sequences. Use dedicated fitted doubles and bind each role to its Model and KeyframeSequence. Call the returned `PlayTake` function with those two dictionaries and the options. Supply props and the local camera explicitly when needed. Use `manual = true` for seeking. Call `handle.seek(seconds)` or `handle.stop()`. Stop and restore before replaying. Test cancellation on the actual client. Keep effects and camera independent of the underlying pose clip. Report the precise environments verified.
