"""Blender-side smoke test (ROADMAP P0, 2026-10-08): the half of the pipeline that selftest.py can't reach.

On a THROWAWAY COPY of the user's rig (paths.RIG_BLEND, R6_Combat_Rig.blend; the original is never opened for
writing, never saved, and its size/mtime are checked before and after) it:
  1. checks the rig is the user's control rig: __PrimaryArmature + InternalArmature exist, InternalArmature has no
     action of its own and none of its bone constraints is muted ("animate through the rig, never replace it");
  2. keys a known clip through the controls with blender/drive_rig.run() (default M1_Jab_v4 from exports/m1_combo/m1_v4_bl.json) and
     asserts the export rig follows the generator: max_pos_err < 1e-4 studs, max_rot_err_deg < 0.01;
  3. bakes it with blender/bake.bake() (RBXMonkey) to a temp .rbxanim and compares it key by key with the golden
     toolkit/_selftest/M1_Jab_v4_tk.rbxanim: same length, key count, key times and parts; CFrame numbers within
     POS_TOL / ROT_TOL;
  4. checks InternalArmature is still action-free and no constraint got muted after the bake.

Run it from inside the user's open Blender (Blender MCP execute_blender_code): it starts a separate background Blender
so the open scene is never touched, and returns the report dict:
    import sys; sys.path.insert(0, r"<skill>/scripts/blender")      # <skill> = where this skill is installed
    import selftest_blender as sb; rep = sb.launch()                   # rep["ok"], rep["checks"], rep["log"]
or from a shell on the PC (needs paths.BLENDER):  python toolkit/blender/selftest_blender.py
The background half is this same file:  blender -b <copy>.blend -P selftest_blender.py -- --report <json> [options]
Options: --json <clips.json> --clip <name> --golden <rbxanim> (defaults below; paths resolve through toolkit/paths.py).
Prints "BLENDER SMOKE: ALL GOOD" and exits 0 when every check passes, else lists the failures and exits 1.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLKIT = os.path.dirname(HERE)
for _p in (HERE, TOOLKIT):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import paths  # noqa: E402  (toolkit/paths.py, stdlib only)

CLIP = "M1_Jab_v4"
CLIPS_JSON = os.path.join(TOOLKIT, "_selftest", "m1_v4_bl.json")   # M1_Jab_v4 from gen/combo4.py (export_bl, suffix _v4)
GOLDEN = os.path.join(TOOLKIT, "_selftest", "M1_Jab_v4_tk.rbxanim")
POS_ERR_MAX, ROT_ERR_MAX = 1e-4, 0.01      # drive_rig.run report (studs, deg); the skill expects ~1e-5 and 0
POS_TOL, ROT_TOL = 1e-3, 1e-3              # bake vs golden: CFrame position (studs) / rotation-matrix element
PRIMARY, INTERNAL = "__PrimaryArmature", "InternalArmature"


# ---------------------------------------------------------------- pure-Python half (no bpy): .rbxanim comparison
def read_rbxanim(path):
    """RBXMonkey .rbxanim = zlib-compressed JSON {"t": length_s, "kfs": [{"t": s, "kf": {part: [cframe12, style, dir]}}]}"""
    with open(path, "rb") as f:
        return json.loads(zlib.decompress(f.read()))


def compare_rbxanim(a, b, pos_tol=POS_TOL, rot_tol=ROT_TOL):
    """-> (ok, details). a = new bake, b = golden. CFrame12 = x, y, z, then the 3x3 rotation matrix row by row."""
    d = {"len_new": a.get("t"), "len_golden": b.get("t"), "keys_new": len(a["kfs"]), "keys_golden": len(b["kfs"])}
    problems = []
    if abs((a.get("t") or 0) - (b.get("t") or 0)) > 1e-6:
        problems.append("length differs")
    if len(a["kfs"]) != len(b["kfs"]):
        problems.append("key count differs")
    worst_p = worst_r = 0.0
    worst_at = None
    for i, (ka, kb) in enumerate(zip(a["kfs"], b["kfs"])):
        if abs(ka["t"] - kb["t"]) > 1e-6:
            problems.append(f"key {i} time {ka['t']} vs {kb['t']}")
            break
        if set(ka["kf"]) != set(kb["kf"]):
            problems.append(f"key {i} parts {sorted(ka['kf'])} vs {sorted(kb['kf'])}")
            break
        for part, va in ka["kf"].items():
            ca, cb = va[0], kb["kf"][part][0]
            if len(ca) != 12 or len(cb) != 12 or not all(math.isfinite(x) for x in ca):
                problems.append(f"key {i} {part}: CFrame not 12 finite numbers")
                continue
            dp = max(abs(x - y) for x, y in zip(ca[:3], cb[:3]))
            dr = max(abs(x - y) for x, y in zip(ca[3:12], cb[3:12]))
            if va[1:] != kb["kf"][part][1:]:
                problems.append(f"key {i} {part} easing {va[1:]} vs {kb['kf'][part][1:]}")
            if dp > worst_p or dr > worst_r:
                worst_at = (i, part)
            worst_p, worst_r = max(worst_p, dp), max(worst_r, dr)
    d.update(max_pos_diff=round(worst_p, 7), max_rot_diff=round(worst_r, 7), worst_at=worst_at)
    if worst_p > pos_tol:
        problems.append(f"position differs by {worst_p:.6f} > {pos_tol}")
    if worst_r > rot_tol:
        problems.append(f"rotation differs by {worst_r:.6f} > {rot_tol}")
    d["problems"] = problems[:10]
    return not problems, d


# ---------------------------------------------------------------- launcher (inside the user's Blender, or plain python)
def _stamp(p):
    st = os.stat(p)
    return st.st_size, st.st_mtime_ns


def launch(rig=None, clips_json=None, clip=CLIP, golden=None, blender=None, timeout=900, keep=False):
    """Copy the rig to a temp folder, run the background half on the copy, return its report (+ 'log' tail).
    The user's rig file is only read (copied); its size/mtime must be unchanged afterwards."""
    rig = rig or paths.RIG_BLEND
    clips_json = clips_json or CLIPS_JSON
    golden = golden or GOLDEN
    try:
        import bpy                      # inside Blender: the same build the user animates in
        blender = blender or bpy.app.binary_path
    except ImportError:
        blender = blender or paths.BLENDER
    for what, p in (("rig", rig), ("clips json", clips_json), ("golden", golden), ("blender", blender)):
        if not os.path.isfile(p):
            return {"ok": False, "checks": {}, "failures": [f"{what} not found: {p}"]}
    before = _stamp(rig)
    tmp = tempfile.mkdtemp(prefix="r6_smoke_")
    try:
        copy = os.path.join(tmp, "rig_copy.blend")
        shutil.copy2(rig, copy)
        report = os.path.join(tmp, "report.json")
        cmd = [blender, "-b", copy, "--python-exit-code", "1", "-P", os.path.abspath(__file__), "--",
               "--report", report, "--json", clips_json, "--clip", clip, "--golden", golden, "--out", tmp]
        try:
            p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
            log, code = p.stdout.decode("utf-8", "replace"), p.returncode
        except subprocess.TimeoutExpired as e:
            log, code = (e.stdout or b"").decode("utf-8", "replace") + f"\nTIMEOUT after {timeout}s", -1
        try:
            with open(report) as f:
                rep = json.load(f)
        except (OSError, ValueError):
            rep = {"ok": False, "checks": {}, "failures": ["the background Blender wrote no readable report (crash?)"]}
        rep["exit_code"] = code
        if code != 0 and rep.get("ok"):
            rep["ok"] = False
            rep.setdefault("failures", []).append(f"Blender exited with code {code} after an OK report")
        rep["log"] = log[-3000:]
        rep["rig_unchanged"] = _stamp(rig) == before
        if not rep["rig_unchanged"]:
            rep["ok"] = False
            rep.setdefault("failures", []).append(f"the user's rig file changed during the test: {rig}")
        if keep:
            rep["tmp"] = tmp
        return rep
    finally:
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- background half (runs inside blender -b <copy>)
def _rig_state(bpy):
    P, I = bpy.data.objects.get(PRIMARY), bpy.data.objects.get(INTERNAL)
    s = {"primary": P is not None, "internal": I is not None}
    if I is not None:
        s["internal_action"] = bool(I.animation_data and I.animation_data.action)
        cons = [(pb.name, c.name) for pb in I.pose.bones for c in pb.constraints]
        s["constraints"] = len(cons)
        s["muted"] = [f"{pb.name}/{c.name}" for pb in I.pose.bones for c in pb.constraints if c.mute][:20]
    return s


