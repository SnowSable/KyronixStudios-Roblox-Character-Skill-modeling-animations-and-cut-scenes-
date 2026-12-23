"""Reference-clip breakdown helper (2026-10-07). TIMING ONLY (U26): nothing here reads a pose or drives a limb.

It does the mechanical half of SKILL § Learning from a reference so the by-eye half (blocking the key poses in R6
terms, the U-rule conflicts, the VFX description) starts from numbered sheets and measured beats:

  1. probe: fps, frame count, length, size (ffprobe)
  2. per frame, on a small grey copy: the camera move from the previous frame (phase-correlation shift, refined to
     zoom + roll + shift by a robust fit) and the difference left after removing it (= the drawing changed), with
     effect pixels (strongly saturated and bright: fire, glows, beams) left out
  3. camera cuts -> shots: a candidate (ffmpeg scene score, or the change score) is a cut only when the shot does not
     continue (the frames before match none of the next few); flashes / beams / smears inside a shot are vetoed;
     1-3 frame impact inserts fold into the cut; runs of very short shots are grouped as montages
  4. held drawings: same drawing when the change is ~0, the frame is frozen, or it alternates low against both
     neighbours (2s under a moving camera / effect layer) -> real key / breakdown timing on 1s / 2s / 3s
  5. flashes: bright and dark onsets and colour-only flashes, as events with a length, for the VFX timing
  6. numbered full-speed contact sheets per shot (drawtext = the clip's frame number, tiled)
  7. a note skeleton (reference/notes/<topic>/<clip>.md) with the measured tables filled in and the by-eye sections
     left to write; beats are given at the source fps and converted to 30 and 60 fps.

Tuning (2026-10-07, issue #6). Sources of the constants below: [08007bdc] / [3865ff32] / [dc6d4a63] = measured by eye
on that anime clip (reference/notes/unsorted/<clip>.md, Tool check), with the OLD shift-only, unmasked change score;
[synth] = set on toolkit/ref/synth_clips.py (selftest section 20); [issue] = proposed in issue #6. None of the new
rules has been re-run on the real clips yet (they aren't in the repo): run `clip_regression.py <clips_dir>` where
they are, which scores a run against the by-eye ground truth, and retune from that.

    python clip_breakdown.py analyze <clip> <out_dir> [--topic unsorted] [--scene 0.3]
    python clip_breakdown.py keyframes <clip> <out_dir> <frame> [<frame> ...]   # small JPGs (< 150 KB) for the note
Needs ffmpeg/ffprobe, numpy, PIL.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

SMALL_W = 192            # analysis width (px)
HOLD_EPS = 1.5           # change score (0-255, see residual()) under which two frames are the same drawing [08007bdc]
DIFF_FLOOR = 1.0         # raw mean |diff| under which a frame is frozen (held) whatever the change score says [08007bdc]
REL = 0.3                # held if its score is under REL x BOTH neighbours' (2s under a moving camera / effect) [08007bdc]
OTSU_SEP = 4.0           # per shot, two clusters of log(change) whose means differ this much (otsu_split) [3865ff32 idea,
                         # value synth]; only 1-2 frame low runs between high ones count (a 2s / 3s pattern)
VFX_SAT, VFX_VAL = 0.7, 0.8   # effect pixels: saturation and value above these, left out of change and cut tests [synth;
                         # palette()'s 0.45 / 0.5 catches saturated backgrounds and broke the montage / big-pan cases]
CUT_SCENE_LO = 0.05      # ffmpeg scene score that makes a frame a cut CANDIDATE [synth: dark cuts scored 0.06-0.08;
                         # the real missed cuts scored 0.10-0.25 on 08007bdc]
CUT_CHANGE = 40.0        # ... or the tool's own change score [dc6d4a63: missed cuts scored 49-128, old score]
CUT_CONT = 0.62          # a candidate is a cut when none of the CONT_BACK frames before it matches any of the
CONT_LOOK, CONT_BACK = 3, 3   # next CONT_LOOK + 1 (share of matching pixels on 32x18 thumbnails): the shot doesn't
                         # continue [synth: cuts 0.27-0.59, new drawings and flashes >= 0.70]. Flat frames (a
                         # white-out) are stepped over, up to FLASH_BACK more each way.
CUT_JUMP = 0.17          # ... or the change score is high AND the shift jumps by this share of the width in one frame
                         # [3865ff32: real cuts 176 / 178 jumped +39 / -43 px of 192 = 0.20 / 0.22]
CUT_CONT_JUMP = 0.8      #     AND the continuity is under this looser bound [synth]. The same looser bound applies
                         #     when ffmpeg's scene score is >= 0.3.
FLAT = 3.0               # a thumbnail with less grey spread than this (0-255) is flat (white / black) [synth]
FLASH_JUMP = 60.0        # luma onset (0-255) for a bright / dark flash [issue / dc6d4a63; it misses the weaker real
                         # flashes 780 (+23), 896-897 (+18) there]
BRIGHT_MIN, DARK_MAX = 170.0, 45.0   # ... and the flash frame is flat or this extreme [real impact frames by eye: bright
                         # 180-253 (dc6d4a63 722 / 1004 / 1273, 3865ff32 102-107, 08007bdc 162), dark 13-40 (08007bdc 161,
                         # 3865ff32 261); a normal 2-frame insert sat at 108 (08007bdc 66-67)]
COLOUR_JUMP = 25.0       # mean opponent-colour jump for a colour-only flash, luma within +-25 [synth]
FLASH_BACK = 6           # a dark / colour flash returns to the colour before within this many frames [synth]
MONTAGE_MIN, MONTAGE_SHOT = 3, 3   # >= 3 consecutive shots of <= 3 frames are one montage [3865ff32 Tool check]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def run(cmd, binary=False):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    return p.stdout if binary else p.stdout.decode(errors="replace") + p.stderr.decode(errors="replace")


def probe(path):
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
               "stream=width,height,r_frame_rate,avg_frame_rate,nb_read_frames:format=duration", "-of", "json", path])
    d = json.loads(out[out.index("{"):])
    s = d["streams"][0]
    num, den = (int(x) for x in (s.get("avg_frame_rate") or s["r_frame_rate"]).split("/"))
    if num == 0:
        num, den = (int(x) for x in s["r_frame_rate"].split("/"))
    return {"fps": num / den, "fps_str": f"{num}/{den}", "frames": int(s["nb_read_frames"]),
            "duration": float(d["format"]["duration"]), "width": s["width"], "height": s["height"]}


def read_small(path, info, w=SMALL_W):
    h = int(round(info["height"] * w / info["width"] / 2)) * 2
    raw = run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo",
               "-pix_fmt", "rgb24", "-"], binary=True)
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def scene_scores(path, n):
    """ffmpeg's scene score for every frame (frame i = change from i-1 to i; 0 for frame 0)"""
    out = run(["ffmpeg", "-v", "error", "-i", path, "-vf", "select='gte(scene,0)',metadata=print:file=-", "-an",
               "-f", "null", "-"])
    vals = [float(v) for v in re.findall(r"lavfi\.scene_score=([0-9.eE+-]+)", out)]
    s = np.zeros(n)
    for i, v in enumerate(vals[:n]):
        s[i] = v
    s[0] = 0.0
    return s


