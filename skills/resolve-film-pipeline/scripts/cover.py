#!/usr/bin/env python3
"""Covers and thumbnails from the master, titled like the film's opening card.

  cover.py KIND MASTER.mov TIME_S OUT [--cx X] [--title LIFE] [--sub "press start."]
    KIND  ig45   1080x1350 Instagram feed cover (crop 864x1080 around --cx)
          ig916  1080x1920 Reels cover; title + subject inside the centre 4:5 band (y 285-1635); also writes
                 OUT_guide.png with the band marked, for checking only
          yt     1920x1080 YouTube thumbnail (JPEG q2, < 2 MB), symmetrical: subject cropped onto the centre
                 line, title centred above it over a soft scrim; bottom-right left clear for the duration badge;
                 also writes OUT_small.png at 360 px to check legibility
    --cx  subject centre x in the 1920-wide frame (default 960)
Pick TIME_S where no subtitle is burned in. Look at every output before calling it done.
"""
import argparse
import subprocess
from pathlib import Path

FONT = Path.home() / ".local/share/fonts/ladakh/PressStart2P-Regular.ttf"
COLOR = "0xF3E6B0"


def text(s, size, y, shadow):
    return (f"drawtext=fontfile={FONT}:text={s.replace(':', chr(92) + ':')}:fontsize={size}:fontcolor={COLOR}:"
            f"x=(w-tw)/2:y={y}:shadowcolor=black@0.6:shadowx={shadow}:shadowy={shadow}")


def ffmpeg(src, t, fc, out, extra=()):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", src, "-filter_complex", fc,
                    "-frames:v", "1", *extra, out], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["ig45", "ig916", "yt"])
    ap.add_argument("master"), ap.add_argument("time", type=float), ap.add_argument("out")
    ap.add_argument("--cx", type=int, default=960)
    ap.add_argument("--title", default="LIFE"), ap.add_argument("--sub", default="press start.")
    a = ap.parse_args()
    sharpen = "unsharp=5:5:0.4:5:5:0"
    if a.kind == "ig45":
        x0 = min(max(a.cx - 432, 0), 1920 - 864)
        fc = (f"[0]crop=864:1080:{x0}:0,zscale=w=1080:h=1350:filter=spline36,format=rgb24,{sharpen},"
              f"{text(a.title, 200, 135, 6)},{text(a.sub, 30, 385, 3)}")
        ffmpeg(a.master, a.time, fc, a.out)
    elif a.kind == "ig916":
        x0 = min(max(a.cx - 304, 0), 1920 - 608)
        fc = (f"[0]crop=608:1080:{x0}:0,zscale=w=1080:h=1920:filter=spline36,format=rgb24,{sharpen},"
              f"{text(a.title, 200, 360, 6)},{text(a.sub, 30, 610, 3)}")
        ffmpeg(a.master, a.time, fc, a.out)
        guide = str(Path(a.out).with_name(Path(a.out).stem + "_guide.png"))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.out, "-vf",
                        "drawbox=x=0:y=285:w=1080:h=1350:color=red@0.9:t=6,scale=540:-1", guide], check=True)
        print(guide)
    else:
        # crop ~93% around the subject so it lands on the centre line, scale back to 1080p
        x0 = min(max(a.cx - 896, 0), 1920 - 1792)
        scrim = ("color=black:s=1920x1080,format=rgba,geq=r=0:g=0:b=0:"
                 "a=255*0.5*clip(1-abs(X-960)/900\\,0\\,1)*clip(1-abs(Y-230)/230\\,0\\,1)")
        fc = (f"[0]crop=1792:1008:{x0}:40,zscale=w=1920:h=1080:filter=spline36,format=rgb24,"
              f"unsharp=5:5:0.3:5:5:0[b];{scrim}[g];[b][g]overlay=format=auto,"
              f"{text(a.title, 180, 110, 7)},{text(a.sub, 30, 322, 4)},format=rgb24")
        ffmpeg(a.master, a.time, fc, a.out, ["-q:v", "2"])
        small = str(Path(a.out).with_name(Path(a.out).stem + "_small.png"))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.out, "-vf", "scale=360:-1", small], check=True)
        print(small)
    print(a.out)


if __name__ == "__main__":
    main()
