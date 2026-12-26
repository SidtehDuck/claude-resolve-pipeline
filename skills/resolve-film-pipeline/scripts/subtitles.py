#!/usr/bin/env python3
"""Burned-in subtitle overlay (ProRes 4444 with alpha) from ladakh_final.srt.

Helvetica Neue Medium in the film's pale yellow, each line centred, with a soft dark glow so the text holds
on bright frames (cream walls, snow) without a visible box. Short fades in and out.
  subtitles.py SUBS.srt OUT.mov DURATION_S   (1920x1080 @24; place OUT at 0 s on V4)
"""
import re
import subprocess
import sys
from pathlib import Path

FONT = Path.home() / ".local/share/fonts/HelveticaNeueMedium.otf"  # any font you have
YELLOW, SIZE, LINE, BOTTOM = "0xF3E6B0", 40, 52, 96   # px at 1080p; BOTTOM = baseline gap of the last line
FADE = 0.12


def cues(path):
    t = lambda s: sum(float(x) * m for x, m in zip(s.replace(",", ".").split(":"), (3600, 60, 1)))
    for block in open(path, encoding="utf-8").read().strip().split("\n\n"):
        lines = block.splitlines()
        a, b = lines[1].split(" --> ")
        yield t(a), t(b), lines[2:]


def esc(s):
    return s.replace("\\", "\\\\").replace("'", "’").replace(":", "\\:").replace("%", "\\%")


def layer(srt, color, extra=""):
    out = []
    for a, b, lines in cues(srt):
        alpha = f"if(lt(t,{a}+{FADE}),(t-{a})/{FADE},if(gt(t,{b}-{FADE}),({b}-t)/{FADE},1))"
        for i, line in enumerate(lines):
            y = f"h-{BOTTOM}-{(len(lines) - 1 - i) * LINE}-th"
            out.append(f"drawtext=fontfile={FONT}:text='{esc(line)}':fontsize={SIZE}:fontcolor={color}:x=(w-tw)/2:y={y}:"
                       f"enable='between(t,{a},{b})':alpha='{alpha}'{extra}")
    return ",".join(out)


if __name__ == "__main__":
    srt, out, dur = sys.argv[1], Path(sys.argv[2]), float(sys.argv[3])
    base = f"color=c=black@0:s=1920x1080:r=24:d={dur},format=rgba"
    fc = (f"{base},{layer(srt, 'black@0.75')},boxblur=luma_radius=6:luma_power=2:alpha_radius=6:alpha_power=2[glow];"
          f"{base},{layer(srt, YELLOW)}[txt];[glow][txt]overlay=format=auto")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-filter_complex", fc, "-c:v", "prores_ks", "-profile:v", "4444",
                    "-pix_fmt", "yuva444p10le", "-alpha_bits", "16", str(out)], check=True)
    print(out)