def _grey(f):
    return f.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)


def vfx_mask(f):
    """pixels that look like a composited effect (fire, glow, beam): strongly saturated AND bright"""
    x = f.astype(np.float32) / 255
    mx, mn = x.max(2), x.min(2)
    from scipy.ndimage import binary_dilation
    return binary_dilation(((mx - mn) / (mx + 1e-6) > VFX_SAT) & (mx > VFX_VAL), iterations=1)


def chroma(f):
    """mean opponent colour (r-g, (r+g)/2-b) of a frame, 0-255 units: a colour-only flash moves this, not the luma"""
    x = f.astype(np.float32).reshape(-1, 3).mean(0)
    return np.array([x[0] - x[1], (x[0] + x[1]) / 2 - x[2]])


def shift_between(a, b):
    """integer (dx, dy) that best maps a onto b (phase correlation); positive dx = content moved right"""
    win = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1])).astype(np.float32)
    A = np.fft.fft2((a - a.mean()) * win)
    B = np.fft.fft2((b - b.mean()) * win)
    R = B * np.conj(A)
    R /= np.abs(R) + 1e-6
    c = np.fft.ifft2(R).real
    iy, ix = np.unravel_index(np.argmax(c), c.shape)
    h, w = c.shape

    def sub(m, z, p):                       # parabolic peak refinement -> sub-pixel shift
        d = m - 2 * z + p
        return 0.0 if abs(d) < 1e-9 else 0.5 * (m - p) / d
    dy = iy + sub(c[(iy - 1) % h, ix], c[iy, ix], c[(iy + 1) % h, ix])
    dx = ix + sub(c[iy, (ix - 1) % w], c[iy, ix], c[iy, (ix + 1) % w])
    if dy > h / 2:
        dy -= h
    if dx > w / 2:
        dx -= w
    return round(float(dx), 2), round(float(dy), 2)


