# Review: QA gates, the critic loop, ratings

Gates follow the house style (`house-style.md`); when you change a rule there, change its gate here. Most gates are computed by `scripts/critic/critic_tools.py` (`metrics()`), `scripts/critic/gs_review.py` (soles, weapons, arms in the head or legs) and `scripts/critic/gates_every.py` (every gate for every clip of a set, one line each).

## Units (read this before comparing any speed)
- °/f means **degrees per 30 fps frame**, measured by `critic_tools.metrics()` on 60 fps samples, unless marked @60 or K. So U3's 35°/f = 17.5° per 60 fps frame = 1050°/s.
- Measuring per 60 fps frame by hand (a 60 fps key list, a Luau port) and comparing with 35 loosens U3 2×: double it first. Jerk = the change of the @30 speed between consecutive 60 fps samples; compare jerk only through `metrics()`.
- K = reference numbers from `kfseq.summary(fps=30)` or a library catalog: typically 10–35 % (up to ~65 %) lower than `metrics()` on the same clip.
- **Fewest 60 fps frames for a whole-body turn under U3** (`critic_tools.min_turn_frames`; the selftest checks this table):

| turn | constant speed (a floor, not a usable curve) | smoothstep |
|---|---|---|
| 90° | 6 f | 8 f |
| 180° | 11 f | 16 f |
| 360° | 21 f | 31 f |

## QA gates (before showing anything)
- **Speed:** peak ≤ ~35°/f per part (lifted only when snap or real speed is asked for), jerk ≤ ~15, zero start/end speed on one-shots, loop seam key N = key 0.
- **Contact with the world:** no clipping (limb socket end inside the torso ≤ 0.15 in ≥ ~80 % of frames, never > ~0.45), level aim on attacks, no corner under the floor, planted slide ≤ 0.25 (0 for dash take-off and landing).
- **Detach** 0.3–1.1 where the style calls for it, **always toward or under the body, never carrying a limb away from it.**
- **Reference-matched clips (U25):** `ref_graph` RMS over the matched window, torso ≤ ~2°, limb swings ≤ ~10°, with the graph delivered and every deliberate deviation named on it.
- **Torso alive but calm (U4 + U21):** twist present, roll not a copy of yaw; sway ±0.05, roll ±3°, bob ≤ 0.05, surge ±0.05, pitch oscillation ±2° unless asked (`metrics()['torso_range']`). Runs: bounce 0.19 ± 0.02 following the reference curve.
- **Tucked back leg (U22), every locomotion clip:** trailing extreme ≤ −105° world, leg top within ±0.3 of the torso centre fore-aft at that frame, foot end ≤ ~2.3 studs behind the torso centre over the cycle.
- **Low, connected arms (U23), every locomotion clip:** at the forward extreme detach y ≤ −0.4 and the shoulder end within −0.25..+0.2 on the torso; at the back extreme detach y within ±0.1 and torso-space swing −20..−65°; no inward detach.
- **Soles (U30), every clip:** `gs_review.sole(frames)`: no side contacts (sideways tilt ≤ 3°), on-screen lean ≤ 6° from the back and front cameras (`lean_max`), leg-top slide ≤ 0.25; jumps and lying on the floor exempt. **Planted feet (U33):** flat contacts through mid-stance.
- **Upright stances (U32):** torso tilt from vertical ≤ ~7° (mean) on combat stances and idles (`critic/rules_audit.py`); runs and sprint starts keep ~40.
- **Blade aim (U34):** every guard hold at the guard aim; resting blades out to the side or straight down, never trailing behind.
- **Idles (U31):** the personality reads from the in-game back camera with no label; ≥ ~5 px of movement at the Roblox camera; no single shared sine across channels; one character action; loop seam exact.
- **Idle families:** `critic/idle_family.py <mod>:<Base> --variant <mod>:<Fidget>` passes: shared frame-0 pose, seams, U3 across each 0.0 s Animate cut, last keyframe named "End", Loop on (`locomotion.md`).
- **Blended or re-triggered clips** (hit reactions, running take-offs, guard flinches): U3 across the in-game weight ramp at every phase or spacing, not just the clip alone.
- **Dances (U26):** poses blocked by hand, sway and bob on the reference's timing (graph), feet planted (slide 0), transitions may run at the reference's real speed, jerk ≤ ~18.
- **Weapon clips (U27–U29):** weapon inside the body 0 frames (`weapon_in_body`), never under the floor, 0 yaw reversals and roll range ≤ ~3.5° after contact, the head visible from the back camera at contact, arms-in-head ≤ ~0.6 SAT, hands ≥ ~1.3 studs ahead at contact. Weapon sets: `arm_head` and `arm_leg` ≤ 0.15 SAT, legs crossing ≤ 0.05, left detach ≤ 1.4, the R6 limits named on the clip. Sword on the back: `weapon_in_arms` and `sheath_in_body` ≤ 0.05 on back-mounted frames.
- **Dashes (U24):** both feet off the floor in the carried pose, frames near a stop ≤ 0.38, the function moves ~10 studs per direction along the camera axes in Studio.
- **In game:** every clip a player will use plays on a stock R6 in Studio (`dashes-and-in-game.md`).
- **Visual:** 3/4, side and the in-game back view (front when needed) at normal and half or quarter speed; a hand/foot arc plot (big loops = alive); an overlay on the reference.
- Attack-specific gates: `attacks.md`.

