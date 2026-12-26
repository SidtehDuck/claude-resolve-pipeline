#!/usr/bin/env python3
"""Clean stray sound design out of the piano stem over short stretches (water at Drang Drung, chatter at the
toppled bike). Piano notes are steady partials; water hiss and voices are broadband or keep moving. A
harmonic/percussive split keeps what holds still in time (median along time) and drops the rest.

  declean.py IN.wav OUT.wav START-END [START-END ...]   (seconds)
"""
import subprocess
import sys

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

SR, N, HOP = 44100, 4096, 1024
KT, KF = 25, 31  # median kernels: ~0.6 s along time (harmonic), ~330 Hz along frequency (percussive/noise)


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def save(a, path):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-",
                    "-c:a", "pcm_f32le", path], input=a.astype(np.float32).tobytes(), check=True)


def median(x, k, axis):
    pad = [(0, 0)] * x.ndim
    pad[axis] = (k // 2, k // 2)
    return np.median(sliding_window_view(np.pad(x, pad, mode="reflect"), k, axis=axis), axis=-1)


def harmonic(x):
    """Keep the steady, tonal part of a mono signal."""
    win = np.hanning(N).astype(np.float32)
    n = 1 + (len(x) - N) // HOP
    frames = np.stack([x[i * HOP:i * HOP + N] * win for i in range(n)])
    spec = np.fft.rfft(frames, axis=1)
    mag = np.abs(spec)
    h, p = median(mag, KT, 0), median(mag, KF, 1)
    mask = h ** 4 / (h ** 4 + (1.5 * p) ** 4 + 1e-12)  # margin: only clearly tonal energy survives
    out = np.fft.irfft(spec * mask, n=N, axis=1) * win
    y, norm = np.zeros(len(x)), np.zeros(len(x))
    for i in range(n):
        y[i * HOP:i * HOP + N] += out[i]
        norm[i * HOP:i * HOP + N] += win ** 2
    return y / np.maximum(norm, 1e-6)


def clean(a, t0, t1, fade=0.25):
    pad = 1.0  # process with context so the edges are settled, then crossfade over `fade`
    s, e = int((t0 - pad) * SR), int((t1 + pad) * SR)
    seg = a[s:e]
    proc = np.stack([harmonic(seg[:, c]) for c in range(2)], 1)
    w = np.zeros(len(seg))
    f, i0, i1 = int(fade * SR), int(pad * SR), len(seg) - int(pad * SR)
    w[i0:i1] = 1
    w[i0 - f:i0] = np.linspace(0, 1, f)
    w[i1:i1 + f] = np.linspace(1, 0, f)
    a[s:e] = seg * (1 - w[:, None]) + proc * w[:, None]
    return a


if __name__ == "__main__":
    a = load(sys.argv[1])
    for r in sys.argv[3:]:
        t0, t1 = map(float, r.split("-"))
        a = clean(a, t0, t1)
    save(a, sys.argv[2])
    print(sys.argv[2])
