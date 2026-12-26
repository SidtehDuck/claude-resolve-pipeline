#!/usr/bin/env python3
"""Second-generation looks, built in OKLab instead of HSV bands: smoother (no banding), skin held in place, tuned to measured references.

  looks2.py cube NAME OUT.cube [strength]     NAME: ride, night, ember2
Input: Rec.709 display, already balanced and softened. They change colour, not exposure.
The first version also darkened and added contrast on top of the balance, which came out far too dark.
Exposure is a separate choice that follows the scene's feeling; there is no brightness target.
  ride    bright daylight: olive mids, teal-black shadows, skies stay blue but go a little cyan, creamy highs, low saturation
  night   cold and teal: night, rain, fog, bad weather. Lamps and fire stay warm
  ember2  warm and golden: copper earth, honey highs, muted sky. the user's sig_ember idea without the yellow skin and crushed blacks"""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import looks as L
M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]])
M2 = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099], [.0259040371, .7827717662, -.8086757660]])
I1, I2 = np.linalg.inv(M1), np.linalg.inv(M2)
to_lab = lambda c: np.cbrt(np.clip(c, 0, 1) ** 2.4 @ M1.T) @ M2.T
to_rgb_lin = lambda q: (q @ I2.T) ** 3 @ I1.T
bump = lambda h, c, w: np.exp(-(((h - c + 180) % 360 - 180) / w) ** 2)       # smooth hue window, degrees. OKLab hues: skin 45-60, yellow 105, green 140, cyan 200, blue 255

def fit(q):
    """Back to display RGB. Chroma is eased toward the gamut edge (never reaching it), so no channel slams into 0 or 1: that's what bands skies."""
    sc = lambda k: to_rgb_lin(q * np.stack([np.ones_like(k), k, k], -1))
    lo, hi = np.zeros(q.shape[:-1]), np.full(q.shape[:-1], 4.)
    for _ in range(14): mid = (lo + hi) / 2; r = sc(mid); g = (r.min(-1) >= 0) & (r.max(-1) <= 1); lo = np.where(g, mid, lo); hi = np.where(g, hi, mid)
    r = 1 / np.maximum(lo, 1e-3); s = np.where(r > .6, .6 + .36 * np.tanh((r - .6) / .36), r) / r           # r = how much of the available chroma is used
    return np.clip(sc(s), 0, 1) ** (1 / 2.4)

LOOKS = {  # bands: (hue centre, width, hue turn deg, chroma x, lightness +)   tints: OKLab (a, b) at shadows / mids / highs
    'ride': dict(gamma=1.0, contrast=.12, black=.018, white=.95, sat=1.12, bands=[(140, 34, 8, 1.0, 0), (100, 24, -4, .92, 0), (255, 42, -9, .88, 0), (52, 26, 0, 1.08, .01)],
                 sh=(-.008, -.003), mid=(-.011, .009), hi=(-.002, .010), cap=.18),
    'night': dict(gamma=1.0, contrast=.12, black=.014, white=.935, sat=.92, bands=[(140, 40, 22, .85, 0), (100, 25, -6, .75, 0), (255, 50, -24, .90, 0), (52, 28, 0, 1.12, .015), (320, 40, 0, .6, 0)],
                  sh=(-.019, -.016), mid=(-.020, -.012), hi=(-.012, .000), cap=.17),
    'ember2': dict(gamma=1.0, contrast=.12, black=.018, white=.94, sat=1.12, bands=[(140, 38, -16, .72, 0), (100, 24, -14, .95, 0), (255, 45, -10, .50, 0), (55, 28, 0, 1.18, .012)],
                   sh=(-.004, .000), mid=(.005, .018), hi=(.008, .028), cap=.19),
}

def grade(c, name, strength=1.):
    p = LOOKS[name]; q = to_lab(c); l = np.clip(q[..., 0], 0, 1); C = np.hypot(q[..., 1], q[..., 2]); h = np.degrees(np.arctan2(q[..., 2], q[..., 1])) % 360
    act = 1 - np.exp(-(C / .035) ** 2)                                        # leave near-neutrals to the tints, hue is noise there
    dh = sum(bump(h, a, w) * t for a, w, t, _, _ in p['bands']) * act; ck = 1 + sum(bump(h, a, w) * (k - 1) for a, w, _, k, _ in p['bands']); dl = sum(bump(h, a, w) * d for a, w, _, _, d in p['bands']) * act
    C = C * ck * p['sat']; cap = p['cap']; C = np.where(C > cap * .6, cap * .6 + cap * .4 * np.tanh((C - cap * .6) / (cap * .4)), C)    # soft chroma ceiling
    x = np.clip(l + dl, 0, 1) ** p['gamma']; x = x + p['contrast'] * (x - .5) * 4 * x * (1 - x) * .5
    bl, wh = (np.cbrt(v ** 2.4) for v in (p['black'], p['white'])); x = bl + np.clip(x, 0, 1) * (wh - bl)
    H = np.radians(h + dh); a, b = C * np.cos(H), C * np.sin(H)
    ws, wh_, = 1 - L.smooth(.12, .55, l), L.smooth(.60, .97, l); wm = 1 - ws - wh_
    hold = 1 - .6 * bump(h, 70, 38) * act                                     # skin and wood take less tint
    for w, t in ((ws, p['sh']), (wm, p['mid']), (wh_, p['hi'])): a = a + w * t[0] * hold; b = b + w * t[1] * hold
    out = fit(np.stack([x, a, b], -1)); return c * (1 - strength) + out * strength

if __name__ == '__main__':
    _, _, name, path, *s = sys.argv; s = float(s[0]) if s else 1.; n = 33; g = np.linspace(0, 1, n); b, gg, r = np.meshgrid(g, g, g, indexing='ij')
    with open(path, 'w') as f: f.write(f'TITLE "{name} {s:.0%}"\nLUT_3D_SIZE {n}\n'); np.savetxt(f, np.clip(grade(np.stack([r, gg, b], -1).reshape(-1, 3), name, s), 0, 1), '%.6f')
