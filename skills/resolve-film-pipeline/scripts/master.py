#!/usr/bin/env python3
"""Sum stems and master to -14 LUFS integrated / -1 dBTP (YouTube and Instagram normalise there), 48 kHz 24-bit.

  master.py OUT.wav DURATION_S STEM.wav [STEM.wav ...] [--cut START-END ...]

Stems are summed at unity (the creator's own balance), trimmed to DURATION_S. --cut removes stretches of the
summed mix (e.g. silence before a closing chime) before mastering; the film/title timing must move to match.
Two-pass loudnorm (linear), then a third pass to verify.
"""
import json
import subprocess
import sys


def run(args):
    return subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-y"] + args, capture_output=True, text=True,
                          check=True)


def measure(src, target):
    log = run(["-i", src, "-af", f"loudnorm={target}:print_format=json", "-f", "null", "-"]).stderr
    return json.loads(log[log.rindex("{"):log.rindex("}") + 1])


def master(src, out, target="I=-14:TP=-1:LRA=11"):
    m = measure(src, target)
    run(["-i", src, "-af", f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
         f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:"
         f"linear=true,aresample=48000", "-c:a", "pcm_s24le", out])
    c = measure(out, target)
    print(f"{out}: {c['input_i']} LUFS, true peak {c['input_tp']} dBTP")


if __name__ == "__main__":
    args = sys.argv[1:]
    cuts = []
    while "--cut" in args:
        i = args.index("--cut")
        cuts.append(tuple(map(float, args[i + 1].split("-"))))
        del args[i:i + 2]
    out, dur, stems = args[0], float(args[1]), args[2:]
    ins = sum((["-i", s] for s in stems), [])
    fc = f"{''.join(f'[{i}]' for i in range(len(stems)))}amix=inputs={len(stems)}:normalize=0,atrim=0:{dur}"
    if cuts:  # keep everything outside the cut ranges
        keep = " + ".join(f"between(t,{a},{b})" for a, b in cuts)
        fc += f",aselect='not({keep})',asetpts=N/SR/TB"
    premix = out.replace(".wav", "_premix.wav")
    run(ins + ["-filter_complex", fc, "-c:a", "pcm_f32le", premix])
    master(premix, out)