def _background(argv):
    import argparse
    import bpy
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    ap.add_argument("--json", default=CLIPS_JSON)
    ap.add_argument("--clip", default=CLIP)
    ap.add_argument("--golden", default=GOLDEN)
    ap.add_argument("--out", default=tempfile.gettempdir())
    a = ap.parse_args(argv)
    checks, failures, info = {}, [], {"blender": bpy.app.version_string, "clip": a.clip}

    def check(name, cond, detail=""):
        checks[name] = bool(cond)
        if not cond:
            failures.append(f"{name}: {detail}" if detail else name)

    try:
        st = _rig_state(bpy)
        info["rig_before"] = st
        check("rig has the user's control rig", st["primary"] and st["internal"], st)
        check("InternalArmature has no action of its own", st["internal"] and not st["internal_action"])
        check("no InternalArmature constraint muted", st["internal"] and not st["muted"], st.get("muted"))
        check("RBXMonkey add-on loaded", hasattr(bpy.context.scene, "rbx_anim_settings"),
              "scene.rbx_anim_settings missing: enable 'RBXMonkey - Roblox Importer/Exporter' in Preferences")

        import importlib
        import drive_rig
        import bake
        importlib.reload(drive_rig)
        importlib.reload(bake)
        name = a.clip + "_smoke"
        rep = drive_rig.run(a.json, clips=[a.clip], suffix="_smoke")[name]
        info["drive"] = rep
        with open(a.json) as f:
            n = len(json.load(f)[a.clip])
        act = bpy.data.objects[PRIMARY].animation_data.action
        fcs = [fc for lay in act.layers for strip in lay.strips for cb in strip.channelbags for fc in cb.fcurves]
        lo, hi = act.frame_range
        check("drive_rig keys every frame", rep["frames"] == n and fcs and
              all(len(fc.keyframe_points) == n for fc in fcs) and (round(lo), round(hi)) == (0, n - 1),
              {"frames": n, "keys": sorted({len(fc.keyframe_points) for fc in fcs}), "range": (lo, hi)})
        check(f"drive_rig max_pos_err < {POS_ERR_MAX}", rep["max_pos_err"] < POS_ERR_MAX, rep["max_pos_err"])
        check(f"drive_rig max_rot_err_deg < {ROT_ERR_MAX}", rep["max_rot_err_deg"] < ROT_ERR_MAX,
              rep["max_rot_err_deg"])
        keyed = {fc.data_path.split('"')[1] for fc in fcs}
        check("only the 10 rig controls are keyed", keyed == set(drive_rig.CONTROLS), sorted(keyed))

        if checks.get("RBXMonkey add-on loaded"):
            sizes = bake.bake([name], a.out)
            path = os.path.join(a.out, name + ".rbxanim")
            info["bake_bytes"] = sizes.get(name)
            check("bake wrote a .rbxanim", sizes.get(name), sizes)
            if sizes.get(name):
                ok, d = compare_rbxanim(read_rbxanim(path), read_rbxanim(a.golden))
                info["vs_golden"] = d
                check("bake matches the golden .rbxanim", ok, d["problems"])
        st2 = _rig_state(bpy)
        info["rig_after"] = st2
        check("InternalArmature still action-free after the bake", not st2["internal_action"])
        check("no constraint muted after the bake", not st2["muted"], st2["muted"])
    except Exception as e:  # report, don't hide: the launcher reads the report even on a crash
        import traceback
        failures.append("exception: " + repr(e))
        info["traceback"] = traceback.format_exc()[-2000:]
    ok = not failures and bool(checks)
    with open(a.report, "w") as f:
        json.dump({"ok": ok, "checks": checks, "failures": failures, "info": info}, f, indent=1, default=str)
    print("BLENDER SMOKE: ALL GOOD" if ok else "BLENDER SMOKE: FAILED\n  " + "\n  ".join(failures))
    return ok


if __name__ == "__main__":
    if "--" in sys.argv:                    # blender -b copy.blend -P selftest_blender.py -- ...
        try:
            import bpy  # noqa: F401
        except ImportError:
            sys.exit("the '--' form runs inside Blender; from a shell run this file with no arguments")
        sys.exit(0 if _background(sys.argv[sys.argv.index("--") + 1:]) else 1)
    r = launch()                            # plain python on the PC: paths.BLENDER in the background
    print(json.dumps({k: v for k, v in r.items() if k != "log"}, indent=1, default=str))
    print(r.get("log", "")[-1500:])
    sys.exit(0 if r.get("ok") else 1)