def _warp(a, p):
    """sample a at T(x) = (1+p0) R(p1) (x - c) + c + (p2, p3)  (p1 small-angle: [[1+p0, -p1], [p1, 1+p0]])"""
    from scipy.ndimage import map_coordinates
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xc, yc = xx - (w - 1) / 2, yy - (h - 1) / 2
    tx = (1 + p[0]) * xc - p[1] * yc + (w - 1) / 2 + p[2]
    ty = p[1] * xc + (1 + p[0]) * yc + (h - 1) / 2 + p[3]
    return map_coordinates(a, [ty, tx], order=1, mode="nearest")


def align(a, b, dx, dy, mask=None, iters=12):
    """similarity (zoom + roll + shift) + gain/bias that maps a onto b, started from the phase-correlation shift.
    Robust Gauss-Newton: Huber weights so a redrawn character or effect doesn't drag the camera fit, and effect pixels
    (mask) are left out. Returns p = (zoom-1, roll rad, tx, ty) in the convention of _warp (b(x) ~ a(T(x)))."""
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xc, yc = xx - (w - 1) / 2, yy - (h - 1) / 2
    p = np.array([0.0, 0.0, -dx, -dy])
    keep = np.ones_like(a, bool) if mask is None else ~mask
    for _ in range(iters):
        aw = _warp(a, p)
        gy, gx = np.gradient(aw)
        J = np.stack([gx * xc + gy * yc, -gx * yc + gy * xc, gx, gy, aw, np.ones_like(aw)], -1)
        # pixels whose source falls outside a carry no information
        tx = (1 + p[0]) * xc - p[1] * yc + (w - 1) / 2 + p[2]
        ty = p[1] * xc + (1 + p[0]) * yc + (h - 1) / 2 + p[3]
        ok = keep & (tx >= 1) & (tx <= w - 2) & (ty >= 1) & (ty <= h - 2)
        if ok.sum() < 0.2 * a.size:
            break
        e = (b - aw)[ok]
        s = 1.4826 * np.median(np.abs(e - np.median(e))) + 0.5
        wgt = np.minimum(1.0, 1.5 * s / (np.abs(e) + 1e-6))
        Jk = J[ok] * wgt[:, None]
        sc = np.sqrt((Jk ** 2).mean(0)) + 1e-9
        d = np.linalg.lstsq(Jk / sc, e * wgt, rcond=None)[0] / sc
        p += d[:4]
        if abs(p[0]) > 0.25 or abs(p[1]) > 0.3:          # not a camera move between two frames: give up
            return None
        if np.abs(d[:4] * [w, w, 1, 1]).max() < 0.01:
            break
    return p


