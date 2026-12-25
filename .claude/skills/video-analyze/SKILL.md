---
name: video-analyze
description: Analyze a short-form video (Reels, Shorts, TikTok, or an uploaded mp4) frame by frame - cuts and shot lengths, the first 3 seconds, a shot contact sheet, a Whisper transcript, music tempo and loudness, and a list of likely swipe-away points. Use when the user asks why a video did well or badly, where viewers drop off, or wants to copy a video's structure for a new one.
---

# Video analyzer

Actually looks at the video instead of guessing from a link.

## Run

```bash
python .claude/skills/video-analyze/analyze.py "<file.mp4 or URL>" <out_dir>   # add --no-asr to skip speech
```

Then read `<out_dir>/report.md`, and look at `hook.png` and `shots.png` with the Read tool.

Outputs:
- `report.md`: length, shot list, cuts/sec, tempo, loudness curve, possible swipe points
- `hook.png`: frames at 0 / 0.5 / 1 / 1.5 / 2 / 3 s
- `shots.png`: one frame per detected shot (PySceneDetect)
- `transcript.txt`: timestamped speech (faster-whisper, small model; needs huggingface.co once)

## Tools it uses (all free)

yt-dlp (download), ffmpeg (frames, audio), PySceneDetect + OpenCV (cuts), faster-whisper (speech),
librosa (tempo, energy). Instagram-only helpers also installed: instaloader, gallery-dl.

## Links vs files

From this cloud session YouTube and Instagram usually refuse downloads (bot check, HTTP 429), and their
video CDNs are separate hosts. If the download fails, ask the user to upload the video file or a screen
recording; everything else works the same on a file. Never ask for account cookies.

## How to read it

- Hook: does something move, change or get said within 1 s? Is the on-screen question clear by 3 s?
- Pace: compare cuts/sec and shot lengths with the music tempo; long holds are swipe risks.
- Payoff: where is the twist / reveal, and does the ending loop or prompt a comment?
- Use a reference for structure only; never reuse its footage, music, characters or exact wording.
