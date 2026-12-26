# Delivery: master, platform encodes, covers, thumbnails, upload text

## 1. Master from Resolve
- `queue_render(format="mov", codec="DNxHRHQX_10", width=1920, height=1080, export_audio=true, custom_name=..., target_dir=<Media Storage path>)`.
- **target_dir must be a registered Media Storage location**, or Resolve fails with "Render Path Inaccessible", or "done" instantly with no file. Find them with `grep -a -o -E "/(mnt|home|run)/[^\"<>]{1,120}" ~/.local/share/DaVinciResolve/configs/config.dat`. Check free space first (2 minutes of 1080p master is about 3 GB). Then `cp -n` it into `renders/`.
- Codec names: read `available_codecs` from the tool's error or response (`DNxHRHQX_10`, not "DNxHR HQX").
- Disable the tracks you don't want (old reference audio, grain plate) before rendering.
- Verify with ffprobe: duration, 1920x1080, 24 fps, 10-bit.

## 2. Platform encodes (`scripts/deliver.sh MASTER MIX.wav DURATION OUTPREFIX`)
Video from the master, audio from the **mastered WAV** (Resolve's audio is -3 dB from pan law). zscale error-diffusion dither when going to 8-bit avoids banding in skies. BT.709 tags. `-movflags +faststart`.
- **Instagram 9:16 "tilt"**: the 16:9 film rotated 90° clockwise (`transpose=1`), so it fills a vertical phone and the viewer turns the phone. 1080x1920, x264 slow, `-tune film -crf 15 -maxrate 25M -bufsize 50M`, high@4.2, AAC 320k 48k. About 275 MB for 2:10; Instagram accepts it.
- **YouTube 4K**: spline36 upscale to 3840x2160 (YouTube gives 4K uploads the VP9/AV1 bitrate tier, which looks far better than 1080p uploads). `crf 14 -maxrate 60M -bufsize 120M`, high@5.1, AAC 384k. About 850 MB.
- Light `unsharp=5:5:0.25:5:5:0` on the IG version only.
- HandBrake isn't needed: same x264 underneath, less control.

## 3. Covers and thumbnails (`scripts/cover.py`)
Pull stills from the **10-bit master** (`-ss T -frames:v 1`) at moments with no subtitle burned in (or render with the subtitle and title tracks disabled). Use the film's title font and colour so the covers match the opening card.
- **Instagram 4:5 cover** 1080x1350: crop 864x1080 around the subject, lanczos/spline36 up, LIFE 200 px + "press start." Offer 3 candidates as a side-by-side sheet.
- **Instagram 9:16 Reels cover** 1080x1920, everything important inside the centre 4:5 band (y 285-1635), because the grid crops to it. Crop 608x1080 from the frame, upscale ~1.8x with spline36 plus light unsharp. Check with a guide overlay showing the band (not on the final file).
- **YouTube thumbnail** 1920x1080 JPEG `-q:v 2` (under 2 MB). A **symmetrical** one reads best small: crop slightly so the subject sits on the vertical centre line, title centred above the subject on the darkest band, and a soft radial or gradient scrim behind the text. Keep the bottom-right clear (duration badge). Check readability scaled down to 360 px wide.
- Show each candidate as an image before calling it done.

## 4. Upload text (keep it minimal)
Upload the SRT as captions. @handles link only if they match real YouTube handles.
Instagram: the 9:16 tilt video, the 9:16 cover as the Reels cover, and the grid crop adjusted separately.

## 5. Archive
Offer to copy the master, final mix, SRT and a Resolve project export (.drp, or `export_timeline` drt) to the external drive. Copy, never move.