def residual(a, b, p, mask=None, grid=(6, 8)):
    """what is left of b after mapping a onto it with p, as (mean |res|, change score). The score is the worst block's
    mean |res| minus 3x the median block's (at most 3): a redrawn character is a strong local change, while resampling
    noise from a camera move is spread over every block. mask = effect pixels, left out (set to 0)."""
    from scipy.ndimage import gaussian_filter
    a, b = gaussian_filter(a, 1.0), gaussian_filter(b, 1.0)   # resampling error lives in the fine detail
    h, w = a.shape
    sa = _warp(a, p)
    r = np.abs(b - sa)
    if mask is not None:                 # effect pixels count as 0 (not dropped): the soft, unsaturated fringe of a
        r = np.where(mask, 0.0, r)       # glow stays diluted in its block (dropping them instead lifted the held
                                         # frames of synth vfx_hold from 1.4-2.9 to 3-10, merging nothing)
    # border pixels sampled from outside a: trim by the largest displacement any corner sees
    cx, cy = (w - 1) / 2, (h - 1) / 2
    m = int(np.ceil(max(abs(p[0]) * cx + abs(p[1]) * cy + abs(p[2]), abs(p[1]) * cx + abs(p[0]) * cy + abs(p[3])))) + 2
    gy, gx = grid
    if h - 2 * m >= 2 * gy and w - 2 * m >= 2 * gx:      # too little left (a huge shift, usually a cut): whole frame
        r = r[m:h - m, m:w - m]                           # (this was the NaN at 3865 f147 / dc6d f1245)
    H, W = r.shape[0] // gy * gy, r.shape[1] // gx * gx
    blk = r[:H, :W].reshape(gy, H // gy, gx, W // gx).mean((1, 3))
    return float(r.mean()), float(blk.max() - min(3 * np.median(blk), 3.0))


def thumb(g, mask=None, size=(32, 18)):
    """tiny blurred, mean-free copy for the 'does the shot continue?' test (pans of a few px vanish at this size)"""
    from scipy.ndimage import gaussian_filter, zoom
    t = zoom(gaussian_filter(g, 2.0), (size[1] / g.shape[0], size[0] / g.shape[1]), order=1)
    k = np.ones_like(t, bool)
    if mask is not None:
        k = zoom(mask.astype(np.float32), (size[1] / g.shape[0], size[0] / g.shape[1]), order=1) < 0.3
    return t, k


def ncc(A, B):
    """share of thumbnail pixels that still match after normalising each frame's brightness and contrast. A cut
    changes (nearly) all of them; a redrawn character, even a big one, leaves the rest of the frame matching."""
    (a, ka), (b, kb) = A, B
    k = ka & kb
    if k.sum() < 0.3 * k.size:
        k = np.ones_like(k)              # mostly "effect" pixels (a saturated palette, a full-frame glow): use them all
    a, b = a[k], b[k]
    if a.std() < FLAT or b.std() < FLAT:
        return None                      # a flat frame (white / black flash, fade) matches anything: no evidence
    za, zb = (a - a.mean()) / (a.std() + 2.0), (b - b.mean()) / (b.std() + 2.0)
    return float((np.abs(za - zb) < 0.5).mean())


def luma_events(L, flat, cuts=()):
    """bright / dark flash runs [(start, len, kind, base)]. Onset: the luma jumps > FLASH_JUMP from the frame before
    (from the frame before the whole chain, right after one) AND the frame is flat or extreme (>= BRIGHT_MIN or <=
    DARK_MAX). The run goes on while the luma stays > FLASH_JUMP / 2 off that base, up to a cut. A run longer than
    FLASH_BACK is a card (a cut to black / white), not a flash. A dark frame straight into a white one is one chain."""
    n, ev, cutset = len(L), [], set(cuts)
    i, chain_start, chain_end = 1, 0, 0
    while i < n:
        base = L[chain_start - 1] if (i == chain_end and chain_start > 0) else L[i - 1]
        up, down = L[i] - base > FLASH_JUMP, base - L[i] > FLASH_JUMP
        if not ((up and (flat[i] or L[i] >= BRIGHT_MIN)) or (down and (flat[i] or L[i] <= DARK_MAX))):
            i += 1
            continue
        sgn = 1 if up else -1
        j = i + 1
        while j < n and j not in cutset and sgn * (L[j] - base) > FLASH_JUMP / 2 and j - i <= FLASH_BACK:
            j += 1
        if j - i > FLASH_BACK:           # a card: skip the whole run
            while j < n and j not in cutset and sgn * (L[j] - base) > FLASH_JUMP / 2:
                j += 1
            i = j
            continue
        ev.append((i, j - i, "bright" if up else "dark", float(base)))
        if i != chain_end:
            chain_start = i
        chain_end, i = j, j
    return ev


def continuity(th, i, skip):
    """best match between the CONT_BACK last usable frames before i and the CONT_LOOK + 1 first usable frames from i
    on. Flat frames and flash runs (skip) are stepped over, at most FLASH_BACK further each way, so a white-out or a
    2-3 frame silhouette impact inside a shot doesn't read as a cut. No usable frame on one side: at the clip's start
    or end (a fade from black) that is no evidence = 1.0; mid-clip it is a card longer than any flash = 0.0 (a cut)."""
    lo, hi = i - 1 - CONT_BACK - FLASH_BACK, i + CONT_LOOK + 1 + FLASH_BACK
    before = [k for k in range(i - 1, max(-1, lo), -1) if k not in skip][:CONT_BACK]
    after = [j for j in range(i, min(len(th), hi)) if j not in skip][:CONT_LOOK + 1]
    if not before or not after:
        return 1.0 if (not before and lo <= -1) or (not after and hi >= len(th)) else 0.0
    vals = [c for k in before for j in after if (c := ncc(th[k], th[j])) is not None]
    return round(max(vals), 3) if vals else 1.0


def per_frame(frames):
    g = np.stack([_grey(f) for f in frames])
    masks = [vfx_mask(f) for f in frames]
    th = [thumb(g[i], masks[i]) for i in range(len(g))]
    flat = [(t[k].std() if k.sum() >= 0.3 * k.size else t.std()) < FLAT for t, k in th]
    L = g.mean((1, 2))
    skip = {k for i, m, *_ in luma_events(L, flat) for k in range(i, i + m)} | {k for k in range(len(g)) if flat[k]}
    rows = []
    for i in range(len(g)):
        row = {"f": i, "dx": 0.0, "dy": 0.0, "zoom": 0.0, "roll": 0.0, "diff": 0.0, "resid": 0.0, "change": 0.0,
               "change_all": 0.0, "luma": float(g[i].mean()), "chroma": [round(float(c), 1) for c in chroma(frames[i])],
               "vfx_share": round(float(masks[i].mean()), 3), "cont": 1.0, "flat": bool(flat[i])}
        if i:
            dx, dy = shift_between(g[i - 1], g[i])
            m = masks[i - 1] | masks[i]
            p0 = np.array([0.0, 0.0, -dx, -dy])
            p = align(g[i - 1], g[i], dx, dy, m) if m.mean() < 0.6 else None
            res0, ch0 = residual(g[i - 1], g[i], p0, m)
            if p is not None:
                res1, ch1 = residual(g[i - 1], g[i], p, m)
                if res1 < res0:                                  # the similarity model only when it explains more
                    p0, res0, ch0 = p, res1, ch1
            row.update(dx=round(float(-p0[2]), 2), dy=round(float(-p0[3]), 2), zoom=round(float(p0[0]), 4),
                       roll=round(float(np.degrees(p0[1])), 2), diff=float(np.abs(g[i] - g[i - 1]).mean()),
                       resid=res0, change=ch0, change_all=residual(g[i - 1], g[i], p0)[1],
                       cont=continuity(th, i, skip))
        rows.append(row)
    return rows


def find_cuts(rows, scene, thr=0.3, thr_lo=CUT_SCENE_LO, cont_max=CUT_CONT):
    """shot starts. A candidate (ffmpeg scene >= thr_lo, or the tool's own change score >= CUT_CHANGE) is a cut only if
    the shot does NOT continue: none of the CONT_BACK frames before matches any of the next CONT_LOOK + 1 (thumbnails, effect
    pixels left out; flat frames stepped over). A scene score >= 0.3 needs only cont < CUT_CONT_JUMP, and a
    one-frame shift jump with a high change score does too. That vetoes flashes, beams and smears inside a shot, and
    catches hard cuts between dark,
    similar-coloured shots that ffmpeg scores under 0.3. CUT_CONT is set on synth_clips.py (cuts 0.27-0.59, new
    drawings and flashes >= 0.70 there); clip_regression.py is the check on real footage. Returns (cuts, vetoed).""" 
    cuts, vetoed = [], []
    for r in rows[1:]:
        f = r["f"]
        cand = scene[f] >= thr_lo or r["change"] >= CUT_CHANGE
        if not cand:
            continue
        prev = [rows[k]["dx"] for k in range(max(1, f - 3), f)]
        jump = abs(r["dx"] - (np.median(prev) if prev else 0.0))
        if r["cont"] < cont_max or (scene[f] >= thr and r["cont"] < CUT_CONT_JUMP):
            cuts.append(f)               # ffmpeg is sure (>= 0.3): only a clearly continuing shot vetoes it
        elif r["change"] >= CUT_CHANGE and jump > CUT_JUMP * SMALL_W and r["cont"] < CUT_CONT_JUMP:
            cuts.append(f)               # the camera "moved" a fifth of the frame in one frame: a reframing cut
        elif scene[f] >= thr:
            vetoed.append({"f": f, "scene": round(float(scene[f]), 3), "cont": r["cont"],
                           "why": "scene score says cut, but the shot continues (flash / effect / smear / redraw)"})
    return cuts, vetoed


def held_flags(rows, start, end, eps=HOLD_EPS):
    """per frame in (start, end): is it the same drawing as the frame before? A frame is held when
       change < eps, or raw diff < DIFF_FLOOR (a frozen frame), or change < REL x BOTH neighbours' change, or
       raw diff < REL x both neighbours' diff (the alternation of 2s under a moving camera / effect layer).
    The first four tests were checked by eye on 08007bdc with the old shift-only change score; change is now measured
    after removing zoom, roll and shift with effect pixels left out (not re-checked on that clip yet)."""
    out = {}
    split = otsu_split([rows[f]["change"] for f in range(start + 1, end)])
    low = {f for f in range(start + 1, end) if split is not None and rows[f]["change"] < split}

    def short_low_run(f):                # 1-2 low frames with a high one right before and after: a drawing on 2s/3s
        a, b = f, f                      # ("a pattern of alternating high/low scores is itself evidence of 2s",
        while a - 1 in low:              #  3865ff32 note). A longer low run is a slow eased phase on 1s, not a hold.
            a -= 1
        while b + 1 in low:
            b += 1
        return b - a + 1 <= 2           # the shot's first frame and the frame after its end count as high
    for f in range(start + 1, end):
        r = rows[f]
        c, d = r["change"], r["diff"]
        why = None
        if not np.isfinite(c):
            why = None
        elif c < eps:
            why = "change"
        elif d < DIFF_FLOOR:
            why = "frozen"
        else:
            nb = [rows[k] for k in (f - 1, f + 1) if start < k < end]
            if len(nb) == 2 and all(c < REL * n["change"] for n in nb):
                why = "alternation"
            elif len(nb) == 2 and all(d < REL * n["diff"] for n in nb):
                why = "alternation (raw)"
            elif f in low and short_low_run(f):
                why = "shot's low cluster, 2s/3s pattern"
        out[f] = why
    return out


def otsu_split(changes, sep=OTSU_SEP, min_n=8, min_share=0.2):
    """threshold between a shot's two clusters of log(change) (held frames vs new drawings), or None when the shot has
    no clear split (too short, one cluster, cluster means closer than sep x). Suggested in the 3865ff32 note's Tool
    check; sep, min_n and min_share are set on synth_clips.py (vfx_hold needs it: held 1.4-2.9 vs new >= 7)."""
    x = np.log(np.maximum(np.array([c for c in changes if np.isfinite(c)], float), 0.05))
    if len(x) < min_n:
        return None
    xs = np.sort(x)
    best, cut = -1.0, None
    for k in range(1, len(xs)):
        lo, hi = xs[:k], xs[k:]
        if min(len(lo), len(hi)) < min_share * len(xs):
            continue
        v = len(lo) * len(hi) * (hi.mean() - lo.mean()) ** 2
        if v > best:
            best, cut = v, (k, lo.mean(), hi.mean())
    if cut is None or np.exp(cut[2] - cut[1]) < sep:
        return None
    k = cut[0]
    return float(np.exp((xs[k - 1] + xs[k]) / 2))


def drawings(rows, start, end, eps=HOLD_EPS):
    """runs of the same drawing inside [start, end): [(first_frame, length)]"""
    hf = held_flags(rows, start, end, eps)
    runs = [[start, 1]]
    for f in range(start + 1, end):
        if hf[f]:
            runs[-1][1] += 1
        else:
            runs.append([f, 1])
    return [tuple(r) for r in runs]


def flashes(rows, cuts=()):
    """impact frames / flashes as events {f, len, kind, luma, before, why}:
       bright / dark: luma_events() (the onset test, jump > FLASH_JUMP: on dc6d4a63 it fired on 31, 47, 722, 1004, 1273
               with no false hits and misses the weaker real flashes 780, 896, 897), only flat or extreme frames, runs
               of at most FLASH_BACK frames (longer = a card);
       colour: the mean colour moves > COLOUR_JUMP with the luma within +-25, and comes back within FLASH_BACK frames.
    Consecutive frames of one flash (a 2-frame white, a 4-frame beam) are one event."""
    L = np.array([r["luma"] for r in rows])
    C = np.array([r["chroma"] for r in rows])
    flat = [r.get("flat", False) for r in rows]
    n, cutset = len(L), set(cuts)
    ev = [{"f": i, "len": m, "kind": k, "luma": round(float(L[i]), 1), "before": round(base, 1), "why": f"{k} onset"}
          for i, m, k, base in luma_events(L, flat, cuts)]
    taken = {f for e in ev for f in range(e["f"] - 1, e["f"] + e["len"] + 1)}
    i = 1
    while i < n:
        if i in taken or i in cutset:
            i += 1
            continue
        c0 = C[i - 1]
        if (np.linalg.norm(C[i] - c0) > COLOUR_JUMP and abs(L[i] - L[i - 1]) < 25
                and any(np.linalg.norm(C[k] - c0) < COLOUR_JUMP / 2 for k in range(i + 1, min(n, i + FLASH_BACK + 1)))):
            j = i + 1
            while j < n and j - i < FLASH_BACK and j not in cutset and np.linalg.norm(C[j] - c0) > COLOUR_JUMP / 2:
                j += 1
            ev.append({"f": i, "len": j - i, "kind": "colour", "luma": round(float(L[i]), 1),
                       "before": round(float(L[i - 1]), 1), "why": "colour onset"})
            i = j
        else:
            i += 1
    return sorted(ev, key=lambda e: e["f"])


def palette(frames, n=5):
    """dominant saturated hues (VFX colour hints): [(hex, share)]"""
    px = frames.reshape(-1, 3).astype(np.float32) / 255
    mx, mn = px.max(1), px.min(1)
    sat = (mx - mn) / (mx + 1e-6)
    keep = px[(sat > 0.45) & (mx > 0.5)]
    if len(keep) < 50:
        return []
    q = (keep * 7.999).astype(int)                       # 8 levels per channel
    keys, counts = np.unique(q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2], return_counts=True)
    top = np.argsort(counts)[::-1][:n]
    out = []
    for t in top:
        c = keep[(q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2]) == keys[t]].mean(0)
        out.append(("#%02x%02x%02x" % tuple(int(v * 255) for v in c), round(float(counts[t] / len(keep)), 2)))
    return out


