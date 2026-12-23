# R6 stock play test (issue #12)

**Why:** Adaptive Animation went to full release on 29 Apr 2026 and the Studio beta toggle that older advice said to
turn off is gone. Two Studio Bugs threads (May–Jul 2026) report R6 animations imported from Blender playing with a still
Torso or stiff limbs, with no fix. A clip can pass every critic gate and still play wrong in current Studio, so every
delivered clip gets played on a stock R6 rig in your test place and checked joint by joint.
Sources: [Full Release: Adaptive Animation](https://devforum.roblox.com/t/full-release-adaptive-animation-use-one-animation-across-any-rig/4605672),
[Adaptive Animations Breaks R6 Blender Importing](https://devforum.roblox.com/t/adaptive-animations-breaks-r6-blender-importing/4636035),
[Animations imported onto R6 rigs don't work since Adaptive Animations](https://devforum.roblox.com/t/animations-imported-onto-r6-rigs-dont-work-since-adaptive-animations/4713305).

## How to run (Studio MCP, a private test place only; nothing is published or saved)

1. **Import** the baked clips. HttpEnabled is off in your test place, so the data goes inside the script:
   `python toolkit/studio/clip_to_luau.py <out_dir> Name=rig_driven/Name.rbxanim [...] [--loop Name]` writes one
   `<Name>.lua` per clip (5 decimals); run each with `execute_luau` (Edit). It builds the same KeyframeSequence as
   `import_clip.lua` (HRP weight 0 → Torso → limbs, Linear) in `ReplicatedStorage.R6Anims`.
   (`import_clip.lua` over `blender/serve.py` still works where HttpEnabled is on.)
2. **Edit check:** run `toolkit/studio/r6_playtest.lua` with `CONTEXT = "edit"` in the Edit datamodel. A stock R6
   (`CreateHumanoidModelFromDescription(..., R6)`) plays each clip through its Animator; `Animator:StepAnimations`
   samples it at every 1/60 s.
3. **Runtime check:** start Play, then run it with `CONTEXT = "server"` (a stock R6 NPC, real-time playback sampled
   every Heartbeat) and `CONTEXT = "client"` (the player's own character). The client check needs an R6 player. This
   place spawns **R15**, so swap the player in the play session first, as in the skill's § Player characters in game.
   On the server, build the R6 from `old.Humanoid:GetAppliedDescription()`, copy over the StarterCharacterScripts the
   model doesn't already have, then set `plr.Character = r6`, `r6:PivotTo(old:GetPivot())` and `old:Destroy()`.
   The swap lasts only for that play session.
4. Each run tests every `Workspace.Retargeting` mode in `MODES` and puts the original mode back at the end. The modes are
   Default, Disabled and Enabled (`Enum.AnimatorRetargetingMode`). **PASS** means every joint is within 0.001 studs / 1°
   (edit) or 0.01 / 2° (runtime) of the clip's own poses, and every joint moves at least half as far as the clip asks.
   That second test is aimed at the reported bug (Torso still, limbs stiff). A stiff joint already fails the error
   tolerance, so the stiff flag only names which joint fails and by how much.
   Each mode is read back after it is set; a mode that doesn't take is skipped and reported. The live contexts take
   about the clip length plus up to 5 s per clip and mode, so keep `CLIPS` to a few per call. If a call is cut off,
   Retargeting stays changed (reset it by hand). Stock rigs are removed at the start and end of every
   run, and this run's tracks at the end (a cut-off run's tracks on the player's character are not).

## Results, 2026-10-09 (Studio 0.742.0.7421053; place default `Workspace.Retargeting` = Default)

**Provenance:** the edit run used the committed `r6_playtest.lua` (only its return line changed to print sizes instead of
the JSON). The play-session runs (server, client, load-time) used condensed inline copies of the same logic, pasted
through execute_luau. The last fixes (mode read-back, cleanup on error, max weight, FAIL on no runs) have run in Edit
only; the load-time copies did include the read-back.

Clips: M1_Jab_v8 (shipped M1 v8 jab, 38 keys, 0.617 s), Dash_F_v2 (34 keys, 0.550 s), ActionRun_v5 (looped, 37 keys,
0.600 s), all from `rig_driven/` through `clip_to_luau.py`.

27 runs = 3 contexts × 3 modes × 3 clips, plus 6 in the load-time session below.

| context | rig | Default | Disabled | Enabled | worst error (any joint, any mode) |
|---|---|---|---|---|---|
| edit (StepAnimations, 60 samples/s) | stock R6 | 3/3 PASS | 3/3 PASS | 3/3 PASS | 0.00056 studs, 0.056° |
| server (play, Heartbeat) | stock R6 NPC, anchored | 3/3 PASS | 3/3 PASS | 3/3 PASS | 0.00056 studs, 0.056° |
| client (play, Heartbeat) | player's own R6 (swapped in), Animate idle at Core underneath | 3/3 PASS | 3/3 PASS | 3/3 PASS | 0.00056 studs, 0.056° |

- **Load-time check (the issue's "test Workspace.Retargeting = Disabled"):** Retargeting was set to Disabled in Edit and
  a new play session started with it; the server and client both read back Disabled. In that session, server (stock
  NPC) and client (the player's own R6) runs were 3/3 PASS each, worst 0.00056 studs / 0.048°. Retargeting was
  then put back to Default.
- **The Torso (RootJoint) and all four limbs move fully at runtime** in every mode. Each joint's travel matched the
  clip's (figures from the Default server run): for example, ActionRun_v5 legs moved 155° / 153°, arms 140° / 154° and the Torso 34°; M1_Jab_v8 Torso 58°.
  In current Studio, with this import route (our own KeyframeSequence builder), **the reported bug does not reproduce,
  and no Retargeting mode changed the result** for an R6 clip on an R6 rig. In the edit run (the committed file) each mode read back after it was set; in the load-time
  session the server and client both read back Disabled. This doesn't prove the Animator reacts to the property at all: a mode that changes an R6
  clip was never seen, so there is nothing to compare against. Neither DevForum thread is contradicted, because they report the Blender add-on import path and (the first thread) FBX, which were not tested here; our
  pipeline's add-on is RBXMonkey (see What's left).
- The ~0.0005-stud / 0.05° residue is the same in every context and mode. Its cause wasn't isolated (not measured). It is within the skill's 0.0006 studs / 0.53°
  exactness check: just under it in position, well under it in rotation.

**Harness pitfalls found (measured, fixed in `r6_playtest.lua`):**
- The **first Heartbeat after `Play()`** comes before the Animator's first step: `TimePosition` is 0 but
  `WeightCurrent` is 0 and the joints are still at rest. The first server run read this as 83° (ActionRun_v5) and 143° (M1_Jab_v8) errors at t = 0 on every
  joint of the clips whose first pose isn't rest; Dash_F_v2, whose first pose is the rest pose, passed. Samples with weight
  < 0.999 are now skipped and counted (`skipped`); a run with fewer than 2 samples fails.
- **On a character that persists between clips** (the client check), the previous clip's track was still blending at
  the same priority (Action, weight ~0.2) into the next clip's first frames. That produced 17–23° errors (ActionRun_v5, M1_Jab_v8) in the Disabled and Enabled runs, which came after
  Default, so it looked like the mode was the cause. A rerun in the order Disabled, Default, Enabled, Default showed
  ActionRun_v5 17.8–23.4° off at t = 0.017 in every mode, both Default runs included, with another Action track at
  weight 0.17–0.22 still playing. The harness now
  waits for other tracks at the same priority or above to finish, then `Destroy()`s each track after use.
  `Enum.AnimationPriority.Core` has Value 1000 but is the lowest priority; the wait ranks it below Idle.

## What's left

- RBXMonkey's own "Import Animation" path (live sync / file) and the FBX importer, the kinds of import the DevForum
  threads report (add-on path; FBX in the first thread), are not covered. They need the user's Studio UI. Run `r6_playtest.lua` on the KeyframeSequence the plugin
  saves (point `CLIPS` at it after moving it into `ReplicatedStorage.R6Anims`).
- Published assets (`rbxassetid://`) on a live server are not covered: the user isn't uploading yet.
- More clips: the greatsword set (weapon Motor6D `Handle`) and the fairy (scaled model) are untested here.
