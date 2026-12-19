#!/usr/bin/env bash
# Builds video-probe.mp4 (8 s, 640x360, 10 fps, no audio) with known content in four 2-second parts:
#   0-2 s  white, the code VIDEO-5193 in black
#   2-4 s  white, a red square moving left to right
#   4-6 s  blue background, a yellow square in the centre
#   6-8 s  white, the line "7 x 6 = ?"
set -e; cd "$(dirname "$0")"; F=/usr/share/fonts/noto/NotoSans-Bold.ttf
ffmpeg -y -hide_banner -loglevel error \
  -f lavfi -i color=white:s=640x360:r=10:d=8 \
  -f lavfi -i color=red:s=90x90:r=10:d=8 \
  -f lavfi -i color=0x1f4fd8:s=640x360:r=10:d=8 \
  -f lavfi -i color=yellow:s=120x120:r=10:d=8 \
  -filter_complex "[0][1]overlay=x='-90+(t-2)*365':y=135:enable='between(t,2,4)'[a];\
[a][2]overlay=enable='between(t,4,6)'[b];[b][3]overlay=x=260:y=120:enable='between(t,4,6)'[c];\
[c]drawtext=fontfile=$F:text='VIDEO-5193':fontsize=72:fontcolor=black:x=(w-tw)/2:y=(h-th)/2:enable='between(t,0,2)',\
drawtext=fontfile=$F:text='7 x 6 = ?':fontsize=80:fontcolor=black:x=(w-tw)/2:y=(h-th)/2:enable='between(t,6,8)',format=yuv420p" \
  -c:v libx264 -preset slow -crf 20 -movflags +faststart video-probe.mp4
