"""
Break a short video into things Claude can read: cuts, hook frames, a shot sheet, transcript,
audio energy and tempo, plus a swipe-risk checklist.

Usage: python .claude/skills/video-analyze/analyze.py <video file or URL> <out_dir> [--no-asr]
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw).stdout


def fetch(src, out):
    if Path(src).exists():
        return Path(src)
    dst = out / "video.mp4"
    # yt-dlp handles YouTube, Instagram, TikTok…; cloud IPs are often refused (bot check / 429)
    r = subprocess.run(["yt-dlp", "-f", "b[height<=720]/bv*[height<=720]+ba/b", "--merge-output-format", "mp4",
                        "-o", str(dst), "--write-info-json", "--no-playlist", src], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("download failed:\n" + r.stderr[-800:] +
                 "\n→ ask the user to upload the video file (or a screen recording) instead")
    return dst


def frame_at(video, t, w=360):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                          "-vf", f"scale={w}:-2", "-f", "image2pipe", "-vcodec", "png", "-"],
                         capture_output=True).stdout
    from io import BytesIO
    return Image.open(BytesIO(raw)).convert("RGB") if raw else None


def sheet(frames, labels, cols, path):
    frames = [f for f in frames if f is not None]
    if not frames:
        return
    w, h = frames[0].size
    rows = (len(frames) + cols - 1) // cols
    im = Image.new("RGB", (cols * w, rows * (h + 34)), (20, 20, 20))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 22, index=1)
    for i, (fr, lb) in enumerate(zip(frames, labels)):
        x, y = (i % cols) * w, (i // cols) * (h + 34)
        im.paste(fr.resize((w, h)), (x, y + 34))
        d.text((x + 6, y + 4), lb, font=f, fill=(255, 230, 120))
    im.save(path)


def cuts(video):
    from scenedetect import ContentDetector, detect
    scenes = detect(str(video), ContentDetector(threshold=27))
    return [(s.seconds, e.seconds) for s, e in scenes]


def audio(video, out):
    wav = out / "audio.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-ac", "1", "-ar", "22050", str(wav)],
                   check=True)
    import librosa
    y, sr = librosa.load(str(wav), sr=22050)
    if len(y) == 0:
        return wav, None, []
    tempo = float(np.atleast_1d(librosa.beat.beat_track(y=y, sr=sr)[0])[0])
    hop = sr // 2
    rms = [float(np.sqrt(np.mean(y[i:i + hop] ** 2)) + 1e-9) for i in range(0, len(y), hop)]
    db = [round(20 * np.log10(r), 1) for r in rms]
    return wav, tempo, db


def transcript(wav, lang=None):
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8")
    import librosa
    y, _ = librosa.load(str(wav), sr=16000)          # pass samples, not a path (avoids PyAV version issues)
    segs, info = m.transcribe(y, language=lang, vad_filter=True)
    return info.language, [(s.start, s.end, s.text.strip()) for s in segs]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src, out = args[0], Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    video = fetch(src, out)
    meta = json.loads(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height,r_frame_rate",
                          "-select_streams", "v:0", "-of", "json", str(video)]))
    dur = float(meta["format"]["duration"])
    st = meta["streams"][0]

    # hook: first 3 seconds, every 0.5 s
    hook_t = [0, 0.5, 1.0, 1.5, 2.0, 3.0]
    sheet([frame_at(video, t) for t in hook_t if t < dur], [f"{t:.1f}s" for t in hook_t if t < dur], 6,
          out / "hook.png")

    sc = cuts(video) or [(0.0, dur)]
    lens = [e - s for s, e in sc]
    mids = [(s + e) / 2 for s, e in sc][:30]
    sheet([frame_at(video, t, 240) for t in mids], [f"#{i + 1} {sc[i][0]:.1f}s" for i in range(len(mids))], 6,
          out / "shots.png")

    wav, tempo, db = audio(video, out)
    lang, tr = (None, [])
    if "--no-asr" not in sys.argv:
        try:
            lang, tr = transcript(wav)
        except Exception as e:      # model download blocked, etc.
            tr = [(0, 0, f"(transcription failed: {e})")]
    (out / "transcript.txt").write_text("\n".join(f"[{s:5.1f}-{e:5.1f}] {t}" for s, e, t in tr), encoding="utf-8")

    # swipe-risk checklist
    risks = []
    first_cut = sc[1][0] if len(sc) > 1 else dur
    if first_cut > 3:
        risks.append(f"first cut at {first_cut:.1f}s — nothing changes in the first 3 s")
    for i, L in enumerate(lens):
        if L > 4.5:
            risks.append(f"shot #{i + 1} holds {L:.1f}s ({sc[i][0]:.1f}-{sc[i][1]:.1f}s)")
    speech = [s for s, _, t in tr if t and not t.startswith("(")]
    if tr and speech and speech[0] > 1.0:
        risks.append(f"first words start at {speech[0]:.1f}s")
    for a, b in zip(tr, tr[1:]):
        if b[0] - a[1] > 1.5:
            risks.append(f"speech gap {a[1]:.1f}-{b[0]:.1f}s")
    if db:
        med = float(np.median(db))
        for i, v in enumerate(db):
            if v < med - 12 and 1 < i * 0.5 < dur - 1:
                risks.append(f"audio drop near {i * 0.5:.1f}s ({v} dB vs median {med:.0f})")
    rep = [
        "# Video analysis",
        f"- file: {video.name}  ·  {dur:.1f}s  ·  {st['width']}x{st['height']}  ·  {st['r_frame_rate']} fps",
        f"- shots: {len(sc)}  ·  avg {np.mean(lens):.2f}s  ·  cuts/sec {len(sc) / dur:.2f}  ·  first cut {first_cut:.1f}s",
        f"- music tempo ≈ {tempo:.0f} BPM" if tempo else "- no audio",
        f"- speech language: {lang}  ·  {len(tr)} segments" if lang else "- speech: none / skipped",
        "", "## Shots", *[f"{i + 1:2d}. {s:5.1f}–{e:5.1f}s ({e - s:.1f}s)" for i, (s, e) in enumerate(sc)],
        "", "## Loudness every 0.5 s (dB RMS)", " ".join(str(v) for v in db),
        "", "## Possible swipe points (check against hook.png / shots.png)", *(f"- {r}" for r in risks or ["none found"]),
        "", "Files: hook.png (first 3 s), shots.png (one frame per shot), transcript.txt, audio.wav",
    ]
    (out / "report.md").write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(rep))


if __name__ == "__main__":
    main()
