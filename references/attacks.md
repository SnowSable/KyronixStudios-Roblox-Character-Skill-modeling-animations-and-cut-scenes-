# Attacks: M1 chains, kicks, heavy weapons

Built over eight versions of a 4-hit M1 chain and seven of a kick chain, then heavy-weapon slams and hit reactions; numbers at 60 fps unless noted. Pose model and PCHIP rules: `SKILL.md`. Working examples in `scripts/gen/`: `combo8.py` (M1 chain, rated 8/10), `kflow7.py` (kick chain, 7/10), `kspin3.py` (real-speed spinning hook kick, 8/10), `dash1.py` (running cross), `slam2.py` (heavy-weapon slams).

## Contents
Reference numbers · Phase timing · Flow chains · Kicks · Hit reactions and blocks · QA for attacks · Heavy weapons

## Reference numbers (community R6 packs, exact keyframes)
- **M1 hits:** 0.37–0.82 s per hit (some packs up to 1.3), strike twist ~97–177° (one jab only 28°), tip speed 60–177 studs/s. References start in motion and don't link pose to pose (Play's fade blends them); zero start/end speed is a house choice.
- **Heavy punches:** a rising right-click 0.77 s (reach 4.7), a turning hook 0.53 s (reach 4.3).
- **Combat stance:** torso yaw −24..−38°, pitch ~10°, guard arms +120..+165°, detach 0.6–0.9, staggered feet, 3 cubic keys per 1 s loop.
- **Fighting-game combos:** 140–180°/frame, clips start on impact: a style ceiling, not a target.
- **Movesets in the genre:** M1 chain (4–6 hits), critical, aerial critical, launcher + landing, stance, dash. Community style: limbs far off the sockets, big squash before jumps and kicks, short holds on hits.

## Phase timing (60 fps)
coil away 10–12 f → tension drift 4 f → strike 8–10 f (a breakdown near the coil end + a **late key at impact − 3**) → impact → soft overshoot 3 f (+9–10° twist) → settle 5 f → recoil ~10 f → stance ~12 f.
- **Accelerate into contact (U2):** PCHIP zeroes speed at extreme keys, so an impact key at the end of reach slows into the hit. Late key at impact − 3 = blend(previous, impact, 0.5–0.6); overshoot in twist, not reach; a follow-through key keeps the striker travelling. Gate: last-3-frame tip speed > the previous 3; peak twist speed within ±2 f of impact. Contact = where the striker crosses the target line.
- **Contact pose:** lean 18–23° into the hit, lunge 0.55–0.7, lead foot steps 0.3–0.45, rear heel lifts and pivots, arm detach 1.35–1.45; twist per hit: jab ~36°, cross ~82°, hook ~72°. No hit-stop shake. Head lags 2 f, off-hand 1–2 f.
- **Readable contact (U16):** a ~6 f beat at contact (overshoot, settle), recovery peaking well below the strike (arm back first, feet after). A torso sink there pushed the rear leg into the torso; the weight comes from the lean and the hold.
- **Recovery is slower than the strike.** Stepping feet need y ≥ 0.35 (a planted-foot correction w = 1 − y/0.4 cancels smaller lifts).
- **Stance:** torso yaw −30°, pitch 10°, roll 3°, **torso y ≈ 0** (lowered 0.3 = constant clipping); head counter-yaw +24°, pitch −8°; lead arm swing 118°, inward 22°, offset (0.28, −0.40, −0.45); rear arm 142°, 32°, (0.42, −0.58, −0.30); feet lead (−0.55, 0, −0.80), rear (0.80, 0, 0.65). Stance loop 120 f: bob 0.07, yaw ±2°, roll ±1.5° a quarter cycle behind. (Stand it up per U32 if you keep that rule.)
- **Hook:** the coil pulls the arm out to the side (inward −24°).
- **Out of a run (running cross, `dash1.py`):** the clip starts inside the run cycle so it plays straight out of a sprint; convert a run frame into keys at f0/2/4 (velocity carries); hand the run's detached trailing leg over to the attack's leg model over f4–16 as it passes under the hip; plant where the run's next contact would be; fist cocked at the ribs (forearm level, elbow back), cross impact f34, 40° follow-through, stance by f67.

## Flow chains (how both shipped combos are built)
One continuous timeline (`combo8.chain_frames()`, `CUTS`, `IMPACT_ABS`); each recovery plants into a link pose that is already the next coil; clips are cut at the link frames (last frame = next first frame), velocity carries across cuts, only the chain's ends rest. Rhythm: quick, quick, rock back, long finisher. Every recovery slower than its strike; no dead hold after contact; plants get a ~−0.06 dip. Back leg in a chain (U14): jab step + rear-foot drag, heel push and pivot on cross/hook, rear foot steps back to load the kick. In game, fade to idle ~0.15 s if the player stops mid-chain.

## Kicks
- **Lift with the hip turn (U19):** coil with the kicking foot planted (heel up); the foot leaves the ground on the frame the yaw turns; foot-off to contact ~11 f, no pause. Chamber knee-up in front at ~1.25 (higher made the knee-up faster than the kick). Kicks may run 45–55°/f at contact when snap is asked; jerk ≲ 22.
- **Swift (U17):** roundhouse wind-up ~10 f, one speed ramp (a counter-wind made two humps). Follow through ~45° of yaw after contact (U15).
- **Hang, then SLAM (U18):** rise ~10 f, hang 6–7 f, drop ~5 f accelerating, heavy landing (sink + crunch); the hard stop is the slam. Open the torso (yaw/roll) on the rise, square on the slam.
- **Off arm (U20):** up for balance, swings back/opposite the sweep, modest (impact −10°, follow −35..−50°), never the fastest part.
- Swing the foot out wide then across (breakdown 4 f before impact); counterbalance arm back ~−55°; lean back 16–19°, roll ~18° over the support leg.
- Real kick references help a lot: see the spinning hook kick in `video-and-reference-numbers.md`.

