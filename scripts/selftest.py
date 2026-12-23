"""Public toolkit self-test: python selftest.py -> ALL GOOD. Needs numpy, scipy, matplotlib (ffmpeg for section 18).
Runs from a fresh download with no reference data: every check builds the shipped example generators and the pipeline
pieces from code alone. The Blender half (drive_rig keying + an RBXMonkey bake on a COPY of your rig) is
blender/selftest_blender.py, run inside Blender: selftest_blender.launch() -> BLENDER SMOKE: ALL GOOD.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, d) for d in ("gen", "critic", "ref")] + [HERE]
sys.path.append(os.path.join(HERE, "studio"))
os.environ.setdefault("MPLBACKEND", "Agg")

import numpy as np

import critic_tools as ct
import export_bl
import kfseq

ok = True


def check(cond, msg):
    global ok
    print(("  ok   " if cond else "  FAIL ") + msg)
    ok &= bool(cond)


print("1. M1 v4 gates")
mod = ct.load("combo4")
for nm in mod.CLIPS:
    fr = ct.frames_of(mod, nm)
    imp = mod.IMPACT.get(nm)
    m, sp, ch = ct.metrics(fr, imp)
    peak = max(v[0] for v in m["peak_deg_per_frame"].values())
    jerk = max(v[0] for v in m["jerk"].values())
    slide = max(m["planted_slide"].values())
    line = f"{nm:14s} peak {peak:5.1f} jerk {jerk:5.1f} slide {slide:.2f} low {m['lowest_corner']:.3f} ends {m['end_speed']}"
    good = peak <= 35 and jerk <= 15 and slide <= 0.25 and m["lowest_corner"] >= -0.01
    if imp:
        a, b = m["strike_accel"]["last3_vs_prev3_speed"]
        line += f" accel {a:.1f}>{b:.1f}"
        good &= a > b
    if not imp:
        line += " (loop)"
    else:
        good &= max(m["end_speed"].values()) < 3
    check(good, line)

print("2. flow chain + spin kick build")
import kflow, kspin3
fr = kflow.chain_frames()
check(len(fr) == max(b for a, b in kflow.CUTS.values()) + 1, f"kflow chain {len(fr)} frames, cuts {list(kflow.CUTS)}")
fr = ct.frames_of(kspin3, "SpinHookKick_v3")      # with kspin3's own M1_FLAGS (m1.using), whatever kflow left
check(len(fr) == 74, f"spin kick v3 {len(fr)} frames (impact {kspin3.IMPACT['SpinHookKick_v3']})")

print("3. exporter")
data = export_bl.export("combo4", clips=["M1_Jab"])
D = np.array(data["M1_Jab"][0]["Torso"])
check(D.shape == (3, 4) and len(data["M1_Jab"]) == 53, f"M1_Jab -> {len(data['M1_Jab'])} frames of 3x4 deltas")
rest = export_bl.conv([{p: (export_bl.C @ np.array(c, float), np.eye(3)) for p, c in export_bl.REST.items()}])[0]
check(all(np.allclose(np.array(v), np.hstack([np.eye(3), np.zeros((3, 1))])) for v in rest.values()), "rest pose -> identity deltas")

print("4. reference reader")
I = [1, 0, 0, 0, 1, 0, 0, 0, 1]
joints = {  # standard R6 Motor6Ds (C0/C1 full matrices, as exported from Studio)
    "RootJoint": {"p0": "HumanoidRootPart", "p1": "Torso", "c0": [0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0], "c1": [0, 0, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0]},
    "Neck": {"p0": "Torso", "p1": "Head", "c0": [0, 1, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0], "c1": [0, -0.5, 0, -1, 0, 0, 0, 0, 1, 0, 1, 0]},
    "Right Shoulder": {"p0": "Torso", "p1": "Right Arm", "c0": [1, 0.5, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0], "c1": [-0.5, 0.5, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0]},
    "Left Shoulder": {"p0": "Torso", "p1": "Left Arm", "c0": [-1, 0.5, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0], "c1": [0.5, 0.5, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0]},
    "Right Hip": {"p0": "Torso", "p1": "Right Leg", "c0": [1, -1, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0], "c1": [0.5, 1, 0, 0, 0, 1, 0, 1, 0, -1, 0, 0]},
    "Left Hip": {"p0": "Torso", "p1": "Left Leg", "c0": [-1, -1, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0], "c1": [-0.5, 1, 0, 0, 0, -1, 0, 1, 0, 1, 0, 0]},
}
key = {"t": 0, "poses": {p: {"cf": [0, 0, 0] + I, "w": 1, "es": "Linear", "ed": "In"} for p in kfseq.ORDER}}
S = kfseq.Set({"Rest": {"name": "Rest", "keys": [key, dict(key, t=1)], "loop": False, "priority": "Action"}}, joints)
W = kfseq.pose_world(S, kfseq.keys(S, "Rest")[0], 0.5)
want = {"Torso": (0, 0, 0), "Head": (0, 1.5, 0), "Right Arm": (1.5, 0, 0), "Left Arm": (-1.5, 0, 0), "Right Leg": (0.5, -2, 0), "Left Leg": (-0.5, -2, 0)}
check(all(np.allclose(W[p][:3, 3], c, atol=1e-6) for p, c in want.items()), "identity poses -> standard R6 rest positions")
print("5. clipping + aim metrics")
c = ct.clipping(ct.frames_of(mod, "M1_Jab"))
check(c["Left Leg"][0] > 0.3 and c["Left Leg"][1] > 0.9, f"M1 v4 jab: legs pushed into the torso detected ({c['Left Leg']}, 'clipping')")
ct.m1._PCH.clear()
Z = [0] * 6
rest = ct.m1.build([(0, ct.m1.pose(T=Z, H=[0, 0], LA=Z, RA=Z, LF=[-0.5, 0, 0, 0], RF=[0.5, 0, 0, 0]))], {})[:1]
if rest:
    cr = ct.clipping(rest)
    check(max(v[0] for k, v in cr.items() if k != "legs_crossing") == 0, f"rest pose: no limb inside the torso ({cr})")
m, _, _ = ct.metrics(ct.frames_of(mod, "M1_Cross"), mod.IMPACT["M1_Cross"])
check(m["aim"]["tip_height"] < 2.5 and m["aim"]["travel_pitch"] < -10, f"M1 v4 cross: low, downward punch detected ({m['aim']}, 'punching downwards')")

print("6. flow + follow-through metrics")
m5 = ct.load("combo5")
fk = ct.metrics(ct.frames_of(m5, "M1_Kick"), m5.IMPACT["M1_Kick"])[0]
fs = ct.metrics(ct.frames_of(kspin3, "SpinHookKick_v3"), kspin3.IMPACT["SpinHookKick_v3"])[0]   # own flags, not combo5's
check(fk["flow"]["snap"] > 6 and fs["flow"]["snap"] < 4, f"M1 v5 kick snappy ({fk['flow']}) vs spin v3 flowing ({fs['flow']})")
check(fk["flow"]["yaw_after_contact"] < 20 <= fs["flow"]["yaw_after_contact"], "M1 v5 kick stops at contact, spin v3 follows through")

print("7. shipped chains: M1 v8, kick chain v7")
import combo8
fr = combo8.chain_frames()
for nm, (a, b) in combo8.CUTS.items():
    m = ct.metrics(fr[a:b + 1], combo8.IMPACT_ABS[nm] - a)[0]
    pk = max(v[0] for v in m["peak_deg_per_frame"].values()); jk = max(v[0] for v in m["jerk"].values())
    check(pk <= 50 and jk <= 22 and max(m["planted_slide"].values()) <= 0.25 and m["lowest_corner"] >= -0.01,
          f"{nm:9s} peak {pk:.1f} jerk {jk:.1f} flow {m['flow']}")
import kflow7
fr = kflow7.chain_frames()
for nm, (a, b) in kflow7.CUTS.items():
    m = ct.metrics(fr[a:b + 1], kflow7.IMPACT_ABS[nm] - a)[0]
    pk = max(v[0] for v in m["peak_deg_per_frame"].values()); jk = max(v[0] for v in m["jerk"].values())
    check(pk <= 56 and jk <= 42 and max(m["planted_slide"].values()) <= 0.25 and m["lowest_corner"] >= -0.01,
          f"{nm:17s} peak {pk:.1f} jerk {jk:.1f}")

print("8. run v5: calm torso (U21), tucked back leg (U22), reference bounce, low connected arms (U23)")
import run5
fr = run5.chain_frames()[:-1]
tr = ct.metrics(run5.chain_frames())[0]["torso_range"]
w = {k: round(v[1] - v[0], 3) for k, v in tr.items()}
check(w["x"] <= 0.1 and w["y"] <= 0.21 and w["z"] <= 0.1 and w["roll"] <= 6 and w["pitch"] <= 4, f"run v5 torso widths {w} (bounce y matches the reference's 0.19)")
sw, tz, fz = [], [], []
for P in fr:
    p, R = P["Left Leg"]; tp, tR = P["Torso"]; d = -R[:, 1]
    sw.append(np.degrees(np.arctan2(-d[2], -d[1]))); tz.append((p + R @ np.array([-0.5, 1, 0]))[2] - tp[2]); fz.append((p - R[:, 1])[2] - tp[2])
i = int(np.argmin(sw))
check(sw[i] <= -105 and abs(tz[i]) <= 0.3 and max(fz) <= 2.3, f"trail {sw[i]:.0f} deg, leg top {tz[i]:+.2f} from torso centre, foot max {max(fz):.2f} behind (ref -115, +0.12, 2.38)")
L_, R_, n_ = run5.REF_CONTACT; fY = run5.per(run5.REF_Y30)
def ref_at(p):
    t = L_ + (p / 0.5) * ((R_ - L_) % n_) if p < 0.5 else R_ + ((p - 0.5) / 0.5) * ((L_ - R_) % n_)
    return float(fY((t % n_) / n_))
ty = np.array([P["Torso"][0][1] for P in fr]); ry = np.array([ref_at((f / run5.N - run5.U_CONTACT["L"]) % 1) for f in range(len(fr))])
rms = float(np.sqrt(np.mean(((ty - ty.mean()) - (ry - ry.mean())) ** 2)))
check(abs(np.ptp(ty) - 0.187) <= 0.02 and rms <= 0.01, f"torso bounce {np.ptp(ty):.3f} (ref 0.187), rms gap {rms:.4f}")
rows = []
for P in fr:
    T, RT = P["Torso"]; c, Ra = P["Right Arm"]; R = RT.T @ Ra; cen = RT.T @ (c - T)
    dn = -R[:, 1]; det = cen - (np.array([1.0, 0.5, 0]) + R @ np.array([0.5, -0.5, 0]))
    rows.append((np.degrees(np.arctan2(-dn[2], -dn[1])), det[1], (cen + R[:, 1])[1], det[0]))
f = max(rows, key=lambda r: r[0]); b = min(rows, key=lambda r: r[0])
check(f[1] <= -0.4 and -0.25 <= f[2] <= 0.2 and abs(b[1]) <= 0.1 and -65 <= b[0] <= -20 and min(r[3] for r in rows) >= -0.05,
      f"forward arm drop {f[1]:.2f}, shoulder end {f[2]:+.2f}; back arm lift {b[1]:+.2f}, back swing {b[0]:.0f} (refs -0.53..-0.59, -0.13..+0.13, ~0, -20..-63)")

print("9. running cross (combat out of the run, U2/U3/U9/U15/U16 + run part U21-U23)")
import dash1
fr = dash1.chain_frames(); m = ct.metrics(fr, dash1.IMPACT)[0]
pk = max(v[0] for v in m["peak_deg_per_frame"].values()); jk = max(v[0] for v in m["jerk"].values())
sv = m["sync_vs_impact"]; sa = m["strike_accel"]["last3_vs_prev3_speed"]
check(pk <= 40 and jk <= 18 and sa[0] > sa[1] and abs(sv["max_reach"]) <= 2 and abs(sv["max_lunge(z min)"]) <= 2 and
      m["flow"]["yaw_after_contact"] >= 35 and m["lowest_corner"] >= -0.01,
      f"dash strike peak {pk:.1f} jerk {jk:.1f}, accel {sa}, reach/lunge vs impact {sv['max_reach']}/{sv['max_lunge(z min)']}, follow {m['flow']['yaw_after_contact']}")

print("10. directional dash (U24: a dash moves; U3, U13, U22/U23 in the carried pose, planted feet don't skate)")
import dash2
for n in dash2.NAMES:
    fr = dash2.clip(n); m = ct.metrics(fr)[0]
    pk = max(v[0] for v in m["peak_deg_per_frame"].values()); jk = max(v[0] for v in m["jerk"].values())
    air = min(float((P[p][0] - P[p][1][:, 1])[1]) for P in fr[11:17] for p in ("Left Leg", "Right Leg"))
    sl = max(sum(np.linalg.norm(((fr[i + 1][p][0] - fr[i + 1][p][1][:, 1]) - (fr[i][p][0] - fr[i][p][1][:, 1]))[[0, 2]])
                 for i in range(26, len(fr) - 1)) for p in ("Left Leg", "Right Leg"))
    check(pk <= 36 and jk <= 15 and m["flow"]["still"] <= 0.38 and air > 0.1 and sl <= 0.05 and m["lowest_corner"] >= -0.01,
          f"{n} peak {pk:.1f} jerk {jk:.1f} still {m['flow']['still']} feet off floor {air:.2f} settle slide {sl:.3f}")

import ref_graph as rg
w = rg._wrap(np.array([179.0 - (-179.0), -350.0])); check(abs(w[0] + 2) < 1e-9 and abs(w[1] - 10) < 1e-9, "ref_graph wraps swing/yaw differences to +-180")

import m1
print("11. movement + hits set, sword on the back: loop seams, one-shots start/end on their stance or loop frame")
try:
    import move_set as MS
    r = MS.check(); check(len(r) >= 14, f"move_set: {len(r)} clips, root on the HumanoidRootPart (offsets), ends exact")
except AssertionError as ex:
    check(False, f"move_set check: {ex}")

print("12. upright guards, blade forward, planted soles (U32 / U34 / U33)")
import gsword as G2, gs_persona_disciplined as PD2, gs_persona_laidback as PL2  # noqa: F401
tilt = lambda P: float(np.degrees(np.arccos(np.clip(P["Torso"][1][1, 1], -1, 1))))
def pitch_of(P, leg):                      # planted leg's fore-aft lean in its own yaw frame (deg)
    R = P[leg][1]; a = R[:, 1]; z = R[:, 2].copy(); z[1] = 0; z /= np.linalg.norm(z); return float(np.degrees(np.arctan2(a @ z, a[1])))
st = {nm: G2.frames(nm)[0] for nm in ("GS_Idle", "GS_2hand_Idle", "GS_Idle_Disciplined", "GS_Idle_LaidBack")}
check(all(tilt(P) <= 7 for nm, P in st.items() if nm != "GS_Idle_LaidBack"), "guards stand upright: torso tilt " + ", ".join(f"{k} {tilt(P):.1f}" for k, P in st.items()))
d = G2.weapon_dir(G2.aim(G2.pose(), *G2.GUARD_AIM)["T"], G2.aim(G2.pose(), *G2.GUARD_AIM)["RA"])
check(G2.GUARD_AIM == (35, -8) and float(np.degrees(np.arccos(np.clip(d @ G2.blade_vec(35, -8), -1, 1)))) < 0.05, "guard blade at the house pick (35 up, 8 right)")
pl = max(abs(pitch_of(P, l)) for P in st.values() for l in ("Left Leg", "Right Leg"))
w = m1.plant_weights([0, 0, 0, 0.05, 0.2, 0.3, 0.4, 0.3, 0.2, 0.1, 0.05, 0, 0], R=4)
check(pl <= 6 and w[0] == 1 and w[-1] == 1 and w[6] == 0 and 0 < w[3] < 1,       # v1 guard's lead leg stood 29 deg on its heel edge
      f"stance soles near flat (max lean {pl:.1f} deg, guard lead leg; v1 29); easing weights 1 planted / 0 mid-swing")

import gs_persona_arrogant as PA2, slam2 as S2  # noqa: F401
sd = tilt(G2.frames("GS_Sheathed_Disciplined")[0]); ga, da, _e = S2.grip_axes(G2.frames("GS_Idle_Arrogant")[0], G2.W)
fwd = lambda P: P["Torso"][1] @ np.array([0, 0, -1.0])
def off_facing(nm, f):                     # deg between the resting blade and the torso's facing, on the ground plane
    P = G2.frames(nm)[f]; d = S2.grip_axes(P, G2.W)[1]; a, b = fwd(P)[[0, 2]], d[[0, 2]]
    return float(np.degrees(np.arccos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1))))
lb, i2 = off_facing("GS_Idle_LaidBack", 0), off_facing("GS_Idle2", 105)
check(sd <= 5 and float(np.degrees(np.arccos(np.clip(-da[1], -1, 1)))) <= 1 and lb <= 105 and i2 <= 105, 
      f"rated fixes: sheathed Disciplined tilt {sd:.1f} (v1 7), Arrogant blade straight down, resting blades off the facing "
      f"LaidBack {lb:.0f} / Idle2 {i2:.0f} deg (v1 ~120 / 130: 'too far back')")

print("\n13. Blender smoke test, pure-Python half (blender/selftest_blender.py .rbxanim compare; the Blender half runs inside Blender)")
import copy as _copy
sys.path.append(os.path.join(HERE, "blender"))
import selftest_blender as _sb
_g = _sb.read_rbxanim(_sb.GOLDEN)
_ok, _d = _sb.compare_rbxanim(_g, _g)
check(_ok and _d["keys_new"] == len(_g["kfs"]) > 0, f"golden {os.path.basename(_sb.GOLDEN)} reads ({_d['keys_new']} keys, "
      f"{_g['t']:.3f} s) and matches itself")
_b = _copy.deepcopy(_g); _b["kfs"][len(_b["kfs"]) // 2]["kf"]["Torso"][0][1] += 0.01
_c = _copy.deepcopy(_g); _c["kfs"].pop()
_e = _copy.deepcopy(_g); _e["kfs"][1]["kf"]["Head"][0][4] += 0.01
_n = _copy.deepcopy(_g); _n["kfs"][2]["kf"]["Torso"][0][0] = float("nan")
check(not any(_sb.compare_rbxanim(_x, _g)[0] for _x in (_b, _c, _e, _n)),
      "the compare fails a 0.01-stud shift, a 0.01 rotation change, a missing key and a NaN")

print("\n14. Studio R6 play test, Python half (studio/clip_to_luau.py + r6_playtest.lua; the Studio half runs in your test place)")
import re as _re
sys.path.append(os.path.join(HERE, "studio"))
import rbxanim_to_json as _rj
import clip_to_luau as _cl
_jab = _sb.GOLDEN
_src, _nk = _cl.to_luau("M1_Jab_v4", _jab, dp=5)
_rows = [[float(x) for x in r.split(",")] for r in _re.findall(r"^\{([^{}]*)\},$", _src, _re.M)]
_ref = [[k[0]] + [x for part in k[1:] for x in part] for k in _rj.convert(_jab, 5)]
check(len(_rows) == _nk == len(_ref) > 0 and all(len(r) == 43 for r in _rows) and
      max(abs(a - b) for r, q in zip(_rows, _ref) for a, b in zip(r, q)) < 1e-9,
      f"clip_to_luau writes all {_nk} keys of M1_Jab_v4 (t + 6 parts x 7) and they read back as convert(dp=5)")
_Rot = _rj.Rot
_rj.Rot = None                                  # the scipy-free path Blender's own Python may take
_nos = _rj.convert(_jab, 5)
_rj.Rot = _Rot
_with = _rj.convert(_jab, 5)
_qd = lambda p1, p2: max(max(abs(a - b) for a, b in zip(p1[:3], p2[:3])),        # position, then q vs +-q (same rotation)
                        min(max(abs(a - b) for a, b in zip(p1[3:], p2[3:])), max(abs(a + b) for a, b in zip(p1[3:], p2[3:]))))
check(_Rot is None or max(_qd(p1, p2) for k1, k2 in zip(_nos, _with) for p1, p2 in zip(k1[1:], k2[1:])) <= 1.5e-5,
      "rbxanim_to_json without scipy gives the same quaternions as with it (M1_Jab_v4, 5 decimals, last-digit rounding)")
_lua = open(os.path.join(HERE, "studio", "r6_playtest.lua")).read()
check(not _re.search(r"Publish|SavePlace|Upload|SaveToRoblox|HttpService:(Get|Post)Async", _lua)
      and "workspace.Retargeting = originalMode" in _lua and not _re.search(r'"rbxassetid://"\s*\.\.', _lua),
      "r6_playtest.lua never publishes, saves or calls out, restores Workspace.Retargeting, and uses the temp id as-is")
print("\n15. m1 build flags don't leak between modules: M1_FLAGS per module, applied per build")
import ast as _ast
import m1 as _m1
_gen = os.path.join(HERE, "gen")
_nodecl, _sets = [], []
for _f in sorted(os.listdir(_gen)):
    if not _f.endswith(".py") or _f in ("m1.py", "export_bl.py", "rbx_export.py"):
        continue                                         # rbx_export builds no clips
    _t = _ast.parse(open(os.path.join(_gen, _f), encoding="utf-8").read())
    _names = [n.targets[0].id for n in _t.body if isinstance(n, _ast.Assign) and isinstance(n.targets[0], _ast.Name)]
    if _names.count("M1_FLAGS") != 1:
        _nodecl.append(_f)
    _gm = {f[:-3] for f in os.listdir(_gen) if f.endswith(".py")} - {"m1"}
    _star = [n.end_lineno for n in _t.body if isinstance(n, _ast.ImportFrom) and n.module in _gm and any(a.name == "*" for a in n.names)]
    _decl = [n.lineno for n in _t.body if isinstance(n, _ast.Assign) and isinstance(n.targets[0], _ast.Name) and n.targets[0].id == "M1_FLAGS"]
    if _star and _decl and _decl[0] < max(_star):         # 'from gsword import *' after it would replace it with gsword's
        _nodecl.append(_f + " (M1_FLAGS before a star import)")
    for _n in _t.body:                                   # module-level  m1.SMOOTH = ...  /  m1.NO_INTRUDE = ...
        if isinstance(_n, _ast.Assign) and any(isinstance(t, _ast.Attribute) and t.attr in _m1.FLAG_NAMES for t in _n.targets):
            _sets.append(f"{_f}:{_n.lineno}")
check(not _nodecl and not _sets, f"every gen module declares M1_FLAGS once (after any star import), none sets m1 flags at import "
      f"(missing {_nodecl or 'none'}, import-time sets {_sets or 'none'})")
import combo2 as _c2, combo8 as _c8, kflow7 as _k7
_spin = lambda: ct.frames_of(kspin3, "SpinHookKick_v3")
_d = lambda A, B: max(float(np.abs(np.asarray(a[p][0]) - np.asarray(b[p][0])).max()) for a, b in zip(A, B) for p in a)
_s0 = _spin(); _j0 = ct.frames_of(_c2, "M1_Jab")
_c8.chain_frames(); _k7.chain_frames()                  # NO_INTRUDE + SMOOTH modules built in between (the old leak)
_s1 = _spin(); _j1 = ct.frames_of(_c2, "M1_Jab")
check(_d(_s0, _s1) == 0 and _d(_j0, _j1) == 0 and not _m1.SMOOTH and not _m1.NO_INTRUDE,
      f"kspin3 / combo2 identical before and after building combo8 + kflow7 in this process; m1 globals still False")
with _m1.flags(SMOOTH=True, NO_INTRUDE=True):           # the state combo8 used to leave for SpinHookKick_v3
    _leak = _d(_s0, _m1.build(*kspin3.CLIPS["SpinHookKick_v3"]))
check(_leak > 0.3, f"...and the check is sensitive: SpinHookKick_v3 built with combo8's NO_INTRUDE moves {_leak:.2f} studs "
      f"(0.69 measured after combo8 + kflow7)")
check(_m1.module_flags(kspin3) == {"SMOOTH": True, "NO_INTRUDE": False} and _m1.module_flags(_c8) == {"SMOOTH": True, "NO_INTRUDE": True}
      and _m1.module_flags(_c2) == {"SMOOTH": False, "NO_INTRUDE": False},
      "declared flags of kspin3 / combo8 / combo2 (smooth / both / neither; all 62 were matched against a fresh import of the old code, README v19)")
with _m1.using(_k7):
    _a = _k7.chain_frames()
check(_d(_a, _k7.chain_frames()) == 0, "a module's own chain_frames() picks up its M1_FLAGS from the call stack (same as m1.using)")
print("\n16. speed units: metrics() reports deg per 30 fps frame from 60 fps samples; the minimum-frames table in references/review-and-qa.md")
_m = ct.metrics(ct.turn_frames(600, 60))[0]                # 600 deg in 1 s at 60 fps = 600 deg/s = 20 @30 = 10 @60
check(_m["peak_deg_per_frame"]["Torso"][0] == 20.0 == ct.deg_per_frame(600) and _m["jerk"]["Torso"][0] == 0.0,
      f"a constant 600 deg/s turn measures {_m['peak_deg_per_frame']['Torso'][0]} @30 (not 10 @60), jerk {_m['jerk']['Torso'][0]}")
check((ct.U3_PEAK, ct.U3_JERK, ct.GATE_FPS, ct.SPEED_UNIT_FPS) == (35.0, 15.0, 60, 30) and ct.deg_per_frame(1050) == 35.0,
      "U3 = 35 @30 = 1050 deg/s, jerk 15, gates sample at 60 fps")
_skill = open(os.path.join(HERE, "..", "references", "review-and-qa.md"), encoding="utf-8").read()
_tab = {(d, e): ct.min_turn_frames(d, e) for d in (90, 180, 360) for e in ("linear", "smoothstep")}
_trows = [f"| {d}° | {_tab[(d, 'linear')]} f | {_tab[(d, 'smoothstep')]} f |" for d in (90, 180, 360)]
_got = [l.strip() for l in _skill.split("\n") if l.strip().startswith("| ") and "° | " in l and " f |" in l]
check(_got == _trows, "the U3 minimum-frames table matches metrics(): " + "; ".join(r.strip("| ") for r in _trows))

import copy as _copy
print("\n17. idle families: the stock R6 Animate cuts idle variants with a 0.0 s fade, only at a keyframe named \"End\"")
import idle_family as _IF
from scipy.spatial.transform import Rotation as _Rot
_bn = "GS_Idle_Disciplined"
_bf = ct.frames_of(ct.load("gs_persona_disciplined"), _bn)
_bf = [{p: (np.asarray(P[p][0]), np.asarray(P[p][1])) for p in P} for P in _bf]
_n = len(_bf)
_w = np.sin(np.linspace(0, np.pi, _n)) ** 2                # a fidget: 0 at both ends, smooth (zero slope there too)
_fid = []
for _i, P in enumerate(_bf):
    _R = _Rot.from_euler("x", 40 * _w[_i], degrees=True).as_matrix()
    _fid.append(dict(P, **{"Right Arm": (P["Right Arm"][0], _R @ P["Right Arm"][1])}))
_off = [dict(P, **{k: (P[k][0] + [0, 0, 0.05], P[k][1]) for k in P}) for P in _fid]     # the same fidget, 0.05 studs back
_emo_bad = _fid[: _n // 2]                                  # a one-shot that stops mid-gesture
_ok = _IF.check((_bn, _bf), [("Fidget", _fid)], [("EmoteOk", _fid), ], {"Fidget": {"loop": True, "last_key": "End"}})
_bad = _IF.check((_bn, _bf), [("Shifted", _off)], [("EmoteBad", _emo_bad)], {"Shifted": {"loop": False, "last_key": "Keyframe"}})
_cut_bad = [c for c in _bad["cuts"] if c["jerk"] > ct.U3_JERK]
check(_ok["ok"] and not _ok["warnings"] and max(c["jerk"] for c in _ok["cuts"]) <= ct.U3_JERK,
      f"a fidget that leaves and returns to {_bn}'s frame 0 passes (seams, shared pose, U3 across every cut: worst jerk "
      f"{max(c['jerk'] for c in _ok['cuts'])})")
_want = ("Shifted: frame 0", "Shifted: last keyframe", "EmoteBad: last frame", "cut EmoteBad ->")
check(not _bad["ok"] and all(any(f.startswith(w) for f in _bad["fails"]) for w in _want)
      and [w[:24] for w in _bad["warnings"]] == ["Shifted: Loop is false ("],
      f"a variant 0.05 studs off ending on 'Keyframe' and an emote that stops mid-gesture fail on each count, Loop off warns "
      f"({len(_bad['fails'])} fails; U3 is angular, so only the emote's cut is over the jerk gate: {len(_cut_bad)}; the shift is "
      f"caught by the shared-pose check)")
import tempfile as _tf
_rb8 = _sb.GOLDEN
with _tf.TemporaryDirectory() as _td:
    _src_e, _ = _cl.to_luau("S", _rb8, loop=True, end=True)
    _src_n, _ = _cl.to_luau("S", _rb8, loop=True)
    _js = os.path.join(_td, "c.json")
    _p = subprocess.run([sys.executable, os.path.join(HERE, "studio", "rbxanim_to_json.py"), _js, "S=" + _rb8, "--end", "S", "--loop", "S"],
                        capture_output=True, text=True)
    _jd = json.load(open(_js)) if _p.returncode == 0 else {}
_lua = open(os.path.join(HERE, "studio", "import_clip.lua")).read()
check("local NAME, LOOP, PRIORITY, ENDKEY = 'S', true, 'Action', true\n" in _src_e
      and "local NAME, LOOP, PRIORITY, ENDKEY = 'S', true, 'Action', false\n" in _src_n and _src_e.count('kf.Name = "End"') == 1 and "if ENDKEY and ki == #K then" in _src_e
      and _jd.get("S", {}).get("end") is True and 'if clip["end"] and ki == #clip.keys then kf.Name = "End" end' in _lua,
      "clip_to_luau --end / rbxanim_to_json --end + import_clip.lua name only the last keyframe \"End\"; off by default")

print("\n17b. idle fidget blocking: each persona fidget starts and ends on its sheathed base idle's frame 0 and is a stepped key-pose clip")
import persona_set as _PS
_fids = {}
for _p, _cap in (("laidback", "LaidBack"), ("arrogant", "Arrogant"), ("disciplined", "Disciplined")):
    _b = ("GS_Sheathed_" + _cap, ct.frames_of(ct.load("gs_persona_" + _p), "GS_Sheathed_" + _cap))
    _vn = "GS_Fidget_%s_blocking" % _cap
    _vf = ct.frames_of(ct.load("gs_fidget_" + _p), _vn)
    _r = _IF.check(_b, [(_vn, _vf)], meta={_vn: {"loop": True, "last_key": "End"}})
    _still = sum(1 for _i in range(1, len(_vf)) if max(float(np.abs(np.asarray(_vf[_i][k][0]) - np.asarray(_vf[_i - 1][k][0])).max())
                                                        + float(np.abs(np.asarray(_vf[_i][k][1]) - np.asarray(_vf[_i - 1][k][1])).max()) for k in _vf[0]) < 1e-9)
    _fids[_cap] = (_r["ok"], len(_vf), round(_still / (len(_vf) - 1), 2))
check(all(v[0] for v in _fids.values()) and all(v[2] >= 0.8 for v in _fids.values()),
      f"idle_family OK for all three, >= 80 % of frames held (stepped): {_fids}")
print("\n18. reference-clip breakdown (timing only, U26): cuts, drawings on 2s/3s, a panned held cel, a 1-frame flash; synthetic failure modes")
import shutil, subprocess, tempfile
if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
    print("  skip ffmpeg not found")
else:
    import clip_breakdown as CB
    import synth_clips as SC
    with tempfile.TemporaryDirectory() as td:
        R = "24000/1001"
        sh = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True, cwd=td)
        sh("-f", "lavfi", "-i", "testsrc2=s=320x180:r=12:d=1", "-vf", f"fps={R}", "-pix_fmt", "yuv420p", "a.mp4")      # on 2s
        sh("-f", "lavfi", "-i", f"mandelbrot=s=640x180:r={R}", "-frames:v", "1", "still.png")
        sh("-loop", "1", "-framerate", R, "-i", "still.png", "-t", "1", "-vf", "crop=320:180:'t*100':0",
           "-pix_fmt", "yuv420p", "b.mp4")                                                                              # held cel, camera pan
        sh("-f", "lavfi", "-i", f"color=white:s=320x180:r={R}", "-frames:v", "1", "-pix_fmt", "yuv420p", "w.mp4")       # impact frame
        sh("-f", "lavfi", "-i", "rgbtestsrc=s=320x180:r=8:d=1,hue=H=t*20", "-vf", f"fps={R}", "-pix_fmt", "yuv420p", "c.mp4")  # on 3s
        open(os.path.join(td, "l.txt"), "w").write("".join(f"file {x}.mp4\n" for x in "abwc"))
        sh("-f", "concat", "-i", "l.txt", "-c:v", "libx264", "-r", R, "-pix_fmt", "yuv420p", "clip.mp4")
        r = CB.analyze(os.path.join(td, "clip.mp4"), os.path.join(td, "out"))
        S = r["shots"]
        cad = [s["cadence"] for s in S]
        # the white frame is an impact insert at the cut: it ends the panned shot, the 3s shot starts after it
        check(len(S) == 3 and cad[0] == 2.0 and cad[2] == 3.0 and S[1]["runs"][0][1] == S[1]["frames"] - 1
              and S[1]["camera_px"]["dx"] < -20 and [(f["f"], f["len"]) for f in r["flashes"]] == [(S[2]["start"] - 1, 1)]
              and all(os.path.exists(p) for s in S for p in s["sheets"]),
              f"clip_breakdown: {len(S)} shots, cadence {cad}, panned cel = {S[1]['drawings']} drawings (cel + the white "
              f"insert) with camera dx {S[1]['camera_px']['dx']:+.0f} px, flash at f{[f['f'] for f in r['flashes']]}")
        bad = {}
        for nm in SC.NAMES:
            p, T = SC.build(nm, td)
            r = CB.analyze(p, os.path.join(td, "o_" + nm), sheets=False)
            run_of = {f: a for s in r["shots"] for a, m in s["runs"] for f in range(a, a + m)}
            got_fl = sorted(f for e in r["flashes"] for f in range(e["f"], e["f"] + e["len"]))
            errs = []
            if r["cuts"] != sorted(T.get("cuts", [])):
                errs.append(f"cuts {r['cuts']}")
            errs += [f"hold {a}-{b}" for a, b in T.get("holds", []) if len({run_of[f] for f in range(a, b + 1)}) > 1]
            errs += [f"new {f}" for f in T.get("new", []) if run_of[f] != f]
            if got_fl != sorted(f for f, _ in T.get("flashes", [])):
                errs.append(f"flashes {got_fl}")
            if [(m["first"], m["last"]) for m in r["montages"]] != [tuple(m) for m in T.get("montages", [])]:
                errs.append(f"montages {r['montages']}")
            if any(not np.isfinite(x["change"]) for x in r["rows"]):
                errs.append("NaN change")
            if errs:
                bad[nm] = errs[:4]
        check(not bad, f"synthetic failure modes ({len(SC.NAMES)} clips: zoom / roll / pan under 2s and 3s, effect layer, "
                       f"flashes inside a shot incl. 4-frame white-out, dark low-scene cuts, colour flash, huge-shift cut, montage, "
                       f"impact insert, big fast character, slow phase on 1s, black card, silhouette impact, white-out into a cut, "
                       f"darker inserts)"
                       + (f": {bad}" if bad else ": all cuts, holds, new drawings, flashes, montages exact, no NaN"))

print("\n19. parkour movement set: 16 R6 clips, U3 caps, exact seams and chains")
import pk_set as PKS, pk_base as PKB, pk_loco as PKL
rows, chains, wall = PKS.check()
worst = max(rows.items(), key=lambda kv: kv[1]["peak"])
check(all(r["peak"] <= 35 and r["jerk"] <= 15 for r in rows.values()) and all(r["seam"] is None or r["seam"] < 1e-4 for r in rows.values()),
      f"{len(rows)} clips under 35 deg/f @30fps and jerk 15 (worst {worst[0]} {worst[1]['peak']}), loop seams exact")
check(all(c[3] < 0.01 for c in chains), f"one-shots start / end on the clips they blend with (worst {max(c[3] for c in chains)})")
ws, cs = PKL.planted_speed(PKB.frames("PK_Walk")), PKL.planted_speed(PKB.frames("PK_CrouchWalk"))
check(all(9.8 <= lo and hi <= 10.2 for _n, lo, hi in ws.values()) and all(7.9 <= lo and hi <= 8.1 for _n, lo, hi in cs.values()),
      f"planted feet move at the authored speeds: walk {ws}, crouch walk {cs}")
check(rows["PK_CrouchWalk"]["hitbox_top"] < 4.6 and rows["PK_CrouchIdle"]["hitbox_top"] < 4.6 and rows["PK_SlideLoop"]["hitbox_top"] < 4.0
      and wall["climb_pen_torso_head"][0] == 0.0,
      f"R6 hitbox (Torso + Head): crouch tops {rows['PK_CrouchIdle']['hitbox_top']} / {rows['PK_CrouchWalk']['hitbox_top']} (< 4.6), "
      f"slide {rows['PK_SlideLoop']['hitbox_top']} (< 4), never inside the ledge while climbing")

print("\n20. Command_Presence emote: one-shot, U3 caps, clean contacts, the Command led by the body")
import cmd_presence as CMD
frc = PKB.frames(CMD.NAME); gc = PKB.gates(CMD.NAME, frc)
check(len(frc) == CMD.N + 1 and gc["summary"]["peak"] <= 35 and gc["summary"]["jerk"] <= 15 and gc["arm_head"][0] <= 0.15
      and gc["arm_leg"][0] <= 0.15 and gc["legs_cross"][0] <= 0.05 and gc["sole"]["ok"],
      f"{len(frc)} f, peak {gc['summary']['peak']} jerk {gc['summary']['jerk']}, arm-head {gc['arm_head'][0]} arm-leg "
      f"{gc['arm_leg'][0]} legs {gc['legs_cross'][0]}, soles ok")
_, spc, _ = ct.metrics(frc, CMD.COMMAND_F)
ta = int(np.argmax(spc["Torso"][105:125])) + 105; aa = int(np.argmax(spc["Right Arm"][105:125])) + 105
check(ta < aa <= CMD.COMMAND_F, f"Command: the torso's speed peaks f{ta}, before the arm's f{aa}, at or before the marker f{CMD.COMMAND_F}")

print("\n21. Charge_Cry emote: one-shot, U3 caps, clean contacts, the imaginary blade ends forward-up (house pick)")
import charge_cry as CRY
frq = PKB.frames(CRY.NAME); gq = PKB.gates(CRY.NAME, frq); be, ba = CRY.blade_elev_az(frq[-1])
check(len(frq) == CRY.N + 1 and gq["summary"]["peak"] <= 35 and gq["summary"]["jerk"] <= 15 and gq["arm_head"][0] <= 0.15
      and gq["arm_leg"][0] <= 0.15 and gq["sole"]["ok"] and max(gq["clipping"][l][1] for l in ("Left Leg", "Right Leg")) <= 0.2,
      f"{len(frq)} f, peak {gq['summary']['peak']} jerk {gq['summary']['jerk']}, arm-head {gq['arm_head'][0]} arm-leg {gq['arm_leg'][0]}, "
      f"leg tops {gq['clipping']['Left Leg']} / {gq['clipping']['Right Leg']}, soles ok")
check(25 <= be <= 40 and 0 <= ba <= 20, f"Tool-hold blade at the end {be:.0f} up / {ba:.0f} right of the facing (house pick 35 / 8)")


print("\n22. KeyframeSequence export without Blender (gen/rbx_export.py -> .rbxmx) and the reference library on any dump folder")
import rbx_export as _rx, tempfile as _tf2, re as _re2, library as _lib
with _tf2.TemporaryDirectory() as _td:
    _fr = ct.frames_of(ct.load("combo4"), "M1_Jab")
    _x = _rx.rbxmx(_fr, "M1_Jab")
    _nk = _x.count('class="Keyframe"')
    check(_nk == len(_fr) and 'class="KeyframeSequence"' in _x, f"rbxmx: one Keyframe per frame ({_nk} of {len(_fr)}) in a KeyframeSequence")
    for _n in ("CombatPack_1.json", "CombatPack_2.json", "Locomotion_1.json", "notes.json"):
        open(os.path.join(_td, _n), "w").write("{}")
    _s = _lib.sources(_td)
    check(sorted(_s) == ["combatpack", "locomotion"], f"library.sources finds every <Set>_<n>.json dump: {sorted(_s)}")

print("\n23. carrying a reference near 1:1 (ref/carry.py): reference frame -> pose key -> frame is exact; a clip read from a dump")
import carry as _carry, dash2 as _d2, tempfile as _tf3
_k = _d2.P(T=[37, 21, -13, 0.2, -0.3, 0.15], H=[-24, 11], RA=[118, 22, 0.3, -0.4, -0.45], LA=[-40, 15, 0.1, 0.05, 0.3],
           RL=[35, 8, 0.0, -0.1, -0.2], LL=[-60, -5, 0.05, -0.3, 0.4])
_k2 = _carry.from_frame(_d2.pose(_k))
_err = max(abs(a - b) for g in _k for a, b in zip(_k[g], _k2[g]))
check(_err < 1e-9, f"a made-up pose -> from_frame -> the same key (max error {_err:.1e}); dash2.pose is its exact inverse")
_fr = _d2.build([(0, _k), (20, _d2.Z), (40, _k)], lambda f: 0.0)
_back = _d2.build(_carry.keys(_fr, [(0, 0), (20, 20), (40, 40)]), lambda f: 0.0)
_gap = max(float(np.abs(a[p][0] - b[p][0]).max()) for a, b in zip(_fr, _back) for p in a)
check(_gap < 1e-6, f"a clip carried key for key and rebuilt matches its source frame for frame ({_gap:.1e} studs)")
with _tf3.TemporaryDirectory() as _td:
    _I = [1, 0, 0, 0, 1, 0, 0, 0, 1]
    _key = {"t": 0, "poses": {p: {"cf": [0, 0, 0] + _I, "w": 1, "es": "Linear", "ed": "In"} for p in kfseq.ORDER}}
    json.dump({"rigname": "R6", "joints": joints, "anims": [{"name": "Rest", "loop": False, "priority": "Action",
               "keys": [_key, dict(_key, t=1)]}]}, open(os.path.join(_td, "Synthetic_1.json"), "w"))
    _old = _lib.INDEX; _lib.INDEX = os.path.join(_td, "index.json")
    try:
        _lib.build(_td)
        _rk = _carry.from_frame(_carry.frames("synthetic/Rest", _td)[0])
        _rerr = max(abs(a - b) for g in _rk for a, b in zip(_rk[g], _d2.Z[g]))
        check(_rerr < 1e-6, f"a dump in the library -> carry.frames -> from_frame gives the rest key at rest ({_rerr:.1e})")
    finally:
        _lib.INDEX = _old

print("\nALL GOOD" if ok else "\nSELFTEST FAILED")
sys.exit(0 if ok else 1)
