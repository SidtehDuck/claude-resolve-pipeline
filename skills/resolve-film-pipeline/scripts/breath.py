#!/usr/bin/env python3
"""Open a breath in the narration and stretch the music to match, so both stay in sync after it.

The narration gets GAP seconds added inside a pause (the pause's own room tone is stretched, so it never drops
to digital silence). The music is slowed over the surrounding bars by the same amount (pitch kept), which reads
as rubato. Everything after the edit is GAP seconds later; ripple the picture by the same whole frames.

  breath.py FRAMES VOICE_IN VOICE_OUT PAUSE_START-PAUSE_END MUSIC_IN MUSIC_OUT BARS_START-BARS_END [FPS]
  e.g. breath.py 19 narration.wav narration_v2.wav 47.74-47.99 piano.wav piano_v2.wav 44-52
"""
import sys
import subprocess

import numpy as np

SR = 44100
XF = int(0.010 * SR)  # 10 ms crossfades at the joins


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def save(a, path):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-",
                    "-c:a", "pcm_f32le", path], input=a.astype(np.float32).tobytes(), check=True)


def stretch(a, factor):
    """Time-stretch by factor (>1 = longer), pitch unchanged."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-",
                          "-af", f"rubberband=tempo={1 / factor}:transients=smooth:window=long",
                          "-f", "f32le", "-"], input=a.astype(np.float32).tobytes(), capture_output=True,
                         check=True).stdout
    return np.frombuffer(out, np.float32).reshape(-1, 2)


def lengthen(a, t0, t1, gap):
    """Return a with [t0, t1) stretched to (t1 - t0 + gap) seconds, crossfaded into its neighbours."""
    m = int(0.05 * SR)  # stretch with context on both sides so the edges are clean, then cut them off
    s, e = int(t0 * SR), int(t1 * SR)
    factor = (t1 - t0 + gap) / (t1 - t0)
    body = stretch(a[s - m:e + m], factor)
    cut = int(round(m * factor))
    want = e - s + int(round(gap * SR))
    body = body[cut - XF:cut - XF + want + 2 * XF]
    if len(body) < want + 2 * XF:
        body = np.pad(body, ((0, want + 2 * XF - len(body)), (0, 0)))
    ramp = np.sin(np.linspace(0, np.pi / 2, XF))[:, None] ** 2
    head = a[s - XF:s] * (1 - ramp) + body[:XF] * ramp
    tail = body[-XF:] * (1 - ramp) + a[e:e + XF] * ramp
    return np.concatenate([a[:s - XF], head, body[XF:-XF], tail, a[e + XF:]])


if __name__ == "__main__":
    frames, v_in, v_out, v_rng, m_in, m_out, m_rng = sys.argv[1:8]
    fps = float(sys.argv[8]) if len(sys.argv) > 8 else 24
    gap = int(frames) / fps  # whole timeline frames, so the picture can move by exactly the same amount
    rng = lambda r: tuple(map(float, r.split("-")))
    save(lengthen(load(v_in), *rng(v_rng), gap), v_out)
    save(lengthen(load(m_in), *rng(m_rng), gap), m_out)
    for f in (v_in, v_out, m_in, m_out):
        d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f],
                           capture_output=True, text=True).stdout.strip()
        print(f, d)
