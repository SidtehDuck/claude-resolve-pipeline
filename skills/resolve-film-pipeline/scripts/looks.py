#!/usr/bin/env python3
"""Stylised look variants for the Ladakh film, as numpy functions on Rec.709 RGB (0..1).

  looks.py sheet OUT.png        compare current / atmos / haze / cold on sample frames (+ halation)
  looks.py cube NAME OUT.cube   bake one look to a 33-point .cube

Each look = tone curve + hue-selective moves + subtractive density + split tone.
Halation (in the sheet) = highlights blurred, tinted red-orange, screened back; bloom = wider neutral glow.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parent
LUMA = np.array([0.2126, 0.7152, 0.0722])


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def band(h, a0, a1, b0, b1):
    """1 inside hue a1..b0 (degrees), soft edges a0..a1 and b0..b1."""
    return smooth(a0, a1, h) * (1 - smooth(b0, b1, h))


def rgb2hsv(c):
    mx, mn = c.max(-1), c.min(-1)
    d = mx - mn
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    h = np.zeros_like(mx)
    nz = d > 1e-6
    rm = nz & (mx == r)
    gm = nz & (mx == g) & ~rm
    bm = nz & ~rm & ~gm
    h[rm] = ((g - b)[rm] / d[rm]) % 6
    h[gm] = (b - r)[gm] / d[gm] + 2
    h[bm] = (r - g)[bm] / d[bm] + 4
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0)
    return h * 60, s, mx


def hsv2rgb(h, s, v):
    h = (h % 360) / 60
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    sel = [np.stack(x, -1) for x in ((v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q))]
    out = np.zeros(h.shape + (3,))
    for k in range(6):
        out[i == k] = sel[k][i == k]
    return out


def tone(x, contrast, black, white, pivot=0.45):
    s = x + contrast * (x - pivot) * (1 - np.abs(2 * x - 1))
    return black + np.clip(s, 0, 1) * (white - black)


def grade(c, p):
    if p.get("toe"):  # open the deep shadows before the look, leaving mids and highs alone
        c = c + p["toe"] * (1 - smooth(0.0, 0.35, c @ LUMA))[..., None]
    h, s, v = rgb2hsv(np.clip(c, 0, 1))
    green = band(h, 60, 85, 150, 175)
    sky = band(h, 170, 190, 235, 260)
    warm = band(h, 0, 10, 45, 60) + (1 - smooth(340, 355, h)) * smooth(320, 340, h)
    # bright blues are sky, mid/dark blues are things (a poncho, a tank): treat them apart
    sky_hi = sky * smooth(0.55, 0.85, v)
    sky_lo = sky - sky_hi
    h = h - p["green_hue"] * green - p["sky_hue"] * sky_hi - p.get("blue_hue", p["sky_hue"]) * sky_lo + p["warm_hue"] * warm
    s = s * (1 + (p["green_sat"] - 1) * green + (p["sky_sat"] - 1) * sky_hi
             + (p.get("blue_sat", p["sky_sat"]) - 1) * sky_lo + (p["warm_sat"] - 1) * warm) * p["sat"]
    v = v * (1 + (p["sky_lum"] - 1) * sky * s)  # darken saturated sky only
    v = v * (1 - p["density"] * np.clip(s, 0, 1))  # subtractive: saturated colours get denser
    c = hsv2rgb(h, np.clip(s, 0, 1), np.clip(v, 0, 1))
    c = tone(c, p["contrast"], p["black"], p["white"])
    k = p.get("knee")
    if k:  # soft shoulder: compress everything above the knee so sunsets and skies keep detail
        c = np.where(c > k, k + (1 - k) * np.tanh((c - k) / (1 - k) * 1.3) / np.tanh(1.3), c)
    y = c @ LUMA
    sh = 1 - smooth(0.0, 0.45, y)
    hi = smooth(0.45, 1.0, y) * (1 - p.get("sky_protect", 0) * sky)  # warm highlights over blue read green
    c = c + sh[..., None] * np.array(p["shadow"]) + hi[..., None] * np.array(p["high"])
    return np.clip(c, 0, 1)


LOOKS = {
    # what is in Resolve now (make_look.py), for reference
    "current": dict(contrast=0.16, black=0.05, white=0.93, sat=0.80, green_hue=18, green_sat=0.60, sky_hue=12,
                    sky_sat=0.55, sky_lum=1.0, warm_hue=0, warm_sat=1.0, density=0.0,
                    shadow=(-0.015, 0.010, 0.02), high=(0.035, 0.008, -0.035)),
    # moody and atmospheric: deep teal shadows, dense dark skies, olive greens, rich amber earth
    "atmos": dict(contrast=0.45, black=0.04, white=0.92, sat=0.92, green_hue=28, green_sat=0.45, sky_hue=22,
                  sky_sat=0.95, sky_lum=0.62, warm_hue=6, warm_sat=1.30, density=0.18,
                  shadow=(-0.06, 0.02, 0.07), high=(0.07, 0.025, -0.07)),
    # golden, nostalgic and soft: milky blacks, low contrast, honey highlights over cyan shadows
    "haze": dict(contrast=0.05, black=0.10, white=0.90, sat=0.75, green_hue=30, green_sat=0.40, sky_hue=8,
                 sky_sat=0.50, sky_lum=0.95, warm_hue=8, warm_sat=1.20, density=0.06,
                 shadow=(-0.03, 0.03, 0.06), high=(0.11, 0.05, -0.08)),
    # cold and epic: bleached steel, hard contrast, warmth only where the sun hits
    "cold": dict(contrast=0.55, black=0.025, white=0.95, sat=0.55, green_hue=35, green_sat=0.30, sky_hue=4,
                 sky_sat=0.80, sky_lum=0.65, warm_hue=2, warm_sat=1.25, density=0.12,
                 shadow=(-0.03, 0.0, 0.07), high=(0.03, 0.02, 0.0)),
    # atmos with highlights held and blue subjects kept saturated
    "atmos2": dict(contrast=0.40, black=0.04, white=0.94, knee=0.72, sat=0.92, green_hue=28, green_sat=0.45,
                   sky_hue=20, sky_sat=0.80, sky_lum=0.70, blue_hue=4, blue_sat=1.20, warm_hue=6, warm_sat=1.30,
                   density=0.16, shadow=(-0.05, 0.02, 0.06), high=(0.06, 0.025, -0.06)),
    # atmos2 without the wash: true blacks, neutral-cool shadows (no green), skies kept blue
    "atmos3": dict(contrast=0.40, black=0.012, white=0.94, knee=0.72, sat=0.95, green_hue=28, green_sat=0.45,
                   sky_hue=5, sky_sat=0.85, sky_lum=0.72, blue_hue=4, blue_sat=1.20, warm_hue=6, warm_sat=1.30,
                   density=0.16, shadow=(-0.02, -0.005, 0.025), high=(0.06, 0.025, -0.06), sky_protect=0.65),
    # overcast days: soft silver contrast, colour held back, shadows open but still black, the film's warm/cool split kept light
    "silver": dict(contrast=0.20, black=0.012, white=0.95, knee=0.74, sat=0.80, green_hue=28, green_sat=0.45,
                   sky_hue=5, sky_sat=0.70, sky_lum=0.90, blue_hue=4, blue_sat=1.20, warm_hue=2, warm_sat=1.15,
                   density=0.08, shadow=(-0.015, 0.0, 0.028), high=(0.035, 0.016, -0.02), sky_protect=0.8, toe=0.035),
    # your own grade, toned down: golden wash over the land, soft held skies, cool subjects that pop
    "ember": dict(contrast=0.22, black=0.055, white=0.95, knee=0.68, sat=0.95, green_hue=30, green_sat=0.50,
                  sky_hue=6, sky_sat=0.55, sky_lum=0.90, blue_hue=0, blue_sat=1.30, warm_hue=4, warm_sat=1.35,
                  density=0.12, shadow=(-0.02, 0.015, 0.045), high=(0.08, 0.035, -0.05)),
    # classic warm/cool split pushed hard: everything warm goes ember, everything else goes teal
    "teal_ember": dict(contrast=0.38, black=0.035, white=0.94, knee=0.72, sat=0.90, green_hue=40, green_sat=0.45,
                       sky_hue=25, sky_sat=0.90, sky_lum=0.70, blue_hue=15, blue_sat=1.15, warm_hue=8,
                       warm_sat=1.40, density=0.15, shadow=(-0.06, 0.03, 0.06), high=(0.07, 0.02, -0.07)),
}


def load_cube(path):
    rows, n = [], None
    for line in open(path):
        t = line.split()
        if not t or t[0].startswith("#"):
            continue
        if t[0] == "LUT_3D_SIZE":
            n = int(t[1])
        elif t[0][0] in "0123456789.-":
            rows.append([float(x) for x in t[:3]])
    return np.array(rows).reshape(n, n, n, 3)  # [b][g][r]


def apply_cube(c, lut):
    n = lut.shape[0]
    x = np.clip(c, 0, 1) * (n - 1)
    i0 = np.floor(x).astype(int).clip(0, n - 2)
    f = x - i0
    out = 0
    for dr in (0, 1):
        for dg in (0, 1):
            for db in (0, 1):
                w = ((f[..., 0] if dr else 1 - f[..., 0]) * (f[..., 1] if dg else 1 - f[..., 1])
                     * (f[..., 2] if db else 1 - f[..., 2]))
                out = out + w[..., None] * lut[i0[..., 2] + db, i0[..., 1] + dg, i0[..., 0] + dr]
    return out


def look(c, name):
    if name.endswith(".cube"):
        return apply_cube(c, load_cube(name))
    return grade(c, LOOKS[name])


def blur(img, sigma):
    """Separable gaussian, sigma in pixels."""
    r = int(sigma * 3)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    pad = np.pad(img, ((r, r), (r, r), (0, 0)), mode="edge")
    tmp = np.apply_along_axis(lambda m: np.convolve(m, k, "valid"), 0, pad)
    return np.apply_along_axis(lambda m: np.convolve(m, k, "valid"), 1, tmp)


def halation(c, width, amount=0.7, bloom=0.22):
    """Film-style halation: highlights scatter back through the base as a red-orange fringe; bloom adds mist."""
    y = c @ LUMA
    hl = c * smooth(0.55, 0.9, y)[..., None]
    s = width / 1920
    hal = blur(hl, 18 * s) * np.array([1.0, 0.32, 0.10])
    mist = blur(c * smooth(0.45, 0.9, y)[..., None], 40 * s)
    out = 1 - (1 - c) * (1 - amount * hal)
    out = 1 - (1 - out) * (1 - bloom * mist)
    h, w = y.shape
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
    return out * (1 - 0.28 * smooth(0.55, 1.45, r))[..., None]  # soft vignette


def frame(path, t, w=640, h=360):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                          "-vf", f"scale={w}:{h}:in_range=tv:out_range=pc,format=rgb48le", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint16).reshape(h, w, 3) / 65535.0


def balanced(i, w=640, h=360):
    plan = json.load(open(ROOT / "plan_clips.json"))[i]
    b = json.load(open(ROOT / "balance.json"))[i]
    c = frame(plan["source_path"], plan["in_seconds"] + plan["duration_seconds"] * 0.5, w, h)
    return np.clip(c * np.array(b["slope"]) + np.array(b["offset"]), 0, 1)


def save_png(img, out):
    data = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w = data.shape[:2]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-i", "-", str(out)], input=data.tobytes(), check=True)


def label(img, text):
    # tiny label strip drawn by ffmpeg later would need fonts; keep a plain colour bar per column instead
    return img


if __name__ == "__main__":
    if sys.argv[1] == "cube":
        name, out = sys.argv[2], sys.argv[3]
        n = 33
        g = np.linspace(0, 1, n)
        b, gg, r = np.meshgrid(g, g, g, indexing="ij")
        rgb = np.stack([r, gg, b], -1).reshape(-1, 3)
        res = grade(rgb, LOOKS[name])
        with open(out, "w") as f:
            f.write(f'TITLE "Ladakh {name}"\nLUT_3D_SIZE {n}\n')
            f.writelines(f"{x:.6f} {y:.6f} {z:.6f}\n" for x, y, z in res)
        print(out)
    elif sys.argv[1] == "sheet":
        out = sys.argv[2]
        clips = [int(x) for x in (sys.argv[3].split(",") if len(sys.argv) > 3 else "0,2,8,12,18,28,29,30".split(","))]
        cols = sys.argv[4].split(",") if len(sys.argv) > 4 else ["current", "atmos", "haze", "cold"]
        rows = []
        for i in clips:
            base = balanced(i)
            cells = []
            for name in cols:
                g = look(base, name)
                if name != "current":
                    g = halation(g, base.shape[1])
                cells.append(np.pad(g, ((4, 4), (4, 4), (0, 0))))
            rows.append(np.concatenate(cells, 1))
        save_png(np.concatenate(rows, 0), out)
        print(out)
