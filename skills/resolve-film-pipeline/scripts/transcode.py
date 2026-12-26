#!/usr/bin/env python3
"""edl.json -> media/*.mov (1080p DNxHR HQX, 2 s handles) + plan_clips.json for resolve-pilot's create_plan.

edl.json: [[clip, src_in_seconds, start_frame, end_frame, rationale, {options}], ...]   options (all optional):
  ev      exposure in stops, applied in scene light on HDR clips before the tone curve (sunset: -0.7)
  speed   playback speed, e.g. 0.4 for 60p slow motion. Default: automatic, see below
  soften  0..1, removes the phone's crunchy local contrast (default 0.45; 0 for GoPro/log/mirrorless)
  crop    [cx, cy, zoom] frame fractions, for reframing 4K sources (default centre, fills 16:9, never stretches)

Cadence: a 30p clip on a 24p timeline loses every 5th frame and pans stutter (60 % of LIFE's moving shots did). So source frames
are always used one-for-one or at a whole-number step: 30p plays at 80 % speed on 24p, 60p at 80 % (every 2nd frame).
Nobody reads 80 % as slow motion on scenery; for walking, talking or synced sound cut the film at 30 (--fps 30) instead.
Run: transcode.py [--fps 24]"""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hdr_lut

ROOT = Path.cwd(); RAW, MEDIA = ROOT / "raw", ROOT / "media"
FPS = float(sys.argv[sys.argv.index("--fps") + 1]) if "--fps" in sys.argv else 24.0
HANDLE, W, H = 2.0, 1920, 1080

def probe(path):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,avg_frame_rate,color_transfer:stream_side_data=rotation:format=duration", "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout)
    s = j["streams"][0]; a, b = map(int, s["avg_frame_rate"].split("/"))
    rot = next((abs(int(d["rotation"])) for d in s.get("side_data_list", []) if "rotation" in d), 0)
    w, h = (s["height"], s["width"]) if rot % 180 else (s["width"], s["height"])
    return dict(w=w, h=h, fps=a / b, dur=float(j["format"]["duration"]), hdr=s.get("color_transfer") in ("smpte2084",))

def cadence(src_fps, speed=None):
    """(keep every Nth frame, resulting speed) so every output frame is a distinct, evenly spaced source frame."""
    if speed: return max(1, round(src_fps * speed / FPS)), None
    step = max(1, int(src_fps / FPS + .02))                                          # floor: never speeds footage up
    return step, step * FPS / src_fps

def tempo(sp):
    """Clip sound follows the picture speed, pitch kept (atempo takes 0.5 or more per stage)."""
    t = []
    while sp < .5: t.append("atempo=0.5"); sp /= .5
    return ",".join(t + [f"atempo={sp:.4f}"])

def filters(p, o, step, lut):
    cx, cy, z = o.get("crop", (.5, .5, 1)); ar = W / H
    cw = min(p["w"], p["h"] * ar) / z; ch = cw / ar
    x = min(max(cx * p["w"] - cw / 2, 0), p["w"] - cw); y = min(max(cy * p["h"] - ch / 2, 0), p["h"] - ch)
    f = [f"select='not(mod(n,{step}))'", f"setpts=N/({FPS}*TB)", f"crop={cw:.0f}:{ch:.0f}:{x:.0f}:{y:.0f}"]
    if p["hdr"]: f += ["zscale=min=bt2020nc:rin=tv:m=gbr:r=pc", "format=gbrp12le", f"lut3d=file='{lut}':interp=tetrahedral", "zscale=m=bt709:r=tv"]
    f += [f"scale={W}:{H}:flags=lanczos", "format=yuv422p10le"]
    k = o.get("soften", .45)
    # wide-radius negative clarity on luma. Not ffmpeg's unsharp: above 8 bit it overflows at this radius and leaves hard-edged blotches in skies
    if k: f.append(f"split[a][b];[b]gblur=sigma=3:planes=1[b2];[a][b2]blend=all_mode=normal:c0_opacity={1 - k * .6:.3f}:c1_opacity=1:c2_opacity=1")
    return ",".join(f)

def job(i, e):
    name, src_in, f0, f1, _ = e[:5]; o = e[5] if len(e) > 5 else {}
    src = next(iter(sorted(RAW.glob(f"{name}.*"))), RAW / f"{name}.mp4"); p = probe(src); step, sp = cadence(p["fps"], o.get("speed")); sp = sp or step * FPS / p["fps"]
    dur = (f1 - f0) / FPS; need = dur * sp                                         # seconds of source this shot eats
    a, b = max(0., src_in - HANDLE * sp), min(p["dur"], src_in + need + HANDLE * sp)
    if src_in + need > p["dur"] + .02: raise ValueError(f"source too short: needs {src_in + need:.2f}s, has {p['dur']:.2f}s")
    out = MEDIA / f"{i:02d}_{name}.mov"; key = json.dumps([name, round(a, 3), round(b, 3), FPS, o]); tag = out.with_suffix(".key")
    if not (out.exists() and tag.exists() and tag.read_text() == key):              # re-renders by itself when the range or options change
        lut = MEDIA / f"pq_{o.get('ev', 0):+.2f}.cube"
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(src), "-vf", filters(p, o, step, lut),
            "-r", f"{FPS:g}", "-map", "0:v:0", "-map", "0:a:0?", "-af", tempo(sp), "-c:a", "pcm_s16le", "-ar", "48000", "-c:v", "dnxhd", "-profile:v", "dnxhr_hqx", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(out)], capture_output=True, text=True)
        if r.returncode: out.unlink(missing_ok=True); raise RuntimeError(r.stderr.strip()[-300:])
        tag.write_text(key)
    print(f"{out.name}: {p['fps']:.0f}p x{sp:.2f}{' HDR' if p['hdr'] else ''}", flush=True)
    return {"source_path": str(out), "name": name, "in_seconds": round((src_in - a) / sp, 4), "duration_seconds": round(dur, 4), "rationale": e[4]}

if __name__ == "__main__":
    edl = json.loads((ROOT / "edl.json").read_text()); MEDIA.mkdir(exist_ok=True)
    for ev in {(e[5] if len(e) > 5 else {}).get("ev", 0) for e in edl}: hdr_lut.write(MEDIA / f"pq_{ev:+.2f}.cube", ev)
    clips, bad = [], 0
    with ThreadPoolExecutor(3) as pool:
        for e, fu in [(e, pool.submit(job, i, e)) for i, e in enumerate(edl)]:
            try: clips.append(fu.result())
            except Exception as x: bad += 1; print(f"FAIL {e[0]}: {x}", file=sys.stderr)
    if bad: sys.exit(f"{bad} of {len(edl)} failed; plan_clips.json not written")
    (ROOT / "plan_clips.json").write_text(json.dumps(clips, indent=1)); print(f"{len(clips)}/{len(edl)} transcoded")
