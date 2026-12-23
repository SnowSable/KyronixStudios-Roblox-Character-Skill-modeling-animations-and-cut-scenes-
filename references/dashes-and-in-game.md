# Dashes, skills and playing clips in game

Working examples: `scripts/gen/dash2.py` (dash framework), `scripts/gen/dash1.py` (running cross), `scripts/studio/` (import and play test).

## Dash poses (HQ R6 Combat Dash W/S/D, exact; 0.283 s, pose in by f4, held, the game fades out)
| Dash | Torso (pitch + fwd / roll − = top right / yaw + = face left) | Limbs (world swing / abduction; foot height) |
|---|---|---|
| Forward (W) | 27 / −28 / +58: a **twist**, not a dive | right arm reaches +113 / −53 across, left arm trails −84; legs −64..−79, feet 1.4–1.7 up |
| Back (S) | **−31** (leans back) / +14 / +31 | right knee up +67 (foot 1.7), left leg −31 / −27; arms out 18–35 |
| Side (D; A = mirror) | −12 / **−44** into the travel / +19 | outside leg 70° out (foot 2.4), inside leg −50; left arm out 40, right arm +52 / −30 |

Other dashes measured: one at 0.717 s rolling 54°; a forward dash of 0.7 s that dives to ~93° pitch then glides into a hold.

**Build:** `scripts/gen/dash2.py` is the framework (a 4-limb model: [swing, abduction, detach xyz] in torso space for arms and legs, `build(keys, planted)`, left = mirror of right). Its own poses were read off contact sheets and came out 57° off in yaw, so take the poses from the table above or carry them from your reference's keyframes with `ref/carry.py` (`video-and-reference-numbers.md`). Carry the reference's keyed poses (its f4, f7, f11 at our f10, f13, f17) and put house timing around them: stand f0 → dip f3 (−0.18) → 7 f launch (U3; the reference snaps in 4 f at 52°/f) → carried f10–f17 → land f23 (−0.22) → settle f28 → stand f33 (0.55 s); time warp reference (0, 4, 7, 11, 17) → ours (3, 10, 13, 17, 23). Lift the body so nothing goes under the floor while carried, and while planted pin each foot under its hip (leg aimed at the socket): no skate at take-off and landing. Result: carried-pose RMS torso ≤ 1°, legs 1–7°, arms 1–14°; peak ≤ 34.2°/f, jerk ≤ 11.3. A planted weight goes 1 → 0 at lift-off and 0 → 1 at landing: check the ramp direction (an inverted ramp spun the legs 190°/f).

**Dash function (U24: a dash moves the character):**
- Direction = `Humanoid.MoveDirection` (forward if idle). At the start, snap the body to face the **camera's** flattened look so A/D/S give side/back dashes (with default controls the character turns toward its movement, so every dash would otherwise be "forward"). Pick the clip from the dominant axis of the direction vs that facing.
- Set `root.AssemblyLinearVelocity` horizontally each Heartbeat: 60 studs/s easing to 35 % over 0.22 s (~9.7 studs). A LinearVelocity first try moved only 3.3 studs from standing (it fought the Humanoid).
- `AutoRotate = false` during, a `Dashing` attribute, 0.6 s cooldown; clip priority Action2.

## Binding skills (avoid key conflicts)
A pattern that worked: a `SkillSets` module (a list of sets {name, binds = {skill, keys}}; the first is the default) and one `Skills/<Name>` module per skill (`return function(ctx) ... return function(inputState) end end`, where ctx holds the character, humanoid, root, animator and a `load(name, priority, looped)` helper). A character script binds the selected set with ContextActionService (touch buttons for free) and rebinds when a player attribute changes; a small GUI picks the set. Existing input scripts should respect the active set. Strike timing as attributes (`Attacking` from the plant, `StrikeImpact` at contact) so sprint can brake and hitboxes and VFX can hook in. Watch for conflicts with Shift Lock and any debug tool bound to Shift. Test with real key presses and a server-side listener; `ContextActionService:CallFunction` isn't allowed from plugins.

## Player characters in game
- **The place must spawn R6:** Game Settings → Avatar → R6 (warn when `humanoid.RigType ~= R6`). To test before that, swap in a play session: `Players:CreateHumanoidModelFromDescription(old.Humanoid:GetAppliedDescription(), Enum.HumanoidRigType.R6)`, clone the character scripts in, set `player.Character`.
- **Sprint:** hold → WalkSpeed 16 → 24 (4 while `Attacking`); play the run while moving and grounded (`MoveDirection.Magnitude > 0.1`, `FloorMaterial ~= Air`, not `Dashing`), fade in 0.15 / out 0.2 so jump and fall still show; priority Movement overrides Animate's Core walk; rate = horizontal speed / authored speed (15), capped at 1.3 (1.6× looked frantic).
- **Studio vs live:** `KeyframeSequenceProvider:RegisterKeyframeSequence(seq)` returns a temporary id for Studio only: use it **as-is** (adding `rbxassetid://` makes it never load) and allow ~0.2 s to load. Live servers need the published asset id.
- **Exactness:** build the KeyframeSequence from the baked `.rbxanim` (`studio/rbxanim_to_json.py`, `studio/clip_to_luau.py`) (HumanoidRootPart pose weight 0 → Torso → head and limbs, Linear easing, position + quaternion with sign continuity between keys; 5 decimals for anything shipped: every bake round-trips within 0.00025 studs / 0.093°; 4 decimals is not enough; 3 only for previews).
- **Three ways into Studio:**
  1. `python scripts/studio/clip_to_luau.py <out_dir> Name=path.rbxanim [--loop Name] [--end Name]` writes one self-contained Luau script per clip (no HttpService); run it in Studio (command bar or a Studio MCP).
  2. Any length in one call: `studio/rbxanim_to_json.py` → `blender/serve.py` (a local HTTP server on 127.0.0.1:8766) → `studio/import_clip.lua` (HttpService:GetAsync; needs HttpEnabled) → stop the server.
  3. **No Blender or RBXMonkey at all:** `gen/rbx_export.rbxmx(frames, name, markers=...)` writes a KeyframeSequence `.rbxmx` straight from the generator; in Studio: Insert from File, then right-click → Save to Roblox.
- A sequence registered with `KeyframeSequenceProvider` loads asynchronously (track Length 0 on the same frame): yield before playing it. Long Luau payloads go in checksummed chunks; one 19k-character paste dropped 168 characters.
- **Verify in play:** pause the track (`AdjustSpeed(0)`), step `TimePosition`, and compare the numbers to the generator.
- **Stock R6 play test before delivery:** since Adaptive Animation's full release (29 Apr 2026), DevForum bug threads report Blender-imported R6 clips playing with a still Torso or stiff limbs. Run `scripts/studio/r6_playtest.lua` (steps in `scripts/studio/PLAYTEST.md`) in Edit and in Play (a server NPC and the player's own R6) under each `Workspace.Retargeting` mode. Measured 2026-10-09: 27/27 PASS within 0.0006 studs / 0.06°. Test in a private place; the script never publishes or saves.
- **Moves that travel:** `scripts/studio/TravelMoves.lua` plays the clip and moves the root along its curve (`weapons-and-stances.md`).
- **Sharing clips:** Roblox has no public sharing for animation assets (you can share with connections, groups and specific experiences). To give a clip to someone else, hand over the file (`.rbxanim` or `.rbxmx`) and let them publish it under their own account or group. Follow Roblox's Terms of Use for anything you upload.
