# Character production

Use [expressive modeling and animation](performance.md) for fitted motion, separate R6 and R15 posing, deliberate timing changes and synchronized training pairs. The paired workflow allows brief R6 limb separation for a clear silhouette. Review each supporting surface in the extreme pose.

For image-based characters, [generate and measure the turnaround](turnaround.md) before [fitted construction](fitted.md). Review each part separately, including the hidden side of each arm, before assembly.

## From reference to a model

Start with [painted production](painted.md), [hair fitting](hair.md) and [quality rules](quality.md). Use the vault donor or a verified named rig. For a motion-only request preserve the existing character. Calibrate playback and export each target separately. The explicit Warden palette fixture is retained only for legacy tool tests.

## Author a performance

Start with a beat table and a gesture line. Separate preparation, impulse, hang, counter-turn, contact, recoil and recovery. Carry momentum across chained moves. Avoid resetting to idle between hits. Direct the face and chest before the striking limb. Give repeating attacks different heights, timing and recovery.

Use `python studio/build.py Work --moves Tempest,Jab,Cross,Slash,Finisher,Dash,Guard,Recoil,Stagger,Idle,Walk,Run` to inspect editable motion sources. The first entry supplies the Blender action. Rebuild a specific action using `python studio/build.py New --source Work/R6/Tempest.motion.json --moves Spiral --rig both --look extreme --style assassin`. For independent clips use fresh directories.

Each row starts with seconds and continues with degrees in this order:

- Root pitch, yaw, bank, chest twist and chin.
- Right then left arm, each as lift, elbow bend, outward spread.
- Right then left leg, each as lift, knee bend, outward spread.

Keep pitch and yaw continuous, including turns over 360 degrees. The rig faces -Z. Use a consistent floor frame. The optional flight list gives launch time, second impulse, landing, height at second impulse, nominal second apex and forward distance. The solver fits two parabolas with equal effective gravity. Root travel is separate by default. Markers map event names to seconds. At 60 fps the Tempest example kicks land on 84, 102 and 123. Compare approach and follow-through on adjacent frames. Spin timing must remain legible without the effects or camera.

Styles adjust head bias and arm spread. Use arrogant, assassin, berserker, martial, demonic, divine, heavy, mechanical, playful or exhausted. Author the rest of the performance deliberately. For snappy attacks hold the chamber then accelerate in the last few samples. For heavy moves anticipate early, overshoot, then let weight settle. For smooth moves broaden reversals. For extreme or anime moves push the line of action, vary hang and snap to a clean silhouette. Realistic motion needs measured reach and a physically justified trajectory. The cinematic edit can retime playback while preserving hit frames. Avoid globally speeding a clip up to make it feel powerful.

## Retargeting and contact

Keep the motion source and regenerate for each rig. For measured rigs see assembly.md. A marker schedule survives either direction. R6 reduces the bend to an endpoint direction, with limited socket compression during landings. R15 distributes motion over the waist, elbow, wrist, knee and ankle. Use optional targets for support, two-hand grips and fixed contacts. Example:

```json
{"side":"Right","limb":"arm","span":[0.1,0.4],"fade":0.05,"target":[1.03,3.3,-1.12],"tip":[1.15,2.28,0],"pole":[2.5,3,0],"orientation":[0,0,0]}
```

Place entries in the motion's targets list. Supply a bind-space tip for rigid R6, a pole for R15, optional xyz hand orientation in degrees, and optional follow naming the driven part of a moving grip. Order the dominant hand first. The solver clamps unreachable R15 goals and aims rigid R6. Check residual distance and adjust the body, grip or steps. A stock clip lacks these semantic targets. Inspect existing clips with scripts/ref/kfseq.py and scripts/ref/carry.py, then author the shared channels. Do not promise lossless conversion of arbitrary files.

## Study and verify

Search with `python studio/library.py find katana`. Inspect the GIF, numbered JPG and JSON together. `python studio/library.py match Katana1 --source Work/R15/Slash.motion.json --out DrawCut.motion.json` warps a single attack around its contact. It transfers timing only. The vault's tools/posekit/phys.py, gate.py and steps.py illustrate flight and foot checks. Work in the source tool's stated conventions. For video use `python scripts/ref/clip_breakdown.py analyze clip.mp4 Study`. Run `python studio/study.py clip.mp4 Sheets --hits 1.4 1.7 2.05` with the actual impact times. Inspect at about 15 fps first, then source frames around contacts, flashes and cuts. Track the environment separately so a camera pan never becomes root travel. Mark low-confidence occlusions. Compare normalized screen landmarks and pose silhouettes, with camera locked before adding an edit.

For painted projects run `python studio/board.py Work` with Blender on PATH. Only for legacy palette actors run `python studio/board.py Legacy/R15 Legacy/R6` to render four views and twelve pose samples from Character.json. Inspect Checks.json for peak speed, exported transforms, floor, stance, weapon tip and flight segments. Sweep hands, shoulders, heels, weapon edge and attached gear through torso and obstacles between contacts. Review front, side, rear and three-quarter, then normal speed and slow motion. Inspect actual collision, interrupt, priority, loops, foot sliding, latency and mobile performance on target before shipping. A good numerical score cannot certify visual clearance.