## Critic loop
1. **Rubric** (`scripts/critic/rubric.md`): house style (U) > references (R) > principles (P: anticipation, arcs, overlap, slow in/out, weight shift, silhouette, contacts, no twinning, secondary action, clean ends). Score 0–3 with frame evidence.
2. **Numeric gates** per clip (above), plus torso channel ranges, roll–yaw coupling, striker tip speed into contact, reach/lunge/twist offsets from impact, path curvature: `python scripts/critic/critic_tools.py <module> <outdir>` (chains: `critic/flow_report.py`).
3. **Critic sheets** (same command): key poses from side, 3/4 front-right and front (left limbs green, right red), limb-tip trails, a speed graph with the 35° line, and the reference graph.
4. **A fresh critic agent** that never saw the author's reasoning: give it the sheets, the gates, the rubric and `house-style.md`. It returns a score table for U1–U7 + ≤ 6–8 ranked findings, each with a concrete key/value fix and its measured effect. It writes a blind call from the back camera before reading notes, must say "ship" when nothing real is left, and never trades away a U rule.
5. **Apply, re-score with a new critic,** stop at ship or 3 rounds; bake a new `_vN`, keep the old.
- **Quick path** (a single clip the user wants fast): the gates, one critic round, a back-view preview, done. Say which path you took.

## Ratings loop (recommended)
Keep a ratings board (a shared page, doc or sheet) where each finished clip shows its 3/4 + side + in-game back preview and its graph, and the animator leaves a verdict (Ship / Tweak / Redo), a score, tags and notes. Read new ratings before acting on a chat summary: the notes carry the specifics (which sword, which way). Each rating goes in the drills log; tags map to rules (`house-style.md`); a frame note ("f 112: ...") is a fix target; a new critique becomes a rule in the animator's words; Tweak/Redo → the next version through the loop; Ship → record the recipe in the topic file. Template: `ratings-template.md`.

## Blind spots found so far (the gates passed, the eye didn't)
Snappy (only visible in jerk); a stiff torso (invisible in stills); clipping; aim; back-leg drive and reach (judge on the sheets); flow and follow-through; too much sway or bounce (a run passed every gate); a trailing leg floating off behind (detach measured only as magnitude, not direction); arms riding high and lifting off the shoulder on the back swing (measure detach direction and shoulder-end height in torso space); **reading poses off contact sheets** (a dash's twist, lean direction and arms all wrong: graph the numbers); **what a move is** (a "dash strike" that never moved); arms through the head or thighs; **what a Mixamo clip is** (its name can lie); **standing on the side of the foot**; a level sole that still looks tilted from the game camera (toe-out leg on a deep toe rest); a head that looked up because head pitch + = chin up; **idles that are statues in game** (measure px at the Roblox camera); **game-code timing** (a 25 f fade threshold on a 25 f hit spacing made a reaction a coin flip; same-priority tracks from different systems blend into each other).

## Metric pitfalls
- Use the first frame within 2 % of a max (plateaus); hook "reach" is sideways swing; roundhouses lean back (no lunge); roll–yaw peak offset beats correlation.
- Roblox `CFrame:ToEulerAnglesYXZ()` returns (rx, ry, rz). Measure roll with `Rot.as_euler('YXZ')`, not a matrix element.
- `ref_graph` wraps swing and yaw differences to ±180 (a limb straight out sideways makes swing flip 360°). Unwrap torso yaw in spin metrics.
- A jab is a translation: angular speed misses it, so measure a prop tip's linear speed too.