## Hit reactions and blocks
- **References:** hit reactions snap back in 0.52–0.58 s (pitch −26°, turn 62°, head leads), then a short hold; blocking reactions are 0.13 s flinches.
- **House version:** the snap over 13 f instead of 9, an eased recovery instead of the reference's dead stop, a real step back. Play it on the victim from the server at Action2, with a stun timer.
- **Re-hits:** `Play()`'s default 0.1 s fade into a new reaction breaks U3. Ramp the weight by hand with a **smoothstep** over ~9 f (side change) or ~16 f (same side); every linear ramp tried failed. A hit while a hit reaction still plays counts as unblocked.
- **Guard:** the guard breathes at U21 amplitudes; a blocked flinch is a closed out-and-back (8 f push, 4 f beat, 16 f return). A plain weight fade from the idle into a raised guard swings both arms up the back (per-part slerp takes the shortest rotation), so guard enter and exit are hand-keyed clips.
- **Game timing:** check every threshold in the play script against the chain's hit spacing, and keep reactions from different systems off the same priority so they don't blend into each other.

## QA for attacks
Clipping (socket end inside the torso ≤ 0.15 in ≥ ~80 % of frames, never > ~0.45); aim (tip height 2.8–3.7, travel within ±10° of level); leg travel 0.74–1.63 studs; flow (frames near a stop ≤ ~0.38, snaps ≤ ~4); follow-through (yaw after contact ≥ ~35° in 12 f); peak ≤ 35°/f, jerk ≤ ~15; striker accelerates into contact; zero start/end speed; impact frames listed; no corner under the floor; slide ≤ 0.25. Deliver one clip per hit (or chain cut), `_vN` names, keep old versions. One command: `python scripts/critic/critic_tools.py <module> <outdir>`; compare with references: `python scripts/ref/library.py compare <module> <clip> attack`.

## Heavy weapons (slams)
- **The Tool grip decides the range (U29).** A Tool weld has no wrist. With the weapon square to the forearm, pointing the head at the floor forces the arms straight down (arms −90°, hands behind the hips: rated "small range", "more outwards extension"). Angle it down from the fist in Tool.Grip (pitch ~65° hammer, ~72° sword; Rg = R·Rz(38)·Rx(−pitch), the Rz cancelling the 38° inward two-handed hold so the weapon stays in the sagittal plane): the arms reach forward at contact (hands ~1.5 studs ahead, head 4.2–5.8 out) and go overhead on the wind-up.
- **Angled-grip side effects:** the haft runs along the arms, so the butt went through the belly and face (weapon inside the body 79–97 % of frames). Put the hands at the end of the haft (hammer/axe grip ~0.20 m from the end; sword right hand mid-handle, left at the pommel) and gate `weapon_in_body()` = 0 frames. **R6 arms raised over the head always lean into it** (a grid search found no lift or offset that removes it): keep it ≤ ~0.6 SAT with a modest lift (+0.6 up), hands forward (−0.9), the left hand sliding up the haft at the top, left detach ≤ 1.1.
- **Hang, then slam (U28):** wind-up ~18 f → 6 f hang (a 4° drift reads as "load", suspended) → strike 9–11 f, one key per frame with u^k per channel (`slam2.strike_fill`; torso k 1.4–1.5 leads, arms 1.9 whip last), aimed 0.45 through the floor so the head is still accelerating at contact (~120 studs/s); a floor pin stops it dead. Contact frames ~45–57°/f @30fps, the strike's last 4–5 f ~36–40.
- **Jump slam:** dip already turning into the spin → knee-up f10 (the push-off foot leaves behind the right hip and stays right) → turn mostly done by the apex f24 → 6 f hang, weapon cocked → the body drops (accelerating) and both feet land ~4 f before the weapon hits. Spin ~37°/f torso, legs ≤ 45. Airborne feet are torso-local tracks baked per frame (`slam2.bake_feet`): world-space foot splines cut the chord through the spin and crossed the legs 0.44 deep.
- **No shake (U27):** after contact every channel settles one way. No roll flip (−6 → +7 in 10 f was rejected), no twist back-and-forth, the arm key fixed through the floor hold (the pin does the rest), the rear-leg kick one arc onto the guard spot, the recovery arm one monotonic lift. The pin fades over 9 f after the hold and never lets the weapon under the floor.
- **In-game camera:** land the head right of the body (contact yaw ~5° right of the guard + 8° less inward so the weapon leans right) or the torso hides it from the back camera.
- **Previews:** widen the 3/4 and side cameras so the raised weapon stays in frame. The spin is the fastest part of a jump slam, so the "frames near a stop" metric reads ~0.47 with no real lull: check the body-speed curve.
- **Heavy / critical (hammer, reference):** snap lift ~10 f → overhead hold ~20 f → spin ~30 f per turn → vault → airborne hang ~65 f → slam ~10 f → settle ~45 f (~8.8 s total). The weapon leads, the body follows; long holds against very short strikes; markers on the beats for hitboxes and VFX.