def conv(frames_src, fps):
    return round(frames_src * 30 / fps, 1), round(frames_src * 60 / fps, 1)


def contact_sheets(path, start, end, out_prefix, cols=8, rows=5, width=240):
    """numbered full-speed sheets for frames [start, end): the label is the clip's own frame number"""
    paths, per = [], cols * rows
    for k, a in enumerate(range(start, end, per)):
        b = min(end, a + per)
        out = f"{out_prefix}_{k + 1:02d}.jpg"
        vf = (f"drawtext=fontfile={FONT}:text='%{{n}}':x=8:y=8:fontsize=h/12:fontcolor=yellow:box=1:boxcolor=black@0.6,"
              f"trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS,scale={width}:-2,"
              f"tile={cols}x{rows}:padding=2:color=black")
        run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", vf, "-frames:v", "1", "-q:v", "4", out])
        paths.append(out)
    return paths


def keyframes(path, out_dir, frames, width=480, max_kb=150):
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(path))[0][:12]
    outs = []
    for f in frames:
        out = os.path.join(out_dir, f"{stem}_f{int(f):04d}.jpg")
        for q in (4, 6, 8, 11, 15):
            run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf",
                 f"select='eq(n,{int(f)})',scale={width}:-2", "-frames:v", "1", "-q:v", str(q), out])
            if os.path.getsize(out) <= max_kb * 1024:
                break
        outs.append(out)
    return outs


