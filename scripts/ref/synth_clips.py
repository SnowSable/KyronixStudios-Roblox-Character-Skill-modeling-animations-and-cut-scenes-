"""Synthetic 2D/anime-style test clips with KNOWN timing ground truth, for clip_breakdown.py.

Each case renders frames with numpy + PIL and encodes them with ffmpeg (320x180, 24000/1001 fps, yuv420p H.264, crf 10).

    build(name, out_dir) -> (clip_path, truth)
    build_all(out_dir)   -> {name: (clip_path, truth)}
    NAMES                -> case names

truth keys (all frame numbers are 0-based video frames; ranges are inclusive):
    cuts        shot-start frames (excluding 0)
    not_cuts    frames that must NOT start a shot
    holds       (first, last) runs that are one drawing
    new         frames that must start a new drawing (vs the previous frame)
    flashes     (frame, kind) with kind in bright | dark | colour   (one entry per flash frame)
    flash_events (first, last, kind): flash frames that belong together as ONE event
    not_flashes frames that must not be called flashes
    montages    (first, last) ranges of >=3 consecutive very short shots
    fps, frames

CLI:  python synth_clips.py OUT_DIR   builds everything, prints truth + ffmpeg scene scores at the truth frames.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 320, 180
FPS_STR = "24000/1001"
FPS = 24000 / 1001
SS = 2                      # supersampling factor for rendering (anti-aliased outlines)
CW, CH = 440, 340           # world canvas (1x units), big enough for a 25 deg roll + pan without empty corners
SEED = 1234

NAMES = ["zoom_2s", "roll_2s", "zoom_fast_2s", "roll_fast_2s", "vfx_hold", "flash_in_shot", "dark_cuts", "colour_flash",
         "big_pan_cut", "montage", "clean_2s_3s", "impact_insert", "pan_3s", "long_flash", "fast_character", "eased_1s",
         "black_card", "silhouette_impact", "whiteout_cut", "dark_inserts"]


# ---------------------------------------------------------------- drawing helpers

def background(seed, size=(CW, CH), palette=None):
    """detailed, non-periodic painted background (1x units -> returned at SS x)"""
    rng = np.random.default_rng(seed)
    w, h = size[0] * SS, size[1] * SS
    if palette is None:
        base = rng.integers(90, 170, 3)
        palette = [np.clip(base + rng.integers(-60, 60, 3), 0, 255) for _ in range(8)]
    img = Image.new("RGB", (w, h), tuple(int(c) for c in palette[0]))
    d = ImageDraw.Draw(img)
    # sky/ground gradient
    g = np.linspace(0, 1, h)[:, None, None]
    arr = np.asarray(img, np.float32) * (0.8 + 0.4 * g)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for _ in range(140):                                   # buildings / rocks / props
        c = tuple(int(x) for x in palette[rng.integers(len(palette))])
        x0, y0 = rng.integers(0, w), rng.integers(0, h)
        sw, sh = rng.integers(8, 90) * SS // 2, rng.integers(8, 90) * SS // 2
        kind = rng.integers(3)
        if kind == 0:
            d.rectangle([x0, y0, x0 + sw, y0 + sh], fill=c, outline=tuple(max(0, v - 50) for v in c), width=SS)
        elif kind == 1:
            d.ellipse([x0, y0, x0 + sw, y0 + sh], fill=c, outline=tuple(max(0, v - 50) for v in c), width=SS)
        else:
            d.line([x0, y0, x0 + rng.integers(-120, 120) * SS, y0 + rng.integers(-60, 60) * SS],
                   fill=c, width=int(rng.integers(1, 4)) * SS)
    arr = np.asarray(img, np.float32)
    noise = rng.normal(0, 10, (h // 4, w // 4, 1)).astype(np.float32)        # painted grain, low frequency
    noise = np.asarray(Image.fromarray(noise[..., 0]).resize((w, h), Image.BICUBIC))[..., None]
    arr = arr + noise
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def draw_character(img, cx, cy, pose, scale=1.0, colours=None, seed=0):
    """a cel-shaded 'character': torso, head, 2 arms, 2 legs, a weapon - black outlines. pose = int, every pose
    is a clearly different drawing. Occupies ~110x120 px (1x) ~ 20% of a 320x180 frame. Draws in place (SS units)."""
    rng = np.random.default_rng(10007 * seed + 7919 * pose + 1)
    d = ImageDraw.Draw(img)
    s = SS * scale
    cx, cy = cx * SS, cy * SS
    col = colours or {"skin": (240, 200, 170), "shirt": (60, 90, 200), "pants": (40, 40, 60),
                      "hair": (230, 60, 40), "steel": (210, 220, 235)}
    ol = (15, 10, 20)
    lean = rng.uniform(-14, 14) * s
    bob = rng.uniform(-8, 8) * s

    def limb(x0, y0, ang, ln, wd, c):
        x1, y1 = x0 + np.cos(ang) * ln, y0 + np.sin(ang) * ln
        d.line([x0, y0, x1, y1], fill=ol, width=int(wd + 4 * SS))
        d.line([x0, y0, x1, y1], fill=c, width=int(wd))
        r = wd / 2 + 2 * SS
        d.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=c, outline=ol, width=2 * SS)
        return x1, y1

    tx, ty = cx + lean, cy + bob                       # torso centre
    hip = (tx - lean * 0.5, ty + 22 * s)
    for side in (-1, 1):                                # legs
        a = np.pi / 2 + side * rng.uniform(0.1, 0.9)
        limb(hip[0] + side * 8 * s, hip[1], a, 38 * s, 12 * s, col["pants"])
    d.ellipse([tx - 20 * s, ty - 28 * s, tx + 20 * s, ty + 28 * s], fill=col["shirt"], outline=ol, width=3 * SS)
    d.polygon([(tx - 14 * s, ty - 10 * s), (tx + 14 * s, ty - 10 * s), (tx, ty + 20 * s)],
              fill=tuple(max(0, c - 40) for c in col["shirt"]))
    hx, hy = tx + rng.uniform(-8, 8) * s, ty - 44 * s
    d.ellipse([hx - 15 * s, hy - 15 * s, hx + 15 * s, hy + 15 * s], fill=col["skin"], outline=ol, width=3 * SS)
    d.chord([hx - 17 * s, hy - 19 * s, hx + 17 * s, hy + 8 * s], 180, 360, fill=col["hair"], outline=ol, width=2 * SS)
    ex = hx + rng.uniform(-6, 6) * s
    d.ellipse([ex - 3 * s, hy - 2 * s, ex + 3 * s, hy + 5 * s], fill=ol)
    hands = []
    for side in (-1, 1):                                # arms
        a = (np.pi if side < 0 else 0.0) + rng.uniform(-1.3, 1.3)
        hands.append(limb(tx + side * 16 * s, ty - 18 * s, a, 40 * s, 10 * s, col["shirt"]))
    hxx, hyy = hands[int(rng.integers(2))]              # weapon from one hand
    a = rng.uniform(0, 2 * np.pi)
    d.line([hxx, hyy, hxx + np.cos(a) * 50 * s, hyy + np.sin(a) * 50 * s], fill=ol, width=int(8 * SS))
    d.line([hxx, hyy, hxx + np.cos(a) * 48 * s, hyy + np.sin(a) * 48 * s], fill=col["steel"], width=int(4 * SS))
    return img


def camera(world, scale=1.0, angle_deg=0.0, tx=0.0, ty=0.0):
    """view of the SS-resolution world image: zoom `scale` about the canvas centre, roll `angle_deg`, pan (tx, ty)
    in 1x px (positive = camera moves right/down, content moves left/up). Returns a W x H uint8 RGB array."""
    wc, hc = world.size[0] / 2, world.size[1] / 2
    ow, oh = W * SS, H * SS
    a = np.deg2rad(angle_deg)
    ca, sa = np.cos(a), np.sin(a)
    k = 1.0 / scale
    # input = Cw + t + k * R(a) @ (out - Co)
    A, B = k * ca, -k * sa
    D, E = k * sa, k * ca
    C = wc + tx * SS - (A * ow / 2 + B * oh / 2)
    F = hc + ty * SS - (D * ow / 2 + E * oh / 2)
    v = world.transform((ow, oh), Image.AFFINE, (A, B, C, D, E, F), resample=Image.BICUBIC)
    return np.asarray(v.resize((W, H), Image.LANCZOS))


def luma(f):
    return float((np.asarray(f, np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)).mean())


def encode(frames, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", FPS_STR, "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "10",
                          "-tune", "animation", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path],
                         stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.ascontiguousarray(f, np.uint8).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for {path}")
    return path


def cadence_truth(starts, n, events=()):
    """drawing starts -> holds (first,last) and 'new' frames, skipping anything touching an event frame"""
    ev = set(events)
    bounds = list(starts) + [n]
    holds, new = [], []
    for a, b in zip(bounds[:-1], bounds[1:]):
        if b - a >= 2 and not any(f in ev for f in range(a, b)):
            holds.append((a, b - 1))
        if a > 0 and a not in ev and (a - 1) not in ev:
            new.append(a)
    return holds, new


def world_with_char(bg, pose, cx=CW / 2, cy=CH / 2 + 10, **kw):
    w = bg.copy()
    draw_character(w, cx, cy, pose, **kw)
    return w


# ---------------------------------------------------------------- cases

def case_zoom_2s(z_end=1.25):
    n = 48
    bg = background(SEED + 1)
    frames, starts = [], list(range(0, n, 2))
    for i in range(n):
        world = world_with_char(bg, i // 2)
        frames.append(camera(world, scale=z_end ** (i / (n - 1))))
    holds, new = cadence_truth(starts, n)
    return frames, {"cuts": [], "not_cuts": list(range(1, n)), "holds": holds, "new": new, "flashes": [],
                    "not_flashes": list(range(n)), "montages": []}


def case_roll_2s(deg=8.0, pan=(12.0, 5.0)):
    n = 48
    bg = background(SEED + 2)
    frames, starts = [], list(range(0, n, 2))
    for i in range(n):
        t = i / (n - 1)
        world = world_with_char(bg, i // 2, seed=1)
        frames.append(camera(world, angle_deg=deg * t, tx=pan[0] * t, ty=pan[1] * t))
    holds, new = cadence_truth(starts, n)
    return frames, {"cuts": [], "not_cuts": list(range(1, n)), "holds": holds, "new": new, "flashes": [],
                    "not_flashes": list(range(n)), "montages": []}


def fire_layer(rng, shape=(H, W)):
    """boiling saturated fire/particle layer in the lower-right third: returns (rgb float, alpha 0..1)"""
    from scipy.ndimage import gaussian_filter
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w]
    # flame-shaped envelope rising from the bottom right, overlapping the character's side
    env = np.clip(1.0 - (((xx - 235) / 95.0) ** 2 + ((yy - 190) / 105.0) ** 2), 0, 1)
    f = gaussian_filter(rng.normal(0, 1, (h, w)), 3.0)
    f = f / f.std()
    heat = env * 1.6 + 0.55 * f - 0.55
    sparks = (rng.random((h, w)) > 0.9985).astype(np.float32)
    sparks = gaussian_filter(sparks, 1.2) * 25 * (env > 0.05)
    a = np.clip(heat * 3.0, 0, 1)
    a = np.maximum(a, np.clip(sparks, 0, 1))
    tcol = np.clip(heat, 0, 1)[..., None]
    rgb = (1 - tcol) * np.array([230, 40, 10], np.float32) + tcol * np.array([255, 170, 20], np.float32)
    return rgb, a[..., None]


def case_vfx_hold():
    n = 48
    rng = np.random.default_rng(SEED + 3)
    bg = background(SEED + 3)
    starts = list(range(0, n, 3))
    frames, cover = [], []
    for i in range(n):
        base = camera(world_with_char(bg, i // 3, seed=2)).astype(np.float32)
        rgb, a = fire_layer(rng)
        cover.append(float((a > 0.5).mean()))
        frames.append(np.clip(base * (1 - a) + rgb * a, 0, 255))
    holds, new = cadence_truth(starts, n)
    return frames, {"cuts": [], "not_cuts": list(range(1, n)), "holds": holds, "new": new, "flashes": [],
                    "not_flashes": list(range(n)), "montages": [],
                    "vfx_cover": round(float(np.mean(cover)), 3)}


def case_flash_in_shot():
    n = 72
    bg = background(SEED + 4)
    under = []
    for i in range(n):                                # gentle move: character drifts right, drawn on 2s
        p = i // 2
        under.append(camera(world_with_char(bg, p, cx=CW / 2 - 40 + 2.5 * p, seed=3)).astype(np.float32))
    frames = [u.copy() for u in under]
    WHITE, WHITISH, BEAM, BLACK = 12, (26, 27), (40, 41, 42, 43), 58
    frames[WHITE] = np.full_like(under[WHITE], 255.0)
    frames[WHITISH[0]] = under[WHITISH[0]] * 0.12 + 245 * 0.88
    frames[WHITISH[1]] = under[WHITISH[1]] * 0.25 + 235 * 0.75
    yy = np.arange(H, dtype=np.float32)[:, None, None]
    for k, f in enumerate(BEAM):                      # full-width saturated magenta beam, swelling then fading
        half = (22, 30, 30, 24)[k]
        a = np.clip(1.25 - np.abs(yy - 92) / half, 0, 1) * (0.97, 1.0, 1.0, 0.9)[k]
        frames[f] = under[f] * (1 - a) + np.array([255, 20, 230], np.float32) * a
    frames[BLACK] = under[BLACK] * 0.05
    events = [WHITE, *WHITISH, *BEAM, BLACK]
    holds, new = cadence_truth(list(range(0, n, 2)), n, events)
    flashes = [(WHITE, "bright"), (WHITISH[0], "bright"), (WHITISH[1], "bright"),
               *[(f, "colour") for f in BEAM], (BLACK, "dark")]
    not_cuts = list(range(1, n))
    lum = {f: round(luma(frames[f]), 1) for f in sorted(set(events) | {11, 13, 25, 28, 39, 44, 57, 59})}
    return frames, {"cuts": [], "not_cuts": not_cuts, "holds": holds, "new": new, "flashes": flashes,
                    "flash_events": [(WHITE, WHITE, "bright"), (WHITISH[0], WHITISH[1], "bright"),
                                     (BEAM[0], BEAM[-1], "colour"), (BLACK, BLACK, "dark")],
                    "not_flashes": [f for f in range(n) if f not in events and not (f - 1 in events)],
                    "montages": [], "luma_rgb": lum}


def case_long_flash():
    """verifier cases (2026-10-07): a 4-frame pure-white flash and a 3-frame black-out inside one shot (3865 has a
    real white-out at 102-107); both must stay one shot and be flash events, not cuts"""
    n = 60
    bg = background(SEED + 9)
    under = [camera(world_with_char(bg, i // 2, cx=CW / 2 - 30 + 2.0 * (i // 2), seed=5)).astype(np.float32)
             for i in range(n)]
    frames = [u.copy() for u in under]
    WHITE, BLACK = (16, 17, 18, 19), (38, 39, 40)
    for f in WHITE:
        frames[f] = np.full_like(under[f], 255.0)
    for f in BLACK:
        frames[f] = np.full_like(under[f], 4.0)
    events = [*WHITE, *BLACK]
    holds, new = cadence_truth(list(range(0, n, 2)), n, events)
    return frames, {"cuts": [], "not_cuts": list(range(1, n)), "holds": holds, "new": new,
                    "flashes": [(f, "bright") for f in WHITE] + [(f, "dark") for f in BLACK],
                    "flash_events": [(WHITE[0], WHITE[-1], "bright"), (BLACK[0], BLACK[-1], "dark")], "montages": []}


def case_fast_character():
    """verifier case: a big character crossing a static background fast (~6 px/frame at 192 wide, 1.8x size), drawn on 1s;
    phase correlation locks onto the character, which must not read as a reframing cut"""
    n = 30
    bg = background(SEED + 10)
    frames = [camera(world_with_char(bg, i, cx=75 + 10.0 * i, scale=1.8, seed=6)).astype(np.float32)
              for i in range(n)]
    return frames, {"cuts": [], "not_cuts": list(range(1, n)), "new": list(range(1, n)), "flashes": [],
                    "montages": []}


def case_eased_1s():
    """verifier case: everything on 1s, a slow phase (the character cel slides ~0.7 px per frame at 192 wide) next to
    a fast one (~8 px per frame). The slow frames score low but are NOT holds: a long run of low scores is easing,
    not a drawing held on 2s/3s. (A slide under ~0.5 px per frame reads as frozen by DIFF_FLOOR, the floor measured
    on 08007bdc; that limit is kept.)"""
    n = 36
    bg = background(SEED + 11)
    xs = [100 + 1.2 * i for i in range(18)] + [100 + 1.2 * 17 + 13.0 * (k + 1) for k in range(18)]
    frames = [camera(world_with_char(bg, 3, cx=x, seed=7)).astype(np.float32) for x in xs]
    return frames, {"cuts": [], "not_cuts": list(range(1, n)), "new": list(range(1, n)), "flashes": [],
                    "montages": []}


def _two_shots(n_a=20, n_b=20, seed_a=12, seed_b=13):
    bga, bgb = background(SEED + seed_a), background(SEED + seed_b)
    A = [camera(world_with_char(bga, i // 2, cx=CW / 2 - 30, seed=8)).astype(np.float32) for i in range(n_a)]
    B = [camera(world_with_char(bgb, 40 + i // 2, cx=CW / 2 + 40, scale=1.3, seed=9)).astype(np.float32)
         for i in range(n_b)]
    return A, B


def case_black_card():
    """second verifier: shot A, a 12-frame cut to black, shot B. A card longer than any flash: cuts at both ends,
    no flash events (79c1a30 got this right, fee6959 lost it)"""
    A, B = _two_shots()
    card = [np.full_like(A[0], 3.0) for _ in range(12)]
    frames = A + card + B
    holds, new = cadence_truth(list(range(0, 20, 2)) + [20] + list(range(32, 52, 2)), len(frames))
    return frames, {"cuts": [20, 32], "holds": holds, "new": new, "flashes": [], "montages": []}


def case_silhouette_impact():
    """second verifier: a 3-frame silhouette impact (white field, black figure) inside one shot; the shot goes on
    after it. No cut; one bright flash event 14-16 (dc6d4a63 1273-1276 is this kind of insert)"""
    n = 40
    bg = background(SEED + 14)
    under = [camera(world_with_char(bg, i // 2, cx=CW / 2 - 20 + 1.5 * (i // 2), seed=10)).astype(np.float32)
             for i in range(n)]
    frames = [u.copy() for u in under]
    for f in (14, 15, 16):
        w = Image.new("RGB", (CW * SS, CH * SS), (250, 250, 245))
        draw_character(w, CW / 2 - 10, CH / 2 + 10, 77 + f, scale=1.5,
                       colours={k: (10, 10, 12) for k in ("skin", "shirt", "pants", "hair", "steel")}, seed=11)
        frames[f] = camera(w).astype(np.float32)
    events = [14, 15, 16]
    holds, new = cadence_truth(list(range(0, n, 2)), n, events)
    return frames, {"cuts": [], "not_cuts": list(range(1, n)), "holds": holds, "new": new,
                    "flashes": [(f, "bright") for f in events], "montages": []}


def case_whiteout_cut():
    """second verifier: shot A, a 6-frame pure white-out, then a real cut to shot B. One cut, at B's first frame;
    the white-out is a bright flash folded into that cut"""
    A, B = _two_shots()
    frames = A + [np.full_like(A[0], 255.0) for _ in range(6)] + B
    holds, new = cadence_truth(list(range(0, 20, 2)) + list(range(26, 46, 2)), len(frames), list(range(20, 26)))
    return frames, {"cuts": [26], "holds": holds, "new": new, "flashes": [(f, "bright") for f in range(20, 26)],
                    "montages": []}


def case_dark_inserts():
    """second verifier: shot A (bright), three different 2-frame inserts at a darker but not extreme luma (~60-80), back to
    A. They are a montage of real cuts, not dark flashes"""
    bg = background(SEED + 15, palette=[(235, 230, 215), (220, 225, 235), (245, 240, 230)])
    A = [camera(world_with_char(bg, i // 2, seed=12)).astype(np.float32) for i in range(30)]
    ins = []
    pals = [[(150, 60, 40), (90, 40, 30), (200, 120, 60)], [(40, 90, 150), (20, 50, 90), (90, 160, 210)],
            [(60, 140, 60), (30, 80, 40), (150, 200, 90)]]
    for k in range(3):                   # three clearly different compositions, darker than A but not extreme (luma ~60-80)
        w = background(SEED + 40 + k, palette=[np.array(c) for c in pals[k]])
        im = camera(world_with_char(w, 60 + k, cx=CW / 2 + 70 * (k - 1), seed=13 + k, scale=(1.6, 0.8, 1.2)[k]))
        ins += [im.astype(np.float32) * 0.8] * 2
    frames = A[:12] + ins + A[12:24]
    starts = list(range(0, 12, 2)) + [12, 14, 16] + list(range(18, 30, 2))
    holds, new = cadence_truth(starts, len(frames))
    return frames, {"cuts": [12, 14, 16, 18], "holds": holds, "new": new, "flashes": [], "montages": [(12, 17)]}


def dark_shot(kind, i, rng_seed):
    """dark blue-grey compositions (luma ~25-40), a held cel per shot (only film grain changes)"""
    rng = np.random.default_rng(rng_seed)
    base = np.array([24, 31, 42], np.float32)
    yy, xx = np.mgrid[0:H * SS, 0:W * SS].astype(np.float32) / SS
    img = Image.fromarray(np.clip(base + 4 * (yy / H)[..., None], 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    lite, dim, ol = (40, 48, 60), (16, 21, 30), (10, 13, 19)
    j = rng.uniform(-3, 3) * SS
    if kind == 0:     # big moon-ish disc left + low hills
        d.ellipse([20 * SS + j, 20 * SS, 140 * SS + j, 140 * SS], fill=lite, outline=ol, width=3 * SS)
        d.polygon([(0, 180 * SS), (0, 140 * SS), (120 * SS, 120 * SS + j), (320 * SS, 150 * SS), (320 * SS, 180 * SS)],
                  fill=dim)
        d.rectangle([220 * SS, 60 * SS + j, 245 * SS, 150 * SS + j], fill=dim, outline=ol, width=2 * SS)
    elif kind == 1:   # vertical pillars right, figure silhouette centre-left
        for k in range(4):
            x0 = (170 + 38 * k) * SS
            d.rectangle([x0, 0, x0 + 22 * SS, 180 * SS], fill=lite if k % 2 else dim, outline=ol, width=2 * SS)
        d.ellipse([70 * SS + j, 40 * SS, 100 * SS + j, 70 * SS], fill=dim, outline=ol, width=2 * SS)
        d.rectangle([66 * SS + j, 70 * SS, 104 * SS + j, 150 * SS], fill=dim, outline=ol, width=2 * SS)
    else:             # diagonal horizon, light top-right wedge, crate cluster bottom-left
        d.polygon([(120 * SS, 0), (320 * SS, 0), (320 * SS, 110 * SS + j)], fill=lite)
        d.line([(0, 170 * SS), (320 * SS, 30 * SS + j)], fill=ol, width=4 * SS)
        for k in range(3):
            d.rectangle([(15 + 35 * k) * SS, (110 - 18 * k) * SS + j, (45 + 35 * k) * SS, 165 * SS + j],
                        fill=dim, outline=lite, width=2 * SS)
    img = img.filter(ImageFilter.GaussianBlur(0.6 * SS))
    a = np.asarray(img.resize((W, H), Image.LANCZOS)).astype(np.float32)
    a += np.random.default_rng(rng_seed + i).normal(0, 0.8, a.shape)      # a little film grain
    return a


def case_dark_cuts():
    n_shot, frames = 20, []
    for s in range(3):
        for i in range(n_shot):
            frames.append(dark_shot(s, i, 500 + 10 * s))
    n = len(frames)
    return frames, {"cuts": [20, 40], "not_cuts": [f for f in range(1, n) if f not in (20, 40)],
                    "holds": [(0, 19), (20, 39), (40, 59)], "new": [20, 40], "flashes": [],
                    "not_flashes": list(range(n)), "montages": [],
                    "luma_rgb": [round(luma(frames[f]), 1) for f in (0, 19, 20, 39, 40, 59)]}


def tint_cyan(f, amt=0.9):
    """keep BT.601 luma, push chroma to cyan"""
    f = np.asarray(f, np.float32)
    y = f @ np.array([0.299, 0.587, 0.114], np.float32)
    cb = -0.168736 * f[..., 0] - 0.331264 * f[..., 1] + 0.5 * f[..., 2]
    cr = 0.5 * f[..., 0] - 0.418688 * f[..., 1] - 0.081312 * f[..., 2]
    cb = (1 - amt) * cb + amt * 55.0
    cr = (1 - amt) * cr + amt * -60.0
    r = y + 1.402 * cr
    g = y - 0.344136 * cb - 0.714136 * cr
    b = y + 1.772 * cb
    return np.clip(np.stack([r, g, b], -1), 0, 255)


def case_colour_flash():
    n = 48
    bg = background(SEED + 6)
    frames = [camera(world_with_char(bg, i // 2, seed=4)).astype(np.float32) for i in range(n)]
    ev = (20, 21)
    for f in ev:
        frames[f] = tint_cyan(frames[f])
    holds, new = cadence_truth(list(range(0, n, 2)), n, ev)
    return frames, {"cuts": [], "not_cuts": list(range(1, n)), "holds": holds, "new": new,
                    "flashes": [(20, "colour"), (21, "colour")], "flash_events": [(20, 21, "colour")],
                    "not_flashes": [f for f in range(n) if f not in ev and f != 22], "montages": [],
                    "luma_rgb": {f: round(luma(frames[f]), 1) for f in range(18, 24)}}


def case_big_pan_cut(jump=84.0, char_scale=0.75):
    """shot A: held cel panned fast (8 px/frame) for 24 frames; the character slides in from the right. Shot B: the
    same background seen from a camera shifted a further 84 px (= 50.4 px of the
    192-wide analysis frame, so a shift-compensated crop of a 108-high frame keeps ~2 rows -> the old NaN), but with
    the first character gone and a different, larger character (other colours) standing further right, plus a
    warmer grade - a hard cut. (Putting B's character on A's spot makes phase correlation lock onto the two
    characters at ~-44 px instead of the set's -50.) Shot B is static for 24 frames."""
    n_a, n_b, step = 24, 24, 8.0
    bw = CW + 420
    bgw = background(SEED + 7, size=(bw, CH))
    worldA = bgw.copy()
    draw_character(worldA, bw / 2, CH / 2 + 10, 0, seed=5, scale=char_scale)
    frames = []
    x0 = -60.0 - step * (n_a - 1)
    for i in range(n_a):
        frames.append(camera(worldA, tx=x0 + step * i))
    worldB = bgw.copy()
    tB = x0 + step * (n_a - 1) + jump
    draw_character(worldB, bw / 2 + 100, CH / 2 + 10, 7, seed=6,
                   colours={"skin": (200, 150, 120), "shirt": (200, 60, 50), "pants": (230, 220, 200),
                            "hair": (30, 30, 40), "steel": (240, 200, 90)})
    for i in range(n_b):
        f = camera(worldB, tx=tB).astype(np.float32) * np.array([1.08, 0.97, 0.85], np.float32) + 6
        frames.append(np.clip(f, 0, 255))
    n = len(frames)
    return frames, {"cuts": [n_a], "not_cuts": [f for f in range(1, n) if f != n_a],
                    "holds": [(0, n_a - 1), (n_a, n - 1)], "new": [n_a], "flashes": [],
                    "not_flashes": list(range(n)), "montages": [],
                    "expected_shift_192": round(-jump * 192 / W, 1), "pan_px_per_frame_192": round(-step * 192 / W, 2)}


def case_montage():
    frames, cuts, starts = [], [], []
    bg0 = background(SEED + 8)
    for i in range(12):
        if i % 2 == 0:
            starts.append(len(frames))
        frames.append(camera(world_with_char(bg0, i // 2, seed=7)))
    for k in range(5):
        cuts.append(len(frames))
        starts.append(len(frames))
        rng = np.random.default_rng(900 + k)
        bgk = background(SEED + 20 + k)
        col = {"skin": tuple(int(x) for x in rng.integers(120, 255, 3)), "shirt": tuple(int(x) for x in rng.integers(0, 255, 3)),
               "pants": tuple(int(x) for x in rng.integers(0, 200, 3)), "hair": tuple(int(x) for x in rng.integers(0, 255, 3)),
               "steel": (220, 220, 230)}
        img = camera(world_with_char(bgk, 50 + k, cx=CW / 2 + rng.uniform(-60, 60), seed=8 + k, colours=col,
                                     scale=rng.uniform(0.8, 1.4)))
        frames += [img, img]
    cuts.append(len(frames))
    bg1 = background(SEED + 30)
    for i in range(12):
        if i % 2 == 0:
            starts.append(len(frames))
        frames.append(camera(world_with_char(bg1, 100 + i // 2, seed=20)))
    n = len(frames)
    holds, new = cadence_truth(starts, n)
    return frames, {"cuts": cuts, "not_cuts": [f for f in range(1, n) if f not in cuts], "holds": holds,
                    "new": new, "flashes": [], "not_flashes": list(range(n)), "montages": [(cuts[0], cuts[-1] - 1)]}


def case_clean_2s_3s():
    bg = background(SEED + 9)
    frames, starts = [], []
    for i in range(24):                                   # on 2s
        if i % 2 == 0:
            starts.append(i)
        frames.append(camera(world_with_char(bg, i // 2, seed=9)))
    for i in range(24):                                   # on 3s
        if i % 3 == 0:
            starts.append(24 + i)
        frames.append(camera(world_with_char(bg, 100 + i // 3, seed=9)))
    n = len(frames)
    holds, new = cadence_truth(starts, n)
    return frames, {"cuts": [], "not_cuts": list(range(1, n)), "holds": holds, "new": new, "flashes": [],
                    "not_flashes": list(range(n)), "montages": []}



def case_impact_insert():
    """shot A (20 f, on 2s) -> 1 near-black impact frame -> 1 near-white frame -> shot B (20 f, other set/character,
    on 2s). The black+white pair is an insert belonging to the cut at shot B's first frame, not a shot of its own
    (mirrors a real clip: 161 dark / 162 bright / 163 new shot)."""
    bgA, bgB = background(SEED + 40), background(SEED + 41)
    frames, starts = [], []
    for i in range(20):
        if i % 2 == 0:
            starts.append(i)
        frames.append(camera(world_with_char(bgA, i // 2, seed=30)).astype(np.float32))
    blk, wht = len(frames), len(frames) + 1
    frames.append(frames[-1] * 0.04 + 2)                     # near-black impact frame (silhouette barely visible)
    frames.append(frames[-2] * 0.08 + 238)                   # near-white frame
    cut = len(frames)
    colB = {"skin": (190, 140, 110), "shirt": (40, 160, 90), "pants": (90, 60, 40), "hair": (250, 230, 90),
            "steel": (200, 200, 210)}
    for i in range(20):
        if i % 2 == 0:
            starts.append(cut + i)
        frames.append(camera(world_with_char(bgB, 200 + i // 2, cx=CW / 2 + 60, seed=31, colours=colB,
                                             scale=1.3)).astype(np.float32))
    n = len(frames)
    holds, new = cadence_truth(starts, n, (blk, wht))
    return frames, {"cuts": [cut], "not_cuts": [f for f in range(1, n) if f != cut], "holds": holds,
                    "new": [f for f in new if f != cut] + [cut], "flashes": [(blk, "dark"), (wht, "bright")],
                    "flash_events": [(blk, wht, "dark+bright")],
                    "not_flashes": [f for f in range(n) if f not in (blk, wht, cut)], "montages": [],
                    "luma_rgb": {f: round(luma(frames[f]), 1) for f in range(blk - 1, cut + 1)}}


def case_pan_3s():
    """character on 3s while the camera pans steadily (5 px/frame at 320 = 3 px/frame at 192 wide) and zooms
    1.0 -> 1.15 over the clip; held frames differ only by the camera move."""
    n, step = 48, 5.0
    bw = CW + 300
    bg = background(SEED + 42, size=(bw, CH))
    starts = list(range(0, n, 3))
    frames = []
    for i in range(n):
        world = bg.copy()
        draw_character(world, bw / 2, CH / 2 + 10, 300 + i // 3, seed=32)
        frames.append(camera(world, scale=1.15 ** (i / (n - 1)), tx=-step * (n - 1) / 2 + step * i))
    holds, new = cadence_truth(starts, n)
    return frames, {"cuts": [], "not_cuts": list(range(1, n)), "holds": holds, "new": new, "flashes": [],
                    "not_flashes": list(range(n)), "montages": [], "pan_px_per_frame_192": round(-step * 192 / W, 2)}

CASES = {"zoom_2s": case_zoom_2s, "roll_2s": case_roll_2s,
         # the spec'd rates (1.25x / 8 deg over 2 s) leave held frames < 1 px apart at 192 px, which the old
         # x/y-only scorer already passes; these faster moves (2x zoom, 25 deg roll over 2 s) do break it
         "zoom_fast_2s": lambda: case_zoom_2s(2.0), "roll_fast_2s": lambda: case_roll_2s(25.0, (20.0, 8.0)), "vfx_hold": case_vfx_hold,
         "flash_in_shot": case_flash_in_shot, "dark_cuts": case_dark_cuts, "colour_flash": case_colour_flash,
         "big_pan_cut": case_big_pan_cut, "montage": case_montage, "clean_2s_3s": case_clean_2s_3s,
         "impact_insert": case_impact_insert, "pan_3s": case_pan_3s, "long_flash": case_long_flash,
         "fast_character": case_fast_character, "eased_1s": case_eased_1s, "black_card": case_black_card,
         "silhouette_impact": case_silhouette_impact, "whiteout_cut": case_whiteout_cut, "dark_inserts": case_dark_inserts}


def build(name, out_dir):
    frames, truth = CASES[name]()
    path = encode(frames, os.path.join(out_dir, f"{name}.mp4"))
    truth = {"fps": FPS, "frames": len(frames), **truth}
    return path, truth


# ---------------------------------------------------------------- checks

def scene_scores(path):
    """ffmpeg scene score per frame; score[n] = change from frame n-1 to n (score[0] = 0)"""
    p = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-vf", "select='gte(scene,0)',metadata=print",
                        "-an", "-f", "null", "-"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True)
    out = p.stdout.decode(errors="replace")
    sc, cur = {}, None
    for line in out.splitlines():
        m = re.search(r"frame:(\d+)\s+pts:", line)
        if m:
            cur = int(m.group(1))
        m = re.search(r"lavfi\.scene_score=([0-9.]+)", line)
        if m and cur is not None:
            sc[cur] = float(m.group(1))
    return [sc.get(i, 0.0) for i in range(max(sc) + 1)] if sc else []


def count_frames(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                          "stream=nb_read_frames,r_frame_rate,width,height,pix_fmt", "-of", "json", path],
                         stdout=subprocess.PIPE, check=True).stdout
    return json.loads(out)["streams"][0]


def build_all(out_dir, report=True):
    res = {}
    for name in NAMES:
        path, truth = build(name, out_dir)
        res[name] = (path, truth)
        if not report:
            continue
        st = count_frames(path)
        sc = scene_scores(path)
        print(f"== {name}: {path}")
        print(f"   ffprobe: {st}  (truth frames={truth['frames']}{'' if int(st['nb_read_frames']) == truth['frames'] else '  MISMATCH'})")
        print("   truth:", json.dumps({k: v for k, v in truth.items() if k not in ("not_cuts", "not_flashes")}))
        if truth.get("cuts"):
            print("   scene @cuts:", {f: round(sc[f], 3) for f in truth["cuts"]})
        if truth.get("flashes"):
            fl = sorted({f for f, _ in truth["flashes"]} | {f + 1 for f, _ in truth["flashes"]})
            print("   scene @flash frames (and frame after):", {f: round(sc[f], 3) for f in fl if f < len(sc)})
        nc = [f for f in truth.get("not_cuts", []) if f < len(sc)]
        if nc:
            worst = max(nc, key=lambda f: sc[f])
            print(f"   scene max over not_cuts: {sc[worst]:.3f} @ {worst}")
    return res


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python synth_clips.py <out_dir>")
    build_all(sys.argv[1])
