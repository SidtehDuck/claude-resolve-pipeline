#!/usr/bin/env python3
"""Title overlays (ProRes 4444 with alpha) for "game screen" bookends and credits. A template: edit the
constants and the two render() calls, run from the project dir, place the .movs on V3.

  title_open.mov  placed on the opening chime: TITLE / blinking "press start."
  title_end.mov   placed on the closing chime: CONTINUE? with a blinking cursor over the last shot, the picture
                  fades to black under it, then credit cards fade in and out.
LIFE (Ladakh, 2026): TITLE="LIFE", open at 1.6 s, end at 120.85 s, film ends 130.75 s.
"""
import subprocess
from pathlib import Path

F = Path.home() / ".local/share/fonts/ladakh"
PIXEL, SERIF, ITALIC = F / "PressStart2P-Regular.ttf", F / "EBGaramond.ttf", F / "EBGaramond-Italic.ttf"
YELLOW = "0xF3E6B0"
OUT = Path.cwd() / "titles"
TITLE = "LIFE"
CREDITS = [("narration & music", "@someone"), ("shot & edited by", "@you")]


def fade(t0, t1, fin=0.25, fout=0.5):
    """drawtext alpha expression: fade in at t0, out ending at t1."""
    return f"if(lt(t,{t0}),0,if(lt(t,{t0 + fin}),(t-{t0})/{fin},if(lt(t,{t1 - fout}),1,if(lt(t,{t1}),({t1}-t)/{fout},0))))"


def blink(t0, t1, period=1.0):
    return f"if(between(t,{t0},{t1}),lt(mod(t-{t0},{period}),{period * 0.6}),0)"


def text(font, s, size, color, y, alpha):
    return (f"drawtext=fontfile={font}:text='{s}':fontsize={size}:fontcolor={color}:x=(w-tw)/2:y={y}:"
            f"alpha='{alpha}':shadowcolor=black@0.5:shadowx=4:shadowy=4")


def render(name, dur, layers, black_from=None):
    bg = f"color=c=black:s=1920x1080:r=24:d={dur},format=rgba"
    # transparent until black_from, then fades to opaque black (the picture fades out underneath the titles)
    bg += f",fade=t=in:st={black_from}:d=1.0:alpha=1" if black_from is not None else ",colorchannelmixer=aa=0"
    vf = ",".join([bg] + layers)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", vf, "-c:v", "prores_ks", "-profile:v", "4444",
                    "-pix_fmt", "yuva444p10le", "-alpha_bits", "16", str(OUT / name)], check=True)
    print(OUT / name)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    render("title_open.mov", 4.0, [
        text(PIXEL, TITLE, 150, YELLOW, "h*0.40", fade(0.0, 3.6, fin=0.12, fout=0.6)),
        text(PIXEL, "press start.", 24, YELLOW, "h*0.40+196", f"({blink(0.6, 3.0)})*({fade(0.6, 3.6, 0.1, 0.6)})"),
    ])
    # end: chime at 0; picture is black from ~1.25 s; one 3 s card per credit after the CONTINUE? screen
    cards = []
    for k, (role, who) in enumerate(CREDITS):
        t0 = 3.9 + 3.0 * k
        cards += [text(ITALIC, role, 40, YELLOW + "@0.8", "h*0.44", fade(t0, t0 + 2.5, 0.5, 0.5)),
                  text(SERIF, who, 64, YELLOW, "h*0.44+62", fade(t0, t0 + 2.5, 0.5, 0.5))]
    render("title_end.mov", 3.9 + 3.0 * len(CREDITS), [
        text(PIXEL, "CONTINUE?", 92, YELLOW, "h*0.40", fade(0.0, 3.4, fin=0.12, fout=0.5)),
        text(PIXEL, "yes        no", 24, YELLOW, "h*0.40+138", fade(0.5, 3.4, 0.2, 0.5)),
        text(PIXEL, ">", 24, YELLOW, "h*0.40+138", f"({blink(0.9, 2.9, 1.3)})*({fade(0.9, 3.4, 0.1, 0.5)})").replace(
            "x=(w-tw)/2", "x=(w/2)-230"),
    ] + cards, black_from=1.25)
