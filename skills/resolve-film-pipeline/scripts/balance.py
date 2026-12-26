#!/usr/bin/env python3
"""Per-clip primary balance (like Lightroom Auto tone + a gentle auto WB) as ASC CDL values.

Samples 3 frames inside each clip's used range from media/*.mov (already Rec.709), and writes
balance.json: one {clip, slope[3], offset[3], power[3], sat, stats} per timeline clip.
Exposure is nudged toward a common mid level, blacks set to a common floor, and colour casts
are pulled only part of the way to neutral, so golden hour stays warm.
"""
import json
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parent
W, H = 192, 108
MID_TARGET, MID_STRENGTH, MAX_STOPS = 0.42, 0.5, 0.5
BLACK_TARGET = 0.035
WB_STRENGTH, WB_MAX = 0.35, 0.05


def frame(path, t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                          "-vf", f"scale={W}:{H}:in_range=tv:out_range=pc,format=rgb48le", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint16).reshape(H, W, 3) / 65535.0


plan = json.load(open(ROOT / "plan_clips.json"))
out = []
for c in plan:
    t0, d = c["in_seconds"], c["duration_seconds"]
    px = np.concatenate([frame(c["source_path"], t0 + d * f).reshape(-1, 3) for f in (0.2, 0.5, 0.8)])
    y = px @ [0.2126, 0.7152, 0.0722]
    p1, p50, p99 = np.percentile(y, [1, 50, 99])
    # exposure: move the median part of the way to the target, in stops, clamped
    stops = np.clip(np.log2(MID_TARGET / max(p50, 1e-3)) * MID_STRENGTH, -MAX_STOPS, MAX_STOPS)
    gain = 2 ** stops
    # white balance: grey-world on midtone, low-saturation pixels
    m = (y > 0.15) & (y < 0.85) & (px.max(1) - px.min(1) < 0.25)
    mean = px[m].mean(0) if m.sum() > 200 else px.mean(0)
    wb = np.clip((mean.mean() / mean - 1) * WB_STRENGTH, -WB_MAX, WB_MAX) + 1
    wb /= wb @ [0.2126, 0.7152, 0.0722]  # keep luma
    slope = gain * wb
    # don't push the brights past clip
    slope *= min(1.0, 0.98 / max(p99 * gain, 1e-3))
    offset = np.full(3, BLACK_TARGET - p1 * slope.mean()) * 0.6
    offset = np.clip(offset, -0.04, 0.03)
    out.append({"clip": c["name"], "slope": slope.round(4).tolist(), "offset": offset.round(4).tolist(),
                "power": [1.0, 1.0, 1.0], "sat": 1.0,
                "stats": {"p1": round(p1, 3), "p50": round(p50, 3), "p99": round(p99, 3),
                          "stops": round(float(stops), 2), "cast": (mean / mean.mean()).round(3).tolist()}})
    print(f'{c["name"]}  p50 {p50:.2f} p99 {p99:.2f}  {stops:+.2f} stops  wb {wb.round(3)}')
json.dump(out, open(ROOT / "balance.json", "w"), indent=1)
