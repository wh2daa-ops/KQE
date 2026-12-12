---
name: youtube-watch
description: Watch a YouTube video or Short to use as a reference - pulls its title, description, tags, subtitles and a contact sheet of frames with yt-dlp and ffmpeg. Use when the user gives a youtube.com or youtu.be link and asks to analyze it, summarize it, or make something similar.
---

# YouTube reference viewer

Turns a YouTube link into things Claude can read: metadata, subtitles, and frames.

## Run

```bash
bash .claude/skills/youtube-watch/watch.sh "<youtube url>" <out_dir>
```

Outputs in `<out_dir>`:
- `info.txt`: title, channel, length, views, upload date, tags, description
- `*.vtt`: subtitles (Korean, English, auto-captions when present)
- `thumb.jpg`: thumbnail
- `sheet.png`: 4x4 contact sheet of evenly spaced frames, read it with the Read tool
- `frames/`: single frames at full size for close looks

## Network needs

- Metadata and subtitles: `www.youtube.com` (plus `*.googleapis.com`, `i.ytimg.com` for thumbnails)
- Video frames: the video stream comes from `*.googlevideo.com` hosts whose names change per request,
  so allowing them takes a wildcard in the environment's Network settings.
- If a host is refused, tell the user which one; do not try other mirrors or download sites.
  Without network access, ask for screenshots or a downscaled video file instead.

## Using it as a reference

Describe structure, not copies: hook in the first second, pacing (cuts per second), text style,
twist/payoff, sound. Build new work from those patterns; never reuse the video's footage, music,
characters or exact wording.
