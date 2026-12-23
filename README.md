# KyronixStudiosCharacters

Make custom Roblox R6 and R15 actors, animate them, and export editable Blender projects and Roblox animation sequences.

## Quick start

**Attach a character image and ask for R6 or R15.** The skill [generates a turnaround](references/turnaround.md) first, then builds from those ten views and checks the result against your original. Use `/turnaround` for the sheet alone. See **Studies/Turnaround/Guide** in the vault.

[Match a reference](references/replication.md) with /replicate, /replicatemotion, /replicatepose, /replicatecamera or /replicatemodel. Choose /replicatestyle to apply the style to a new design or movement. Run /compare to inspect differences and /refine to repair a revision.

Try the offline frame marker and the two-camera example in **Runtime/Replication** in the vault. Use FFmpeg and ffprobe for video.

For fast action, start with [fight rhythm](references/fight-rhythm.md) and [single push and impact](references/single-push.md). The vault includes the Overdrive study.

For comic hair, costumes, directed performances and local Studio checks, open [Fitted production passes](references/production-passes.md). The vault pairs a native R15 pose gallery with a worked two-actor rehearsal.

For an existing character, [inspect its rig and fit the movement](references/animation.md). Keep the same modeling workflow for R6 and R15. Open **Animation/Performance lab** in the vault for 40 core studies, eight performances, three transitions and the R6 reference browser.

[Animation tiers and examples](references/motion-lab.md) cover /basic, /standard, /advanced, /elite and /cinematic. Try `/both /advanced animate a cautious approach, a sudden recoil and a controlled stop`.


Open this folder in Codex or extract the .skill archive as a ZIP under your Codex skills folder. Keep **KyronixStudiosCharacters Vault** beside the skill or on your desktop. Run `python studio/library.py path` to see which folder is active. The old `R6R15 Vault` name still works. Use `--vault "path to folder"` for a single command or set `R6R15_VAULT` for a permanent override.

Try these prompts with `$kyronixstudioscharacters`. The slash labels are prompt shortcuts.

- `/model /r15 /high` Build this character from my image. Show the turnaround and the fitted outfit.
- `/both /acrobatics /extreme` Backflip into a double jump and three tornado kicks. Give me a normal and slow comparison.
- `/moveset /combat /weapon` Build a heavy sword sequence with footwork, contact markers and a recovery.
- `/fix /mobile` Check feet, sleeves, grip and weapon clearance before simplifying.
- `/model /r6 /high` Draw this expression, ink the hair and give me ultra detail with a full-body render and a 4K close-up.
- `/sprint /r6` Start low, launch into four steps and brake. Show both boots in profile.
- `/sprint /both /wind` Bank around a corner. Compare the clean run with short wind strokes.
- `/replicate /cutscene` Match this clip's poses and timing. Show a fixed view before the camera edit.

## Find and fix a problem

From the skill folder, run `python studio/library.py notes "sliding feet"` or replace the topic with "hair crown" or "stiff injury". Open **Index/Repair** in the vault for the first pose to inspect. **Index/Beat comparisons** links paired R6 and R15 exports with timing and floor measurements.

Try `/diagnose` with a fitted export. See [how to read a motion report](references/motion-lab.md#inspect-an-export). Run `python studio/library.py links` to check local note links.

For two actors, run `python studio/performance_review.py Take --fps 60` on the fitted take. [Partner motion review](references/performance-review.md) shows where to inspect a sliding boot, an accidental crossing, a weak reaction or a cut that shifts the hit. Use the delivery frame rate for `--fps`.

## Character workflow

[Build one part at a time](references/fitted.md). Fit the proportions and joint centers, draw the face, shape the hair and construct layered clothes. Check both inner arms in a raised pose. Check the exported model from all sides, overhead and with raised hands before animating. The modeling tools use [this project format](references/painted.md). See [hair fitting](references/hair.md) and [approval checks](references/quality.md). Use `python studio/library.py model "Hair construction"` to find the private Studio examples and the Blender flow study. For sculpted cuts, merge the roots before painting and check both the exported surface and scalp coverage. Try `/fix /r6` Fit this hair to the existing head and show the crown, profile and rear.

For fitted bangs the [hair guide](references/hair.md) covers forehead contact and close-up inspection from both sides.

For expression matching, skin shading and 4K review, see [ink and expression](references/ink.md).

## Expressive motion

For a fast chase, start with [rhythm and running](references/flow.md). Choose `Sprint` for a loop, `SprintBurst` for a start and stop, or `SprintTurn` for a corner. The vault includes eight paired studies in **Studies/Flow**. Run `python studio/library.py find "chest injury"` or `python studio/library.py find "run"` to find the editable examples.

```sh
python studio/build.py RunStudy --rig both --moves Sprint,SprintBurst,SprintTurn,Wince
```

Wind stays off until requested. For a film, use the [staging guide](references/direction.md) to mark contacts, position the actors, review camera angles and extract a reusable section.

Try `/both /anime /combo` with a slip, a counter and a turning kick. Ask for a fixed-view comparison at normal and quarter speed. Use [the posing guide](references/performance.md) for R6 limb offsets, independent R15 joints, custom boots, hand targets and synchronized characters. The vault has a four-way comparison under Studies/PoseStudies.

```sh
python studio/build.py Practice --rig both --moves SlipCounter,Rush,Orbit --look extreme
```

## Local tools

Install Python 3.12 with `python -m pip install -r requirements.txt`. Blender 5.3 is used for the editable project and GLB exports. FFmpeg and ffprobe on PATH enable video analysis. The optional review renderer needs desktop OpenGL 3.3.

```sh
python studio/build.py Measured --bind MotionBind.json --moves Jog,SlideDodge --look agile
python studio/build.py Example --rig both --moves Tempest
python studio/library.py find unarmed
python studio/library.py verify
python studio/check.py
```

Search includes core moves, paired studies and showcase sequences. Use `python studio/library.py find "R15 fitted breakfall"` to narrow results by rig, folder and move. Keep each sequence with its matching kit, event path and measured bind when present.

Timing references use the motion index. Add `--live` to search the source files directly. Run `python studio/library.py index` after intentional library edits, then verify. Keep each character project with its own Parts, Stages, Source and Plan.json for repeatable builds.

Use a new output directory. See [character production](references/characters.md) and [Studio import](references/assembly.md). Custom visual actors require fitting for a specific playable avatar. The vault contains the private source library, full examples, previews and sound. The installable skill works independently.

Based on Xyzin's MIT-licensed R6 toolkit, preserved under scripts and references. The separate source packs and user artwork stay in the local vault.
