#!/usr/bin/env bash
# YouTube 영상을 참고 자료로 변환: 정보·자막·썸네일·장면 모음
set -euo pipefail
url="$1"; out="${2:-yt_ref}"
mkdir -p "$out/frames"
yt-dlp --skip-download --no-playlist --print "%(title)s
channel: %(channel)s
length: %(duration_string)s  views: %(view_count)s  uploaded: %(upload_date)s
tags: %(tags)s
---
%(description)s" "$url" > "$out/info.txt"
yt-dlp --skip-download --no-playlist --write-subs --write-auto-subs --sub-langs "ko.*,en.*" \
       --write-thumbnail --convert-thumbnails jpg -o "$out/thumb" "$url" || true
yt-dlp --no-playlist -f "worst[height>=360]/worst" -o "$out/video.%(ext)s" "$url"
v=$(ls "$out"/video.* | head -1)
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$v")
fps=$(python3 -c "print(16/max(1.0,float('$dur')))")
ffmpeg -loglevel error -y -i "$v" -vf "fps=$fps,scale=270:-1" "$out/frames/f_%02d.png"
ffmpeg -loglevel error -y -i "$out/frames/f_%02d.png" -vf "tile=4x4" -frames:v 1 "$out/sheet.png"
echo "done: $out"
