#!/bin/sh
# Platform encodes from a Resolve DNxHR master + the mastered WAV (Resolve's own audio is -3 dB from pan law).
#   deliver.sh MASTER.mov MIX.wav DURATION_S OUTPREFIX     -> OUTPREFIX_instagram_9x16_tilt.mp4, OUTPREFIX_youtube_4K.mp4
# Instagram: the 16:9 film rotated clockwise to fill a vertical phone (viewer tilts the phone), 1080x1920.
# YouTube: spline36 upscale to 4K so YouTube serves the high-bitrate VP9/AV1 tier.
# Error-diffusion dither on the 10->8-bit step keeps skies free of banding.
set -e
M=$1 A=$2 T=$3 O=$4
TAGS="-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv"

ffmpeg -nostdin -hide_banner -loglevel error -y -i "$M" -i "$A" -map 0:v -map 1:a \
  -vf "unsharp=5:5:0.25:5:5:0,transpose=1,zscale=dither=error_diffusion,format=yuv420p" \
  -c:v libx264 -preset slow -tune film -crf 15 -maxrate 25M -bufsize 50M -profile:v high -level 4.2 $TAGS \
  -af apad -t "$T" -c:a aac -b:a 320k -ar 48000 -movflags +faststart "${O}_instagram_9x16_tilt.mp4"
echo "IG done: ${O}_instagram_9x16_tilt.mp4"

ffmpeg -nostdin -hide_banner -loglevel error -y -i "$M" -i "$A" -map 0:v -map 1:a \
  -vf "zscale=w=3840:h=2160:filter=spline36:dither=error_diffusion,format=yuv420p" \
  -c:v libx264 -preset slow -tune film -crf 14 -maxrate 60M -bufsize 120M -profile:v high -level 5.1 $TAGS \
  -af apad -t "$T" -c:a aac -b:a 384k -ar 48000 -movflags +faststart "${O}_youtube_4K.mp4"
echo "YT done: ${O}_youtube_4K.mp4"

for f in "${O}_instagram_9x16_tilt.mp4" "${O}_youtube_4K.mp4"; do
  ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height -of compact "$f"
done