def analyze(path, out_dir, topic="unsorted", scene=0.3, sheets=True):
    os.makedirs(out_dir, exist_ok=True)
    info = probe(path)
    frames = read_small(path, info)
    info["frames"] = n = len(frames)
    fps = info["fps"]
    rows = per_frame(frames)
    sc = scene_scores(path, n)
    for r in rows:
        r["scene"] = round(float(sc[r["f"]]), 3)
    cuts, vetoed = find_cuts(rows, sc, scene)
    fl = flashes(rows, cuts)
    flash_frames = {f for e in fl for f in range(e["f"], e["f"] + e["len"])}
    # impact frames right at a cut (a black frame, then a white one, then the new shot) are an insert that belongs to
    # the cut, not shots of their own: the new shot starts on its first non-flash frame (08007bdc 161-162 -> 163)
    keep = []
    for c in cuts:
        if keep and c <= keep[-1]:
            continue                     # inside an insert already folded
        s = c
        while s in flash_frames and s + 1 < n:
            s += 1
        if s != c:
            vetoed.append({"f": c, "scene": round(float(sc[c]), 3), "cont": rows[c]["cont"],
                           "why": f"impact insert {c}-{s - 1} folded into the cut at {s}"})
        if s not in keep:
            keep.append(s)
    cuts = keep
    bounds = [0] + cuts + [n]
    shots = []
    for i in range(len(bounds) - 1):
        a, b = bounds[i], bounds[i + 1]
        runs = drawings(rows, a, b)
        lens = [m for _, m in runs]
        hist = {str(m): lens.count(m) for m in sorted(set(lens))}
        cam = [r for r in rows[a + 1:b] if r["f"] not in flash_frames and r["f"] - 1 not in flash_frames]
        pan = (round(sum(r["dx"] for r in cam), 1), round(sum(r["dy"] for r in cam), 1))
        moving = sum(1 for r in cam if abs(r["dx"]) + abs(r["dy"]) >= 0.5 or abs(r["zoom"]) >= 0.004
                     or abs(r["roll"]) >= 0.25)
        shots.append({"shot": i + 1, "start": a, "end": b - 1, "frames": b - a, "seconds": round((b - a) / fps, 2),
                      "drawings": len(runs), "hold_hist": hist,
                      "cadence": round((b - a) / max(1, len(runs)), 2),
                      "camera_px": {"dx": pan[0], "dy": pan[1], "frames_moving": moving, "of_width": SMALL_W,
                                    "zoom": round(float(np.prod([1 + r["zoom"] for r in cam])), 3),
                                    "roll_deg": round(sum(r["roll"] for r in cam), 1)},
                      "vfx_share": round(float(np.mean([r["vfx_share"] for r in rows[a:b]])), 3),
                      "montage": None, "runs": runs, "palette": palette(frames[a:b:max(1, (b - a) // 24)]),
                      "sheets": contact_sheets(path, a, b, os.path.join(out_dir, f"sheet_s{i + 1:02d}"))
                      if sheets else []})
    montages, k = [], 0
    while k < len(shots):
        j = k
        while j < len(shots) and shots[j]["frames"] <= MONTAGE_SHOT:
            j += 1
        if j - k >= MONTAGE_MIN:
            montages.append({"first": shots[k]["start"], "last": shots[j - 1]["end"], "shots": j - k})
            for s in shots[k:j]:
                s["montage"] = len(montages)
        k = max(j, k + 1)
    vetoed.sort(key=lambda x: x["f"])
    res = {"clip": os.path.basename(path), "info": info, "scene_thr": scene, "hold_eps": HOLD_EPS,
           "params": {k: globals()[k] for k in ("HOLD_EPS", "DIFF_FLOOR", "REL", "VFX_SAT", "VFX_VAL", "CUT_SCENE_LO",
                                                "CUT_CHANGE", "CUT_CONT", "CONT_LOOK", "CONT_BACK", "FLAT", "CUT_JUMP", "CUT_CONT_JUMP", "OTSU_SEP", "FLASH_JUMP", "BRIGHT_MIN", "DARK_MAX", "COLOUR_JUMP",
                                                "FLASH_BACK", "MONTAGE_MIN", "MONTAGE_SHOT")},
           "cuts": cuts, "vetoed_cuts": vetoed, "shots": shots, "montages": montages, "flashes": fl, "rows": rows}
    with open(os.path.join(out_dir, "analysis.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    with open(os.path.join(out_dir, "note_skeleton.md"), "w") as fh:
        fh.write(note_skeleton(res, topic))
    return res


def note_skeleton(res, topic):
    i, fps = res["info"], res["info"]["fps"]
    L = [f"# {res['clip']}", "",
         f"`reference/notes/{topic}/` · source fps {i['fps_str']} ({fps:.3f}) · {i['frames']} frames · "
         f"{i['duration']:.2f} s · {i['width']}×{i['height']}", "",
         "Measured by `toolkit/ref/clip_breakdown.py` (timing only, U26). Poses below are blocked by eye from the "
         "numbered sheets.", "",
         "## Shots", "",
         "| Shot | Frames | s | Drawings | Cadence (frames/drawing) | Holds (length: count) | Camera (px of 192 wide, zoom, roll) | Montage |",
         "|---|---|---|---|---|---|---|---|"]
    for s in res["shots"]:
        c = s["camera_px"]
        L.append(f"| {s['shot']} | {s['start']}–{s['end']} | {s['seconds']} | {s['drawings']} | {s['cadence']} | "
                 f"{', '.join(f'{k}: {v}' for k, v in s['hold_hist'].items())} | "
                 f"{c['dx']:+.0f}, {c['dy']:+.0f}, ×{c.get('zoom', 1):.2f}, {c.get('roll_deg', 0):+.0f}° over "
                 f"{c['frames_moving']} f | {s.get('montage') or ''} |")
    if res.get("vetoed_cuts"):
        L += ["", "Scene-score cuts the tool overruled: " +
              ", ".join(f"{v['f']} ({v['why'].split(',')[0].split(' (')[0]})" for v in res["vetoed_cuts"])]
    L += ["", "## Flash / impact frames", ""]
    if res["flashes"]:
        L += ["| Frames | Kind | Luma | Before | 30 fps | 60 fps |", "|---|---|---|---|---|---|"]
        for fl in res["flashes"]:
            a, b = conv(fl["f"], fps)
            n = fl.get("len", 1)
            fr = f"{fl['f']}" if n == 1 else f"{fl['f']}–{fl['f'] + n - 1}"
            L.append(f"| {fr} | {fl.get('kind', '')} | {fl['luma']} | {fl.get('before', '—')} | {a} | {b} |")
    else:
        L.append("None above the threshold.")
    L += ["", "## Beat table (by eye, from the sheets)", "",
          "| Phase | Frames @source | Length @source | @30 fps | @60 fps | Notes |", "|---|---|---|---|---|---|",
          "| | | | | | |", "",
          "## Key poses in R6 terms (blocked by eye)", "", "TODO", "",
          "## What it teaches", "", "TODO", "",
          "## Conflicts with the user's rules (U > R > P)", "", "TODO", "",
          "## VFX", "", "Palette hints per shot (saturated, bright pixels): " +
          "; ".join(f"shot {s['shot']}: " + ", ".join(f"{h} {p}" for h, p in s["palette"]) for s in res["shots"] if s["palette"]),
          "", "TODO: each effect's shape, colours, layers and timing against the motion beats.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("analyze", "keyframes"):
        print(__doc__)
        sys.exit(1)
    if a[0] == "analyze":
        topic = a[a.index("--topic") + 1] if "--topic" in a else "unsorted"
        thr = float(a[a.index("--scene") + 1]) if "--scene" in a else 0.3
        r = analyze(a[1], a[2], topic, thr)
        print(json.dumps({"info": r["info"], "shots": [{k: v for k, v in s.items() if k not in ("runs", "sheets")}
                                                        for s in r["shots"]], "flashes": r["flashes"]}, indent=1))
    else:
        print("\n".join(keyframes(a[1], a[2], [int(x) for x in a[3:]])))
