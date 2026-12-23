# Blender and Roblox delivery

Use [expressive modeling and animation](performance.md) for fitted motion, separate R6 and R15 posing, deliberate timing changes and synchronized training pairs. The paired workflow allows brief R6 limb separation for a clear silhouette. Review each supporting surface in the extreme pose.

For custom actors follow [fitted construction](fitted.md) first. Review each part separately, including the hidden side of each arm, before assembly.

## Choose the correct bind

The supplied visual actors are custom rigid R6 and R15 hierarchies. Use Character.blend for editing, Bind.glb for a rest-pose skinned import, Motion.glb for a baked action with travel, or Pieces.glb for the separate MeshPart route below. Do not combine baked travel with a second displacement controller.

1. In an empty Studio test place import Pieces.glb as individual meshes at their original axes and proportions. Preserve names and check the palette. Insert StudioKit.rbxmx and the desired KeyframeSequence .rbxmx into Workspace. The kit contains readable ModuleScripts with no auto-run code.
2. Name the imported pieces model Pieces. For the R15 example run this in the command bar on that isolated copy. Use KyronixR6 for the other rig.

```lua
local kit = workspace.KyronixR15
local actor = require(kit.Rig).assemble(workspace.Pieces, require(kit.Assembly), CFrame.new(0,0,0))
actor.Name = "TempestActor"
actor.Parent = workspace
```

The utility expects named, axis-aligned objects with centered geometry bounds. It returns a non-colliding AnimationController display actor with an anchored root. If the importer baked rotations, changed names or collapsed objects, fix the import first. Verify rest appearance and the pose axes in the animation editor. To use an existing Humanoid, preserve its joint types, collisions, attachments and body scale. Calibrate that rig instead.

3. To measure a neutral clone, align a CFrame to its forward direction at floor height directly below the root. Capture the JSON string returned by `require(kit.Rig).measure(clone, floorFrame)` intact, avoiding truncated console output. The probe reads Motor6D and AnimationConstraint frames. Reject duplicate parents, missing parts or non-neutral poses. Review foot bounding corners, especially on irregular footwear. Supply the saved data with `--bind Rig.json --rig R15` and a fresh output folder. Measured exports are clips for that skeleton. The default generated Blender character is a separate target. Repeat for R6.

## Playback and combat

After loading an authorized animation onto the target Animator, pass the track and corresponding event module to Playback. An example for an anchored preview actor:

```lua
local kit = workspace.KyronixR15
local actor = workspace.TempestActor
local start = actor:GetPivot()
local stop = require(kit.Playback).start(track,require(kit.Events_Tempest),{
    actor=actor,
    move=function(offset) actor:PivotTo(start*CFrame.new(offset)) end,
    cue=function(name,t) print(name,t) end,
})
-- Keep stop for interruption, death or scene teardown.
```

For gameplay, use an authoritative movement controller with swept obstruction checks, ground detection, permitted extra jumps and explicit release. Stop when blocked and return false from move. Do not pivot a live player through obstacles. Do not apply both an impulse and the sample path. The optional --baked switch is for visual playback inside the sequence. The .events.json owner field distinguishes those contracts.

Use Combo.new(allowed,emit) on the server with a table of permitted event records. Call start(key,now), step(now) each tick and cancel() on stun or death. Buffer opens the queue and Cancel permits a transition. Validate actor state, distance and cooldown upstream. Resolve each legitimate contact once on the server with the game's own hit logic. No supplied module grants client damage. Author victim recovery and interruption separately.

Playback accepts an optional client timeline from KyronixStudiosVFX's VFXTimeline module and an effects table keyed by marker. Each entry supplies spec, origin as a function returning a fresh CFrame, and options. Warm templates before play. Resolve each foot or weapon socket at contact. Use ChargeStart, Takeoff, DoubleJump, SpinStart, Kick01, Kick02, Kick03, Landing and Recovery. Stop handles on interruptions. For cinematics, drive a single shot director from the animation clock or the film time map. Match REAPER cues to the presentation time after retiming, and restore camera ownership on skip. The included score is generated locally.

[Roblox animation events](https://create.roblox.com/docs/animation/events) and [AnimationConstraint](https://create.roblox.com/docs/reference/engine/classes/AnimationConstraint) describe the engine interfaces. Test the actual import, scale, marker delivery and final playback in Studio. No publication or asset IDs are required by the offline build.
